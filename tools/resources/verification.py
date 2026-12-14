"""B03 候选内检查。所有输入来自已提取快照，禁止调用写回构建。"""

import io
import json
import platform
import sys
import tempfile
import time
import unittest
from collections.abc import Iterator
from pathlib import Path

from .checks import MissingParser, local
from .manifest import Invalid, Row, require
from .resolve import CURRENT, PLANNING, SAMPLE, Scope, resolve
from .snapshot import digest, encode

ROOT = Path(__file__).resolve().parents[2]


def _outputs(root: Path) -> dict[str, tuple[str, bool]]:
    """成员独立按磁盘枚举，多余文件不能被清单过滤掉。"""
    files = {}
    for path in (root / "skills").rglob("*"):
        rel = path.relative_to(root).as_posix()
        require(not path.is_symlink(), f"包内链接 {rel}")
        if path.is_file():
            files[rel] = (digest(path.read_bytes()), bool(path.stat().st_mode & 0o111))
    return files


def compare(root: Path, scope: Scope = PLANNING) -> Row:
    """只将原始输入放入干净目录。逐文件重取来源字节，执行位按声明核对。"""
    actual = _outputs(root)
    expected = {}
    causes = {}
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)
        for base in ("packaging", "standards", "skills", "LICENSE"):
            path = root / base
            paths = path.rglob("*") if path.is_dir() else [path]
            for p in paths:
                rel = p.relative_to(root)
                if (
                    base == "skills"
                    and len(rel.parts) >= 4
                    and rel.parts[3] == "shared"
                ):
                    continue
                if p.is_symlink():
                    raise Invalid(f"不允许链接 {rel}")
                dest = source / rel
                if p.is_dir():
                    dest.mkdir(parents=True, exist_ok=True)
                elif p.is_file():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(p.read_bytes())
                    dest.chmod(p.stat().st_mode & 0o777)
        plans = resolve(source, scope)
        if scope == SAMPLE:
            from tests.contracts.test_resources import EXPECTED, NAME, REPORT

            plan = plans.get(NAME, {})
            require(
                bool(EXPECTED)
                and {p: x["sha256"] for p, x in plan.items()} == EXPECTED
                and plan[REPORT]["chains"]
                == [[NAME, "report", "report"], [NAME, "testing", "report", "report"]]
                and all(
                    item["executable"] == path.startswith("scripts/")
                    and (item["license"], item["uses"]) == ("own", ["分发"])
                    for path, item in plan.items()
                ),
                "样本与独立预期不符",
            )
        for name, items in plans.items():
            for target, item in items.items():
                rel = f"skills/{name}/{target}"
                body = local(source, item["source"]).read_bytes()
                expected[rel] = (digest(body), item["executable"])
                causes[rel] = item["source"]
    diffs = []
    for path in sorted(expected.keys() | actual.keys()):
        src, found = expected.get(path), actual.get(path)
        if src == found:
            continue
        errors = []
        if not found:
            errors.append("缺失")
        elif not src:
            errors.append("多余")
        else:
            if src[0] != found[0]:
                errors.append("内容过期")
            if src[1] != found[1]:
                errors.append("执行位不符")
        diffs.append(
            {
                "path": path,
                "source": causes.get(path),
                "errors": errors,
                "actual": found,
                "expected": src,
            }
        )
    return {
        "result": "失败" if diffs else "通过",
        "declared": len(scope.minimum),
        "entries": len(plans),
        "expectedFiles": len(expected),
        "actualFiles": len(actual),
        "differences": diffs,
    }


def cache_trial(
    folder: Path, source: Path, lock: bytes, expected: str, *, trusted: bool = True
) -> Row:
    """模拟离线依赖获取。只复用已核对字节，每轮重新构建并断言。"""
    start = time.monotonic()
    key = digest(
        encode(
            [
                platform.system(),
                platform.machine(),
                sys.implementation.cache_tag,
                platform.python_version(),
                digest(lock),
                expected,
            ]
        )
    )
    cached = folder / key
    status = "未命中"
    if trusted and cached.is_file():
        data = cached.read_bytes()
        status = "命中" if digest(data) == expected else "损坏"
    if status != "命中":
        if not source.is_file():
            return {
                "result": "阻塞",
                "key": key,
                "status": status,
                "reason": "无可用离线依赖",
            }
        data = source.read_bytes()
        require(digest(data) == expected, "离线依赖摘要错误")
        if trusted:
            cached.write_bytes(data)
        else:
            status = "不采信"
    obtained = time.monotonic()
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        artifact = Path(tmp) / "sample.bin"
        artifact.write_bytes(data)
        built = time.monotonic()
        actual = artifact.read_bytes()
        checks = {
            "内容摘要": digest(actual) == expected,
            "二进制原样复制": actual == b"\0\xff\x7f\1",
        }
    return {
        "result": "通过" if all(checks.values()) else "失败",
        "key": key,
        "status": status,
        "checks": checks,
        "downloadBytes": 0,
        "obtainSeconds": obtained - start,
        "buildSeconds": built - obtained,
        "testSeconds": time.monotonic() - built,
    }


