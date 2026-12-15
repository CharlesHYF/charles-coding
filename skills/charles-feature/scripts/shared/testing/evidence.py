"""核对当轮测试身份、覆盖门槛与阶段结论。
创建日期：2026-12-14
修改日期：2026-12-14
"""

from collections import defaultdict
from itertools import product
from math import prod

from .plan import compare_instances


def verdict(values):
    values = list(values)
    if not values:
        return "未验证"
    if any(v in {"失败", "超时", "未执行"} for v in values):
        return "失败"
    return "通过" if set(values) == {"通过"} else "未完成"


def identities(plan, report, history):
    """按套件记录三份清单。不同命令的身份冲突须由调用方消歧。"""
    if report["planDigest"] != plan["planDigest"] or report["inputs"] != plan["inputs"]:
        raise ValueError("候选不一致")
    result = {}
    for row in plan["suites"]:
        key = row["id"]
        item = report["suites"].get(key, {})
        actual = []
        found = []
        issues = []
        status = item.get("status", "未验证")
        for index in item.get("evidence", []):
            run = report["attempts"][index]
            if (
                run["run"] != report["run"]
                or run["task"] != report["task"]
                or not run["clean"]
                or run.get("exit") != 0
                or run["status"] != "通过"
            ):
                issues.append("回执异常")
            for kind, name in run["events"]:
                if kind in {"found", "parameter"}:
                    found.append(name)
                elif kind not in {"start", "end"}:
                    actual.append([name, kind])
        past = history.get(key, {})
        scope = [
            report["stage"],
            row["app"],
            row["environment"],
            key,
            plan["policy"]["apps"],
            plan["policy"]["suites"],
        ]
        delta = compare_instances(
            row["instances"],
            found,
            past.get("found"),
            same_scope=past.get("scope") == scope,
            renames=past.get("renames"),
            retired=past.get("retired"),
        )
        if delta["missing"] or delta["duplicates"]:
            issues.append("实例缺失或重复")
        if status == "通过" and (
            issues
            or not found
            or sorted(found) != sorted(n for n, k in actual if k == "pass")
            or any(k != "pass" for _, k in actual)
        ):
            status = "未完成"
        result[key] = {
            "scope": scope,
            "required": row["instances"],
            "found": found,
            "actual": actual,
            "delta": delta,
            "status": status,
            "issues": issues,
        }
    return result


def trace(matrix, links, expected=None):
    passed = {
        (key, n)
        for key, row in matrix.items()
        if row["status"] == "通过"
        for n, k in row["actual"]
        if k == "pass"
    }
    duties = defaultdict(set)
    ac = defaultdict(set)
    missing = []
    declared = defaultdict(set)
    for key, cases in (expected or {}).items():
        if not cases:
            missing.append(key)
        for case in cases:
            ac[key].add(case)
            duties.setdefault(case, set())
    for link in links:
        if not link["instances"] or not link["ac"]:
            missing.append(link["tc"])
        duties[link["tc"]].update((link["suite"], name) for name in link["instances"])
        for key in link["ac"]:
            ac[key].add(link["tc"])
            declared[key].add(link["tc"])
    for key, cases in (expected or {}).items():
        missing.extend(key + "/" + case for case in set(cases) - declared[key])
    done = {tc for tc, required in duties.items() if required and required <= passed}
    return {
        "tc": [len(done), len(duties)],
        "ac": [
            sum(
                bool(group) and group <= done and group <= declared[key]
                for key, group in ac.items()
            ),
            len(set(ac) | set(expected or {})),
        ],
        "missing": sorted(set(missing) | {tc for tc in duties if tc not in done}),
        "instances": len(passed),
    }


