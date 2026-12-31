"""按已核实的权限、工作区与预算计算可派发任务。
创建日期：2026-12-14
修改日期：2026-12-31
"""

import math
import re
import unicodedata
from pathlib import PurePosixPath


def normalized(value):
    if (
        not isinstance(value, str)
        or not value.strip()
        or "\\" in value
        or "\0" in value
    ):
        raise ValueError("无效路径")
    return PurePosixPath(unicodedata.normalize("NFC", value.casefold()))


def amount(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def overlap(a, b):
    return a.is_relative_to(b) or b.is_relative_to(a)


def conflicts(left, right):
    if overlap(normalized(left["workspace"]), normalized(right["workspace"])):
        return True
    if left.get("branch") and left["branch"] == right.get("branch"):
        return True
    if set(left.get("resources", [])) & set(right.get("resources", [])):
        return True
    for writer, peer in ((left, right), (right, left)):
        if any(
            overlap(normalized(p), normalized(q))
            for p in writer["writes"]
            for q in [*peer["writes"], *peer.get("reads", [])]
        ):
            return True
    return False


def resume(saved, current):
    """恢复前只读核对。实际互斥与撤销由权威宿主提供。"""
    if current.get("merged"):
        return "仅核对合并结果"
    if current.get("cancelled") or current.get("authorized") is not True:
        return "停止"
    if current.get("pending"):
        return "仅查回执" if current.get("access") is True else "保留未知"
    keys = ("project", "task", "base", "scope", "attempt", "owner", "inputs")
    if not all(saved.get(k) and saved[k] == current.get(k) for k in keys):
        return "重新核验"
    if current.get("exclusive") is not True or current.get("drained") is not True:
        return "等待原执行停止和独占权"
    if current.get("noProgress", 0) >= 2 or current.get("retryConsumed"):
        return "停止重复修复"
    return "重新预检"


PRODUCT_ROLES = {
    "prd-new": "request",
    "prd-update": "request",
    "prd-legacy": "request",
    "ui-ux": "design",
    "prototype": "prototype",
}
SCOPES = set(PRODUCT_ROLES) | {
    "init", "feature", "debug", "refactor", "review", "test", "prd-review",
}


def role_allowed(task, scope, grouped):
    if not task["writes"]:
        return True
    if scope in {"review", "prd-review"}:
        return False
    if not grouped and scope not in PRODUCT_ROLES:
        return True
    role = task.get("role")
    if scope != "feature" and role != PRODUCT_ROLES.get(scope, "coding"):
        return False
    number, feature = task.get("taskId"), task.get("feature")
    if not all(
        isinstance(item, str) and re.fullmatch(r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*", item)
        for item in (number, feature)
    ) or task.get("branch") != f"agents/feature/{feature}-{role}":
        return False
    paths = [normalized(p) for p in task["writes"]]
    if role == "coding":
        protected = ("docs/tasks", "designs", "prototypes")
        return not any(overlap(p, normalized(d)) for p in paths for d in protected)
    if role == "request":
        return paths == [normalized(f"docs/tasks/{number}/spec.md")]
    directory = {"design": "designs", "prototype": "prototypes"}.get(role)
    return bool(directory) and all(
        p.is_relative_to(normalized(f"{directory}/{number}")) for p in paths
    )


def dispatch(
    tasks,
    *,
    explicit,
    scope,
    limit,
    budget,
    stopped=False,
    spent=0,
    reserve=0,
    writer_limit=2,
):

    if (
        explicit is not True
        or type(limit) is not int
        or limit < 1
        or not amount(budget)
        or type(writer_limit) is not int
        or writer_limit < 1
        or any(
            type(n) not in (float, int) or not math.isfinite(n) or n < 0
            for n in (spent, reserve)
        )
        or scope not in SCOPES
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
    running = [
        t for t in tasks if t["state"] in {"running", "unknown", "lost", "cancelling"}
    ]
    grouped = any("role" in t or "taskId" in t or "feature" in t for t in tasks)
    if grouped:
        bindings = [
            (t.get("taskId"), t.get("feature"), t.get("base"))
            for t in tasks if t["writes"]
        ]
        if any(binding != bindings[0] for binding in bindings):
            return []
    selected = []
    for t in tasks:
        paths = [normalized(p) for p in [*t["writes"], *t.get("reads", [])]]
        if t["state"] not in {
            "ready",
            "passed",
            "failed",
            "running",
            "unknown",
            "lost",
            "cancelling",
            "cancelled",
            "blocked",
            "pending",
        }:
            raise ValueError("未知任务状态")
        if t["state"] in {"ready", "running", "unknown", "lost", "cancelling"}:
            if not t["workspace"]:
                return []
            w = normalized(t["workspace"])
            if ".." in w.parts or w == w.parent:
                raise ValueError("工作区未隔离")
        if any(
            p.is_absolute() or ".." in p.parts or not p.parts for p in paths
        ) or not amount(t["cost"]):
            raise ValueError("范围或预算无效")
        if t["state"] != "ready" or any(
            by_id[k]["state"] != "passed" for k in t["needs"]
        ):
            continue
        if (
            t.get("cancelled")
            or t.get("noProgress", 0) >= 2
            or t.get("retryConsumed")
            or not role_allowed(t, scope, grouped)
            or not t["owner"]
            or not t["workspace"]
            or not t["base"]
            or t["approved"] is not True
        ):
            continue
        if (
            len(running) >= limit
            or (t["writes"] and sum(bool(r["writes"]) for r in running) >= writer_limit)
            or spent + reserve + sum(r["cost"] for r in running) + t["cost"] > budget
        ):
            continue
        if any(conflicts(t, r) for r in running):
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
    if not all(trusted.values()) or normalized(trusted["ci"]) == normalized(
        trusted["independent"]
    ):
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
        if role == "independent" and normalized(r["actor"]) in {
            normalized(x) for x in authors
        }:
            return False
        if role in seen and seen[role] != r:
            return False
        seen[role] = r
    return seen.keys() == trusted.keys() and normalized(
        seen["ci"]["actor"]
    ) != normalized(seen["independent"]["actor"])


if __name__ == "__main__":
    import json
    import sys

    request = json.load(sys.stdin)
    functions = {"dispatch": dispatch, "resume": resume, "permitted": permitted}
    print(
        json.dumps(
            functions[request["operation"]](**request["arguments"]), ensure_ascii=False
        )
    )
