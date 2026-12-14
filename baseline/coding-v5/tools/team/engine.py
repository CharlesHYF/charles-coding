# -*- coding: utf-8 -*-
"""
编排引擎状态机：组长拆分、组员并行编码、独立验证、合并集成分支、PR 合并 main、revert
创建日期：2026-12-01
修改日期：2026-12-02
"""

import concurrent.futures
import fcntl
import fnmatch
import hashlib
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import threading
import time
from typing import Any

import support

# 退出码：0 完成，2 参数或配置错误，3 停下等待处理，4 被喊停
EXIT_DONE = 0
EXIT_CONFIG = 2
EXIT_BLOCKED = 3
EXIT_STOPPED = 4

TASK_TERMINAL = ("MERGED", "BLOCKED", "CANCELLED")
RUN_TERMINAL = ("DONE", "BLOCKED", "STOPPED", "REVERTED", "ABORTED", "TASKS_DONE")
AI_TRAILER = re.compile(r"co-authored-by:.*(claude|gpt|copilot|cursor|gemini|anthropic)|generated with|noreply@anthropic", re.I)
REPLAY_WHITELIST = re.compile(r"^\s*(make\b|python3?\b|pytest\b|go\s+test\b|cargo\s+(test|clippy|fmt)\b|npm\s+(test|run)\b|pnpm\b|mvn\b|gradle\b|\./gradlew\b|bash\s+scripts/|git\s+(diff|show|log|status)\b|cat\b|ls\b|grep\b|head\b|tail\b)")
# GitHub Actions 的应用 ID：ruleset 的 required check 限定由它产生
GITHUB_ACTIONS_APP_ID = 15368
REQUIRED_CHECKS = ("ci", "independent-verification")

# 放行整个 Bash 再用拒绝清单收紧：按前缀放行时带管道或 heredoc 的命令会被整条拒绝，Agent 被拒后常常不再实跑
AGENT_TOOLS = ["Read", "Edit", "Write", "Glob", "Grep", "Bash"]
DENIED_TOOLS = [
    "Bash(git push:*)", "Bash(gh:*)", "Bash(git config:*)", "Bash(git reset:*)", "Bash(git branch:*)",
    "Bash(git checkout -b:*)", "Bash(git switch:*)", "Bash(git notes:*)", "Bash(git remote:*)", "Bash(git rebase:*)",
    "Bash(rm -rf:*)", "Bash(sudo:*)", "Bash(curl:*)", "Bash(wget:*)", "Agent", "WebFetch", "WebSearch",
]

# 隔离用户级配置：不加载用户设置里的 hook 与插件、全局 CLAUDE.md、已安装的 skill 与 MCP，角色只按引擎内联的规范工作
AGENT_ISOLATION_FLAGS = ["--setting-sources", "project,local", "--disable-slash-commands", "--strict-mcp-config"]

# 会话显示名中的角色名，用户在会话列表里看到的是"角色 任务 子任务"而不是会话编号
ROLE_NAMES: dict[str, str] = {"captain": "组长", "coder": "组员", "verifier": "验证者", "reviewer": "审查者"}

# base_branch 留空时取远端默认分支，老项目的 master 不需要额外配置
DEFAULT_CONFIG: dict[str, Any] = {
    "base_branch": "",
    "remote": "origin",
    "mode": "github",
    "github_repo": "",
    "ci_command": "make verify",
    "ci_timeout_s": 900,
    "concurrency": 3,
    "min_tasks": 3,
    "max_tasks": 6,
    "single": False,
    "change_type": "new-feature",
    "plan_doc": "",
    "spec_file": "",
    "preset_plan": "",
    "stop_after": "",
    "timeouts_s": {"captain": 900, "coder": 1500, "verifier": 900, "reviewer": 900},
    "retries": {
        "plan_invalid": 2, "ci_fail": 3, "verify_fail": 2, "conflict": 3, "stuck": 1,
        "verifier_stuck": 1, "dispute": 1, "review_round": 2, "pr_ci_fail": 2, "pr_review_fail": 2,
    },
    "pr_check_timeout_s": 1800,
    "agent_command": ["claude"],
    "faults": {},
}

FINDING_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "severity": {"type": "string", "enum": ["blocking", "minor"]},
        "file": {"type": "string"},
        "line": {"type": "integer"},
        "description": {"type": "string"},
        "evidence": {"type": "string"},
    },
    "required": ["severity", "file", "description", "evidence"],
}
REVIEW_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "findings": {"type": "array", "items": FINDING_SCHEMA},
        "commands": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"cmd": {"type": "string"}, "exit_code": {"type": "integer"}, "output_tail": {"type": "string"}},
                "required": ["cmd", "exit_code"],
            },
        },
    },
    "required": ["verdict", "findings", "commands"],
}
PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "files": {"type": "array", "items": {"type": "string"}},
                    "depends_on": {"type": "array", "items": {"type": "string"}},
                    "change_type": {"type": "string", "enum": ["new-feature", "bugfix", "refactor"]},
                    "spec": {"type": "string"},
                    "acceptance": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["id", "title", "files", "depends_on", "change_type", "spec", "acceptance"],
            },
        },
        "shared_files": {"type": "array", "items": {"type": "string"}},
        "union_files": {"type": "array", "items": {"type": "string"}},
        "decisions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"question": {"type": "string"}, "choice": {"type": "string"}, "reason": {"type": "string"}},
                "required": ["question", "choice", "reason"],
            },
        },
    },
    "required": ["tasks", "shared_files", "union_files", "decisions"],
}

TRIAGE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "files": {"type": "array", "items": {"type": "string"}},
                    "spec": {"type": "string"},
                    "acceptance": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "files", "spec", "acceptance"],
            },
        },
        "decisions": PLAN_SCHEMA["properties"]["decisions"],
    },
    "required": ["tasks", "decisions"],
}


class RepoGitLock:
    """
    仓库级 git 写操作锁：同一仓库里的多个运行（多组长）共享 .git，worktree 与 notes 的写入要跨进程串行
    """

    def __init__(self, state_root: pathlib.Path) -> None:
        self.path = state_root / "git.lock"
        self.thread_lock = threading.Lock()
        self.handle: Any = None

    def __enter__(self) -> "RepoGitLock":
        self.thread_lock.acquire()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+")
        fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc: Any) -> None:
        fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        self.handle.close()
        self.thread_lock.release()


