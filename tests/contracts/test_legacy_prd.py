"""
核对工作稿引用、只读审计与离线场景交付
创建日期：2026-12-15
修改日期：2026-12-15
"""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / "skills"
DRAFT = (
    "# 采购\n"
    "## Task-001 核对\n关联 REQ-001、AC-001。\n"
    "## REQ-001 订单\n审批岗可核对。\n"
    "## AC-001 取消\n取消后选择不变。\n"
)


class ProductRegression(unittest.TestCase):
    """
    在独立临时目录运行实际分发的命令行入口
    """

    def setUp(self) -> None:
        """
        各用例使用独立工作稿和派生目录
        """
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "工作稿.md"
        self.source.write_text(DRAFT, encoding="utf-8")
        self.out = self.root / "阅读包"

    def _invoke(
        self, script: Path, *args: str, expected: int
    ) -> subprocess.CompletedProcess[str]:
        before = self.source.read_bytes()
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(script), str(self.source), *args],
            cwd=self.root,
            capture_output=True,
            encoding="utf-8",
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, expected, result.stderr or result.stdout)
        self.assertEqual(self.source.read_bytes(), before)
        return result

    def _run(
        self, scene: str, *args: str, expected: int = 0
    ) -> subprocess.CompletedProcess[str]:
        package = self.root / scene
        if not package.exists():
            shutil.copytree(SKILLS / ("charles-prd-" + scene), package)
        return self._invoke(
            package / "scripts/shared/product/publish.py",
            "purchase",
            *args,
            expected=expected,
        )

    def test_required_links_are_task_local(self) -> None:
        """
        已定义但未引用的规则和断言不能补齐另一任务
        """
        valid = json.loads(self._run("new", "--audit", "new").stdout)
        self.assertEqual(valid["issues"], [])
        self.assertEqual(
            valid["tasks"], {"Task-001": ["AC-001", "REQ-001", "Task-001"]}
        )
        self.source.write_text(
            DRAFT + "## Task-002 仅有规则\nREQ-001\n## Task-003 仅有验收\nAC-001\n",
            encoding="utf-8",
        )
        report = json.loads(self._run("new", "--audit", "new", expected=2).stdout)
        self.assertCountEqual(
            report["issues"],
            [
                {"id": "Task-002", "line": 8, "reason": "缺关联 AC"},
                {"id": "Task-003", "line": 10, "reason": "缺关联 REQ"},
            ],
        )

    def test_broken_task_does_not_publish(self) -> None:
        """
        任务重号、悬空引用和空决定阻止输出并指出相关编号
        """
        for body, detail in (
            ("## Task-001 重号\nAC-001", "Task-001"),
            ("## Task-002 悬空\nREQ-099", "Task-002 缺少 REQ-099"),
            ("## DEC-001 审批范围\n ", "DEC-001"),
        ):
            with self.subTest(detail=detail):
                self.source.write_text(DRAFT + body, encoding="utf-8")
                result = self._run("new", "--out", str(self.out), expected=1)
                self.assertIn(detail, result.stderr)
                self.assertFalse(self.out.exists())

    def test_versioned_reference_requires_mapping(self) -> None:
        """
        带历史版本的编号不能悄悄指向同前缀的新规则
        """
        draft = DRAFT.replace("REQ-001", "REQ-1")
        self.source.write_text(
            draft.replace("关联 REQ-1", "关联 REQ-1.0-001"), encoding="utf-8"
        )
        for entry in ("new", "legacy", "update", "review"):
            with self.subTest(entry=entry):
                denied = self._run(entry, "--id", "Task-001", expected=1)
                self.assertIn("映射", denied.stderr)
                self.assertIn("REQ-1.0-001", denied.stderr)
        self.source.write_text(draft, encoding="utf-8")
        mapped = json.loads(self._run("review", "--id", "Task-001").stdout)
        self.assertEqual(mapped["items"]["REQ-1"]["body"], "审批岗可核对。")

    def test_transitive_lookup_and_blocking_cycle(self) -> None:
        """
        普通互引可反查，真正的循环前置必须标出闭环
        """
        draft = (
            DRAFT.replace("审批岗可核对。", "前置：REQ-002")
            + "## REQ-002 权限\n审批岗可核对 REQ-001。\n"
            + "## DEC-001 另一流程\n仅仓管可操作。\n"
        )
        self.source.write_text(draft, encoding="utf-8")
        items = json.loads(self._run("review", "--id", "Task-001").stdout)["items"]
        self.assertEqual(set(items), {"REQ-001", "REQ-002", "Task-001", "AC-001"})
        self.assertEqual(items["REQ-002"]["back"], ["REQ-001"])
        self.source.write_text(
            draft.replace("审批岗可核对 REQ-001。", "前置：REQ-001"), encoding="utf-8"
        )
        result = self._run("review", "--id", "Task-001", expected=1)
        self.assertIn("REQ-001 → REQ-002 → REQ-001", result.stderr)

    def test_existing_change_does_not_approve_revision(self) -> None:
        """
        旧记录不能抵充本次变更，沿引用核对受影响的任务
        """
        original = DRAFT + "## CHG-001 首次核对\n关联 REQ-001。\n"
        frozen = self.root / "冻结.md"
        frozen.write_text(original, encoding="utf-8")
        digest = hashlib.sha256(frozen.read_bytes()).hexdigest()
        args = ("--audit", "update", "--base", str(frozen), "--base-sha256", digest)
        updated = original.replace("审批岗", "财务岗")
        self.source.write_text(updated, encoding="utf-8")
        report = json.loads(self._run("update", *args, expected=2).stdout)
        self.assertEqual(
            report["issues"], [{"id": "", "line": 1, "reason": "缺本次变更记录"}]
        )
        self.source.write_text(
            updated + "## CHG-002 改由财务核对\nREQ-001 仅新单适用，旧单不变。\n",
            encoding="utf-8",
        )
        revised = json.loads(self._run("update", *args).stdout)
        self.assertEqual(revised["diff"]["added"], ["CHG-002"])
        self.assertIn("Task-001", revised["diff"]["affected"])
        self.assertEqual(frozen.read_text(encoding="utf-8"), original)

    def test_review_never_repairs_in_place(self) -> None:
        """
        评审保留历史标注与表格原文，不接受同时导出
        """
        body = (
            "## DEC-002 操作路径\n待确认\n"
            "| 路径 | 1. 核对 2. 取消 |\n"
            "<!--annotation:order-->\n<svg>\n\n</svg>\n<!--/annotation-->\n"
        )
        self.source.write_text(DRAFT + body, encoding="utf-8")
        result = self._run("review", "--audit", "review", expected=2)
        issues = json.loads(result.stdout)["issues"]
        self.assertEqual(len(issues), 1)
        self.assertEqual((issues[0]["id"], issues[0]["line"]), ("DEC-002", 8))
        self._run("review", "--audit", "review", "--out", str(self.out), expected=2)
        self.assertFalse(self.out.exists())

    def test_only_recognized_scenes_are_packaged(self) -> None:
        """
        按任务打包已识别的内置场景，忽略旁置文件和未知场景
        """
        self.source.write_text(
            DRAFT.replace(
                "关联",
                "场景 shop.html?case=sold。场景 orders.html?case=sold。"
                "[详情](prototype/article.html?case=direct) [草图](local.html) 关联",
            ),
            encoding="utf-8",
        )
        (self.root / "local.html").write_text("非内置样例", encoding="utf-8")
        self._run("new", "--out", str(self.out))
        assets = self.out / "prototype"
        self.assertCountEqual(
            list(assets.iterdir()), [assets / "shop.html", assets / "article.html"]
        )
        reader = (self.out / "reader.html").read_text(encoding="utf-8")
        self.assertIn("prototype/shop.html?case=sold", reader)
        self.assertNotIn("prototype/orders.html", reader)
        self.assertNotIn("非内置样例", reader)
        self.assertFalse((self.out / "local.html").exists())

    def test_restricted_audiences_do_not_inherit_prototypes(self) -> None:
        """
        同一稿件的内部、评审和外发副本遵守各自范围
        """
        self.source.write_text(
            DRAFT.replace("关联", "场景 orders.html?case=partial。关联")
            + "## OBS-001 受限观察\n仅内部 试用记录\n证据：样本甲\n",
            encoding="utf-8",
        )
        self._run("legacy", "--out", str(self.out), "--audience", "internal")
        self.assertTrue((self.out / "prototype/orders.html").is_file())
        policy_path = self.root / "scope.json"
        for audience in ("review", "external"):
            with self.subTest(audience=audience):
                policy = {
                    "audience": audience,
                    "draft": "purchase",
                    "source": hashlib.sha256(self.source.read_bytes()).hexdigest(),
                    "title": "订单核对",
                    "items": ["Task-001", "REQ-001", "AC-001"],
                    "forbidden": ["试用记录"],
                }
                policy_path.write_text(json.dumps(policy), encoding="utf-8")
                target = self.root / ("out-" + audience)
                self._run(
                    "legacy",
                    "--out",
                    str(target),
                    "--audience",
                    audience,
                    "--policy",
                    str(policy_path),
                )
                self.assertFalse((target / "prototype").exists())
                index = json.loads((target / "index.json").read_bytes())
                self.assertCountEqual(index["items"], policy["items"])
                self.assertEqual(
                    index["source"],
                    hashlib.sha256((target / "source.md").read_bytes()).hexdigest(),
                )
                self.assertNotIn(
                    "试用记录", (target / "reader.html").read_text(encoding="utf-8")
                )

    def test_document_scan_preserves_line_numbers(self) -> None:
        """
        保留合法符号和围栏代码，按原文行号指出正文违规
        """
        script = SKILLS / "charles-prd-review/scripts/shared/coding/check_docs.py"
        valid = "# 订单\n《审批》\t→ 详情\n```text\n\u300c示例\u300d\n```\n"
        self.source.write_text(valid, encoding="utf-8")
        self._invoke(script, expected=0)
        self.source.write_text(
            valid + "\u300c订单\u300d\n状态\u2014成功\n", encoding="utf-8"
        )
        result = self._invoke(script, expected=1)
        self.assertEqual(len(result.stdout.splitlines()), 2)
        self.assertIn(f"{self.source}:6 ", result.stdout)
        self.assertIn(f"{self.source}:7 ", result.stdout)
