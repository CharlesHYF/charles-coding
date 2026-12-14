"""验证当轮清单、恢复、覆盖和阶段的正反例。"""

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from standards.testing.evidence import assess, coverage, gate, trace
from standards.testing.execute import execute, prepare
from standards.testing.journal import directory, recover
from standards.testing.load import measure


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Path(tmp.name).resolve()
        self.root = self.store / "project"
        self.request = {
            "task": "one",
            "intent": "run",
            "authority": "owner",
            "allow": ["collect", "test"],
        }
        for app in ("a", "b"):
            tests = self.root / "apps" / app / "tests"
            tests.mkdir(parents=True)
            (tests / "test_x.py").write_text(
                "import unittest\nclass T(unittest.TestCase):\n def test_x(self): print('token=HIDDEN')\n"
            )
        self.a = "apps/a:unittest"
        self.b = "apps/b:unittest"

    def perform(self, **kwargs):
        plan = prepare(self.root, self.request).report
        return execute(
            self.root,
            self.request,
            {
                "planDigest": plan["planDigest"],
                "local": [self.a, self.b],
                "persist": True,
            },
            {"task": "one", "retries": []},
            storage=self.store,
            **kwargs,
        )

    def read(self, r):
        return recover(
            self.store,
            self.root,
            "one",
            r["run"],
            prepare(self.root, self.request).report["planDigest"],
        )

    def test_t03_resume(self):
        finished = []
        result = self.perform(
            notify=lambda e, r: finished.append(e), stop=lambda: "套件结束" in finished
        )
        state = self.read(result)
        self.assertEqual(state["remaining"], [self.b])
        self.request["suites"] = state["remaining"]
        second = self.perform()
        self.assertEqual(second["exit"], 0)
        self.assertNotEqual(second["assessment"]["delivery"], "通过")

    def test_ts29_lock(self):
        first = self.perform()
        (self.root / "poetry.lock").write_text("new")
        self.assertFalse(self.read(first)["valid"])

    def test_ts30_private(self):
        r = self.perform(checks={"observations": ["Authorization: Bearer HIDDEN"]})
        folder = directory(self.store, self.root, "one", r["run"])
        self.assertNotIn(
            "HIDDEN", str(r) + str([p.read_text() for p in folder.iterdir()])
        )
        with (folder / "events").open("ab") as f:
            f.write(b"{")
        self.assertFalse(self.read(r)["intact"])

    def test_ts48_parallel(self):
        with ThreadPoolExecutor(2) as pool:
            runs = list(pool.map(lambda _: self.perform(), range(2)))
        self.assertNotEqual(runs[0]["run"], runs[1]["run"])
        self.assertTrue(all(self.read(r)["valid"] for r in runs))
        self.request["noPersist"] = True
        self.assertFalse(self.perform()["persistent"])
        self.assertEqual(len(list(self.store.iterdir())), 3)

    def test_ts31_cache(self):
        first = self.perform()
        second = self.perform()
        self.assertNotEqual(first["run"], second["run"])
        self.assertTrue(all(r["attempts"][0]["pid"] for r in (first, second)))
        first["attempts"][0]["run"] = second["run"]
        self.assertEqual(
            assess(prepare(self.root, self.request).report, first, {})["request"],
            "未完成",
        )

    def test_ts22_trace(self):
        matrix = {
            "suite": {"status": "失败", "actual": [["a", "pass"], ["b", "failure"]]}
        }
        row = {
            "tc": "TC1",
            "suite": "suite",
            "ac": ["AC1", "AC2"],
            "instances": ["a", "b"],
        }
        self.assertEqual(trace(matrix, [row, row])["ac"], [0, 2])

    def test_ts23_ts24_ts46_lines(self):
        row = {
            "source": "tree",
            "metric": "changed",
            "base": "prev",
            "tool": "native",
            "app": "a",
            "lines": list(range(10)),
            "covered": list(range(9)),
        }
        rows = [
            row,
            row,
            {**row, "app": "b", "lines": [1, 2], "covered": [1]},
            {**row, "app": "c", "lines": []},
        ]
        result = coverage(dict.fromkeys("abcd", 80), rows)
        self.assertEqual(
            [v["status"] for v in result.values()], ["通过", "失败", "不适用", "未测量"]
        )
        self.assertEqual(result["a"]["parts"][0]["lines"], 10)
        self.assertEqual(
            coverage({"a": 80}, [row, {**row, "base": "other"}])["a"]["status"],
            "不可合并",
        )

    def test_ts25_mandatory(self):
        self.request["intent"] = "delivery"
        self.assertNotEqual(self.perform(checks={"stressRequired": True})["exit"], 0)

    def test_ts26_ts27_ts47_stop(self):
        spec = {
            "target": "fixture",
            "dataset": "mock",
            "resources": "one",
            "isolated": True,
            "authorized": True,
            "count": 3,
            "rate": 1000,
            "seconds": 1,
            "minimum": 1,
            "warmup": 0,
            "budget": 0,
            "stop": 0.5,
        }
        calls = []

        def sample(*_):
            calls.append(1)
            return {"cost": 0, "ok": False, "protect": False}

        def cleanup():
            calls.append(0)
            return {"drained": True, "data": True, "released": True}

        self.assertEqual(
            measure({**spec, "maxError": 0.2}, sample, cleanup)["status"], "失败"
        )
        self.assertEqual(calls, [1, 0])
        self.assertEqual(
            measure({**spec, "minimum": 2}, sample, cleanup)["status"], "待验证"
        )
        self.assertEqual(
            measure(
                spec, lambda *_: {"cost": 0, "ok": True, "protect": False}, cleanup
            )["status"],
            "仅观测",
        )

    def test_ts32_ts33_x01(self):
        linux = {
            "name": "Linux",
            "source": "local",
            "status": "通过",
            "stage": "push",
            "candidate": "a",
            "base": "b",
        }
        mac = {
            **linux,
            "name": "Mac",
            "source": "workflow",
            "ciOnly": True,
            "status": "待运行",
        }
        checks = [linux, mac]
        expected = {
            "Linux": {"source": "local"},
            "Mac": {"source": "workflow", "ciOnly": True},
        }
        self.assertFalse(gate("push", "a", "b", checks, authorized=True)["authorized"])
        for bad in ([linux], [linux, linux], [linux, dict(mac, source="other")]):
            self.assertFalse(
                gate("push", "a", "b", bad, expected=expected, authorized=True)[
                    "authorized"
                ]
            )
        self.assertTrue(
            gate("push", "a", "b", checks, expected=expected, authorized=True)[
                "authorized"
            ]
        )
        self.assertFalse(
            gate("push", "a", "b", checks, expected=expected)["authorized"]
        )
        self.assertFalse(
            gate(
                "push", "a", "b", [linux, {**mac, "ciOnly": False}], expected=expected
            )["ready"]
        )
        for c, b in (("c", "b"), ("a", "new")):
            self.assertFalse(gate("push", c, b, checks, expected=expected)["ready"])
        self.assertFalse(
            gate(
                "pr",
                "a",
                "b",
                [{**linux, "stage": "pr", "status": "取消"}],
                expected={"Linux": expected["Linux"]},
            )["ready"]
        )

    def test_ts34_ts35_ts36(self):
        (self.root / "apps/a/tests/test_x.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n def test_a(self): self.fail()"
        )
        (self.root / "apps/b/tests/test_x.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n def test_b(self): self.skipTest('x')"
        )
        result = self.perform()["assessment"]
        self.assertTrue(result["headline"].startswith("失败"))
        self.assertEqual(len(result["gaps"]), 2)
        self.assertIn("repeat", result["failures"][0])

    def test_ts39_replaced(self):
        matrix = self.perform()["assessment"]["matrix"]
        matrix[self.a]["found"] = ["disappeared"]
        result = self.perform(checks={"history": matrix})
        self.assertNotEqual(result["exit"], 0)

    def test_ts49_optional(self):
        plan = prepare(self.root, self.request).report
        result = self.perform()
        plan["suites"][1]["required"] = False
        result["suites"][self.b]["status"] = "失败"
        report = assess(plan, result, {"observations": ["extra"]})
        self.assertEqual((report["request"], report["project"]), ("失败", "通过"))

    def test_ts50_targeted(self):
        self.request["suites"] = [self.a]
        plan = prepare(self.root, self.request).report
        checks = {
            "candidate": "c",
            "base": "b",
            "knownFailures": [
                {"suite": self.b, "inputs": plan["inputs"], "basis": "previous"}
            ],
            "ci": [{"name": "mac", "candidate": "c", "base": "b", "status": "待运行"}],
        }
        report = self.perform(checks=checks)["assessment"]
        self.assertEqual((report["request"], report["project"]), ("通过", "失败"))
        self.assertIn("mac", report["gaps"])
