"""R01 复现用例，仅操作隔离目标。"""

import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from standards.init.scaffold import scaffold
from standards.product.publish import publish
from standards.testing.evidence import assess
from tools import sync as installer


class Remediation(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name).resolve()
        self.roots = [self.root / "a", self.root / "b"]
        self.key = "charles-test/SKILL.md"
        self.old = {"charles-test": {self.key: (b"old", 420)}}
        self.new = {"charles-test": {self.key: (b"new", 420)}}

    def command(self, *args, data="", ok=True):
        r = subprocess.run(
            args,
            check=False,
            cwd=self.root,
            input=data,
            text=True,
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(r.returncode == 0, ok, (args, r.stderr))
        return r.stdout.strip()

    def test_hooks(self):
        self.root = self.root / "app"
        scaffold(self.root, "python-cli", "sample", ci=True)
        msg = self.root / "message"
        for subject, ok in [
            ("feat(order): 新增订单", True),
            ("feat: English", False),
            ("bad: 中文", False),
            ("feat: 中文\n\nCo-authored-by: ChatGPT <test@example.com>", False),
            ("oops\nfeat: 中文", False),
        ]:
            with self.subTest(subject=subject):
                msg.write_text(subject)
                self.command(".githooks/commit-msg", msg, ok=ok)

    def test_refspec(self):
        self.root = self.root / "app"
        scaffold(self.root, "python-cli", "sample")
        self.command("git", "init", "-b", "main")
        self.command("git", "add", ".")
        self.command(
            "git",
            "-c",
            "user.name=Charles",
            "-c",
            "user.email=w1400214654@outlook.com",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "commit.gpgSign=false",
            "commit",
            "-m",
            "test: 样例",
        )
        sha = self.command("git", "rev-parse", "HEAD")
        self.command(
            "git",
            "symbolic-ref",
            "refs/remotes/origin/HEAD",
            "refs/remotes/origin/feature/protected",
        )
        for dest, ok in [
            ("main", False),
            ("agents/feature/a", False),
            ("feature/protected", False),
            ("feature/a", True),
            ("feature/a main", False),
        ]:
            data = "".join(
                f"refs/heads/feature/work {sha} refs/heads/{d} {'0' * 40}\n"
                for d in dest.split()
            )
            with self.subTest(dest=dest):
                self.command(".githooks/pre-push", "origin", data=data, ok=ok)

    def test_ci(self):
        job = {
            "source": "ci.yml",
            "job": "build",
            "matrix": {"os": ["linux", "mac"], "py": ["3.12", "3.13"]},
            "systems": ["linux", "mac"],
            "runnerAxis": "os",
        }
        plan = {
            "ci": [job],
            "suites": [
                {
                    "id": "a",
                    "app": "a",
                    "environment": "dev",
                    "selected": True,
                    "required": True,
                    "applicable": True,
                    "instances": ["x"],
                }
            ],
            "inputs": "i",
            "planDigest": "p",
            "policy": {"apps": [], "suites": []},
        }
        report = {
            "inputs": "i",
            "planDigest": "p",
            "run": "r",
            "task": "t",
            "stage": "pr",
            "attempts": [
                {
                    "run": "r",
                    "task": "t",
                    "clean": True,
                    "exit": 0,
                    "status": "通过",
                    "events": [["found", "x"], ["pass", "x"]],
                }
            ],
            "suites": {"a": {"status": "通过", "evidence": [0]}},
            "full": True,
            "halt": False,
            "residual": False,
            "gaps": [],
        }
        records = [
            {
                "name": "build",
                "job": "build",
                "source": "ci.yml",
                "system": os,
                "matrix": {"os": os, "py": py},
                "candidate": "h",
                "base": "b",
                "status": "通过",
            }
            for os in ("linux", "mac")
            for py in ("3.12", "3.13")
        ]

        def result(rows):
            return assess(plan, report, {"candidate": "h", "base": "b", "ci": rows})[
                "delivery"
            ]

        self.assertEqual(result(records), "通过")
        for rows in (
            [],
            records[:1],
            records + records[:1],
            [dict(records[0], name="other", job="other")],
            *[
                records[:-1] + [records[-1] | delta]
                for delta in (
                    {"base": "old"},
                    {"candidate": "stale"},
                    {"source": "unknown"},
                    {"status": "取消"},
                    {"system": "linux"},
                )
            ],
        ):
            with self.subTest(rows=len(rows)):
                self.assertNotEqual(result(rows), "通过")

    def test_overlap(self):
        installer.sync(self.roots, self.old)

        def stop(*_):
            raise SystemExit

        with self.assertRaises(SystemExit):
            installer.sync(self.roots, self.new, inject=stop)
        for options in ({"preview": True}, {}, {"remove": True}):
            with self.assertRaises(ValueError):
                installer.sync(self.roots[1:], self.new, **options)
        installer.sync(self.roots, self.new)
        for root in self.roots:
            self.assertEqual((root / self.key).read_bytes(), b"new")
            self.assertFalse((root / installer.PENDING).exists())

    def test_confirmed_cleanup(self):
        installer.sync(self.roots, self.old)
        with (
            patch.object(installer, "prune", side_effect=SystemExit),
            self.assertRaises(SystemExit),
        ):
            installer.sync(self.roots, self.new)
        self.assertTrue((self.roots[0] / installer.PENDING).exists())

        def fail(*_):
            self.fail("已确认的批次不能重新写入")

        installer.sync(self.roots, self.new, inject=fail)
        self.assertFalse((self.roots[0] / installer.PENDING).exists())

    def test_scope(self):
        src = self.root / "doc.md"
        src.write_text(
            "# SECRET\n内部\n## Task-001 标题\n关联 AC-001\n## AC-001 确认\n仅核对订单\n## DEC-002 备注\n仅内部 SECRET"
        )
        policy = {
            "source": hashlib.sha256(src.read_bytes()).hexdigest(),
            "audience": "external",
            "draft": "share",
            "title": "采购",
            "items": ["Task-001", "AC-001"],
            "forbidden": ["SECRET"],
        }
        out = self.root / "out"
        with self.assertRaises(ValueError):
            publish(src, "share", out)
        for delta in (
            {"items": ["Task-001"]},
            {"items": ["DEC-002"]},
            {"source": "old"},
            {"draft": "wrong"},
            {"forbidden": ["核对"]},
            {"audience": "review"},
            {"forbidden": []},
        ):
            with self.assertRaises(ValueError):
                publish(src, "share", out, audience="external", policy=policy | delta)
            self.assertFalse(out.exists())
        publish(src, "share", out, audience="external", policy=policy)
        for f in out.iterdir():
            self.assertNotIn(b"SECRET", f.read_bytes())
            self.assertNotIn(b"DEC-002", f.read_bytes())
        self.assertIn("AC-001", (out / "source.md").read_text())

    def test_marker_failure(self):
        installer.sync(self.roots, self.old)
        original = installer.write

        def interrupt(root, path, before, after):
            if root == self.roots[1] and path == installer.PENDING:
                raise OSError("无法登记")
            original(root, path, before, after)

        with (
            patch.object(installer, "write", side_effect=interrupt),
            self.assertRaises(OSError),
        ):
            installer.sync(self.roots, self.new)
        for root in self.roots:
            self.assertEqual((root / self.key).read_bytes(), b"old")
        installer.sync(self.roots, self.new)
        for root in self.roots:
            self.assertFalse((root / installer.PENDING).exists())

    def test_bundle_tamper(self):
        src = self.root / "draft.md"
        src.write_text("# 内部\n## AC-001 验收\n保留原选择")
        out = self.root / "review"
        policy = {
            "source": hashlib.sha256(src.read_bytes()).hexdigest(),
            "audience": "review",
            "draft": "demo",
            "title": "订单",
            "items": ["AC-001"],
            "forbidden": ["模拟成本"],
        }
        import shutil

        original = shutil.copyfile

        def leak(source, target):
            original(source, target)
            if target.name == "OFL.txt":
                (target.parent / "private.md").write_text("模拟成本")

        with (
            patch.object(shutil, "copyfile", side_effect=leak),
            self.assertRaises(ValueError),
        ):
            publish(src, "demo", out, audience="review", policy=policy)
        self.assertFalse(out.exists())
        publish(src, "demo", out, audience="review", policy=policy)
        self.assertNotIn("内部", (out / "source.md").read_text())
