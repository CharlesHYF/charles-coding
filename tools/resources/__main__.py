"""B01 只读诊断入口。"""

import os
import sys
from pathlib import Path

from ..report import ArgumentError, Parser, emit
from .checks import MissingParser
from .resolve import PLANNING, SAMPLE, resolve


def main() -> int:
    """只允许本仓库规划或固定样本，不从清单切换到试用模式。"""
    parser = Parser(description="检查清单与依赖，不生成副本")
    parser.add_argument("--sample", action="store_true", help="单独检查隔离样本")
    try:
        args = parser.parse_args()
        if os.getenv("FORMAT", "json") not in ("json", "text"):
            raise ArgumentError("格式仅支持 text 或 json")
    except ArgumentError as exc:
        return emit(
            "resolve", {"result": "参数错误", "reason": str(exc)}, diagnostic=True
        )
    root = Path(__file__).resolve().parents[2]
    scope = PLANNING
    if args.sample:
        root = root / "tests/fixtures/b01"
        scope = SAMPLE
    try:
        plans = resolve(root, scope)
        row = {
            "result": "通过",
            "声明数": len(scope.minimum),
            "正式可安装数": 0,
            "计划": plans,
            "entries": len(plans),
            "declared": len(scope.minimum),
        }
    except MissingParser as exc:
        row = {"result": "阻塞", "reason": str(exc)}
    except (OSError, ValueError, RecursionError) as exc:
        row = {
            "result": "失败",
            "reason": exc.strerror if isinstance(exc, OSError) else str(exc),
        }
    label = "隔离样本" if args.sample else "M1.1 规划"
    row.update(scope=label, 范围=label)
    return emit("resolve", row, diagnostic=True)


if __name__ == "__main__":
    sys.exit(main())
