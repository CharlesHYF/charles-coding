"""七类临时客户端、用户文件保护及跨目标恢复。"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.resources import transaction as tx
from tools.sync import CLIENTS, INDEX, PENDING, sync, targets


class Sync(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        for name in CLIENTS:
            (self.home / ("." + name)).mkdir()
        self.roots = targets(self.home)
        self.root = self.roots[0]
        self.files = {
            "charles-test": {"charles-test/SKILL.md": (b"test", 0o644)},
            "charles-mode": {"charles-mode/SKILL.md": (b"mode", 0o644)},
        }

    def test_preview(self):
        self.assertEqual(len(sync(self.roots, self.files, preview=True)), 7)
        self.assertFalse(any(p.exists() for p in self.roots))
        sync(self.roots, self.files)
        self.assertFalse(any(row["changes"] for row in sync(self.roots, self.files)))
        self.files["charles-mode"]["charles-mode/SKILL.md"] = (b"next", 0o644)
        self.assertEqual(
            sync(self.roots, self.files)[0]["changes"][0][0], "charles-mode/SKILL.md"
        )

    def test_hand_edit(self):
        sync(self.roots, self.files)
        user = self.roots[-1] / "charles-test/SKILL.md"
        user.write_text("user")
        with self.assertRaises(ValueError):
            sync(self.roots, {}, remove=True)
        self.assertTrue((self.root / "charles-test/SKILL.md").exists())
        self.assertEqual(user.read_text(), "user")

    def test_edit_after_inventory(self):
        key = "charles-mode/SKILL.md"
        for remove in (True, False):
            with self.subTest(remove=remove):
                target = self.home / ("uninstall" if remove else "upgrade")
                sync([target], self.files)
                original = (target / INDEX).read_bytes()
                read = tx.read
                count = 0

                def edit(root, path, read=read):
                    nonlocal count
                    if path == key:
                        count += 1
                        if count == 2:
                            (root / key).write_bytes(b"user edit")
                    return read(root, path)

                packages = (
                    {} if remove else {"charles-mode": {key: (b"updated", 0o644)}}
                )
                with patch.object(tx, "read", edit), self.assertRaises(ValueError):
                    sync([target], packages, skill="charles-mode", remove=remove)
                self.assertEqual((target / key).read_bytes(), b"user edit")
                self.assertEqual((target / INDEX).read_bytes(), original)
                self.assertFalse((target / PENDING).exists())

    def test_undo(self):
        sync(self.roots, self.files)
        index = (self.root / INDEX).read_bytes()

        def fail(root, path):
            if root == self.roots[1]:
                raise OSError

        with self.assertRaises(OSError):
            sync(self.roots, {}, remove=True, inject=fail)
        self.assertEqual(index, (self.root / INDEX).read_bytes())
        self.assertFalse(sync(self.roots, self.files)[0]["changes"])

    def test_uninstall(self):
        sync(self.roots, self.files)
        user = self.root / "charles-test/user"
        user.touch()
        sync(self.roots, {}, remove=True, skill="charles-test")
        self.assertTrue(user.exists())
        self.assertTrue((self.root / "charles-mode/SKILL.md").exists())
        sync(self.roots, {}, remove=True)
        self.assertFalse(sync(self.roots, {}, remove=True)[0]["changes"])
        self.assertTrue(user.exists())

    def test_old(self):
        self.root.mkdir()
        (self.root / "charles-coding").symlink_to(self.home / "missing")
        (self.root / "charles-other").mkdir()
        row = sync(self.roots, self.files)[0]
        self.assertEqual(row["legacy"]["charles-coding"], "auto")
        self.assertTrue((self.root / "charles-coding").is_symlink())
        (self.root / INDEX).write_text("invalid")
        with self.assertRaises(ValueError):
            sync(self.roots, {}, remove=True)

    def test_interruption(self):
        def die(root, path):
            if path == INDEX:
                raise SystemExit

        with self.assertRaises(SystemExit):
            sync(self.roots, self.files, inject=die)
        self.assertTrue((self.root / PENDING).exists())
        sync(self.roots, self.files)
        self.assertFalse((self.root / PENDING).exists())

    def test_conflict(self):
        self.root.mkdir()
        (self.root / "charles-test").symlink_to(self.home)
        with self.assertRaises(ValueError):
            sync(self.roots, self.files)
        self.assertFalse(self.roots[-1].exists())

    def test_same_client(self):
        (self.home / ".codex").rmdir()
        (self.home / ".codex").symlink_to(self.home / ".agents")
        self.assertEqual(len(targets(self.home)), 6)

    def test_concurrent(self):
        def fail(root, path):
            (root / path).write_text("edited")
            raise OSError

        with self.assertRaisesRegex(ValueError, "并发"):
            sync(self.roots, self.files, inject=fail)
        self.assertTrue((self.root / PENDING).exists())
        self.assertEqual((self.root / "charles-mode/SKILL.md").read_text(), "edited")

    def test_real_packages(self):
        source = Path(__file__).resolve().parents[2] / "skills"
        packages = {
            entry.name: {
                path.relative_to(source).as_posix(): (
                    path.read_bytes(),
                    path.stat().st_mode & 0o777,
                )
                for path in entry.rglob("*")
                if path.is_file()
            }
            for entry in source.glob("charles-*")
            if entry.is_dir()
        }
        self.assertEqual(len(packages), 14)
        sync(self.roots, packages, preview=True)
        self.assertFalse(any(root.exists() for root in self.roots))
        sync(self.roots, packages)
        self.assertFalse(any(row["changes"] for row in sync(self.roots, packages)))
        changed = set()
        for name, files in packages.items():
            path = name + "/references/shared/graph/usage.md"
            if path in files:
                data, mode = files[path]
                files[path] = (data + b"\n", mode)
                changed.add(path)
        self.assertEqual(len(changed), 5)
        for row in sync(self.roots, packages):
            self.assertEqual({key for key, _ in row["changes"]}, changed | {INDEX})
            root = Path(row["target"])
            for files in packages.values():
                for key, (data, mode) in files.items():
                    self.assertEqual((root / key).read_bytes(), data)
                    self.assertEqual((root / key).stat().st_mode & 0o777, mode)
            (root / "charles-test/user.md").write_text("keep")
        sync(self.roots, {}, remove=True)
        for root in self.roots:
            self.assertEqual((root / "charles-test/user.md").read_text(), "keep")
            self.assertFalse(list(root.glob("*/SKILL.md")))
