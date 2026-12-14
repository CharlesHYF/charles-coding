#!/usr/bin/env bash
# 编排引擎与画图工具测试：单元测试与假 Agent 端到端测试，不调用任何模型与网络
# 创建日期：2026-12-01
# 修改日期：2026-12-01
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${REPO_ROOT}" || exit 1

# 测试会在临时目录建 git 仓库，需要可用的提交身份
export GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:-tester}"
export GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:-tester@example.com}"
export GIT_COMMITTER_NAME="${GIT_COMMITTER_NAME:-tester}"
export GIT_COMMITTER_EMAIL="${GIT_COMMITTER_EMAIL:-tester@example.com}"

status=0
python3 -m unittest discover -s tests/team -p 'test_*.py' || status=1
python3 -m unittest discover -s tests/graph -p 'test_*.py' || status=1
exit "${status}"
