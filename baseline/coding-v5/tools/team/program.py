# -*- coding: utf-8 -*-
"""
项目级调度：负责人把大目标拆成任务清单后，按依赖启动多个组长运行，前置任务合并 main 后才开工后续任务
创建日期：2026-12-01
修改日期：2026-12-01
"""

import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import time
from typing import Any

import engine
import support

TASK_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")
TEAM_SCRIPT = pathlib.Path(__file__).resolve().parent / "team.py"
PROGRAM_TERMINAL = ("DONE", "BLOCKED", "STOPPED")


def describe(event: dict[str, Any]) -> str:
    """
    把运行事件翻译成对用户有意义的一句话，不需要转述的事件返回空串
    """
    kind = event["kind"]
    task = event.get("task", "")
    if kind == "plan_installed":
        return f"[{task}] 计划完成：{len(event['subtasks'])} 个子任务 {', '.join(event['subtasks'])}"
    if kind == "task_state":
        target = event["to"]
        subtask = event["subtask"]
        if target == "MERGED":
            return f"[{task}] 子任务 {subtask} 已通过独立验证并合并到集成分支"
        if target == "BLOCKED":
            return f"[{task}] 子任务 {subtask} 停下：{event['reason']}"
        if target == "CODING" and "verify_fail" in event.get("reason", ""):
            return f"[{task}] 子任务 {subtask} 独立验证未通过，组员修复中"
        return ""
    if kind == "merge_conflict":
        return f"[{task}] 子任务 {event['subtask']} 合并冲突（{event['files']}），组员解决中"
    if kind == "waiting_main_lock":
        return f"[{task}] 其他任务正在合并 main，排队等待"
    if kind == "pr_opened":
        return f"[{task}] 已开 PR #{event['pr']}：{event.get('url', '')}"
    if kind == "blocked":
        return f"[{task}] 运行停下：{event['where']}，{event['reason']}（详情见 BLOCKED.md）"
    if kind == "run_state" and event["to"] in engine.RUN_TERMINAL:
        return f"[{task}] 运行结束：{event['to']} {event.get('reason', '')}"
    if kind == "program":
        return f"[项目 {event['program']}] {event['message']}"
    return ""


def validate_program(plan: dict[str, Any]) -> list[str]:
    """
    校验任务清单：id 合法且唯一、依赖存在且无环、每个任务有说明
    """
    problems: list[str] = []
    if not TASK_ID_PATTERN.match(str(plan.get("program", ""))):
        problems.append("program 名只允许小写字母、数字与连字符")
    tasks = plan.get("tasks", [])
    if not tasks:
        problems.append("任务清单为空")
    ids: list[str] = []
    deps: dict[str, list[str]] = {}
    for task in tasks:
        task_id = str(task.get("id", ""))
        if not TASK_ID_PATTERN.match(task_id):
            problems.append(f"任务 id {task_id} 只允许小写字母、数字与连字符")
        if task_id in ids:
            problems.append(f"任务 id {task_id} 重复")
        ids.append(task_id)
        deps[task_id] = list(task.get("depends_on", []))
        if not str(task.get("spec", "")).strip():
            problems.append(f"任务 {task_id} 没有说明")
        if task.get("mode", "team") not in ("team", "single"):
            problems.append(f"任务 {task_id} 的 mode 只能是 team 或 single")
    for task_id, task_deps in deps.items():
        for dep in task_deps:
            if dep not in deps:
                problems.append(f"任务 {task_id} 依赖不存在的 {dep}")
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
            problems.append("任务依赖存在环")
            break
    return problems


