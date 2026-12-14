"""逐消费者对比两次独立观测，不执行项目命令。"""

import json
import sys


def compare(plan):
    gaps = []
    expected = set(plan["cases"])
    if (
        not expected
        or len(expected) != len(plan["cases"])
        or plan.get("beforeRevision") == plan.get("afterRevision")
        or not plan.get("rollback")
        or plan.get("baselinePassed") is not True
        or plan.get("overlap")
    ):
        gaps.append("缺基线、回退点、用例或存在用户改动")
    if plan.get("removeAdapter") and (
        not plan.get("consumers")
        or any(state != "migrated" for state in plan["consumers"].values())
    ):
        gaps.append("保留适配层")
    snapshots = []
    for stage in ("before", "after"):
        rows = {}
        for row in plan[stage]:
            key = row["id"]
            if (
                key in rows
                or row.get("passed") is not True
                or not row.get("evidence")
                or row.get("revision") != plan[stage + "Revision"]
                or not row["revision"]
            ):
                gaps.append(stage + " 回执无效 " + key)
            rows[key] = row
        if set(rows) != expected:
            gaps.append(stage + " 清单不符")
        snapshots.append(rows)
    differences = {}
    for key in sorted(expected & snapshots[0].keys() & snapshots[1].keys()):
        left, right = (rows[key] for rows in snapshots)
        fields = {"input", "output", "error", "permission", "state", "effects"} | set(
            plan.get("extra", [])
        )
        if left["evidence"] == right["evidence"]:
            gaps.append(key + " 前后回执未区分")
        changed = [
            field
            for field in sorted(fields)
            if field not in left
            or field not in right
            or json.dumps(left[field], sort_keys=True, allow_nan=False)
            != json.dumps(right[field], sort_keys=True, allow_nan=False)
        ]
        if changed:
            differences[key] = changed
    return {
        "equivalent": not gaps and not differences,
        "gaps": gaps,
        "differences": differences,
        "rollback": plan.get("rollback"),
        "benefit": plan.get("benefit", "未测量"),
    }


if __name__ == "__main__":
    print(json.dumps(compare(json.load(sys.stdin)), ensure_ascii=False))
