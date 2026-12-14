#!/usr/bin/env bash
# 规范校验器安装器
# 创建日期：2026-09-21
# 修改日期：2026-12-02

set -uo pipefail

SKILL_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TEMPLATE="${SKILL_ROOT}/templates/project-template"

# 用法：install-check.sh [项目路径] [--github]；项目路径缺省为当前目录
TARGET="."
WITH_GITHUB=0
for arg in "$@"; do
	case "${arg}" in
		--github) WITH_GITHUB=1 ;;
		-h | --help)
			echo "用法: install-check.sh [项目路径] [--github]"
			echo "  --github  同时接入 GitHub 合并条件：CI 汇总 job ci、独立验证 workflow 与证据校验脚本"
			exit 0
			;;
		*) TARGET="${arg}" ;;
	esac
done

if [ ! -d "${TARGET}" ]; then
	echo "[NG] 目标目录不存在: ${TARGET}"
	exit 1
fi

TARGET="$(cd "${TARGET}" && pwd)"
echo "=== 安装 charles-coding 规范校验器 -> ${TARGET} ==="

IS_GIT=0
if git -C "${TARGET}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
	IS_GIT=1
fi

mkdir -p "${TARGET}/scripts/hooks"

# 校验器本体：已存在则覆盖，保持与 skill 同版本
cp "${SKILL_ROOT}/tools/check.sh" "${TARGET}/scripts/check.sh"
chmod +x "${TARGET}/scripts/check.sh"
echo "  [OK] scripts/check.sh"

# 测试入口：make verify 依赖它；项目已有同名脚本时不覆盖
if [ ! -f "${TARGET}/scripts/test.sh" ]; then
	cp "${TEMPLATE}/scripts/test.sh" "${TARGET}/scripts/test.sh"
	chmod +x "${TARGET}/scripts/test.sh"
	echo "  [OK] scripts/test.sh（按构建文件识别生态执行测试；没有任何测试时失败）"
else
	echo "  [SKIP] scripts/test.sh 已存在，未改动"
fi

# pre-push 钩子：老项目推主干也只查本次推送的改动，推其它分支跑增量
cp "${TEMPLATE}/scripts/hooks/pre-push" "${TARGET}/scripts/hooks/pre-push"
sed -e 's/^TRUNK_SCOPE="all"$/TRUNK_SCOPE="changed"/' "${TARGET}/scripts/hooks/pre-push" > "${TARGET}/scripts/hooks/pre-push.new"
mv "${TARGET}/scripts/hooks/pre-push.new" "${TARGET}/scripts/hooks/pre-push"
chmod +x "${TARGET}/scripts/hooks/pre-push"
echo "  [OK] scripts/hooks/pre-push"

# 豁免清单：首次安装才写，不覆盖项目已有配置
if [ ! -f "${TARGET}/.checkignore" ]; then
	cat > "${TARGET}/.checkignore" <<'IGNORE'
# 每行一个路径片段，命中的文件跳过全部规范检查
# 用于文档里的反例、测试 fixture、第三方拷贝进来的代码
IGNORE
	echo "  [OK] .checkignore（已创建空清单）"
fi

# 模块访问边界：首次安装才写
if [ ! -f "${TARGET}/.import-boundaries" ]; then
	cp "${TEMPLATE}/.import-boundaries" "${TARGET}/.import-boundaries"
	echo "  [OK] .import-boundaries（已创建示例，按项目实际填写）"
fi

# make 目标：没有 Makefile 时创建；已有 Makefile 只追加缺失的目标，不改项目原有目标
if [ ! -f "${TARGET}/Makefile" ]; then
	cat > "${TARGET}/Makefile" <<'MK'
# 规范校验与测试的命令入口
# 创建日期：2026-09-21
# 修改日期：2026-12-02

.PHONY: lint lint-all verify verify-all check

lint: ## 规范校验（只查本次改动）
	bash scripts/check.sh --changed

lint-all: ## 规范校验（全量）
	bash scripts/check.sh --all

check: ## 运行测试
	bash scripts/test.sh

verify: ## 交付闸门（增量规范校验 + 测试）
	bash scripts/check.sh --changed
	bash scripts/test.sh

verify-all: ## 全量闸门（全量规范校验 + 测试）
	bash scripts/check.sh --all
	bash scripts/test.sh
MK
	echo "  [OK] Makefile（已创建）"
elif ! grep -q '^verify:' "${TARGET}/Makefile"; then
	cat >> "${TARGET}/Makefile" <<'MK'

.PHONY: lint lint-all verify verify-all

lint: ## 规范校验（只查本次改动）
	bash scripts/check.sh --changed

lint-all: ## 规范校验（全量）
	bash scripts/check.sh --all

verify: ## 交付闸门（增量规范校验 + 测试）
	bash scripts/check.sh --changed
	bash scripts/test.sh

verify-all: ## 全量闸门（全量规范校验 + 测试）
	bash scripts/check.sh --all
	bash scripts/test.sh
MK
	echo "  [OK] Makefile（已追加 lint/verify 目标）"
elif ! grep -q '^ci:' "${TARGET}/Makefile"; then
	# 项目原有的 verify 不一定是增量校验加测试，团队模式的 CI 闸门改用独立的 ci 目标
	cat >> "${TARGET}/Makefile" <<'MK'

.PHONY: ci

ci: ## 团队模式的 CI 闸门（增量规范校验 + 测试），不改项目原有的 verify
	bash scripts/check.sh --changed
	bash scripts/test.sh
MK
	echo "  [OK] Makefile 已有 verify 目标，未改动；已追加 ci 目标"
	echo "  [WARN] 团队模式请用 --ci-command \"make ci\"，并写进 AGENTS.md"
