"""B01a 的 C01–04。测试只改写临时副本。"""

import json
import shutil
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from tools.resources.checks import MissingParser, check_tree, links, parts
from tools.resources.manifest import Invalid, parse
from tools.resources.resolve import SAMPLE, resolve

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests/fixtures/b01"
NAME = "charles-test"
REPORT = "references/shared/common/report.md"

# 手工按来源字节核对，独立于被测解析器。精确集合同时排除额外的团队或绘图资源。
EXPECTED = {
    "SKILL.md": "4da59034c9d7f03735b2397e9655486d640cf8f4f3b4cabdf6e78a253b6e7d0d",
    "references/notes.md": "be7dd99c9043cec80daa1d18eae4eafdf9548b78afe9985d6c7fe276bb581c2e",
    "scripts/shared/testing/check.py": "45afe39156cd560358847d37b2eb3075aba5329043a2fd7b51fda2261ed98dd8",
    "references/shared/testing/rules.md": "206dab60d5433ebfea67d5b154a9e27f36f7868579fde8c4216da8da63fc90f0",
    "assets/shared/testing/sample.bin": "f2ace3566ea29135428f57206aacfe30d8f19152855d7216d19b7bbead68e876",
    "assets/shared/common/LICENSE": "9fe50478b63a80c6b475f4bd1b60c7deca9186f42b96e5a1b82f9b0ee81057a1",
    REPORT: "127231fa0eb83f081771f91d87b3a3f2cf6c5ade2db72288a94a5f3df436351e",
}


