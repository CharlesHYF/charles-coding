# -*- coding: utf-8 -*-
"""
老项目接入测试：安装器的测试入口、Makefile 目标、钩子保护、GitHub 合并条件文件，以及引擎识别默认分支
创建日期：2026-12-02
修改日期：2026-12-02
"""

import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "team"))
import engine  # noqa: E402
import support  # noqa: E402

INSTALLER = ROOT / "tools" / "install-check.sh"
TEMPLATE_TEST = ROOT / "templates" / "project-template" / "scripts" / "test.sh"


def sh(cwd: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    """
    执行命令并返回结果，不因失败抛异常
    """
    return subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, check=False)


def legacy_repo(root: pathlib.Path, branch: str = "master") -> pathlib.Path:
    """
    建一个默认分支为 branch 的老项目：只有一个 Python 文件与 requirements.txt，远端 HEAD 指向 branch
    """
    remote = root / "remote.git"
    work = root / "work"
    sh(root, "git", "init", "-q", "--bare", "-b", branch, str(remote))
    work.mkdir()
    sh(work, "git", "init", "-q", "-b", branch)
    (work / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (work / "requirements.txt").write_text("flask\n", encoding="utf-8")
    sh(work, "git", "add", ".")
    sh(work, "git", "commit", "-qm", "init")
    sh(work, "git", "remote", "add", "origin", str(remote))
    sh(work, "git", "push", "-q", "origin", branch)
    sh(work, "git", "remote", "set-head", "origin", "-a")
    return work


class InstallerTest(unittest.TestCase):
    """
    install-check.sh 在老项目上的行为
    """

    def setUp(self) -> None:
        self.sandbox = tempfile.TemporaryDirectory()
        self.work = legacy_repo(pathlib.Path(self.sandbox.name))

    def tearDown(self) -> None:
        self.sandbox.cleanup()

    def install(self, *extra: str) -> subprocess.CompletedProcess:
        """
        对老项目执行安装器
        """
        proc = sh(self.work, "bash", str(INSTALLER), ".", *extra)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return proc

    def test_test_entry_installed_and_not_overwritten(self) -> None:
        self.install()
        self.assertEqual((self.work / "scripts" / "test.sh").read_text(encoding="utf-8"), TEMPLATE_TEST.read_text(encoding="utf-8"))
        (self.work / "scripts" / "test.sh").write_text("echo own\n", encoding="utf-8")
        self.install()
        self.assertEqual((self.work / "scripts" / "test.sh").read_text(encoding="utf-8"), "echo own\n")

    def test_created_makefile_passes_checker_header_rule(self) -> None:
        self.install()
        header = (self.work / "Makefile").read_text(encoding="utf-8").splitlines()[0]
        self.assertNotIn("--", header)
        proc = sh(self.work, "bash", "scripts/check.sh", "--all")
        self.assertNotIn("Makefile 文件头", proc.stdout)

    def test_existing_verify_gets_separate_ci_target(self) -> None:
        (self.work / "Makefile").write_text("verify:\n\techo own\n", encoding="utf-8")
        proc = self.install()
        text = (self.work / "Makefile").read_text(encoding="utf-8")
        self.assertIn("verify:\n\techo own\n", text)
        self.assertIn("\nci: ", text)
        self.assertIn('make ci', proc.stdout)

    def test_hooks_path_set_only_without_existing_manager(self) -> None:
        self.install()
        self.assertEqual(sh(self.work, "git", "config", "core.hooksPath").stdout.strip(), "scripts/hooks")

    def test_existing_hooks_path_kept(self) -> None:
        sh(self.work, "git", "config", "core.hooksPath", ".husky")
        proc = self.install()
        self.assertEqual(sh(self.work, "git", "config", "core.hooksPath").stdout.strip(), ".husky")
        self.assertIn("未改 core.hooksPath", proc.stdout)

    def test_pre_commit_config_kept(self) -> None:
        (self.work / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
        self.install()
        self.assertEqual(sh(self.work, "git", "config", "core.hooksPath").stdout.strip(), "")

    def test_github_files_follow_default_branch(self) -> None:
        self.install("--github")
        workflows = self.work / ".github" / "workflows"
        for name in ("verify.yml", "independent-verification.yml"):
            text = (workflows / name).read_text(encoding="utf-8")
            self.assertIn("      - master\n", text, name)
            self.assertNotIn("      - main\n", text, name)
            self.assertNotIn("origin/main", text, name)
            self.assertNotIn("refs/heads/main", text, name)
        self.assertTrue((self.work / ".github" / "scripts" / "check_verification.py").exists())

    def test_trunk_scope_changed_for_legacy(self) -> None:
        self.install("--github")
        self.assertIn('TRUNK_SCOPE="changed"', (self.work / "scripts" / "hooks" / "pre-push").read_text(encoding="utf-8"))
        self.assertIn("  TRUNK_SCOPE: changed\n", (self.work / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8"))
        template = ROOT / "templates" / "project-template"
        self.assertIn('TRUNK_SCOPE="all"', (template / "scripts" / "hooks" / "pre-push").read_text(encoding="utf-8"))
        self.assertIn("  TRUNK_SCOPE: all\n", (template / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8"))

    def test_pre_push_trunk_args(self) -> None:
        self.install()
        stub = self.work / "scripts" / "check.sh"
        stub.write_text('echo "ARGS=$*" >> check-args.txt\n', encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "HOME": self.sandbox.name}
        remote_sha = "a" * 40
        stdin = f"refs/heads/master {'b' * 40} refs/heads/master {remote_sha}\n"
        subprocess.run(["bash", "scripts/hooks/pre-push"], cwd=self.work, input=stdin, text=True, env=env, check=False, capture_output=True)
        self.assertIn(f"ARGS=--changed {remote_sha}", (self.work / "check-args.txt").read_text(encoding="utf-8"))
        new_branch = f"refs/heads/master {'b' * 40} refs/heads/master {'0' * 40}\n"
        subprocess.run(["bash", "scripts/hooks/pre-push"], cwd=self.work, input=new_branch, text=True, env=env, check=False, capture_output=True)
        self.assertIn("ARGS=--all", (self.work / "check-args.txt").read_text(encoding="utf-8"))

    def test_missing_base_falls_back_to_fork_point(self) -> None:
        self.install()
        sh(self.work, "git", "switch", "-q", "-c", "agents/feature/x-1")
        (self.work / "bad.py").write_text("value = 1\n", encoding="utf-8")
        sh(self.work, "git", "add", "bad.py")
        sh(self.work, "git", "commit", "-qm", "bad")
        proc = sh(self.work, "bash", "scripts/check.sh", "--changed", "3" * 40)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("bad.py", proc.stdout)
        self.assertNotIn("calc.py", proc.stdout)
        self.assertIn("在本地不存在", proc.stderr)

    def test_existing_ci_job_not_replaced(self) -> None:
        workflows = self.work / ".github" / "workflows"
        workflows.mkdir(parents=True)
        (workflows / "build.yml").write_text("on: [pull_request]\njobs:\n  ci:\n    runs-on: ubuntu-latest\n", encoding="utf-8")
        proc = self.install("--github")
        self.assertFalse((workflows / "verify.yml").exists())
        self.assertIn("已有名为 ci 的 job", proc.stdout)


class LegacyTestEntryTest(unittest.TestCase):
    """
    脚手架 test.sh 对 requirements.txt 布局的老 Python 项目
    """

    def test_runs_tests_and_reports_failure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            work = pathlib.Path(raw)
            (work / "requirements.txt").write_text("", encoding="utf-8")
            (work / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
            proc = subprocess.run(["bash", str(TEMPLATE_TEST)], cwd=work, capture_output=True, text=True, check=False)
            self.assertNotEqual(proc.returncode, 0, "没有测试文件时必须失败")
            (work / "tests").mkdir()
            test_file = work / "tests" / "test_calc.py"
            test_file.write_text("import unittest\nfrom calc import add\n\n\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(1, 2), 3)\n", encoding="utf-8")
            proc = subprocess.run(["bash", str(TEMPLATE_TEST)], cwd=work, capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            test_file.write_text(test_file.read_text(encoding="utf-8").replace("3)", "30)"), encoding="utf-8")
            proc = subprocess.run(["bash", str(TEMPLATE_TEST)], cwd=work, capture_output=True, text=True, check=False)
            self.assertNotEqual(proc.returncode, 0, "测试失败时必须失败")


class BaseBranchTest(unittest.TestCase):
    """
    引擎不写死 main：取远端默认分支
    """

    def test_detect_master(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            work = legacy_repo(pathlib.Path(raw))
            self.assertEqual(support.detect_base_branch(work, "origin"), "master")
            run = engine.Run(work, "legacy")
            run.init({"mode": "local"})
            run.load()
            self.assertEqual(run.config["base_branch"], "master")

    def test_explicit_config_wins(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            work = legacy_repo(pathlib.Path(raw))
            run = engine.Run(work, "legacy")
            run.init({"mode": "local", "base_branch": "release"})
            run.load()
            self.assertEqual(run.config["base_branch"], "release")

    def test_probe_dir_not_counted_as_change(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            work = legacy_repo(pathlib.Path(raw))
            support.ensure_excluded(work)
            support.ensure_excluded(work)
            (work / "verify_probe").mkdir()
            (work / "verify_probe" / "test_probe_verify.py").write_text("x = 1\n", encoding="utf-8")
            self.assertEqual(sh(work, "git", "ls-files", "--others", "--exclude-standard").stdout.strip(), "")
            exclude = (work / ".git" / "info" / "exclude").read_text(encoding="utf-8").splitlines()
            self.assertEqual(exclude.count("verify_probe/"), 1)

    def test_fallback_without_remote_head(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            work = legacy_repo(pathlib.Path(raw), branch="main")
            sh(work, "git", "remote", "set-head", "origin", "-d")
            self.assertEqual(support.detect_base_branch(work, "origin"), "main")


if __name__ == "__main__":
    unittest.main()
