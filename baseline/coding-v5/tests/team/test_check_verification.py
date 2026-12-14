# -*- coding: utf-8 -*-
"""
合并条件校验脚本的测试：在临时仓库里构造各种证据组合，确认放行与拒绝符合预期
创建日期：2026-12-01
修改日期：2026-12-01
"""

import json
import pathlib
import subprocess
import tempfile
import unittest

CHECKER = pathlib.Path(__file__).resolve().parents[2] / "tools" / "team" / "check_verification.py"
NOTES_REF = "refs/notes/charles-coding-verify"


def sh(cwd: pathlib.Path, cmd: str) -> str:
    """
    执行 shell 命令并返回输出
    """
    return subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def evidence(role: str, sha: str, author: str, verifier: str, verdict: str = "pass", ci_exit: int = 0, base_sha: str = "") -> str:
    """
    构造一条证据 JSON
    """
    return json.dumps({
        "schema": 1, "role": role, "verified_sha": sha, "base_sha": base_sha, "verdict": verdict,
        "verifier": {"agent_id": verifier, "model": "opus"}, "author": {"agent_id": author},
        "ci": {"cmd": "true", "exit_code": ci_exit}, "commands": [], "findings": [],
    })


class CheckVerificationTest(unittest.TestCase):
    """
    覆盖 PR 级、子任务级、revert 三类证据
    """

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.temp_dir.name)
        sh(self.repo, "git init -q -b main && git config user.name t && git config user.email t@t && echo a > a.txt && git add -A && git commit -qm init")
        self.base = sh(self.repo, "git rev-parse HEAD")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def note(self, sha: str, body: str) -> None:
        """
        给提交写证据
        """
        subprocess.run(["git", "notes", "--ref", NOTES_REF, "add", "-f", "-m", body, sha], cwd=self.repo, check=True)

    def check(self, head: str) -> subprocess.CompletedProcess:
        """
        运行校验脚本
        """
        return subprocess.run(["python3", str(CHECKER), "--base", self.base, "--head", head], cwd=self.repo, capture_output=True, text=True)

    def integration(self, self_verify: bool = False, direct_commit: bool = False) -> str:
        """
        构造集成分支：两个子任务 merge 提交，返回分支头
        """
        sh(self.repo, "git switch -q -c integ")
        for index in (1, 2):
            sh(self.repo, f"git switch -q -c t{index} integ && echo {index} > t{index}.txt && git add -A && git commit -qm t{index}")
            sha = sh(self.repo, "git rev-parse HEAD")
            verifier = f"coder:{index}" if self_verify and index == 2 else f"verifier:{index}"
            self.note(sha, evidence("task-verifier", sha, f"coder:{index}", verifier))
            sh(self.repo, f"git switch -q integ && git merge -q --no-ff -m 'merge: T{index}' t{index}")
        if direct_commit:
            sh(self.repo, "echo x > x.txt && git add -A && git commit -qm 'fix: 直接提交'")
        head = sh(self.repo, "git rev-parse HEAD")
        self.note(head, evidence("pr-reviewer", head, "coder:1", "pr-reviewer:1"))
        return head

    def test_valid_integration_passes(self) -> None:
        proc = self.check(self.integration())
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("合并条件满足", proc.stdout)

    def test_missing_pr_note_rejected(self) -> None:
        head = self.integration()
        subprocess.run(["git", "notes", "--ref", NOTES_REF, "remove", head], cwd=self.repo, check=True)
        proc = self.check(head)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("缺少 PR 级独立验证证据", proc.stdout)

    def test_self_verification_rejected(self) -> None:
        proc = self.check(self.integration(self_verify=True))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("验证者与作者相同", proc.stdout)

    def test_direct_commit_on_integration_rejected(self) -> None:
        proc = self.check(self.integration(direct_commit=True))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("未经子任务流程的直接提交", proc.stdout)

    def test_stale_evidence_rejected(self) -> None:
        head = self.integration()
        sh(self.repo, "git commit -q --allow-empty -m 'merge: 伪装'")
        new_head = sh(self.repo, "git rev-parse HEAD")
        self.note(new_head, evidence("pr-reviewer", head, "coder:1", "pr-reviewer:1"))
        proc = self.check(new_head)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("与被检查提交不一致", proc.stdout)

    def test_failed_ci_in_evidence_rejected(self) -> None:
        head = self.integration()
        self.note(head, evidence("pr-reviewer", head, "coder:1", "pr-reviewer:1", ci_exit=2))
        proc = self.check(head)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("CI 实跑退出码为 2", proc.stdout)

    def test_task_pr_mode(self) -> None:
        sh(self.repo, "git switch -q -c t1 && echo 1 > t1.txt && git add -A && git commit -qm t1")
        head = sh(self.repo, "git rev-parse HEAD")
        self.note(head, evidence("task-verifier", head, "coder:1", "verifier:1", base_sha=self.base))
        self.assertEqual(self.check(head).returncode, 0)
        self.note(head, evidence("task-verifier", head, "coder:1", "coder:1", base_sha=self.base))
        self.assertEqual(self.check(head).returncode, 1)

    def test_task_note_from_integration_not_accepted_as_pr(self) -> None:
        head = self.integration()
        last_task = sh(self.repo, "git rev-parse t2")
        sh(self.repo, "git switch -q t2 && git merge -q --no-edit integ")
        synced = sh(self.repo, "git rev-parse HEAD")
        self.note(synced, evidence("task-verifier", synced, "coder:2", "verifier:2", base_sha=head))
        proc = self.check(synced)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("不是 main 的分叉点", proc.stdout)
        self.assertNotEqual(last_task, synced)

    def test_revert_must_be_exact_inverse(self) -> None:
        sh(self.repo, "echo b >> a.txt && git commit -qam change")
        target = sh(self.repo, "git rev-parse HEAD")
        self.base = target
        sh(self.repo, "git switch -q -c rv && git revert --no-edit HEAD >/dev/null")
        head = sh(self.repo, "git rev-parse HEAD")
        body = json.loads(evidence("revert-verifier", head, "orchestrator:git-revert", "orchestrator:mechanical"))
        body["reverts"] = target
        self.note(head, json.dumps(body))
        self.assertEqual(self.check(head).returncode, 0)
        sh(self.repo, "echo extra > e.txt && git add -A && git commit -q --amend --no-edit")
        tampered = sh(self.repo, "git rev-parse HEAD")
        body["verified_sha"] = tampered
        self.note(tampered, json.dumps(body))
        proc = self.check(tampered)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("不是", proc.stdout)

    def test_missing_verifier_reported_not_crashed(self) -> None:
        sh(self.repo, "git switch -q -c t1 && echo 1 > t1.txt && git add -A && git commit -qm t1")
        head = sh(self.repo, "git rev-parse HEAD")
        body = json.loads(evidence("task-verifier", head, "coder:1", "verifier:1", base_sha=self.base))
        del body["verifier"]
        self.note(head, json.dumps(body))
        proc = self.check(head)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("缺少验证者身份", proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)

    def test_revert_target_not_executed_as_shell(self) -> None:
        sh(self.repo, "git switch -q -c rv && echo x > x.txt && git add -A && git commit -qm x")
        head = sh(self.repo, "git rev-parse HEAD")
        marker = self.repo / "injected"
        body = json.loads(evidence("revert-verifier", head, "orchestrator:git-revert", "orchestrator:mechanical"))
        body["reverts"] = f"HEAD; touch {marker}"
        self.note(head, json.dumps(body))
        proc = self.check(head)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("不存在", proc.stdout)
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