class Contracts(unittest.TestCase):
    """每个破坏性用例均从完整样本开始。"""

    @property
    def needs_yaml(self) -> bool:
        return self._testMethodName in {
            "test_c01_cli",
            "test_c01_metadata",
            "test_c01_malformed_agent",
            "test_c02_dropped_edge",
            "test_c02_oracle",
            "test_c04_missing_dynamic",
            "test_c04_missing_license",
            "test_c04_private_exception",
            "test_c04_renamed_team",
            "test_c04_unexpected_execution",
            "test_c04_unregistered_check",
            "test_c04_unsupported_reference",
        }

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(FIXTURE, self.root, dirs_exist_ok=True)
        self.manifest = self.root / "packaging/skills.json"
        self.doc = json.loads(self.manifest.read_bytes())
        self.entry = self.doc["entries"][0]
        self.skill = self.root / self.entry["root"]

    def reject(self, pattern: str) -> None:
        self.manifest.write_text(json.dumps(self.doc), encoding="utf-8")
        with self.assertRaisesRegex(Invalid, pattern):
            resolve(self.root, SAMPLE)

    def test_c01_planning_without_yaml(self) -> None:
        with patch.dict(sys.modules, {"yaml": None}):
            self.assertEqual(resolve(ROOT / "tests/fixtures/m11"), {})
            with self.assertRaises(MissingParser):
                resolve(self.root, SAMPLE)

    def test_c01_wrong_scope(self) -> None:
        with self.assertRaisesRegex(Invalid, "范围"):
            resolve(self.root)
        self.entry["name"] = "charles-coding"
        self.entry["root"] = "skills/charles-coding"
        self.reject("范围")

    def test_c01_downgrade(self) -> None:
        shutil.rmtree(self.skill)
        self.entry["state"] = "规划"
        for key in ("private", "dynamic", "evidenceRef"):
            del self.entry[key]
        self.reject("未批准")

    def test_c01_placeholder(self) -> None:
        (self.root / "skills/charles-init").mkdir()
        self.reject("实体")

    def test_c01_bad_json(self) -> None:
        with self.assertRaisesRegex(Invalid, "重复键"):
            parse(b'{"entries":[], "entries":[]}')
        for key, value in (
            ("unknown", True),
            ("groups", False),
            ("capabilities", ["x", "x"]),
            ("evidenceRef", None),
        ):
            with self.subTest(key=key):
                self.doc["entries"] = [{**self.entry, key: value}]
                self.reject(key)

    def test_c01_duplicate_names(self) -> None:
        self.doc["entries"].append(self.entry)
        self.reject("标识重复")

    def test_c01_metadata(self) -> None:
        for header in (
            "name: other",
            "name: charles-test\nname: charles-test",
            "name: !invalid test",
        ):
            with self.subTest(header=header):
                (self.skill / "SKILL.md").write_text(
                    f"---\n{header}\ndescription: desc\n---\n"
                )
                self.reject("YAML|名称")

    def test_c02_oracle(self) -> None:
        before = {
            p.relative_to(self.root): p.stat().st_mtime_ns for p in self.root.rglob("*")
        }
        plan = resolve(self.root, SAMPLE)[NAME]
        self.assertEqual({p: x["sha256"] for p, x in plan.items()}, EXPECTED)
        self.assertEqual(
            plan[REPORT]["chains"],
            [[NAME, "report", "report"], [NAME, "testing", "report", "report"]],
        )
        for path, item in plan.items():
            self.assertEqual(item["executable"], path.startswith("scripts/"))
            self.assertEqual((item["license"], item["uses"]), ("own", ["分发"]))
        self.assertEqual(
            before,
            {
                p.relative_to(self.root): p.stat().st_mtime_ns
                for p in self.root.rglob("*")
            },
        )

    def test_c02_cycle(self) -> None:
        self.doc["groups"][1]["requires"] = ["testing"]
        self.reject("testing → report → testing")

    def test_c02_missing_indirect(self) -> None:
        self.entry["groups"] = ["testing"]
        (self.root / "standards/common/LICENSE").unlink()
        self.reject("charles-test → testing → report .*LICENSE")

    def test_c02_team(self) -> None:
        self.entry["groups"] = ["testing"]
        self.doc["groups"][1]["audience"] = "团队专用"
        self.reject("团队专用组.*testing → report")

    def test_c02_unknown_group(self) -> None:
        self.doc["groups"][1]["requires"] = ["unknown"]
        self.reject("未知组")

    def test_c02_ambiguous_target(self) -> None:
        self.doc["files"][0]["path"] = "common/report.md"
        self.reject("目标冲突")

    def test_c03_raw_paths(self) -> None:
        for a, b in [
            ("A/a", "a/b"),
            ("中文/é", "中文/e\u0301"),
            ("file", "file/a"),
            ("a/b", "a"),
            ("a", "a"),
        ]:
            with self.subTest(a=a, b=b), self.assertRaises(Invalid):
                check_tree([(a, "100644"), (b, "100755")])
        for mode in ("120000", "160000"):
            with self.assertRaises(Invalid):
                check_tree([("sub", mode)])
        check_tree([("示例/规范.md", "100644")])

    def test_c03_unsafe_paths(self) -> None:
        for p in (
            "a//b",
            "a/../b",
            "/a",
            "a\\b",
            "x/CON.txt",
            "c:/a",
            "a.",
            "a ",
            "a/\0",
        ):
            with self.subTest(path=p), self.assertRaises(Invalid):
                parts(p)

    def test_c03_link(self) -> None:
        p = self.root / "standards/common/report.md"
        p.unlink()
        p.symlink_to(self.skill / "SKILL.md")
        self.reject("软链")

    def test_c03_markdown(self) -> None:
        links(
            "dir/a.md",
            b"[a](../b%20c.md?q=1#x) " + bytes([96]) + b"[b](missing)" + bytes([96]),
            {"b c.md"},
        )
        for ref in (
            "../secret",
            "%2e%2e/secret",
            "unknown",
            "x%2Fy",
            "%252e",
            "file:///tmp",
        ):
            with self.subTest(ref=ref), self.assertRaises(Invalid):
                links("a.md", f"[a]({ref})".encode(), set())

    def test_c04_missing_license(self) -> None:
        self.doc["groups"][1]["files"].remove("notice")
        self.reject("缺许可声明")

    def test_c04_license_use(self) -> None:
        self.doc["files"][2]["uses"].append("嵌入")
        self.reject("许可用途不足")

    def test_c04_missing_dynamic(self) -> None:
        self.doc["groups"][0]["files"].remove("sample")
        self.reject("动态依赖缺件")

    def test_c04_private_exception(self) -> None:
        self.entry["private"]["exceptions"] = [
            {
                "path": "scripts/missing.py",
                "purpose": "test",
                "license": "own",
                "uses": ["分发"],
                "audience": "通用",
                "executable": True,
            }
        ]
        self.reject("缺例外文件")

    def test_c04_renamed_team(self) -> None:
        scope = replace(
            SAMPLE, team_hashes=frozenset({EXPECTED["references/notes.md"]})
        )
        with self.assertRaisesRegex(Invalid, "团队专用"):
            resolve(self.root, scope)

    def test_c04_unexpected_execution(self) -> None:
        (self.skill / "references/notes.md").chmod(0o755)
        self.reject("执行位")

    def test_c04_secret(self) -> None:
        (self.skill / "references/.env").write_text("example")
        self.reject("未知私有文件")

    def test_c01_baseline(self) -> None:
        from tools.resources.resolve import Scope

        with self.assertRaisesRegex(Invalid, "比较基点"):
            Scope.for_batch(None, {}, {}, frozenset())
        base = {NAME: "可试用"}
        scope = Scope.for_batch(base, {NAME: "规划"}, {}, SAMPLE.checks)
        self.assertEqual(scope.minimum, base)
        with self.assertRaisesRegex(Invalid, "冲突"):
            Scope.for_batch(base, base, {NAME: ("退役", "decision")}, frozenset())
        with self.assertRaisesRegex(Invalid, "范围依据"):
            scope.check({NAME: {**self.entry, "changeRef": "self"}})
        retired = Scope.for_batch(base, {}, {NAME: ("退役", "decision")}, frozenset())
        retired.check({NAME: {"state": "退役", "changeRef": "decision"}})

    def test_c01_missing_fixture(self) -> None:
        shutil.rmtree(self.skill)
        self.reject("实体")

    def test_c01_malformed_agent(self) -> None:
        (self.skill / "agents").mkdir()
        (self.skill / "agents/openai.yaml").write_text(
            "ui: {display: one, display: two}"
        )
        self.reject("重复键")

    def test_c02_license_conflict(self) -> None:
        self.doc["licenses"].append({**self.doc["licenses"][0], "id": "different"})
        self.doc["files"].append(
            {**self.doc["files"][1], "id": "redeclared", "license": "different"}
        )
        self.doc["groups"][0]["files"].append("redeclared")
        self.reject("目标冲突")

    def test_c02_dropped_edge(self) -> None:
        self.doc["groups"][0]["requires"] = []
        self.manifest.write_text(json.dumps(self.doc))
        outputs = resolve(self.root, SAMPLE)[NAME]
        self.assertEqual(set(outputs), set(EXPECTED))
        self.assertEqual(outputs[REPORT]["chains"], [[NAME, "report", "report"]])

    def test_c02_nested_skill(self) -> None:
        self.doc["files"][0]["path"] = "hidden/SKILL.md"
        self.reject("嵌套入口")

    def test_c03_parent_link(self) -> None:
        folder = self.root / "standards/testing"
        folder.rename(self.root / "elsewhere")
        folder.symlink_to(self.root / "elsewhere")
        self.reject("软链")

    def test_c04_undeclared_private(self) -> None:
        (self.skill / "references/notes.xyz").touch()
        self.reject("未知私有文件")

    def test_c04_unregistered_check(self) -> None:
        self.entry["dynamic"][0]["check"] = "unknown"
        self.reject("未登记")

    def test_c04_unsupported_reference(self) -> None:
        (self.skill / "references/notes.md").write_text("[missing]: ./file.md")
        self.reject("待核实")

    def test_c04_hidden_source(self) -> None:
        self.doc["files"][1]["source"] = "standards/common/.env"
        self.reject("敏感路径")

    def test_c01_cli(self) -> None:
        import subprocess

        for options, code in [
            (["-S"], 2),
            ([], 0),
            (["-S", "--sample"], 2),
            (["--sample"], 0),
        ]:
            with self.subTest(options=options):
                args = [sys.executable, "-B"] + (["-S"] if "-S" in options else [])
                args.extend(["-m", "tools.resources"])
                if "--sample" in options:
                    args.append("--sample")
                result = subprocess.run(
                    args,
                    check=False,
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                self.assertEqual(result.returncode, code, result.stderr)
                if code:
                    self.assertIn("阻塞", result.stderr)
                else:
                    self.assertEqual(json.loads(result.stdout)["正式可安装数"], 0)