def coverage(rules, measurements):
    """行标识含相对路径与行号，每个应用独立核对，未测量不能充当空集。"""
    result = {}
    for app, limit in rules.items():
        if not 0 <= limit <= 100:
            raise ValueError("门槛越界")
        groups = defaultdict(list)
        for row in measurements:
            if row["app"] == app and all(
                row.get(k) for k in ("source", "base", "metric", "tool")
            ):
                groups[(row["source"], row["base"], row["metric"], row["tool"])].append(
                    row
                )
        parts = []
        for scope, rows in groups.items():
            lines = set().union(*(r["lines"] for r in rows))
            covered = set().union(*(set(r["covered"]) & set(r["lines"]) for r in rows))
            parts.append(
                {
                    "scope": scope,
                    "covered": len(covered),
                    "lines": len(lines),
                    "status": "不适用"
                    if not lines
                    else "通过"
                    if 100 * len(covered) >= limit * len(lines)
                    else "失败",
                }
            )
        result[app] = {
            "limit": limit,
            "parts": parts,
            "status": parts[0]["status"]
            if len(parts) == 1
            else "不可合并"
            if parts
            else "未测量",
        }
    return result


def gate(stage, candidate, base, checks, *, expected=None, authorized=False):
    if stage not in ("commit", "push", "pr", "merged"):
        raise ValueError("未知阶段")
    pending = []
    invalid = []
    expected = expected or {}
    seen = set()
    for check in checks:
        key = check.get("name")
        if (
            not key
            or key in seen
            or key not in expected
            or expected[key].get("ciOnly", False) is not check.get("ciOnly", False)
            or not expected[key].get("source")
            or expected[key]["source"] != check.get("source")
        ):
            invalid.append(key or "缺身份")
            continue
        seen.add(key)
        if (
            not candidate
            or not base
            or (check.get("candidate"), check.get("base")) != (candidate, base)
            or check.get("stage") != stage
        ):
            invalid.append(check["name"])
        elif (
            check["status"] == "待运行"
            and check.get("ciOnly") is True
            and stage in ("commit", "push")
        ):
            pending.append(check["name"])
        elif check["status"] != "通过":
            invalid.append(check["name"])
    invalid.extend(sorted(expected.keys() - seen))
    ready = bool(checks and not invalid and len(checks) > len(pending))
    return {
        "ready": ready,
        "authorized": ready and authorized is True,
        "pending": pending,
        "invalid": invalid,
    }


def ci_expected(jobs):
    """从项目计划逐项展开，运行器来自某个轴时不要重复乘一次。"""
    expected = set()
    for job in jobs:
        axes = job.get("matrix", {})
        runner = job.get("runnerAxis")
        systems = job["systems"]
        if not systems or (runner and axes.get(runner) != systems):
            raise ValueError("未知运行器")
        size = prod(map(len, axes.values())) * (1 if runner else len(systems))
        if not size or size + len(expected) > 4096:
            raise ValueError("矩阵超出可核验范围")
        for values in product(*axes.values()):
            params = dict(zip(axes, values, strict=True))
            for system in [params[runner]] if runner else systems:
                identity = (
                    job["source"],
                    job["job"],
                    system,
                    tuple(sorted(params.items())),
                )
                if identity in expected or not all(identity[:3]):
                    raise ValueError("CI 身份重复或不完整")
                expected.add(identity)
    return expected


