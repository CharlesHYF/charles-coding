# -*- coding: utf-8 -*-
"""
引擎测试用的假 Agent：按提示词识别角色，做确定性的改动并输出与 claude -p 相同结构的 JSON
创建日期：2026-12-01
修改日期：2026-12-01
"""

import json
import os
import pathlib
import re
import subprocess
import sys
import time
import uuid
from typing import Any


def bump(name: str) -> int:
    """
    在 FAKE_STATE_DIR 里给某个键计数，返回本次是第几次
    """
    state_dir = pathlib.Path(os.environ["FAKE_STATE_DIR"])
    state_dir.mkdir(parents=True, exist_ok=True)
    counter = state_dir / f"{name}.count"
    value = int(counter.read_text()) + 1 if counter.exists() else 1
    counter.write_text(str(value))
    return value


def scenario() -> set[str]:
    """
    当前测试场景开关，逗号分隔
    """
    return set(os.environ.get("FAKE_SCENARIO", "").split(","))


def git(*args: str) -> str:
    """
    在当前目录执行 git
    """
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def emit(structured: Any = None, text: str = "完成") -> None:
    """
    输出与 claude -p --output-format json 相同结构的结果
    """
    sys.stdout.write(json.dumps({
        "type": "result", "subtype": "success", "is_error": False, "session_id": str(uuid.uuid4()),
        "total_cost_usd": 0.0, "num_turns": 1, "result": text, "structured_output": structured, "permission_denials": [],
        "usage": {"input_tokens": 1, "output_tokens": 1, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0},
    }, ensure_ascii=False))


def resolve_conflicts() -> None:
    """
    按并集解决冲突：去掉冲突标记，保留双方内容
    """
    conflicted = git("diff", "--name-only", "--diff-filter=U").split()
    for name in conflicted:
        path = pathlib.Path(name)
        kept: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(("<<<<<<< ", "=======", ">>>>>>> ")):
                continue
            kept.append(line)
        path.write_text("\n".join(kept) + "\n", encoding="utf-8")


def act_coder(prompt: str) -> None:
    """
    组员：为每个独占的 .py 文件写一个函数与测试，追加 CHANGELOG，然后提交
    """
    match = re.search(r"负责子任务 (\w+)：", prompt)
    subtask = match.group(1) if match else "T1"
    attempt = bump(f"coder-{subtask}")
    if "负责人补充说明" in prompt:
        (pathlib.Path(os.environ["FAKE_STATE_DIR"]) / f"note-{subtask}.seen").write_text("1")
    if "引擎已经把集成分支" in prompt:
        resolve_conflicts()
        git("add", "-A")
        if subprocess.run(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], capture_output=True).returncode == 0:
            git("commit", "-q", "--no-edit")
        emit(text="已解决冲突")
        return
    if f"no_commit_{subtask}" in scenario() and "上一次尝试的失败信息" in prompt:
        emit(text="我认为代码不需要修改：失败来自环境，不是代码问题")
        return
    if f"dispute_{subtask}" in scenario() and "独立验证未通过" in prompt:
        emit(text="反驳：该问题与方案一致，不成立")
        return
    files_line = re.search(r"只允许修改：(.+)", prompt)
    files: list[str] = []
    if files_line:
        for item in files_line.group(1).split(","):
            files.append(item.strip())
    module_name = subtask.lower()
    if files == ["*"] or not files:
        # 单组员模式没有独占文件：按分支名生成模块名，项目里多个任务互不重名
        branch = re.search(r"分支 (\S+?)。", prompt)
        if branch:
            module_name = re.sub(r"[^a-z0-9]", "_", branch.group(1).rsplit("/", 1)[-1])
        files = [f"pkg/{module_name}.py", f"tests/test_{module_name}.py"]
    for name in files:
        path = pathlib.Path(name)
        if name.startswith("pkg/") and name.endswith(".py"):
            path.parent.mkdir(parents=True, exist_ok=True)
            value = 2 if "独立验证未通过" in prompt or attempt > 1 else 1
            path.write_text(f"def value_{module_name}() -> int:\n    return {value}\n", encoding="utf-8")
        elif name.startswith("tests/") and name.endswith(".py"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                f"import unittest\n\nfrom pkg.{module_name} import value_{module_name}\n\n\n"
                f"class ValueTest(unittest.TestCase):\n    def test_value(self) -> None:\n        self.assertGreater(value_{module_name}(), 0)\n",
                encoding="utf-8",
            )
    if f"bad_ascii_{subtask}" in scenario():
        docs = pathlib.Path("docs")
        docs.mkdir(exist_ok=True)
        width = "-" * (6 if attempt == 1 else 8)
        (docs / f"{module_name}.md").write_text(f"# 图\n\n```ascii\n+{width}+\n| 负责人 |\n+{width}+\n```\n", encoding="utf-8")
    if f"drawio_{subtask}" in scenario():
        diagrams = pathlib.Path("docs/diagrams")
        diagrams.mkdir(parents=True, exist_ok=True)
        (diagrams / f"{module_name}.drawio").write_text(pathlib.Path(os.environ["FAKE_DRAWIO"]).read_text(encoding="utf-8"), encoding="utf-8")
        if attempt > 1:
            (diagrams / f"{module_name}.png").write_bytes(b"\x89PNG fake")
    changelog = pathlib.Path("CHANGELOG.md")
    changelog.write_text(changelog.read_text(encoding="utf-8") + f"- 新增 {subtask}\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", f"feat: 实现 {subtask}")
    emit(text=f"{subtask} 已提交")


