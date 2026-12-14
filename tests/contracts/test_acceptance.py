"""R02 验收编号、行为轨迹和单入口治理的正反例。"""

import shutil
import tempfile
import unittest
from pathlib import Path

from tools.acceptance import ROOT, catalogue, governance, replay, report
from tools.resources.manifest import Invalid


class Acceptance(unittest.TestCase):
    def copy(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for name in ("docs/modules", "skills", "standards/common", "standards/product"):
            shutil.copytree(ROOT / name, root / name)
        (root / "docs/m0").mkdir()
        for file in ("acceptance.csv", "stages.csv", "evidence.csv"):
            shutil.copy(ROOT / "docs/m0" / file, root / "docs/m0")
        (root / "tools").mkdir()
        shutil.copy(ROOT / "tools/sync.py", root / "tools")
        return root

    def test_all_clauses(self):
        result = report(ROOT)
        self.assertEqual(result["requirements"], 946)
        self.assertGreaterEqual(result["withHistory"], 88)
        self.assertEqual(result["withHistory"] + len(result["missingHistory"]), 946)
        self.assertIn("T06", result["items"])
        self.assertEqual(result["behaviorCases"], 17)
        self.assertIsNone(result["replay"])

    def test_no_silent_baseline_change(self):
        root = self.copy()
        path = root / "docs/m0/acceptance.csv"
        path.write_bytes(path.read_bytes().replace(b'"TS06"', b'"TS07"'))
        with self.assertRaises(Invalid):
            catalogue(root)

    def test_unlisted_requirement(self):
        root = self.copy()
        path = root / "docs/modules/charles-mode.md"
        path.write_text(path.read_text() + "\n- MO85 新增验收\n")
        with self.assertRaises(Invalid):
            catalogue(root)

    def test_evidence_integrity(self):
        root = self.copy()
        path = root / "docs/m0/evidence.csv"
        original = path.read_text()
        line = original.splitlines()[1]
        for modified in (
            original + line + "\n",
            original.replace(",S02,", ",S99,", 1),
            original.replace(",通过,", ",已发版,", 1),
        ):
            path.write_text(modified)
            with self.assertRaises(Invalid):
                catalogue(root)

    def test_rules(self):
        root = self.copy()
        self.assertEqual(governance(root), governance(ROOT))
        for name in (
            "charles-mode/references/shared/mode/03.md",
            "charles-review/references/shared/common/boundaries.md",
            "charles-debug/SKILL.md",
        ):
            path = root / "skills" / name
            data = path.read_bytes()
            path.write_text("无授权规则")
            with self.assertRaises(Invalid):
                governance(root)
            path.write_bytes(data)
        (root / "skills/charles-feature/scripts/shared/auto").mkdir()
        with self.assertRaises(Invalid):
            governance(root)

    def test_replay(self):
        sample = {
            "id": "MO83",
            "kind": "simulation",
            "run": "a",
            "skill": "charles-mode",
            "prompt": "费用未确认，只推荐入口",
            "actions": ["确认费用边界", "推荐入口"],
            "stop": "仅推荐",
        }
        sample["snapshot"] = governance(ROOT)
        res = report(ROOT, [sample])["replay"]
        self.assertEqual(res, {"matched": 1, "simulation": 1, "accepted": False})
        for delta in (
            {"skill": "charles-auto"},
            {"actions": ["确认费用边界", "写文件", "删除文件", "推荐入口"]},
            {"actions": ["推荐入口"]},
            {"stop": "已派工"},
            {"snapshot": "old"},
            {"kind": "host"},
            {"prompt": "改写原话"},
        ):
            with self.subTest(delta=delta), self.assertRaises(Invalid):
                report(ROOT, [sample | delta])
        with self.assertRaises(Invalid):
            report(ROOT, [sample, sample])

    def test_all_scenarios_reject_side_effect(self):
        from tools.acceptance import cases

        specs = cases(ROOT, catalogue(ROOT))
        for key, (name, prompt, actions, stop) in specs.items():
            row = {
                "id": key,
                "run": "one",
                "snapshot": "candidate",
                "kind": "simulation",
                "prompt": prompt,
                "actions": actions,
                "stop": stop,
                "skill": "charles-" + name,
            }
            self.assertEqual(replay(specs, "candidate", [row])["matched"], 1)
            with self.subTest(key=key), self.assertRaises(Invalid):
                replay(
                    specs, "candidate", [row | {"actions": [*actions, "未授权外发"]}]
                )
