"""验证独立安装的入口资源和跨模块行为。"""

import hashlib
import json
import runpy
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2] / "skills"


class Toolkit(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def load(self, name, script):
        root = self.work / name
        shutil.copytree(ROOT / ("charles-" + name), root)
        return runpy.run_path(str(root / "scripts/shared" / script))

    def test_routing(self):
        ids = {p.parent.name for p in ROOT.glob("*/SKILL.md")}
        self.assertEqual(len(ids), 14)
        rules = ROOT / "charles-mode/references/shared/mode"
        table = (rules / "01.md").read_text()
        for name in ids - {"charles-mode"}:
            self.assertIn("| " + name + " |", table)
        self.assertIn("wishcoding", (rules / "05.md").read_text().lower())
        self.assertEqual(
            [
                p.relative_to(ROOT).parts[0]
                for p in ROOT.glob("*/scripts/shared/auto/control.py")
            ],
            ["charles-auto"],
        )
        self.assertIn(
            "allow_implicit_invocation: false",
            (ROOT / "charles-auto/agents/openai.yaml").read_text(),
        )

    def test_scaffolds(self):
        mod = self.load("init", "init/scaffold.py")
        self.assertEqual(len(set(mod["STACKS"])), 16)
        for stack in mod["STACKS"]:
            with self.subTest(stack=stack):
                dest = self.work / ("new-" + stack)
                mod["scaffold"](dest, stack, "demo", True, True)
                managed = json.loads((dest / ".charles/managed.yaml").read_text())
                for key, digest in managed.items():
                    self.assertEqual(
                        hashlib.sha256((dest / key).read_bytes()).hexdigest(), digest
                    )
                self.assertTrue(list(dest.glob(".github/workflows/*")))
                compose = next(dest.glob("*compose*")).read_text()
                self.assertIn("restart: unless-stopped", compose)
                self.assertIn('restart: "no"', compose)
                (dest / "README.md").write_text("keep")
                with self.assertRaises(FileExistsError):
                    mod["scaffold"](dest, stack, "demo")
                self.assertEqual((dest / "README.md").read_text(), "keep")

    def test_local_config(self):
        mod = self.load("init", "init/scaffold.py")
        dest = self.work.resolve() / "project"
        mod["scaffold"](dest, "go", "demo", True, True)

        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=dest, text=True
            ).splitlines()

        git("init", "-q")
        private = [
            ".charles/local.yaml",
            ".charles/cache/x",
            ".charles/backups/x",
            ".charles/runs/x",
            ".env.test",
        ]
        shared = [
            ".charles/project.yaml",
            ".charles/managed.yaml",
            ".env.example",
            ".env.test.example",
        ]
        self.assertEqual(git("check-ignore", *private, *shared), private)
        for name in private + [".env.test.example"]:
            file = dest / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        git("add", "-f", *private, *shared)
        self.assertEqual(
            set(git("ls-files", "-ci", "--exclude-standard")), set(private)
        )
        doc = json.loads((dest / ".charles/project.yaml").read_text())
        self.assertEqual(doc["cache"], "~/.cache/go-build")
        self.assertTrue(doc["ci"] and doc["dockerCache"])
        self.assertNotIn("version", doc)
        self.assertEqual(doc["defaultBranch"], "main")

        adopt = runpy.run_path(str(self.work / "init/scripts/shared/init/adopt.py"))
        key = ".charles/project.yaml"
        source = self.work / "template"
        mod["scaffold"](source, "go", "demo")
        doc["user"] = {"retain": True}
        config = dest / key
        config.write_text(json.dumps(doc))
        _, approval = adopt["plan"](dest, source, [key])
        adopt["apply"](dest, source, [key], approval, self.work / "previous")
        upgraded = json.loads(config.read_text())
        self.assertFalse(upgraded["ci"])
        self.assertEqual(upgraded["user"], doc["user"])
        self.assertFalse(adopt["plan"](dest, source, [key])[0]["changes"])
        config.write_text(json.dumps(upgraded | {"defaultBranch": "custom"}))
        self.assertIn(key, adopt["plan"](dest, source, [key])[0]["conflicts"])

    def test_graph(self):
        render = self.load("graph", "graph/render.py")["render"]
        graph = {"nodes": {"a": "核对", "b": "返回"}, "edges": [["a", "b", "取消"]]}
        self.assertIn("取消", render(graph, "ascii"))
        self.assertIn("n_b", render(graph, "mermaid"))
        tree = ElementTree.fromstring(render(graph, "drawio"))
        self.assertEqual(tree.find(".//mxCell[@edge]").get("target"), "nb")
        graph["nodes"].pop("b")
        with self.assertRaises(ValueError):
            render(graph, "mermaid")

    def test_reader(self):
        for suffix in ("new", "legacy", "update", "review"):
            name = "prd-" + suffix
            mod = self.load(name, "product/publish.py")
            source = self.work / name / "references/shared/product/example.md"
            original = source.read_bytes()
            doc = mod["parse"](source, "draft")
            records = mod["lookup"](doc, "Task-001")["items"]
            self.assertEqual(set(records), {"Task-001", "REQ-001", "AC-001", "AC-002"})
            self.assertIn("Task-001", records["AC-002"]["back"])
            out = self.work / (suffix + "-out")
            if suffix != "review":
                mod["publish"](source, "draft", out)
                self.assertEqual(json.loads((out / "index.json").read_text()), doc)
                self.assertIn("200.00", (out / "reader.html").read_text())
                self.assertEqual((out / "bridge.woff2").read_bytes()[:4], b"wOF2")
                self.assertIn("OPEN FONT LICENSE", (out / "OFL.txt").read_text())
                with self.assertRaises(ValueError):
                    mod["publish"](source, "draft", out)
            self.assertEqual(original, source.read_bytes())

    def test_prd_rejections(self):
        mod = self.load("prd-new", "product/publish.py")
        source = self.work / "draft.md"
        out = self.work / "view"
        for body in (
            "ok\n## no-key\nbad",
            "AC-002",
            "前置：REQ-001",
            "ok\n## REQ-001 重复\nok",
        ):
            source.write_text("# 工作稿\n## REQ-001 测试\n" + body)
            with self.assertRaises(ValueError):
                mod["publish"](source, "draft", out)
            self.assertFalse(out.exists())
        source.write_text("# 工作稿\n## REQ-001 测试\nok")
        with self.assertRaises(ValueError):
            mod["publish"](source, "draft", out, formats=["pdf"])
        self.assertFalse(out.exists())

    def test_dispatch(self):
        dispatch = self.load("auto", "auto/control.py")["dispatch"]
        task = {
            "id": "a",
            "needs": [],
            "state": "ready",
            "cost": 1,
            "writes": ["src"],
            "workspace": "one",
            "owner": "a",
            "approved": True,
            "base": "abc",
        }
        tasks = [
            task,
            dict(task, id="b", workspace="two", writes=["src/x"]),
            dict(task, id="c", workspace="three", writes=["tests"]),
        ]
        cfg = {"scope": "feature", "explicit": True, "budget": 2, "limit": 3}
        self.assertEqual(dispatch(tasks, **cfg), ["a", "c"])
        for overrides in (
            {"explicit": False},
            {"scope": "prd"},
            {"stopped": True},
            {"budget": 0},
        ):
            self.assertEqual(dispatch(tasks, **(cfg | overrides)), [])
        tasks[1]["writes"] = ["SRC/child"]
        self.assertEqual(dispatch(tasks, **cfg), ["a", "c"])
        self.assertEqual(dispatch(tasks, **(cfg | {"explicit": "false"})), [])
        self.assertEqual(dispatch(tasks, **(cfg | {"budget": float("nan")})), [])
        with self.assertRaises(ValueError):
            dispatch([dict(task, needs=["a"])], **cfg)

    def test_receipts(self):
        permitted = self.load("auto", "auto/control.py")["permitted"]
        binding = {
            "repo": "repo",
            "pr": 1,
            "head": "abc",
            "base": "xyz",
            "tree": "tree",
            "task": "task",
            "attempt": 1,
            "mode": "auto",
        }
        sources = {"ci": "build", "independent": "review"}
        cfg = {"trusted": sources, "authors": {"dev"}, "authorized": True}
        rows = [
            {
                "role": k,
                "source": v,
                "binding": binding,
                "fresh": True,
                "status": "passed",
                "actor": v,
                "evidence": "id",
            }
            for k, v in sources.items()
        ]
        self.assertTrue(permitted(binding, rows, **cfg))
        self.assertFalse(permitted(binding, rows, stopped=True, **cfg))
        for patch in (
            {"fresh": False},
            {"fresh": "false"},
            {"actor": "dev"},
            {"binding": dict(binding, attempt=2)},
            {"source": "unknown"},
        ):
            self.assertFalse(permitted(binding, [rows[0], rows[1] | patch], **cfg))
