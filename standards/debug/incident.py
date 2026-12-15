"""按同条件故障观测和当前授权核对恢复范围。"""

import json
import sys


def assess(record):
    scope = record["scope"]
    same = record["base"] == record["current"] and bool(record["base"])
    actions = {
        "analysis": [],
        "reproduce": ["reproduce"],
        "repair": ["reproduce", "repair"],
    }.get(scope, [])
    if not same or record.get("cancelled") or record.get("production"):
        actions = []
    runs = record.get("samples", [])
    before = {}
    after = {}
    for item in runs:
        if (
            not item.get("evidence")
            or item.get("complete") is not True
            or not item.get("conditions")
        ):
            continue
        key = (item["conditions"], item["mode"])
        if (
            item["phase"] == "before"
            and item.get("candidate") == record["base"]
            and item["signature"] == record["signature"]
            and item["signature"]
        ):
            before.setdefault(key, set()).add(item["id"])
        if (
            item["phase"] == "after"
            and item["candidate"] == record.get("candidate")
            and item["candidate"]
            and item["signature"] == ""
        ):
            after.setdefault(key, set()).add(item["id"])
    missing = [
        list(k)
        for k in before
        if len(after.get(k, set())) < max(1, record.get("minimum", 1))
    ]
    fixed = (
        bool(before)
        and same
        and record["base"] != record.get("candidate")
        and not missing
        and record.get("full") is True
        and not record.get("cancelled")
        and not any(
            i["phase"] == "after"
            and i.get("candidate") == record.get("candidate")
            and (
                i.get("signature") != ""
                or i.get("complete") is not True
                or not i.get("evidence")
            )
            for i in runs
        )
    )
    if "repair" in actions and not before and not record.get("alternativeEvidence"):
        actions.remove("repair")
    return {
        "actions": actions,
        "reproduced": bool(before),
        "matches": sum(map(len, before.values())),
        "missing": missing,
        "regression": fixed,
        "production": "待独立核实",
        "hypotheses": record.get("hypotheses", []),
        "next": "复核基点" if not same else "补证" if not fixed else "核对交付范围",
    }


if __name__ == "__main__":
    print(json.dumps(assess(json.load(sys.stdin)), ensure_ascii=False))
