"""在明确批准后接入独立模板文件。混合内容仅维护明确标记的区块。"""

import argparse
import base64
import fcntl
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

INDEX = ".charles/managed.yaml"
MIXED = {
    "AGENTS.md": ("<!-- charles:begin -->", "<!-- charles:end -->"),
    ".gitignore": ("# charles:begin", "# charles:end"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def path(root, key):
    if (
        not key
        or any(x in ("", ".", "..", ".git") for x in key.split("/"))
        or "\\" in key
    ):
        raise ValueError("路径越界")
    target = root
    for part in key.split("/"):
        target = target / part
        if target.is_symlink():
            raise ValueError("拒绝链接 " + key)
    return target


def read(file):
    if not file.exists():
        return None
    if not file.is_file() or file.stat().st_nlink != 1:
        raise ValueError("非独立文件")
    return [base64.b64encode(file.read_bytes()).decode(), file.stat().st_mode & 0o777]


def raw(state):
    return base64.b64decode(state[0], validate=True)


def inventory(root):
    state = read(path(root, INDEX))
    records = json.loads(raw(state)) if state else {}
    if not isinstance(records, dict):
        raise TypeError("无效归属记录")
    for key, value in records.items():
        path(root, key)
        if key == INDEX or not re.fullmatch(r"(?:block:)?[0-9a-f]{64}", value):
            raise ValueError("损坏的归属记录")
    return state, records


def project_fields(data, desired, old, mode):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("项目配置字段重复")
        return obj

    def encode(item):
        return (json.dumps(item, indent=2, allow_nan=False) + "\n").encode()

    current = json.loads(data, object_pairs_hook=unique)
    template = json.loads(raw(desired), object_pairs_hook=unique)
    if not isinstance(current, dict) or not isinstance(template, dict):
        raise TypeError("配置格式待核对")
    managed = {k: current[k] for k in template if k in current}
    if not old or set(managed) != set(template) or digest(encode(managed)) != old:
        raise ValueError("项目配置未登记或受管字段已手改")
    if managed == template:
        return [base64.b64encode(data).decode(), mode], old
    return [base64.b64encode(encode(current | template)).decode(), mode], digest(
        encode(template)
    )


def merge(key, current, desired, old):
    if current is None:
        if old:
            raise ValueError("已登记的文件缺失")
        return desired, digest(raw(desired))
    data = raw(current)
    if old and digest(data) == old:
        return [desired[0], current[1]], digest(raw(desired))
    if key == ".charles/project.yaml":
        return project_fields(data, desired, old, current[1])
    if key not in MIXED or (old and not old.startswith("block:")):
        raise ValueError("非受管或文件已手改")
    begin, end = MIXED[key]
    text = data.decode()
    section = begin + "\n" + raw(desired).decode().rstrip() + "\n" + end
    if begin in section[len(begin) :] or end in section[: -len(end)]:
        raise ValueError("模板包含嵌套标记")
    if old:
        if (
            text.count(begin) != 1
            or text.count(end) != 1
            or text.index(begin) >= text.index(end)
        ):
            raise ValueError("区块损坏")
        left, right = text.index(begin), text.index(end) + len(end)
        if "block:" + digest(text[left:right].encode()) != old:
            raise ValueError("区块已手改")
        text = text[:left] + section + text[right:]
    elif begin in text or end in text:
        raise ValueError("现有区块缺少归属")
    else:
        text += ("" if text.endswith("\n") else "\n") + section + "\n"
    return [base64.b64encode(text.encode()).decode(), current[1]], "block:" + digest(
        section.encode()
    )


def plan(root, template, keys):
    if not keys or set(keys) & {INDEX} or len(keys) != len(set(keys)):
        raise ValueError("请选择独立文件")
    if template.is_symlink() or template.resolve() == root.resolve():
        raise ValueError("需要独立模板")
    original, managed = inventory(root)
    _, approved = inventory(template)
    changes = {}
    conflicts = {}
    for key in sorted(keys):
        if key.startswith(".charles/") and key != ".charles/project.yaml":
            raise ValueError("不可接管管理状态")
        incoming = read(path(template, key))
        if not incoming or approved.get(key) != digest(raw(incoming)):
            raise ValueError("模板未登记或变化 " + key)
        before = read(path(root, key))
        try:
            after, managed[key] = merge(key, before, incoming, managed.get(key))
        except (ValueError, TypeError) as exc:
            conflicts[key] = str(exc)
            continue
        if before != after:
            changes[key] = [before, after]
    if changes:
        content = (json.dumps(managed, sort_keys=True, indent=2) + "\n").encode()
        changes[INDEX] = [
            original,
            [base64.b64encode(content).decode(), original[1] if original else 0o644],
        ]
    record = {
        "root": str(root),
        "changes": changes,
        "conflicts": conflicts,
        "selection": sorted(keys),
    }
    return record, digest(json.dumps(record, sort_keys=True).encode())


def replace(root, key, before, after):
    file = path(root, key)
    if read(file) != before:
        raise ValueError("现场变化 " + key)
    if not after:
        file.unlink()
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=file.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(raw(after))
        os.fchmod(stream.fileno(), after[1])
        stream.flush()
        os.fsync(stream.fileno())
    try:
        if read(path(root, key)) != before:
            raise ValueError("并发修改 " + key)
        if before:
            os.replace(temp, file)
        else:
            os.link(temp, file)
    finally:
        temp.unlink(missing_ok=True)
    if read(file) != after:
        raise ValueError("写入验证失败 " + key)


def apply(root, template, keys, approval, backup, *, restore=False):
    root = root.resolve(strict=True)
    if (
        not backup.is_absolute()
        or backup.resolve().is_relative_to(root)
        or backup.is_symlink()
    ):
        raise ValueError("请选择项目外备份")
    lock = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if restore:
            record = json.loads(backup.read_text())
            actual = digest(json.dumps(record, sort_keys=True).encode())
        else:
            record, actual = plan(root, template, keys)
        if actual != approval or record["root"] != str(root) or record["conflicts"]:
            raise ValueError("未批准当前计划或存在冲突")
        changes = record["changes"]
        if not changes:
            return
        if not restore:
            with open(
                backup, "x", opener=lambda name, flags: os.open(name, flags, 0o600)
            ) as stream:
                json.dump(record, stream)
                stream.flush()
                os.fsync(stream.fileno())
            completed = []
            try:
                for key, (old, new) in changes.items():
                    replace(root, key, old, new)
                    completed.append(key)
            except (OSError, ValueError, KeyboardInterrupt):
                for item in reversed(completed):
                    before, after = changes[item]
                    if read(path(root, item)) == after and before != after:
                        replace(root, item, after, before)
                raise
        else:
            for key, (old, new) in changes.items():
                if read(path(root, key)) not in (old, new):
                    raise ValueError("保留后续修改 " + key)
            for key, (old, new) in reversed(changes.items()):
                if read(path(root, key)) == new:
                    replace(root, key, new, old)

    finally:
        os.close(lock)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("--template", type=Path)
    cli.add_argument("--file", action="append", default=[])
    cli.add_argument("--approve")
    cli.add_argument("--backup", type=Path)
    cli.add_argument("--restore", action="store_true")
    args = cli.parse_args()
    root = args.root.resolve(strict=True)
    if not args.restore and not args.template:
        cli.error("缺模板目录")
    if args.approve and args.backup:
        apply(
            root,
            args.template,
            args.file,
            args.approve,
            args.backup,
            restore=args.restore,
        )
    elif args.restore or args.approve or args.backup:
        cli.error("须同时指定批准摘要和备份")
    else:
        data, identity = plan(root, args.template, args.file)
        print(
            json.dumps(
                {
                    "digest": identity,
                    "changes": list(data["changes"]),
                    "conflicts": data["conflicts"],
                },
                ensure_ascii=False,
            )
        )
        raise SystemExit(2 if data["conflicts"] else 0)
