"""B02 对整个范围做三方比较。预览与应用共享一个计划，源文件永远只读。"""

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path

from . import transaction as tx
from .checks import MissingParser, Paths, local
from .manifest import KINDS, Invalid, Row, parse, require
from .resolve import PLANNING, Scope, resolve
from .snapshot import GitPath, committed, digest, encode, identity


def _shared(path: str) -> bool:
    pieces = path.split("/")
    return (
        len(pieces) >= 5
        and pieces[0] == "skills"
        and pieces[2] in KINDS.values()
        and pieces[3] == "shared"
    )


def inputs(root: Path | GitPath, scope: Scope) -> Row:
    """将私有文件计入包摘要，但只给共享副本建立写入候选。"""
    plans = resolve(root, scope)
    resources = {}
    content = []
    for name, items in plans.items():
        for path, item in items.items():
            target = f"skills/{name}/{path}"
            content.append([target, "file", item["executable"], item["sha256"]])
            if _shared(target):
                resources[target] = item
    manifest = local(root, "packaging/skills.json").read_bytes()
    return {
        "files": resources,
        "count": len(plans),
        "size": sum(i["size"] for p in plans.values() for i in p.values()),
        "body": sum(p["SKILL.md"]["size"] for p in plans.values()),
        "content": digest(encode(sorted(content))),
        "plan": digest(encode(plans)),
        "inputs": digest(encode([digest(manifest), plans])),
    }


def _expected(items: dict[str, Row]) -> dict[str, Row]:
    return {
        p: {
            "sha256": i["sha256"],
            "size": i["size"],
            "mode": 0o755 if i["executable"] else 0o644,
        }
        for p, i in items.items()
    }


def baseline(root: Path, head: str, scope: Scope) -> tuple[Row, Row]:
    """仅从检出提交推导旧副本，不能把现场 shared 目录当作归属声明。"""
    base = committed(root, head)
    actual = {
        p: tx.signature((data, mode & 0o777))
        for p, (mode, data) in base.tree.items()
        if _shared(p) and mode & 0o100000
    }
    if "packaging/skills.json" not in base.tree:
        require(
            not any(p.startswith("skills/") for p in base.tree), "基点有入口但缺少清单"
        )
        return {"files": {}, "plan": None, "size": 0}, {}
    entries = parse((base / "packaging/skills.json").read_bytes())["entries"]
    for name, row in entries.items():
        require(
            name in scope.minimum
            and (
                name in scope.changes
                or row["state"] == "规划"
                or row["state"] == scope.minimum[name]
                or (row["state"] == "可试用" and scope.minimum[name] == "可发布")
            ),
            f"未获准移除或降级 {name}",
        )
    previous = Scope(
        {n: e["state"] for n, e in entries.items()},
        {n: e["changeRef"] for n, e in entries.items() if "changeRef" in e},
        scope.checks,
        scope.team_hashes,
    )
    return inputs(base, previous), actual


def inventory(root: Path, scope: Scope) -> Row:
    """枚举实际共享区以发现陌生文件。路径不可信时整批停止。"""
    result = {}
    paths = Paths()
    for name in sorted(scope.minimum):
        for kind in KINDS.values():
            folder = f"skills/{name}/{kind}/shared"
            path = root / folder
            if path.is_symlink():
                raise Invalid(f"目标链接 {folder}")
            if not path.exists():
                continue
            local(root, folder, True)

            def fail(error: OSError) -> None:
                raise error

            for base, dirs, files in os.walk(path, onerror=fail):
                for child in dirs:
                    require(
                        not (Path(base) / child).is_symlink(),
                        f"目标链接 {folder}/{child}",
                    )
                for file in files:
                    key = (Path(base) / file).relative_to(root).as_posix()
                    paths.add(key)
                    result[key] = tx.signature(tx.read(root, key))
    return result


def _action(old: Row | None, live: Row | None, want: Row | None) -> str:
    if old is None:
        return "冲突" if live else "新增"
    if live == want:
        return "未变"
    if old != live:
        return "冲突"
    return "更新" if want else "移除"


