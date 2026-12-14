"""核对授权并按依赖调度已审核的本地测试。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import argparse
import copy
import json
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = Path(__file__).resolve().parent.name

from .evidence import assess
from .inventory import config
from .journal import Journal, directory, recover, safe
from .process import run_leaf
from .snapshot import prepare


def phase(stage, status):
    if status == "失败":
        return {
            "refactor-baseline": "暂停重构",
            "add": "报告缺陷",
            "reproduce": "核对目标故障",
        }.get(stage, "修复后复验")
    return "保留本轮结果"


def reproduction(before, after, full, *, instance, signature, same_conditions):
    """由调用者核实指定故障特征和业务输入，不能用编译错误替代。"""

    def event(report, kind):
        return any([kind, instance] in run["events"] for run in report["attempts"])

    hit = bool(
        signature
        and before["stage"] == "reproduce"
        and before["status"] == "失败"
        and event(before, "failure")
    )
    closed = bool(
        hit
        and same_conditions
        and after["status"] == full["status"] == "通过"
        and before["task"] == after["task"] == full["task"]
        and after["snapshot"] == full["snapshot"]
        and after["runtime"] == full["runtime"]
        and after["run"] != full["run"]
        and after["inputs"] == full["inputs"]
        and full["full"]
        and event(after, "pass")
        and event(full, "pass")
    )
    return {"reproduced": hit, "closed": closed, "signature": signature}


def history_gap(history):
    if not isinstance(history, list):
        return "重试记录缺失"
    causes = set()
    for item in history:
        if (
            not isinstance(item, dict)
            or not all(
                item.get(k) for k in ("cause", "first", "layer", "instance", "evidence")
            )
            or type(item.get("used")) is not int
            or item["used"] != 1
            or not isinstance(item["cause"], str)
            or item["cause"] in causes
        ):
            return "重试记录缺失或超额"
        causes.add(item["cause"])
        if item["first"] != "临时环境" or item.get("resolved") is not True:
            return "首次失败未闭环"
    return ""


def blocked(row, review, ledger):
    key = row["id"]
    if ledger.get("state", {}).get(key, "未启动") != "未启动":
        return "须核对原进程、写入和回执"
    if key not in review.get("local", []):
        return "未核实本地隔离和单次执行"
    if row["envKeys"] or row["environment"] != "default":
        return "外部资源或环境未隔离"
    if row["gaps"] and not (
        row.get("probe")
        and review.get("diagnostics") is True
        and row["gaps"] == ["仅诊断，无原生测试"]
    ):
        return "、".join(row["gaps"])
    return ""


def outcome(statuses):
    for value in (
        "失败",
        "超时",
        "取消",
        "失效",
        "结果未知",
        "日志超限",
        "阻塞",
        "证据不足",
        "未完成",
        "未执行",
    ):
        if value in statuses:
            return value
    return "通过" if statuses and set(statuses) == {"通过"} else "未完成"


def suite(snap, row, review, ledger, report, stop, emit, cache):
    key = row["id"]
    if (
        row["id"].endswith(":unknown")
        and "node" in snap.report["applications"][row["app"]]["stacks"]
    ):
        return {"status": "未执行", "reason": "缺少 test 脚本"}
    if (
        not row["leaves"]
        and not row.get("probe")
        and any(g in row["gaps"] for g in ("缺脚本或空脚本", "入口为空或无法静态解析"))
    ):
        return {"status": "未执行", "reason": "缺少测试命令"}
    why = blocked(row, review, ledger)
    if why:
        return {"status": "阻塞", "reason": why}
    deadline = time.monotonic() + row["timeout"]
    results = []
    for leaf in row["leaves"] or [row["probe"]]:
        identity = (row["app"], row["layer"], row["environment"], tuple(leaf))
        if identity in report["_occupied"]:
            return {"status": "阻塞", "reason": "同一入口的原进程或回执待核对"}
        if identity in cache:
            if cache[identity]["timeout"] > row["timeout"]:
                return {"status": "阻塞", "reason": "相同入口的时限不一致"}
            results.append(cache[identity])
            continue
        if stop() or report["halt"]:
            return {"status": "取消" if stop() else "阻塞", "reason": "已停止派发"}
        number = 1
        while True:
            run = {
                "id": key,
                "run": report["run"],
                "attempt": number,
                "leaf": leaf,
                "timeout": row["timeout"],
                "task": report["task"],
            }
            report["attempts"].append(run)
            emit("分配意图", run)
            run_leaf(snap, row, leaf, deadline, stop, run, emit)
            cause = run.get("transient")
            if run["status"] == "取消" or not run["groupGone"]:
                report["halt"] = True
            if not run["clean"]:
                report["residual"].append(run["resource"])
                report["gaps"].append("执行区未清理 " + key)
            if not (
                cause
                and run["clean"]
                and number == 1
                and not report["halt"]
                and not stop()
                and review.get("retry") is True
                and not any(x.get("cause") == cause for x in ledger["retries"])
            ):
                break
            ledger["retries"].append(
                {
                    "cause": cause,
                    "used": 1,
                    "first": "临时环境",
                    "instance": key,
                    "layer": "outer",
                    "evidence": report["run"],
                    "resolved": False,
                }
            )
            emit("重试登记", ledger["retries"][-1])
            number += 1
            deadline = time.monotonic() + row["timeout"]
        if number == 2:
            ledger["retries"][-1]["resolved"] = run["status"] == "通过" and run["clean"]
        results.append(run)
        cache[identity] = run
    passed = {name for run in results for kind, name in run["events"] if kind == "pass"}
    missing = sorted(set(row["instances"]) - passed)
    status = outcome([run["status"] for run in results])
    if status == "通过" and (
        missing or report["halt"] or any(not r["clean"] for r in results)
    ):
        status = "未完成"
    return {
        "status": status,
        "missing": missing,
        "evidence": [report["attempts"].index(run) for run in results],
    }


def execute(
    root,
    request,
    review,
    ledger,
    *,
    stop=lambda: False,
    notify=lambda *args: None,
    storage=None,
    checks=None,
):
    from contextlib import ExitStack

    with ExitStack() as stack:
        journal = None

        def emit(event, record):
            nonlocal journal
            if (
                event == "计划"
                and storage
                and review.get("persist") is True
                and not request.get("noPersist")
            ):
                journal = stack.enter_context(
                    Journal(directory(storage, root, record["task"], record["run"]))
                )
            if journal:
                journal.append(event, record)
            if event != "计划":
                notify(event, safe(record))

        result = _execute(
            root, request, review, ledger, stop=stop, notify=emit, checks=checks or {}
        )
        if journal:
            journal.append("结束", result)
        result["persistent"] = bool(journal)
        return safe(result)


def _execute(root, request, review, ledger, *, stop, notify, checks):
    if (
        request.get("intent") not in {"run", "add", "delivery"}
        or request.get("noWrite")
        or not request.get("authority")
        or not {"collect", "test"}.issubset(request.get("allow", []))
    ):
        return {"exit": 2, "status": "阻塞", "attempts": [], "gaps": ["无执行权限"]}
    snap = prepare(root, copy.deepcopy(request))
    approved = copy.deepcopy(review)
    original_checks = checks
    frozen_checks = copy.deepcopy(checks)
    checks = dict(frozen_checks)
    for key in ("acceptance", "nativeExpected", "links", "limits"):
        if key in approved:
            if key in checks and checks[key] != approved[key]:
                raise ValueError("执行清单偏离核准范围")
            checks[key] = approved[key]
    cancelled = stop

    def stop():
        return (
            cancelled()
            or review != approved
            or request != snap.request
            or original_checks != frozen_checks
        )

    plan = snap.report
    policy = plan["policy"]
    task = policy["task"]

    def emit(event, record):
        notify(event, copy.deepcopy(record))

    rows = {row["id"]: row for row in plan["suites"] if row["selected"]}
    report = {
        "run": uuid.uuid4().hex,
        "inputs": plan["inputs"],
        "runtime": plan["runtime"],
        "planDigest": plan["planDigest"],
        "snapshot": plan["snapshot"],
        "task": task,
        "stage": policy["stage"],
        "status": "阻塞",
        "exit": 2,
        "full": not (policy["apps"] or policy["suites"]),
        "attempts": [],
        "suites": {},
        "residual": [],
        "halt": False,
        "gaps": list(plan["gaps"]),
    }
    if (
        review.get("planDigest") != plan["planDigest"]
        or not {"collect", "test"}.issubset(policy["allowed"])
        or policy["intent"] not in {"run", "add", "delivery"}
        or not isinstance(review.get("local"), list)
        or ledger.get("task") != task
        or not isinstance(ledger.get("state", {}), dict)
        or not isinstance(ledger.get("retries"), list)
        or (request.get("noNetwork") and review.get("offlineIsolation") is not True)
    ):
        report["gaps"].append("计划、授权、隔离或任务记录未核实")
    if report["gaps"] or not rows:
        return report
    if ledger.get("valid") is False or ledger.get("intact") is False:
        report["gaps"].append("恢复依据失效")
        return report
    emit(
        "计划",
        {
            "task": task,
            "run": report["run"],
            "planDigest": plan["planDigest"],
            "selected": list(rows),
            "snapshot": snap.identity,
        },
    )
    prior = history_gap(ledger["retries"])
    affected = {
        r.get("instance")
        for r in ledger["retries"]
        if isinstance(r, dict) and isinstance(r.get("instance"), str)
    }
    if prior:
        report["gaps"].append(prior)
    # 同一物理入口可能既被聚合命令引用，又单独出现在原生清单。
    report["_occupied"] = {
        (row["app"], row["layer"], row["environment"], tuple(leaf))
        for row in plan["suites"]
        if ledger.get("state", {}).get(row["id"], "未启动") != "未启动"
        for leaf in row["leaves"]
    }
    done = report["suites"]
    cache = {}
    while rows:
        for key, row in list(rows.items()):
            if stop() or report["halt"]:
                done[key] = {"status": "阻塞", "reason": "整轮已停止"}
                report["halt"] = True
            elif set(row["needs"]) & rows.keys():
                continue
            elif failed := [
                k for k in row["needs"] if done.get(k, {}).get("status") != "通过"
            ]:
                done[key] = {"status": "阻塞", "needs": failed}
            elif prior and (
                key in affected
                or affected - {s["id"] for s in plan["suites"]}
                or not affected
            ):
                done[key] = {"status": "阻塞", "reason": prior}
            else:
                done[key] = suite(snap, row, review, ledger, report, stop, emit, cache)
            del rows[key]
            emit("套件结束", {"id": key, **done[key]})
            break
        else:
            for key, row in rows.items():
                done[key] = {
                    "status": "阻塞",
                    "reason": "依赖环或其下游",
                    "needs": row["needs"],
                }
            break
    if (
        not snap.current()
        or request != snap.request
        or review != approved
        or original_checks != frozen_checks
    ):
        report["gaps"].append("输入或授权变化")
    del report["_occupied"]
    states = [s["status"] for s in done.values()]
    status = outcome(states)
    if "未执行" in states:
        status = "失败"
    if status == "通过" and (report["gaps"] or report["halt"] or stop()):
        status = "未完成"
    report.update(
        status=status,
        exit=0 if status == "通过" else 1 if status in ("失败", "超时") else 2,
        next=phase(policy["stage"], status),
        retries=copy.deepcopy(ledger["retries"]),
    )
    report["assessment"] = assess(plan, report, checks)
    if report["exit"] == 0 and (
        report["assessment"]["request"] != "通过"
        or (
            policy["intent"] == "delivery"
            and report["assessment"]["delivery"] != "通过"
        )
    ):
        report.update(
            exit=1 if report["assessment"]["delivery"] == "失败" else 2,
            status=report["assessment"]["delivery"]
            if policy["intent"] == "delivery"
            else "未完成",
        )
    if policy["intent"] == "delivery":
        report["gaps"] = sorted(set(report["gaps"] + report["assessment"]["gaps"]))
    report["next"] = phase(policy["stage"], report["status"])
    return report


def main():
    cli = argparse.ArgumentParser(description="V02 预检，指定 --run 后核对计划再执行")
    cli.add_argument("project", type=Path)
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--run", action="store_true")
    modes.add_argument("--recover", action="store_true")
    args = cli.parse_args()
    try:
        body = config(sys.stdin.read())
        if args.recover:
            if body["review"].get("reconcile") is not True:
                raise ValueError
            plan = prepare(args.project, body["request"]).report
            result = recover(
                body["storage"],
                args.project,
                plan["policy"]["task"],
                body["run"],
                plan["planDigest"],
            )
            result["exit"] = 0 if result["valid"] else 2
        elif args.run:
            stopped = False

            def cancel(*_):
                nonlocal stopped
                stopped = True

            for signum in (signal.SIGINT, signal.SIGTERM):
                signal.signal(signum, cancel)
            result = execute(
                args.project,
                body["request"],
                body["review"],
                body["ledger"],
                stop=lambda: stopped,
                storage=body.get("storage"),
                checks=body.get("checks"),
            )
        else:
            result = prepare(args.project, body["request"]).report
    except (
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        OSError,
        RecursionError,
        subprocess.SubprocessError,
    ) as exc:
        result = {"status": "阻塞", "reason": type(exc).__name__, "exit": 2}
    print(json.dumps(safe(result), ensure_ascii=False, sort_keys=True))
    return result.get("exit", 0)


if __name__ == "__main__":
    sys.exit(main())
