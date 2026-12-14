# -*- coding: utf-8 -*-
"""
charles-coding 编排引擎命令行入口：启动、恢复、查看、跟踪、喊停、直接做模式合并与回滚
创建日期：2026-12-01
修改日期：2026-12-02
"""

import argparse
import json
import pathlib
import re
import shutil
import signal
import sys
import time
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import engine  # noqa: E402
import program  # noqa: E402
import support  # noqa: E402

TASK_ID_PATTERN = "^[a-z0-9][a-z0-9-]{1,48}$"


def runs_root(repo: pathlib.Path) -> pathlib.Path:
    """
    运行目录的根
    """
    return repo / support.STATE_DIR_NAME / "runs"


def cmd_run(args: argparse.Namespace) -> int:
    """
    新建并启动一次运行
    """
    repo = pathlib.Path(args.repo).resolve()
    run = engine.Run(repo, args.task)
    if (run.run_dir / "config.json").exists():
        sys.stderr.write(f"[NG] 运行 {args.task} 已存在，继续请用 resume\n")
        return engine.EXIT_CONFIG
    overrides: dict[str, Any] = {"title": args.title or args.task, "single": args.single, "change_type": args.change_type, "mode": args.mode}
    if args.spec:
        overrides["spec_file"] = str(pathlib.Path(args.spec).resolve())
    if args.plan_doc:
        overrides["plan_doc"] = args.plan_doc
    if args.ci_command:
        overrides["ci_command"] = args.ci_command
    if args.concurrency:
        overrides["concurrency"] = args.concurrency
    if args.preset_plan:
        overrides["preset_plan"] = str(pathlib.Path(args.preset_plan).resolve())
    if args.stop_after:
        overrides["stop_after"] = args.stop_after
    if args.config:
        extra = json.loads(pathlib.Path(args.config).read_text(encoding="utf-8"))
        for key, value in extra.items():
            overrides[key] = value
    run.init(overrides)
    install_signal_handlers(run)
    return run.run()


def cmd_resume(args: argparse.Namespace) -> int:
    """
    恢复停下或被喊停的运行：清除停止标记，BLOCKED 与 CANCELLED 的子任务计数清零后重新排队
    """
    repo = pathlib.Path(args.repo).resolve()
    run = engine.Run(repo, args.task)
    (run.run_dir / "STOP").unlink(missing_ok=True)
    (repo / support.STATE_DIR_NAME / "STOP").unlink(missing_ok=True)
    (run.run_dir / "BLOCKED.md").unlink(missing_ok=True)
    run.load()
    for task in run.state.get("tasks", {}).values():
        if task["state"] in ("BLOCKED", "CANCELLED"):
            for key in task["counters"]:
                task["counters"][key] = 0
            # 负责人的补充说明作为失败信息交给组员，下一次编码时出现在指令里
            if args.note and task["state"] == "BLOCKED":
                task["feedback"] = f"负责人补充说明：{args.note}\n\n{task.get('feedback', '')}"
            run.set_task_state(task, "PENDING", "负责人 resume，计数清零")
    if run.state.get("run_state") in ("BLOCKED", "STOPPED"):
        run.state["run_state"] = "RESUMING"
        run.save()
    install_signal_handlers(run)
    return run.run()


def cmd_status(args: argparse.Namespace) -> int:
    """
    列出全部运行或指定运行的状态
    """
    repo = pathlib.Path(args.repo).resolve()
    root = runs_root(repo)
    if not root.exists():
        sys.stdout.write("没有任何运行\n")
        return engine.EXIT_DONE
    for run_dir in sorted(root.iterdir()):
        # _reset 是重置后的归档目录，不是运行
        if run_dir.name.startswith("_") or (args.task and run_dir.name != args.task):
            continue
        state_path = run_dir / "state.json"
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
        metrics = state.get("metrics", {})
        sys.stdout.write(f"{run_dir.name}: {state.get('run_state', '未开始')} 费用 {metrics.get('cost_usd', 0)} 美元 冲突 {metrics.get('conflicts', 0)} PR {state.get('pr_number', '-')}\n")
        for subtask_id, task in state.get("tasks", {}).items():
            counters: list[str] = []
            for key, value in task["counters"].items():
                if value:
                    counters.append(f"{key}={value}")
            sys.stdout.write(f"  {subtask_id:4} {task['state']:13} {task['branch']:40} {' '.join(counters)}\n")
        if (run_dir / "BLOCKED.md").exists():
            sys.stdout.write(f"  停下原因见 {run_dir / 'BLOCKED.md'}\n")
    return engine.EXIT_DONE


