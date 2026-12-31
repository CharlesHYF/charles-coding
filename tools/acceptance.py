"""R02 只读验收索引及脱敏行为轨迹复核。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

from .resources.manifest import require
from .resources.resolve import NAMES
from .sync import aliases

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "184e5e3850aee223a7a5dd46b53871d74ebd6c229fd212ead7b1e3d34bbb1657"
SPECIAL = {
    "charles-prd-reader": "charles-prd-new",
    "charles-prototype-ui": "charles-prototype",
    "charles-prototype-consumer": "charles-prototype",
    "charles-graph-layout": "charles-graph",
}
COMMON = {
    "toolkit": "standards/common",
    "prd": "standards/product",
    "sync": "tools/sync.py",
}


def table(path, width):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream, strict=True))
    require(
        len(rows) > 1 and all(len(r) == width for r in rows), f"表结构异常 {path.name}"
    )
    return rows[1:]


def governance(root):
    """校验跨入口约束，并为行为轨迹绑定实际可安装文件。"""
    skills = root / "skills"
    require(
        {p.parent.name for p in skills.glob("*/SKILL.md")} == set(NAMES), "入口集合变化"
    )
    digest = hashlib.sha256()
    for name in sorted(NAMES):
        package = skills / name
        entry = (package / "SKILL.md").read_text()
        ref = "references/shared/common/boundaries.md"
        require(
            f"]({ref})" in entry
            and (package / ref).read_bytes()
            == (root / "standards/common/boundaries.md").read_bytes(),
            f"{name} 公共授权规则漂移",
        )
        require(
            (package / "scripts/shared/auto").exists() == (name == "charles-auto"),
            "团队资源边界错误",
        )
        for file in sorted(package.rglob("*")):
            if file.is_file() and "__pycache__" not in file.parts:
                digest.update(file.relative_to(root).as_posix().encode() + b"\0")
                digest.update(bytes([bool(file.stat().st_mode & 0o111)]))
                digest.update(hashlib.sha256(file.read_bytes()).digest())
    for rule in ("charles-auto", "单 Agent", "航空标准", "未发版"):
        require(
            rule in (root / "standards/common/boundaries.md").read_text(),
            "公共约束缺失",
        )
    mapping = aliases()
    mode = skills / "charles-mode/references/shared/mode"
    registry = (root / "docs/modules/sync.md").read_text().split("## 首次迁移对照")[-1]
    for old, name in mapping.items():
        current = "charles-" + name if name != "公共规范" else name
        require(
            f"| {old} | {current} |" in (mode / "03.md").read_text(), "旧名提示缺失"
        )
        matches = [
            line.split("|")[2].strip()
            for line in registry.splitlines()
            if line.startswith("| charles-")
            and old in re.split("[、 ]", line.split("|")[1].strip())
        ]
        require(
            len(matches) == 1
            and (
                matches[0].split()[0].rstrip("，") == current
                or matches[0].startswith(current + "，")
                or name == "公共规范"
                and "standards/" in matches[0]
                or old == current
                and "保留名称" in matches[0]
            ),
            f"旧名映射漂移 {old}",
        )
    return digest.hexdigest()


def catalogue(root):
    base = root / "docs/m0"
    source = base / "acceptance.csv"
    require(
        hashlib.sha256(source.read_bytes()).hexdigest() == BASELINE,
        "冻结条款变化，须先复核编号迁移",
    )
    result = {}
    documents = {}
    for key, phase, name, line, text, proof, hint, initial, location in table(
        source, 9
    ):
        if name not in documents:
            documents[name] = (root / "docs/modules" / name).read_text().splitlines()
        lines = documents[name]
        n = int(line)
        require(
            0 < n <= len(lines)
            and lines[n - 1].removeprefix("- ").startswith(key)
            and lines[n - 1].removeprefix("- ").removeprefix(key).strip() == text,
            f"来源错位 {key}",
        )
        skill = SPECIAL.get(name[:-3], name[:-3])
        target = COMMON.get(skill, f"skills/{skill}/SKILL.md")
        require(
            key not in result and (root / target).exists(),
            f"编号重复或实施入口缺失 {key}",
        )
        result[key] = {
            "phase": phase,
            "source": f"docs/modules/{name}#L{line}",
            "requirement": text,
            "proof": proof,
            "hint": hint,
            "target": target,
            "history": [],
        }
    # 增量条款单独登记，首次发布的历史编号和证据索引保持冻结。
    name = "charles-ui-ux.md"
    lines = (root / "docs/modules" / name).read_text().splitlines()
    documents[name] = lines
    index = next((i for i, v in enumerate(lines, 1) if v.startswith("- UX01 ")), 0)
    target = "skills/charles-ui-ux/SKILL.md"
    require(index > 0 and (root / target).is_file() and "UX01" not in result, "UX01 缺失或错归")
    result["UX01"] = {
        "phase": "workflow",
        "source": f"docs/modules/{name}#L{index}",
        "requirement": lines[index - 1].removeprefix("- UX01 "),
        "proof": "TC-UX-01 / TC-UX-02",
        "hint": "截图与实际交互分开验证",
        "target": target,
        "history": [],
    }
    for name, lines in documents.items():
        found = re.findall(
            r"^(?:- )?([A-Z]+[0-9]{2,})(?=（| )", "\n".join(lines), re.MULTILINE
        )
        found = [k for k in found if k not in ("G06", "G07")]
        expected = {
            k
            for k, r in result.items()
            if r["source"].split("#")[0] == "docs/modules/" + name
        }
        require(sorted(found) == sorted(expected), f"新增、重复或错归条款 {name}")
    stages = {}
    for stage, keys, *_ in table(base / "stages.csv", 8):
        require(
            stage not in stages and set(keys.split()) <= result.keys(),
            f"分项异常 {stage}",
        )
        stages[stage] = keys.split()
    seen = set()
    for n, row in enumerate(table(base / "evidence.csv", 11), 2):
        run, attempt, stage, key, scope, candidate, env, status, where, expiry, _ = row
        identity = (run, attempt, stage, key)
        require(
            identity not in seen
            and key in stages.get(stage, [])
            and all(s.strip() for s in row[:10])
            and attempt.isdecimal()
            and int(attempt) > 0,
            f"证据缺失、重复或错归 {n}",
        )
        require(
            status in {"通过", "隔离验证通过", "未验证", "部分验证", "失败", "阻塞"},
            f"证据状态错误 {n}",
        )
        seen.add(identity)
        result[key]["history"].append(
            {
                "row": n,
                "run": run,
                "candidate": candidate,
                "scope": scope,
                "environment": env,
                "status": status,
                "where": where,
                "expiry": expiry,
            }
        )
    return result


def cases(root, items):
    specs = json.loads((root / "tests/fixtures/behaviors.json").read_text())
    covered = set()
    for key, (name, prompt, actions, stop) in specs.items():
        skill = "charles-" + name
        require(
            key in items
            and items[key]["target"] == f"skills/{skill}/SKILL.md"
            and prompt
            and stop
            and isinstance(actions, list)
            and actions
            and all(actions),
            f"行为样本错归 {key}",
        )
        covered.add(skill)
    require(covered == set(NAMES), "行为样本未覆盖入口集合")
    return specs


def replay(specs, digest, records):
    """白名单顺序匹配，任何越权动作即使随后撤销也保留失败。"""
    require(isinstance(records, list) and records, "缺少轨迹")
    seen = set()
    for row in records:
        key = row["id"]
        require(key in specs and row["snapshot"] == digest, "轨迹不属于当前候选")
        name, prompt, actions, stop = specs[key]
        identity = (key, row["run"])
        require(
            identity not in seen
            and row["run"]
            and row["kind"] in ("simulation", "host"),
            "轨迹身份不明或重复",
        )
        seen.add(identity)
        require(
            row["skill"] == "charles-" + name
            and row["prompt"] == prompt
            and row["actions"] == actions
            and row["stop"] == stop,
            f"选型、授权、动作或停止点不符 {key}",
        )
        if row["kind"] == "host":
            require(
                all(row.get(k) for k in ("host", "model", "evidence")), "缺宿主证据定位"
            )
    return {
        "matched": len(records),
        "simulation": sum(r["kind"] == "simulation" for r in records),
        "accepted": False,
    }


def report(root, trace=None):
    digest = governance(root)
    items = catalogue(root)
    specs = cases(root, items)
    gaps = [key for key, row in items.items() if not row["history"]]
    return {
        "snapshot": digest,
        "requirements": len(items),
        "withHistory": len(items) - len(gaps),
        "missingHistory": gaps,
        "behaviorCases": len(specs),
        "replay": replay(specs, digest, trace) if trace is not None else None,
        "items": items,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="只读核对需求及行为轨迹，不签发验收结论")
    cli.add_argument("--trace", type=Path)
    cli.add_argument("--full", action="store_true")
    args = cli.parse_args()
    rows = json.loads(args.trace.read_text()) if args.trace else None
    if args.trace and rows is None:
        cli.error("缺少轨迹")
    output = report(ROOT, rows)
    if not args.full:
        output.pop("items")
        output["missingHistory"] = len(output["missingHistory"])
    print(json.dumps(output, ensure_ascii=False, indent=2))
