"""按已核实的权限、工作区与预算计算可派发任务。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import math
import unicodedata
from pathlib import PurePosixPath


def normalized(value):
    if not value or "\\" in value or "\0" in value:
        raise ValueError("无效路径")
    return PurePosixPath(unicodedata.normalize("NFC", value.casefold()))


def amount(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def dispatch(tasks, *, explicit, scope, limit, budget, stopped=False):
    if (
        explicit is not True
        or type(limit) is not int
        or limit < 1
        or not amount(budget)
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
        paths = [normalized(p) for p in t["writes"]]
        if any(
            p.is_absolute() or ".." in p.parts or not p.parts for p in paths
        ) or not amount(t["cost"]):
            raise ValueError("范围或预算无效")
        if t["state"] != "ready" or any(
            by_id[k]["state"] != "passed" for k in t["needs"]
        ):
            continue
        if (
            not t["owner"]
            or not t["workspace"]
            or not t["base"]
            or t["approved"] is not True
        ):
            continue
        if (
            len(running) >= limit
            or sum(r["cost"] for r in running) + t["cost"] > budget
        ):
            continue
        if any(
            normalized(t["workspace"]) == normalized(r["workspace"])
            or any(
                p.is_relative_to(normalized(q)) or normalized(q).is_relative_to(p)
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
        or authorized is not True
        or not authors
        or not all(
            binding.get(k)
            for k in ("repo", "pr", "head", "base", "tree", "task", "attempt", "mode")
        )
    ):
        return False
    if binding["mode"] != "auto" or not {"ci", "independent"} <= trusted.keys():
        return False
    if not all(trusted.values()) or trusted["ci"] == trusted["independent"]:
        return False
    seen = {}
    for r in receipts:
        role = r["role"]
        if (
            role not in trusted
            or r["binding"] != binding
            or r["source"] != trusted[role]
            or r["fresh"] is not True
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
