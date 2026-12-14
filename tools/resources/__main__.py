"""B01 只读诊断入口。"""

import argparse
import json
import sys
from pathlib import Path

from .checks import MissingParser
from .resolve import PLANNING, SAMPLE, resolve


def main() -> int:
    """只允许本仓库规划或固定样本，不从清单切换到试用模式。"""
    parser = argparse.ArgumentParser(description="检查清单与依赖，不生成副本")
    parser.add_argument("--sample", action="store_true", help="单独检查隔离样本")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    scope = PLANNING
    if args.sample:
        root = root / "tests/fixtures/b01"
        scope = SAMPLE
    try:
        plans = resolve(root, scope)
    except MissingParser as exc:
        print(f"阻塞 · {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"读取失败 · {exc.strerror}", file=sys.stderr)
        return 1
    except (ValueError, RecursionError) as exc:
        print(f"清单检查失败 · {exc}", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "范围": "隔离样本" if args.sample else "M1.1 规划",
                "声明数": len(scope.minimum),
                "正式可安装数": 0,
                "计划": plans,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
