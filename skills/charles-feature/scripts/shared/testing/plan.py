"""V01 只读计划。只解析输入，不执行测试、收集命令或写入目标。"""

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

if __package__:
    from .commands import inspect_entry, make_targets
    from .inventory import applications, ci_matrix, config, label, scan
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from commands import inspect_entry, make_targets
    from inventory import applications, ci_matrix, config, label, scan

ACTIONS = {
    "design": (),
    "add": ("test-assets", "collect", "test"),
    "run": ("collect", "test"),
    "resume": ("reconcile", "collect", "test"),
    "delivery": ("collect", "test"),
    "stress": ("load",),
}
LIMITS = {"unit": 300, "integration": 900, "e2e": 1800}
DENIED = [
    "business-write",
    "snapshot-update",
    "shared-reset",
    "format",
    "publish",
    "git-write",
    "trigger-ci",
    "install",
]


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def labels(value: object) -> list[str]:
    if not isinstance(value, list):
        raise TypeError("需要标识列表")
    return sorted({label(x) for x in value})


def cases(records: list) -> list:
    """只合并前提、步骤、输入和预期一致的 TC。冲突的契约不能被当前输出覆盖。"""
    result = {}
    for record in records:
        if not isinstance(record, dict):
            raise TypeError("用例必须为对象")
        key = label(record["tc"])
        body = {
            k: record.get(k)
            for k in (
                "layer",
                "priority",
                "risk",
                "setup",
                "input",
                "steps",
                "expected",
                "cleanup",
                "automation",
                "parameters",
            )
        }
        row = result.setdefault(
            key, {"tc": key, "spec": body, "links": [], "status": "待验证"}
        )
        link = {
            k: label(record[k])
            for k in ("source", "feature", "ac", "bug", "goal")
            if k in record
        }
        if link not in row["links"]:
            row["links"].append(link)
        if (
            body["expected"] in (None, "")
            or body != row["spec"]
            or ("observed" in record and record["observed"] != body["expected"])
        ):
            row["status"] = "预期待确认"
        elif row["status"] != "预期待确认" and (not link or not body["steps"]):
            row["status"] = "用例待补齐"
        row["manual"] = not row["spec"]["automation"]
    return sorted(
        result.values(), key=lambda x: (str(x["spec"]["priority"] or "待定"), x["tc"])
    )


def compare_instances(
    required: list,
    found: list,
    prior: list | None,
    *,
    same_scope: bool,
    renames: dict | None = None,
    retired: dict | None = None,
) -> dict:
    """仅比较同应用、阶段、环境、套件和选区。审批及等价依据由调用者核实。"""

    def instance_ids(values):
        if not isinstance(values, list) or not all(
            isinstance(k, str) and k for k in values
        ):
            raise ValueError("实例标识无效")
        return set(values)

    actual = instance_ids(found)
    expected = instance_ids(required)
    old = instance_ids(prior) if prior is not None and same_scope else set()
    missing = (expected | old) - actual
    explained = {}
    for key in sorted((missing & old) - expected):
        change = (renames or {}).get(key, {})
        if change.get("to") in actual and change.get("equivalence"):
            explained[key] = label(change["equivalence"])
        removal = (retired or {}).get(key, {})
        if removal.get("approval") and removal.get("noRemainingDuty") is True:
            explained[key] = label(removal["approval"])
    return {
        "comparable": prior is not None and same_scope,
        "added": sorted(actual - old) if prior is not None and same_scope else [],
        "missing": sorted(missing - explained.keys()),
        "explained": explained,
        "duplicates": len(found) - len(actual),
        "currentScopeKnown": bool(expected),
    }


def declarations(configs: dict, gaps: list) -> list:
    if ".charles/project.yaml" not in configs:
        return []
    try:
        testing = config(configs[".charles/project.yaml"], True).get("testing", {})
        if set(testing) - {"suites"}:
            raise ValueError
        rows = testing.get("suites", [])
        if not isinstance(rows, list):
            raise TypeError
        for row in rows:
            if not isinstance(row, dict) or set(row) - {
                "app",
                "name",
                "command",
                "layer",
                "timeout",
                "needs",
                "location",
                "environment",
                "envKeys",
                "instances",
                "required",
                "condition",
            }:
                raise ValueError
            for k in ("app", "name"):
                label(row[k])
            if not isinstance(row["command"], str) or row.get(
                "location", "local"
            ) not in {"local", "ci"}:
                raise ValueError
            if row.get("required", "true") not in ("true", "false"):
                raise ValueError
            if row.get("layer", "unit") not in LIMITS:
                raise ValueError
            if "timeout" in row and not 0 < int(row["timeout"]) <= 2147483647:
                raise ValueError
            label(row.get("environment", "default"))
            if "condition" in row:
                label(row["condition"])
            for field in ("envKeys", "instances", "needs"):
                labels(row.get(field, []))
        return rows
    except (KeyError, ValueError, TypeError, AttributeError, RecursionError):
        gaps.append(".charles/project.yaml 解析器或测试声明待核实")
        return []


