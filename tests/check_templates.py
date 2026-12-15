"""生成各栈的独立临时工程并检查实际交付的钩子、脚本及文档
创建日期：2026-12-15
修改日期：2026-12-15
"""

import ast
import runpy
import subprocess
import tempfile
from pathlib import Path


def main() -> None:
    """汇总全部模板的错误，禁止空选区或漏检推送钩子"""
    entry = (
        Path(__file__).resolve().parents[1]
        / "skills/charles-init/scripts/shared/init/scaffold.py"
    )
    module = runpy.run_path(str(entry))
    failed = []
    with tempfile.TemporaryDirectory() as directory:
        for stack in module["STACKS"]:
            root = Path(directory) / stack
            module["scaffold"](root, stack, "example", True, True)
            hooks = sorted((root / ".githooks").glob("*"))
            scripts = sorted(root.rglob("*.sh"))
            if not scripts or root / ".githooks/pre-push" not in hooks:
                raise ValueError(f"{stack} 缺脚本或钩子")
            commit = root / ".githooks/commit-msg"
            ast.parse(commit.read_text(), filename=str(commit))
            hooks.remove(commit)
            for command in (
                ["shellcheck", "--severity=warning", *scripts, *hooks],
                ["make", "lint"],
            ):
                if subprocess.run(command, cwd=root, check=False).returncode:
                    failed.append((stack, str(command[0])))
            print(stack, len(scripts), len(hooks))
    if failed or not module["STACKS"]:
        raise SystemExit(f"未通过的模板检查 {failed}")


if __name__ == "__main__":
    main()
