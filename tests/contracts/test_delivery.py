"""交付目录内的图、产品稿、路由和编排复核。"""

import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills"


def tool(skill, script):
    return ROOT / ("charles-" + skill) / "scripts/shared" / script


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.source = ROOT / "charles-prd-new/references/shared/product/example.md"
        self.graph = {
            "nodes": {"a": "订单", "b": "审批", "c": "结束"},
            "edges": [["a", "b", "提交"], ["b", "a", "退回"], ["b", "c", "同意"]],
        }
        self.render = runpy.run_path(str(tool("graph", "graph/render.py")))

    def test_edges(self):
        compare = self.render["compare"]
        g = self.graph
        self.assertTrue(compare(g | {"edges": g["edges"][::-1]}, g)["equivalent"])
        for patch in [
            {"edges": g["edges"][:-1]},
            {"nodes": g["nodes"] | {"b": "通过"}},
            {"edges": [["a", "b", "拒绝"]]},
        ]:
            self.assertFalse(compare(g | patch, g)["equivalent"])
        for edges in [g["edges"] * 2, [["a", "b", "x\ny"]], [["a", "b"]]]:
            with self.assertRaises(ValueError):
                compare(g | {"edges": edges}, g)

    def test_fences(self):
        source = self.render["render"](self.graph, "mermaid")
        fences = self.render["fences"]
        block = "```mermaid\n" + source + "\n```\n"
        self.assertEqual(fences(block, [source]), [1])
        for text in [
            "",
            block,
            block + block.replace("mermaid", "text"),
            block + "````md\n" + block + "````",
            block + block.rstrip()[:-1],
        ]:
            with self.assertRaises(ValueError):
                fences(text, [source, source])

    def test_product(self):
        for scene in ["new", "legacy", "review", "update"]:
            mod = runpy.run_path(str(tool("prd-" + scene, "product/publish.py")))
            doc = mod["parse"](self.source, "order")
            before = self.source.read_bytes()
            result = mod["audit"](doc, scene, doc if scene == "update" else None)
            self.assertIn("AC-002", result["tasks"]["Task-001"])
            self.assertTrue(result["issues"])
            self.assertEqual(self.source.read_bytes(), before)
            self.assertFalse(any(self.path.iterdir()))

    def test_observation(self):
        draft = self.path / "source.md"
        draft.write_text(
            "# 测试\n## OBS-001 观察\n证据：截图 A\nREQ-001 REQ-002\n## OBS-002 观察\n未核实\n## REQ-001 规则\nOBS-002\n## REQ-002 规则\nOBS-001"
        )
        mod = runpy.run_path(str(tool("prd-legacy", "product/publish.py")))
        result = mod["audit"](mod["parse"](draft, "legacy"), "legacy")
        self.assertEqual(
            result["observations"],
            {"OBS-001": ["REQ-001", "REQ-002"], "OBS-002": ["REQ-001"]},
        )
        self.assertEqual({r["id"] for r in result["issues"]}, {"OBS-002"})

    def test_frozen(self):
        script = tool("prd-update", "product/publish.py")
        mod = runpy.run_path(str(script))
        old = mod["parse"](self.source, "frozen")
        draft = self.path / "new.md"
        draft.write_text(
            self.source.read_text().split("## DEC-")[0].replace("200.00", "250.00")
            + "## CHG-001 修订\nAC-001"
        )
        cmd = [
            sys.executable,
            "-I",
            "-B",
            str(script),
            str(draft),
            "current",
            "--audit",
            "update",
            "--base",
            str(self.source),
            "--base-sha256",
        ]
        process = subprocess.run(
            [*cmd, old["source"]], capture_output=True, check=False, timeout=10
        )
        diff = json.loads(process.stdout)["diff"]
        self.assertEqual(diff["removed"], ["DEC-001"])
        self.assertEqual(diff["modified"], ["AC-001"])
        self.assertEqual(diff["added"], ["CHG-001"])
        self.assertIn("Task-001", diff["affected"])
        self.assertNotEqual(
            subprocess.run(
                [*cmd, "old"], capture_output=True, check=False, timeout=10
            ).returncode,
            0,
        )
        self.assertEqual(old, mod["parse"](self.source, "frozen"))

    def test_offline(self):
        mod = runpy.run_path(str(tool("prd-new", "product/publish.py")))
        source = self.path / "unsafe.md"
        source.write_text(
            self.source.read_text() + "\n</script><script>alert(1)</script>"
        )
        view = self.path / "view"
        digest = mod["publish"](source, "order", view)
        self.assertNotIn("<script>alert(1)", (view / "reader.html").read_text())
        self.assertEqual(
            json.loads((view / "index.json").read_text())["source"], digest
        )
        self.assertEqual((view / "source.md").read_bytes(), source.read_bytes())
