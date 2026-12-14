"""B03 外层调度器。只用标准库选择输入、隔离运行并核对回执。"""

import hashlib
import json
import os
import platform
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

# 调度端固定批次要求，候选不能通过删除测试或改变发现规则降低门槛。
SUITES = {
    "test_resources": (
        36,
        "3caa54621dd8b334cdff6f27645afb35e667011874987204c8129b56fe9579f8",
    ),
    "test_build": (
        30,
        "edecc72494e3956ede9937b1709b1eeceea7f0477bfa6abea1299f8bd345a4c7",
    ),
    "test_verify": (
        20,
        "a428bbab9bf0192194eef2bd84d04a6ae5a4f4ba7e9a9ab6b0e4925566f2c8e2",
    ),
}
LOCK = "0d156c0ab4655c027a70b997910fc49fc61db3aac9e2e8e57ed3e881da2d3f15"
SCOPE = (
    "Makefile",
    "LICENSE",
    ".gitignore",
    "packaging",
    "skills",
    "standards",
    "tools",
    "tests",
    "pyproject.toml",
    "setup.cfg",
    ".github/workflows/ci.yml",
)
REQUIRED = {
    "Makefile",
    "packaging/skills.json",
    "packaging/requirements.txt",
    "tools/verify.py",
    "tools/resources/verification.py",
    "tests/fixtures/b01/packaging/skills.json",
    *(f"tests/contracts/{name}.py" for name in SUITES),
}
GROUPS = ("resources", "cache", *SUITES)
Row = dict[str, Any]


class Blocked(ValueError):
    """缺少可信输入或无法固定候选。"""


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(root: Path, *args: str, data: bytes = b"") -> bytes:
    result = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
        cwd=root,
        input=data,
        capture_output=True,
        timeout=30,
        check=False,
        env={
            **os.environ,
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_TERMINAL_PROMPT": "0",
        },
    )
    if result.returncode:
        raise Blocked(f"Git {args[0]} 无法核实候选")
    return result.stdout


def validate_names(rows: list[tuple[str, str, str]]) -> None:
    """写临时目录之前检查原始路径，不依赖本机的大小写行为。"""
    seen = {}
    for name, mode, _ in rows:
        parts = name.split("/")
        if mode not in ("100644", "100755"):
            raise Blocked(f"非普通文件 {name}")
        key = ()
        for i, part in enumerate(parts):
            if (
                not part
                or not part.isprintable()
                or part.endswith((".", " "))
                or re.search(r'[\\:*?"<>|]', part)
                or part.casefold() == ".git"
                or re.fullmatch(
                    r"(con|aux|prn|nul|com[1-9¹²³]|lpt[1-9¹²³])(\..*)?",
                    part,
                    re.IGNORECASE,
                )
            ):
                raise Blocked("不安全的快照路径")
            key += (unicodedata.normalize("NFC", part).casefold(),)
            directory = i < len(parts) - 1
            if key in seen and (not directory or seen[key] != (part, True)):
                raise Blocked(f"路径碰撞 {name}")
            seen[key] = (part, directory)


def _selected(path: str) -> bool:
    return any(path == p or path.startswith(p + "/") for p in SCOPE)


def _rows(raw: bytes, index: bool) -> list[tuple[str, str, str]]:
    rows = []
    for item in raw.split(b"\0"):
        if not item:
            continue
        meta, name = item.split(b"\t", 1)
        mode, second, third = meta.decode().split()
        if index and third != "0":
            raise Blocked("索引存在未合并条目")
        path = name.decode()
        if _selected(path):
            rows.append((path, mode, second if index else third))
    return rows


def _blobs(
    root: Path, rows: list[tuple[str, str, str]]
) -> dict[str, tuple[str, bytes]]:
    validate_names(rows)
    stream = BytesIO(
        git(
            root,
            "cat-file",
            "--batch",
            data=b"".join(oid.encode() + b"\n" for _, _, oid in rows),
        )
    )
    files = {}
    for name, mode, oid in rows:
        fields = stream.readline().split()
        if len(fields) != 3 or fields[:2] != [oid.encode(), b"blob"]:
            raise Blocked(f"对象缺失 {name}")
        body = stream.read(int(fields[2]))
        if stream.read(1) != b"\n":
            raise Blocked(f"对象不完整 {name}")
        files[name] = (mode, body)
    return files


