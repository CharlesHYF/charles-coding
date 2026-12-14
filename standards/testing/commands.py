"""只识别有限的静态命令语法。分析结果不构成执行许可。"""

import re

# 不传递任意选项、解释器参数或项目变量，遇到动态表达式整体停止拆分。
PURE = re.compile(r"(python3? -m unittest(?: discover(?: -s tests)?)?|node --test)")
EXTRA = re.compile(
    r"(npm publish|npm run format|prettier --write [\w./*-]+|ruff format [\w./*-]+)"
)
RESET = re.compile(r"(?:npm run |make )?(?:reset[-_:]?(?:db|database)|db:reset)")


def make_targets(text: str) -> dict:
    targets = {}
    current = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("\t") and current:
            targets[current].append(line[1:].strip())
        elif re.fullmatch(r"\.PHONY:[ \w-]*", line):
            continue
        elif re.fullmatch(r"[\w-]+:", line) and line[:-1] not in targets:
            current = line[:-1]
            targets[current] = []
        else:
            return {}
    return targets


def inspect_entry(entry: str, scripts: dict, targets: dict, shells: dict) -> dict:
    """保留可验证叶节点和禁用动作，无法证明调用链时不输出可用替代命令。"""
    # 老项目的常量退出和本地标记只能提供诊断，不能作为断言。
    if (
        entry == "npm test"
        and re.fullmatch(
            r"exit [0-9]{1,2}|touch [a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63}",
            scripts.get("test", ""),
        )
        and not {"pretest", "posttest"}.intersection(scripts)
    ):
        return {
            "chain": [entry],
            "leaves": [],
            "probe": scripts["test"].split(),
            "excluded": [],
            "gaps": ["仅诊断，无原生测试"],
        }
    trace = []
    tests = []
    excluded = []
    gaps = []

    remaining = 128

    def inspect(command: str, seen: tuple):
        nonlocal remaining
        remaining -= 1
        if len(seen) >= 16 or remaining < 0 or command in seen:
            raise ValueError("循环或过深调用")
        if PURE.fullmatch(command):
            trace.append(command)
            tests.append(command.split())
            return
        if EXTRA.fullmatch(command):
            excluded.append("发布" if command == "npm publish" else "格式化写回")
            return
        if RESET.fullmatch(command):
            gaps.append("依赖共享重置，未证明独立等价")
            return
        if re.fullmatch(r"npm (?:test|run [\w:-]+)", command):
            name = command.split()[-1]
            if name not in scripts or not scripts[name].strip():
                raise ValueError("缺脚本或空脚本")
            lines = [
                scripts[k] for k in ("pre" + name, name, "post" + name) if k in scripts
            ]
        elif re.fullmatch(r"make [\w-]+", command):
            lines = targets.get(command.split()[1], [])
        elif command in {
            "sh scripts/test.sh",
            "bash scripts/test.sh",
            "sh test.sh",
            "bash test.sh",
        }:
            lines = [
                x.strip()
                for x in shells.get(command.split()[1], "").splitlines()
                if x.strip() and not x.strip().startswith("#")
            ]
        else:
            raise ValueError("动态或未核实命令")
        if not lines:
            raise ValueError("入口为空或无法静态解析")
        trace.append(command)
        for line in lines:
            for part in line.split("&&"):
                inspect(part.strip(), (*seen, command))

    try:
        inspect(entry, ())
    except ValueError as exc:
        gaps.append(str(exc))
    if not tests:
        gaps.append("未识别真实测试入口")
    return {
        "chain": trace,
        "leaves": tests if not gaps else [],
        "excluded": excluded,
        "gaps": gaps,
    }