def act_review(prompt: str, role_key: str) -> None:
    """
    验证者、审查者与组长整体 review：按场景返回通过或带 blocking 的失败
    """
    match = re.search(r"被验证的子任务：(\w+)", prompt)
    subtask = match.group(1) if match else role_key
    attempt = bump(f"review-{subtask}")
    if role_key == "captain" and "review_fail_captain" in scenario() and attempt == 1:
        emit({"verdict": "fail", "findings": [{"severity": "blocking", "file": "pkg/t1.py", "line": 1, "description": "跨组件接口不一致", "evidence": "探测测试 test_api"}], "commands": [{"cmd": "make verify", "exit_code": 0}]})
        return
    if f"verify_fail_{subtask}" in scenario() and attempt == 1:
        emit({"verdict": "fail", "findings": [{"severity": "blocking", "file": "pkg/x.py", "line": 1, "description": "返回值不符合方案", "evidence": "探测测试 test_value"}], "commands": [{"cmd": "make verify", "exit_code": 0}]})
        return
    if f"fake_evidence_{subtask}" in scenario() and attempt == 1:
        emit({"verdict": "pass", "findings": [], "commands": [{"cmd": "make verify", "exit_code": 0}, {"cmd": "python3 -c \"import sys; sys.exit(3)\"", "exit_code": 0}]})
        return
    emit({"verdict": "pass", "findings": [], "commands": [{"cmd": "make verify", "exit_code": 0}]})


def main() -> int:
    """
    解析 -p 提示词与 --json-schema，按角色分派
    """
    args = sys.argv[1:]
    prompt = args[args.index("-p") + 1]
    if os.environ.get("FAKE_SLEEP"):
        time.sleep(float(os.environ["FAKE_SLEEP"]))
    if "负责分析下面的失败" in prompt:
        emit({"tasks": [{"title": "修复 review 问题", "files": ["*"], "spec": "按失败详情修复", "acceptance": ["复现测试通过"]}], "decisions": [{"question": "根因", "choice": "实现缺陷", "reason": "探测测试失败"}]})
    elif "你是组长（captain），负责把一个任务拆给组员" in prompt:
        seen: list[str] = []
        if pathlib.Path("pkg").is_dir():
            for name in sorted(os.listdir("pkg")):
                seen.append(name)
        (pathlib.Path(os.environ["FAKE_STATE_DIR"]) / "captain-saw.txt").write_text("\n".join(seen), encoding="utf-8")
        emit(json.loads(pathlib.Path(os.environ["FAKE_PLAN"]).read_text(encoding="utf-8")))
    elif "你是组员（coder）" in prompt:
        act_coder(prompt)
    elif "你是验证者" in prompt:
        act_review(prompt, "verifier")
    elif "你是审查者" in prompt:
        act_review(prompt, "reviewer")
    else:
        act_review(prompt, "captain")
    return 0


if __name__ == "__main__":
    sys.exit(main())