def reconcile_ci(plan, checks):
    """回执由调用方从已核实的平台取得。无关或重复成功不能抵扣缺项。"""
    rows = checks.get("ci", [])
    issues = []
    if not plan["ci"] and not rows:
        return []
    try:
        expected = ci_expected(plan["ci"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return [("CI 计划不可核实", "未完成")]
    seen = set()
    for row in rows:
        name = row.get("name") or row.get("job") or "CI"
        try:
            key = (
                row["source"],
                row["job"],
                row["system"],
                tuple(sorted(row.get("matrix", {}).items())),
            )
            if key not in expected or key in seen:
                raise ValueError
            seen.add(key)
        except (ValueError, KeyError, TypeError, AttributeError):
            issues.append((name, "未完成"))
            continue
        if any(
            not checks.get(k) or row.get(k) != checks[k] for k in ("candidate", "base")
        ):
            issues.append((name, "过期"))
        elif row.get("status") != "通过":
            issues.append((name, row.get("status") or "未完成"))
    for source, job, system, axes in sorted(expected - seen):
        issues.append((f"缺 CI {source} {job} {system} {dict(axes)}", "未完成"))
    return issues


def native_evidence(expected, receipts, report):
    """仅核对外部运行的原生证据，不替换内置套件、不执行命令。"""
    rows = {}
    for suite, spec in expected.items():
        instances = spec["instances"]
        if not instances or len(instances) != len(set(instances)) or not all(instances):
            raise ValueError("原生应验实例为空或重复")
        rows[suite] = {"status": "未验证", "actual": [], "required": instances}
    seen = set()
    for item in receipts:
        suite = item["suite"]
        if suite not in rows or suite in seen:
            raise ValueError("原生回执未知或重复")
        seen.add(suite)
        spec = expected[suite]
        row = rows[suite]
        if (
            not all(
                item.get(k) and item[k] == report[k]
                for k in ("task", "inputs", "stage")
            )
            or not all(
                item.get(k) and item[k] == spec[k]
                for k in ("app", "environment", "tool", "attemptId")
            )
            or not item.get("evidence")
        ):
            row["status"] = "证据不符"
            continue
        actual = item["actual"]
        row["actual"] = actual
        row["evidence"] = item["evidence"]
        if any(status == "failure" for _, status in actual) or item.get("exit") not in (
            0,
            None,
        ):
            row["status"] = "失败"
        elif (
            item.get("clean") is True
            and type(item.get("exit")) is int
            and item.get("exit") == 0
            and sorted(item["found"])
            == sorted(row["required"])
            == sorted(name for name, _ in actual)
            and all(status == "pass" for _, status in actual)
        ):
            row["status"] = "通过"
        else:
            row["status"] = "未完成"
    return rows


def assess(plan, report, checks):
    matrix = identities(plan, report, checks.get("history", {}))
    requested = {s["id"] for s in plan["suites"] if s["selected"]}
    required = {s["id"] for s in plan["suites"] if s["applicable"] and s["required"]}
    native = native_evidence(
        checks.get("nativeExpected", {}), checks.get("native", []), report
    )
    if matrix.keys() & native.keys():
        raise ValueError("原生套件与计划重名")
    matrix.update(native)
    required.update(native)
    local = [matrix[k]["status"] for k in requested]
    if report["halt"] or report["residual"] or "输入或授权变化" in report["gaps"]:
        local.append("未完成")
    project = [matrix[k]["status"] for k in required]
    gaps = [k for k in sorted(required | requested) if matrix[k]["status"] != "通过"]
    prior = checks.get("knownFailures", [])
    for failure in prior:
        if (
            failure.get("inputs") == report["inputs"]
            and failure.get("suite") in required
        ):
            project.append("失败")
            gaps.append(failure["suite"])
    lines = coverage(checks.get("limits", {}), checks.get("lines", []))
    for app, value in lines.items():
        if value["status"] != "不适用":
            project.append(value["status"])
            if value["status"] != "通过":
                gaps.append(app)
    links = trace(matrix, checks.get("links", []), checks.get("acceptance"))
    if checks.get("acceptance") == {} or links["missing"]:
        project.append("未完成")
        gaps.extend(links["missing"] or ["验收清单为空"])
    if links["tc"][0] != links["tc"][1]:
        project.append("未完成")
        gaps.append("用例未覆盖")
    if checks.get("stressRequired"):
        project.append(checks.get("stress", "未验证"))
        if project[-1] != "通过":
            gaps.append("压测")
    for name, state in reconcile_ci(plan, checks):
        project.append(state)
        gaps.append(name)
    if not report["full"] and required - requested:
        project.append("未验证")
    if report["residual"] or report["gaps"] or report["halt"]:
        project.append("未完成")
    request = verdict(local)
    overall = verdict(project)
    status = verdict([request, overall])
    failures = [
        {
            "suite": a["id"],
            "command": a["leaf"],
            "attempt": a["attempt"],
            "evidence": f"{report['run']}/{i}",
            "repeat": "核对输入、授权及清理后复验",
        }
        for i, a in enumerate(report["attempts"])
        if a["status"] != "通过"
    ]
    return {
        "headline": f"{status}，本次 {len(requested)} 套{request}，项目必跑{overall}，缺口 {len(set(gaps))} 项。",
        "request": request,
        "project": overall,
        "observations": checks.get("observations", []),
        "history": prior,
        "delivery": status
        if report["full"]
        else "失败"
        if status == "失败"
        else "待全量",
        "gaps": sorted(set(gaps)),
        "matrix": matrix,
        "trace": links,
        "coverage": lines,
        "failures": failures,
    }
