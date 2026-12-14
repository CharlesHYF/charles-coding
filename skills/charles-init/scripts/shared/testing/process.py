"""按本次子进程归属监控、终止和清理测试执行区。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import errno
import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

SILENCE = 120
HERE = Path(__file__).resolve().parent


def command(leaf, runtime):
    if leaf == ["node", "--test"]:
        return [
            runtime["node"][0],
            "--test",
            "--test-reporter=" + str(HERE / "node_reporter.mjs"),
        ]
    if leaf[0] in ("touch", "exit"):
        return (
            ["/usr/bin/touch", leaf[1]]
            if leaf[0] == "touch"
            else ["/bin/sh", "-c", 'exit "$1"', "diagnostic", leaf[1]]
        )
    if leaf[0] in ("python", "python3") and leaf[1:3] == ["-m", "unittest"]:
        return [
            runtime["python"][0],
            "-I",
            "-B",
            str(HERE / "unittest_worker.py"),
            "tests" if "-s" in leaf else ".",
        ]
    raise ValueError("入口未核实")


def supervise(proc, out, err, stop, deadline, record, emit):
    # 在回收直接子进程之前保留组长身份，避免向已复用的组号发信号。
    last = time.monotonic()
    size = (0, 0)
    try:
        emit("运行中", record)
        while not os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT):
            now = time.monotonic()
            if stop() or now >= deadline:
                record["stop"] = "超时" if now >= deadline else "取消"
                break
            seen = (out.tell(), err.tell())
            if seen != size:
                size, last = seen, now
            if now - last >= SILENCE:
                record["checks"].append(
                    {"alive": True, "eventsBytes": size[0], "logBytes": size[1]}
                )
                last = now
            if sum(size) > 8 * 1024 * 1024:
                record["stop"] = "日志超限"
                break
            time.sleep(0.02)
    except KeyboardInterrupt:
        record["stop"] = "取消"
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            # macOS 对仅剩僵尸组长的组返回 EPERM，回收后再次确认。
            pass
        record["exit"] = proc.wait(timeout=3)
        # 这里只探测残留，不再向已回收的进程号发信号。
        for _ in range(50):
            try:
                os.killpg(proc.pid, 0)
            except ProcessLookupError:
                record["groupGone"] = True
                break
            except PermissionError:
                # 子进程被系统回收前同样可能只剩僵尸，不能提前认定清理成功。
                pass
            time.sleep(0.02)


def read_result(out, err, record):
    err.seek(0)
    record["logDigest"] = hashlib.sha256(err.read(8 * 1024 * 1024)).hexdigest()
    out.seek(0)
    try:
        if os.fstat(out.fileno()).st_size > 8 * 1024 * 1024:
            raise ValueError
        events = [json.loads(line) for line in out]
        if not all(
            isinstance(e, list) and len(e) == 2 and all(isinstance(v, str) for v in e)
            for e in events
        ):
            raise ValueError
    except (ValueError, RecursionError):
        events = []
    record["events"] = events
    found = [key for kind, key in events if kind in {"found", "parameter"}]
    passed = [key for kind, key in events if kind == "pass"]
    if record.get("stop"):
        return record["stop"]
    if record["exit"] or any(
        k in {"failure", "error", "unexpectedSuccess"} for k, _ in events
    ):
        return "失败"
    if not events or events[-1] != ["end", ""]:
        return "证据不足"
    if not found and not any(k in {"skip", "todo"} for k, _ in events):
        return "未执行"
    if (
        not passed
        or sorted(found) != sorted(passed)
        or len(set(found)) != len(found)
        or any(k in {"skip", "todo", "expectedFailure"} for k, _ in events)
    ):
        return "未完成"
    return "通过"


def run_leaf(snap, row, leaf, deadline, stop, record, emit):
    record.update(groupGone=True, checks=[], clean=False, status="阻塞", events=[])
    started = time.monotonic()
    try:
        workspace = Path(tempfile.mkdtemp(prefix="charles-test-"))
    except OSError as exc:
        record.update(clean=True, reason=type(exc).__name__)
        return
    owner = workspace.stat()
    record["resource"] = {
        "path": str(workspace),
        "device": owner.st_dev,
        "inode": owner.st_ino,
    }
    try:
        emit("已分配", record)
        home = workspace / "home"
        home.mkdir()
        project = workspace / "project"
        snap.copy(project)
        cwd = project / row["cwd"]
        env = {
            "HOME": str(home),
            "TMPDIR": str(home),
            "PATH": "/usr/bin:/bin",
            "LANG": "C",
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        args = command(leaf, snap.runtime)
        with (
            tempfile.TemporaryFile(dir=home) as out,
            tempfile.TemporaryFile(dir=home) as err,
        ):
            if stop() or not snap.current() or time.monotonic() >= deadline:
                record["status"] = (
                    "取消"
                    if stop()
                    else "失效"
                    if time.monotonic() < deadline
                    else "超时"
                )
                return
            emit("启动意图", record)
            if stop() or not snap.current():
                record["status"] = "取消" if stop() else "失效"
                return
            try:
                proc = subprocess.Popen(
                    args,
                    cwd=cwd,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=err,
                    start_new_session=True,
                )
            except OSError as exc:
                if exc.errno == errno.EAGAIN:
                    record["transient"] = "spawn-eagain"
                raise
            record.update(
                pid=proc.pid,
                pgid=proc.pid,
                groupGone=False,
                started=time.time_ns(),
                status="结果未知",
            )

            supervise(proc, out, err, stop, deadline, record, emit)
            record["status"] = read_result(out, err, record)
            if leaf[0] == "touch":
                record["marker"] = (cwd / leaf[1]).is_file()
            emit("结果", record)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        record["reason"] = type(exc).__name__
    finally:
        record["seconds"] = round(time.monotonic() - started, 4)
        try:
            if record["groupGone"] and os.path.samestat(workspace.lstat(), owner):
                shutil.rmtree(workspace)
                record["clean"] = not os.path.lexists(workspace)
        except OSError:
            pass
        emit("清理", record)
