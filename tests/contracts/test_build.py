"""B02a 在临时 Git 工作区验证 C04–07，无客户端写入。"""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.resources import transaction as tx
from tools.resources.build import run
from tools.resources.manifest import Invalid, Row
from tools.resources.resolve import SAMPLE
from tools.resources.snapshot import git

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/b01"
PREFIX = "skills/charles-test/"
REPORT = PREFIX + "references/shared/common/report.md"
HELPER = PREFIX + "scripts/shared/testing/check.py"
BINARY = PREFIX + "assets/shared/testing/sample.bin"
NOTICE = PREFIX + "assets/shared/common/LICENSE"
RULES = PREFIX + "references/shared/testing/rules.md"


class PowerLoss(BaseException):
    """模拟进程未执行普通异常处理的中断。"""


def workspace(root: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    for key, value in [
        ("user.name", "Charles"),
        ("user.email", "w1400214654@outlook.com"),
        ("core.hooksPath", os.devnull),
        ("commit.gpgSign", "false"),
    ]:
        git(root, "config", key, value)
    (root / ".gitignore").write_text(".charles-coding/\n")
    git(root, "add", ".gitignore")
    git(root, "commit", "-qm", "chore: 建立隔离基点")
    shutil.copytree(FIXTURE, root, dirs_exist_ok=True)


class BuildTests(unittest.TestCase):
    """每个场景都在新仓库开始，交付范围由 SAMPLE 约束。"""

    @property
    def needs_yaml(self) -> bool:
        return self._testMethodName not in {
            "test_c04_missing_notice",
            "test_c07_lock",
        }

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        workspace(self.root)
        self.report = self.root / REPORT
        self.source = self.root / "standards/common/report.md"
        self.manifest = self.root / "packaging/skills.json"
        self.record = self.root / tx.STATE

    def build(self) -> Row:
        return run(self.root, SAMPLE, "build")

    def commit(self) -> None:
        git(self.root, "add", "packaging", "skills", "standards")
        git(self.root, "commit", "-qm", "test: 固定样本")

    def change(self) -> None:
        self.source.write_bytes(b"changed\n")
        (self.root / "standards/testing/sample.bin").write_bytes(b"\0new")

    def interrupt(self, number: int = 1) -> None:
        real = tx.replace

        def stop(*args: object) -> None:
            nonlocal number
            real(*args)
            if args[1] != tx.STATE:
                number -= 1
                if not number:
                    raise PowerLoss

        with patch.object(tx, "replace", stop), self.assertRaises(PowerLoss):
            self.build()

    def test_c04_missing_notice(self) -> None:
        (self.root / "standards/common/LICENSE").unlink()
        with self.assertRaisesRegex(Invalid, "LICENSE"):
            self.build()
        self.assertFalse(self.record.exists())

    def test_c04_private_untouched(self) -> None:
        private = self.root / PREFIX / "references/notes.md"
        private.write_text("自有资源")
        self.build()
        self.assertEqual(private.read_text(), "自有资源")
        self.assertNotIn(
            str(private.relative_to(self.root)), tx.state(self.root)["files"]
        )

    def test_c05_preview_no_writes(self) -> None:
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        plan = run(self.root, SAMPLE)
        self.assertEqual(plan["counts"], {"新增": 5})
        self.assertEqual(
            before, {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        )

    def test_c05_exact_outputs(self) -> None:
        index = git(self.root, "ls-files", "--stage")
        first = self.build()
        self.assertEqual(
            {r["path"] for r in first["files"]}, {REPORT, HELPER, BINARY, NOTICE, RULES}
        )
        self.assertEqual((self.root / BINARY).read_bytes(), b"\0\xff\x7f\1")
        self.assertTrue(os.access(self.root / HELPER, os.X_OK))
        self.assertEqual(
            (self.root / NOTICE).read_bytes(),
            (self.root / "standards/common/LICENSE").read_bytes(),
        )
        self.assertEqual(self.source.read_bytes(), self.report.read_bytes())
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        second = self.build()
        self.assertEqual(second["written"], 0)
        self.assertEqual(first["contentDigest"], second["contentDigest"])
        self.assertEqual(
            before, {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        )
        self.assertEqual(index, git(self.root, "ls-files", "--stage"))

    def test_c05_reproducible(self) -> None:
        a = self.build()
        other = self.root.parent / (self.root.name + "-other")
        other.mkdir()
        self.addCleanup(shutil.rmtree, other)
        workspace(other)
        manifest = other / "packaging/skills.json"
        doc = json.loads(manifest.read_bytes())
        doc["groups"].reverse()
        doc["files"].reverse()
        manifest.write_text(json.dumps(doc))
        with patch.dict(os.environ, {"TZ": "UTC"}):
            b = run(other, SAMPLE, "build")
        for key in ["planDigest", "contentDigest"]:
            self.assertEqual(a[key], b[key])

    def test_c05_source_updates(self) -> None:
        self.build()
        for text in ["new", "second"]:
            self.source.write_text(text)
            self.assertEqual(self.build()["counts"], {"更新": 1, "未变": 4})
            self.assertEqual(self.report.read_text(), text)
        self.commit()
        self.assertEqual(self.build()["written"], 0)
        self.source.write_text("after commit")
        self.assertEqual(self.build()["written"], 1)

    def test_c06_conflict_blocks_batch(self) -> None:
        self.build()
        self.change()
        self.report.write_text("user")
        result = self.build()
        self.assertEqual(result["result"], "失败")
        self.assertEqual(self.report.read_text(), "user")
        self.assertEqual((self.root / BINARY).read_bytes(), b"\0\xff\x7f\1")
        self.report.unlink()
        self.assertEqual(self.build()["written"], 0)

    def test_c06_unowned(self) -> None:
        self.report.parent.mkdir(parents=True)
        self.report.write_bytes(self.source.read_bytes())
        self.assertEqual(self.build()["counts"]["冲突"], 1)
        self.assertFalse(self.record.exists())

    def test_c06_prune(self) -> None:
        self.build()
        doc = json.loads(self.manifest.read_bytes())
        doc["entries"][0]["groups"].remove("report")
        self.manifest.write_text(json.dumps(doc))
        before = self.record.read_bytes()
        result = self.build()
        self.assertTrue(result["planChanged"])
        self.assertEqual(result["written"], 0)
        self.assertEqual(self.record.read_bytes(), before)
        self.assertTrue(self.report.exists())
        doc["groups"][0]["files"].remove("helper")
        self.manifest.write_text(json.dumps(doc))
        self.assertEqual(self.build()["counts"]["移除"], 1)
        self.assertFalse((self.root / HELPER).exists())
        self.assertTrue(self.report.exists())

    def test_c06_lost_record(self) -> None:
        self.build()
        self.record.unlink()
        self.assertEqual(self.build()["counts"]["冲突"], 5)
        self.record.write_text("{}")
        with self.assertRaisesRegex(Invalid, "损坏"):
            self.build()

    def test_c06_parent_link(self) -> None:
        self.report.parent.parent.symlink_to(self.root / "standards")
        with self.assertRaises(Invalid):
            self.build()

    def test_c06_repair(self) -> None:
        self.build()
        self.report.write_text("wrong")
        self.commit()
        self.assertEqual(self.build()["counts"]["基点漂移"], 1)
        plan = run(self.root, SAMPLE, "repair", (REPORT,))
        self.assertEqual(self.report.read_text(), "wrong")
        with self.assertRaisesRegex(Invalid, "摘要"):
            run(self.root, SAMPLE, "repair", (REPORT,), "stale")
        self.report.write_text("user")
        self.assertEqual(run(self.root, SAMPLE, "repair", (REPORT,))["result"], "失败")
        self.assertEqual(self.report.read_text(), "user")
        self.report.write_text("wrong")
        result = run(self.root, SAMPLE, "repair", (REPORT,), plan["approvalDigest"])
        self.assertEqual(result["written"], 1)
        self.assertEqual(self.report.read_bytes(), self.source.read_bytes())
        self.assertEqual(run(self.root, SAMPLE, "repair", (REPORT,))["written"], 0)
        self.commit()
        self.assertEqual(self.build()["result"], "无变化")

    def test_c06_permission_repair(self) -> None:
        self.build()
        (self.root / HELPER).chmod(0o644)
        self.commit()
        plan = run(self.root, SAMPLE, "repair", (HELPER,))
        run(self.root, SAMPLE, "repair", (HELPER,), plan["approvalDigest"])
        self.assertTrue(os.access(self.root / HELPER, os.X_OK))

    def test_c07_abrupt_stop(self) -> None:
        self.build()
        previous = self.record.read_bytes()
        before = self.report.read_bytes()
        self.change()
        self.interrupt(2)
        pending = tx.state(self.root)
        self.assertEqual(pending["phase"], "pending")
        with self.assertRaisesRegex(Invalid, "未完成事务"):
            run(self.root, SAMPLE)
        self.assertEqual(pending, tx.state(self.root))
        tx.recover(self.root, pending)
        self.assertEqual(self.report.read_bytes(), before)
        self.assertEqual(self.record.read_bytes(), previous)

    def test_c07_user_edit_during_interruption(self) -> None:
        self.build()
        self.change()
        self.interrupt(2)
        self.report.write_text("user")
        with self.assertRaisesRegex(Invalid, "保留人工修改"):
            self.build()
        self.assertEqual(self.report.read_text(), "user")
        self.assertEqual(tx.state(self.root)["phase"], "pending")
        self.assertEqual((self.root / BINARY).read_bytes(), b"\0\xff\x7f\1")

    def test_c07_io_failure(self) -> None:
        self.build()
        previous = self.record.read_bytes()
        self.change()
        real = tx.replace

        def fail(*args: object) -> None:
            if args[1] == REPORT:
                raise OSError("disk full")
            real(*args)

        with (
            patch.object(tx, "replace", fail),
            self.assertRaisesRegex(Invalid, "已恢复"),
        ):
            self.build()
        self.assertEqual(previous, self.record.read_bytes())
        self.assertEqual((self.root / BINARY).read_bytes(), b"\0\xff\x7f\1")

    def test_c07_branch_change(self) -> None:
        self.interrupt()
        git(self.root, "switch", "-qc", "other")
        with self.assertRaisesRegex(Invalid, "另一工作区"):
            self.build()
        git(self.root, "switch", "-q", "main")
        self.assertEqual(self.build()["recovery"], "已恢复")

    def test_c07_other_workspace(self) -> None:
        self.interrupt()
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp).resolve()
            shutil.copytree(self.root, other, dirs_exist_ok=True)
            before = (other / tx.STATE).read_bytes()
            with self.assertRaisesRegex(Invalid, "另一工作区"):
                run(other, SAMPLE, "build")
            self.assertEqual(before, (other / tx.STATE).read_bytes())

    def test_c07_lock(self) -> None:
        with tx.lock(self.root), self.assertRaisesRegex(Invalid, "已有构建"):
            self.build()

    def test_c06_changed_source_invalidates_repair(self) -> None:
        self.build()
        self.report.write_text("wrong")
        self.commit()
        self.source.write_text("new")
        with self.assertRaisesRegex(Invalid, "来源已变化"):
            run(self.root, SAMPLE, "repair", (REPORT,))
        self.assertEqual(self.report.read_text(), "wrong")

    def test_c07_rollback_reentry(self) -> None:
        self.interrupt(2)
        pending = tx.state(self.root)
        real = tx.replace

        def stop(*args: object) -> None:
            real(*args)
            raise PowerLoss

        with patch.object(tx, "replace", stop), self.assertRaises(PowerLoss):
            tx.recover(self.root, pending)
        tx.recover(self.root, tx.state(self.root))
        self.assertFalse(self.record.exists())
        self.assertFalse((self.root / PREFIX / "assets").exists())
        self.assertTrue((self.root / PREFIX / "references/notes.md").is_file())

    def test_c07_intent_before_first_file(self) -> None:
        real = tx._save

        def stop(*args: object) -> None:
            real(*args)
            raise PowerLoss

        with patch.object(tx, "_save", stop), self.assertRaises(PowerLoss):
            self.build()
        self.assertFalse(self.report.exists())
        self.assertEqual(self.build()["recovery"], "已恢复")

    def test_c07_after_confirmation(self) -> None:
        real = tx._save

        def stop(root: Path, old: Row, new: Row) -> None:
            real(root, old, new)
            if new.get("phase") == "confirmed":
                raise PowerLoss

        with patch.object(tx, "_save", stop), self.assertRaises(PowerLoss):
            self.build()
        self.assertEqual(tx.state(self.root)["phase"], "confirmed")
        self.assertEqual(self.build()["written"], 0)

    def test_c07_change_after_preview(self) -> None:
        real = tx.apply

        def change(*args: object) -> None:
            self.source.write_text("changed during build")
            real(*args)

        with (
            patch.object(tx, "apply", change),
            self.assertRaisesRegex(Invalid, "来源变化"),
        ):
            self.build()
        self.assertFalse(self.report.exists())
        self.assertFalse(self.record.exists())

    def test_c07_permission_and_removal_rollback(self) -> None:
        self.build()
        doc = json.loads(self.manifest.read_bytes())
        doc["files"][2]["executable"] = False
        (self.root / "standards/testing/check.py").chmod(0o644)
        self.manifest.write_text(json.dumps(doc))
        self.interrupt()
        self.assertFalse(os.access(self.root / HELPER, os.X_OK))
        tx.recover(self.root, tx.state(self.root))
        self.assertTrue(os.access(self.root / HELPER, os.X_OK))
        doc["groups"][0]["files"].remove("helper")
        self.manifest.write_text(json.dumps(doc))
        self.interrupt()
        self.assertFalse((self.root / HELPER).exists())
        tx.recover(self.root, tx.state(self.root))
        self.assertTrue(os.access(self.root / HELPER, os.X_OK))

    def test_c07_before_confirmation_and_corrupt_journal(self) -> None:
        real = tx._save

        def stop(root: Path, old: Row, new: Row) -> None:
            if new.get("phase") == "confirmed":
                raise PowerLoss
            real(root, old, new)

        with patch.object(tx, "_save", stop), self.assertRaises(PowerLoss):
            self.build()
        self.assertTrue(self.report.is_file())
        original = self.record.read_bytes()
        self.record.write_bytes(original[:40])
        with self.assertRaisesRegex(Invalid, "记录损坏"):
            self.build()
        self.assertTrue(self.report.is_file())
        self.record.write_bytes(original)
        tx.recover(self.root, tx.state(self.root))
        self.assertFalse(self.report.exists())

    def test_c07_process_exit(self) -> None:
        """独立进程在第一次文件替换后退出，必须释放锁且保留恢复信息。"""
        import sys

        program = """
import os, sys
from pathlib import Path
from tools.resources import transaction as tx
from tools.resources.build import run
from tools.resources.resolve import SAMPLE
replace=tx.replace
def stop(*args):
    replace(*args)
    if args[1]!=tx.STATE:
        os._exit(17)
tx.replace=stop
run(Path(sys.argv[1]),SAMPLE,'build')
"""
        result = subprocess.run(
            [sys.executable, "-B", "-c", program, str(self.root)],
            cwd=FIXTURE.parents[2],
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 17)
        self.assertEqual(tx.state(self.root)["phase"], "pending")
        self.assertEqual(self.build()["recovery"], "已恢复")
        self.assertEqual(self.report.read_bytes(), self.source.read_bytes())

    def test_c07_repair_interrupted(self) -> None:
        self.build()
        self.report.write_text("wrong")
        self.commit()
        plan = run(self.root, SAMPLE, "repair", (REPORT,))
        real = tx.replace

        def stop(*args: object) -> None:
            real(*args)
            if args[1] == REPORT:
                raise PowerLoss

        with patch.object(tx, "replace", stop), self.assertRaises(PowerLoss):
            run(self.root, SAMPLE, "repair", (REPORT,), plan["approvalDigest"])
        self.assertEqual(self.build()["result"], "失败")
        self.assertEqual(self.report.read_text(), "wrong")

    def test_c06_unchanged_toplevel(self) -> None:
        self.build()
        extra = self.report.with_name("personal.md")
        extra.write_text("personal")
        self.change()
        self.assertEqual(self.build()["written"], 0)
        self.assertEqual(extra.read_text(), "personal")
        self.assertNotEqual(self.report.read_bytes(), self.source.read_bytes())

    def test_c05_make(self) -> None:
        """隔离执行正式范围的 Make，避免向调用方工作区写入。"""
        import sys

        repo = FIXTURE.parents[2]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(["git", "init", "-q", folder], check=True)
            git(
                root,
                "-c",
                "user.name=Charles",
                "-c",
                "user.email=w1400214654@outlook.com",
                "-c",
                "core.hooksPath=" + os.devnull,
                "-c",
                "commit.gpgSign=false",
                "commit",
                "--allow-empty",
                "-qm",
                "test: 建立空基点",
            )
            shutil.copy(repo / "Makefile", root)
            for directory in ("tools", "packaging", "skills", "standards"):
                shutil.copytree(repo / directory, root / directory)
            shutil.copy(repo / "LICENSE", root)
            git(root, "add", ".")
            git(
                root,
                "-c",
                "user.name=Charles",
                "-c",
                "user.email=w1400214654@outlook.com",
                "-c",
                "core.hooksPath=" + os.devnull,
                "-c",
                "commit.gpgSign=false",
                "commit",
                "-qm",
                "test: 固定正式范围",
            )
            home = root.parent / ("unused-" + root.name)
            for args in [
                [],
                ["sync"],
                ["uninstall"],
                ["preview", "ACTION=uninstall"],
                ["build", "TARGET=bad"],
                ["preview"],
                ["build"],
            ]:
                with self.subTest(args=args):
                    result = subprocess.run(
                        ["make", "FORMAT=json", f"PYTHON={sys.executable}", *args],
                        env={**os.environ, "HOME": str(home)},
                        check=False,
                        text=True,
                        capture_output=True,
                        cwd=root,
                        timeout=20,
                    )
                    if args == ["build"]:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(json.loads(result.stdout)["written"], 0)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                    if args == ["build", "TARGET=bad"]:
                        self.assertEqual(
                            json.loads(result.stdout)["result"], "参数错误"
                        )
                    self.assertFalse((root / ".charles-coding").exists())

    def test_c07_interrupted_link(self) -> None:
        """在新增目标已有目录项但临时名仍存在的窄窗口中断。"""
        import sys

        program = """
import os,sys
from pathlib import Path
from tools.resources.build import run
from tools.resources.resolve import SAMPLE
link=os.link
def stop(*args,**kwargs):
    link(*args,**kwargs)
    os._exit(23)
os.link=stop
run(Path(sys.argv[1]),SAMPLE,'build')
"""
        result = subprocess.run(
            [sys.executable, "-B", "-c", program, str(self.root)],
            cwd=FIXTURE.parents[2],
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 23)
        self.assertEqual(self.build()["recovery"], "已恢复")
        self.assertEqual(self.build()["written"], 0)
        self.assertEqual(list(self.record.parent.glob(".b02-*")), [])