else
	echo "  [SKIP] Makefile 已有 verify 与 ci 目标，未改动"
fi

# 钩子路径：项目已有钩子管理（husky、lefthook、pre-commit 或自定义 hooksPath）时不改，避免原有钩子静默失效
if [ "${IS_GIT}" = "1" ]; then
	current_hooks="$(git -C "${TARGET}" config --get core.hooksPath || true)"
	existing_manager=""
	if [ -n "${current_hooks}" ] && [ "${current_hooks}" != "scripts/hooks" ]; then
		existing_manager="core.hooksPath=${current_hooks}"
	else
		for marker in .husky lefthook.yml .lefthook.yml .pre-commit-config.yaml; do
			if [ -e "${TARGET}/${marker}" ]; then
				existing_manager="${marker}"
				break
			fi
		done
	fi
	if [ -n "${existing_manager}" ]; then
		echo "  [WARN] 项目已有钩子配置（${existing_manager}），未改 core.hooksPath"
		echo "         需要推送前校验时，在原有 pre-push 里调用 scripts/hooks/pre-push"
	else
		git -C "${TARGET}" config core.hooksPath scripts/hooks
		echo "  [OK] git config core.hooksPath = scripts/hooks"
	fi
else
	echo "  [WARN] ${TARGET} 不是 git 仓库，跳过钩子安装"
fi

# 默认分支：远端 HEAD 指向的分支，其次看本地有没有 main、master
detect_base_branch() {
	local head
	head="$(git -C "${TARGET}" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || true)"
	if [ -n "${head}" ]; then
		echo "${head#origin/}"
		return
	fi
	for name in main master; do
		if git -C "${TARGET}" rev-parse --verify --quiet "refs/heads/${name}" >/dev/null; then
			echo "${name}"
			return
		fi
	done
	echo "main"
}

# 已有 workflow 里是否有名为 ci 的 job（job 键名或 name 为 ci）
has_ci_job() {
	local file
	for file in "${TARGET}"/.github/workflows/*.yml "${TARGET}"/.github/workflows/*.yaml; do
		if [ -f "${file}" ] && grep -Eq '^  ci:[[:space:]]*$|^    name:[[:space:]]*ci[[:space:]]*$' "${file}"; then
			return 0
		fi
	done
	return 1
}

# 模板 workflow 写的是 main，按项目默认分支替换
use_base_branch() {
	local file="$1" base="$2"
	if [ "${base}" = "main" ]; then
		return
	fi
	sed -e "s#^\(      - \)main\$#\1${base}#" -e "s#refs/heads/main#refs/heads/${base}#g" -e "s#origin/main#origin/${base}#g" "${file}" > "${file}.new"
	mv "${file}.new" "${file}"
}

if [ "${WITH_GITHUB}" = "1" ]; then
	if [ "${IS_GIT}" != "1" ]; then
		echo "[NG] --github 需要在 git 仓库中执行"
		exit 1
	fi
	BASE="$(detect_base_branch)"
	echo "--- GitHub 合并条件（默认分支 ${BASE}）---"
	mkdir -p "${TARGET}/.github/workflows" "${TARGET}/.github/scripts"
	cp "${TEMPLATE}/.github/scripts/check_verification.py" "${TARGET}/.github/scripts/check_verification.py"
	echo "  [OK] .github/scripts/check_verification.py"
	cp "${TEMPLATE}/.github/workflows/independent-verification.yml" "${TARGET}/.github/workflows/independent-verification.yml"
	use_base_branch "${TARGET}/.github/workflows/independent-verification.yml" "${BASE}"
	echo "  [OK] .github/workflows/independent-verification.yml"
	if has_ci_job; then
		echo "  [SKIP] 已有名为 ci 的 job，作为 required check 使用；确认它汇总了全部检查且在 PR 上运行"
	elif [ -f "${TARGET}/.github/workflows/verify.yml" ]; then
		echo "  [WARN] 已有 .github/workflows/verify.yml 但没有名为 ci 的 job，未覆盖；请给它加一个汇总全部 job 的 ci job"
	else
		cp "${TEMPLATE}/.github/workflows/verify.yml" "${TARGET}/.github/workflows/verify.yml"
		sed -e 's/^  TRUNK_SCOPE: all$/  TRUNK_SCOPE: changed/' "${TARGET}/.github/workflows/verify.yml" > "${TARGET}/.github/workflows/verify.yml.new"
		mv "${TARGET}/.github/workflows/verify.yml.new" "${TARGET}/.github/workflows/verify.yml"
		use_base_branch "${TARGET}/.github/workflows/verify.yml" "${BASE}"
		echo "  [OK] .github/workflows/verify.yml（汇总 job ci：规范校验 + 提交信息扫描 + 测试；主干 push 只查本次改动）"
		for file in "${TARGET}"/.github/workflows/*.yml "${TARGET}"/.github/workflows/*.yaml; do
			case "${file}" in
				*/verify.yml | */independent-verification.yml) ;;
				*) [ -f "${file}" ] && echo "  [WARN] 原有 workflow $(basename "${file}") 不在 ci 汇总范围内，需要时加进 verify.yml 的 ci.needs" ;;
			esac
		done
	fi
	echo "  下一步：提交以上文件后执行 tools/team/setup_github.sh <owner/name> --apply（需要公开仓库或 GitHub Pro）"
fi

echo "==============================="
echo "[OK] 安装完成。下一步："
echo "  1. bash scripts/check.sh --all > baseline.txt   记录存量违规基线"
echo "  2. make verify                                  确认增量闸门可用（没有测试时会失败，先补测试）"
