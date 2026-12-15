"""在获准的隔离适配器内执行有界负载并区分保护线和失败线。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import math
import time


def measure(spec, sample, cleanup, *, clock=time.monotonic, sleep=time.sleep):
    """单并发限速。适配器须保证调用本身不超过传入的剩余秒数。"""
    if (
        spec.get("authorized") is not True
        or spec.get("isolated") is not True
        or not all(spec.get(k) for k in ("target", "dataset", "resources", "stop"))
    ):
        raise ValueError("缺压测授权或隔离边界")
    rate, seconds, count, warmup, minimum = (
        spec[k] for k in ("rate", "seconds", "count", "warmup", "minimum")
    )
    if (
        not all(math.isfinite(x) and x > 0 for x in (rate, seconds, count, minimum))
        or not 0 <= warmup < count
        or spec["budget"] < 0
        or not 0 < spec["stop"] <= 1
    ):
        raise ValueError("压测边界无效")
    latencies = []
    errors = 0
    spent = 0
    stopped = False
    start = clock()
    steady = None
    reason = ""
    try:
        for index in range(count):
            remaining = seconds - (clock() - start)
            if remaining <= 0:
                stopped = True
                reason = "时限"
                break
            if index == warmup:
                steady = clock()
            before = clock()
            item = sample(remaining, spec["budget"] - spent)
            spent += item["cost"]
            if index >= warmup:
                latencies.append(clock() - before)
                errors += not item["ok"]
            if clock() - start > seconds:
                stopped = True
                reason = "时限"
                break
            if (
                item["protect"]
                or spent > spec["budget"]
                or (latencies and errors / len(latencies) >= spec["stop"])
                or (index < warmup and not item["ok"])
            ):
                stopped = True
                reason = "保护线"
                break
            if index + 1 < count:
                sleep(
                    max(
                        0,
                        min(1 / rate - (clock() - before), seconds - (clock() - start)),
                    )
                )
        elapsed = clock() - (steady if steady is not None else start)
    finally:
        clean = cleanup()
    safe = all(clean.get(k) is True for k in ("drained", "data", "released"))
    n = len(latencies)
    error_rate = errors / n if n else None
    p95 = sorted(latencies)[math.ceil(n * 0.95) - 1] if n else None
    goal = spec.get("maxError")
    failed = goal is not None and n >= minimum and error_rate > goal
    outcome = (
        "失败"
        if failed
        else "待验证"
        if stopped or not safe or n < minimum
        else "仅观测"
        if goal is None
        else "通过"
    )
    return {
        "status": outcome,
        "samples": n,
        "errorRate": error_rate,
        "p95": p95,
        "throughput": n / elapsed if elapsed else None,
        "spent": spent,
        "reason": reason,
        "released": safe,
        "cleanup": clean,
    }
