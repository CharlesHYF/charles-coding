# -*- coding: utf-8 -*-
"""
编排引擎端到端测试：假 Agent + 本地 bare 远端，覆盖成功路径与各条失败路径，不调用任何模型
创建日期：2026-12-01
修改日期：2026-12-01
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEAM = ROOT / "tools" / "team" / "team.py"
FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures"
NOTES_REF = "refs/notes/charles-coding-verify"


def sh(cwd: pathlib.Path, cmd: str) -> str:
    """
    执行 shell 命令并返回输出，失败抛异常
    """
    return subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


class Sandbox:
    """
    一个沙盒：bare 远端（装合并条件钩子）+ 工作仓库 + 假 Agent 配置
    """

    def __init__(self, root: pathlib.Path) -> None:
        self.root = root
        self.remote = root / "remote.git"
        self.work = root / "work"
        self.state = root / "fake-state"
        sh(root, f"git init -q --bare -b main {self.remote}")
        shutil.copy(FIXTURES / "pre-receive", self.remote / "hooks" / "pre-receive")
        shutil.copy(ROOT / "tools" / "team" / "check_verification.py", self.remote / "hooks" / "check_verification.py")
        os.chmod(self.remote / "hooks" / "pre-receive", 0o755)
        self.work.mkdir()
        (self.work / "pkg").mkdir()
        (self.work / "tests").mkdir()
        (self.work / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (self.work / "tests" / "__init__.py").write_text("", encoding="utf-8")
        (self.work / "CHANGELOG.md").write_text("# 变更记录\n\n", encoding="utf-8")
        (self.work / ".gitignore").write_text("__pycache__/\n*.pyc\n", encoding="utf-8")
        (self.work / "tests" / "test_base.py").write_text("import unittest\n\n\nclass BaseTest(unittest.TestCase):\n    def test_base(self) -> None:\n        self.assertTrue(True)\n", encoding="utf-8")
        (self.work / "Makefile").write_text("verify:\n\t@python3 -m unittest discover -s tests -t . -q\n\nci: verify\n", encoding="utf-8")
        sh(self.work, "git init -q -b main && git config user.name tester && git config user.email tester@example.com")
        sh(self.work, f"git add -A && git commit -qm init && git remote add origin {self.remote} && git push -q origin main && git fetch -q origin")

    def config(self, extra: dict | None = None) -> pathlib.Path:
        """
        写引擎配置：假 Agent、短超时、本地模式
        """
        config = {
            "agent_command": [sys.executable, str(FIXTURES / "fake_agent.py")],
            "ci_command": "make verify",
            "timeouts_s": {"captain": 30, "coder": 30, "verifier": 30, "reviewer": 30},
        }
        if extra:
            config.update(extra)
        path = self.root / "config.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        return path

    def plan(self, tasks: list[dict], shared: list[str], union: list[str]) -> pathlib.Path:
        """
        写预设计划
        """
        path = self.root / "plan.json"
        path.write_text(json.dumps({"tasks": tasks, "shared_files": shared, "union_files": union, "decisions": []}), encoding="utf-8")
        return path

    def env(self, scenario: str = "", sleep: str = "") -> dict[str, str]:
        """
        假 Agent 的环境变量
        """
        env = dict(os.environ, FAKE_STATE_DIR=str(self.state), FAKE_SCENARIO=scenario, FAKE_PLAN=str(self.root / "plan.json"),
                   FAKE_DRAWIO=str(ROOT / "tests" / "graph" / "fixtures" / "good.drawio"))
        if sleep:
            env["FAKE_SLEEP"] = sleep
        return env

    def team(self, *args: str, scenario: str = "", sleep: str = "") -> subprocess.CompletedProcess:
        """
        调用引擎命令行
        """
        return subprocess.run([sys.executable, str(TEAM), *args], cwd=self.work, capture_output=True, text=True, env=self.env(scenario, sleep), timeout=300)

    def state_of(self, task: str) -> dict:
        """
        读取运行状态
        """
        return json.loads((self.work / ".charles-coding" / "runs" / task / "state.json").read_text(encoding="utf-8"))


def subtask(tid: str, deps: list[str]) -> dict:
    """
    构造一个子任务
    """
    name = tid.lower()
    return {"id": tid, "title": f"实现 {tid}", "files": [f"pkg/{name}.py", f"tests/test_{name}.py"], "depends_on": deps,
            "change_type": "new-feature", "spec": f"实现 value_{name}", "acceptance": ["返回正数"]}


class EngineFlowTest(unittest.TestCase):
    """
    每个测试一个独立沙盒
    """

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.box = Sandbox(pathlib.Path(self.temp_dir.name))

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def run_team(self, task: str, tasks: list[dict], union: list[str], scenario: str = "", extra: dict | None = None, stop_after: str = "") -> subprocess.CompletedProcess:
        """
        用预设计划启动一次团队运行
        """
        plan = self.box.plan(tasks, ["CHANGELOG.md"], union)
        args = ["run", "--repo", ".", "--task", task, "--mode", "local", "--preset-plan", str(plan), "--config", str(self.box.config(extra))]
        if stop_after:
            args += ["--stop-after", stop_after]
        return self.box.team(*args, scenario=scenario)

    def test_success_path_merges_main_through_hook(self) -> None:
        proc = self.run_team("demo", [subtask("T1", []), subtask("T2", ["T1"]), subtask("T3", ["T1"])], ["CHANGELOG.md"])
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-2000:])
        state = self.box.state_of("demo")
        self.assertEqual(state["run_state"], "DONE")
        remote_log = sh(self.box.remote, "git log --format=%s main")
        self.assertIn("feat(demo)", remote_log)
        self.assertIn("main 更新满足合并条件", proc.stdout)
        self.assertTrue((self.box.work / ".charles-coding" / "runs" / "demo" / "REPORT.md").exists())
        # 组员分支不上远端；合并 main 后任务分支与组员分支全部清理，运行目录保留
        self.assertEqual(sh(self.box.remote, "git branch --list 'feature/*' 'agents/*'"), "")
        self.assertEqual(sh(self.box.work, "git branch --list 'feature/demo' 'agents/feature/demo-*'"), "")
        self.assertFalse((self.box.work / ".charles-coding" / "wt" / "demo" / "_integration").exists())

    def test_conflict_without_union_is_resolved(self) -> None:
        proc = self.run_team("conflict", [subtask("T1", []), subtask("T2", []), subtask("T3", [])], [], stop_after="tasks")
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:])
        state = self.box.state_of("conflict")
        self.assertGreaterEqual(state["metrics"].get("conflicts", 0), 1)
        merged = 0
        for task in state["tasks"].values():
            if task["state"] == "MERGED":
                merged += 1
        self.assertEqual(merged, 3)

    def test_union_files_avoid_conflicts(self) -> None:
        proc = self.run_team("union", [subtask("T1", []), subtask("T2", []), subtask("T3", [])], ["CHANGELOG.md"], stop_after="tasks")
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:])
        self.assertEqual(self.box.state_of("union")["metrics"].get("conflicts", 0), 0)

    def test_verify_fail_then_fixed(self) -> None:
        proc = self.run_team("verify", [subtask("T1", [])], [], scenario="verify_fail_T1", extra={"min_tasks": 1}, stop_after="tasks")
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:])
        task = self.box.state_of("verify")["tasks"]["T1"]
        self.assertEqual(task["counters"]["verify_fail"], 1)
        self.assertEqual(task["state"], "MERGED")

    def test_fake_evidence_is_rejected_and_reverified(self) -> None:
        proc = self.run_team("evidence", [subtask("T1", [])], [], scenario="fake_evidence_T1", stop_after="tasks")
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:])
        self.assertIn("evidence_invalid", proc.stdout)
        self.assertEqual(self.box.state_of("evidence")["tasks"]["T1"]["counters"]["verifier_stuck"], 1)

    def test_dispute_goes_to_new_verifier(self) -> None:
        proc = self.run_team("dispute", [subtask("T1", [])], [], scenario="verify_fail_T1,dispute_T1", stop_after="tasks")
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:])
        task = self.box.state_of("dispute")["tasks"]["T1"]
        self.assertEqual(task["counters"]["dispute"], 1)
        self.assertEqual(task["state"], "MERGED")

    def test_environment_ci_failure_blocks_and_cancels_dependents(self) -> None:
        proc = self.run_team("envfail", [subtask("T1", []), subtask("T2", ["T1"])], [], scenario="no_commit_T1", extra={"faults": {"T1": ["ci_fail_always"]}})
        self.assertEqual(proc.returncode, 3, proc.stdout[-2000:])
        state = self.box.state_of("envfail")
        self.assertEqual(state["tasks"]["T1"]["state"], "BLOCKED")
        self.assertEqual(state["tasks"]["T2"]["state"], "CANCELLED")
        blocked = (self.box.work / ".charles-coding" / "runs" / "envfail" / "BLOCKED.md").read_text(encoding="utf-8")
        self.assertIn("环境类失败", blocked)

    def test_stuck_agent_exhausts_and_blocks(self) -> None:
        plan = self.box.plan([subtask("T1", [])], ["CHANGELOG.md"], [])
        config = self.box.config({"timeouts_s": {"captain": 30, "coder": 2, "verifier": 30, "reviewer": 30}})
        proc = self.box.team("run", "--repo", ".", "--task", "stuck", "--mode", "local", "--preset-plan", str(plan), "--config", str(config), sleep="5")
        self.assertEqual(proc.returncode, 3, proc.stdout[-2000:])
        task = self.box.state_of("stuck")["tasks"]["T1"]
        self.assertEqual(task["counters"]["stuck"], 2)
        self.assertEqual(task["state"], "BLOCKED")
        resumed = self.box.team("resume", "--repo", ".", "--task", "stuck", "--note", "先只实现函数本身")
        self.assertEqual(resumed.returncode, 0, resumed.stdout[-2000:])
        self.assertTrue((self.box.state / "note-T1.seen").exists())
        self.assertEqual(self.box.state_of("stuck")["run_state"], "DONE")

    def test_stop_and_resume(self) -> None:
        plan = self.box.plan([subtask("T1", []), subtask("T2", ["T1"])], ["CHANGELOG.md"], ["CHANGELOG.md"])
        config = self.box.config()
        args = [sys.executable, str(TEAM), "run", "--repo", ".", "--task", "stopper", "--mode", "local", "--preset-plan", str(plan), "--config", str(config), "--stop-after", "tasks"]
        proc = subprocess.Popen(args, cwd=self.box.work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=self.box.env(sleep="3"))
        time.sleep(2)
        self.box.team("stop", "--repo", ".", "--task", "stopper")
        output, _ = proc.communicate(timeout=60)
        self.assertEqual(proc.returncode, 4, output[-2000:])
        self.assertEqual(self.box.state_of("stopper")["run_state"], "STOPPED")
        resumed = self.box.team("resume", "--repo", ".", "--task", "stopper")
        self.assertEqual(resumed.returncode, 0, resumed.stdout[-2000:])
        self.assertEqual(self.box.state_of("stopper")["run_state"], "TASKS_DONE")

    def test_ship_and_revert(self) -> None:
        sh(self.box.work, "git switch -q -c agents/feature/typo && printf 'def value_x() -> int:\\n    return 1\\n' > pkg/x.py")
        (self.box.work / "tests" / "test_x.py").write_text("import unittest\n\nfrom pkg.x import value_x\n\n\nclass XTest(unittest.TestCase):\n    def test_value(self) -> None:\n        self.assertEqual(value_x(), 1)\n", encoding="utf-8")
        sh(self.box.work, "git add -A && git commit -qm 'fix: 修正返回值'")
        config = self.box.config()
        shipped = self.box.team("ship", "--repo", ".", "--task", "typo", "--branch", "agents/feature/typo", "--mode", "local", "--config", str(config))
        self.assertEqual(shipped.returncode, 0, shipped.stdout[-2000:] + shipped.stderr[-1000:])
        self.assertIn("ship_source", shipped.stdout)
        self.assertIn("feat(typo)", sh(self.box.remote, "git log -1 --format=%s main"))
        merged = sh(self.box.remote, "git rev-parse main")
        reverted = self.box.team("revert", "--repo", ".", "--task", "typo", "--sha", merged, "--reason", "测试回滚")
        self.assertEqual(reverted.returncode, 0, reverted.stdout[-2000:])
        self.assertIn("Revert", sh(self.box.remote, "git log -1 --format=%s main"))

    def test_hook_rejects_unverified_push(self) -> None:
        sh(self.box.work, "echo x >> CHANGELOG.md && git commit -qam 'docs: 直推'")
        proc = subprocess.run(["git", "push", "origin", "HEAD:main"], cwd=self.box.work, capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("未经验证的直接推送", proc.stderr)

    def test_review_failure_goes_to_captain_triage(self) -> None:
        proc = self.run_team("triage", [subtask("T1", []), subtask("T2", [])], ["CHANGELOG.md"], scenario="review_fail_captain")
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:])
        self.assertIn("triage_done", proc.stdout)
        state = self.box.state_of("triage")
        self.assertEqual(state["tasks"]["R1-1"]["state"], "MERGED")
        self.assertEqual(state["run_state"], "DONE")
        decisions = (self.box.work / ".charles-coding" / "runs" / "triage" / "decisions.md").read_text(encoding="utf-8")
        self.assertIn("根因", decisions)

    def test_injected_review_finding_goes_to_captain(self) -> None:
        extra = {"faults": {"_integration_review": ["extra_finding_once|缺少跨组件的端到端测试"]}}
        proc = self.run_team("inject", [subtask("T1", []), subtask("T2", [])], ["CHANGELOG.md"], extra=extra)
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:])
        self.assertIn("fault_injected", proc.stdout)
        self.assertEqual(self.box.state_of("inject")["tasks"]["R1-1"]["state"], "MERGED")

    def test_program_runs_tasks_in_dependency_order(self) -> None:
        config = self.box.config()
        plan = {
            "program": "shop", "title": "演示项目", "max_parallel": 2, "mode": "local", "config": str(config),
            "tasks": [
                {"id": "shop-base", "title": "基础", "spec": "实现基础模块", "depends_on": [], "mode": "single"},
                {"id": "shop-order", "title": "订单", "spec": "实现订单模块", "depends_on": ["shop-base"], "mode": "single"},
                {"id": "shop-cart", "title": "购物车", "spec": "实现购物车模块", "depends_on": ["shop-base"], "mode": "single"},
            ],
        }
        plan_path = self.box.root / "program.json"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
        proc = self.box.team("program", "--repo", ".", "--plan", str(plan_path))
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-1000:])
        state = json.loads((self.box.work / ".charles-coding" / "programs" / "shop" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["program_state"], "DONE")
        for entry in state["tasks"].values():
            self.assertEqual(entry["status"], "done")
        log = sh(self.box.remote, "git log --format=%s main")
        self.assertIn("feat(shop-base)", log)
        self.assertIn("feat(shop-order)", log)
        self.assertIn("feat(shop-cart)", log)
        events = (self.box.work / ".charles-coding" / "programs" / "shop" / "events.jsonl").read_text(encoding="utf-8")
        self.assertLess(events.index("任务 shop-base 已合并 main"), events.index("开始任务 shop-order"))
        self.assertTrue((self.box.work / ".charles-coding" / "programs" / "shop" / "REPORT.md").exists())

    def test_captain_plans_on_latest_main(self) -> None:
        self.box.plan([subtask("T1", []), subtask("T2", []), subtask("T3", [])], ["CHANGELOG.md"], ["CHANGELOG.md"])
        config = self.box.config()
        plan = {
            "program": "chain", "max_parallel": 1, "mode": "local", "config": str(config),
            "tasks": [
                {"id": "chain-base", "title": "基础", "spec": "实现基础模块", "depends_on": [], "mode": "single"},
                {"id": "chain-team", "title": "后续", "spec": "基于基础模块实现后续功能", "depends_on": ["chain-base"], "mode": "team"},
            ],
        }
        plan_path = self.box.root / "chain.json"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
        proc = self.box.team("program", "--repo", ".", "--plan", str(plan_path))
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:])
        saw = (self.box.state / "captain-saw.txt").read_text(encoding="utf-8")
        self.assertIn("chain_base_1.py", saw, "组长拆计划时应看到前置任务已合并进 main 的代码")

    def test_reset_clears_run_and_branches(self) -> None:
        proc = self.run_team("resettable", [subtask("T1", [])], ["CHANGELOG.md"], scenario="no_commit_T1", extra={"faults": {"T1": ["ci_fail_always"]}})
        self.assertEqual(proc.returncode, 3)
        reset = self.box.team("reset", "--repo", ".", "--task", "resettable")
        self.assertEqual(reset.returncode, 0, reset.stdout + reset.stderr)
        self.assertFalse((self.box.work / ".charles-coding" / "runs" / "resettable").exists())
        archived = list((self.box.work / ".charles-coding" / "runs" / "_reset").glob("resettable-*/BLOCKED.md"))
        self.assertEqual(len(archived), 1, "重置后原运行的报告与日志要归档")
        self.assertEqual(sh(self.box.work, "git branch --list 'feature/resettable' 'agents/feature/resettable-*'"), "")
        self.assertEqual(sh(self.box.remote, "git branch --list 'feature/resettable' 'agents/feature/resettable-*'"), "")

    def test_misaligned_ascii_diagram_fails_ci_gate(self) -> None:
        task = subtask("T1", [])
        task["files"].append("docs/*")
        proc = self.run_team("ascii", [task], ["CHANGELOG.md"], scenario="bad_ascii_T1", stop_after="tasks")
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:])
        state = self.box.state_of("ascii")["tasks"]["T1"]
        self.assertEqual(state["counters"]["ci_fail"], 1)
        self.assertEqual(state["state"], "MERGED")

    def test_drawio_without_png_fails_ci_gate(self) -> None:
        task = subtask("T1", [])
        task["files"].append("docs/*")
        proc = self.run_team("drawio", [task], ["CHANGELOG.md"], scenario="drawio_T1", extra={"graph_export_check": False}, stop_after="tasks")
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:])
        state = self.box.state_of("drawio")["tasks"]["T1"]
        self.assertEqual(state["counters"]["ci_fail"], 1)
        self.assertEqual(state["state"], "MERGED")

    def test_program_rejects_cycle(self) -> None:
        plan = {"program": "loop", "tasks": [
            {"id": "a-task", "spec": "x", "depends_on": ["b-task"]},
            {"id": "b-task", "spec": "y", "depends_on": ["a-task"]},
        ]}
        plan_path = self.box.root / "loop.json"
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        proc = self.box.team("program", "--repo", ".", "--plan", str(plan_path))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("任务依赖存在环", proc.stderr)


if __name__ == "__main__":
    unittest.main()