def _packages(rows: list[Row]) -> dict[str, dict[str, int]]:
    summaries: dict[str, Counter] = {}
    for item in rows:
        name = item["path"].split("/")[1]
        summaries.setdefault(name, Counter())[item["action"]] += 1
    return {name: dict(actions) for name, actions in summaries.items()}


def _run(
    root: Path, scope: Scope, operation: str, repair: tuple[str, ...], approval: str
) -> Row:
    context = identity(root)
    record = tx.state(root)
    recovered = False
    if record.get("phase") == "pending":
        require(operation == "build", "发现未完成事务，仅 build 可在原上下文恢复")
        require(
            all(
                step["path"].split("/")[1] in scope.minimum for step in record["steps"]
            ),
            "未完成事务超出当前范围",
        )
        tx.recover(root, record)
        record = tx.state(root)
        recovered = True
    candidate = inputs(root, scope)
    base, tracked = baseline(root, context["head"], scope)
    expected = _expected(base["files"])
    drift = {
        p for p in expected.keys() | tracked.keys() if expected.get(p) != tracked.get(p)
    }
    same = record.get("context") == context
    owned = record["files"] if same else base["files"]
    old = _expected(owned)
    want = _expected(candidate["files"])
    live = inventory(root, scope)
    differences = []
    changes = {}
    selected = set(repair)
    if operation == "repair":
        require(selected and selected <= drift, "修复须逐项指定已提交的漂移路径")
    else:
        require(not selected and not approval, "仅 repair 接受修复参数")
    for path in sorted(old.keys() | live.keys() | want.keys() | drift):
        before, now, after = old.get(path), live.get(path), want.get(path)
        spec = candidate["files"].get(path)
        action = _action(before, now, after)
        if operation == "repair":
            if path not in selected:
                continue
            before = tracked.get(path)
            require(
                path in expected and before and spec == base["files"].get(path),
                f"缺少受管依据或来源已变化 {path}",
            )
            action = "未变" if now == after else "修复" if now == before else "冲突"
        elif path in drift:
            action = "基点漂移"
        info = spec or owned.get(path) or {}
        differences.append(
            {
                "path": path,
                "action": action,
                "before": before,
                "current": now,
                "committed": tracked.get(path),
                "baseExpected": expected.get(path),
                "expected": after,
                "source": info.get("source"),
                "chains": info.get("chains", []),
                "license": info.get("license"),
                "planChanged": owned.get(path) != spec,
            }
        )
        if action in {"新增", "更新", "移除", "修复"}:
            file = None
            if spec:
                data = local(root, spec["source"]).read_bytes()
                file = (data, after["mode"])
                require(tx.signature(file) == after, f"生成候选时来源变化 {path}")
            changes[path] = (now, file)
    token = digest(encode([context, candidate["inputs"], differences]))
    if approval:
        require(token == approval, "计划摘要已变化，重新核对修复范围")
    counts = Counter(d["action"] for d in differences)
    blocked = bool(counts["冲突"] or counts["基点漂移"])
    write = operation == "build" or bool(approval)
    reference = record if same else base
    plan_diff = candidate["plan"] != reference["plan"]
    if changes and write and not blocked:

        def check() -> None:
            require(
                identity(root) == context and inputs(root, scope) == candidate,
                "构建期间基点或来源变化",
            )
            current = inventory(root, scope)
            for p in (live.keys() | current.keys() | want.keys()) - changes.keys():
                require(current.get(p) == live.get(p), f"未参与写入的文件发生变化 {p}")

        new = {
            "phase": "confirmed",
            "context": context,
            "inputs": candidate["inputs"],
            "plan": candidate["plan"],
            "size": candidate["size"],
            "body": candidate["body"],
            "files": candidate["files"] if operation == "build" else owned,
        }
        tx.apply(root, record, new, changes, check)
    result = "失败" if blocked else "无变化"
    if not blocked and (changes or plan_diff):
        result = "通过" if write else "有差异"
    return {
        "operation": operation,
        "result": result,
        "head": context["head"],
        "scope": "B02 本地构建",
        "packages": _packages(differences),
        "bodyDelta": candidate["body"] - reference.get("body", 0),
        "reason": "请核对基点、原件与来源，未执行覆盖" if blocked else "",
        "entries": candidate["count"],
        "declared": len(scope.minimum),
        "contentDigest": candidate["content"],
        "planDigest": candidate["plan"],
        "approvalDigest": token,
        "planChanged": plan_diff,
        "sizeDelta": candidate["size"] - reference["size"],
        "counts": dict(counts),
        "files": differences,
        "recovery": "已恢复" if recovered else "不适用",
        "written": len(changes) if write and not blocked else 0,
        "unverified": ["独立提交校验", "客户端安装", "宿主运行"],
    }


