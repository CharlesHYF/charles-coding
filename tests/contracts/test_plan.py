"""V01a 仅运行临时夹具。被测计划器不得执行工程命令。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from standards.testing.plan import cases, compare_instances, plan, recheck

SCRIPT = Path(__file__).resolve().parents[2] / "standards/testing/plan.py"


class Plans(unittest.TestCase):
    @property
    def needs_yaml(self):
        return self._testMethodName in {
            "test_ts06_matrix",
            "test_ts12_integration",
            "test_ts38_reset",
            "test_config_conflict",
            "test_condition",
        }

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(text)
        return file

    def node(self, app=".", test="node --test", **extra):
        return self.write(
            app + "/package.json", json.dumps({"scripts": {"test": test}, **extra})
        )

    def run_plan(self, **extra):
        return plan(
            self.root,
            {
                "intent": "run",
                "authority": "user",
                "allow": ["collect", "test"],
                **extra,
            },
        )

    def test_ts01_design(self):
        self.node(test="touch ran")
        self.write("Makefile", "test:\n\t$(shell touch make-ran)\n")
        self.write("tests/test_bad.py", "open('import-ran','w')")
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        with (
            patch("subprocess.Popen", side_effect=AssertionError),
            patch("os.system", side_effect=AssertionError),
        ):
            result = plan(self.root, {"authority": "user", "allow": ["test", "load"]})
        self.assertEqual(result["policy"]["allowed"], [])
        self.assertEqual(result["policy"]["persistence"], "禁止")
        self.assertEqual(
            before, {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        )
        self.assertFalse(result["executable"])

    def test_ts02_selection(self):
        for name in ("orders", "pay"):
            self.write(f"apps/{name}/tests/test_one.py", "")
        result = self.run_plan(suites=["apps/orders:unittest"])
        self.assertEqual(
            [(s["app"], s["selected"]) for s in result["suites"]],
            [("apps/orders", True), ("apps/pay", False)],
        )
        self.assertEqual(result["verification"], "未执行")
        with self.assertRaises(ValueError):
            self.run_plan(intent="delivery", apps=["apps/orders"])

    def test_ts03_add(self):
        source = self.write("charge.py", "def charge(): return 2")
        result = self.run_plan(
            intent="add", allow=["business-write", "test-assets", "test"]
        )
        self.assertEqual(result["policy"]["allowed"], ["test", "test-assets"])
        self.assertEqual(
            result["policy"]["steps"], ["补测试资产", "定向复验", "阶段全量"]
        )
        self.assertEqual(source.read_text(), "def charge(): return 2")
        self.assertIn("失败用例", result["policy"]["preserve"])

    def test_ts04_no_config(self):
        self.node("apps/front")
        self.write("apps/api/pyproject.toml", "")
        self.write("apps/api/tests/test_x.py", "")
        for path in ["node_modules", "vendor", "dist", ".venv"]:
            self.node(path + "/ignored")
        result = self.run_plan()
        self.assertEqual(list(result["applications"]), ["apps/api", "apps/front"])
        self.assertEqual(
            [s["leaves"] for s in result["suites"]],
            [
                [["python", "-m", "unittest", "discover", "-s", "tests"]],
                [["node", "--test"]],
            ],
        )

    def test_ts05_consumers(self):
        self.write("package.json", '{"workspaces":["packages/*","apps/*"]}')
        self.node("packages/shared", name="@demo/core")
        for app in ("apps/a", "apps/b"):
            self.node(app, dependencies={"@demo/core": "workspace:*"})
        self.node("apps/other")
        result = self.run_plan(apps=["packages/shared"])
        self.assertEqual(result["affected"], ["apps/a", "apps/b", "packages/shared"])
        self.assertEqual(sum(s["selected"] for s in result["suites"]), 1)
        self.assertEqual(
            sum(s["selected"] for s in self.run_plan(intent="delivery")["suites"]), 4
        )

    def test_ts06_matrix(self):
        self.node()
        self.write(
            ".github/workflows/ci.yml",
            "jobs:\n  test:\n    strategy:\n      matrix:\n        os: [ubuntu, macos]\n    runs-on: ${{ matrix.os }}\n",
        )
        self.write(
            ".charles/project.yaml",
            "testing:\n  suites:\n    - {app: ., name: mac, command: 'npm test', location: ci, environment: macos}\n",
        )
        r = self.run_plan()
        self.assertEqual(r["ci"][0]["systems"], ["ubuntu", "macos"])
        self.assertEqual(r["suites"][0]["location"], "ci")
        self.assertIn("项目指定仅 CI", r["suites"][0]["gaps"])

    def test_ts07_tc(self):
        row = {
            "tc": "TC-01",
            "feature": "F1",
            "steps": ["submit"],
            "expected": "拒绝",
            "parameters": ["expired", "invalid"],
            "automation": "test_auth",
        }
        result = cases([dict(row, ac=ac) for ac in ("AC1", "AC2", "AC1")])
        self.assertEqual(len(result), 1)
        self.assertEqual([link["ac"] for link in result[0]["links"]], ["AC1", "AC2"])

    def test_ts08_contract(self):
        result = cases([{"tc": "TC-1", "expected": 0, "observed": 1, "ac": "AC1"}])
        self.assertEqual(result[0]["status"], "预期待确认")
        self.assertEqual(result[0]["spec"]["expected"], 0)

    def test_ts09_manual(self):
        item = cases(
            [{"tc": "TC-1", "goal": "login", "steps": ["点击"], "expected": "跳转"}]
        )[0]
        self.assertTrue(item["manual"])
        self.assertEqual(item["status"], "待验证")

    def test_ts10_smoke(self):
        # 外层夹具模拟获准补测。先验证错误实现可被拦截，再对独立正确输入复验。
        source = self.write("entry.py", "print('broken')")
        result = self.run_plan(intent="add", allow=["test-assets", "test"])
        self.assertTrue(result["gaps"])
        self.assertEqual(result["smokeNeeded"], ["."])
        self.assertFalse((self.root / "tests").exists())
        self.write("tests/__init__.py", "")
        self.write(
            "tests/test_smoke.py",
            """import subprocess,sys,unittest
