"""验证独立安装的入口资源和跨模块行为
创建日期：2026-12-14
修改日期：2026-12-31
"""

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

    def test_coding_routes(self) -> None:
        """核验完整清单、按需索引、单包可达性和团队边界"""
        expected = {
            "rules": "architecture collaboration common git naming process reporting text",
            "languages": "go html-css java javascript-typescript kotlin python rust sql",
            "frontend": "layout",
            "stacks": "android nodejs react vue web",
            "domains": "ai-ml devops docs-markdown logging testing",
        }
        chapters = {
            f"{folder}/{name}.md"
            for folder, names in expected.items()
            for name in names.split()
        }
        source = ROOT.parent / "standards/coding"
        self.assertEqual(
            {p.relative_to(source).as_posix() for p in source.glob("*/*.md")}, chapters
        )
        guide = (source / "guide.md").read_text()
        for chapter in chapters:
            self.assertEqual(guide.count(f"]({chapter})"), 1, chapter)
        for entry in ROOT.glob("*/SKILL.md"):
            skill = entry.parent.name.removeprefix("charles-")
            with self.subTest(skill=skill):
                text = entry.read_text()
                refs = entry.parent / "references/shared/coding"
                checker = entry.parent / "scripts/shared/coding/check_docs.py"
                if skill == "mode":
                    self.assertFalse(refs.exists() or checker.exists())
                    continue
                engineering = skill in {
                    "auto",
                    "prototype",
                    "ui-ux",
                    "init",
                    "feature",
                    "debug",
                    "refactor",
                    "review",
                    "test",
                }
                files = (
                    chapters | {"guide.md"}
                    if engineering
                    else {"domains/docs-markdown.md"}
                )
                self.assertEqual(
                    {p.relative_to(refs).as_posix() for p in refs.rglob("*.md")}, files
                )
                self.assertEqual(
                    "references/shared/coding/guide.md" in text, engineering
                )
                self.assertIn("references/shared/coding/domains/docs-markdown.md", text)
                self.assertIn("scripts/shared/coding/check_docs.py", text)
                self.assertEqual(
                    checker.read_bytes(), (source / checker.name).read_bytes()
                )
                for file in files:
                    data = (refs / file).read_bytes()
                    self.assertEqual(data, (source / file).read_bytes())
                    self.assertNotIn(b"baseline/", data)
                    self.assertNotIn(b"../../SKILL.md", data)

        for role in ("ui-ux", "prototype", "feature", "review", "debug", "test", "auto", "refactor"):
            base = ROOT / ("charles-" + role)
            entry_text = (base / "SKILL.md").read_text()
            self.assertIn("ui-ux/guide.md", entry_text)
            for token in ("ui-ux/components.md", "Toast", "一次", "PROMPT.md"):
                self.assertIn(token, entry_text, role)
            for file, terms in {
                "data-display": ["尾缀", "重入"],
                "components": ["Toast", "aria-describedby", "拦截器"],
                "motion": ["反向", "移除", "速度"],
                "responsive": ["安全区", "残留", "聚焦"],
                "design-system": ["DESIGN.md", "CH UI", "例外"],
                "interaction": ["跳过", "重看", "Esc"],
            }.items():
                original = (ROOT.parent / "standards/ui-ux" / (file + ".md")).read_text()
                self.assertEqual((base / "references/shared/ui-ux" / (file + ".md")).read_text(), original)
                for term in terms:
                    self.assertIn(term, original)

    def test_document_policy(self) -> None:
        """覆盖标题、水平线、标点和容易误判的合法 Markdown"""
        docs = self.load("prd-review", "coding/check_docs.py")
        check = docs["check"]
        home = self.work / "README.md"
        (self.work / "Makefile").write_text("verify:\n")
        (self.work / "packaging").mkdir()
        (self.work / "packaging/skills.json").write_text('{"entries":[{}]}')
        (self.work / "package.json").write_text('{"dependencies":{"vue":"3.5.39"}}')
        home.write_text("[方案](missing.md)\nmake missing\n7 个独立 Skill")
        self.assertEqual(len(docs["content_issues"](home, self.work)), 3)
        home.write_text("发布版本 v1.01.0\n" + chr(96) + "vue@3.5.2" + chr(96))
        self.assertEqual(len(docs["version_issues"](home, "v1.1.0")), 3)
        home.write_text("发布版本 v1.1.0\n" + chr(96) + "vue@3.5.39" + chr(96))
        self.assertFalse(docs["version_issues"](home, "v1.1.0"))
        prompt = self.work / "PROMPT.md"
        prompt.write_text("授权后回到原页面，在原登录区域显示结果。\n单次登录结果统一用 Toast。")
        self.assertRegex("\n".join(check(prompt)), r"1 F21.*Toast")
        prompt.write_text("## Prompt\n~~~text\n返回原页，在原登录区域显示结果。\n~~~\n")
        self.assertRegex("\n".join(check(prompt)), r"3 F21")
        cli = [
            "python3", str(self.work / "prd-review/scripts/shared/coding/check_docs.py"),
            "--feedback-only", "--root", str(self.work), str(prompt),
        ]
        result = subprocess.run(cli, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("PROMPT.md:3 F21", result.stdout)
        prompt.write_text("## 登录\n- 授权完成，在原登录区域\n  显示结果。\n")
        self.assertRegex("\n".join(check(prompt)), r"2 F21")
        prompt.write_text("单次请求后在按钮下方显示提示。")
        self.assertTrue(any("F21" in issue for issue in check(prompt)))
        prompt.write_text("保存失败时，在按钮下方插入一条消息。")
        self.assertTrue(any("F21" in issue for issue in check(prompt)))
        prompt.write_text(
            "授权后回到原页面并恢复原登录面板，单次结果用 Toast。\n"
            "不要在原登录区域显示结果。字段校验在输入框下方显示错误。\n"
            "持续断网时在页面上显示错误和重试操作。\n"
            "查询完成后在页面展示搜索结果。\n"
            "- 按钮下方\n- 显示提示\n"
            "授权返回原登录区域\n\n显示结果。\n"
            "禁止在按钮下方\n显示提示。\n"
            "~~~md\n在原登录区域显示结果。\n~~~\n"
        )
        self.assertEqual(check(prompt), [])
        subprocess.run(cli, check=True)
        folder = ROOT.parent / "standards/coding"
        for path in folder.rglob("*.md"):
            self.assertEqual(check(path), [], path)
        self.assertEqual(check(ROOT.parent / "README.md", True), [])
        path = self.work / "sample.md"
        path.write_text(
            "---\nid: 3\n---\n# 方法\n说明\n| x |\n| --- |\n~~~~md\n# x\n\n***\n~~~~\n```\n___\n```\n"
        )
        self.assertEqual(check(path), [])
        path.write_text("# 标题\n\n正文\n---\n* * *\n___\n\u201c错误\u201d")
        self.assertEqual(len(check(path)), 5)
        path.write_text("订单 " + chr(0x1F680))
        self.assertEqual(len(check(path)), 1)

    def test_readme_contract(self) -> None:
        """验证脚手架文档检查的真实退出码及双语联动"""
        init = self.load("init", "init/scaffold.py")
        project = self.work / "docs"
        init["scaffold"](project, "python-cli", "demo", True)
        cmd = ["python3", "scripts/check.py"]
        home = project / "README.md"
        text = home.read_text()
        subprocess.run(cmd, cwd=project, check=True)
        self.assertNotIn("v1.0.0", text)
        self.assertIn("make verify", text)
        english = project / "README.en.md"
        english.write_text("# Demo")
        self.assertNotEqual(
            subprocess.run(
                cmd, cwd=project, check=False, capture_output=True
            ).returncode,
            0,
        )
        english.write_text("[简体中文](README.md) | English\n" + text)
        home.write_text(
            text.replace("## 简介", "简体中文 | [English](README.en.md)\n\n## 简介")
        )
        subprocess.run(cmd, cwd=project, check=True)
        english.unlink()
        for bad in (
            text.replace("## 简介", "## 开发"),
            text.replace("stack-", "stack "),
            text.replace("![", "["),
            text + "\n---\n",
        ):
            home.write_text(bad)
            self.assertNotEqual(
                subprocess.run(
                    cmd, cwd=project, check=False, capture_output=True
                ).returncode,
                0,
            )

    def test_routing(self):
        ids = {p.parent.name for p in ROOT.glob("*/SKILL.md")}
        self.assertEqual(len(ids), 15)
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

        mode = self.load("mode", "mode/handoff.py")["check"]
        ctx = {"scene": "ui-ux", "original": "看一下订单页", "origin": "user"}
        self.assertEqual(mode(ctx)["target"], "charles-ui-ux")
        ctx.update(invokeAuto=True, invocation="charles-auto")
        self.assertEqual(mode(ctx)["target"], "charles-auto")
        self.assertFalse(mode(ctx | {"origin": "document"})["allowed"])
        self.assertNotEqual(mode(ctx | {"origin": "document"})["target"], "charles-auto")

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
            self.assertEqual(set(records), {"Task-001", "REQ-001", "AC-001", "AC-002", "DEC-001"})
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
        review = mod["audit"](mod["parse"](source, "draft"), "review")
        self.assertEqual(review["coverage"]["taskCount"], 0)
        self.assertEqual(review["coverage"]["unlinked"], ["REQ-001"])
        self.assertFalse(review["coverage"]["interactionVerified"])
        self.assertTrue(review["issues"])
        with self.assertRaises(ValueError):
            mod["publish"](source, "draft", out, formats=["pdf"])
        self.assertFalse(out.exists())

        source.write_text("# 记录\n## Task-1 对照\nOBS-1\n## OBS-1 观察\n证据：录屏")
        legacy = mod["audit"](mod["parse"](source, "draft"), "legacy")
        self.assertEqual(legacy["expectationGaps"], {"Task-1": ["REQ", "AC"]})
        self.assertFalse(legacy["issues"])
        base = "# 支付\n## Task-1 核对\nREQ-1 AC-1\n## REQ-1 提交\n一次\n## AC-1 反馈\n到账"
        source.write_text(base)
        old = mod["parse"](source, "old")
        new = base.replace("到账", "待查") + "\n## CHG-1 修订\nREQ-1"
        source.write_text(new)
        issues = mod["audit"](mod["parse"](source, "new"), "update", old)["issues"]
        self.assertEqual([x["id"] for x in issues], ["AC-1"])
        source.write_text(new + " AC-1")
        fixed = mod["parse"](source, "new")
        self.assertFalse(mod["audit"](fixed, "update", old)["issues"])
        self.assertIn("CHG-1", mod["lookup"](fixed, "Task-1")["items"])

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

        def job(role, file):
            return dict(task, role=role, id=role, taskId="000-111",
                        branch="agents/feature/order-pay-" + role, feature="order-pay",
                        writes=[file], workspace="work/" + role)
        request = job("request", "docs/tasks/000-111/spec.md")
        design = job("design", "designs/000-111/design.md")
        proto = job("prototype", "prototypes/000-111/index.html")
        coding = job("coding", "src/payment")
        for scope, one in (("prd-update", request), ("ui-ux", design),
                           ("prototype", proto), ("feature", coding)):
            with self.subTest(scope=scope):
                args = cfg | {"scope": scope}
                self.assertEqual(dispatch([one], **args), [one["id"]])
                self.assertFalse(dispatch([one], **(args | {"explicit": False})))
                for patch in ({"branch": "feature/order-pay"}, {"taskId": "../docs"},
                              {"writes": ["docs/tasks/000-111/tasks.md"]}):
                    self.assertFalse(dispatch([one | patch], **args))
        self.assertFalse(dispatch([request], **(cfg | {"scope": "prd-review"})))
        self.assertFalse(dispatch([proto], **(cfg | {"scope": "ui-ux"})))
        self.assertFalse(dispatch([coding | {"writes": ["designs"]}], **cfg))
        self.assertEqual(dispatch([request, design | {"needs": ["request"]}], **cfg), ["request"])
        self.assertFalse(dispatch([design, proto | {"taskId": "123"}], **cfg))
        self.assertFalse(dispatch([design, proto | {"base": "def"}], **cfg))
        self.assertEqual(dispatch([design, proto], **cfg), ["design", "prototype"])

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