def _worktree(
    root: Path, rows: list[tuple[str, str, str]]
) -> tuple[dict, list[str], list[str]]:
    def others(ignored: bool) -> set[str]:
        flags = ["--ignored"] if ignored else []
        out = git(
            root,
            "ls-files",
            "-z",
            "--others",
            "--exclude-standard",
            *flags,
            "--",
            *SCOPE,
        )
        return {p.decode() for p in out.split(b"\0") if p}

    untracked = others(False)
    ignored = others(True)
    names = untracked | {p for p, _, _ in rows}
    validate_names([(p, "100644", "") for p in names])
    files = {}
    for name in sorted(names):
        path = root
        try:
            for part in name.split("/"):
                path = path / part
                mode = path.lstat().st_mode
                if stat.S_ISLNK(mode):
                    raise Blocked(f"工作区链接 {name}")
        except (FileNotFoundError, NotADirectoryError):
            continue
        if not stat.S_ISREG(mode):
            raise Blocked(f"工作区非普通文件 {name}")
        files[name] = ("100755" if mode & 0o111 else "100644", path.read_bytes())
    return files, sorted(untracked), sorted(ignored)


def workspace_guard(root: Path) -> str:
    """不跟随链接，不读取未选中的源文件正文。与快照摘要分开核对写入痕迹。"""
    marks = []

    def record(path: Path) -> None:
        try:
            s = path.lstat()
        except FileNotFoundError:
            return
        marks.append(
            (str(path.relative_to(root)), s.st_mode, s.st_ino, s.st_size, s.st_mtime_ns)
        )
        if stat.S_ISDIR(s.st_mode):
            for child in path.iterdir():
                if child.name not in ("__pycache__", ".ruff_cache"):
                    record(child)

    for name in (*SCOPE, ".charles-coding"):
        record(root / name)
    return sha(json.dumps(sorted(marks)).encode())


@dataclass
class Frozen:
    """实际参与校验的输入和冻结时的 Git 身份。"""

    files: dict[str, tuple[str, bytes]]
    info: Row

    def materialize(self, dest: Path) -> None:
        for name in self.info.get("entryDirs", []):
            (dest / "skills" / name).mkdir(parents=True)
        for name, (mode, body) in self.files.items():
            path = dest / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(body)
            path.chmod(int(mode, 8) & 0o777)


def freeze(root: Path, kind: str, rev: str = "") -> Frozen:
    """固定工作区、完整索引或提交。不会执行 git add、检出或写树。"""
    if kind not in ("worktree", "staged", "commit") or bool(rev) != (kind == "commit"):
        raise Blocked("快照参数不匹配")
    head = git(root, "rev-parse", "--verify", "HEAD").decode().strip()
    index = git(root, "ls-files", "--stage", "-z")
    info = {
        "snapshot": kind,
        "head": head,
        "index": sha(index),
        "ignored": [],
        "untracked": [],
    }
    if kind == "commit":
        if not re.fullmatch(r"[0-9a-fA-F]{7,64}|HEAD", rev):
            raise Blocked("REV 仅支持固定提交编号或 HEAD")
        oid = git(root, "rev-parse", "--verify", rev + "^{commit}").decode().strip()
        tree = git(root, "rev-parse", oid + "^{tree}").decode().strip()
        info.update(commit=oid, tree=tree)
        files = _blobs(
            root, _rows(git(root, "ls-tree", "-rz", oid, "--", *SCOPE), False)
        )
    else:
        rows = _rows(index, True)
        if kind == "staged":

            def listed(flag: str) -> bytes:
                return git(
                    root,
                    "diff",
                    "--cached",
                    "--no-ext-diff",
                    "--no-renames",
                    "--name-only",
                    "-z",
                    flag,
                )

            if listed("--ita-visible-in-index") != listed("--ita-invisible-in-index"):
                raise Blocked("索引含尚未暂存内容的新增项")
            files = _blobs(root, rows)
        else:
            files, info["untracked"], info["ignored"] = _worktree(root, rows)
            skills = root / "skills"
            if skills.is_symlink():
                raise Blocked("工作区入口目录不能是链接")
            if skills.is_dir():
                children = list(skills.iterdir())
                if any(p.is_symlink() or not p.is_dir() for p in children):
                    raise Blocked("入口根目录含非目录项或链接")
                info["entryDirs"] = sorted(p.name for p in children)
                validate_names(
                    [("skills/" + p, "100644", "") for p in info["entryDirs"]]
                )
    info["inputs"] = sha(
        json.dumps(sorted((p, m, sha(b)) for p, (m, b) in files.items())).encode()
    )
    return Frozen(files, info)


