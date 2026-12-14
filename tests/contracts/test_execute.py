"""实跑 V02 隔离调度和失败反例。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import errno
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from standards.testing import process
from standards.testing.execute import execute, prepare, reproduction


class Execution(unittest.TestCase):
    @property
    def needs_yaml(self):
        return self._testMethodName in {
            "test_ts14_unknown_db",
            "test_ts17_dependencies",
            "test_ts38_reset",
            "test_cycle",
            "test_timeout",
            "test_required",
            "test_ts18_aggregate",
        }

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.request = {
            "task": "abc",
            "intent": "run",
            "authority": "fixture",
            "allow": ["collect", "test"],
        }
        self.ledger = {"task": "abc", "retries": []}

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def py(self, body="self.assertTrue(True)", app="."):
        return self.write(
            app + "/tests/test_x.py",
            "import unittest,os,sys,time,subprocess\nfrom pathlib import Path\nclass T(unittest.TestCase):\n    def test_x(self):\n"
            + "".join("        " + line + "\n" for line in body.splitlines()),
        )

    def node(self, app=".", script="node --test"):
        return self.write(
            app + "/package.json", json.dumps({"scripts": {"test": script}})
        )

    def declare(self, *suites):
        self.write(
            ".charles/project.yaml", json.dumps({"testing": {"suites": list(suites)}})
        )

    def approval(self, **extra):
        plan = prepare(self.root, self.request).report
        return dict(
            planDigest=plan["planDigest"],
            local=[s["id"] for s in plan["suites"]],
            **extra,
        )

    def run_project(self, review=None, **options):
        report = execute(
            self.root, self.request, review or self.approval(), self.ledger, **options
        )
        for attempt in report["attempts"]:
            if attempt["clean"]:
                self.assertFalse(Path(attempt["resource"]["path"]).exists())
        return report

    def test_t02_empty(self):
        for folder in ("frontend", "."):
            f = self.write(
                folder + "/package.json", '{"name":"empty-demo","private":true}'
            )
            for text in (f.read_text(), '{"scripts":{"test":""}}'):
                f.write_text(text)
                result = self.run_project()
                self.assertEqual(result["exit"], 1)
                self.assertEqual(result["attempts"], [])
                self.assertEqual(
                    next(iter(result["suites"].values()))["status"], "未执行"
                )
            f.unlink()

    def test_t02_marker(self):
        self.node("apps/a", "exit 1")
        self.node("apps/b", "touch ran")
        self.assertFalse(self.run_project()["attempts"])
        result = self.run_project(self.approval(diagnostics=True))
        self.assertEqual(result["exit"], 1)
        a, b = result["attempts"]
        self.assertEqual(a["exit"], 1)
        self.assertTrue(b["marker"])
        self.assertEqual(b["status"], "证据不足")
        self.assertFalse((self.root / "apps/b/ran").exists())

    def test_ts13_candidates(self):
        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=self.root, stderr=subprocess.DEVNULL
            )

        git("init", "-q")
        self.py("self.fail('before')")
        git("add", ".")
        git(
            "-c",
            "user.name=Charles",
            "-c",
            "user.email=w1400214654@outlook.com",
            "commit",
            "-qm",
            "baseline",
        )
        self.py()
        self.assertEqual(self.run_project()["exit"], 0)
        self.request["candidate"] = "staged"
        self.assertEqual(self.run_project()["exit"], 1)
        git("add", ".")
        self.assertEqual(self.run_project()["exit"], 0)
        self.request.update(
            candidate="commit", revision=git("rev-parse", "HEAD").decode().strip()
        )
        self.assertEqual(self.run_project()["exit"], 1)

    def test_ts14_unknown_db(self):
        self.py("self.assertNotIn('DATABASE_URL',os.environ)")
        self.declare(
            {
                "app": ".",
                "name": "db",
                "command": "python -m unittest",
                "layer": "integration",
                "envKeys": ["DATABASE_URL"],
            }
        )
        with patch.dict(os.environ, DATABASE_URL="DO_NOT_INHERIT"):
            report = self.run_project()
        self.assertNotIn("DO_NOT_INHERIT", str(report))
        self.assertEqual(report["suites"][".:db"]["status"], "阻塞")
        self.assertEqual(report["attempts"][0]["status"], "通过")
        self.assertNotEqual(report["exit"], 0)

    def test_ts15_cancel(self):
        keep = self.write("mine", "user")
        self.py("time.sleep(20)", "apps/a")
        self.py(app="apps/b")
        events = []
        result = self.run_project(
            notify=lambda kind, data: events.append(kind),
            stop=lambda: "运行中" in events,
        )
        self.assertEqual(
            events,
            [
                "分配意图",
                "已分配",
                "启动意图",
                "运行中",
                "结果",
                "清理",
                "套件结束",
                "套件结束",
            ],
        )
        self.assertEqual(result["status"], "取消")
        self.assertEqual(len(result["attempts"]), 1)
        self.assertTrue(result["attempts"][0]["clean"])
        self.assertEqual(keep.read_text(), "user")

    def test_ts16_zero(self):
        self.write("tests/test_x.py", "")
        report = self.run_project()
        self.assertEqual(report["exit"], 1)
        self.assertEqual(report["attempts"][0]["exit"], 0)
        self.assertEqual(report["attempts"][0]["status"], "未执行")

    def test_ts17_dependencies(self):
        self.py("self.fail('expected')", "apps/a")
        self.node("apps/b")
        self.write(
            "apps/b/main.test.mjs",
            "import {test} from 'node:test';import assert from 'node:assert';test('ok',()=>assert.equal(1,1))",
        )
        self.py(app="apps/c")
        self.declare(
            {
                "app": "apps/c",
                "name": "c",
                "command": "python -m unittest discover -s tests",
                "needs": ["apps/a:unittest"],
            }
        )
        report = self.run_project()
        self.assertEqual(report["exit"], 1)
        self.assertEqual([a["status"] for a in report["attempts"]], ["失败", "通过"])
        self.assertEqual(report["suites"]["apps/c:c"]["needs"], ["apps/a:unittest"])

    def test_ts18_aggregate(self):
        self.write("Makefile", "test:\n\tsh scripts/test.sh\n")
        self.write("scripts/test.sh", "node --test\n")
        self.write(
            "a.test.mjs",
            "import {test,describe} from 'node:test';describe('group',()=>{test('a',()=>{});test.skip('b',()=>{})})",
        )
        self.declare(
            {
                "app": ".",
                "name": "all",
                "command": "make test",
                "instances": ["a.test.mjs/group/a", "a.test.mjs/group/b"],
            }
        )
        report = self.run_project()
        self.assertEqual(len(report["attempts"]), 1)
        self.assertEqual(report["attempts"][0]["exit"], 0)
        self.assertEqual(report["status"], "未完成")
        self.assertEqual(report["suites"][".:all"]["missing"], ["a.test.mjs/group/b"])

    def test_ts19_silence(self):
        self.py("time.sleep(.18)")
        self.assertEqual(process.SILENCE, 120)
        with patch.object(process, "SILENCE", 0.04):
            result = self.run_project()
        self.assertEqual(result["status"], "通过")
        self.assertTrue(result["attempts"][0]["checks"])

    def test_ts20_retry(self):
        self.py()
        real = subprocess.Popen
        first = True

        def spawn(*args, **kwargs):
            nonlocal first
            if first:
                first = False
                raise OSError(errno.EAGAIN, "transient")
            return real(*args, **kwargs)

        review = self.approval(retry=True)
        with patch.object(subprocess, "Popen", spawn):
            report = self.run_project(review)
            self.assertEqual(report["exit"], 0)
            self.assertEqual([a["attempt"] for a in report["attempts"]], [1, 2])
            first = True
            again = self.run_project(review)
        self.assertEqual(len(again["attempts"]), 1)
        self.assertNotEqual(again["exit"], 0)

    def test_ts21_flaky(self):
        self.py("self.fail()")
        result = self.run_project(self.approval(retry=True))
        self.assertEqual(len(result["attempts"]), 1)
        self.assertEqual(result["exit"], 1)
        self.py()
        self.ledger["retries"] = [
            {
                "first": "断言",
                "cause": "flaky",
                "used": 1,
                "instance": "test_x.T.test_x",
                "evidence": result["run"],
                "layer": "framework",
                "resolved": False,
            }
        ]
        self.assertNotEqual(self.run_project()["exit"], 0)

    def test_ts38_reset(self):
        self.node()
        self.write("a.test.mjs", "import {test} from 'node:test';test('ok',()=>{})")
        self.declare(
            {
                "app": ".",
                "name": "db",
                "layer": "integration",
                "command": "npm run reset-db && node --test",
            }
        )
        report = self.run_project()
        self.assertEqual([a["leaf"] for a in report["attempts"]], [["node", "--test"]])
        self.assertEqual(report["suites"][".:db"]["status"], "阻塞")
        self.assertEqual(report["suites"][".:npm"]["status"], "通过")

    def test_ts42_reproduction(self):
        self.request.update(stage="reproduce", suites=[".:unittest"])
        self.py("self.assertEqual(2,1)")
        before = self.run_project()
        self.write("tests/test_x.py", "invalid syntax")
        broken = self.run_project()
        self.py("self.assertEqual(1,1)")
        self.request["stage"] = "repair"
        after = self.run_project()
        self.request.pop("suites")
        full = self.run_project()

        def check(report):
            return reproduction(
                report,
                after,
                full,
                instance="test_x.T.test_x",
                signature="duplicate",
                same_conditions=True,
            )

        self.assertTrue(check(before)["closed"])
        self.assertFalse(check(broken)["reproduced"])
        self.assertEqual(before["exit"], 1)

    def test_ts43_stage(self):
        self.py("self.fail()")
        for stage, action in (("refactor-baseline", "暂停重构"), ("add", "报告缺陷")):
            self.request["stage"] = stage
            result = self.run_project()
            self.assertEqual((result["exit"], result["next"]), (1, action))

    def test_ts44_no_replay(self):
        for app in "abcd":
            self.py(app="apps/" + app)
        self.ledger["state"] = {
            "apps/a:unittest": "运行中",
            "apps/b:unittest": "结果未知",
            "apps/c:unittest": "已完成",
        }
        report = self.run_project()
        self.assertEqual([a["id"] for a in report["attempts"]], ["apps/d:unittest"])
        self.assertEqual(report["exit"], 2)

    def test_ts45_cross_layer(self):
        self.py()
        self.ledger["retries"] = [
            {
                "cause": "spawn-eagain",
                "first": "临时环境",
                "used": 1,
                "layer": "ci",
                "instance": "test_x.T.test_x",
                "evidence": "r1",
                "resolved": True,
            }
        ]
        review = self.approval(retry=True)
        with patch.object(
            subprocess, "Popen", side_effect=OSError(errno.EAGAIN, "busy")
        ) as start:
            self.assertEqual(self.run_project(review)["exit"], 2)
            self.assertEqual(start.call_count, 1)
        for bad in ({"used": 2}, {"evidence": None}, {"first": "断言"}):
            self.ledger["retries"][0].update(bad)
            self.assertNotEqual(self.run_project(review)["exit"], 0)

    def test_cycle(self):
        for app in "abc":
            self.py(app="apps/" + app)
        self.declare(
            *(
                {
                    "app": "apps/" + a,
                    "name": "unit",
                    "command": "python -m unittest discover -s tests",
                    "needs": ["apps/" + b + ":unit"],
                }
                for a, b in ("ab", "ba")
            )
        )
        report = self.run_project()
        self.assertEqual([r["id"] for r in report["attempts"]], ["apps/c:unittest"])
        self.assertEqual(report["exit"], 2)

    def test_timeout(self):
        self.py(
            "subprocess.Popen([sys.executable,'-c','import time;time.sleep(20)']);time.sleep(20)"
        )
        self.declare(
            {
                "app": ".",
                "name": "slow",
                "command": "python -m unittest discover -s tests",
                "timeout": 1,
            }
        )
        result = self.run_project()
        self.assertEqual(result["status"], "超时")
        self.assertTrue(result["attempts"][0]["groupGone"])
        self.assertTrue(result["attempts"][0]["clean"])

    def test_required(self):
        self.py()
        self.declare(
            {
                "app": ".",
                "name": "unit",
                "command": "python -m unittest discover -s tests",
                "instances": ["missing"],
            }
        )
        self.assertEqual(self.run_project()["status"], "未完成")

    def test_inputs(self):
        self.py()
        review = self.approval()
        self.write("new.py", "")
        self.assertFalse(self.run_project(review)["attempts"])

        def change(event, record):
            if event == "启动意图":
                self.write("new.py", "changed")

        report = self.run_project(notify=change)
        self.assertEqual(report["status"], "失效")
        self.assertNotIn("pid", report["attempts"][0])

    def test_isolation(self):
        self.py("Path('mine').write_text('copy');(Path.home()/'outside').touch()")
        keep = self.write("mine", "original")
        report = self.run_project()
        self.assertEqual(report["exit"], 0)
        self.assertEqual(keep.read_text(), "original")

    def test_cli(self):
        script = Path(process.__file__).with_name("execute.py")

        def call(body, *flags):
            return subprocess.run(
                [sys.executable, "-I", "-B", str(script), str(self.root), *flags],
                check=False,
                input=json.dumps(body),
                capture_output=True,
                text=True,
                timeout=10,
            )

        self.py()
        body = {"request": self.request}
        plan = json.loads(call(body).stdout)
        body.update(
            review={"planDigest": plan["planDigest"], "local": [".:unittest"]},
            ledger=self.ledger,
        )
        self.assertEqual(call(body, "--run").returncode, 0)
        self.py("self.fail()")
        self.assertEqual(call(body, "--run").returncode, 2)
        body["review"]["planDigest"] = json.loads(call(body).stdout)["planDigest"]
        self.assertEqual(call(body, "--run").returncode, 1)

    def test_repeated_and_missing(self):
        self.node("apps/a", "node --test && node --test")
        self.node("apps/b", "")
        self.write("test-results/report.json", '{"passed":30}')
        result = self.run_project()
        self.assertNotEqual(result["exit"], 0)
        self.assertFalse(result["attempts"])

    def test_node_zero(self):
        self.node()
        self.write("a.test.mjs", "")
        self.assertEqual(self.run_project()["exit"], 1)

    def test_unauthorized(self):
        self.py()
        self.request.update(noNetwork=True)
        self.assertFalse(self.run_project()["attempts"])
        review = self.approval()
        self.request.update(noNetwork=False, intent="design")
        with patch("tempfile.mkdtemp", side_effect=AssertionError):
            self.assertFalse(self.run_project(review)["attempts"])

    def test_early_parent(self):
        self.py("subprocess.Popen([sys.executable,'-c','import time;time.sleep(15)'])")
        attempt = self.run_project()["attempts"][0]
        self.assertTrue(attempt["groupGone"])
        self.assertTrue(attempt["clean"])

    def test_cleanup_failure(self):
        self.py()
        remove = process.shutil.rmtree

        def refuse(path, *args, **kwargs):
            if Path(path).name.startswith("charles-test-"):
                raise PermissionError
            return remove(path, *args, **kwargs)

        with patch.object(process.shutil, "rmtree", refuse):
            report = self.run_project()
        path = Path(report["residual"][0]["path"])
        self.addCleanup(remove, path)
        self.assertTrue(path.is_dir())
        self.assertNotEqual(report["exit"], 0)
        self.assertEqual(report["attempts"][0]["status"], "通过")

    def test_revoke(self):
        self.py()
        review = self.approval()

        def revoke(event, record):
            if event == "启动意图":
                review["local"].clear()

        result = self.run_project(review, notify=revoke)
        self.assertNotEqual(result["exit"], 0)
        self.assertNotIn("pid", result["attempts"][0])

    def test_split_unsafe(self):
        self.node(script="npm run format && node --test && npm publish")
        self.write(
            "main.test.mjs", "import {test} from 'node:test';test('check',()=>{})"
        )
        row = prepare(self.root, self.request).report["suites"][0]
        self.assertFalse(self.run_project()["attempts"])
        self.request["equivalent"] = {row["id"]: row["equivalenceDigest"]}
        report = self.run_project()
        self.assertEqual(report["exit"], 0)
        self.assertEqual([a["leaf"] for a in report["attempts"]], [["node", "--test"]])

    def test_node_failure(self):
        self.node()
        self.write(
            "main.test.mjs",
            "import {test} from 'node:test';import assert from 'node:assert';test('wrong',()=>assert.fail())",
        )
        run = self.run_project()["attempts"][0]
        self.assertEqual(run["status"], "失败")
        self.assertIn(["failure", "main.test.mjs/wrong"], run["events"])

    def test_final_change(self):
        self.py()

        def change(event, record):
            if event == "结果":
                self.write("requirements.txt", "updated")

        result = self.run_project(notify=change)
        self.assertNotEqual(result["exit"], 0)
        self.assertIn("输入或授权变化", result["gaps"])

    def test_parameter(self):
        self.py(
            "for x in (1,2):\n    with self.subTest(value=x): self.assertGreater(x,0)"
        )
        result = self.run_project()
        self.assertEqual(result["exit"], 0)
        self.assertEqual(
            sum(e[0] == "parameter" for e in result["attempts"][0]["events"]), 2
        )

    def test_unknown_alias(self):
        self.py()
        self.write("Makefile", "test:\n\tpython -m unittest discover -s tests\n")
        self.ledger["state"] = {".:test": "结果未知"}
        report = self.run_project()
        self.assertFalse(report["attempts"])
        self.assertNotEqual(report["exit"], 0)

    def test_all_skipped(self):
        self.py("self.skipTest('blocked')")
        self.assertEqual(self.run_project()["status"], "未完成")

    def test_history_limit(self):
        self.py()
        item = {
            "cause": "same",
            "used": 1,
            "instance": ".:unittest",
            "layer": "ci",
            "first": "临时环境",
            "resolved": True,
            "evidence": "r1",
        }
        self.ledger["retries"] = [item, {**item, "layer": "framework"}]
        self.assertNotEqual(self.run_project()["exit"], 0)
