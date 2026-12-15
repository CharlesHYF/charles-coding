"""B03a 的独立校验反例。涉及 Git 或文件写入的测试仅在临时目录运行。"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import verify
from tools.resources.manifest import Invalid
from tools.resources.resolve import SAMPLE
from tools.resources.snapshot import digest, git
from tools.resources.verification import (
    cache_matrix,
    cache_trial,
    compare,
    suite_result,
)

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests/fixtures/b01"
PACKAGE = "skills/charles-test"
REPORT = "references/shared/common/report.md"


def seed(root: Path) -> None:
    """显式列出每个来源，独立于构建映射和生成函数。"""
    shutil.copytree(FIXTURE, root, dirs_exist_ok=True)
    for source, target in (
        ("common/report.md", REPORT),
        ("common/LICENSE", "assets/shared/common/LICENSE"),
        ("testing/rules.md", "references/shared/testing/rules.md"),
        ("testing/check.py", "scripts/shared/testing/check.py"),
        ("testing/sample.bin", "assets/shared/testing/sample.bin"),
    ):
        dest = root / PACKAGE / target
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / "standards" / source, dest)


class SnapshotTests(unittest.TestCase):
    """冻结前后真实 Git 对象与未暂存副本的差异。"""

    @property
    def needs_yaml(self) -> bool:
        return self._testMethodName in {
            "test_c08_compare_untouched",
            "test_c08_ignored_vendor",
            "test_c08_shared_omission",
        }

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.root)], check=True)
        for k, v in (
            ("user.name", "Charles"),
            ("user.email", "w1400214654@outlook.com"),
            ("core.hooksPath", os.devnull),
            ("commit.gpgSign", "false"),
        ):
            git(self.root, "config", k, v)
        (self.root / ".gitignore").write_text("vendor/\n")
        seed(self.root)
        self.report = self.root / PACKAGE / REPORT
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "test: 固定候选")

    def test_c08_compare_untouched(self) -> None:
        self.assertEqual(compare(self.root, SAMPLE)["differences"], [])
        self.report.write_text("old")
        extra = self.report.with_name("other.md")
        extra.write_text("user")
        helper = self.root / PACKAGE / "scripts/shared/testing/check.py"
        helper.chmod(0o644)
        missing = self.root / PACKAGE / "assets/shared/common/LICENSE"
        missing.unlink()
        diff = compare(self.root, SAMPLE)["differences"]
        self.assertCountEqual(
            [d["errors"][0] for d in diff], ["内容过期", "多余", "执行位不符", "缺失"]
        )
        self.assertEqual(self.report.read_text(), "old")
        self.assertEqual(extra.read_text(), "user")
        self.assertFalse(missing.exists())
        self.assertFalse(os.access(helper, os.X_OK))

    def test_c08_no_fallback(self) -> None:
        (self.root / "standards/common/report.md").unlink()
        with self.assertRaisesRegex(Invalid, "report.md"):
            compare(self.root, SAMPLE)
        self.assertTrue(self.report.exists())

    def test_c08_ignored_vendor(self) -> None:
        p = self.root / PACKAGE / "assets/vendor/local.bin"
        p.parent.mkdir()
        p.write_bytes(b"local only")
        private = self.root / PACKAGE / "references/notes.md"
        private.write_text("[file](../assets/vendor/local.bin)")
        git(self.root, "add", private.relative_to(self.root).as_posix())
        work = verify.freeze(self.root, "worktree")
        key = p.relative_to(self.root).as_posix()
        self.assertIn(key, work.info["ignored"])
        staged = verify.freeze(self.root, "staged")
        self.assertNotIn(key, staged.files)
        with tempfile.TemporaryDirectory() as dest:
            staged.materialize(Path(dest))
            with self.assertRaisesRegex(Invalid, "vendor/local.bin"):
                compare(Path(dest), SAMPLE)
        self.assertTrue(p.exists())

    def test_c09_staged_vs_commit(self) -> None:
        path = self.report.relative_to(self.root).as_posix()
        original = self.report.read_bytes()
        self.report.write_bytes(b"stale")
        git(self.root, "add", path)
        self.report.write_bytes(original)
        before = (self.root / ".git/index").read_bytes()
        self.assertEqual(verify.freeze(self.root, "staged").files[path][1], b"stale")
        self.assertEqual(verify.freeze(self.root, "worktree").files[path][1], original)
        self.assertEqual(
            verify.freeze(self.root, "commit", "HEAD").files[path][1], original
        )
        self.assertEqual((self.root / ".git/index").read_bytes(), before)

    def test_c09_tools_and_assertions(self) -> None:
        for file in (
            "tools/resources/resolve.py",
            "tests/contracts/test_resources.py",
            "Makefile",
        ):
            path = self.root / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixed")
            git(self.root, "add", file)
            path.write_bytes(b"new")
        snap = verify.freeze(self.root, "staged")
        with tempfile.TemporaryDirectory() as dest:
            snap.materialize(Path(dest))
            self.assertEqual(
                (Path(dest) / "tools/resources/resolve.py").read_bytes(), b"fixed"
            )
            self.assertEqual(
                (Path(dest) / "tests/contracts/test_resources.py").read_bytes(),
                b"fixed",
            )
            self.assertEqual((Path(dest) / "Makefile").read_bytes(), b"fixed")

    def test_c09_execute_selected(self) -> None:
        path = self.root / "tools/resources/verification.py"
        path.parent.mkdir(parents=True)
        path.write_text(
            "import json, pathlib\n"
            "def main():\n"
            "    print(json.dumps(dict(result='通过', declared=14, entries=0, differences=[], marker=pathlib.Path('tests/marker').read_text())))\n"
        )
        marker = self.root / "tests/marker"
        marker.parent.mkdir(exist_ok=True)
        marker.write_text("staged")
        git(self.root, "add", "tools", "tests")
        marker.write_text("unstaged")
        path.write_text("raise AssertionError")
        with tempfile.TemporaryDirectory() as folder:
            result = verify.run_group(
                verify.freeze(self.root, "staged"), "resources", Path(folder)
            )
        self.assertEqual(result["marker"], "staged")

    def test_c09_root_alias(self) -> None:
        git(
            self.root,
            "update-index",
            "--add",
            "--cacheinfo",
            "100644,"
            + git(self.root, "rev-parse", "HEAD:.gitignore").decode().strip()
            + ",Skills/charles-coding/SKILL.md",
        )
        with self.assertRaisesRegex(verify.Blocked, "Skills"):
            verify.freeze(self.root, "staged")

    def test_c09_collision(self) -> None:
        oid = git(self.root, "rev-parse", "HEAD:.gitignore").decode().strip()
        for name in ("tools/verify.py", "Tools/verify.py"):
            git(
                self.root,
                "-c",
                "core.ignorecase=false",
                "update-index",
                "--add",
                "--cacheinfo",
                f"100644,{oid},{name}",
            )
        git(self.root, "commit", "-qm", "test: 路径碰撞")
        with self.assertRaisesRegex(verify.Blocked, "Tools"):
            verify.freeze(self.root, "commit", "HEAD")

    def test_c09_local_record(self) -> None:
        path = self.root / ".charles-coding/b02.json"
        path.parent.mkdir()
        path.write_text("private")
        git(self.root, "add", "-f", ".charles-coding")
        for kind in ("staged", "worktree"):
            with (
                self.subTest(kind=kind),
                self.assertRaisesRegex(verify.Blocked, "本地记录"),
            ):
                verify.freeze(self.root, kind)
        git(self.root, "commit", "-qm", "test: 本地记录")
        with self.assertRaisesRegex(verify.Blocked, "本地记录"):
            verify.freeze(self.root, "commit", "HEAD")

    def test_c09_worktree_alias(self) -> None:
        (self.root / "Tools").mkdir()
        with self.assertRaisesRegex(verify.Blocked, "Tools"):
            verify.freeze(self.root, "worktree")

    def test_c09_history_downgrade(self) -> None:
        # 以独立空树模拟首次引入。曾经存在的实体不能靠后续删除抹掉。
        origin = (
            git(
                self.root,
                "commit-tree",
                git(self.root, "mktree").decode().strip(),
                "-m",
                "test: 空树",
            )
            .decode()
            .strip()
        )
        tree = git(self.root, "rev-parse", "HEAD^{tree}").decode().strip()
        active = (
            git(self.root, "commit-tree", tree, "-p", origin, "-m", "test: 曾有实体")
            .decode()
            .strip()
        )
        manifest = (REPO / "tests/fixtures/m11/packaging/skills.json").read_bytes()
        batch = (
            git(self.root, "hash-object", "-w", "--stdin", stdin=manifest)
            .decode()
            .strip()
        )
        with (
            patch.object(verify, "ORIGIN", origin),
            patch.object(verify, "BATCH", batch),
        ):
            candidate = (
                git(
                    self.root,
                    "commit-tree",
                    git(self.root, "mktree").decode().strip(),
                    "-p",
                    active,
                    "-m",
                    "test: 清退",
                )
                .decode()
                .strip()
            )
            snap = verify.freeze(self.root, "commit", candidate)
            with self.assertRaisesRegex(verify.Blocked, "历史已有实体"):
                verify.basis(self.root, snap)

    def test_c09_merge_basis(self) -> None:
        tree = git(self.root, "mktree").decode().strip()
        origin = (
            git(self.root, "commit-tree", tree, "-m", "test: 首次引入前")
            .decode()
            .strip()
        )
        branch = (
            git(self.root, "commit-tree", tree, "-p", origin, "-m", "test: 任务")
            .decode()
            .strip()
        )
        merge = (
            git(
                self.root,
                "commit-tree",
                tree,
                "-p",
                origin,
                "-p",
                branch,
                "-m",
                "test: 合并",
            )
            .decode()
            .strip()
        )
        batch = (
            git(
                self.root,
                "hash-object",
                "-w",
                "--stdin",
                stdin=(REPO / "tests/fixtures/m11/packaging/skills.json").read_bytes(),
            )
            .decode()
            .strip()
        )
        snap = verify.freeze(self.root, "commit", merge)
        with (
            patch.object(verify, "ORIGIN", origin),
            patch.object(verify, "BATCH", batch),
        ):
            for base in ("", branch, merge):
                with (
                    self.subTest(base=base),
                    patch.dict(os.environ, VERIFY_BASE=base),
                    self.assertRaises(verify.Blocked),
                ):
                    verify.basis(self.root, snap)
            with patch.dict(os.environ, VERIFY_BASE=origin):
                self.assertEqual(verify.basis(self.root, snap)["base"], origin)

    def test_c09_missing_basis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [
                    "git",
                    "clone",
                    "--quiet",
                    "--no-local",
                    "--depth=1",
                    str(self.root),
                    tmp,
                ],
                check=True,
            )
            with self.assertRaisesRegex(verify.Blocked, "基点"):
                verify.verify(Path(tmp), "commit", "HEAD")

    def test_c08_shared_omission(self) -> None:
        from tools.resources.resolve import resolve

        missing = "references/shared/common/report.md"
        plans = resolve(self.root, SAMPLE)
        del plans["charles-test"][missing]
        self.report.unlink()
        with (
            patch("tools.resources.verification.resolve", return_value=plans),
            self.assertRaisesRegex(Invalid, "独立预期"),
        ):
            compare(self.root, SAMPLE)

    def test_c09_conflict(self) -> None:
        name = self.report.relative_to(self.root).as_posix()
        oid = git(self.root, "rev-parse", "HEAD:" + name).decode().strip()
        git(self.root, "update-index", "--force-remove", name)
        git(
            self.root,
            "update-index",
            "--index-info",
            stdin=f"100644 {oid} 2\t{name}\n".encode(),
        )
        with self.assertRaisesRegex(verify.Blocked, "未合并"):
            verify.freeze(self.root, "staged")

    def test_c09_intent_to_add(self) -> None:
        (self.root / "tools").mkdir()
        (self.root / "tools/new.py").write_text("pending")
        git(self.root, "add", "-N", "tools/new.py")
        with self.assertRaisesRegex(verify.Blocked, "新增"):
            verify.freeze(self.root, "staged")

    def test_c09_change_during_run(self) -> None:
        def change(*_: object) -> dict:
            self.report.write_text("new")
            git(self.root, "add", self.report.relative_to(self.root).as_posix())
            return {"result": "通过"}

        with (
            patch.object(verify, "basis", return_value={}),
            patch.object(verify, "run_group", side_effect=change),
        ):
            result = verify.verify(self.root, "staged", "")
        self.assertEqual(result["result"], "失败")
        self.assertIn("快照发生变化", result["reason"])

    def test_c09_raw_conflicts(self) -> None:
        for left, right in [("a", "A"), ("规则/É", "规则/e\u0301"), ("d", "d/a")]:
            with self.subTest(left=left), self.assertRaises(verify.Blocked):
                verify.validate_names([(left, "100644", ""), (right, "100644", "")])
        with self.assertRaises(verify.Blocked):
            verify.validate_names([("x", "120000", "")])


class Gates(unittest.TestCase):
    """汇总、离线缓存与停止条件。"""

    def test_c10_invalid_options(self) -> None:
        for args in [
            {"SNAPSHOT": "unknown"},
            {"SNAPSHOT": "commit"},
            {"REV": "HEAD"},
            {"SNAPSHOT": "commit", "REV": "invalid"},
            {"SKILL": "x"},
        ]:
            with self.subTest(args=args):
                result = subprocess.run(
                    [sys.executable, "-B", "-I", "tools/verify.py"],
                    cwd=REPO,
                    env={"PATH": os.environ["PATH"], "FORMAT": "json", **args},
                    capture_output=True,
                    check=False,
                    timeout=10,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(json.loads(result.stdout)["result"], "参数错误")

    def test_c10_text_json(self) -> None:
        for command, env in [
            (["tools/verify.py"], {"SNAPSHOT": "commit", "REV": "invalid"}),
            (["-m", "tools.resources.build", "preview"], {"SNAPSHOT": "staged"}),
            (["-m", "tools.resources.build", "build"], {"TARGET": "bad"}),
            (["-m", "tools.resources", "--bad"], {}),
        ]:
            with self.subTest(command=command):
                results = [
                    subprocess.run(
                        [sys.executable, "-B", *command],
                        cwd=REPO,
                        env={"PATH": os.environ["PATH"], "FORMAT": fmt, **env},
                        capture_output=True,
                        text=True,
                        timeout=10,
                        check=False,
                    )
                    for fmt in ("json", "text")
                ]
                machine, text = results
                row = json.loads(machine.stdout)
                self.assertEqual(machine.returncode, text.returncode)
                self.assertEqual(row["exit"], 2)
                self.assertEqual(row["result"], "参数错误")
                self.assertEqual(row["attempts"], 0)
                for field in ("operation", "result", "reason", "recovery"):
                    self.assertIn(row[field], text.stdout + text.stderr)
                self.assertNotIn(str(REPO), machine.stdout + text.stdout + text.stderr)

    def test_c10_without_yaml(self) -> None:
        # 只驱动清单组，避免递归启动 verify。
        item = subprocess.run(
            [
                sys.executable,
                "-B",
                "-S",
                "-c",
                "from tools.resources.verification import main; raise SystemExit(main())",
                "test_resources",
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        report = json.loads(item.stdout)
        self.assertNotEqual(item.returncode, 0)
        self.assertEqual(report["result"], "阻塞")
        self.assertIn(
            "test_resources.Contracts.test_c01_planning_without_yaml", report["passed"]
        )
        self.assertIn("test_resources.Contracts.test_c02_oracle", report["blocked"])
        self.assertEqual(report["failed"], [])
        self.assertEqual(report["skipped"], [])

    def test_c10_planning(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(REPO / "tests/fixtures/m11/packaging", root / "packaging")
            self.assertEqual(compare(root)["entries"], 0)
            (root / PACKAGE).mkdir(parents=True)
            with self.assertRaises(Invalid):
                compare(root)

    def test_c10_zero_and_skip(self) -> None:
        self.assertEqual(suite_result(unittest.TestSuite())["result"], "阻塞")

        def skip() -> None:
            raise unittest.SkipTest("not available")

        self.assertEqual(
            suite_result(unittest.TestSuite([unittest.FunctionTestCase(skip)]))[
                "result"
            ],
            "阻塞",
        )

    def test_c11_cache(self) -> None:
        cases = cache_matrix(REPO)["trials"]
        self.assertEqual(
            [c["status"] for c in cases], ["未命中", "命中", "未命中", "损坏"]
        )
        self.assertEqual(len({c["key"] for c in cases}), 2)
        for case in cases:
            self.assertEqual(case["checks"], {"内容摘要": True, "二进制原样复制": True})

    def test_c11_untrusted_cache(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "local"
            source.write_bytes(b"\0\xff\x7f\1")
            expected = digest(source.read_bytes())
            cache_trial(root, source, b"a", expected)
            source.unlink()
            trial = cache_trial(root, source, b"a", expected, trusted=False)
            self.assertEqual(trial["result"], "阻塞")

    def test_c12_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            item = verify.child(
                [sys.executable, "-c", "import time;time.sleep(10)"],
                root,
                root / "home",
                0.1,
            )
            self.assertEqual(item["result"], "阻塞")
            self.assertIn("超时", item["reason"])

    def test_c12_bad_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            item = verify.child(
                [sys.executable, "-c", "print('invalid')"], root, root / "home", 5
            )
            self.assertEqual(item["result"], "失败")

    def test_c12_continue(self) -> None:
        snap = verify.Frozen(
            {key: ("100644", b"") for key in verify.REQUIRED}, {"snapshot": "staged"}
        )
        seen = []

        def runner(_: object, group: str, folder: Path) -> dict:
            seen.append(group)
            return {"result": "失败" if group == "resources" else "通过"}

        with (
            patch.object(verify, "LOCK", verify.sha(b"")),
            patch.object(verify, "basis", return_value={}),
            patch.object(verify, "freeze", return_value=snap),
            patch.object(verify, "run_group", side_effect=runner),
        ):
            result = verify.verify(REPO, "staged", "")
        self.assertEqual(seen, list(verify.GROUPS))
        self.assertEqual(result["result"], "失败")

    def test_c12_cancel(self) -> None:
        snap = verify.Frozen(
            {key: ("100644", b"") for key in verify.REQUIRED}, {"snapshot": "staged"}
        )
        with (
            patch.object(verify, "LOCK", verify.sha(b"")),
            patch.object(verify, "basis", return_value={}),
            patch.object(verify, "freeze", return_value=snap),
            patch.object(verify, "run_group", side_effect=KeyboardInterrupt) as runner,
        ):
            result = verify.verify(REPO, "staged", "")
        runner.assert_called_once()
        self.assertEqual(result["result"], "阻塞")
        self.assertEqual(result["notStarted"], result["required"])
        self.assertEqual(result["groups"]["test_verify"]["attempts"], 0)

    def test_c12_same_count(self) -> None:
        snap = verify.Frozen({}, {"snapshot": "staged"})
        n = verify.SUITES["test_resources"][0]
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(
                verify,
                "child",
                return_value={"result": "通过", "passed": ["other"] * n, "ran": n},
            ),
        ):
            item = verify.run_group(snap, "test_resources", Path(folder))
            self.assertEqual(item["result"], "失败")