class Smoke(unittest.TestCase):
    def test_contract(self):
        value = subprocess.check_output([sys.executable,"-B","entry.py"],text=True)
        self.assertEqual(value.strip(),"ready")
""",
        )
        cmd = self.run_plan()["suites"][0]["leaves"][0]
        for output, code in (("broken", 1), ("ready", 0)):
            source.write_text(f"print({output!r})")
            actual = subprocess.run(
                [sys.executable, "-B", *cmd[1:]],
                cwd=self.root,
                capture_output=True,
                timeout=10,
                check=False,
            )
            self.assertEqual(actual.returncode, code)
            self.assertIn(b"Ran 1 test", actual.stderr)

    def test_ts11_snapshot(self):
        baseline = self.write("snapshots/a.snap", "old")
        result = self.run_plan(
            intent="add", allow=["snapshot-update", "business-write"]
        )
        self.assertEqual(result["policy"]["allowed"], [])
        self.assertIn("快照基准", result["policy"]["preserve"])
        self.assertEqual(baseline.read_text(), "old")

    def test_ts12_integration(self):
        self.node()
        self.write(
            ".charles/project.yaml",
            """testing:
  suites:
    - {app: ., name: mocked, command: npm test}
    - {app: ., name: real, command: node --test, layer: integration, instances: [db]}
""",
        )
        real = self.run_plan(suites=[".:mocked"])["suites"][1]
        self.assertFalse(real["selected"])
        self.assertTrue(real["required"])
        self.assertEqual(real["instances"], ["db"])
        self.assertEqual(real["timeout"], 900)

    def test_ts37_split(self):
        self.write("scripts/test.sh", "#!/bin/sh\npython -m unittest\n")
        self.write(
            "Makefile",
            "verify:\n\truff format .\n\tsh scripts/test.sh\n\tnpm publish\n",
        )
        result = self.run_plan()
        mixed, pure = result["suites"]
        self.assertEqual(pure["status"], "待隔离预检")
        self.assertEqual(mixed["excluded"], ["格式化写回", "发布"])
        self.assertEqual(mixed["status"], "待核实")
        approved = self.run_plan(equivalent={mixed["id"]: mixed["equivalenceDigest"]})[
            "suites"
        ][0]
        self.assertEqual(approved["leaves"], [["python", "-m", "unittest"]])
        self.assertEqual(approved["gaps"], [])

    def test_ts38_reset(self):
        self.node(
            scripts={
                "test": "node --test",
                "integration": "npm run reset-db && node --test",
                "reset-db": "touch deleted",
            }
        )
        self.write(
            ".charles/project.yaml",
            """testing:
  suites:
    - {app: ., name: unit, command: npm test}
    - {app: ., name: db, command: npm run integration, layer: integration}
