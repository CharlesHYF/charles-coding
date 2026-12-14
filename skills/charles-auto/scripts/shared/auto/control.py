"""按已核实的权限、工作区与预算计算可派发任务。
创建日期：2026-12-14
修改日期：2026-12-14
"""

from pathlib import PurePosixPath


def dispatch(tasks, *, explicit, scope, limit, budget, stopped=False):
    if (
        not explicit
        or scope not in {"init", "feature", "debug", "refactor", "review", "test"}
        or stopped
    ):
        return []
    by_id = {t["id"]: t for t in tasks}
    if len(by_id) != len(tasks):
        raise ValueError("任务重复")
    visited = set()

    def visit(key, parents):
        if key in parents or key not in by_id:
            raise ValueError("前置缺失或循环")
        if key in visited:
            return
        for dep in by_id[key]["needs"]:
            visit(dep, parents | {key})
        visited.add(key)

    for key in by_id:
        visit(key, set())
    running = [t for t in tasks if t["state"] == "running"]
    selected = []
    for t in tasks:
        paths = [PurePosixPath(p) for p in t["writes"]]
        if (
            any(p.is_absolute() or ".." in p.parts or not p.parts for p in paths)
            or t["cost"] <= 0
        ):
            raise ValueError("范围或预算无效")
        if t["state"] != "ready" or any(
            by_id[k]["state"] != "passed" for k in t["needs"]
        ):
            continue
        if not t["owner"] or not t["workspace"] or not t["base"] or not t["approved"]:
            continue
        if (
            len(running) >= limit
            or sum(r["cost"] for r in running) + t["cost"] > budget
        ):
            continue
        if any(
            t["workspace"] == r["workspace"]
            or any(
                p.is_relative_to(q) or PurePosixPath(q).is_relative_to(p)
                for p in paths
                for q in r["writes"]
            )
            for r in running
        ):
            continue
        running.append(t)
        selected.append(t["id"])
    return selected


def permitted(binding, receipts, *, trusted, authors, authorized, stopped=False):
    """调用方从受保护的控制端取得绑定、来源与参与者，未取证不允许合并。"""
    if (
        stopped
        or not authorized
        or not authors
        or not all(
            binding.get(k)
            for k in ("repo", "pr", "head", "base", "tree", "task", "attempt", "mode")
        )
    ):
        return False
    if binding["mode"] != "auto" or not {"ci", "independent"} <= trusted.keys():
        return False
    seen = {}
    for r in receipts:
        role = r["role"]
        if (
            role not in trusted
            or r["binding"] != binding
            or r["source"] != trusted[role]
            or not r["fresh"]
            or r["status"] != "passed"
            or not r["actor"]
            or not r["evidence"]
        ):
            return False
        if role == "independent" and r["actor"] in authors:
            return False
        if role in seen and seen[role] != r:
            return False
        seen[role] = r
    return seen.keys() == trusted.keys()
