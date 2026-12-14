# -*- coding: utf-8 -*-
"""
编排引擎单元测试：计划校验、合并预留、角色模型配置、规范原文抽取与提示词渲染
创建日期：2026-12-01
修改日期：2026-12-02
"""

import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "team"))
import engine  # noqa: E402
import support  # noqa: E402


def task(tid: str, files: list[str], deps: list[str]) -> dict:
    """
    构造一个计划子任务
    """
    return {"id": tid, "title": tid, "files": files, "depends_on": deps, "change_type": "new-feature", "spec": "s", "acceptance": ["a"]}


class ValidatePlanTest(unittest.TestCase):
    """
    validate_plan 的放行与拒绝
    """

    def setUp(self) -> None:
        self.run_obj = engine.Run(pathlib.Path("."), "unit")
        self.run_obj.config = dict(engine.DEFAULT_CONFIG)

    def test_valid_plan(self) -> None:
        plan = {"tasks": [task("T1", ["a.py"], []), task("T2", ["b.py"], ["T1"]), task("T3", ["c.py"], ["T1"])], "shared_files": ["x.md"], "union_files": ["x.md"]}
        self.assertEqual(self.run_obj.validate_plan(plan), [])

    def test_cycle_rejected(self) -> None:
        plan = {"tasks": [task("T1", ["a.py"], ["T3"]), task("T2", ["b.py"], ["T1"]), task("T3", ["c.py"], ["T2"])], "shared_files": []}
        self.assertIn("依赖存在环", self.run_obj.validate_plan(plan))

    def test_overlap_rejected_but_shared_allowed(self) -> None:
        plan = {"tasks": [task("T1", ["a.py", "s.py"], []), task("T2", ["a.py", "s.py"], []), task("T3", ["c.py"], [])], "shared_files": ["s.py"]}
        self.assertEqual(self.run_obj.validate_plan(plan), ["文件 a.py 同时属于 T1 与 T2"])

    def test_union_must_be_shared(self) -> None:
        plan = {"tasks": [task("T1", ["a.py"], []), task("T2", ["b.py"], []), task("T3", ["c.py"], [])], "shared_files": [], "union_files": ["x.md"]}
        self.assertIn("union_files 中的 x.md 不在 shared_files 里", self.run_obj.validate_plan(plan))

    def test_missing_dependency_and_count(self) -> None:
        problems = self.run_obj.validate_plan({"tasks": [task("T1", ["a.py"], ["T9"])], "shared_files": []})
        self.assertIn("T1 依赖不存在的 T9", problems)
        found = False
        for problem in problems:
            if "子任务数 1" in problem:
                found = True
        self.assertTrue(found)


class MergeReservationTest(unittest.TestCase):
    """
    合并预留：有预留时只放行预留者，预留者结束后解除
    """

    def setUp(self) -> None:
        self.run_obj = engine.Run(pathlib.Path("/nonexistent"), "unit")
        self.run_obj.save = lambda: None
        self.run_obj.event = lambda *args, **kwargs: None
        self.run_obj.state = {"tasks": {"T1": {"id": "T1", "state": "MERGE_QUEUED"}, "T2": {"id": "T2", "state": "CODING"}}, "merge_reservation": ""}

    def test_no_reservation_passes_all(self) -> None:
        queued = [self.run_obj.state["tasks"]["T1"]]
        self.assertEqual(self.run_obj.mergeable(queued), queued)

    def test_reservation_holds_others(self) -> None:
        self.run_obj.reserve(self.run_obj.state["tasks"]["T2"])
        self.assertEqual(self.run_obj.mergeable([self.run_obj.state["tasks"]["T1"]]), [])

    def test_reservation_released_when_holder_blocked(self) -> None:
        self.run_obj.reserve(self.run_obj.state["tasks"]["T2"])
        self.run_obj.state["tasks"]["T2"]["state"] = "BLOCKED"
        queued = [self.run_obj.state["tasks"]["T1"]]
        self.assertEqual(self.run_obj.mergeable(queued), queued)
        self.assertEqual(self.run_obj.state["merge_reservation"], "")


class ModelConfigTest(unittest.TestCase):
    """
    角色模型：项目配置覆盖用户配置覆盖默认值，验证者与组员不能同模型
    """

    def test_defaults_and_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as home_dir, tempfile.TemporaryDirectory() as repo_dir:
            home = pathlib.Path(home_dir)
            repo = pathlib.Path(repo_dir)
            (home / ".claude" / "rules").mkdir(parents=True)
            (home / ".claude" / "rules" / "charles-coding-models.md").write_text("# 注释\nverifier: haiku\ncaptain: fable medium\n", encoding="utf-8")
            (repo / ".claude").mkdir()
            (repo / ".claude" / "charles-coding-models.md").write_text("verifier: opus xhigh\nunknown: x\n", encoding="utf-8")
            models = support.load_models(repo, home)
            self.assertEqual(models["verifier"], {"model": "opus", "effort": "xhigh"})
            self.assertEqual(models["captain"], {"model": "fable", "effort": "medium"})
            self.assertEqual(models["coder"], {"model": "sonnet", "effort": "high"})
            self.assertNotIn("unknown", models)

    def test_same_model_conflict(self) -> None:
        models = {"captain": {"model": "opus", "effort": ""}, "coder": {"model": "sonnet", "effort": ""}, "verifier": {"model": "sonnet", "effort": ""}, "reviewer": {"model": "opus", "effort": ""}}
        problems = support.model_conflicts(models)
        self.assertEqual(len(problems), 1)
        self.assertIn("verifier", problems[0])


