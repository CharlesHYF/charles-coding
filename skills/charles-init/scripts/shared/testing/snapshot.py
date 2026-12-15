"""固定工作区、暂存区和指定提交的普通文件输入。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .inventory import SKIP, scan
from .plan import digest, plan


def git(root, *args):
    return subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-C", str(root), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=30,
        env={
            "PATH": os.environ["PATH"],
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_OPTIONAL_LOCKS": "0",
        },
    ).stdout


@lru_cache(maxsize=8)
def fingerprint(path, identity):
    with open(path, "rb") as handle:
        h = hashlib.sha256()
        for block in iter(lambda: handle.read(131072), b""):
            h.update(block)
        return h.hexdigest()


def tools(node):
    result = {}
    for name, path in (
        ("python", sys.executable),
        ("node", shutil.which("node") if node else None),
    ):
        if path and Path(path).is_absolute():
            st = os.stat(path)
            identity = (
                st.st_dev,
                st.st_ino,
                st.st_size,
                st.st_mtime_ns,
                st.st_ctime_ns,
            )
            result[name] = [path, fingerprint(path, identity)]
    return result


def object_files(root, kind, revision):
    if not (root / ".git").exists() or git(root, "rev-parse", "--show-prefix").strip():
        raise ValueError("需仓库根目录")
    if kind == "staged":
        if revision:
            raise ValueError("暂存区不能指定提交")
        raw = git(root, "ls-files", "--stage", "-z")
        base = (
            git(root, "rev-parse", "--verify", "HEAD").decode().strip()
            if git(root, "rev-parse", "--revs-only", "HEAD").strip()
            else None
        )
    elif kind == "commit" and re.fullmatch(r"HEAD|[a-f0-9]{40}|[a-f0-9]{64}", revision):
        base = (
            git(root, "rev-parse", "--verify", revision + "^{commit}").decode().strip()
        )
        raw = git(root, "ls-tree", "-r", "-z", base)
    else:
        raise ValueError("需完整提交号或 HEAD")
    entries = {}
    for record in raw.split(b"\0")[:-1]:
        header, name = record.split(b"\t", 1)
        mode, second, third = header.decode().split()
        path = name.decode()
        if mode not in ("100644", "100755") or (kind == "staged" and third != "0"):
            raise ValueError("不能还原链接、子模块或冲突")
        if any(x in {"", ".", ".."} or x.casefold() == ".git" for x in path.split("/")):
            raise ValueError("对象路径无效")
        parts = Path(path).parts
        if (
            SKIP.intersection(parts)
            or path.startswith(".charles/runs/")
            or path == ".charles/local.yaml"
            or parts[-1].startswith(".env")
            or Path(path).suffix in {".pem", ".p12", ".key"}
        ):
            continue
        entries[path] = (third if kind == "commit" else second, mode == "100755")
    return base, entries


def capture(root, request):
    kind = request.get("candidate", "worktree")
    revision = request.get("revision", "")
    if kind == "worktree":
        if revision:
            raise ValueError("工作区不能指定提交")
        files, _, gaps = scan(root)
        if gaps:
            raise ValueError("无法固定工作区")
        base = None
        index = None
        if (root / ".git").exists():
            base = git(root, "rev-parse", "--revs-only", "HEAD").decode().strip()
            index = digest(git(root, "ls-files", "--stage", "-z").hex())
        return {
            "kind": kind,
            "base": base,
            "index": index,
            "files": digest(files),
        }, files
    base, entries = object_files(root, kind, revision)
    return {"kind": kind, "base": base, "files": digest(entries)}, entries


@dataclass
class Snapshot:
    root: Path
    request: dict
    identity: dict
    content: dict
    runtime: dict
    report: dict

    def current(self):
        try:
            return self.unchanged()
        except (OSError, ValueError, subprocess.SubprocessError):
            return False

    def unchanged(self):
        return self.identity == capture(self.root, self.request)[
            0
        ] and self.runtime == tools("node" in self.runtime)

    def copy(self, target):
        target.mkdir()
        for name, (body, executable) in self.content.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(body)
            path.chmod(0o700 if executable else 0o600)
        if digest(scan(target)[0]) != self.report["inputs"]:
            raise ValueError("执行副本不一致")


def prepare(root, request):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("项目目录无效")
    root = root.resolve()
    if Path(tempfile.gettempdir()).resolve().is_relative_to(root):
        raise ValueError("临时目录须在项目外")
    if (
        request.get("intent") not in {"run", "add", "delivery"}
        or request.get("noWrite")
        or not request.get("authority")
        or not {"collect", "test"}.issubset(request.get("allow", []))
    ):
        raise ValueError("只读请求请使用 V01")
    identity, entries = capture(root, request)
    content = {}
    for name, (value, mode) in entries.items():
        if identity["kind"] == "worktree":
            with os.fdopen(
                os.open(root / name, os.O_RDONLY | os.O_NOFOLLOW), "rb"
            ) as handle:
                body = handle.read()
            if hashlib.sha256(body).hexdigest() != value:
                raise ValueError("快照变化")
        else:
            body = git(root, "cat-file", "blob", value)
        content[name] = (body, mode)
    runtime = tools(
        any(
            k.endswith(
                ("package.json", ".js", ".cjs", ".mjs", "Makefile", ".sh", ".yaml")
            )
            for k in content
        )
    )
    args = {k: v for k, v in request.items() if k != "revision"}
    args["runtime"] = digest(runtime)
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "source"
        files = {k: [hashlib.sha256(b).hexdigest(), x] for k, (b, x) in content.items()}
        snap = Snapshot(
            root, request, identity, content, runtime, {"inputs": digest(files)}
        )
        snap.copy(target)
        report = plan(target, args, origin=root)
    for row in report["suites"]:
        if identity["kind"] != "worktree":
            row["gaps"].remove("须独立还原候选后重新盘点")
            if row["selected"] and not row["gaps"] and not report["gaps"]:
                row["status"] = "待隔离预检"
    report["snapshot"] = identity
    report["planDigest"] = digest(
        {k: v for k, v in report.items() if k != "planDigest"}
    )
    snap.report = report
    return snap
