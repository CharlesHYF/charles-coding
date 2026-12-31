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
            self.source.read_text().split("## DEC-")[0].replace("200.00", "250.00").replace("、DEC-001", "")
            + "## CHG-001 修订\nAC-001\n移除：DEC-001"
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
        self.assertEqual(process.returncode, 2, process.stderr)
        result = json.loads(process.stdout)
        self.assertEqual([i["id"] for i in result["issues"]], ["Task-001"])
        diff = result["diff"]
        self.assertEqual(diff["removed"], ["DEC-001"])
        self.assertEqual(diff["modified"], ["AC-001", "Task-001"])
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


class Routing(unittest.TestCase):
    def setUp(self):
        self.check = runpy.run_path(str(tool("mode", "mode/handoff.py")))["check"]
        self.auto = runpy.run_path(str(tool("auto", "auto/control.py")))
        self.request = {
            "original": "之前能导出，现在转圈，先看看",
            "scene": "debug",
            "project": "one",
            "task": "orders",
            "origin": "user",
            "stop": "analysis",
            "requested": ["read"],
            "allow": ["read"],
            "selectionOnly": False,
            "available": ["charles-debug", "charles-auto"],
        }
        self.job = {
            "id": "a",
            "workspace": "test/a",
            "cost": 15,
            "state": "ready",
            "needs": [],
            "base": "sha",
            "writes": ["src/api"],
            "approved": True,
            "owner": "u",
        }
        self.options = {"explicit": True, "scope": "feature", "limit": 4, "budget": 100}

    def test_limits(self):
        self.assertEqual(self.check(self.request)["allowed"], ["read"])
        for patch in [
            {"cancelled": True},
            {"deny": ["read"]},
            {"selectionOnly": True},
            {"origin": "document"},
            {"available": []},
            {"resume": True, "previous": ["two", "orders", "analysis"]},
            {"ambiguous": True},
            {"unresolvedAction": True},
            {"stop": "pr", "requested": ["merge"], "allow": ["merge"]},
            {"stop": "design", "requested": ["write"], "allow": ["write"]},
        ]:
            self.assertEqual(self.check(self.request | patch)["allowed"], [])

    def test_routes(self):
        ids = {p.parent.name for p in ROOT.glob("*/SKILL.md")} - {
            "charles-mode",
            "charles-auto",
        }
        for key in ids:
            request = self.request | {
                "scene": key.removeprefix("charles-"),
                "original": "自动帮我做完",
                "available": [key],
            }
            self.assertEqual(self.check(request)["target"], key)
            auto = self.check(
                request
                | {
                    "invokeAuto": True,
                    "invocation": "charles-auto",
                    "available": ["charles-auto"],
                }
            )
            self.assertEqual(
                auto["target"] == "charles-auto",
                request["scene"] != "graph",
            )
        self.assertEqual(self.check(self.request | {"invokeAuto": True})["allowed"], [])

    def test_parallel(self):
        jobs = [
            self.job | {"workspace": "temp/" + x, "id": x, "writes": ["src/" + x]}
            for x in "abcd"
        ]
        dispatch = self.auto["dispatch"]
        self.assertEqual(dispatch(jobs, **self.options), ["a", "b"])
        self.assertEqual(dispatch(jobs, **(self.options | {"limit": 1})), ["a"])
        self.assertEqual(dispatch(jobs, **(self.options | {"scope": "review"})), [])
        for conflict in [
            {"workspace": "temp/A/sub"},
            {"reads": ["SRC"]},
            {"writes": ["src/a/x"]},
            {"resources": ["db"]},
        ]:
            self.assertEqual(
                dispatch(
                    [jobs[0] | {"resources": ["db"]}, jobs[1] | conflict],
                    **self.options,
                ),
                ["a"],
            )
        jobs[1]["needs"] = ["a"]
        self.assertEqual(dispatch(jobs, **self.options), ["a", "c"])

    def test_held_cost(self):
        for state in ("lost", "unknown", "running", "cancelling"):
            other = self.job | {
                "id": "x",
                "cost": 40,
                "state": state,
                "workspace": "other",
                "writes": ["db"],
            }
            dispatch = self.auto["dispatch"]
            self.assertEqual(
                dispatch([self.job, other], **self.options, spent=20, reserve=30), []
            )
            self.assertEqual(
                dispatch([self.job, other], **self.options, spent=15, reserve=30), ["a"]
            )
        for patch in [{"cancelled": True}, {"noProgress": 2}, {"retryConsumed": True}]:
            self.assertEqual(
                self.auto["dispatch"]([self.job | patch], **self.options), []
            )

    def test_resume(self):
        saved = {
            "project": "x",
            "task": "t",
            "owner": "u",
            "attempt": 1,
            "base": "a",
            "scope": "local",
            "inputs": "locked",
        }
        current = saved | {"authorized": True, "exclusive": True, "drained": True}
        resume = self.auto["resume"]
        self.assertEqual(resume(saved, current), "重新预检")
        for patch in [
            {"attempt": 2},
            {"cancelled": True},
            {"owner": "v"},
            {"drained": False},
            {"exclusive": False},
            {"pending": True},
            {"merged": True},
            {"noProgress": 2},
        ]:
            self.assertNotEqual(resume(saved, current | patch), "重新预检")
        self.assertEqual(
            resume(saved, current | {"pending": True, "access": False}), "保留未知"
        )

    def test_independent(self):
        binding = {
            "repo": "x",
            "pr": 1,
            "head": "c",
            "base": "b",
            "tree": "s",
            "task": "t",
            "attempt": 1,
            "mode": "auto",
        }
        sources = {"ci": "build", "independent": "gate"}
        rows = [
            {
                "binding": binding,
                "source": v,
                "role": k,
                "actor": v,
                "status": "passed",
                "evidence": "log",
                "fresh": True,
            }
            for k, v in sources.items()
        ]

        def permit():
            return self.auto["permitted"](
                binding, rows, authors=["Charles"], trusted=sources, authorized=True
            )

        self.assertTrue(permit())
        for actor in ("BUILD", "charles", "Charles"):
            rows[1]["actor"] = actor
            self.assertFalse(permit())