""",
        )
        unit, db = self.run_plan()["suites"]
        self.assertEqual(unit["gaps"], [])
        self.assertIn("重置", db["gaps"][0])
        self.assertEqual(db["leaves"], [])
        self.assertFalse((self.root / "deleted").exists())

    def test_ts39_substitution(self):
        old = [f"auth/{n}" for n in range(20)]
        new = [f"query/{n}" for n in range(20)]
        diff = compare_instances(new, new, old, same_scope=True)
        self.assertCountEqual(diff["missing"], old)
        self.assertCountEqual(diff["added"], new)

    def test_ts40_mapping(self):
        prior = ["a", "b", "c"]
        changes = {
            "renames": {"a": {"to": "d", "equivalence": "e1"}},
            "retired": {
                "b": {"approval": "r1", "noRemainingDuty": True},
                "c": {"approval": "r2", "noRemainingDuty": True},
            },
        }
        self.assertEqual(
            compare_instances(["c"], ["d"], prior, same_scope=True, **changes)[
                "missing"
            ],
            ["c"],
        )
        self.assertEqual(
            compare_instances(["d"], ["d"], prior, same_scope=False)["missing"], []
        )

    def test_ts41_initial(self):
        result = compare_instances(["a"], ["a"], None, same_scope=True)
        self.assertFalse(result["comparable"])
        self.assertTrue(result["currentScopeKnown"])
        self.assertFalse(
            compare_instances([], ["a"], None, same_scope=True)["currentScopeKnown"]
        )

    def test_changed_hook(self):
        self.node()
        request = {"intent": "run", "authority": "user", "allow": ["test"]}
        before = plan(self.root, request)
        self.assertTrue(recheck(self.root, request, before))
        self.assertFalse(recheck(self.root, dict(request, noWrite=True), before))
        self.node(scripts={"test": "node --test", "pretest": "npm publish"})
        self.assertFalse(recheck(self.root, request, before))
        self.assertIn("发布", plan(self.root, request)["suites"][0]["excluded"])

    def test_no_parser(self):
        self.node()
        self.write(".charles/project.yaml", "testing: {}")
        with patch.dict(sys.modules, {"yaml": None}):
            r = self.run_plan()
        self.assertTrue(r["gaps"])
        self.assertEqual(r["suites"][0]["status"], "待核实")

    def test_config_conflict(self):
        self.node()
        self.write(".charles/project.yaml", "testing: {}\ntesting: {}")
        self.assertTrue(self.run_plan()["gaps"])

    def test_cli_no_action(self):
        self.node(test="echo PRIVATE_VALUE && touch bad")
        self.write(".env", "PRIVATE_VALUE")
        run = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), str(self.root), "--stdin"],
            input='{"intent":"stress","allow":["test"]}',
            text=True,
            capture_output=True,
            check=True,
            timeout=10,
        )
        self.assertNotIn("PRIVATE_VALUE", run.stdout)
        self.assertEqual(json.loads(run.stdout)["policy"]["allowed"], [])
        self.assertFalse((self.root / "bad").exists())

    def test_link(self):
        (self.root / "outside").symlink_to(self.root, target_is_directory=True)
        self.assertIn("链接", self.run_plan()["gaps"][0])

    def test_recursive_entry(self):
        self.node(test="npm test")
        self.assertIn("循环", self.run_plan()["suites"][0]["gaps"][0])

    def test_resume(self):
        self.node()
        row = self.run_plan(intent="resume", noNetwork=True, noPersist=True)
        self.assertEqual(row["policy"]["network"], "禁止")
        self.assertEqual(row["policy"]["persistence"], "禁止")
        self.assertIn("原进程", row["suites"][0]["gaps"][0])

    def test_condition(self):
        self.node()
        self.write(
            ".charles/project.yaml",
            "testing:\n  suites:\n    - {app: ., name: os, command: npm test, condition: macos}\n",
        )
        self.assertEqual(self.run_plan()["suites"][0]["status"], "待核实")
        fact = {"macos": {"applies": False, "evidence": "matrix-01"}}
        result = self.run_plan(conditions=fact)
        self.assertEqual(result["suites"][0]["status"], "不适用")
        self.assertFalse(result["suites"][0]["selected"])

    def test_constraints_and_lock(self):
        self.node()
        self.write("AGENTS.md", "no publish")
        lock = self.write("package-lock.json", "{}")
        first = self.run_plan()
        self.assertIn("AGENTS.md", first["gaps"][0])
        second = self.run_plan(constraintsReviewed=first["constraintsDigest"])
        self.assertFalse(second["gaps"])
        lock.write_text("changed")
        self.assertNotEqual(self.run_plan()["inputs"], first["inputs"])

    def test_narrowed_request(self):
        self.node("apps/a")
        self.node("apps/b")
        result = self.run_plan(apps=["apps/a"], suites=["apps/b:npm"])
        self.assertTrue(result["gaps"])
        self.assertFalse(any(s["selected"] for s in result["suites"]))
        self.assertEqual(self.run_plan(noWrite=True)["policy"]["allowed"], [])
        self.assertEqual(
            self.run_plan(candidate="staged")["suites"][0]["status"], "待核实"
        )

    def test_stale_equivalence(self):
        command = self.node(test="npm run format && node --test")
        item = self.run_plan()["suites"][0]
        command.write_text(command.read_text() + " ")
        changed = self.run_plan(equivalent={item["id"]: item["equivalenceDigest"]})
        self.assertIn("须核实拆分等价性", changed["suites"][0]["gaps"])

    def test_native_without_manifest(self):
        self.write("apps/ui/tests/page.test.js", "")
        self.write("apps/api/test_root.py", "")
        rows = self.run_plan()["suites"]
        self.assertEqual(
            [s["leaves"] for s in rows],
            [[["python", "-m", "unittest", "discover"]], [["node", "--test"]]],
        )
        self.assertEqual(self.run_plan(intent="add")["suites"][0]["status"], "待核实")