class Program:
    """
    一个项目：持有任务清单与各任务运行的子进程，按依赖调度
    """

    def __init__(self, repo: pathlib.Path, plan: dict[str, Any]) -> None:
        self.repo = repo.resolve()
        self.plan = plan
        self.name = plan["program"]
        self.dir = self.repo / support.STATE_DIR_NAME / "programs" / self.name
        self.state_path = self.dir / "state.json"
        self.procs: dict[str, subprocess.Popen] = {}
        self.offsets: dict[str, int] = {}
        self.state: dict[str, Any] = {}

    def save(self) -> None:
        """
        原子写入项目状态
        """
        temp_path = self.state_path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_path.replace(self.state_path)

    def emit(self, message: str) -> None:
        """
        记录项目事件并输出，watch --program 读取后转述给用户
        """
        record = {"ts": support.now_iso(), "kind": "program", "program": self.name, "message": message}
        with (self.dir / "events.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        sys.stdout.write(f"[{record['ts']}] {describe(record)}\n")
        sys.stdout.flush()

    def stop_requested(self) -> bool:
        """
        是否收到喊停：项目或全局的 STOP 文件
        """
        return (self.dir / "STOP").exists() or (self.repo / support.STATE_DIR_NAME / "STOP").exists()

    def load(self) -> None:
        """
        初始化或恢复项目状态，写入每个任务的说明文件
        """
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "specs").mkdir(exist_ok=True)
        support.ensure_excluded(self.repo)
        (self.dir / "program.json").write_text(json.dumps(self.plan, ensure_ascii=False, indent=2), encoding="utf-8")
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
        tasks = self.state.setdefault("tasks", {})
        for task in self.plan["tasks"]:
            entry = tasks.setdefault(task["id"], {"status": "pending"})
            if entry["status"] in ("running", "blocked", "stopped", "cancelled"):
                entry["status"] = "pending"
            (self.dir / "specs" / f"{task['id']}.md").write_text(task["spec"], encoding="utf-8")
        self.state["program_state"] = "RUNNING"
        self.state.setdefault("t0", time.time())
        self.save()

    def task_run_state(self, task_id: str) -> dict[str, Any]:
        """
        读取某个任务运行的状态文件
        """
        path = self.repo / support.STATE_DIR_NAME / "runs" / task_id / "state.json"
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    def start(self, task: dict[str, Any]) -> None:
        """
        启动一个任务运行；已有运行目录时走 resume
        """
        run_dir = self.repo / support.STATE_DIR_NAME / "runs" / task["id"]
        log = (self.dir / f"{task['id']}.log").open("a", encoding="utf-8")
        if (run_dir / "config.json").exists():
            cmd = [sys.executable, str(TEAM_SCRIPT), "resume", "--repo", str(self.repo), "--task", task["id"]]
        else:
            cmd = [
                sys.executable, str(TEAM_SCRIPT), "run", "--repo", str(self.repo), "--task", task["id"],
                "--title", task.get("title", task["id"]), "--spec", str(self.dir / "specs" / f"{task['id']}.md"),
                "--change-type", task.get("change_type", "new-feature"), "--mode", self.plan.get("mode", "github"),
            ]
            if task.get("plan_doc"):
                cmd += ["--plan-doc", task["plan_doc"]]
            if task.get("mode", "team") == "single":
                cmd.append("--single")
            if self.plan.get("ci_command"):
                cmd += ["--ci-command", self.plan["ci_command"]]
            config_path = self.task_config(task)
            if config_path:
                cmd += ["--config", config_path]
        self.procs[task["id"]] = subprocess.Popen(cmd, cwd=self.repo, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        self.state["tasks"][task["id"]]["status"] = "running"
        self.save()
        self.emit(f"开始任务 {task['id']}：{task.get('title', '')}（{'单组员' if task.get('mode') == 'single' else '设组长'}）")

    def task_config(self, task: dict[str, Any]) -> str:
        """
        合并项目名、项目级配置文件与任务自己的 config，写成该任务的配置文件
        """
        merged: dict[str, Any] = {"program_name": self.name}
        if self.plan.get("config"):
            merged.update(json.loads(pathlib.Path(self.plan["config"]).read_text(encoding="utf-8")))
        for key, value in task.get("config", {}).items():
            merged[key] = value
        path = self.dir / "configs" / f"{task['id']}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(path)

    def relay(self, task_id: str) -> None:
        """
        把任务运行里需要转述的事件转发到项目事件
        """
        path = self.repo / support.STATE_DIR_NAME / "runs" / task_id / "events.jsonl"
        if not path.exists():
            return
        with path.open(encoding="utf-8") as handle:
            handle.seek(self.offsets.get(task_id, 0))
            for line in handle:
                message = describe(json.loads(line))
                if message:
                    self.emit(message)
            self.offsets[task_id] = handle.tell()

    def collect(self) -> None:
        """
        回收结束的任务运行，按运行结果标记完成或停下
        """
        for task_id, proc in list(self.procs.items()):
            self.relay(task_id)
            if proc.poll() is None:
                continue
            self.procs.pop(task_id)
            run_state = self.task_run_state(task_id).get("run_state")
            entry = self.state["tasks"][task_id]
            entry["exit_code"] = proc.returncode
            entry["run_state"] = run_state
            if run_state == "DONE":
                entry["status"] = "done"
                self.emit(f"任务 {task_id} 已合并 main")
            elif run_state == "STOPPED":
                entry["status"] = "stopped"
            else:
                entry["status"] = "blocked"
                self.emit(f"任务 {task_id} 停下（{run_state}），依赖它的任务暂不开工")
            self.save()

    def ready_tasks(self) -> list[dict[str, Any]]:
        """
        依赖全部完成、尚未开始的任务
        """
        ready: list[dict[str, Any]] = []
        for task in self.plan["tasks"]:
            if self.state["tasks"][task["id"]]["status"] != "pending":
                continue
            satisfied = True
            for dep in task.get("depends_on", []):
                if self.state["tasks"][dep]["status"] != "done":
                    satisfied = False
                    break
            if satisfied:
                ready.append(task)
        return ready

    def stop_all(self) -> None:
        """
        喊停：向全部任务运行发送 SIGTERM，由它们终止各自的 Agent
        """
        for proc in self.procs.values():
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for task_id, proc in list(self.procs.items()):
            proc.wait()
            self.state["tasks"][task_id]["status"] = "stopped"
        self.procs.clear()

    def run(self) -> int:
        """
        调度主循环：按依赖与并行上限启动任务，直到全部完成或没有可推进的任务
        """
        self.load()
        max_parallel = int(self.plan.get("max_parallel", 2))
        self.emit(f"开始：{len(self.plan['tasks'])} 个任务，最多 {max_parallel} 个同时进行")
        while True:
            if self.stop_requested():
                self.stop_all()
                return self.finish("STOPPED", engine.EXIT_STOPPED)
            self.collect()
            for task in self.ready_tasks():
                if len(self.procs) >= max_parallel:
                    break
                self.start(task)
            statuses: list[str] = []
            for entry in self.state["tasks"].values():
                statuses.append(entry["status"])
            if all_equal(statuses, "done"):
                return self.finish("DONE", engine.EXIT_DONE)
            if not self.procs and not self.ready_tasks():
                for task_id, entry in self.state["tasks"].items():
                    if entry["status"] == "pending":
                        entry["status"] = "cancelled"
                        self.emit(f"任务 {task_id} 未开工：前置任务停下")
                return self.finish("BLOCKED", engine.EXIT_BLOCKED)
            time.sleep(5)

    def finish(self, state: str, code: int) -> int:
        """
        结束：写项目报告并记录状态
        """
        self.state["program_state"] = state
        self.state["wall_s"] = round(time.time() - self.state["t0"], 1)
        self.save()
        self.write_report()
        self.emit(f"项目结束：{state}，耗时 {self.state['wall_s']} 秒")
        return code

    def write_report(self) -> None:
        """
        写项目报告：每个任务的结果、PR、main 合并提交与费用
        """
        lines = [f"# 项目报告：{self.name}", "", f"- 目标：{self.plan.get('title', self.name)}", f"- 状态：{self.state['program_state']}", f"- 耗时：{self.state['wall_s']} 秒", ""]
        lines += ["| 任务 | 依赖 | 档位 | 结果 | PR | main 合并提交 | 费用（美元） |", "| --- | --- | --- | --- | --- | --- | --- |"]
        total_cost = 0.0
        for task in self.plan["tasks"]:
            entry = self.state["tasks"][task["id"]]
            run_state = self.task_run_state(task["id"])
            cost = run_state.get("metrics", {}).get("cost_usd", 0.0)
            total_cost += cost
            mode = "单组员" if task.get("mode") == "single" else "设组长"
            lines.append(f"| {task['id']} {task.get('title', '')} | {', '.join(task.get('depends_on', [])) or '-'} | {mode} | {entry['status']} | {run_state.get('pr_number', '-')} | {str(run_state.get('main_merge_sha', '-'))[:8]} | {cost} |")
        lines += ["", f"合计费用：{round(total_cost, 4)} 美元。每个任务的详情见 `.charles-coding/runs/<任务 id>/REPORT.md`。"]
        (self.dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def all_equal(values: list[str], expected: str) -> bool:
    """
    列表非空且全部等于 expected
    """
    if not values:
        return False
    for value in values:
        if value != expected:
            return False
    return True
