"""在获准的外部私有目录追加脱敏事件，恢复只做事实核对。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import fcntl
import json
import os
import re
import tempfile
from pathlib import Path

from .plan import digest

SECRET = re.compile(
    r"(?i)(?:authorization|bearer|password|passwd|secret|token|api[_-]?key|cookie|credential|ghp_|github_pat_|sk-|://[^/\s]+@)"
)


def safe(value):
    if isinstance(value, dict):
        return {
            safe(k): ("[已隐藏]" if SECRET.search(k) else safe(v))
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [safe(v) for v in value]
    if isinstance(value, str) and SECRET.search(value):
        return "已隐藏-" + digest(value)[:16]
    return value


def directory(storage, root, task, run):
    parent = Path(storage)
    if (
        not parent.is_absolute()
        or parent.resolve() != parent
        or not parent.is_dir()
        or parent.is_relative_to(root.resolve())
        or parent.stat().st_uid != os.getuid()
        or parent.stat().st_mode & 0o077
        or not re.fullmatch("[0-9a-f]{32}", run)
    ):
        raise ValueError("需获准的仓库外私有目录")
    return parent / (digest(task) + "-" + run)


class Journal:
    def __init__(self, path):
        self.path = path
        self.seq = 0
        self.previous = ""
        self.states = {}

    def __enter__(self):
        self.path.mkdir(mode=0o700)
        self.file = (self.path / "events").open("xb")
        fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return self

    def __exit__(self, *args):
        self.file.close()

    def append(self, event, record):
        self.seq += 1
        entry = safe(
            {
                "seq": self.seq,
                "event": event,
                "record": record,
                "previous": self.previous,
            }
        )
        self.previous = digest(entry)
        self.file.write(json.dumps(entry, ensure_ascii=False).encode() + b"\n")
        self.file.flush()
        os.fsync(self.file.fileno())
        update(self.states, event, entry["record"])
        with tempfile.NamedTemporaryFile(dir=self.path, delete=False) as handle:
            handle.write(
                json.dumps(
                    {"seq": self.seq, "last": self.previous, "states": self.states}
                ).encode()
            )
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(handle.name, self.path / "summary")
        fd = os.open(self.path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def update(states, event, record):
    if event == "计划":
        states.update(dict.fromkeys(record["selected"], "未启动"))
    elif event in ("分配意图", "启动意图", "运行中", "结果", "清理"):
        states[record["id"]] = (
            "已完成"
            if event == "清理" and record["clean"] and record.get("exit") is not None
            else "结果未知"
        )


def recover(storage, root, task, run, current):
    path = directory(storage, root, task, run)
    if (
        path.is_symlink()
        or path.stat().st_uid != os.getuid()
        or path.stat().st_mode & 0o077
    ):
        raise ValueError("记录归属未知")
    states = {}
    previous = ""
    seen = {}
    retries = []
    valid = False
    consistent = False
    with os.fdopen(
        os.open(path / "events", os.O_RDONLY | os.O_NOFOLLOW), "rb"
    ) as handle:
        fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
        try:
            for raw in handle:
                if not raw.endswith(b"\n"):
                    raise ValueError
                row = json.loads(raw)
                seq = row["seq"]
                if seen.get(seq) == digest(row):
                    continue
                if seq != len(seen) + 1 or row["previous"] != previous:
                    raise ValueError
                seen[seq] = previous = digest(row)
                event, record = row["event"], row["record"]
                if seq == 1:
                    if (
                        event != "计划"
                        or record["run"] != run
                        or record["task"] != safe(task)
                    ):
                        raise ValueError
                    valid = record["planDigest"] == current
                elif event == "计划":
                    raise ValueError
                update(states, event, record)
                if event == "重试登记":
                    retries.append(record)
                if event == "结束":
                    retries = record["retries"]
            with os.fdopen(
                os.open(path / "summary", os.O_RDONLY | os.O_NOFOLLOW)
            ) as summary:
                last = json.load(summary)
            consistent = bool(
                seen and last == {"seq": len(seen), "last": previous, "states": states}
            )
        except (ValueError, KeyError, TypeError, OSError):
            consistent = False
    if not consistent:
        states = dict.fromkeys(states, "结果未知")
    return {
        "task": safe(task),
        "state": states,
        "retries": retries,
        "intact": consistent,
        "valid": consistent and valid,
        "remaining": [k for k, v in states.items() if v == "未启动"]
        if valid and consistent
        else [],
        "full": False,
    }