def isolated_env(home: Path) -> dict[str, str]:
    """不向候选继承工作区模块搜索路径、凭据或 Git 仓库定位变量。"""
    home.mkdir()
    return {
        "HOME": str(home),
        "PATH": os.environ["PATH"],
        "TMPDIR": str(home),
        "LANG": "en_US.UTF-8",
        "LC_ALL": "C",
        "PYTHONUTF8": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "PIP_NO_INDEX": "1",
        "PYTHONNOUSERSITE": "1",
    }


def child(args: list[str], cwd: Path, home: Path, timeout: float) -> Row:
    """取消或超时时停止整组，禁止遗留子测试。"""
    process = subprocess.Popen(
        args,
        cwd=cwd,
        env=isolated_env(home),
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        out, _ = process.communicate(timeout=timeout)
    except BaseException as exc:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.communicate()
        if isinstance(exc, subprocess.TimeoutExpired):
            return {"result": "阻塞", "reason": "超时，已停止进程组"}
        raise
    if process.returncode < 0:
        return {"result": "阻塞", "reason": "检查被信号终止"}
    try:
        report = json.loads(out)
        if (
            not isinstance(report, dict)
            or report.get("result") not in ("通过", "失败", "阻塞")
            or (process.returncode == 0) != (report["result"] == "通过")
        ):
            raise ValueError
        return report
    except (ValueError, TypeError):
        return {"result": "失败", "reason": "无有效回执或退出状态不匹配"}


def run_group(snapshot: Frozen, group: str, base: Path) -> Row:
    """每组单独提取，避免上一组的文件变化影响下一组。"""
    dest = base / group
    dest.mkdir()
    snapshot.materialize(dest)
    command = [
        sys.executable,
        "-I",
        "-B",
        "-c",
        "import sys; sys.path.insert(0, '.'); from tools.resources.verification import main; sys.exit(main())",
        group,
    ]
    started = time.monotonic()
    report = child(
        command, dest, base / (group + "-home"), 150 if group == "test_build" else 60
    )
    report["seconds"] = round(time.monotonic() - started, 3)
    if type(report.get("ran", 0)) is not int or not all(
        isinstance(report.get(k, []), list)
        and all(isinstance(s, str) for s in report.get(k, []))
        for k in ("passed", "failed", "skipped")
    ):
        return {"result": "失败", "reason": "测试回执字段无效"}
    if group in SUITES and report["result"] == "通过":
        count, expected = SUITES[group]
        passed = report.get("passed", [])
        if (
            not count
            or len(passed) != count
            or report.get("ran") != count
            or report.get("failed")
            or sha("\n".join(sorted(passed)).encode()) != expected
            or report.get("skipped")
        ):
            report.update(result="失败", reason="实跑实例与批准集合不符")
    if (
        group == "resources"
        and report["result"] == "通过"
        and (
            report.get("declared") != 14
            or report.get("entries") != 0
            or report.get("differences") != []
        )
    ):
        report.update(result="失败", reason="M1.1 正式规划集合不符")
    if group == "cache" and report["result"] == "通过":
        trials = report.get("trials")
        if (
            not isinstance(trials, list)
            or len(trials) != 4
            or any(
                not isinstance(t, dict)
                or t.get("result") != "通过"
                or t.get("checks") != {"内容摘要": True, "二进制原样复制": True}
                for t in trials
            )
            or [t.get("status") for t in trials] != ["未命中", "命中", "未命中", "损坏"]
        ):
            report.update(result="失败", reason="缓存对照缺项")
    return report


def verify(root: Path, kind: str, rev: str) -> Row:
    guard = workspace_guard(root)
    snap = freeze(root, kind, rev)
    required = REQUIRED - snap.files.keys()
    issues = []
    if required:
        issues.append("必需文件缺失 " + "、".join(sorted(required)))
    lock = sha(snap.files.get("packaging/requirements.txt", ("", b""))[1])
    if lock != LOCK:
        issues.append("依赖锁不匹配")
    groups = {}
    cancelled = False
    with tempfile.TemporaryDirectory(prefix="b03-") as folder:
        for group in GROUPS:
            if cancelled:
                groups[group] = {
                    "result": "阻塞",
                    "reason": "已取消，未启动",
                    "attempts": 0,
                }
                continue
            if lock != LOCK and group in ("test_resources", "test_build"):
                groups[group] = {
                    "result": "阻塞",
                    "reason": "未核实 YAML 依赖锁",
                    "attempts": 0,
                }
                continue
            try:
                groups[group] = run_group(snap, group, Path(folder))
            except KeyboardInterrupt:
                cancelled = True
                groups[group] = {"result": "阻塞", "reason": "已取消"}
            except (ValueError, OSError) as exc:
                groups[group] = {"result": "失败", "reason": type(exc).__name__}
            groups[group]["attempts"] = 1
    try:
        stable = freeze(root, kind, rev).info == snap.info
    except (Blocked, OSError, subprocess.SubprocessError):
        stable = False
    if not stable:
        issues.append("验证期间快照发生变化，原结果不能放行当前对象")
    if workspace_guard(root) != guard:
        issues.append("工作区输入或本地记录发生变化")
    statuses = [groups.get(g, {}).get("result") for g in GROUPS]
    status = (
        "失败"
        if issues or "失败" in statuses
        else "通过"
        if all(s == "通过" for s in statuses)
        else "阻塞"
    )
    tests = [groups[name] for name in SUITES]
    ran = sum(g.get("ran", 0) for g in tests)
    required_count = sum(n for n, _ in SUITES.values())
    return {
        **snap.info,
        "result": status,
        "reason": "，".join(issues),
        "groups": groups,
        "scope": "工作区诊断" if kind == "worktree" else "固定候选本地校验",
        "python": platform.python_version(),
        "runner": [
            platform.python_implementation(),
            platform.system(),
            platform.machine(),
        ],
        "dispatcher": sha(Path(__file__).read_bytes()),
        "required": required_count,
        "lock": lock,
        "ran": ran,
        "notStarted": max(0, required_count - ran),
        "passed": sum(len(g.get("passed", [])) for g in tests),
        "failed": sum(len(g.get("failed", [])) for g in tests),
        "skipped": sum(len(g.get("skipped", [])) for g in tests),
        "blockedGroups": [k for k, g in groups.items() if g["result"] == "阻塞"],
        "unverified": ["真实入口运行", "客户端同步", "远端放行"],
    }


def cancel(signum: int, frame: object) -> None:
    raise KeyboardInterrupt


def main() -> int:
    signal.signal(signal.SIGTERM, cancel)
    kind = os.environ.get("SNAPSHOT", "worktree")
    rev = os.environ.get("REV", "")
    fmt = os.environ.get("FORMAT", "text")
    bad = (
        fmt not in ("text", "json")
        or kind not in ("worktree", "staged", "commit")
        or bool(rev) != (kind == "commit")
        or any(os.getenv(k) for k in ("TARGET", "SKILL", "ALL", "ACTION"))
    )
    try:
        if bad:
            result = {
                "result": "参数错误",
                "reason": "请核对 SNAPSHOT、REV 和 FORMAT，不接受局部范围",
            }
        else:
            result = verify(Path(__file__).resolve().parents[1], kind, rev)
    except KeyboardInterrupt:
        result = {"result": "阻塞", "reason": "已取消，剩余检查未执行"}
    except (Blocked, OSError, subprocess.SubprocessError, UnicodeError) as exc:
        result = {
            "result": "阻塞",
            "reason": str(exc) if isinstance(exc, Blocked) else type(exc).__name__,
        }
    result.update(
        operation="verify",
        recovery="不适用",
        exit=0 if result["result"] == "通过" else 1,
    )
    if fmt == "json":
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    else:
        print(
            f"{result['result']} · {result.get('scope', 'B03')} · {kind} {result.get('reason', '')}"
        )
        if "groups" in result:
            print(
                f"输入 {result['inputs']} · 实跑 {result['ran']}/{result['required']} · 通过 {result['passed']} · 失败 {result['failed']} · 跳过 {result['skipped']}"
            )
            if result["groups"].get("resources", {}).get("entries") == 0:
                print("零个可安装包，仅验证构建机制")
            for name, item in result["groups"].items():
                print(
                    name,
                    item["result"],
                    item.get("reason", ""),
                    item.get("failed", []),
                    item.get("differences", []),
                )
            for field in ("untracked", "ignored"):
                if result[field]:
                    print(field, *result[field])
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main())