def native(folder: str, app: dict, inputs: dict, files: dict) -> list:
    def path(name):
        return name if folder == "." else folder + "/" + name

    targets = make_targets(inputs.get(path("Makefile"), ""))
    entries = []
    if path("Makefile") in files:
        for name in ("verify", "test"):
            if name in targets:
                entries.append((name, "make " + name, path("Makefile")))
        if not targets:
            entries.append(("make", "make verify", path("Makefile")))
    if "test" in app["scripts"]:
        entries.append(("npm", "npm test", path("package.json")))
    elif "node" in app["stacks"] and any(
        (p.startswith(path("test/")) and p.endswith((".js", ".cjs", ".mjs")))
        or (
            p.startswith(path(""))
            and p.endswith((".test.js", ".test.cjs", ".test.mjs"))
            and Path(p).parent.as_posix() in {folder, path("tests")}
        )
        for p in files
    ):
        entries.append(("node", "node --test", folder))
    if "python" in app["stacks"] and any(
        p.startswith(path("tests/")) and p.endswith(".py") for p in files
    ):
        entries.append(
            ("unittest", "python -m unittest discover -s tests", path("tests"))
        )
    elif "python" in app["stacks"] and any(
        Path(p).parent.as_posix() == folder
        and Path(p).name.startswith("test")
        and p.endswith(".py")
        for p in files
    ):
        entries.append(("unittest", "python -m unittest discover", folder))
    for script in ("scripts/test.sh", "test.sh"):
        if path(script) in files:
            entries.append((script, "sh " + script, path(script)))
    return entries


@dataclass(frozen=True)
class Selection:
    request: dict
    binding: str
    allowed: list
    apps: set
    suites: set


def suite_plan(
    folder: str,
    spec: dict,
    source: str,
    scripts: dict,
    targets: dict,
    shells: dict,
    selection: Selection,
) -> dict:
    request = selection.request
    intent = request.get("intent", "design")
    name = spec["name"]
    key = folder + ":" + name
    command = spec["command"]
    check = inspect_entry(command, scripts, targets, shells)
    reasons = check["gaps"]
    proof = (
        digest([selection.binding, key, check["leaves"]])
        if check["excluded"] and check["leaves"]
        else None
    )
    if proof and request.get("equivalent", {}).get(key) != proof:
        reasons.append("须核实拆分等价性")
    if request.get("candidate", "worktree") != "worktree":
        reasons.append("须独立还原候选后重新盘点")
    if spec.get("location") == "ci":
        reasons.append("项目指定仅 CI")
    if intent == "resume":
        reasons.append("先核实原进程与外部副作用")
    if "test" not in selection.allowed:
        reasons.append("未授权普通测试")
    if len(check["leaves"]) != len({tuple(x) for x in check["leaves"]}):
        reasons.append("重复叶节点须核实")
    required = spec.get("required", "true") == "true"
    condition = spec.get("condition")
    applicable = True
    proof_ref = None
    if condition:
        fact = request.get("conditions", {}).get(condition, {})
        if type(fact.get("applies")) is bool and fact.get("evidence"):
            proof_ref = label(fact["evidence"])
            applicable = fact["applies"]
        else:
            reasons.append("触发条件待核实")

    pick = (
        intent not in ("design", "stress")
        and applicable
        and (not selection.apps or folder in selection.apps)
        and (key in selection.suites if selection.suites else required)
    )
    layer = spec.get("layer", "unit")
    return {
        "id": key,
        "app": folder,
        "cwd": folder,
        "source": source,
        "selected": pick,
        "required": required,
        "applicable": applicable,
        "condition": condition,
        "conditionEvidence": proof_ref,
        "layer": layer,
        "environment": spec.get("environment", "default"),
        "location": spec.get("location", "local"),
        "needs": labels(spec.get("needs", [])),
        "envKeys": labels(spec.get("envKeys", [])),
        "timeout": int(spec.get("timeout", LIMITS[layer])),
        "instances": labels(spec.get("instances", [])),
        "unit": "实例" if spec.get("instances") else "套件，发现后核对更细义务",
        "isolation": "独立执行区与临时 HOME，V02 核实资源归属和清理",
        "commandDigest": digest(command),
        "evidence": "本轮原生结果及应验身份",
        "equivalenceDigest": proof,
        **check,
    }


