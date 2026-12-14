"""按候选与根因汇总只读发现，规划复核和评论查重。"""

import json
import re
import sys


def review(data):
    previous = data.get("previous", {})
    ids = {key: row["id"] for key, row in previous.items()}
    if any(not re.fullmatch(r"RVW-[0-9]{2,}", v) for v in ids.values()) or len(
        set(ids.values())
    ) != len(ids):
        raise ValueError("重复 RVW 编号")
    findings = {}
    results = {}
    maximum = max((int(v.removeprefix("RVW-")) for v in ids.values()), default=0)
    for name in data["requested"]:
        current = data["requested"][name]
        inspected = data["observed"].get(name, {})
        if (
            not current
            or inspected.get("snapshot") != current
            or not data.get("base")
            or inspected.get("base") != data["base"]
        ):
            results[name] = "证据不足"
            continue
        state = (
            "证据不足"
            if inspected.get("complete") is not True
            else "范围内通过"
            if inspected["diff"]
            else "无可审查对象"
        )
        for row in inspected["findings"]:
            key = row["cause"]
            if (
                not key
                or not all(row.get(k) for k in ("location", "impact", "fix", "verify"))
                or row["priority"] not in ("P0", "P1", "P2", "P3")
            ):
                raise ValueError("缺少可复验发现")
            if key not in ids:
                maximum += 1
                ids[key] = f"RVW-{maximum:02d}"
            group = findings.setdefault(
                key,
                {
                    "id": ids[key],
                    "locations": [],
                    "history": previous.get(key, {}).get("history", []),
                },
            )
            group["locations"].append(dict(row, candidate=name, snapshot=current))
            if row["priority"] in ("P0", "P1") or row.get("mandatory"):
                state = "需修改"
        results[name] = state
    order = ["需修改", "证据不足", "范围内通过", "无可审查对象"]
    overall = next((x for x in order if x in results.values()), "证据不足")
    lineage = {}
    for cause, ancestors in data.get("lineage", {}).items():
        if (
            cause not in findings
            or not ancestors
            or not set(ancestors) <= previous.keys()
        ):
            raise ValueError("拆并关系缺依据")
        for parent in ancestors:
            if parent == cause:
                raise ValueError("不能引用自身")
            for a, b in ((cause, parent), (parent, cause)):
                lineage.setdefault(ids[a], set()).add(ids[b])
    comments = {}
    for key, row in findings.items():
        receipt = data.get("receipts", {}).get(row["id"], {})
        action = "仅报告"
        if (
            data.get("commentAuthorized") is True
            and not data.get("cancelled")
            and not data.get("offline")
        ):
            action = "先核实"
            if (
                receipt.get("base") == data["base"]
                and receipt.get("targets") == data["requested"]
                and receipt.get("evidence")
                and not receipt.get("manualEdit")
            ):
                action = {"sent": "已发送", "absent": "可补发"}.get(
                    receipt.get("status"), "先核实"
                )
        comments[row["id"]] = action
    return {
        "opinion": overall,
        "candidates": results,
        "findings": findings,
        "comments": comments,
        "lineage": {key: sorted(values) for key, values in lineage.items()},
        "unconfirmed": sorted(set(previous) - set(findings)),
    }


if __name__ == "__main__":
    print(json.dumps(review(json.load(sys.stdin)), ensure_ascii=False))
