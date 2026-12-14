"""选择 B03 校验输入，在隔离环境运行并核对回执
创建日期：2026-12-14
修改日期：2026-12-15
"""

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

if __package__:
    from .report import emit
else:
    # -I 不导入工作目录下的模块。只使用调度器旁的报告实现。
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from report import emit

# 调度端固定批次要求，候选不能通过删除测试或改变发现规则降低门槛。
SUITES = {
    "test_resources": (
        36,
        "3caa54621dd8b334cdff6f27645afb35e667011874987204c8129b56fe9579f8",
    ),
    "test_build": (
        31,
        "04e6c8afc69c2626a19db5f4b810a7fae5335d713d7d284d240db3351f293721",
    ),
    "test_plan": (
        29,
        "f1fd2c9f33df62dbbaa90538d270513399d98157a7ff2aea3bf7eece64ecd636",
    ),
    "test_execute": (
        35,
        "14d88eb575c27da70c1c39c32e2dbfdfeeaf3f38db612998ebee36a84a27eff9",
    ),
    "test_evidence": (
        14,
        "00c859a479945935e1bc2fa6ef4e8772f64f79743de1ea0beeb2c75138c80981",
    ),
    "test_package": (
        3,
        "777ca188503f028d85ceedf7eaad6cd9640fd55d834543be1dbbee51e57baca3",
    ),
    "test_sync": (
        11,
        "18b63babbd4ba7fe958f64cabfb457247bc45ab58c9860df0ccf33190f05a45b",
    ),
    "test_toolkit": (
        11,
        "0f1fb142e356a3258ab24b04e0a4403c4cd77c93ad9cdfaa90a2e0b2e0b59ffb",
    ),
    "test_remediation": (
        8,
        "97014f93e87ca3c0cd6b5cb20b7cfc261516bd67a905e68fce6d2346e3085a03",
    ),
    "test_acceptance": (
        7,
        "3ac22f1f9f2711416ace9de093f68acc0bddc2ed18e6fc0831f41175c71ca98d",
    ),
    "test_engineering": (
        13,
        "2c1712b136e00d0904b88a4f00b826b03a21b5659877b814537ea18747d3dc56",
    ),
    "test_delivery": (
        12,
        "d2826e2a0304ddc66ff7f1c0e8cb043395e1570bf8f6ff5f77d2f106a892f46f",
    ),
    "test_legacy_eng": (
        19,
        "1b873f4b689feeb82977ae094d078f8de8b32272baa1a3e04fdaa5e99a5ed4a6",
    ),
    "test_legacy_prd": (
        9,
        "a84a9c88582fba1a976a67e1bdecdd261f214e22fe1a2c96ea0969093eaad804",
    ),
    "test_verify": (
        30,
        "23302af3f59dd0b0a5ab7b6a43793eeb026a349fc2483f4956bcfc3f44dd421c",
    ),
}
LOCK = "0d156c0ab4655c027a70b997910fc49fc61db3aac9e2e8e57ed3e881da2d3f15"
SCOPE = (
    "README.md",
    "docs/modules",
    "docs/m0/acceptance.csv",
    "docs/m0/evidence.csv",
    "docs/m0/stages.csv",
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
    ".github/scripts",
    ".github/workflows/ci.yml",
)
REQUIRED = {
    "Makefile",
    "packaging/skills.json",
    "packaging/requirements.txt",
    "standards/testing/planning.md",
    "standards/testing/execution.md",
    "tools/verify.py",
    "tools/report.py",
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


def _boundary(path: str, *, tracked: bool) -> None:
    """在筛选输入前检查根目录别名。只查看本地状态的名称。"""
    parts = path.split("/")
    folded = [unicodedata.normalize("NFC", p).casefold().rstrip(" .") for p in parts]
    if tracked and folded[0] == ".charles-coding":
        raise Blocked(f"本地记录不得来自 Git {path}")
    for prefix in SCOPE:
        for actual, key, wanted in zip(parts, folded, prefix.split("/"), strict=False):
            if key != wanted.casefold():
                break
            if actual != wanted:
                raise Blocked(f"受管路径拼写冲突 {path}")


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
        _boundary(path, tracked=True)
        # 历史基线的链接只参与名称盘点，不展开、不执行。
        if mode == "120000" and path.startswith("baseline/"):
            mode = "100644"
        rows.append((path, mode, second if index else third))
    validate_names(rows)
    return [row for row in rows if _selected(row[0])]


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

    for directory in ("", ".github", ".github/workflows", "docs", "docs/m0"):
        folder = root / directory
        if folder.is_symlink():
            raise Blocked(f"工作区链接 {directory}")
        if folder.is_dir():
            for entry in folder.iterdir():
                _boundary(entry.relative_to(root).as_posix(), tracked=False)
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
        files = _blobs(root, _rows(git(root, "ls-tree", "-rz", oid), False))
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
    if sha(snapshot.files.get("packaging/requirements.txt", ("", b""))[1]) != LOCK:
        command.append("unlocked")
    started = time.monotonic()
    report = child(
        command, dest, base / (group + "-home"), 150 if group == "test_build" else 60
    )
    report["seconds"] = round(time.monotonic() - started, 3)
    if (
        type(report.get("ran", 0)) is not int
        or report.get("ran", 0) < 0
        or not all(
            isinstance(report.get(k, []), list)
            and all(isinstance(s, str) for s in report.get(k, []))
            for k in ("passed", "failed", "skipped", "blocked")
        )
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
            or report.get("blocked")
            or report.get("skipped")
        ):
            report.update(result="失败", reason="实跑实例与批准集合不符")
    if (
        group == "resources"
        and report["result"] == "通过"
        and (
            report.get("declared") != 14
            or report.get("entries") != len(ACTIVE)
            or report.get("differences") != []
        )
    ):
        report.update(result="失败", reason="正式候选集合不符")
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


# 固定首次引入前的主干和批准清单的 blob。Squash 合并不会保留任务提交号。
ORIGIN = "bebd52158af67d75d324f298a509760f8401fa50"
BATCH = "b196601560b3a8c6c3b0f1b7b3b1358a59630575"


ACTIVE = frozenset(
    [
        "charles-auto",
        "charles-debug",
        "charles-feature",
        "charles-graph",
        "charles-init",
        "charles-mode",
        "charles-prd-legacy",
        "charles-prd-new",
        "charles-prd-review",
        "charles-prd-update",
        "charles-prototype",
        "charles-refactor",
        "charles-review",
        "charles-test",
    ]
)


def _levels(data: bytes) -> dict[str, str]:
    try:
        entries = json.loads(data)["entries"]
        return {item["name"]: item["state"] for item in entries}
    except (KeyError, ValueError, TypeError) as exc:
        raise Blocked("无法核实清单状态") from exc


def basis(root: Path, snap: Frozen) -> Row:
    """批次和比较对象分开验证。跨批次晋级或退役须另行登记。"""
    target = snap.info.get("commit", snap.info["head"])
    if git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise Blocked("浅克隆缺少可信比较基点，请取得完整历史")
    try:
        git(root, "merge-base", "--is-ancestor", ORIGIN, target)
        if git(root, "ls-tree", ORIGIN, "--", "skills", "packaging/skills.json"):
            raise Blocked("首次引入依据不符")
        expected = _levels(git(root, "cat-file", "blob", BATCH))
        if len(expected) != 14 or set(expected.values()) != {"规划"}:
            raise Blocked("批次清单不符")
        base = target
        if snap.info["snapshot"] == "commit":
            parents = (
                git(root, "rev-list", "--parents", "-1", target).decode().split()[1:]
            )
            supplied = os.getenv("VERIFY_BASE", "")
            if supplied:
                if not re.fullmatch("[0-9a-f]{40}", supplied) or supplied == target:
                    raise Blocked("比较基点无效")
                if len(parents) > 1 and supplied != parents[0]:
                    raise Blocked("合并提交目标基点与第一父提交不符")
                git(root, "merge-base", "--is-ancestor", ORIGIN, supplied)
                git(root, "merge-base", "--is-ancestor", supplied, target)
                base = supplied
            elif len(parents) == 1:
                base = parents[0]
            else:
                raise Blocked("合并提交须指定目标基点 VERIFY_BASE")
        # 即使在候选里同时撤销清单和实体，也不能抹掉此前已建立的范围。
        history = (
            git(
                root,
                "rev-list",
                "--full-history",
                f"{ORIGIN}..{target}",
                "--",
                "skills",
                "packaging/skills.json",
            )
            .decode()
            .splitlines()
        )
        if snap.info["snapshot"] == "commit" and target in history:
            history.remove(target)
        for prior in sorted(set(history) | {base}):
            if git(root, "ls-tree", prior, "--", "skills"):
                prior_names = set(
                    git(root, "ls-tree", "--name-only", prior + ":skills")
                    .decode()
                    .splitlines()
                )
                levels = _levels(git(root, "show", prior + ":packaging/skills.json"))
                if not prior_names <= ACTIVE or levels != {
                    **expected,
                    **dict.fromkeys(prior_names, "可试用"),
                }:
                    raise Blocked("历史已有实体，禁止降回规划")
                continue
            if git(root, "ls-tree", prior, "--", "packaging/skills.json"):
                if (
                    _levels(git(root, "show", prior + ":packaging/skills.json"))
                    != expected
                ):
                    raise Blocked("历史入口状态不同，须重新核实批次")
            elif prior in history:
                raise Blocked("历史清单丢失，须重新核实批次")
    except Blocked as exc:
        raise Blocked(f"比较基点核验失败 · {exc}") from exc
    expected.update(dict.fromkeys(ACTIVE, "可试用"))
    return {"base": base, "batch": BATCH, "origin": ORIGIN, "minimum": expected}


def verify(root: Path, kind: str, rev: str) -> Row:
    guard = workspace_guard(root)
    snap = freeze(root, kind, rev)
    policy = basis(root, snap)
    required = REQUIRED - snap.files.keys()
    issues = []
    if policy and "packaging/skills.json" in snap.files:
        try:
            current = _levels(snap.files["packaging/skills.json"][1])
        except Blocked:
            current = None
        if current != policy["minimum"]:
            issues.append("候选与批次最低集合不符")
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
            try:
                groups[group] = run_group(snap, group, Path(folder))
            except KeyboardInterrupt:
                cancelled = True
                groups[group] = {"result": "阻塞", "reason": "已取消"}
            except (ValueError, OSError) as exc:
                groups[group] = {"result": "失败", "reason": type(exc).__name__}
            groups[group]["attempts"] = 1
    try:
        final = freeze(root, kind, rev)
        stable = final.info == snap.info and basis(root, final) == policy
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
    if status != "通过":
        for name, item in groups.items():
            if item["result"] != "通过":
                issues.append(f"{name} {item.get('reason') or item['result']}")
    tests = [groups[name] for name in SUITES]
    ran = sum(g.get("ran", 0) for g in tests)
    required_count = sum(n for n, _ in SUITES.values())
    return {
        **snap.info,
        **policy,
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
        "blocked": sum(len(g.get("blocked", [])) for g in tests),
        "attempts": sum(g["attempts"] for g in groups.values()),
        "notStartedGroups": [k for k, g in groups.items() if not g["attempts"]],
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
        or (rev and not re.fullmatch(r"[0-9a-fA-F]{7,64}|HEAD", rev))
        or (
            os.getenv("VERIFY_BASE")
            and (
                kind != "commit"
                or not re.fullmatch("[a-f0-9]{40}", os.environ["VERIFY_BASE"])
            )
        )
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
    result.setdefault(
        "snapshot", kind if kind in ("worktree", "staged", "commit") else "未知"
    )
    resources = result.get("groups", {}).get("resources", {})
    result["entries"] = resources.get("entries")
    result["declared"] = resources.get("declared")
    if "groups" not in result:
        total = sum(count for count, _ in SUITES.values())
        result.update(
            required=total,
            ran=0,
            passed=0,
            failed=0,
            skipped=0,
            blocked=0,
            notStarted=total,
            attempts=0,
            blockedGroups=list(GROUPS) if result["result"] == "阻塞" else [],
            notStartedGroups=list(GROUPS),
        )
    return emit("verify", result)


if __name__ == "__main__":
    sys.exit(main())