def cmd_watch(args: argparse.Namespace) -> int:
    """
    跟踪事件，只输出需要转述给用户的事件，运行或项目结束后退出
    """
    repo = pathlib.Path(args.repo).resolve()
    if args.program:
        events_path = repo / support.STATE_DIR_NAME / "programs" / args.program / "events.jsonl"
    else:
        events_path = runs_root(repo) / args.task / "events.jsonl"
    offset = 0
    deadline = time.time() + args.timeout if args.timeout else None
    while True:
        if events_path.exists():
            with events_path.open(encoding="utf-8") as handle:
                handle.seek(offset)
                for line in handle:
                    event = json.loads(line)
                    message = program.describe(event)
                    if message:
                        sys.stdout.write(message + "\n")
                        sys.stdout.flush()
                    if not args.program and event["kind"] == "run_state" and event["to"] in engine.RUN_TERMINAL:
                        return engine.EXIT_DONE
                    if args.program and event["kind"] == "program" and event["message"].startswith("项目结束"):
                        return engine.EXIT_DONE
                offset = handle.tell()
        if deadline is not None and time.time() > deadline:
            return engine.EXIT_DONE
        time.sleep(2)


def cmd_stop(args: argparse.Namespace) -> int:
    """
    喊停：写 STOP 标记，运行中的 Agent 会在 1 秒内被终止
    """
    repo = pathlib.Path(args.repo).resolve()
    if args.task:
        target = runs_root(repo) / args.task / "STOP"
    else:
        target = repo / support.STATE_DIR_NAME / "STOP"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(support.now_iso(), encoding="utf-8")
    sys.stdout.write(f"[OK] 已请求停下：{args.task or '全部运行'}\n")
    return engine.EXIT_DONE


def cmd_abort(args: argparse.Namespace) -> int:
    """
    放弃运行：标记为 ABORTED，保留现场供查看
    """
    run = engine.Run(pathlib.Path(args.repo).resolve(), args.task)
    run.load()
    run.set_run_state("ABORTED", "人工放弃")
    run.write_report()
    return engine.EXIT_DONE


def cmd_ship(args: argparse.Namespace) -> int:
    """
    直接做模式：负责人已在 agents/feature/<任务> 写好代码，引擎按单组员档从 CI 与独立验证开始，合并进 feature/<任务> 后对 main 开 PR
    """
    repo = pathlib.Path(args.repo).resolve()
    run = engine.Run(repo, args.task)
    if (run.run_dir / "config.json").exists():
        sys.stderr.write(f"[NG] 运行 {args.task} 已存在，继续请用 resume\n")
        return engine.EXIT_CONFIG
    overrides: dict[str, Any] = {"title": args.title or args.task, "mode": args.mode, "single": True, "ship_source": args.branch, "change_type": "bugfix"}
    if args.spec:
        overrides["spec_file"] = str(pathlib.Path(args.spec).resolve())
    if args.ci_command:
        overrides["ci_command"] = args.ci_command
    if args.config:
        extra = json.loads(pathlib.Path(args.config).read_text(encoding="utf-8"))
        for key, value in extra.items():
            overrides[key] = value
    run.init(overrides)
    install_signal_handlers(run)
    return run.run()


def cmd_revert(args: argparse.Namespace) -> int:
    """
    回滚已合并到 main 的提交
    """
    run = engine.Run(pathlib.Path(args.repo).resolve(), args.task)
    run.load()
    return engine.EXIT_DONE if run.revert(args.sha, args.reason) == "reverted" else engine.EXIT_BLOCKED


def cmd_program(args: argparse.Namespace) -> int:
    """
    按负责人拆好的任务清单调度多个任务运行：前置任务合并 main 后才开工后续任务
    """
    repo = pathlib.Path(args.repo).resolve()
    plan = json.loads(pathlib.Path(args.plan).read_text(encoding="utf-8"))
    problems = program.validate_program(plan)
    if problems:
        sys.stderr.write("[NG] 任务清单不合法：\n- " + "\n- ".join(problems) + "\n")
        return engine.EXIT_CONFIG
    runner = program.Program(repo, plan)
    # 重新执行 program 即表示继续：清除上次喊停留下的标记
    (runner.dir / "STOP").unlink(missing_ok=True)
    (repo / support.STATE_DIR_NAME / "STOP").unlink(missing_ok=True)

    def on_signal(signum: int, _frame: Any) -> None:
        """
        项目调度被终止时先让全部任务运行停下
        """
        runner.stop_all()
        raise SystemExit(engine.EXIT_STOPPED)

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    return runner.run()


def cmd_reset(args: argparse.Namespace) -> int:
    """
    重置一次运行：计划与仓库现状冲突时，清除运行状态、worktree 与本地和远端的分支，之后可以重新 run 或让 program 重新调度
    """
    repo = pathlib.Path(args.repo).resolve()
    run_dir = runs_root(repo) / args.task
    state_path = run_dir / "state.json"
    if state_path.exists() and json.loads(state_path.read_text(encoding="utf-8")).get("run_state") == "DONE":
        sys.stderr.write(f"[NG] 运行 {args.task} 已合并 main，不能重置；需要撤回请用 revert\n")
        return engine.EXIT_CONFIG
    cmd_clean(args)
    task_branch = f"feature/{args.task}"
    coder_prefix = f"agents/feature/{args.task}-"
    branches = support.git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/feature/", "refs/heads/agents/feature/", check=False).split()
    removed: list[str] = []
    for branch in branches:
        if branch == task_branch or branch.startswith(coder_prefix):
            support.run_cmd(["git", "branch", "-D", branch], repo)
            support.run_cmd(["git", "push", "origin", "--delete", branch], repo)
            removed.append(branch)
    archived = ""
    if run_dir.exists():
        # 日志与报告是排查依据，移到 runs/_reset/ 归档而不是删除
        archive = runs_root(repo) / "_reset" / f"{args.task}-{time.strftime('%Y%m%d-%H%M%S')}"
        archive.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(run_dir), str(archive))
        archived = f"，原运行目录已归档到 {archive}"
    sys.stdout.write(f"[OK] 已重置 {args.task}，删除分支：{', '.join(removed) or '无'}{archived}\n")
    return engine.EXIT_DONE


