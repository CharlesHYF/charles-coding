"""脱离仓库独立加载包内脚本，校验真实入口和移除依赖的反例。"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.resources.manifest import Invalid
from tools.resources.resolve import CURRENT, resolve
from tools.resources.verification import compare

ROOT = Path(__file__).resolve().parents[2]


class Package(unittest.TestCase):
    @property
    def needs_yaml(self):
        return self._testMethodName != "test_isolated"

    def test_isolated(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            folder = root / "charles-test"
            shutil.copytree(ROOT / "skills/charles-test", folder)
            project = root / "demo"
            tests = project / "tests"
            tests.mkdir(parents=True)
            (tests / "test_one.py").write_text(
                "import unittest\nclass T(unittest.TestCase):\n def test_ok(self): self.assertEqual(1,1)"
            )
            cmd = [
                sys.executable,
                "-I",
                "-B",
                str(folder / "scripts/shared/testing/execute.py"),
                str(project),
            ]
            body = {
                "request": {
                    "intent": "run",
                    "authority": "local",
                    "allow": ["test", "collect"],
                }
            }

            def run():
                return json.loads(
                    subprocess.check_output(
                        cmd, cwd=project, input=json.dumps(body), text=True, timeout=10
                    )
                )

            plan = run()
            body.update(
                review={"planDigest": plan["planDigest"], "local": [".:unittest"]},
                ledger={"task": "session", "retries": []},
            )
            cmd.append("--run")
            result = run()
            self.assertEqual(result["assessment"]["request"], "通过")
            self.assertIn(
                ["pass", "test_one.T.test_ok"], result["attempts"][0]["events"]
            )

    def test_package(self):
        self.assertEqual(compare(ROOT, CURRENT)["differences"], [])
        plans = resolve(ROOT, CURRENT)
        self.assertEqual(
            set(plans), {k for k, v in CURRENT.minimum.items() if v == "可试用"}
        )
        for name, files in plans.items():
            self.assertIn("assets/shared/common/LICENSE", files)
            self.assertIn("references/shared/common/boundaries.md", files)
            self.assertTrue(
                all(
                    name == "charles-auto" or row["audience"] == "通用"
                    for row in files.values()
                )
            )
        self.assertIn(
            "scripts/shared/testing/unittest_worker.py", plans["charles-test"]
        )

    def test_remove(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for name in ("packaging", "skills", "standards"):
                shutil.copytree(ROOT / name, root / name)
            shutil.copy(ROOT / "LICENSE", root)
            (root / "skills/charles-test/scripts/shared/testing/inventory.py").unlink()
            self.assertTrue(compare(root, CURRENT)["differences"])
            (root / "standards/common/LICENSE").unlink()
            with self.assertRaises(Invalid):
                resolve(root, CURRENT)
