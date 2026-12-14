"""核对已批准的模块、实施清单及获准终点。只读，不替用户批准。"""

import argparse
import hashlib
import json
from pathlib import Path

STEPS = {"analysis": 0, "design": 1, "implement": 2, "commit": 3, "pr": 4}


def fingerprint(doc, case):
    payload = json.dumps(
        case, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(hashlib.sha256(doc).digest() + payload).hexdigest()


def evaluate(doc, case, approval, ready, action):
    digest = fingerprint(doc, case)
    gaps = []
    if (
        approval.get("cancelled")
        or action not in STEPS
        or STEPS.get(approval.get("scope"), -1) < STEPS.get(action, 0)
    ):
        gaps.append("超过授权终点")
    if not doc.strip() or not case.get("task") or case["task"] != approval.get("task"):
        gaps.append("任务或文稿不符")
    if action not in ("analysis", "design"):
        if (
            approval.get("approved") is not True
            or approval.get("digest") != digest
            or not approval.get("evidence")
        ):
            gaps.append("无当前评审依据")
        if set(case.get("needs", [])) - set(ready):
            gaps.append("前置未完成")
        if not (case.get("requirements") or case.get("directRequest")) or case.get(
            "unresolved"
        ):
            gaps.append("缺需求依据或仍有阻塞决定")
        if (
            not isinstance(case.get("files"), list)
            or not case.get("files")
            or any(
                not isinstance(p, str)
                or not Path(p).parts
                or Path(p).is_absolute()
                or ".." in Path(p).parts
                for p in case.get("files", [])
            )
        ):
            gaps.append("变更范围不明")
        if not case.get("acceptance"):
            gaps.append("缺验收项")
        for key, tests in case.get("acceptance", {}).items():
            if (
                not isinstance(tests, list)
                or not tests
                or not all(
                    isinstance(case.get("tests", {}).get(tc), list)
                    and all(case["tests"][tc])
                    and case["tests"][tc]
                    for tc in tests
                )
            ):
                gaps.append(key + " 缺回归实例")
        if case.get("migration") and not all(
            case.get(k) for k in ("rollback", "migrationTest")
        ):
            gaps.append("缺迁移验证或回退")
    return {"digest": digest, "allowed": not gaps, "gaps": gaps, "action": action}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("module", type=Path)
    cli.add_argument("case", type=Path)
    cli.add_argument("--approval", type=Path)
    cli.add_argument("--ready", action="append", default=[])
    cli.add_argument("--action", choices=STEPS, default="implement")
    args = cli.parse_args()
    result = evaluate(
        args.module.read_bytes(),
        json.loads(args.case.read_text()),
        json.loads(args.approval.read_text()) if args.approval else {},
        args.ready,
        args.action,
    )
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result["allowed"] else 2)
