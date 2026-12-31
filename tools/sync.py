"""预检全部客户端并以可补偿的文件事务更新所选入口。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import base64
import fcntl
import json
import os
import sys
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

from .resources import transaction as tx
from .resources.build import run
from .resources.checks import local, parts
from .resources.manifest import require
from .resources.resolve import CURRENT, NAMES, resolve
from .resources.verification import compare

CLIENTS = ("agents", "codex", "claude", "cursor", "gemini", "trae", "rovodev")
INDEX = ".charles-coding.json"
PENDING = ".charles-coding.pending"


def aliases():
    """与单独安装的 mode 共用旧名解释，映射不参与写入目标选择。"""
    guide = Path(__file__).resolve().parents[1] / "standards/mode/03.md"
    result = {}
    for row in guide.read_text().split("### 旧名迁移提示")[-1].splitlines():
        if row.startswith("| charles-"):
            _, old, new, _ = row.split("|")
            old, new = old.strip(), new.strip()
            require(old not in result and new in (*NAMES, "公共规范"), "旧称映射异常")
            result[old] = new.removeprefix("charles-")
    require(len(result) == 17, "缺少旧称映射")
    return result


def targets(home, target=None):
    roots = (
        [Path(target).expanduser()]
        if target
        else [
            home / ("." + key) / "skills"
            for key in CLIENTS
            if (home / ("." + key)).is_dir()
        ]
    )
    result = set()
    for root in roots:
        require(
            root.is_absolute()
            and root.parent.is_dir()
            and not root.is_symlink()
            and (not root.exists() or root.is_dir()),
            f"无效目标 {root}",
        )
        result.add(root.resolve())
    require(result, "无客户端，请指定 TARGET 绝对路径")
    require(
        not any(x != y and x.is_relative_to(y) for x in result for y in result),
        "目标重叠",
    )
    return sorted(result)


def encode(value):
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n"
    ).encode(), 0o600


def validate(path):
    require(len(parts(path)) > 1 and path.split("/")[0] in NAMES, "清单路径越界")


def inventory(root):
    record = tx.read(root, INDEX)
    if not record:
        return None, {}, set()
    doc = json.loads(record[0])
    require(
        doc["target"] == str(root)
        and doc["format"] == "charles-coding"
        and encode(doc) == record,
        "受管清单被修改",
    )
    for name in doc["dirs"]:
        require(parts(name)[0] in NAMES, "目录越界")
        local(root, name, True)
    for path, expected in doc["files"].items():
        validate(path)
        require(
            expected and tx.signature(tx.read(root, path)) == expected,
            f"已手改或缺失 {root / path}",
        )
    return record, doc["files"], set(doc["dirs"])


def plan(root, packages, remove, selected):
    old, files, dirs = inventory(root)
    legacy = {
        k: v
        for k, v in aliases().items()
        if os.path.lexists(root / k) and not any(p.startswith(k + "/") for p in files)
    }
    changes = []
    previous = set(dirs)
    for name in selected:
        owned = {p for p in files if p.startswith(name + "/")}
        if not owned and os.path.lexists(root / name):
            if remove:
                continue
            raise ValueError(f"非受管同名入口 {root / name}")
        wanted = {} if remove else packages[name]
        for path in sorted(owned | wanted.keys()):
            validate(path)
            before = tx.read(root, path)
            after = wanted.get(path)
            if path in owned:
                require(
                    tx.signature(before) == files[path],
                    f"清单核对后已变化 {root / path}",
                )
            else:
                require(before is None, f"用户文件冲突 {root / path}")
            if before != after:
                changes.append((path, before, after))
            if after:
                files[path] = tx.signature(after)
                for parent in Path(path).parents:
                    if str(parent) != "." and not (root / parent).exists():
                        dirs.add(str(parent))
            else:
                files.pop(path, None)
    dirs = {d for d in dirs if any(p.startswith(d + "/") for p in files)}
    new = (
        encode(
            {
                "format": "charles-coding",
                "target": str(root),
                "dirs": sorted(dirs),
                "files": files,
            }
        )
        if files
        else None
    )
    if old != new:
        changes.append((INDEX, old, new))
    return (
        changes,
        sorted(dirs - previous),
        sorted(previous - dirs, reverse=True),
        legacy,
    )


def write(root, path, before, after):
    require(path in {INDEX, PENDING} or parts(path)[0] in NAMES, "写入路径越界")
    with tx.parent_fd(root, path) as fd:
        name = Path(path).name
        temp = ".charles-" + uuid4().hex
        if after:
            raw = os.open(
                temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, after[1], dir_fd=fd
            )
            with os.fdopen(raw, "wb") as handle:
                handle.write(after[0])
                handle.flush()
                os.fchmod(raw, after[1])
                os.fsync(raw)
        try:
            require(
                tx.signature(tx._read(fd, name)) == before,
                f"写入前目标改变 {root / path}",
            )
            if not after:
                os.unlink(name, dir_fd=fd)
            elif before is None:
                os.link(temp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
            else:
                os.replace(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
            os.fsync(fd)
        finally:
            if after:
                try:
                    os.unlink(temp, dir_fd=fd)
                except FileNotFoundError:
                    pass


def prune(root, dirs):
    for path in dirs:
        require(parts(path)[0] in NAMES, "目录越界")
        if (root / path).exists():
            folder = local(root, path, True)
            if not any(folder.iterdir()):
                folder.rmdir()


def marker(doc):
    return encode({"transaction": doc["transaction"], "targets": doc["targets"]})


def transition(roots, doc, pending, state):
    updated = encode({**doc, "state": state})
    write(roots[0], PENDING, tx.signature(pending), updated)
    return updated


def cleanup(roots, pending):
    """决议已落盘，任何清理中断都不能重新进入补偿。"""
    doc = json.loads(pending[0])
    key = "obsolete" if doc["state"] == "committed" else "created"
    if doc["state"] != "preparing":
        for root, dirs in zip(roots, doc[key], strict=True):
            prune(root, sorted(dirs, reverse=True))
    for root in roots[1:]:
        if tx.read(root, PENDING):
            write(root, PENDING, tx.signature(marker(doc)), None)
    write(roots[0], PENDING, tx.signature(pending), None)


def recover_batch(roots, preview):
    records = [tx.read(root, PENDING) for root in roots]
    if not any(records):
        return
    require(not preview, "存在中断事务，请先用原目标恢复")
    pending = records[0]
    require(pending is not None, "其他批次尚未完成，请用原目标恢复")
    doc = json.loads(pending[0])
    require(
        doc["targets"] == list(map(str, roots))
        and doc.get("state") in {"preparing", "active", "committed", "restored"},
        "恢复须使用原批次及匹配的同步器",
    )
    for record in records[1:]:
        require(
            record == marker(doc) or (record is None and doc["state"] != "active"),
            "批次标记缺失或不一致，保留现场",
        )
    if doc["state"] == "active":
        rollback(roots, pending)
    else:
        cleanup(roots, pending)


def rollback(roots, pending):
    doc = json.loads(pending[0])
    require(doc["targets"] == list(map(str, roots)), "恢复须使用同一批目标")
    failed = []
    for i, path, old, new in reversed(doc["changes"]):
        root = roots[i]
        if path != INDEX:
            validate(path)
        before = (base64.b64decode(old[0], validate=True), old[1]) if old else None
        current = tx.signature(tx.read(root, path))
        if current == tx.signature(before):
            continue
        if current != new:
            failed.append(str(root / path))
            continue
        write(root, path, new, before)
    require(not failed, "保留并发修改，待恢复 " + str(failed))
    for i, path, old, _ in doc["changes"]:
        original = (base64.b64decode(old[0], validate=True), old[1]) if old else None
        require(
            tx.read(roots[i], path) == original, f"原状态复核失败 {roots[i] / path}"
        )
    cleanup(roots, transition(roots, doc, pending, "restored"))


def apply(roots, plans, inject=lambda *_: None):
    changes = [(i, p, b, a) for i, (items, *_) in enumerate(plans) for p, b, a in items]
    if not changes:
        return
    changes.sort(key=lambda row: row[1] == INDEX)
    pending = encode(
        {
            "targets": list(map(str, roots)),
            "transaction": uuid4().hex,
            "state": "preparing",
            "obsolete": [row[2] for row in plans],
            "created": [row[1] for row in plans],
            "changes": [
                [
                    i,
                    p,
                    [base64.b64encode(b[0]).decode(), b[1]] if b else None,
                    tx.signature(a),
                ]
                for i, p, b, a in changes
            ],
        }
    )
    doc = json.loads(pending[0])
    write(roots[0], PENDING, None, pending)
    for root in roots[1:]:
        write(root, PENDING, None, marker(doc))
    pending = transition(roots, doc, pending, "active")
    try:
        for root, (_, dirs, _, _) in zip(roots, plans, strict=True):
            for path in dirs:
                with tx.parent_fd(root, path) as fd:
                    os.mkdir(Path(path).name, 0o755, dir_fd=fd)
        for i, path, before, after in changes:
            write(roots[i], path, tx.signature(before), after)
            inject(roots[i], path)
        for i, path, _, after in changes:
            require(
                tx.read(roots[i], path) == after, f"提交时目标改变 {roots[i] / path}"
            )
        require(
            all(tx.read(root, PENDING) == marker(doc) for root in roots[1:]),
            "批次标记发生变化",
        )
    except (Exception, KeyboardInterrupt):
        recover_batch(roots, False)
        raise
    cleanup(roots, transition(roots, doc, pending, "committed"))


def sync(
    roots, packages, *, preview=False, remove=False, skill=None, inject=lambda *_: None
):
    with ExitStack() as stack:
        if not preview:
            for parent in sorted({p.parent for p in roots}):
                fd = os.open(parent, tx.DIR_FLAGS)
                stack.callback(os.close, fd)
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        recover_batch(roots, preview)
        selected = sorted(NAMES if remove else packages)
        if skill:
            require(skill in selected, "未知入口")
            selected = [skill]
        plans = [plan(root, packages, remove, selected) for root in roots]
        if not preview:
            created = []
            try:
                for root, (items, *_) in zip(roots, plans, strict=True):
                    if any(row[0] for row in plans) and not root.exists():
                        root.mkdir()
                        created.append(root)
                if any(row[0] for row in plans):
                    apply(roots, plans, inject)
            finally:
                for root in created:
                    if not any(root.iterdir()):
                        root.rmdir()
        return [
            {
                "target": str(root),
                "legacy": legacy,
                "changes": [
                    [p, "新增" if b is None else "删除" if a is None else "更新"]
                    for p, b, a in items
                ],
                "unchanged": [
                    n
                    for n in selected
                    if not any(p.startswith(n + "/") for p, _, _ in items)
                    and (root / n).is_dir()
                ],
            }
            for root, (items, _, _, legacy) in zip(roots, plans, strict=True)
        ]


def main():
    repo = Path(__file__).resolve().parents[1]
    operation = sys.argv[1]
    env = os.environ
    preview = operation == "preview"
    remove = operation == "uninstall" or preview and env.get("ACTION") == "uninstall"
    target = env.get("TARGET")
    all_targets = env.get("ALL")
    require(not env.get("ACTION") or preview and remove, "ACTION 仅预览卸载可用")
    require(
        not all_targets or all_targets == "1" and remove and not target, "ALL 参数冲突"
    )
    roots = targets(Path.home(), target)
    require(
        not any(
            root.is_relative_to(repo) or repo.is_relative_to(root) for root in roots
        ),
        "目标与仓库重叠",
    )
    packages = {}
    if not remove:
        require(
            target or len([s for s in CURRENT.minimum.values() if s == "可试用"]) == len(CURRENT.minimum),
            "试用集合只支持 TARGET",
        )
        if not preview:
            run(repo, CURRENT, "build")
            require(compare(repo, CURRENT)["result"] == "通过", "构建校验失败")
        for name, items in resolve(repo, CURRENT).items():
            packages[name] = {
                name + "/" + path: (
                    local(repo, row["source"]).read_bytes(),
                    0o755 if row["executable"] else 0o644,
                )
                for path, row in items.items()
            }
    preview = preview or bool(remove and not target and not all_targets)
    rows = sync(roots, packages, preview=preview, remove=remove, skill=env.get("SKILL"))
    print(
        json.dumps(
            {
                "result": "通过",
                "preview": preview,
                "targets": rows,
                "written": 0 if preview else sum(len(row["changes"]) for row in rows),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        print(json.dumps({"result": "失败", "reason": str(exc)}, ensure_ascii=False))
        sys.exit(1)