def run(
    root: Path,
    scope: Scope = PLANNING,
    operation: str = "preview",
    repair: tuple[str, ...] = (),
    approval: str = "",
) -> Row:
    """以工作区为单位串行构建，预览只读。"""
    require(operation in {"build", "preview", "repair"}, "未知操作")
    require(operation == "repair" or not (repair or approval), "仅 repair 接受修复参数")
    require(not root.is_symlink(), "工作区不能为链接")
    root = root.resolve(strict=True)
    with tx.lock(root) if operation == "build" or approval else nullcontext():
        return _run(root, scope, operation, repair, approval)


def main() -> int:
    parser = argparse.ArgumentParser(description="B02 工作区资源构建，不操作客户端")
    parser.add_argument("operation", choices=["preview", "build", "repair"])
    parser.add_argument("--path", action="append", default=[])
    parser.add_argument("--approve", default="")
    args = parser.parse_args()
    try:
        require(
            os.getenv("FORMAT", "text") in ("json", "text"), "格式仅支持 text 或 json"
        )
        require(
            not any(
                os.getenv(k)
                for k in ("TARGET", "SKILL", "ALL", "ACTION", "SNAPSHOT", "REV")
            ),
            "B02 不接受局部范围、同步或快照参数",
        )
        result = run(
            Path(__file__).resolve().parents[2],
            PLANNING,
            args.operation,
            tuple(args.path),
            args.approve,
        )
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError) as exc:
        reason = exc.strerror if isinstance(exc, OSError) else str(exc)
        if isinstance(exc, subprocess.SubprocessError):
            reason = "Git 读取超时或失败"
        recovery = "不适用"
        try:
            if tx.state(Path(__file__).resolve().parents[2]).get("phase") == "pending":
                recovery = "待恢复" if args.operation == "preview" else "未完成"
            elif "已恢复" in reason:
                recovery = "已恢复"
        except (ValueError, OSError):
            recovery = "未完成"
        failed = (
            recovery in ("已恢复", "未完成")
            or isinstance(exc, Invalid)
            and not isinstance(exc, MissingParser)
        )
        result = {
            "operation": args.operation,
            "result": "失败" if failed else "阻塞",
            "reason": reason,
            "recovery": recovery,
        }
    if os.getenv("FORMAT") == "json":
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    else:
        print(f"{args.operation} · {result['result']} · 仅构建范围，客户端未检查")
        if result.get("reason"):
            print(result["reason"], file=sys.stderr)
        if "entries" not in result:
            print("恢复状态", result["recovery"], file=sys.stderr)
        elif not result["entries"]:
            print(f"{result['declared']} 个规划入口，0 个可构建项")
        else:
            print(
                result["packages"],
                "包体变化",
                result["sizeDelta"],
                "字节，正文变化",
                result["bodyDelta"],
                "字节",
            )
            for item in result["files"]:
                print(json.dumps(item, ensure_ascii=False))
            if args.operation == "repair":
                print("修复计划摘要", result["approvalDigest"])
    return int(result["result"] in ("失败", "阻塞"))


if __name__ == "__main__":
    sys.exit(main())
