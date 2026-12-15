"""B02 文件事务。一个原子状态文件同时承担意图日志和已确认的本地归属。"""

import base64
import json
import os
import stat
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from .checks import parts
from .manifest import KINDS, Invalid, Row, require
from .resolve import NAMES
from .snapshot import digest, encode, identity

STATE = ".charles-coding/b02.json"
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


@contextmanager
def lock(root: Path) -> Iterator[None]:
    """对工作区目录本身取锁，不创建锁文件。"""
    import fcntl

    fd = os.open(root, DIR_FLAGS)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise Invalid("工作区已有构建操作") from exc
        yield
    finally:
        os.close(fd)


def managed(path: str) -> None:
    fields = parts(path)
    require(
        len(fields) >= 5
        and fields[0] == "skills"
        and fields[1] in NAMES
        and fields[2] in KINDS.values()
        and fields[3] == "shared",
        f"非受管目标 {path}",
    )


@contextmanager
def parent_fd(root: Path, path: str, create: bool = False) -> Iterator[int]:
    """逐级固定真实目录，拒绝写入链接目标。"""
    fd = os.open(root, DIR_FLAGS)
    try:
        for component in parts(path)[:-1]:
            try:
                child = os.open(component, DIR_FLAGS, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                os.mkdir(component, 0o700 if path == STATE else 0o755, dir_fd=fd)
                os.fsync(fd)
                child = os.open(component, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _read(fd: int, name: str) -> tuple[bytes, int] | None:
    try:
        raw = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    except FileNotFoundError:
        return None
    with os.fdopen(raw, "rb") as stream:
        meta = os.fstat(raw)
        require(
            stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, "目标不是独立普通文件"
        )
        return stream.read(), stat.S_IMODE(meta.st_mode)


def read(root: Path, path: str) -> tuple[bytes, int] | None:
    try:
        with parent_fd(root, path) as fd:
            return _read(fd, Path(path).name)
    except FileNotFoundError:
        return None


def signature(file: tuple[bytes, int] | None) -> Row | None:
    if file is None:
        return None
    data, mode = file
    return {"sha256": digest(data), "mode": mode, "size": len(data)}


def replace(
    root: Path,
    path: str,
    before: Row | None,
    file: tuple[bytes, int] | None,
    temporary: str | None = None,
) -> None:
    """临时文件留在忽略区，跨设备替换失败时禁止降级为直接覆盖。"""
    if path != STATE:
        managed(path)
    name = Path(path).name
    with (
        parent_fd(root, path, create=path == STATE and file is not None) as fd,
        parent_fd(root, STATE) as staging,
    ):
        tmp = temporary or ".b02-" + uuid4().hex
        created = False
        try:
            if file is not None:
                data, mode = file
                raw = os.open(
                    tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=staging
                )
                created = True
                with os.fdopen(raw, "wb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fchmod(raw, mode)
                    os.fsync(raw)
                require(_read(staging, tmp) == file, f"候选写入异常 {path}")
            with parent_fd(root, path) as live:
                require(
                    os.path.samestat(os.fstat(fd), os.fstat(live)), f"父目录改变 {path}"
                )
                require(signature(_read(fd, name)) == before, f"写前状态改变 {path}")
                if file is None:
                    os.unlink(name, dir_fd=fd)
                elif before is None and path != STATE:
                    # 新增项绝不覆盖最后一次检查后突然出现的文件。
                    os.link(
                        tmp,
                        name,
                        src_dir_fd=staging,
                        dst_dir_fd=fd,
                        follow_symlinks=False,
                    )
                    os.unlink(tmp, dir_fd=staging)
                    created = False
                else:
                    os.replace(tmp, name, src_dir_fd=staging, dst_dir_fd=fd)
                    created = False
                os.fsync(staging)
                os.fsync(fd)
                require(_read(fd, name) == file, f"写后校验失败 {path}")
        finally:
            if created:
                os.unlink(tmp, dir_fd=staging)


def _packed(record: Row) -> tuple[bytes, int]:
    return encode({"digest": digest(encode(record)), "record": record}), 0o600


def state(root: Path) -> Row:
    file = read(root, STATE)
    if file is None:
        return {}
    try:
        record = json.loads(file[0])["record"]
        require(
            isinstance(record, dict) and file == _packed(record),
            "本地记录损坏或权限异常",
        )
        require(record.get("phase") in {"pending", "confirmed"}, "未知事务状态")
        return record
    except (TypeError, KeyError, ValueError) as exc:
        raise Invalid("本地记录损坏，请保留现场") from exc


def _save(root: Path, old: Row, new: Row) -> None:
    replace(
        root,
        STATE,
        signature(_packed(old)) if old else None,
        _packed(new) if new else None,
    )


def _original(step: Row) -> tuple[bytes, int] | None:
    before = step["before"]
    if before is None:
        return None
    data = base64.b64decode(step["backup"], validate=True)
    require(digest(data) == before["sha256"], "原件备份损坏")
    return data, before["mode"]


def _prepare_dirs(root: Path, path: str, created: Row) -> None:
    """记录本次实际新建的目录身份，供补偿时逆序检查。"""
    for folder in reversed(Path(path).parents):
        if len(folder.parts) < 3:
            continue
        with parent_fd(root, str(folder)) as fd:
            try:
                os.mkdir(folder.name, 0o755, dir_fd=fd)
            except FileExistsError:
                continue
            info = os.stat(folder.name, dir_fd=fd, follow_symlinks=False)
            created[str(folder)] = [info.st_dev, info.st_ino]
            os.fsync(fd)


def _remove_dirs(root: Path, created: Row, steps: list[Row]) -> None:
    for folder in sorted(created, key=lambda s: s.count("/"), reverse=True):
        require(
            len(parts(folder)) >= 3
            and any(step["path"].startswith(folder + "/") for step in steps),
            "恢复目录越界",
        )
        try:
            with parent_fd(root, folder) as fd:
                name = Path(folder).name
                info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                if [info.st_dev, info.st_ino] == created[folder] and not any(
                    (root / folder).iterdir()
                ):
                    os.rmdir(name, dir_fd=fd)
                    os.fsync(fd)
        except FileNotFoundError:
            continue


def _linked_candidate(root: Path, step: Row) -> None:
    """新增文件挂接成功、临时名尚未移除时，按意图和 inode 核实两者同源。"""
    if not step["started"] or step["before"] is not None:
        return
    tmp = step["temporary"]
    require(tmp.startswith(".b02-") and len(parts(tmp)) == 1, "暂存路径无效")
    with parent_fd(root, STATE) as staging:
        try:
            candidate = os.stat(tmp, dir_fd=staging, follow_symlinks=False)
        except FileNotFoundError:
            return
        if candidate.st_nlink != 2 or not stat.S_ISREG(candidate.st_mode):
            return
        with parent_fd(root, step["path"]) as fd:
            live = os.stat(Path(step["path"]).name, dir_fd=fd, follow_symlinks=False)
            require(os.path.samestat(candidate, live), "暂存文件归属不明")
            os.unlink(tmp, dir_fd=staging)
            os.fsync(staging)


def recover(root: Path, pending: Row) -> None:
    """遇到用户编辑时继续恢复独立项，但保留整个日志并明确报告冲突。"""
    require(
        pending["phase"] == "pending" and pending["context"] == identity(root),
        "未完成事务属于另一工作区、分支或基点",
    )
    steps = pending["steps"]
    for step in steps:
        managed(step["path"])
        _original(step)
    conflicts = []
    for step in reversed(steps):
        path = step["path"]
        _linked_candidate(root, step)
        current = signature(read(root, path))
        if current == step["before"]:
            continue
        if current != step["after"] or not step["started"]:
            conflicts.append(path)
            continue
        replace(root, path, current, _original(step))
    for step in steps:
        path = step["path"]
        if signature(read(root, path)) != step["before"] and path not in conflicts:
            conflicts.append(path)
    require(not conflicts, "恢复未完成，保留人工修改与备份 " + "、".join(conflicts))
    _remove_dirs(root, pending["created"], steps)
    _save(root, pending, pending["previous"])


def apply(
    root: Path,
    old: Row,
    new: Row,
    changes: dict[str, tuple[Row | None, tuple[bytes, int] | None]],
    check: Callable[[], None],
) -> None:
    """写入前持久化备份。整批确认以原子替换日志为界，旧状态随日志保留。"""
    steps = []
    for path, (expected, file) in changes.items():
        managed(path)
        original = read(root, path)
        require(signature(original) == expected, f"预检后目标变化 {path}")
        steps.append(
            {
                "path": path,
                "before": expected,
                "after": signature(file),
                "started": False,
                "temporary": ".b02-" + uuid4().hex,
                "backup": base64.b64encode(original[0]).decode() if original else None,
            }
        )
    pending = {
        "phase": "pending",
        "id": uuid4().hex,
        "previous": old,
        "context": new["context"],
        "next": digest(encode(new)),
        "steps": steps,
        "inputs": new["inputs"],
        "created": {},
    }
    check()
    try:
        _save(root, old, pending)
        for step in steps:
            check()
            previous = {
                **pending,
                "steps": [dict(s) for s in steps],
                "created": dict(pending["created"]),
            }
            if step["before"] is None:
                _prepare_dirs(root, step["path"], pending["created"])
            step["started"] = True
            _save(root, previous, pending)
            path = step["path"]
            replace(root, path, step["before"], changes[path][1], step["temporary"])
        check()
        for step in steps:
            require(
                signature(read(root, step["path"])) == step["after"],
                f"确认前内容变化 {step['path']}",
            )
        _save(root, pending, new)
    except Exception as exc:
        current = state(root)
        if current.get("phase") == "pending" and current["id"] == pending["id"]:
            recover(root, current)
            raise Invalid(f"构建失败，已恢复 · {type(exc).__name__}") from exc
        raise