def plan(root: Path, request: dict, *, origin: Path | None = None) -> dict:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("项目根目录无效")
    if not isinstance(request, dict) or set(request) - {
        "intent",
        "authority",
        "allow",
        "apps",
        "suites",
        "stage",
        "candidate",
        "task",
        "cases",
        "equivalent",
        "constraintsReviewed",
        "conditions",
        "runtime",
        "noNetwork",
        "noPersist",
        "noWrite",
    }:
        raise ValueError("请求字段无效")
    intent = request.get("intent", "design")
    if intent not in ACTIONS:
        raise ValueError("请求意图无效")
    authority = label(request["authority"]) if request.get("authority") else None
    allowed = (
        sorted(set(labels(request.get("allow", []))) & set(ACTIONS[intent]))
        if authority
        else []
    )
    for flag in ("noNetwork", "noPersist", "noWrite"):
        if type(request.get(flag, False)) is not bool:
            raise ValueError("权限限制应为布尔值")
    if request.get("noWrite"):
        allowed = []
    chosen = set(labels(request.get("apps", [])))
    selected = set(labels(request.get("suites", [])))
    if intent == "delivery" and (chosen or selected):
        raise ValueError("交付全量不能缩小选区")
    candidate = label(request.get("candidate", "worktree"))
    stage = label(request.get("stage", "local"))
    root = root.resolve()
    identity = str(origin or root)
    files, inputs, gaps = scan(root)
    binding = digest(
        [
            files,
            identity,
            {
                k: v
                for k, v in request.items()
                if k not in ("equivalent", "constraintsReviewed")
            },
        ]
    )
    apps = applications(files, inputs, gaps)
    ci = ci_matrix(inputs, gaps)
    project = declarations(inputs, gaps)
    rules = sorted(p for p in files if Path(p).name == "AGENTS.md")
    if rules and request.get("constraintsReviewed") != digest(
        {p: files[p] for p in rules}
    ):
        gaps.append("须先核实 AGENTS.md 约束")
    impacted = set(chosen) or {k.rsplit(":", 1)[0] for k in selected}
    while True:
        extra = {
            path for path, a in apps.items() if impacted.intersection(a["depends"])
        } - impacted
        if not extra:
            break
        impacted.update(extra)
    if chosen - apps.keys():
        gaps.append("请求的应用未识别")
    selection = Selection(request, binding, allowed, chosen, selected)
    suites = []
    known = set()
    for row in project:
        if row["app"] not in apps:
            gaps.append("配置指向未识别应用 " + row["app"])
    for folder, app in apps.items():
        prefix = "" if folder == "." else folder + "/"
        targets = make_targets(inputs.get(prefix + "Makefile", ""))
        shells = {p: inputs.get(prefix + p, "") for p in ("scripts/test.sh", "test.sh")}
        declarations_here = [r for r in project if r["app"] == folder]
        options = [(r, ".charles/project.yaml") for r in declarations_here]
        # 保留项目声明与原生入口的冲突。相同命令只在对应声明下出现。
        for name, command, source in native(folder, app, inputs, files):
            if not any(r["command"] == command for r in declarations_here):
                options.append(({"name": name, "command": command}, source))
        if not options:
            if (
                folder == "."
                and len(apps) > 1
                and not app["scripts"]
                and app.get("workspace")
            ):
                continue
            options = [({"name": "unknown", "command": ""}, folder)]
        for spec, source in options:
            suite = suite_plan(
                folder,
                spec,
                source,
                app["scripts"],
                targets,
                shells,
                selection,
            )
            if suite["id"] in known:
                gaps.append("套件归属冲突 " + suite["id"])
            known.add(suite["id"])
            suites.append(suite)
    if selected - {s["id"] for s in suites if not chosen or s["app"] in chosen}:
        gaps.append("请求的套件未识别或与应用选区冲突")
    if not any(s["selected"] for s in suites) and intent not in ("design", "stress"):
        gaps.append("未确定本次必跑集合")
    chosen_ids = {s["id"] for s in suites if s["selected"]}
    if intent == "add" and "test-assets" not in allowed:
        gaps.append("未授权写入测试资产")
    for suite in suites:
        if set(suite["needs"]) - known:
            suite["gaps"].append("缺少前置套件")
        elif set(suite["needs"]) - chosen_ids:
            suite["gaps"].append("前置项不在授权选区")
        if suite["id"] in suite["needs"]:
            suite["gaps"].append("前置项自引用")
        suite["status"] = (
            "不适用"
            if not suite["applicable"]
            else "未选"
            if not suite["selected"]
            else "待核实"
            if suite["gaps"] or gaps
            else "待隔离预检"
        )
    if not apps:
        gaps.append("未发现可靠测试入口")
    if intent == "stress":
        gaps.append("须单独核实压测授权、负载上限和停止条件")
    if intent == "resume" and "reconcile" not in allowed:
        gaps.append("未授权核对恢复记录")
    for app in apps.values():
        del app["scripts"]
    policy = {
        "task": label(request.get("task", "session")),
        "intent": intent,
        "stage": stage,
        "candidate": candidate,
        "authority": authority,
        "allowed": allowed,
        "apps": sorted(chosen),
        "suites": sorted(selected),
        "denied": list(DENIED),
        "network": "禁止"
        if intent == "design" or request.get("noNetwork")
        else "需另行核权",
        "persistence": "禁止"
        if intent == "design" or request.get("noPersist") or request.get("noWrite")
        else "限获准受管目录",
        "testAssetsOnly": "test-assets" in allowed,
        "preserve": ["失败用例", "原始断言", "快照基准", "业务代码"],
        "stop": ["授权变化", "输入变化", "用户取消", "资源归属不明"],
        "steps": {
            "design": ["只读设计"],
            "add": ["补测试资产", "定向复验", "阶段全量"],
            "run": ["选区验证" if chosen or selected else "全部必跑"],
            "resume": ["核对原记录", "安全补缺"],
            "delivery": ["阶段全量"],
            "stress": ["核对隔离目标、负载上限、时长、费用、停止线与清理"],
        }[intent],
    }
    result = {
        "policy": policy,
        "inputs": digest(files),
        "workspace": digest(identity),
        "runtime": label(request.get("runtime", "unknown")),
        "constraints": rules,
        "inputSources": {
            k: v[0]
            for k, v in files.items()
            if k in inputs
            or k in rules
            or Path(k).name
            in {
                "uv.lock",
                "poetry.lock",
                "package-lock.json",
                "pnpm-lock.yaml",
                "yarn.lock",
                "go.sum",
                "Cargo.lock",
                "pytest.ini",
                "tox.ini",
                "pyproject.toml",
                "setup.cfg",
                "requirements.txt",
            }
        },
        "caseFiles": [
            p for p in files if p.startswith("test_cases/") and p.endswith(".md")
        ],
        "constraintsDigest": digest({p: files[p] for p in rules}),
        "applications": apps,
        "affected": sorted(impacted or apps.keys()),
        "suites": suites,
        "ci": ci,
        "gaps": gaps,
        "cases": cases(request.get("cases", [])),
        "smokeNeeded": [
            s["app"]
            for s in suites
            if s["selected"]
            and s["id"].endswith(":unknown")
            and "test-assets" in allowed
        ],
        "verification": "未执行",
        "executable": False,
    }
    if not apps and "test-assets" in allowed and not chosen and not selected:
        result["smokeNeeded"] = ["."]
    result["planDigest"] = digest(result)
    return result


def recheck(root: Path, request: dict, original: dict) -> bool:
    """一致只表示计划未变化。V02 仍需核对实际授权、候选还原与隔离。"""
    return plan(root, request) == original


def main() -> int:
    parser = argparse.ArgumentParser(description="V01 静态测试计划，不运行项目命令")
    parser.add_argument("project", type=Path)
    parser.add_argument(
        "--stdin", action="store_true", help="从标准输入读取已核实的请求 JSON"
    )
    args = parser.parse_args()
    try:
        request = config(sys.stdin.read()) if args.stdin else {}
        report = plan(args.project, request)
    except (
        OSError,
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
        RecursionError,
    ) as exc:
        print(
            json.dumps(
                {"error": type(exc).__name__, "verification": "未执行"},
                ensure_ascii=False,
            )
        )
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
