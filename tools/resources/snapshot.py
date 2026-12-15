"""在内存读取 Git 基点，供 B01 重新计算归属。预览不创建检出或缓存。"""

import hashlib
import json
import os
import stat
import subprocess
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Any

from .checks import check_tree
from .manifest import require


def encode(value: Any) -> bytes:
    """使用带边界的有序 JSON，避免字段拼接歧义。"""
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(root: Path, *args: str, stdin: bytes = b"") -> bytes:
    result = subprocess.run(
        ["git", "--no-optional-locks", *args],
        cwd=root,
        env={
            **os.environ,
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_TERMINAL_PROMPT": "0",
        },
        check=False,
        capture_output=True,
        timeout=30,
        input=stdin,
    )
    require(result.returncode == 0, f"无法核实 Git 对象或工作区 · {args[0]}")
    return result.stdout


def identity(root: Path) -> dict[str, str]:
    """同名分支不能跨检出、基点或工作区共享事务。"""
    top, head, branch = git(
        root, "rev-parse", "--show-toplevel", "HEAD", "--abbrev-ref", "HEAD"
    ).splitlines()
    require(
        Path(os.fsdecode(top)).resolve() == root, "构建必须以 Git 工作区根目录为边界"
    )
    info = root.stat()
    return {
        "workspace": digest(encode([str(root), info.st_dev, info.st_ino])),
        "head": head.decode(),
        "branch": branch.decode(),
    }


@dataclass(frozen=True)
class GitPath:
    """B01 所需的只读路径操作。树和文件均只取自同一提交。"""

    tree: dict[str, tuple[int, bytes]]
    path: PurePosixPath = field(default_factory=PurePosixPath)

    def __truediv__(self, name: str) -> "GitPath":
        return GitPath(self.tree, self.path / name)

    def relative_to(self, base: "GitPath") -> PurePosixPath:
        return self.path.relative_to(base.path)

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def suffix(self) -> str:
        return self.path.suffix

    def exists(self) -> bool:
        return str(self.path) in self.tree

    def iterdir(self) -> list["GitPath"]:
        return [
            GitPath(self.tree, PurePosixPath(p))
            for p in self.tree
            if p != "." and PurePosixPath(p).parent == self.path
        ]

    def __lt__(self, other: "GitPath") -> bool:
        return self.path < other.path

    def is_dir(self) -> bool:
        return stat.S_ISDIR(self.stat().st_mode)

    def is_file(self) -> bool:
        return stat.S_ISREG(self.stat().st_mode)

    def is_symlink(self) -> bool:
        return False  # check_tree 在创建虚拟树前已经拒绝全部链接

    def stat(self) -> os.stat_result:
        if not self.exists():
            raise FileNotFoundError(str(self.path))
        return os.stat_result((self.tree[str(self.path)][0],) + (0,) * 9)

    lstat = stat

    def read_bytes(self) -> bytes:
        require(self.is_file(), f"基点不是文件 {self.path}")
        return self.tree[str(self.path)][1]


def committed(root: Path, head: str) -> GitPath:
    """先查原始路径与模式，按对象读取，避免磁盘折叠名称或执行检出过滤器。"""
    raw = git(
        root,
        "ls-tree",
        "-rz",
        head,
        "--",
        "packaging",
        "standards",
        "skills",
        "LICENSE",
        ".charles-coding",
    )
    rows = []
    for record in raw.split(b"\0"):
        if record:
            meta, path = record.split(b"\t", 1)
            mode, _, oid = meta.decode().split()
            require(not path.startswith(b".charles-coding"), "本地记录不得来自 Git")
            rows.append((path.decode(), mode, oid))
    check_tree([(p, m) for p, m, _ in rows])
    tree = {".": (stat.S_IFDIR, b"")}
    blobs = BytesIO(
        git(
            root,
            "cat-file",
            "--batch",
            stdin=b"".join(oid.encode() + b"\n" for _, _, oid in rows),
        )
    )
    for path, mode, oid in rows:
        for parent in PurePosixPath(path).parents:
            tree[str(parent)] = (stat.S_IFDIR, b"")
        header = blobs.readline().split()
        require(
            len(header) == 3 and header[:2] == [oid.encode(), b"blob"],
            f"缺少基点对象 {path}",
        )
        tree[path] = (int(mode, 8), blobs.read(int(header[2])))
        require(blobs.read(1) == b"\n", f"基点对象不完整 {path}")
    return GitPath(tree)
