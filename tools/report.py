"""M1.1 共用报告。退出类别由结论决定，Make 可以重新映射数值。"""

import argparse
import json
import os
import sys


class ArgumentError(ValueError):
    """参数不合法时在读取候选或取得写锁前退出。"""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ArgumentError("参数错误，请检查命令与选项")


def emit(operation: str, row: dict, *, diagnostic: bool = False) -> int:
    status = row["result"]
    code = {"通过": 0, "有差异": 0, "无变化": 0, "失败": 1, "阻塞": 2, "参数错误": 2}[
        status
    ]
    row.update(operation=operation, exit=code)
    row.setdefault("scope", "清单诊断" if diagnostic else "本地资源检查")
    row.setdefault("snapshot", "worktree")
    row.setdefault("base", row.get("head"))
    row.setdefault("recovery", "不适用")
    row.setdefault("reason", "")
    row.setdefault("attempts", 0 if status == "参数错误" else 1)
    row.setdefault("entries", None)
    row.setdefault("counts", {})
    row.setdefault("unverified", ["客户端安装", "宿主运行", "远端放行"])
    fmt = os.getenv("FORMAT")
    if fmt == "json" or (diagnostic and not fmt and not code):
        print(json.dumps(row, ensure_ascii=False, sort_keys=True))
        return code
    out = sys.stderr if diagnostic and code else sys.stdout
    print(
        f"{status} · {operation} · {row['scope']} · {row['snapshot']} {row['reason']}",
        file=out,
    )
    print(
        f"基点 {row['base'] or '未核实'} · 恢复 {row['recovery']} · 尝试 {row['attempts']} · 退出 {code}",
        file=out,
    )
    if row["entries"] == 0:
        print(f"{row.get('declared', 0)} 个规划入口，零个可安装包", file=out)
    elif row["entries"] is not None:
        print(f"实体 {row['entries']} · 声明 {row.get('declared', 0)}", file=out)
    if "required" in row:
        print(
            f"输入 {row.get('inputs', '未固定')} · 实跑 {row['ran']}/{row['required']} · 通过 {row['passed']} · 失败 {row['failed']} · 跳过 {row['skipped']} · 阻塞 {row['blocked']} · 未启动 {row['notStarted']}",
            file=out,
        )
    for name, item in row.get("groups", {}).items():
        print(
            name,
            item["result"],
            item.get("reason", ""),
            "尝试",
            item["attempts"],
            file=out,
        )
        for field in ("failed", "skipped", "blocked", "differences"):
            if item.get(field):
                print(field, json.dumps(item[field], ensure_ascii=False), file=out)
    for key in (
        "head",
        "commit",
        "tree",
        "batch",
        "origin",
        "notStartedGroups",
        "blockedGroups",
        "runner",
        "written",
        "planDigest",
        "contentDigest",
        "packages",
        "counts",
        "bodyDelta",
        "sizeDelta",
        "files",
        "approvalDigest",
        "untracked",
        "ignored",
        "计划",
        "unverified",
    ):
        if row.get(key) or row.get(key) == 0:
            print(key, json.dumps(row[key], ensure_ascii=False), file=out)
    return code