def cmd_clean(args: argparse.Namespace) -> int:
    """
    清理已结束运行的 worktree，保留运行目录中的日志与报告
    """
    repo = pathlib.Path(args.repo).resolve()
    wt_root = repo / support.STATE_DIR_NAME / "wt" / args.task
    if wt_root.exists():
        for path in sorted(wt_root.iterdir()):
            support.run_cmd(["git", "worktree", "remove", "--force", str(path)], repo)
        shutil.rmtree(wt_root, ignore_errors=True)
    support.run_cmd(["git", "worktree", "prune"], repo)
    sys.stdout.write(f"[OK] 已清理 {args.task} 的 worktree\n")
    return engine.EXIT_DONE


def install_signal_handlers(run: engine.Run) -> None:
    """
    引擎被终止时先终止全部 Agent 进程组，避免留下孤儿进程
    """
    def on_signal(signum: int, _frame: Any) -> None:
        """
        写停止标记、终止 Agent 后退出
        """
        (run.run_dir / "STOP").write_text(f"signal {signum} {support.now_iso()}", encoding="utf-8")
        run.kill_all()
        raise SystemExit(engine.EXIT_STOPPED)

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)


def build_parser() -> argparse.ArgumentParser:
    """
    命令行参数定义
    """
    parser = argparse.ArgumentParser(description="charles-coding 编排引擎")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("run", "ship"):
        command = sub.add_parser(name)
        command.add_argument("--repo", required=True)
        command.add_argument("--task", required=True, help=f"任务 id，正则 {TASK_ID_PATTERN}，同时是集成分支名 agents/feature/<id>")
        command.add_argument("--title", default="")
        command.add_argument("--spec", default="", help="任务说明文件")
        command.add_argument("--ci-command", default="")
        command.add_argument("--mode", default="github", choices=["github", "local"], help="local 只用于测试与演练（bare 远端 + pre-receive 钩子）")
        command.add_argument("--config", default="", help="额外配置 JSON 文件，测试与演练用")
    run_cmd = sub.choices["run"]
    run_cmd.add_argument("--plan-doc", default="")
    run_cmd.add_argument("--single", action="store_true", help="单组员模式：1 个组员 + 1 个验证者，不设组长")
    run_cmd.add_argument("--change-type", default="new-feature", choices=["new-feature", "bugfix", "refactor"])
    run_cmd.add_argument("--concurrency", type=int, default=0)
    run_cmd.add_argument("--preset-plan", default="")
    run_cmd.add_argument("--stop-after", default="", choices=["", "tasks"])
    sub.choices["ship"].add_argument("--branch", required=True)
    for name in ("resume", "abort", "clean", "reset"):
        command = sub.add_parser(name)
        command.add_argument("--repo", required=True)
        command.add_argument("--task", required=True)
    sub.choices["resume"].add_argument("--note", default="", help="负责人给停下的组员的补充说明")
    for name in ("status", "stop"):
        command = sub.add_parser(name)
        command.add_argument("--repo", required=True)
        command.add_argument("--task", default="")
    program_cmd = sub.add_parser("program")
    program_cmd.add_argument("--repo", required=True)
    program_cmd.add_argument("--plan", required=True, help="负责人拆好的任务清单 JSON")
    watch = sub.add_parser("watch")
    watch.add_argument("--repo", required=True)
    watch.add_argument("--task", default="")
    watch.add_argument("--program", default="", help="跟踪整个项目而不是单个任务")
    watch.add_argument("--timeout", type=int, default=0, help="最长跟踪秒数，0 表示直到运行结束")
    revert = sub.add_parser("revert")
    revert.add_argument("--repo", required=True)
    revert.add_argument("--task", required=True)
    revert.add_argument("--sha", required=True)
    revert.add_argument("--reason", required=True)
    return parser


def main() -> int:
    """
    命令行入口
    """
    args = build_parser().parse_args()
    if args.cmd in ("run", "ship") and not re.match(TASK_ID_PATTERN, args.task):
        sys.stderr.write(f"[NG] 任务 id {args.task} 不合法：只允许小写字母、数字与连字符\n")
        return engine.EXIT_CONFIG
    handlers = {
        "run": cmd_run, "resume": cmd_resume, "status": cmd_status, "watch": cmd_watch, "stop": cmd_stop,
        "abort": cmd_abort, "ship": cmd_ship, "revert": cmd_revert, "clean": cmd_clean, "program": cmd_program, "reset": cmd_reset,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