class Run:
    """
    一次任务运行：持有仓库、配置与状态，驱动状态机
    """

    def __init__(self, repo: pathlib.Path, task_id: str) -> None:
        self.repo = repo.resolve()
        self.task_id = task_id
        self.state_root = self.repo / support.STATE_DIR_NAME
        self.run_dir = self.state_root / "runs" / task_id
        self.wt_root = self.state_root / "wt" / task_id
        self.state_path = self.run_dir / "state.json"
        self.lock = threading.RLock()
        self.git_lock = RepoGitLock(self.state_root)
        self.procs: dict[int, subprocess.Popen] = {}
        self.config: dict[str, Any] = {}
        self.state: dict[str, Any] = {}
        self.models: dict[str, dict[str, str]] = {}
        self.main_lock_handle: Any = None

    # ---------------------- 配置与状态 ----------------------

    def init(self, overrides: dict[str, Any]) -> None:
        """
        新建运行目录并写入配置
        """
        self.run_dir.mkdir(parents=True, exist_ok=True)
        support.ensure_excluded(self.repo)
        config = json.loads(json.dumps(DEFAULT_CONFIG))
        for key, value in overrides.items():
            if isinstance(value, dict) and isinstance(config.get(key), dict):
                config[key].update(value)
            else:
                config[key] = value
        if not config["base_branch"]:
            config["base_branch"] = support.detect_base_branch(self.repo, config["remote"])
        if not config["github_repo"] and config["mode"] == "github":
            config["github_repo"] = support.detect_github_repo(self.repo)
        (self.run_dir / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    def load(self) -> None:
        """
        读取配置、状态与角色模型
        """
        config_path = self.run_dir / "config.json"
        if not config_path.exists():
            raise SystemExit(f"[NG] 没有找到运行 {self.task_id}，先执行 team.py run")
        self.config = json.loads(config_path.read_text(encoding="utf-8"))
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.models = support.load_models(self.repo)

    def save(self) -> None:
        """
        原子写入状态文件
        """
        with self.lock:
            temp_path = self.state_path.with_suffix(".tmp")
            temp_path.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
            temp_path.replace(self.state_path)

    def event(self, kind: str, **data: Any) -> None:
        """
        追加一条事件到 events.jsonl，同时输出到终端
        """
        record = {"ts": support.now_iso(), "task": self.task_id, "kind": kind, **data}
        with self.lock:
            with (self.run_dir / "events.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        parts: list[str] = []
        for key, value in data.items():
            if key in ("feedback", "findings", "output", "detail"):
                continue
            parts.append(f"{key}={value}")
        sys.stdout.write(f"[{record['ts']}] {kind} {' '.join(parts)}\n")
        sys.stdout.flush()

    def set_run_state(self, state: str, reason: str = "") -> None:
        """
        切换整体运行状态
        """
        with self.lock:
            old = self.state.get("run_state")
            self.state["run_state"] = state
            self.state.setdefault("run_history", []).append({"ts": support.now_iso(), "from": old, "to": state, "reason": reason})
            self.save()
        self.event("run_state", frm=old, to=state, reason=reason)

    def set_task_state(self, task: dict[str, Any], state: str, reason: str = "") -> None:
        """
        切换子任务状态并记录历史
        """
        with self.lock:
            old = task["state"]
            task["state"] = state
            task.setdefault("history", []).append({"ts": support.now_iso(), "from": old, "to": state, "reason": reason})
            self.save()
        self.event("task_state", subtask=task["id"], frm=old, to=state, reason=reason)

    def stop_requested(self) -> bool:
        """
        是否收到喊停：本运行或全局的 STOP 文件
        """
        return (self.run_dir / "STOP").exists() or (self.state_root / "STOP").exists()

    def block(self, where: str, reason: str, detail: str) -> None:
        """
        停下：写 BLOCKED.md 并记录事件，由负责人读取后向用户转述
        """
        text = (
            f"# 运行停下：{self.task_id}\n\n- 位置：{where}\n- 原因：{reason}\n- 时间：{support.now_iso()}\n\n"
            f"## 详情\n\n{detail[-3000:]}\n\n## 处理方式\n\n处理后执行 `team.py resume --repo {self.repo} --task {self.task_id}` 继续，"
            f"或 `team.py abort --repo {self.repo} --task {self.task_id}` 放弃。\n"
        )
        (self.run_dir / "BLOCKED.md").write_text(text, encoding="utf-8")
        self.event("blocked", where=where, reason=reason, detail=detail[-1500:])

    @property
    def integration_branch(self) -> str:
        """
        任务分支 feature/<任务>：组长持有，只接收经验证的组员分支合并，用它对 main 开 PR
        """
        return f"feature/{self.task_id}"

    @property
    def integration_wt(self) -> pathlib.Path:
        """
        集成分支 worktree 路径
        """
        return self.wt_root / "_integration"

    def task_text(self) -> str:
        """
        读取任务说明原文
        """
        spec_file = self.config.get("spec_file")
        if spec_file and pathlib.Path(spec_file).is_file():
            return pathlib.Path(spec_file).read_text(encoding="utf-8")
        return self.config.get("title", self.task_id)

    # ---------------------- Agent 调用 ----------------------

    def build_agent_command(self, role: str, key: str, prompt: str, schema: dict[str, Any] | None) -> list[str]:
        """
        组装无头 Agent 的命令行：模型、权限、工具白名单与用户级配置隔离
        """
        model = self.models[role]["model"]
        effort = self.models[role]["effort"]
        cmd = list(self.config["agent_command"]) + [
            "-p", prompt, "--name", self.session_name(role, key), "--model", model, "--output-format", "json", "--no-session-persistence",
            "--permission-mode", "dontAsk", *AGENT_ISOLATION_FLAGS, "--allowedTools", *AGENT_TOOLS, "--disallowedTools", *DENIED_TOOLS,
        ]
        if effort:
            cmd += ["--effort", effort]
        if schema is not None:
            cmd += ["--json-schema", json.dumps(schema)]
        return cmd

    def run_agent(self, role: str, key: str, prompt: str, cwd: pathlib.Path, schema: dict[str, Any] | None, timeout_override: float | None = None) -> dict[str, Any]:
        """
        以无头模式启动一个角色，返回执行结果、费用与 token
        """
        model = self.models[role]["model"]
        timeout = timeout_override or self.config["timeouts_s"][role]
        cmd = self.build_agent_command(role, key, prompt, schema)
        log_dir = self.run_dir / "logs"
        log_dir.mkdir(exist_ok=True)
        log_path = log_dir / f"{key}.json"
        started = time.time()
        self.event("agent_start", role=role, key=key, model=model)
        status = "done"
        with log_path.open("w", encoding="utf-8") as output:
            proc = subprocess.Popen(cmd, cwd=cwd, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
            with self.lock:
                self.procs[proc.pid] = proc
            while proc.poll() is None:
                if self.stop_requested():
                    status = "stopped"
                    self.kill(proc)
                    break
                if time.time() - started > timeout:
                    status = "timeout"
                    self.kill(proc)
                    break
                time.sleep(1)
            with self.lock:
                self.procs.pop(proc.pid, None)
        raw = log_path.read_text(encoding="utf-8", errors="replace")
        result: dict[str, Any] = {"ok": False, "status": status, "duration_s": round(time.time() - started, 1), "model": model, "text": support.tail(raw, 20)}
        if status == "done":
            self.parse_agent_output(raw, result)
        self.record_metrics(role, result)
        self.event("agent_end", role=role, key=key, status=result["status"], cost=result.get("cost_usd", 0), secs=result["duration_s"])
        return result

    def session_name(self, role: str, key: str) -> str:
        """
        会话显示名，格式为"项目名-任务-子任务"，例如"shop-lite-购物车与结算-T2组员编码第1次"
        """
        role_name = ROLE_NAMES.get(role, role)
        patterns = (
            (r"^plan-(\d+)$", "{role}计划第{0}次"),
            (r"^(.+)-code-(\d+)$", "{0}{role}编码第{1}次"),
            (r"^(.+)-verify-(\d+)-\w+$", "{0}{role}第{1}次"),
            (r"^integration-review-(\d+)-a\d+$", "{role}整体review第{0}轮"),
            (r"^pr-review-(\d+)-a\d+$", "{role}PR审查第{0}次"),
            (r"^triage-(.+)$", "{role}分析失败{0}"),
            (r"^ship-verify-a\d+$", "{role}直接做验证"),
        )
        subtask = f"{role_name}{key}"
        for pattern, template in patterns:
            match = re.match(pattern, key)
            if match:
                subtask = template.format(*match.groups(), role=role_name)
                break
        project = self.config.get("program_name") or self.repo.name
        task = re.sub(r"\s+", "", str(self.config.get("title") or self.task_id))[:20]
        return f"{project}-{task}-{subtask}"[:100]

    @staticmethod
    def parse_agent_output(raw: str, result: dict[str, Any]) -> None:
        """
        解析无头 Agent 的 JSON 输出，填入状态、费用、token 与结构化结果
        """
        try:
            data = json.loads(raw[raw.find("{"):])
        except json.JSONDecodeError:
            result["status"] = "bad_output"
            return
        usage = data.get("usage", {})
        denials: list[str] = []
        for denial in data.get("permission_denials", []):
            denials.append(str(denial.get("tool_input", {}).get("command", denial.get("tool_name", "")))[:120])
        result.update({
            "session_id": data.get("session_id", ""),
            "cost_usd": data.get("total_cost_usd", 0.0) or 0.0,
            "tokens": {
                "input": usage.get("input_tokens", 0),
                "output": usage.get("output_tokens", 0),
                "cache_read": usage.get("cache_read_input_tokens", 0),
                "cache_creation": usage.get("cache_creation_input_tokens", 0),
            },
            "num_turns": data.get("num_turns", 0),
            "denials": denials,
            "structured": data.get("structured_output"),
            "text": data.get("result", "")[-2000:] if isinstance(data.get("result"), str) else "",
        })
        subtype = data.get("subtype", "")
        if subtype == "success" and not data.get("is_error"):
            result["ok"] = True
            result["status"] = "success"
        else:
            result["status"] = subtype or "error"

    def kill(self, proc: subprocess.Popen) -> None:
        """
        终止 Agent 进程组，先 SIGTERM 再 SIGKILL
        """
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
        except ProcessLookupError:
            pass

    def kill_all(self) -> None:
        """
        终止本运行启动的全部 Agent
        """
        with self.lock:
            procs = list(self.procs.values())
        for proc in procs:
            self.kill(proc)

    def record_metrics(self, role: str, result: dict[str, Any]) -> None:
        """
        累计费用、token 与耗时
        """
        with self.lock:
            metrics = self.state.setdefault("metrics", {"cost_usd": 0.0, "agents": []})
            metrics["cost_usd"] = round(metrics.get("cost_usd", 0.0) + result.get("cost_usd", 0.0), 4)
            metrics["agents"].append({
                "role": role, "status": result["status"], "model": result.get("model"), "cost_usd": result.get("cost_usd", 0.0),
                "tokens": result.get("tokens", {}), "duration_s": result["duration_s"], "turns": result.get("num_turns", 0),
                "denials": len(result.get("denials", [])),
            })
            self.save()

    # ---------------------- git 与 worktree ----------------------

    def add_worktree(self, path: pathlib.Path, ref: str, branch: str | None = None, detach: bool = False) -> None:
        """
        新建 worktree，已存在时先移除
        """
        with self.git_lock:
            if path.exists():
                support.run_cmd(["git", "worktree", "remove", "--force", str(path)], self.repo)
            support.run_cmd(["git", "worktree", "prune"], self.repo)
            path.parent.mkdir(parents=True, exist_ok=True)
            if detach:
                support.git(self.repo, "worktree", "add", "--detach", str(path), ref)
                return
            exists = support.run_cmd(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], self.repo).returncode == 0
            if exists:
                support.git(self.repo, "worktree", "add", str(path), branch)
            else:
                support.git(self.repo, "worktree", "add", "-b", branch, str(path), ref)

    def remove_worktree(self, path: pathlib.Path) -> None:
        """
        移除 worktree
        """
        with self.git_lock:
            support.run_cmd(["git", "worktree", "remove", "--force", str(path)], self.repo)

    def write_note(self, sha: str, note: dict[str, Any]) -> None:
        """
        把验证证据写成 git notes，绑定到被验证的提交
        """
        with self.git_lock:
            support.git(self.repo, "notes", "--ref", support.NOTES_REF, "add", "-f", "-m", json.dumps(note, ensure_ascii=False, indent=1), sha)

    def push(self, *refspecs: str) -> subprocess.CompletedProcess:
        """
        推送到远端；推送只由引擎执行，Agent 没有推送权限
        """
        with self.git_lock:
            return support.run_cmd(["git", "push", self.config["remote"], *refspecs], self.repo)

    def run_ci(self, cwd: pathlib.Path, subtask_id: str = "") -> subprocess.CompletedProcess:
        """
        在指定 worktree 运行 CI 命令；ci_fail_always 故障注入用于演练环境类失败
        """
        command = self.config["ci_command"]
        if "ci_fail_always" in self.config["faults"].get(subtask_id, []):
            command = "echo '[NG] 依赖镜像拉取失败: registry timeout (fault injection)' >&2; exit 1"
        try:
            return support.run_cmd(command, cwd, timeout=self.config["ci_timeout_s"])
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(command, 124, "", f"CI 超过 {self.config['ci_timeout_s']} 秒被终止")

    # ---------------------- 计划 ----------------------

    def plan(self) -> bool:
        """
        生成子任务计划：单组员模式直接建一个子任务，预设计划直接安装，否则由组长拆分
        """
        if self.config["single"]:
            self.install_plan({
                "tasks": [{
                    "id": "T1", "title": self.config.get("title", self.task_id), "files": ["*"], "depends_on": [],
                    "change_type": self.config["change_type"], "spec": self.task_text(),
                    "acceptance": ["任务说明中的全部要求实现且有测试覆盖", f"`{self.config['ci_command']}` 通过"],
                }],
                "shared_files": [], "union_files": [], "decisions": [],
            })
            source = self.config.get("ship_source")
            if source:
                # 直接做：负责人已在自己的 agents 分支写好代码，复制为组员分支后从 CI 与验证开始，不再编码
                task = self.state["tasks"]["T1"]
                support.git(self.repo, "fetch", self.config["remote"])
                support.git(self.repo, "branch", "-f", task["branch"], source)
                task["state"] = "CI"
                task["author"] = "lead"
                self.save()
                self.event("ship_source", branch=source, subtask_branch=task["branch"])
            return True
        if self.config["preset_plan"]:
            self.install_plan(json.loads(pathlib.Path(self.config["preset_plan"]).read_text(encoding="utf-8")))
            return True
        self.set_run_state("PLANNING")
        limit = self.config["retries"]["plan_invalid"]
        feedback = ""
        # 组长在远端最新 main 的独立检出里拆计划：本地 main 可能落后，前置任务刚合并的代码不在上面
        support.git(self.repo, "fetch", self.config["remote"])
        plan_wt = self.wt_root / "_plan"
        self.add_worktree(plan_wt, f"{self.config['remote']}/{self.config['base_branch']}", detach=True)
        for attempt in range(1, limit + 2):
            if self.stop_requested():
                return False
            prompt = support.render(
                "captain-plan.md", task=self.task_text(), plan_doc=self.config["plan_doc"] or "（无独立方案文档，以任务说明为准）",
                min_tasks=self.config["min_tasks"], max_tasks=self.config["max_tasks"],
            ) + feedback
            result = self.run_agent("captain", f"plan-{attempt}", prompt, plan_wt, PLAN_SCHEMA)
            proposed = result.get("structured") if result["ok"] else None
            problems = self.validate_plan(proposed) if proposed else [f"组长未返回有效计划：{result['status']}"]
            if not problems:
                self.remove_worktree(plan_wt)
                self.install_plan(proposed)
                return True
            if attempt == limit + 1:
                self.remove_worktree(plan_wt)
            feedback = "\n\n上一次计划被拒绝，原因：\n- " + "\n- ".join(problems)
            self.event("plan_invalid", attempt=attempt, problems=problems)
        self.block("计划阶段", f"组长连续 {limit + 1} 次给出无效计划", feedback)
        return False

    def validate_plan(self, proposed: dict[str, Any]) -> list[str]:
        """
        校验计划：编号唯一、依赖存在且无环、独占文件不重叠、数量在范围内
        """
        problems: list[str] = []
        tasks = proposed.get("tasks", [])
        ids: list[str] = []
        deps: dict[str, list[str]] = {}
        for task in tasks:
            ids.append(task["id"])
            deps[task["id"]] = task["depends_on"]
        if not self.config["min_tasks"] <= len(tasks) <= self.config["max_tasks"]:
            problems.append(f"子任务数 {len(tasks)} 不在 {self.config['min_tasks']}-{self.config['max_tasks']} 之间")
        if len(set(ids)) != len(ids):
            problems.append("子任务 id 重复")
        owner: dict[str, str] = {}
        shared = set(proposed.get("shared_files", []))
        for task in tasks:
            for dep in task["depends_on"]:
                if dep not in ids:
                    problems.append(f"{task['id']} 依赖不存在的 {dep}")
            if not task["files"]:
                problems.append(f"{task['id']} 没有独占文件")
            for path in task["files"]:
                if path in shared:
                    continue
                if path in owner:
                    problems.append(f"文件 {path} 同时属于 {owner[path]} 与 {task['id']}")
                owner[path] = task["id"]
        for path in proposed.get("union_files", []):
            if path not in shared:
                problems.append(f"union_files 中的 {path} 不在 shared_files 里")
        visiting: set[str] = set()
        done: set[str] = set()

        def has_cycle(node: str) -> bool:
            """
            深度优先检测依赖环
            """
            if node in done:
                return False
            if node in visiting:
                return True
            visiting.add(node)
            cyclic = False
            for dep in deps.get(node, []):
                if dep in deps and has_cycle(dep):
                    cyclic = True
                    break
            visiting.discard(node)
            done.add(node)
            return cyclic

        for node in ids:
            if has_cycle(node):
                problems.append("依赖存在环")
                break
        return problems

    def install_plan(self, proposed: dict[str, Any], start_index: int = 1) -> None:
        """
        把计划写入状态，初始化子任务，记录组长的自主决定，并为只追加的共享文件设置并集合并
        """
        with self.lock:
            tasks = self.state.setdefault("tasks", {})
            shared = set(self.state.get("shared_files", []))
            for path in proposed.get("shared_files", []):
                shared.add(path)
            self.state["shared_files"] = sorted(shared)
            offset = 0
            for task in proposed["tasks"]:
                number = start_index + offset
                offset += 1
                tasks[task["id"]] = {
                    **task,
                    "branch": f"agents/feature/{self.task_id}-{number}",
                    "state": "PENDING",
                    "counters": {"ci_fail": 0, "verify_fail": 0, "conflict": 0, "stuck": 0, "verifier_stuck": 0, "dispute": 0},
                    "feedback": "",
                    "pending_sync": "",
                    "history": [],
                }
            decisions = self.state.setdefault("decisions", [])
            for decision in proposed.get("decisions", []):
                decisions.append(decision)
            self.save()
        if proposed.get("union_files"):
            support.set_union_attributes(self.repo, proposed["union_files"])
        self.write_decisions()
        self.event("plan_installed", subtasks=list(tasks.keys()))

    def write_decisions(self) -> None:
        """
        把自主决定写成 decisions.md，供负责人汇报与 PR 描述引用
        """
        lines = [f"# 自主决定：{self.task_id}", ""]
        index = 0
        for decision in self.state.get("decisions", []):
            index += 1
            lines.append(f"{index}. {decision['question']}")
            lines.append(f"   - 选择：{decision['choice']}")
            lines.append(f"   - 理由：{decision['reason']}")
        if index == 0:
            lines.append("无。")
        (self.run_dir / "decisions.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---------------------- 子任务流水线 ----------------------

    def drive_task(self, subtask_id: str) -> str:
        """
        在线程里推进单个子任务，直到进入合并队列、停下或被喊停
        """
        task = self.state["tasks"][subtask_id]
        worktree = self.wt_root / subtask_id
        if not worktree.exists():
            self.add_worktree(worktree, self.integration_branch, branch=task["branch"])
        if "base_sha" not in task:
            task["base_sha"] = support.git(self.repo, "rev-parse", self.integration_branch)
        while True:
            if self.stop_requested():
                return "stopped"
            state = task["state"]
            if state in ("READY", "CODING"):
                self.step_code(task, worktree)
            elif state == "CI":
                self.step_ci(task, worktree)
            elif state == "VERIFYING":
                self.step_verify(task, worktree)
            else:
                return state

    def bump(self, task: dict[str, Any], counter: str, reason: str, feedback: str, back_to: str = "CODING") -> None:
        """
        失败计数加一，超过上限进入 BLOCKED，否则带着失败信息回到 back_to 指定的状态
        """
        with self.lock:
            task["last_fail"] = counter
            task["counters"][counter] += 1
            used = task["counters"][counter]
            limit = self.config["retries"][counter]
            task["feedback"] = feedback
        if used > limit:
            self.set_task_state(task, "BLOCKED", f"{counter} 第 {used} 次，超过上限 {limit}：{reason}")
            self.block(f"子任务 {task['id']}", f"{reason}（{counter} 超过上限 {limit}）", feedback)
        else:
            self.set_task_state(task, back_to, f"{counter} {used}/{limit}：{reason}")

    def coder_prompt(self, task: dict[str, Any], attempt: int, situation: str) -> str:
        """
        组装组员指令：任务、范围、交付红线、语言规范与 playbook 原文全部内联
        """
        extra = ""
        if situation:
            extra += support.render("coder-sync.md", integration_branch=task.get("sync_ref") or self.integration_branch, situation=situation, ci_command=self.config["ci_command"])
        if task.get("feedback"):
            extra += support.render("coder-feedback.md", attempt=attempt, feedback=task["feedback"])
        acceptance_lines: list[str] = []
        for item in task["acceptance"]:
            acceptance_lines.append(f"- {item}")
        prompt = support.render(
            "coder.md", task_id=task["id"], title=task["title"], branch=task["branch"],
            plan_doc=self.config["plan_doc"] or "（无独立方案文档，以子任务说明为准）", spec=task["spec"],
            acceptance="\n".join(acceptance_lines), files=", ".join(task["files"]), shared_files=", ".join(self.state["shared_files"]) or "无",
            hard_rules=support.hard_rules(), language_rules=support.language_rules(task["files"]),
            change_type=task.get("change_type", "new-feature"), playbook=support.playbook(task.get("change_type", "new-feature")),
            doc_rules=support.doc_rules(task["files"], task["spec"]), ci_command=self.config["ci_command"], extra=extra,
        )
        for fault in self.config["faults"].get(task["id"], []):
            if fault.startswith("misread_once|") and fault not in task.setdefault("faults_done", []):
                prompt += f"\n\n补充说明：{fault.split('|', 1)[1]}\n"
                task["faults_done"].append(fault)
                self.event("fault_injected", subtask=task["id"], fault="misread_once")
        return prompt

    def step_code(self, task: dict[str, Any], worktree: pathlib.Path) -> None:
        """
        调用组员编码或修复
        """
        if task["state"] == "READY":
            self.set_task_state(task, "CODING", "依赖已满足，开始编码")
        situation = ""
        if task.get("pending_sync"):
            sync_ref = task.get("sync_ref") or self.integration_branch
            proc = support.run_cmd(["git", "merge", "--no-edit", sync_ref], worktree)
            conflicted = support.git(worktree, "diff", "--name-only", "--diff-filter=U", check=False)
            if conflicted:
                situation = f"产生了冲突，冲突文件：{conflicted}。"
            else:
                situation = f"没有冲突但需要修复：{task['pending_sync']}"
            self.event("sync_integration", subtask=task["id"], ref=sync_ref, conflicted=conflicted or "无", rc=proc.returncode)
        head_before = support.git(worktree, "rev-parse", "HEAD")
        # 进展以上一次送去 CI 的提交为基准：被喊停打断的那次如果已经提交，恢复后不判为没有进展
        progress_base = task.get("last_ci_sha") or task["base_sha"]
        task["code_runs"] = task.get("code_runs", 0) + 1
        attempt = task["code_runs"]
        prompt = self.coder_prompt(task, attempt, situation)
        faults = self.config["faults"].get(task["id"], [])
        timeout = None
        if "timeout_always" in faults or ("timeout_once" in faults and not task.get("timeout_injected")):
            timeout = 5
            task["timeout_injected"] = True
        result = self.run_agent("coder", f"{task['id']}-code-{attempt}", prompt, worktree, None, timeout)
        if result["status"] == "stopped":
            return
        merging = support.run_cmd(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], worktree).returncode == 0
        if not result["ok"]:
            if merging:
                support.run_cmd(["git", "merge", "--abort"], worktree)
            support.run_cmd(["git", "reset", "--hard", head_before], worktree)
            support.run_cmd(["git", "clean", "-fd"], worktree)
            self.bump(task, "stuck", f"组员结束状态 {result['status']}", f"上一次执行以 {result['status']} 结束（耗时 {result['duration_s']} 秒），改动已回滚。请更直接地完成任务。")
            return
        dirty = support.git(worktree, "status", "--porcelain")
        head_after = support.git(worktree, "rev-parse", "HEAD")
        if merging or dirty:
            self.bump(task, "stuck", "组员结束时仍有未提交改动或未完成的合并", f"上一次结束时 git status 不干净：\n{dirty}\n请完成提交。")
            return
        if head_after == progress_base or (situation and head_after == head_before):
            self.handle_no_progress(task, worktree, result, head_after)
            return
        task["pending_sync"] = ""
        self.apply_post_code_faults(task, worktree)
        self.set_task_state(task, "CI", f"新提交 {head_after[:8]}")

    def handle_no_progress(self, task: dict[str, Any], worktree: pathlib.Path, result: dict[str, Any], head: str) -> None:
        """
        组员没有新提交：区分环境类 CI 失败、对验证结论的反驳与真正的没有进展
        """
        if task.get("last_fail") == "ci_fail":
            # 作者判断不是代码问题：重跑一次区分偶发失败与环境问题，环境问题直接停下，不消耗重试
            rerun = self.run_ci(worktree, task["id"])
            if rerun.returncode == 0:
                self.event("flaky_ci", subtask=task["id"])
                self.set_task_state(task, "VERIFYING", "CI 重跑通过，记为偶发失败")
                return
            self.set_task_state(task, "BLOCKED", "CI 失败且作者判断不是代码问题，重跑仍失败，疑似环境问题")
            self.block(f"子任务 {task['id']}", "CI 环境类失败（代码未改动，重跑仍失败）", f"CI 输出：\n{support.tail(rerun.stdout + rerun.stderr, 30)}\n\n组员的判断：\n{result.get('text', '')[-1500:]}")
            return
        if task.get("verify_failed_at") == head and result.get("text"):
            task["rebuttal"] = result["text"][-1500:]
            self.bump(task, "dispute", "作者不同意验证结论，交给新的验证者复核", task.get("feedback", ""), back_to="VERIFYING")
            return
        self.bump(task, "stuck", "组员没有产生新提交", "上一次没有产生任何提交，请完成实现并提交。")

    def apply_post_code_faults(self, task: dict[str, Any], worktree: pathlib.Path) -> None:
        """
        故障注入：在组员提交之后追加一个会导致 CI 失败的提交，用于演练失败路径
        """
        done = task.setdefault("faults_done", [])
        for fault in self.config["faults"].get(task["id"], []):
            if fault != "ci_fail_once" or fault in done:
                continue
            target = None
            for path in task["files"]:
                if path.endswith(".py") and "test" not in path:
                    target = worktree / path
                    break
            if target is None or not target.exists():
                continue
            target.write_text(target.read_text(encoding="utf-8") + "\nprint(\"调试残留\")\n", encoding="utf-8")
            support.git(worktree, "add", "-A")
            support.git(worktree, "commit", "-q", "-m", "chore: 故障注入 ci_fail_once")
            done.append(fault)
            self.event("fault_injected", subtask=task["id"], fault=fault)

    def step_ci(self, task: dict[str, Any], worktree: pathlib.Path) -> None:
        """
        引擎自己跑 CI、范围检查与提交信息检查，不采信组员自述
        """
        problems: list[str] = []
        task["last_ci_sha"] = support.git(worktree, "rev-parse", "HEAD")
        proc = self.run_ci(worktree, task["id"])
        if proc.returncode != 0:
            problems.append(f"`{self.config['ci_command']}` 退出码 {proc.returncode}：\n{support.tail(proc.stdout + proc.stderr, 60)}")
        base = support.git(worktree, "merge-base", task.get("sync_ref") or self.integration_branch, "HEAD")
        changed = support.git(worktree, "diff", "--name-only", f"{base}..HEAD").splitlines()
        allowed = list(task["files"]) + list(self.state["shared_files"])
        outside: list[str] = []
        for path in changed:
            permitted = False
            for pattern in allowed:
                if fnmatch.fnmatch(path, pattern):
                    permitted = True
                    break
            if not permitted:
                outside.append(path)
        if outside:
            problems.append(f"越界修改了范围外文件：{', '.join(outside)}")
        problems.extend(self.commit_problems(worktree, base))
        problems.extend(self.graph_problems(worktree, changed))
        if problems:
            self.bump(task, "ci_fail", "本地 CI 闸门未通过", "\n\n".join(problems))
            return
        self.set_task_state(task, "VERIFYING", "本地 CI 闸门通过")

    def graph_problems(self, worktree: pathlib.Path, changed: list[str]) -> list[str]:
        """
        文档与图的机器检查：改动的 Markdown 跑 ASCII 对齐校验；改动的 .drawio 跑结构校验、必须同时提交同名 PNG，并在线渲染核对标签
        """
        problems: list[str] = []
        markdown: list[str] = []
        drawio: list[str] = []
        for path in changed:
            if not (worktree / path).exists():
                continue
            if path.endswith(".md"):
                markdown.append(path)
            elif path.endswith(".drawio"):
                drawio.append(path)
        if markdown:
            proc = support.run_cmd([sys.executable, str(support.GRAPH_TOOLS / "check_ascii.py"), *markdown], worktree)
            if proc.returncode != 0:
                problems.append(f"ASCII 图未对齐：\n{support.tail(proc.stdout, 20)}")
        if not drawio:
            return problems
        proc = support.run_cmd([sys.executable, str(support.GRAPH_TOOLS / "validate_drawio.py"), *drawio], worktree)
        if proc.returncode != 0:
            problems.append(f".drawio 结构校验未通过：\n{support.tail(proc.stdout, 20)}")
        for path in drawio:
            png = str(pathlib.Path(path).with_suffix(".png"))
            if png not in changed:
                problems.append(f"{path} 有改动但同名 PNG {png} 没有一起更新，先用 export_png.mjs 导出再提交")
        if not self.config.get("graph_export_check", True):
            return problems
        for path in drawio:
            check_png = self.run_dir / "graph-check.png"
            export = support.run_cmd(["node", str(support.GRAPH_TOOLS / "export_png.mjs"), path, str(check_png)], worktree, timeout=180)
            if export.returncode == 0:
                continue
            if "以下标签未在渲染结果中出现" in export.stdout:
                problems.append(f"{path} 在线渲染缺少标签：\n{support.tail(export.stdout, 5)}")
            else:
                # 本机没有 Chromium 内核浏览器或无法联网属于环境问题，记录后不阻塞代码合并
                self.event("graph_export_skipped", file=path, reason=support.tail(export.stdout + export.stderr, 3))
        return problems

    def commit_problems(self, worktree: pathlib.Path, base: str) -> list[str]:
        """
        检查 base..HEAD 的提交：不得含 AI 署名，作者与提交者必须是本机 git 身份
        """
        problems: list[str] = []
        user_email = support.git(self.repo, "config", "user.email", check=False)
        log = support.git(worktree, "log", "--format=%H%x00%ae%x00%ce%x00%B%x1e", f"{base}..HEAD")
        for entry in log.split("\x1e"):
            if not entry.strip():
                continue
            sha, author, committer, body = entry.strip().split("\x00", 3)
            if AI_TRAILER.search(body):
                problems.append(f"提交 {sha[:8]} 含 AI 署名")
            if user_email and (author != user_email or committer != user_email):
                problems.append(f"提交 {sha[:8]} 的作者或提交者不是本机 git 身份")
        return problems

    # ---------------------- 独立验证 ----------------------

    def replay(self, commands: list[dict[str, Any]], cwd: pathlib.Path) -> tuple[list[dict[str, Any]], list[str]]:
        """
        重放验证者声称执行过的命令；同一命令可能先失败后通过，只按最后一次声称的结果比对
        """
        last: dict[str, dict[str, Any]] = {}
        for item in commands:
            last[item["cmd"].strip()] = item
        records: list[dict[str, Any]] = []
        mismatches: list[str] = []
        count = 0
        for item in last.values():
            count += 1
            if count > 20:
                break
            cmd = item["cmd"]
            if not REPLAY_WHITELIST.match(cmd):
                records.append({"cmd": cmd, "claimed_exit": item["exit_code"], "replayed": False})
                continue
            try:
                proc = support.run_cmd(cmd, cwd, timeout=300)
                code, output = proc.returncode, proc.stdout + proc.stderr
            except subprocess.TimeoutExpired:
                code, output = 124, "重放超时"
            records.append({
                "cmd": cmd, "claimed_exit": item["exit_code"], "exit_code": code, "replayed": True,
                "output_sha256": hashlib.sha256(output.encode()).hexdigest(), "output_tail": support.tail(output, 8),
            })
            if (code == 0) != (item["exit_code"] == 0):
                mismatches.append(f"`{cmd}` 声称退出码 {item['exit_code']}，重放为 {code}")
        return records, mismatches

    def independent_review(self, role: str, key: str, prompt: str, sha: str) -> dict[str, Any]:
        """
        在独立的分离检出里运行验证者或审查者，先跑 CI 再重放其命令，整理证据
        """
        review_wt = self.wt_root / f"_review-{key}"
        self.add_worktree(review_wt, sha, detach=True)
        try:
            ci = self.run_ci(review_wt)
            result = self.run_agent(role, key, prompt, review_wt, REVIEW_SCHEMA)
            if not result["ok"] or not result.get("structured"):
                return {"status": "agent_failed", "result": result}
            report = result["structured"]
            records, mismatches = self.replay(report.get("commands", []), review_wt)
        finally:
            self.remove_worktree(review_wt)
        blocking: list[dict[str, Any]] = []
        for finding in report["findings"]:
            if finding["severity"] == "blocking":
                blocking.append(finding)
        verdict = "pass" if report["verdict"] == "pass" and not blocking and ci.returncode == 0 else "fail"
        ci_output = ci.stdout + ci.stderr
        return {
            "status": "invalid_evidence" if mismatches else "ok", "verdict": verdict, "blocking": blocking, "report": report,
            "mismatches": mismatches, "result": result, "commands": records,
            "ci": {"cmd": self.config["ci_command"], "exit_code": ci.returncode, "output_sha256": hashlib.sha256(ci_output.encode()).hexdigest(), "output_tail": support.tail(ci_output, 8)},
        }

    def review_with_retry(self, role: str, key: str, prompt: str, sha: str) -> dict[str, Any]:
        """
        整体 review 与 PR 审查：失败或证据重放不一致时换新 Agent 重试
        """
        outcome: dict[str, Any] = {}
        for attempt in range(1, self.config["retries"]["verifier_stuck"] + 2):
            outcome = self.independent_review(role, f"{key}-a{attempt}", prompt, sha)
            if outcome["status"] == "ok":
                return outcome
            self.event("review_retry", role=role, attempt=attempt, status=outcome["status"], mismatches=outcome.get("mismatches", []))
            if self.stop_requested():
                break
        return outcome

    def evidence(self, role: str, sha: str, base_sha: str, outcome: dict[str, Any], author: dict[str, Any], scope: str) -> dict[str, Any]:
        """
        组装写入 git notes 的证据：绑定被验证提交与 diff 起点
        """
        result = outcome["result"]
        return {
            "schema": 1, "role": role, "scope": scope, "verified_sha": sha, "base_sha": base_sha, "verdict": outcome["verdict"],
            "verifier": {"agent_id": f"{role}:{result.get('session_id', '')}", "model": result.get("model")},
            "author": author, "ci": outcome["ci"], "commands": outcome["commands"],
            "findings": outcome["report"]["findings"], "created_at": support.now_iso(),
        }

    def verifier_prompt(self, task: dict[str, Any], sha: str, base: str) -> str:
        """
        组装验证者指令；作者提出反驳时附上反驳原文
        """
        acceptance_lines: list[str] = []
        for item in task["acceptance"]:
            acceptance_lines.append(f"- {item}")
        rebuttal = ""
        if task.get("rebuttal") and task.get("verify_failed_at") == sha:
            rebuttal = f"\n## 上一轮验证提出的问题与作者的反驳\n{task.get('feedback', '')}\n\n作者反驳：\n{task['rebuttal']}\n\n请以方案为准独立判断，反驳成立的问题不要再列为 blocking。"
        return support.render(
            "verifier.md", sha=sha, task_id=task["id"], title=task["title"], spec=task["spec"],
            acceptance="\n".join(acceptance_lines), plan_doc=self.config["plan_doc"] or "（无独立方案文档，以子任务说明为准）",
            base=base, ci_command=self.config["ci_command"], files=", ".join(task["files"]),
            shared_files=", ".join(self.state["shared_files"]) or "无", hard_rules=support.hard_rules(), rebuttal=rebuttal,
        )

    def step_verify(self, task: dict[str, Any], worktree: pathlib.Path) -> None:
        """
        非作者、换模型的验证者独立验证，证据经引擎重放后写入 git notes
        """
        sha = support.git(worktree, "rev-parse", "HEAD")
        base = support.git(worktree, "merge-base", task.get("sync_ref") or self.integration_branch, "HEAD")
        attempt = task["counters"]["verify_fail"] + task["counters"]["verifier_stuck"] + task["counters"]["dispute"] + 1
        outcome = self.independent_review("verifier", f"{task['id']}-verify-{attempt}-{sha[:8]}", self.verifier_prompt(task, sha, base), sha)
        if outcome["status"] == "agent_failed":
            if outcome["result"]["status"] == "stopped":
                return
            self.bump(task, "verifier_stuck", f"验证者结束状态 {outcome['result']['status']}", task.get("feedback", ""), back_to="VERIFYING")
            return
        if outcome["status"] == "invalid_evidence":
            self.event("evidence_invalid", subtask=task["id"], mismatches=outcome["mismatches"])
            self.bump(task, "verifier_stuck", "验证证据重放不一致，本次验证作废", task.get("feedback", ""), back_to="VERIFYING")
            return
        author = {"agent_id": f"coder:{self.task_id}:{task['id']}:{sha[:12]}", "model": self.models["coder"]["model"]}
        self.write_note(sha, self.evidence("task-verifier", sha, base, outcome, author, task["id"]))
        task["last_findings"] = outcome["report"]["findings"]
        if outcome["verdict"] != "pass":
            lines: list[str] = []
            for finding in outcome["blocking"]:
                lines.append(f"- {finding['file']}:{finding.get('line', '')} {finding['description']}（证据：{finding['evidence']}）")
            feedback = "独立验证未通过，blocking 问题：\n" + "\n".join(lines)
            if outcome["ci"]["exit_code"] != 0:
                feedback += f"\n验证检出中 CI 失败：{outcome['ci']['output_tail']}"
            feedback += "\n\n如果你确认某条问题不成立（与方案一致），不要为了通过而改代码：不提交，直接在最终回复里逐条给出反驳和依据，引擎会交给另一个验证者复核。"
            task["verify_failed_at"] = sha
            self.bump(task, "verify_fail", "独立验证未通过", feedback)
            return
        task["verified_sha"] = sha
        task["feedback"] = ""
        with self.lock:
            task["queued_at"] = time.time()
        self.set_task_state(task, "MERGE_QUEUED", f"独立验证通过 {sha[:8]}")

    # ---------------------- 合并到集成分支 ----------------------

    def reserve(self, task: dict[str, Any]) -> None:
        """
        给需要先同步集成分支的子任务预留下一次合并，防止被反复抢先而饿死
        """
        if not self.state.get("merge_reservation"):
            self.state["merge_reservation"] = task["id"]
            self.save()
            self.event("merge_reserved", subtask=task["id"])

    def mergeable(self, queued: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        按预留规则筛选本轮可以合并的子任务：有预留时只合并预留者，预留者结束后解除
        """
        holder = self.state.get("merge_reservation")
        if not holder:
            return queued
        if self.state["tasks"][holder]["state"] in TASK_TERMINAL:
            self.state["merge_reservation"] = ""
            self.save()
            self.event("merge_reservation_released", subtask=holder)
            return queued
        selected: list[dict[str, Any]] = []
        for task in queued:
            if task["id"] == holder:
                selected.append(task)
        return selected

    def merge_task(self, task: dict[str, Any]) -> None:
        """
        串行把已验证的子任务合并进集成分支，合并后在集成分支上再跑一次 CI
        """
        integration = self.integration_wt
        before = support.git(integration, "rev-parse", "HEAD")
        self.set_task_state(task, "MERGING", "开始合并到集成分支")
        if support.git(self.repo, "rev-parse", task["branch"]) != task.get("verified_sha"):
            self.set_task_state(task, "VERIFYING", "分支头与已验证提交不一致，重新验证")
            return
        proc = support.run_cmd(["git", "merge", "--no-ff", "--no-edit", "-m", f"merge: {task['id']} {task['title']}", task["branch"]], integration)
        if proc.returncode != 0:
            conflicted = support.git(integration, "diff", "--name-only", "--diff-filter=U", check=False)
            support.run_cmd(["git", "merge", "--abort"], integration)
            self.state["metrics"]["conflicts"] = self.state["metrics"].get("conflicts", 0) + 1
            task["pending_sync"] = f"合并冲突：{conflicted}"
            self.reserve(task)
            self.event("merge_conflict", subtask=task["id"], files=conflicted)
            self.bump(task, "conflict", f"合并到集成分支冲突：{conflicted}", "")
            return
        ci = self.run_ci(integration)
        if ci.returncode != 0:
            support.run_cmd(["git", "reset", "--hard", before], integration)
            task["pending_sync"] = "合并后集成分支 CI 失败"
            self.reserve(task)
            self.bump(task, "ci_fail", "合并到集成分支后 CI 失败", support.tail(ci.stdout + ci.stderr, 60))
            return
        self.set_task_state(task, "MERGED", f"已合并 {support.git(integration, 'rev-parse', 'HEAD')[:8]}")
        # 组员分支只留在本地：它的提交已随任务分支的合并提交一起推上远端，证据按提交编号绑定
        pushed = self.push(f"{self.integration_branch}:{self.integration_branch}", f"+{support.NOTES_REF}:{support.NOTES_REF}")
        if pushed.returncode != 0:
            self.event("push_warn", stderr=support.tail(pushed.stderr, 5))

    # ---------------------- 调度 ----------------------

    def schedule(self) -> str:
        """
        调度子任务：依赖就绪才启动，按并发上限并行，合并串行
        """
        self.set_run_state("RUNNING")
        running: dict[str, concurrent.futures.Future] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.config["concurrency"]) as pool:
            while True:
                if self.stop_requested():
                    for future in running.values():
                        future.result()
                    return "stopped"
                self.collect_finished(running)
                tasks = self.state["tasks"]
                queued: list[dict[str, Any]] = []
                for task in tasks.values():
                    if task["state"] == "MERGE_QUEUED":
                        queued.append(task)
                queued.sort(key=lambda item: item["queued_at"])
                for task in self.mergeable(queued):
                    self.merge_task(task)
                    if self.state.get("merge_reservation") and self.state["merge_reservation"] != task["id"]:
                        break
                self.promote_ready(tasks)
                for task in tasks.values():
                    if task["state"] in ("READY", "CODING", "CI", "VERIFYING") and task["id"] not in running and len(running) < self.config["concurrency"]:
                        running[task["id"]] = pool.submit(self.drive_task, task["id"])
                outcome = self.schedule_outcome(tasks, running)
                if outcome:
                    return outcome
                time.sleep(1)

    def collect_finished(self, running: dict[str, concurrent.futures.Future]) -> None:
        """
        回收已结束的子任务线程，线程异常时把子任务置为 BLOCKED
        """
        for subtask_id, future in list(running.items()):
            if not future.done():
                continue
            running.pop(subtask_id)
            error = future.exception()
            if error is not None:
                task = self.state["tasks"][subtask_id]
                self.set_task_state(task, "BLOCKED", f"引擎异常：{error}")
                self.block(f"子任务 {subtask_id}", f"引擎异常：{error}", "")

    def promote_ready(self, tasks: dict[str, dict[str, Any]]) -> None:
        """
        依赖全部合并的子任务进入 READY
        """
        for task in tasks.values():
            if task["state"] != "PENDING":
                continue
            ready = True
            for dep in task["depends_on"]:
                if tasks[dep]["state"] != "MERGED":
                    ready = False
                    break
            if ready:
                self.set_task_state(task, "READY", "依赖全部已合并")

    def schedule_outcome(self, tasks: dict[str, dict[str, Any]], running: dict[str, concurrent.futures.Future]) -> str:
        """
        判断调度是否结束：全部合并返回 ok，没有可推进的子任务返回 blocked，否则返回空串
        """
        all_merged = True
        any_queued = False
        waiting: list[str] = []
        blocked: list[str] = []
        for task in tasks.values():
            if task["state"] != "MERGED":
                all_merged = False
            if task["state"] == "MERGE_QUEUED":
                any_queued = True
            if task["state"] == "PENDING":
                waiting.append(task["id"])
            if task["state"] == "BLOCKED":
                blocked.append(task["id"])
        if all_merged:
            return "ok"
        if running or any_queued:
            return ""
        for subtask_id in waiting:
            self.set_task_state(tasks[subtask_id], "CANCELLED", f"依赖的子任务停下：{blocked}")
        return "blocked"

    # ---------------------- 整体 review 与修复子任务 ----------------------

    def review_integration(self) -> str:
        """
        组长对集成分支整体 review，blocking 问题生成修复子任务
        """
        rounds = self.state.setdefault("review_rounds", 0)
        self.set_run_state("INTEGRATION_REVIEW", f"第 {rounds + 1} 轮")
        sha = support.git(self.integration_wt, "rev-parse", "HEAD")
        base = support.git(self.repo, "merge-base", f"{self.config['remote']}/{self.config['base_branch']}", sha)
        prompt = support.render(
            "captain-review.md", sha=sha, plan_doc=self.config["plan_doc"] or "（无独立方案文档）", base=base,
            ci_command=self.config["ci_command"], shared_files=", ".join(self.state["shared_files"]) or "无", hard_rules=support.hard_rules(),
        ) + f"\n\n## 任务说明\n{self.task_text()}\n"
        outcome = self.review_with_retry("captain", f"integration-review-{rounds + 1}", prompt, sha)
        if outcome["status"] != "ok":
            self.block("集成分支整体 review", f"组长 review 失败：{outcome['status']}", json.dumps(outcome.get("mismatches", []), ensure_ascii=False))
            return "blocked"
        self.inject_review_finding(outcome)
        self.state["integration_review"] = outcome["report"]
        if outcome["verdict"] == "pass":
            return "ok"
        if rounds >= self.config["retries"]["review_round"]:
            self.block("集成分支整体 review", f"已修复 {rounds} 轮仍有 blocking 问题", json.dumps(outcome["blocking"], ensure_ascii=False, indent=1))
            return "blocked"
        self.state["review_rounds"] = rounds + 1
        return self.route_failure(f"R{rounds + 1}", "整体 review 发现的问题", outcome["blocking"])

    def inject_review_finding(self, outcome: dict[str, Any]) -> None:
        """
        故障注入（演练用）：在第一次整体 review 的结论里追加一条 blocking 问题，用来演练组长分析失败的路径
        """
        done = self.state.setdefault("faults_done", [])
        for fault in self.config["faults"].get("_integration_review", []):
            if not fault.startswith("extra_finding_once|") or fault in done:
                continue
            finding = {"severity": "blocking", "file": "tests/", "description": fault.split("|", 1)[1], "evidence": "整体 review（演练注入）"}
            outcome["blocking"].append(finding)
            outcome["report"]["findings"].append(finding)
            outcome["verdict"] = "fail"
            done.append(fault)
            self.event("fault_injected", subtask="_integration_review", fault="extra_finding_once")

    def route_failure(self, prefix: str, title: str, findings: list[dict[str, Any]], sync_ref: str = "") -> str:
        """
        合并 main 阶段的失败：团队模式交给组长分析并派修复子任务，单组员模式直接退回组员
        组长判断为环境问题、不派任务时返回 blocked，交给负责人
        """
        if self.config["single"]:
            self.add_fix_task(prefix, title, findings, sync_ref)
            return "fix"
        lines: list[str] = []
        for finding in findings:
            lines.append(f"- {finding.get('file', '')}:{finding.get('line', '')} {finding['description']}\n  证据：{finding.get('evidence', '')}")
        sha = support.git(self.integration_wt, "rev-parse", "HEAD")
        base = support.git(self.repo, "merge-base", f"{self.config['remote']}/{self.config['base_branch']}", sha)
        prompt = support.render(
            "captain-triage.md", sha=sha, base=base, source=title, findings="\n".join(lines),
            plan_doc=self.config["plan_doc"] or "（无独立方案文档，以任务说明为准）", ci_command=self.config["ci_command"], hard_rules=support.hard_rules(),
        ) + f"\n\n## 任务说明\n{self.task_text()}\n"
        triage_wt = self.wt_root / f"_triage-{prefix}"
        self.add_worktree(triage_wt, sha, detach=True)
        try:
            result = self.run_agent("captain", f"triage-{prefix}", prompt, triage_wt, TRIAGE_SCHEMA)
        finally:
            self.remove_worktree(triage_wt)
        plan = result.get("structured") if result["ok"] else None
        if plan is None:
            self.event("triage_fallback", source=title, status=result["status"])
            self.add_fix_task(prefix, title, findings, sync_ref)
            return "fix"
        decisions = self.state.setdefault("decisions", [])
        for decision in plan.get("decisions", []):
            decisions.append(decision)
        self.write_decisions()
        if not plan["tasks"]:
            self.block(title, "组长判断不是代码能修复的问题，交给负责人处理", json.dumps(plan.get("decisions", []), ensure_ascii=False, indent=1))
            return "blocked"
        previous = ""
        index = 0
        for item in plan["tasks"]:
            index += 1
            subtask_id = f"{prefix}-{index}"
            spec = item["spec"]
            self.install_plan({
                "tasks": [{
                    "id": subtask_id, "title": item["title"], "files": item["files"] or ["*"], "depends_on": [previous] if previous else [],
                    "change_type": "bugfix", "spec": spec, "acceptance": item["acceptance"],
                }],
                "shared_files": [], "union_files": [], "decisions": [],
            }, start_index=len(self.state["tasks"]) + 1)
            task = self.state["tasks"][subtask_id]
            if not previous:
                task["state"] = "READY"
                if sync_ref:
                    task["sync_ref"] = sync_ref
                    task["pending_sync"] = f"合并最新 {sync_ref}"
            previous = subtask_id
        self.save()
        self.event("triage_done", source=title, subtasks=index)
        return "fix"

    def add_fix_task(self, subtask_id: str, title: str, findings: list[dict[str, Any]], sync_ref: str = "") -> None:
        """
        新增修复子任务，走同样的 编码-CI-验证-合并 流程；sync_ref 非空时先把该引用合并进来
        """
        files: set[str] = set()
        for task in self.state["tasks"].values():
            for path in task["files"]:
                files.add(path)
        for finding in findings:
            if finding.get("file"):
                files.add(finding["file"])
        lines: list[str] = []
        for finding in findings:
            lines.append(f"- {finding.get('file', '')}:{finding.get('line', '')} {finding['description']}（证据：{finding.get('evidence', '')}）")
        proposed = {
            "tasks": [{
                "id": subtask_id, "title": title, "files": sorted(files) or ["*"], "depends_on": [], "change_type": "bugfix",
                "spec": "修复以下问题，不做其他改动：\n" + "\n".join(lines),
                "acceptance": ["上述问题全部修复且有测试覆盖", f"`{self.config['ci_command']}` 通过"],
            }],
            "shared_files": [], "union_files": [], "decisions": [],
        }
        self.install_plan(proposed, start_index=len(self.state["tasks"]) + 1)
        task = self.state["tasks"][subtask_id]
        task["state"] = "READY"
        if sync_ref:
            task["sync_ref"] = sync_ref
            task["pending_sync"] = f"合并最新 {sync_ref}"
        self.save()

    # ---------------------- 合并 main ----------------------

    def acquire_main_lock(self) -> bool:
        """
        取得仓库级 main 合并锁：多个组长的运行一次只放一个合并 main
        """
        lock_path = self.state_root / "main.lock"
        handle = lock_path.open("a+")
        waited = False
        while True:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.main_lock_handle = handle
                if waited:
                    self.event("main_lock_acquired")
                return True
            except BlockingIOError:
                if not waited:
                    self.event("waiting_main_lock", reason="其他任务正在合并 main，排队等待")
                    waited = True
                if self.stop_requested():
                    handle.close()
                    return False
                time.sleep(5)

    def release_main_lock(self) -> None:
        """
        释放 main 合并锁
        """
        if self.main_lock_handle is not None:
            fcntl.flock(self.main_lock_handle.fileno(), fcntl.LOCK_UN)
            self.main_lock_handle.close()
            self.main_lock_handle = None

    def sync_main(self) -> str:
        """
        集成分支落后 main 时把最新 main 合并进来；冲突交给修复子任务，返回 ok / fix / blocked
        """
        remote_main = f"{self.config['remote']}/{self.config['base_branch']}"
        support.git(self.repo, "fetch", self.config["remote"])
        if support.run_cmd(["git", "merge-base", "--is-ancestor", remote_main, self.integration_branch], self.repo).returncode == 0:
            return "ok"
        proc = support.run_cmd(["git", "merge", "--no-edit", "-m", "sync: main", remote_main], self.integration_wt)
        if proc.returncode != 0:
            conflicted = support.git(self.integration_wt, "diff", "--name-only", "--diff-filter=U", check=False)
            support.run_cmd(["git", "merge", "--abort"], self.integration_wt)
            self.event("main_conflict", files=conflicted)
            count = self.state.get("main_sync_fix", 0) + 1
            self.state["main_sync_fix"] = count
            if count > self.config["retries"]["conflict"]:
                self.block("同步 main", f"与 main 冲突，修复 {count - 1} 次后仍冲突", conflicted)
                return "blocked"
            return self.route_failure(f"S{count}", "同步最新 main 时冲突", [{"file": "", "description": f"集成分支与最新 main 冲突：{conflicted}", "evidence": "git merge 冲突"}], sync_ref=remote_main)
        ci = self.run_ci(self.integration_wt)
        if ci.returncode != 0:
            support.run_cmd(["git", "reset", "--hard", "HEAD~1"], self.integration_wt)
            return self.route_failure(f"S{self.state.get('main_sync_fix', 0) + 1}", "同步最新 main 后 CI 失败", [{"file": "", "description": "合并最新 main 后 CI 失败", "evidence": support.tail(ci.stdout + ci.stderr, 30)}], sync_ref=remote_main)
        self.event("main_synced", sha=support.git(self.integration_wt, "rev-parse", "HEAD")[:8])
        return "ok"

    def pr_review(self) -> dict[str, Any]:
        """
        审查者审查集成分支头，写入 PR 级证据；不通过时生成修复子任务
        """
        self.set_run_state("PR_REVIEW")
        sha = support.git(self.integration_wt, "rev-parse", "HEAD")
        base = support.git(self.repo, "merge-base", f"{self.config['remote']}/{self.config['base_branch']}", sha)
        count = self.state.get("pr_review_count", 0) + 1
        self.state["pr_review_count"] = count
        prompt = support.render("reviewer.md", sha=sha, base=base, plan_doc=self.config["plan_doc"] or "（无独立方案文档）", ci_command=self.config["ci_command"], hard_rules=support.hard_rules()) + f"\n\n## 任务说明\n{self.task_text()}\n"
        outcome = self.review_with_retry("reviewer", f"pr-review-{count}", prompt, sha)
        if outcome["status"] != "ok":
            self.block("PR 审查", f"审查者失败：{outcome['status']}", json.dumps(outcome.get("mismatches", []), ensure_ascii=False))
            return {"verdict": "blocked"}
        authors: list[str] = []
        for task in self.state["tasks"].values():
            if task.get("verified_sha"):
                authors.append(f"coder:{self.task_id}:{task['id']}:{task['verified_sha'][:12]}")
        self.write_note(sha, self.evidence("pr-reviewer", sha, base, outcome, {"agent_ids": sorted(authors), "model": self.models["coder"]["model"]}, "pr"))
        self.state["pr_review"] = outcome["report"]
        self.save()
        if outcome["verdict"] == "pass":
            return {"verdict": "pass", "sha": sha}
        failures = self.state.get("pr_review_fail", 0)
        if failures >= self.config["retries"]["pr_review_fail"]:
            self.block("PR 审查", "PR 审查不通过次数超过上限", json.dumps(outcome["blocking"], ensure_ascii=False, indent=1))
            return {"verdict": "blocked"}
        self.state["pr_review_fail"] = failures + 1
        routed = self.route_failure(f"P{failures + 1}", "PR 审查不通过", outcome["blocking"])
        return {"verdict": routed}

    def pr_stage(self) -> str:
        """
        合并 main：取得 main 合并锁后同步 main、审查、按平台模式合并，返回 ok / fix / blocked / stopped / reverted
        """
        if not self.acquire_main_lock():
            return "stopped"
        try:
            synced = self.sync_main()
            if synced != "ok":
                return synced
            if self.config["mode"] == "local":
                return self.merge_main_local()
            return self.merge_main_github()
        finally:
            self.release_main_lock()

    def merge_main_local(self) -> str:
        """
        本地 bare 远端模式（测试与演练用）：远端 pre-receive 钩子强制合并条件
        """
        review = self.pr_review()
        if review["verdict"] != "pass":
            return review["verdict"]
        sha = review["sha"]
        pushed = self.push(f"{self.integration_branch}:{self.integration_branch}", f"+{support.NOTES_REF}:{support.NOTES_REF}")
        if pushed.returncode != 0:
            self.block("推送集成分支", "推送失败", pushed.stderr)
            return "blocked"
        self.set_run_state("MERGING_MAIN")
        main_wt = self.wt_root / "_main"
        self.add_worktree(main_wt, f"{self.config['remote']}/{self.config['base_branch']}", detach=True)
        support.git(main_wt, "merge", "--squash", sha)
        support.git(main_wt, "commit", "-q", "-m", f"feat({self.task_id}): 合并 {self.integration_branch}\n\n多 Agent 工作流产出，PR 级证据见 {support.NOTES_REF} 上 {sha[:12]} 的 note。")
        main_sha = support.git(main_wt, "rev-parse", "HEAD")
        pushed = self.push(f"{main_sha}:refs/heads/{self.config['base_branch']}")
        self.event("push_main", rc=pushed.returncode, stderr=support.tail(pushed.stderr, 12))
        self.remove_worktree(main_wt)
        if pushed.returncode != 0:
            self.block("合并 main", "远端拒绝合并", pushed.stderr)
            return "blocked"
        self.state["main_merge_sha"] = main_sha
        self.save()
        return "ok"

    def gh(self, *args: str) -> subprocess.CompletedProcess:
        """
        调用 gh，固定目标仓库
        """
        return support.run_cmd(["gh", *args, "-R", self.config["github_repo"]], self.repo)

    def platform_enforced(self) -> tuple[bool, str]:
        """
        检查 main 是否被 ruleset 强制：禁止直推、要求 ci 与 independent-verification、无 bypass
        """
        repo = self.config["github_repo"]
        if not repo:
            return False, "origin 不是 GitHub 仓库"
        proc = support.run_cmd(["gh", "api", f"repos/{repo}/rules/branches/{self.config['base_branch']}"], self.repo)
        if proc.returncode != 0:
            return False, f"无法读取 {self.config['base_branch']} 的规则：{proc.stderr.strip()[-300:]}"
        rules = json.loads(proc.stdout or "[]")
        types: set[str] = set()
        contexts: set[str] = set()
        for rule in rules:
            types.add(rule.get("type", ""))
            if rule.get("type") == "required_status_checks":
                for check in rule.get("parameters", {}).get("required_status_checks", []):
                    if check.get("integration_id") == GITHUB_ACTIONS_APP_ID:
                        contexts.add(check.get("context", ""))
        missing: list[str] = []
        for required in ("pull_request", "non_fast_forward", "deletion", "required_status_checks"):
            if required not in types:
                missing.append(required)
        for context in REQUIRED_CHECKS:
            if context not in contexts:
                missing.append(f"required check {context}")
        if missing:
            return False, f"{self.config['base_branch']} 的 ruleset 缺少：" + "、".join(missing)
        return True, ""

    def wait_checks(self, sha: str, names: list[str]) -> dict[str, str]:
        """
        轮询提交上的 check run，直到全部结束或超时
        """
        deadline = time.time() + self.config["pr_check_timeout_s"]
        latest: dict[str, dict[str, Any]] = {}
        while time.time() < deadline:
            if self.stop_requested():
                return {"_": "stopped"}
            proc = support.run_cmd(["gh", "api", f"repos/{self.config['github_repo']}/commits/{sha}/check-runs", "--jq", ".check_runs | map({name, status, conclusion, id})"], self.repo)
            runs = json.loads(proc.stdout or "[]") if proc.returncode == 0 else []
            latest = {}
            for run in runs:
                if run["name"] in names and (run["name"] not in latest or run["id"] > latest[run["name"]]["id"]):
                    latest[run["name"]] = run
            finished = len(latest) == len(names)
            for run in latest.values():
                if run["status"] != "completed":
                    finished = False
            if finished:
                conclusions: dict[str, str] = {}
                for name in names:
                    conclusions[name] = latest[name]["conclusion"]
                return conclusions
            time.sleep(10)
        return {"_": "timeout"}

    def failed_ci_log(self, sha: str) -> str:
        """
        取该提交上失败的 ci 运行日志末尾，供组长分析
        """
        listed = support.run_cmd(["gh", "run", "list", "-R", self.config["github_repo"], "--commit", sha, "--json", "databaseId,conclusion", "--limit", "10"], self.repo)
        runs = json.loads(listed.stdout or "[]") if listed.returncode == 0 else []
        for run in runs:
            if run.get("conclusion") == "failure":
                log = support.run_cmd(["gh", "run", "view", str(run["databaseId"]), "-R", self.config["github_repo"], "--log-failed"], self.repo)
                return support.tail(log.stdout, 80)
        return listed.stdout[-1500:]

    def rerun_pr_verification(self, sha: str) -> str:
        """
        证据推送后重跑该提交上 pull_request 事件触发的 independent-verification
        PR 的 required check 只认 pull_request 事件的运行，workflow_dispatch 的结果不会出现在 PR 上
        """
        deadline = time.time() + self.config["pr_check_timeout_s"]
        run_id = ""
        while time.time() < deadline and not run_id:
            proc = support.run_cmd(["gh", "run", "list", "-R", self.config["github_repo"], "--workflow", "independent-verification.yml", "--event", "pull_request", "--commit", sha, "--json", "databaseId,status", "--limit", "1"], self.repo)
            runs = json.loads(proc.stdout or "[]") if proc.returncode == 0 else []
            if runs and runs[0]["status"] == "completed":
                run_id = str(runs[0]["databaseId"])
            else:
                time.sleep(10)
        if not run_id:
            return "missing"
        rerun = support.run_cmd(["gh", "run", "rerun", run_id, "-R", self.config["github_repo"]], self.repo)
        self.event("rerun_verification", run=run_id, rc=rerun.returncode)
        while time.time() < deadline:
            if self.stop_requested():
                return "stopped"
            view = support.run_cmd(["gh", "run", "view", run_id, "-R", self.config["github_repo"], "--json", "status,conclusion"], self.repo)
            info = json.loads(view.stdout or "{}") if view.returncode == 0 else {}
            if info.get("status") == "completed":
                return info.get("conclusion", "")
            time.sleep(10)
        return "timeout"

    def pr_body(self) -> str:
        """
        PR 描述：子任务、验证者、证据位置与自主决定
        """
        lines = [f"由 charles-coding 编排引擎创建，任务 `{self.task_id}`。", "", "## 子任务", ""]
        for task in self.state["tasks"].values():
            lines.append(f"- {task['id']} {task['title']}：{task['state']}，验证提交 {str(task.get('verified_sha', ''))[:8]}")
        lines += ["", "## 合并条件", "", f"- CI：required check `ci`", f"- 独立验证：required check `independent-verification`，证据在 `{support.NOTES_REF}`", "", "## 自主决定", ""]
        decisions = (self.run_dir / "decisions.md").read_text(encoding="utf-8") if (self.run_dir / "decisions.md").exists() else "无。"
        lines.append(decisions)
        return "\n".join(lines)

    def merge_main_github(self) -> str:
        """
        GitHub 模式：审查者先审、证据与任务分支一起推送，再开 PR，等 ci 与 independent-verification，合并；平台未强制时停在合并前
        证据在开 PR 之前就在远端，PR 第一次跑检查即可通过，正常流程不会产生失败的检查与通知邮件
        """
        review = self.pr_review()
        if review["verdict"] != "pass":
            return review["verdict"]
        sha = review["sha"]
        pushed = self.push(f"{self.integration_branch}:{self.integration_branch}", f"+{support.NOTES_REF}:{support.NOTES_REF}")
        if pushed.returncode != 0:
            self.block("推送任务分支", "推送失败", pushed.stderr)
            return "blocked"
        self.set_run_state("PR_OPEN")
        pr = self.state.get("pr_number")
        if not pr:
            proc = self.gh("pr", "create", "--base", self.config["base_branch"], "--head", self.integration_branch, "--title", f"feat({self.task_id}): {self.config.get('title', self.task_id)}", "--body", self.pr_body())
            if proc.returncode != 0:
                self.block("开 PR", "gh pr create 失败", proc.stderr)
                return "blocked"
            pr = int(proc.stdout.strip().rsplit("/", 1)[-1])
            self.state["pr_number"] = pr
            self.save()
            self.event("pr_opened", pr=pr, url=proc.stdout.strip())
        self.set_run_state("PR_CI", f"PR #{pr} 头 {sha[:8]}")
        checks = self.wait_checks(sha, ["ci", "independent-verification"])
        if checks.get("_") == "stopped":
            return "stopped"
        if checks.get("ci") != "success":
            failures = self.state.get("pr_ci_fail", 0)
            if failures >= self.config["retries"]["pr_ci_fail"]:
                self.block("PR CI", f"PR CI 失败次数超过上限：{checks}", "")
                return "blocked"
            self.state["pr_ci_fail"] = failures + 1
            return self.route_failure(f"C{failures + 1}", "PR CI 失败", [{"file": "", "description": f"PR CI 结果 {checks}", "evidence": self.failed_ci_log(sha)}])
        if checks.get("independent-verification") != "success":
            # 兜底：检查启动早于证据到达远端时重跑一次
            conclusion = self.rerun_pr_verification(sha)
            if conclusion != "success":
                self.block("独立验证检查", f"independent-verification 结论：{conclusion}", "查看 PR 的 Actions 日志")
                return "blocked"
        enforced, why = self.platform_enforced()
        if not enforced:
            self.block("合并 main", "平台未强制合并条件，PR 已开并通过审查，按规则不由 AI 合并", why)
            return "blocked"
        self.set_run_state("MERGING_MAIN")
        merged = self.gh("pr", "merge", str(pr), "--squash")
        self.event("pr_merge", pr=pr, rc=merged.returncode, out=support.tail(merged.stdout + merged.stderr, 6))
        if merged.returncode != 0:
            self.block("合并 main", "GitHub 拒绝合并", merged.stdout + merged.stderr)
            return "blocked"
        info = json.loads(self.gh("pr", "view", str(pr), "--json", "mergeCommit").stdout)
        self.state["main_merge_sha"] = info["mergeCommit"]["oid"]
        self.save()
        post = self.wait_checks(self.state["main_merge_sha"], ["ci"])
        self.event("post_merge_ci", result=post)
        if post.get("ci") not in ("success", None):
            return self.revert(self.state["main_merge_sha"], f"合并后 main CI 失败：{post}")
        return "ok"

    # ---------------------- revert ----------------------

    def revert(self, sha: str, reason: str) -> str:
        """
        生成 revert 提交，机械校验它是原提交的精确逆，按同样的合并条件合回 main
        """
        self.set_run_state("REVERTING", reason)
        remote_base = f"{self.config['remote']}/{self.config['base_branch']}"
        support.git(self.repo, "fetch", self.config["remote"])
        resolved = support.run_cmd(["git", "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"], self.repo)
        if resolved.returncode != 0:
            self.block("revert", f"找不到要回滚的提交 {sha}", "")
            return "blocked"
        sha = resolved.stdout.strip()
        if support.run_cmd(["git", "merge-base", "--is-ancestor", sha, remote_base], self.repo).returncode != 0:
            self.block("revert", f"提交 {sha[:8]} 不在 {remote_base} 上，不需要回滚", "")
            return "blocked"
        # 回滚提交由引擎机械生成，不是 Agent 写的代码，直接放在回滚任务分支上
        branch = f"feature/revert-{sha[:8]}"
        revert_wt = self.wt_root / "_revert"
        self.add_worktree(revert_wt, remote_base, branch=branch)
        proc = support.run_cmd(["git", "revert", "--no-edit", sha], revert_wt)
        if proc.returncode != 0:
            support.run_cmd(["git", "revert", "--abort"], revert_wt)
            self.block("revert", "revert 冲突，原提交之后的改动依赖它，需要人决定", proc.stdout + proc.stderr)
            return "blocked"
        head = support.git(revert_wt, "rev-parse", "HEAD")
        original = support.run_cmd(f"git diff {sha}^ {sha} | git patch-id --stable", revert_wt).stdout.split()[:1]
        inverse = support.run_cmd(f"git diff {head} {head}^ | git patch-id --stable", revert_wt).stdout.split()[:1]
        ci = self.run_ci(revert_wt)
        exact = bool(original) and original == inverse
        note = {
            "schema": 1, "role": "revert-verifier", "scope": "revert", "verified_sha": head, "base_sha": sha, "reverts": sha,
            "verdict": "pass" if exact and ci.returncode == 0 else "fail", "exact_inverse": exact, "reason": reason,
            "verifier": {"agent_id": "engine:mechanical", "model": None}, "author": {"agent_id": "engine:git-revert"},
            "ci": {"cmd": self.config["ci_command"], "exit_code": ci.returncode, "output_tail": support.tail(ci.stdout + ci.stderr, 8)},
            "commands": [], "findings": [], "created_at": support.now_iso(),
        }
        self.write_note(head, note)
        self.event("revert_prepared", sha=head[:8], exact_inverse=exact, ci=ci.returncode)
        if note["verdict"] != "pass":
            self.block("revert", "revert 不是精确逆或 CI 不通过", note["ci"]["output_tail"])
            return "blocked"
        pushed = self.push(f"{branch}:{branch}", f"+{support.NOTES_REF}:{support.NOTES_REF}")
        if pushed.returncode != 0:
            self.block("revert", "推送 revert 分支失败", pushed.stderr)
            return "blocked"
        if self.config["mode"] == "local":
            pushed = self.push(f"{head}:refs/heads/{self.config['base_branch']}")
            self.event("push_main_revert", rc=pushed.returncode, stderr=support.tail(pushed.stderr, 12))
            if pushed.returncode != 0:
                self.block("revert", "远端拒绝 revert 合并", pushed.stderr)
                return "blocked"
        else:
            proc = self.gh("pr", "create", "--base", self.config["base_branch"], "--head", branch, "--title", f"revert: 回滚 {sha[:8]}", "--body", f"原因：{reason}")
            if proc.returncode != 0:
                self.block("revert", "开 revert PR 失败", proc.stderr)
                return "blocked"
            pr = proc.stdout.strip().rsplit("/", 1)[-1]
            # 回滚证据在开 PR 之前已推送，正常情况下第一次检查即通过；未通过才重跑一次
            ci_checks = self.wait_checks(head, ["ci", "independent-verification"])
            conclusion = ci_checks.get("independent-verification", "")
            if conclusion != "success":
                conclusion = self.rerun_pr_verification(head)
            self.event("revert_checks", ci=ci_checks.get("ci"), verification=conclusion)
            merged = self.gh("pr", "merge", pr, "--squash")
            if merged.returncode != 0:
                self.block("revert", "GitHub 拒绝合并 revert PR", merged.stdout + merged.stderr)
                return "blocked"
        self.set_run_state("REVERTED", reason)
        self.remove_worktree(revert_wt)
        self.delete_branches([branch], remote=True)
        self.write_report()
        return "reverted"

    # ---------------------- 入口与收尾 ----------------------

    def reset_inflight(self) -> None:
        """
        恢复时把被打断的子任务退回可重入状态，不计入失败次数
        """
        for task in self.state.get("tasks", {}).values():
            if task["state"] == "MERGING":
                self.set_task_state(task, "MERGE_QUEUED", "恢复：合并被打断")
            worktree = self.wt_root / task["id"]
            if task["state"] in ("READY", "CODING") and worktree.exists():
                support.run_cmd(["git", "merge", "--abort"], worktree)
                support.run_cmd(["git", "reset", "--hard", "HEAD"], worktree)
                support.run_cmd(["git", "clean", "-fd"], worktree)
        if self.wt_root.exists():
            for path in self.wt_root.glob("_review-*"):
                self.remove_worktree(path)
        if self.integration_wt.exists():
            support.run_cmd(["git", "merge", "--abort"], self.integration_wt)

    def preflight(self) -> list[str]:
        """
        启动前检查：git 身份、模型配置、GitHub 仓库
        """
        problems = support.model_conflicts(self.models)
        if not support.git(self.repo, "config", "user.email", check=False):
            problems.append("本机未配置 git user.email，提交身份无法确认")
        if self.config["mode"] == "github" and not self.config["github_repo"]:
            problems.append("origin 不是 GitHub 仓库，团队模式只支持 GitHub")
        return problems

    def run(self) -> int:
        """
        从当前状态推进到完成、停下或被喊停
        """
        self.load()
        if self.state.get("run_state") in ("DONE", "REVERTED", "TASKS_DONE"):
            sys.stdout.write(f"[OK] 运行已结束：{self.state['run_state']}\n")
            return EXIT_DONE
        problems = self.preflight()
        if problems:
            self.block("启动检查", "配置不满足团队模式要求", "\n".join(problems))
            return EXIT_CONFIG
        self.state.setdefault("started_at", support.now_iso())
        self.state.setdefault("metrics", {"cost_usd": 0.0, "agents": []})
        self.state.setdefault("t0", time.time())
        self.reset_inflight()
        if not self.state.get("tasks") and not self.plan():
            if self.stop_requested():
                return self.finish_stopped()
            self.set_run_state("BLOCKED", "计划阶段")
            self.write_report()
            return EXIT_BLOCKED
        if not self.integration_wt.exists():
            # 从远端最新 main 开集成分支：多任务按依赖串行时，前置任务刚合并的内容在本地 main 上还没有
            support.git(self.repo, "fetch", self.config["remote"])
            self.add_worktree(self.integration_wt, f"{self.config['remote']}/{self.config['base_branch']}", branch=self.integration_branch)
        return self.drive_run()

    def drive_run(self) -> int:
        """
        子任务调度 -> 整体 review -> 合并 main，修复子任务出现时回到调度
        """
        while True:
            outcome = self.schedule()
            if outcome == "stopped":
                return self.finish_stopped()
            if outcome == "blocked":
                return self.finish_blocked("子任务停下")
            if self.config["stop_after"] == "tasks":
                self.state["metrics"]["wall_s"] = round(time.time() - self.state["t0"], 1)
                self.set_run_state("TASKS_DONE", "只跑子任务阶段")
                self.write_report()
                return EXIT_DONE
            if not self.config["single"] and not self.state.get("integration_review_passed"):
                review = self.review_integration()
                if review == "fix":
                    continue
                if review == "blocked":
                    return self.finish_blocked("整体 review")
                self.state["integration_review_passed"] = True
                self.save()
            stage = self.pr_stage()
            if stage == "fix":
                continue
            if stage == "stopped":
                return self.finish_stopped()
            if stage == "blocked":
                return self.finish_blocked("合并 main 阶段")
            if stage == "reverted":
                return EXIT_BLOCKED
            return self.finish_done()

    def finish_done(self) -> int:
        """
        完成：记录耗时、清理分支与 worktree 并写报告
        """
        self.state["metrics"]["wall_s"] = round(time.time() - self.state["t0"], 1)
        self.set_run_state("DONE", f"main 合并提交 {self.state.get('main_merge_sha', '')[:8]}")
        self.cleanup_branches()
        self.write_report()
        return EXIT_DONE

    def delete_branches(self, branches: list[str], remote: bool) -> None:
        """
        删除本地分支，remote 为真时同时删除远端同名分支；分支不存在时忽略
        """
        with self.git_lock:
            for branch in branches:
                support.run_cmd(["git", "branch", "-D", branch], self.repo)
                if remote:
                    support.run_cmd(["git", "push", self.config["remote"], "--delete", branch], self.repo)

    def cleanup_branches(self) -> None:
        """
        合并 main 后清理：删除远端与本地的任务分支、本地组员分支、负责人直接做的源分支与全部 worktree；运行目录保留
        """
        if self.wt_root.exists():
            for path in sorted(self.wt_root.iterdir()):
                self.remove_worktree(path)
        with self.git_lock:
            support.run_cmd(["git", "worktree", "prune"], self.repo)
        local: list[str] = []
        for task in self.state.get("tasks", {}).values():
            if task.get("branch"):
                local.append(task["branch"])
        self.delete_branches(local, remote=False)
        remote_branches = [self.integration_branch]
        source = self.config.get("ship_source", "")
        if source.startswith("agents/feature/"):
            remote_branches.append(source)
        self.delete_branches(remote_branches, remote=True)
        self.event("branches_cleaned", branches=local + remote_branches)

    def finish_blocked(self, reason: str) -> int:
        """
        停下：写报告，等待负责人处理
        """
        self.set_run_state("BLOCKED", reason)
        self.write_report()
        return EXIT_BLOCKED

    def finish_stopped(self) -> int:
        """
        喊停后的收尾：终止全部 Agent、保存状态
        """
        self.kill_all()
        self.set_run_state("STOPPED", "收到喊停")
        self.write_report()
        return EXIT_STOPPED

    def write_report(self) -> None:
        """
        写运行报告 REPORT.md：结果、子任务、证据、自主决定、费用与耗时
        """
        metrics = self.state.get("metrics", {})
        lines = [f"# 运行报告：{self.task_id}", "", f"- 状态：{self.state.get('run_state')}"]
        if self.state.get("main_merge_sha"):
            lines.append(f"- main 合并提交：{self.state['main_merge_sha']}")
        if self.state.get("pr_number"):
            lines.append(f"- PR：#{self.state['pr_number']}")
        lines.append(f"- 耗时：{metrics.get('wall_s', round(time.time() - self.state.get('t0', time.time()), 1))} 秒")
        lines.append(f"- 费用：{metrics.get('cost_usd', 0)} 美元（被超时终止的 Agent 不返回费用，未计入）")
        lines.append(f"- 合并冲突：{metrics.get('conflicts', 0)} 次")
        lines += ["", "## 子任务", "", "| 子任务 | 状态 | 分支 | 验证提交 | 失败计数 |", "| --- | --- | --- | --- | --- |"]
        for task in self.state.get("tasks", {}).values():
            counters: list[str] = []
            for key, value in task.get("counters", {}).items():
                if value:
                    counters.append(f"{key}={value}")
            lines.append(f"| {task['id']} {task['title']} | {task['state']} | `{task.get('branch', '')}` | {str(task.get('verified_sha', ''))[:8]} | {', '.join(counters) or '-'} |")
        roles: dict[str, list[float]] = {}
        for agent in metrics.get("agents", []):
            item = roles.setdefault(agent["role"], [0, 0.0, 0.0])
            item[0] += 1
            item[1] += agent.get("cost_usd") or 0.0
            item[2] += agent.get("duration_s", 0)
        lines += ["", "## 各角色", "", "| 角色 | 次数 | 费用（美元） | 累计秒数 |", "| --- | --- | --- | --- |"]
        for role, values in roles.items():
            lines.append(f"| {role} | {int(values[0])} | {round(values[1], 4)} | {round(values[2], 1)} |")
        lines += ["", f"证据存放在 `{support.NOTES_REF}`；自主决定见 decisions.md；停下原因见 BLOCKED.md。"]
        (self.run_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