class AgentCommandTest(unittest.TestCase):
    """
    无头 Agent 命令行：隔离用户级配置，只留引擎允许的工具
    """

    def test_isolated_from_user_config(self) -> None:
        run_obj = engine.Run(pathlib.Path("/tmp/shop-repo"), "cart")
        run_obj.config = {"agent_command": ["claude"], "title": "购物车"}
        run_obj.models = {"coder": {"model": "sonnet", "effort": "high"}}
        cmd = run_obj.build_agent_command("coder", "T1-code-1", "做事", None)
        self.assertIn("--disable-slash-commands", cmd)
        self.assertIn("--strict-mcp-config", cmd)
        self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "project,local")
        self.assertEqual(cmd[cmd.index("--permission-mode") + 1], "dontAsk")
        self.assertEqual(cmd[cmd.index("--effort") + 1], "high")
        self.assertNotIn("Skill", cmd[cmd.index("--allowedTools") + 1:cmd.index("--disallowedTools")])


class SessionNameTest(unittest.TestCase):
    """
    无头 Agent 的会话显示名：角色、任务与做的事
    """

    def test_readable_names(self) -> None:
        run_obj = engine.Run(pathlib.Path("/tmp/shop-repo"), "cart")
        run_obj.config = {"program_name": "shop-lite", "title": "购物车与结算"}
        self.assertEqual(run_obj.session_name("captain", "plan-1"), "shop-lite-购物车与结算-组长计划第1次")
        self.assertEqual(run_obj.session_name("coder", "T2-code-1"), "shop-lite-购物车与结算-T2组员编码第1次")
        self.assertEqual(run_obj.session_name("verifier", "T2-verify-1-ab12cd34"), "shop-lite-购物车与结算-T2验证者第1次")
        self.assertEqual(run_obj.session_name("reviewer", "pr-review-1-a1"), "shop-lite-购物车与结算-审查者PR审查第1次")
        self.assertEqual(run_obj.session_name("captain", "triage-C1"), "shop-lite-购物车与结算-组长分析失败C1")

    def test_project_defaults_to_repo_name(self) -> None:
        run_obj = engine.Run(pathlib.Path("/tmp/shop-repo"), "fix-typo")
        run_obj.config = {}
        self.assertEqual(run_obj.session_name("verifier", "ship-verify-a1"), "shop-repo-fix-typo-验证者直接做验证")


class RulesInjectionTest(unittest.TestCase):
    """
    规范原文内联：红线、语言规范、playbook 与提示词模板
    """

    def test_hard_rules_from_skill(self) -> None:
        rules = support.hard_rules()
        self.assertIn("注释用中文", rules)
        self.assertNotIn("## ", rules)

    def test_language_rules_by_extension(self) -> None:
        text = support.language_rules(["src/app/main.py", "src/lib.rs", "README.md"])
        self.assertIn("Python", text)
        self.assertIn("Rust", text)
        self.assertIn("未对应到具体语言", support.language_rules(["README.md"]))

    def test_playbook_by_change_type(self) -> None:
        self.assertIn("复现测试", support.playbook("bugfix"))

    def test_render_replaces_placeholders(self) -> None:
        text = support.render("coder-feedback.md", attempt=2, feedback="CI 失败")
        self.assertIn("第 2 次尝试", text)
        self.assertIn("CI 失败", text)
        self.assertNotIn("{", text)

    def test_doc_rules_only_when_docs_involved(self) -> None:
        self.assertIn("不涉及文档与图", support.doc_rules(["pkg/a.py"], "实现函数"))
        rules = support.doc_rules(["pkg/a.py"], "同时更新 README 并画架构图")
        self.assertIn("check_ascii.py", rules)
        self.assertNotIn("<skill 目录>", rules)
        self.assertTrue(support.needs_doc_rules(["docs/modules/a.md"], ""))

    def test_markdown_section(self) -> None:
        text = "# 标题\n\n## 甲\n内容甲\n\n## 乙\n内容乙\n"
        self.assertEqual(support.markdown_section(text, "甲"), "内容甲")


if __name__ == "__main__":
    unittest.main()
