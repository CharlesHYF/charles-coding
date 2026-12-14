#!/usr/bin/env bash
# 检查或配置 GitHub 仓库默认分支（main 或 master）的合并条件 ruleset
# 创建日期：2026-12-01
# 修改日期：2026-12-02
set -euo pipefail

# 用法：setup_github.sh <owner/name> --check | --apply
REPO="${1:-}"
ACTION="${2:---check}"
HERE="$(cd "$(dirname "$0")" && pwd)"
RULESET_NAME="charles-coding-merge-conditions"

if [ -z "${REPO}" ]; then
	echo "用法: setup_github.sh <owner/name> --check | --apply" >&2
	exit 2
fi

visibility="$(gh api "repos/${REPO}" -q .visibility)"
# ruleset 的条件是 ~DEFAULT_BRANCH，老项目的默认分支可能是 master
BASE="$(gh api "repos/${REPO}" -q .default_branch)"
echo "仓库可见性：${visibility}，默认分支：${BASE}"

# 检查默认分支上生效的规则是否满足合并条件
check_rules() {
	local types contexts missing=""
	if ! types="$(gh api "repos/${REPO}/rules/branches/${BASE}" --jq '[.[].type] | join(" ")' 2>&1)"; then
		echo "[NG] 无法读取 ${BASE} 的规则：${types}"
		return 1
	fi
	contexts="$(gh api "repos/${REPO}/rules/branches/${BASE}" --jq '[.[] | select(.type=="required_status_checks") | .parameters.required_status_checks[].context] | join(" ")')"
	for rule_type in pull_request non_fast_forward deletion required_status_checks; do
		case " ${types} " in
			*" ${rule_type} "*) ;;
			*) missing="${missing} ${rule_type}" ;;
		esac
	done
	for context in ci independent-verification; do
		case " ${contexts} " in
			*" ${context} "*) ;;
			*) missing="${missing} check:${context}" ;;
		esac
	done
	if [ -n "${missing}" ]; then
		echo "[NG] ${BASE} 缺少合并条件：${missing}"
		return 1
	fi
	echo "[OK] ${BASE} 的合并条件已由 ruleset 强制"
	return 0
}

case "${ACTION}" in
	--check)
		check_rules
		;;
	--apply)
		existing="$(gh api "repos/${REPO}/rulesets" -q ".[] | select(.name==\"${RULESET_NAME}\") | .id")"
		if [ -n "${existing}" ]; then
			gh api -X PUT "repos/${REPO}/rulesets/${existing}" --input "${HERE}/ruleset-main.json" -q '"已更新 ruleset \(.id)"'
		elif ! gh api -X POST "repos/${REPO}/rulesets" --input "${HERE}/ruleset-main.json" -q '"已创建 ruleset \(.id)"'; then
			echo "[NG] 创建 ruleset 失败；免费账号的私有仓库不能使用 ruleset，需要公开仓库或升级 GitHub Pro" >&2
			exit 1
		fi
		# 合并方式只留 squash，与 ruleset 的 allowed_merge_methods 一致；PR 合并后自动删除任务分支
		gh api -X PATCH "repos/${REPO}" -F allow_squash_merge=true -F allow_merge_commit=false -F allow_rebase_merge=false -F delete_branch_on_merge=true -q '"合并方式：squash=\(.allow_squash_merge) merge=\(.allow_merge_commit) rebase=\(.allow_rebase_merge)，合并后删除分支=\(.delete_branch_on_merge)"'
		check_rules
		;;
	*)
		echo "未知参数 ${ACTION}，只支持 --check 或 --apply" >&2
		exit 2
		;;
esac