def cache_matrix(root: Path) -> Row:
    """用独立预期表的二进制样本做冷、热、换锁和损坏恢复对照。"""
    from tests.contracts.test_resources import EXPECTED

    lock = (root / "packaging/requirements.txt").read_bytes()
    src = root / "tests/fixtures/b01/standards/testing/sample.bin"
    expected = EXPECTED["assets/shared/testing/sample.bin"]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        cold = cache_trial(folder, src, lock, expected)
        hot = cache_trial(folder, src, lock, expected)
        changed = cache_trial(folder, src, lock + b"\n# alternate input\n", expected)
        (folder / cold["key"]).write_bytes(b"damaged")
        restored = cache_trial(folder, src, lock, expected)
        trials = [cold, hot, changed, restored]
        require(
            [t["status"] for t in trials] == ["未命中", "命中", "未命中", "损坏"]
            and cold["key"] != changed["key"]
            and all(
                t["result"] == "通过" and t["checks"] == cold["checks"] for t in trials
            ),
            "缓存对照不一致",
        )
        return {"result": "通过", "trials": trials}


class Results(unittest.TextTestResult):
    """只回传实例身份。错误堆栈、测试输出和临时路径不进入机器报告。"""

    def __init__(self, *args: object) -> None:
        super().__init__(*args)
        self.passed: list[str] = []

    def addSuccess(self, test: unittest.TestCase) -> None:
        self.passed.append(test.id())
        super().addSuccess(test)

    def addError(self, test: unittest.TestCase, err: tuple) -> None:
        if isinstance(err[1], MissingParser):
            self.addSkip(test, "缺少锁定的 YAML 校验器")
            return
        super().addError(test, err)


def cases(suite: unittest.TestSuite) -> Iterator[unittest.TestCase]:
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test


def parser_reason() -> str:
    if "unlocked" in sys.argv[2:]:
        return "未核实 YAML 依赖锁"
    try:
        import yaml
    except ImportError:
        return "缺少 PyYAML 6.0.3"
    return "" if yaml.__version__ == "6.0.3" else "YAML 校验器版本不匹配"


def suite_result(suite: unittest.TestSuite, reason: str = "") -> Row:
    blocked = []
    runnable = unittest.TestSuite()
    for test in cases(suite):
        if reason and getattr(test, "needs_yaml", False):
            blocked.append(test.id())
        else:
            runnable.addTest(test)
    result = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Results).run(
        runnable
    )
    failed = [test.id() for test, _ in result.failures + result.errors]
    skipped = [test.id() for test, _ in result.skipped + result.expectedFailures]
    status = "通过"
    if not result.wasSuccessful():
        status = "失败"
    elif (
        blocked
        or not result.testsRun
        or skipped
        or len(result.passed) != result.testsRun
    ):
        status = "阻塞"
    return {
        "result": status,
        "ran": result.testsRun,
        "blocked": blocked,
        "reason": reason if blocked else "",
        "passed": result.passed,
        "failed": failed,
        "skipped": skipped,
    }


def main() -> int:
    group = sys.argv[1]
    contracts = ROOT / "tests/contracts"
    sys.path.insert(0, str(contracts))
    try:
        if group == "resources":
            result = compare(ROOT, CURRENT)
        elif group == "cache":
            result = cache_matrix(ROOT)
        else:
            suite = unittest.defaultTestLoader.discover(
                str(contracts), pattern=group + ".py"
            )
            result = suite_result(suite, parser_reason())
    except MissingParser as exc:
        result = {"result": "阻塞", "reason": str(exc)}
    except Invalid as exc:
        result = {"result": "失败", "reason": str(exc)}
    except (OSError, ValueError, ImportError, KeyError) as exc:
        result = {"result": "失败", "reason": type(exc).__name__}
    print(json.dumps(result, ensure_ascii=False))
    return int(result["result"] != "通过")
