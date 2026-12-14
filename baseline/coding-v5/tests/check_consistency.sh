#!/usr/bin/env bash
# 多处同源规则一致性自检
# 创建日期：2026-08-31
# 修改日期：2026-12-01

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${REPO_ROOT}" || exit 1

SKILL="skills/charles-coding/SKILL.md"
README="README.md"
AGENTS="templates/project-template/AGENTS.md"
MAKEFILE="templates/project-template/Makefile"
CHECK_SH="tools/check.sh"
CHECK_SH_TEMPLATE="templates/project-template/scripts/check.sh"
ARCHITECTURE="skills/charles-coding/standards/rules/architecture.md"
COLLABORATION="skills/charles-coding/standards/rules/collaboration.md"
REPORTING="skills/charles-coding/standards/rules/reporting.md"
TEXT="skills/charles-coding/standards/rules/text.md"
PROCESS="skills/charles-coding/standards/rules/process.md"
VUE="skills/charles-coding/standards/stacks/vue.md"

REPORTING_STATUS_WORDS=("已完成" "部分完成" "未开始" "进行中" "已验证" "未验证" "失败" "跳过" "阻塞" "未确认")
REPORTING_WORKFLOWS=(
	"skills/charles-coding/playbooks/new-project.md"
	"skills/charles-coding/playbooks/legacy-project.md"
	"skills/charles-coding/playbooks/new-feature.md"
	"skills/charles-coding/playbooks/bugfix.md"
	"skills/charles-coding/playbooks/refactor.md"
	"skills/charles-coding/playbooks/review.md"
)

PASS_COUNT=0
FAIL_COUNT=0

pass() {
	echo "  [PASS] $1"
	PASS_COUNT=$((PASS_COUNT + 1))
}

fail() {
	echo "  [FAIL] $1"
	FAIL_COUNT=$((FAIL_COUNT + 1))
}

# 断言文件包含指定子串
expect_in_file() {
	local file="$1"
	local needle="$2"
	local label="$3"

	if grep -qF -- "${needle}" "${file}"; then
		pass "${label}"
	else
		fail "${label} -- ${file} 中未找到: ${needle}"
	fi
}

echo "=== 一致性自检 ==="

# 一、版本号：SKILL.md metadata 与 README badge 必须一致
SKILL_VERSION=$(grep -m1 '^[[:space:]]*version:' "${SKILL}" | awk '{print $2}' | tr -d '"')
README_VERSION=$(grep -oE 'version-[0-9.]+-blue' "${README}" | head -1 | sed 's/version-//;s/-blue//')

if [ -n "${SKILL_VERSION}" ] && [ "${SKILL_VERSION}" = "${README_VERSION}" ]; then
	pass "版本号一致: ${SKILL_VERSION}"
else
	fail "版本号漂移: SKILL.md=${SKILL_VERSION} README badge=${README_VERSION}"
fi

# 二、注释篇幅上限：以 check.sh 的常量为准，文档三处必须引用同一数值
MAX_LINES=$(grep -m1 'MAX_COMMENT_BODY_LINES=' "${CHECK_SH}" | cut -d= -f2)

if [ -z "${MAX_LINES}" ]; then
	fail "check.sh 中未找到 MAX_COMMENT_BODY_LINES"
else
	expect_in_file "${TEXT}" "不得超过 ${MAX_LINES} 行" "篇幅上限 ${MAX_LINES} 行已写入 text.md"
	expect_in_file "${AGENTS}" "硬上限 ${MAX_LINES} 行" "篇幅上限 ${MAX_LINES} 行已写入 AGENTS.md"
	expect_in_file "${README}" "硬上限 ${MAX_LINES} 行" "篇幅上限 ${MAX_LINES} 行已写入 README.md"
fi

# 三、lint 范围描述串：四处必须逐字一致
LINT_SCOPE="禁用字符/文件头/注释语法/注释篇幅/注释黑话/必需文件/命名/模块边界/样式注释/import 排版/测试位置/压测/集合写法/类型注解/错误处理"

expect_in_file "${CHECK_SH}" "${LINT_SCOPE}" "lint 范围串在 check.sh"
expect_in_file "${AGENTS}" "${LINT_SCOPE}" "lint 范围串在 AGENTS.md"
expect_in_file "${MAKEFILE}" "${LINT_SCOPE}" "lint 范围串在 Makefile"
expect_in_file "${README}" "${LINT_SCOPE}" "lint 范围串在 README.md"

# 四、规范模块必须可发现，项目模板必须内联关键边界
expect_in_file "${SKILL}" "rules/architecture.md" "架构与代码组织模块已接入 SKILL.md"
expect_in_file "${SKILL}" "rules/collaboration.md" "协作与交流模块已接入 SKILL.md"
expect_in_file "${SKILL}" "rules/process.md" "流程模块已接入 SKILL.md"
expect_in_file "${ARCHITECTURE}" "所有新写和修改的源码都必须遵守本规范" "代码编写与组织规范默认适用"
expect_in_file "${AGENTS}" "## 6. 代码编写与组织规范" "AGENTS.md 已内联代码编写与组织规则"
expect_in_file "${COLLABORATION}" "keep-coding-instructions: true" "Output Style 保留编码指令"
expect_in_file "${COLLABORATION}" "一等公民" "开发交流分册包含抽象表达改写"
expect_in_file "${VUE}" '### `<script setup>` 内部顺序' "Vue 分册包含脚本排列顺序"

# 四之一、汇报状态词与入口必须同时活在规则、模板和工作流里
for status_word in "${REPORTING_STATUS_WORDS[@]}"; do
	expect_in_file "${REPORTING}" "${status_word}" "汇报状态词 ${status_word} 已写入 reporting.md"
	expect_in_file "${AGENTS}" "${status_word}" "汇报状态词 ${status_word} 已内联进 AGENTS.md"
done

expect_in_file "${SKILL}" "rules/reporting.md" "汇报模块已接入 SKILL.md"

for workflow_skill in "${REPORTING_WORKFLOWS[@]}"; do
	expect_in_file "${workflow_skill}" "rules/reporting.md" "结果汇报模板已接入 ${workflow_skill}"
done

# 四之二、变更类型闸门必须同时活在流程模块与项目模板里(子 agent 只认它直接读到的文件)
GATE_ROWS=("新模块 / 新功能" "需求变更" "Bug 修复" "重构" "依赖升级")

for gate_row in "${GATE_ROWS[@]}"; do
	expect_in_file "${PROCESS}" "${gate_row}" "闸门表含 ${gate_row} (process.md)"
	expect_in_file "${AGENTS}" "${gate_row}" "闸门表含 ${gate_row} (AGENTS.md)"
done

expect_in_file "${PROCESS}" "先写一个能稳定复现该 Bug 的测试" "Bug 修复要求复现测试(process.md)"
expect_in_file "${AGENTS}" "先写复现测试并确认它失败" "Bug 修复要求复现测试(AGENTS.md)"

# 四之三、单一入口原则必须同时活在架构模块、模板 AGENTS 与边界配置示例里
expect_in_file "${ARCHITECTURE}" "## 单一入口原则" "单一入口原则已写入架构模块"
expect_in_file "${AGENTS}" "单一入口" "单一入口原则已内联进 AGENTS.md"
expect_in_file "templates/project-template/.import-boundaries" "受保护模块路径片段" "模块边界配置示例存在"

# 四之三之二、样式禁注释与 import 排版必须同时活在分册与项目模板里
expect_in_file "skills/charles-coding/standards/languages/html-css.md" "## CSS 里不写注释" "CSS 禁注释已写入分册"
expect_in_file "skills/charles-coding/standards/stacks/vue.md" "块不写注释" "style 块禁注释已写入 Vue 分册"
expect_in_file "${AGENTS}" "样式不写注释" "CSS 禁注释已内联进 AGENTS.md"
expect_in_file "skills/charles-coding/standards/languages/javascript-typescript.md" "## import 排版" "import 排版已写入分册"
expect_in_file "${AGENTS}" "import 排版" "import 排版已内联进 AGENTS.md"
expect_in_file "skills/charles-coding/standards/rules/common.md" "## 元素与空行排版" "元素排版规则已写入通用模块"

# 四之三之三、本轮规则必须同时活在分册与项目模板里
expect_in_file "skills/charles-coding/standards/domains/testing.md" "## 测试代码位置" "测试代码位置已写入测试分册"
expect_in_file "${AGENTS}" "集中放所在应用的 \`tests/\`" "测试代码位置已内联进 AGENTS.md"
STRESS_DOCS=(
	"skills/charles-coding/standards/domains/testing.md"
	"${AGENTS}"
	"${PROCESS}"
	"${SKILL}"
	"${README}"
)

for stress_doc in "${STRESS_DOCS[@]}"; do
	expect_in_file "${stress_doc}" "新增或改动对外接口、写操作、批量导入导出时必须提供压测脚本和压测报告" "压测适用范围已写入 ${stress_doc}"
	expect_in_file "${stress_doc}" "test_cases/stress/report.md" "压测报告位置已写入 ${stress_doc}"
	expect_in_file "${stress_doc}" "test_cases/stress/README.md" "压测豁免说明位置已写入 ${stress_doc}"
	expect_in_file "${stress_doc}" "压测：不适用" "压测不适用声明已写入 ${stress_doc}"
done

expect_in_file "skills/charles-coding/standards/rules/git.md" "## 提交粒度" "提交粒度已写入 Git 模块"
expect_in_file "${AGENTS}" "提交粒度" "提交粒度已内联进 AGENTS.md"
expect_in_file "${TEXT}" "禁止用 \`--\` 追加功能说明" "文件头描述粒度已写入文本模块"
expect_in_file "${AGENTS}" "禁止用 \`--\` 追加功能说明" "文件头描述粒度已内联进 AGENTS.md"
expect_in_file "skills/charles-coding/standards/stacks/vue.md" "## 常量（constants）" "常量规范已写入 Vue 分册"
expect_in_file "skills/charles-coding/standards/stacks/vue.md" "## 全局组件注册" "全局组件注册已写入 Vue 分册"
expect_in_file "${REPORTING}" "## 分析输出格式" "分析输出格式已归入汇报模块"
expect_in_file "${COLLABORATION}" "reporting.md" "协作模块已引用汇报模块"

# 四之三之五、集合处理写法与 Python 类型注解必须同时活在通用模块、语言分册、红线与项目模板里
COLLECTION_DOCS=(
	"skills/charles-coding/standards/rules/common.md"
	"skills/charles-coding/standards/languages/python.md"
	"skills/charles-coding/standards/languages/java.md"
	"skills/charles-coding/standards/languages/kotlin.md"
	"skills/charles-coding/standards/languages/javascript-typescript.md"
	"skills/charles-coding/standards/languages/go.md"
	"skills/charles-coding/standards/languages/rust.md"
)

for collection_doc in "${COLLECTION_DOCS[@]}"; do
	expect_in_file "${collection_doc}" "## 集合处理写法" "集合处理写法已写入 ${collection_doc}"
done

expect_in_file "${SKILL}" "集合处理一律显式循环" "集合处理写法已进入交付红线"
expect_in_file "${AGENTS}" "集合处理一律显式循环" "集合处理写法已内联进 AGENTS.md"
expect_in_file "skills/charles-coding/standards/languages/python.md" '没有返回值写 `-> None`' "Python 类型注解已写入分册"
expect_in_file "${AGENTS}" '没有返回值写 `-> None`' "Python 类型注解已内联进 AGENTS.md"
expect_in_file "templates/project-template/pyproject.toml" '"PERF401"' "Ruff 反向规则已写进脚手架 ignore"
expect_in_file "templates/project-template/eslint.config.js" '"no-nested-ternary"' "嵌套三元已写进脚手架 ESLint"

# 四之三之六、Rust 支持必须同时活在分册、测试分册与脚手架里
expect_in_file "skills/charles-coding/standards/languages/rust.md" "cargo clippy --all-targets -- -D warnings" "Rust 交付闸门已写入分册"
expect_in_file "skills/charles-coding/standards/domains/testing.md" "Rust：\`tests/\`" "Rust 测试位置已写入测试分册"
expect_in_file "skills/charles-coding/standards/languages/rust.md" "#[cfg(test)] mod tests" "Rust 内联单元测试约定已写入分册"
expect_in_file "skills/charles-coding/standards/rules/common.md" "Rust 例外" "Rust 迭代器链例外已写入通用模块"
expect_in_file "templates/project-template/.editorconfig" "rs}]" "Rust 缩进已写进脚手架 .editorconfig"
expect_in_file "templates/project-template/scripts/test.sh" "cargo clippy --all-targets -- -D warnings" "Rust 闸门已写进脚手架 test.sh"
expect_in_file "templates/project-template/.github/workflows/verify.yml" "hashFiles('Cargo.toml')" "Rust 工具链已写进脚手架 CI"
expect_in_file "templates/project-template/.gitignore" "target/" "Rust 构建产物已写进脚手架 .gitignore"

# 四之三之七、项目目录结构：架构模块定约定，语言与技术栈分册、测试与流程模块、校验器同源引用
expect_in_file "${ARCHITECTURE}" "## 项目目录结构" "项目目录结构已写入架构模块"
expect_in_file "${ARCHITECTURE}" "apps/<应用名>/" "多应用目录 apps/ 已写入架构模块"
expect_in_file "${ARCHITECTURE}" "packages/<库名>/" "共享库目录 packages/ 已写入架构模块"
STRUCTURE_DOCS=(
	"skills/charles-coding/standards/languages/go.md"
	"skills/charles-coding/standards/languages/python.md"
	"skills/charles-coding/standards/languages/java.md"
	"skills/charles-coding/standards/languages/kotlin.md"
	"skills/charles-coding/standards/languages/rust.md"
	"skills/charles-coding/standards/languages/javascript-typescript.md"
	"skills/charles-coding/standards/stacks/vue.md"
	"skills/charles-coding/standards/stacks/react.md"
	"skills/charles-coding/standards/stacks/web.md"
	"skills/charles-coding/standards/stacks/nodejs.md"
)

for structure_doc in "${STRUCTURE_DOCS[@]}"; do
	expect_in_file "${structure_doc}" "apps/<应用名>/" "多应用目录约定已写入 ${structure_doc}"
	expect_in_file "${structure_doc}" "architecture.md#项目目录结构" "${structure_doc} 已引用项目目录结构"
done

for layout_doc in "skills/charles-coding/standards/domains/testing.md" "templates/project-template/test_cases/README.md"; do
	expect_in_file "${layout_doc}" "<应用名>" "用例按应用名分组已写入 ${layout_doc}"
done

expect_in_file "${PROCESS}" "docs/modules/<应用名>/<模块名>.md" "模块文档按应用名分组已写入 process.md"
expect_in_file "${PROCESS}" "test_cases/<应用名>/<类型>/x.md" "用例按应用名分组已写入 process.md"
expect_in_file "templates/module-doc.md" "docs/modules/<应用名>/<模块名>.md" "模块文档按应用名分组已写入模块文档模板"
expect_in_file "${CHECK_SH}" "test_cases/<应用名>/<测试类型>/x.md" "check.sh 检查三按应用名校验用例层级"
expect_in_file "${CHECK_SH}" "测试集中放所在应用的 tests/" "check.sh 检查十一提示所在应用的 tests/"
expect_in_file "${PROCESS}" "测试代码集中放所在应用的 \`tests/\`" "process.md 测试位置与检查十一同源"
expect_in_file "templates/project-template/scripts/test.sh" "apps/*/" "脚手架 test.sh 遍历 apps/*/"
expect_in_file "templates/project-template/scripts/test.sh" "packages/*/" "脚手架 test.sh 遍历共享库 packages/*/"
expect_in_file "templates/project-template/scripts/dev.sh" "apps/*/" "脚手架 dev.sh 遍历 apps/*/"

# 写死的 backend/frontend 目录不得回到入口、角色、playbook、规范分册、模板与校验器
HARDCODED_LAYOUT_HITS=$(grep -rlE '(^|[^[:alnum:]_-])(frontend|backend)/' \
	skills/charles-coding templates "${CHECK_SH}" README.md 2>/dev/null || true)

if [ -z "${HARDCODED_LAYOUT_HITS}" ]; then
	pass "规范分册、模板与校验器无写死的 backend/frontend 目录"
else
	fail "仍有写死的 backend/frontend 目录: $(printf '%s' "${HARDCODED_LAYOUT_HITS}" | tr '\n' ' ')"
fi

# 四之三之四、规范分册的文件头不得带前缀标签(md 不进 check.sh 扫描范围,靠这条兜底)
LABEL_HITS=$(grep -rlE '^(作用|文件作用|文件用途|文件说明)[:：]' skills/ templates/ 2>/dev/null || true)

if [ -z "${LABEL_HITS}" ]; then
	pass "分册文件头无前缀标签"
else
	fail "分册文件头带了前缀标签: $(printf '%s' "${LABEL_HITS}" | tr '\n' ' ')"
fi

# 四之四、check.sh 与模板里的副本必须逐字一致
if diff -q "${CHECK_SH}" "${CHECK_SH_TEMPLATE}" >/dev/null 2>&1; then
	pass "check.sh 与模板副本一致"
else
	fail "check.sh 与模板副本不一致: ${CHECK_SH} vs ${CHECK_SH_TEMPLATE}"
fi

# 五、检查项编号：check.sh 里 [k/N] 的 N 必须统一，且 k 覆盖 1..N 不重不漏
LABEL_TOTALS=$(grep -oE '\[[0-9]+/[0-9]+\]' "${CHECK_SH}" | cut -d/ -f2 | tr -d ']' | sort -u)
LABEL_TOTAL_COUNT=$(echo "${LABEL_TOTALS}" | wc -l | tr -d ' ')

if [ "${LABEL_TOTAL_COUNT}" -ne 1 ]; then
	fail "check.sh 检查编号分母不统一: $(echo "${LABEL_TOTALS}" | tr '\n' ' ')"
else
	EXPECTED_SEQ=$(seq 1 "${LABEL_TOTALS}")
	ACTUAL_SEQ=$(grep -oE '\[[0-9]+/[0-9]+\]' "${CHECK_SH}" | cut -d/ -f1 | tr -d '[' | sort -n -u)

	if [ "${EXPECTED_SEQ}" = "${ACTUAL_SEQ}" ]; then
		pass "检查编号连续覆盖 1..${LABEL_TOTALS}"
	else
		fail "检查编号不连续: 期望 1..${LABEL_TOTALS}，实际 $(echo "${ACTUAL_SEQ}" | tr '\n' ' ')"
	fi
fi

# 六、文件头模板：SKILL.md / AGENTS.md 与各语言分册都必须含全角冒号的日期模板
HEADER_FILES=(
	"${SKILL}"
	"${AGENTS}"
	"skills/charles-coding/standards/languages/java.md"
	"skills/charles-coding/standards/languages/go.md"
	"skills/charles-coding/standards/languages/python.md"
	"skills/charles-coding/standards/languages/kotlin.md"
	"skills/charles-coding/standards/languages/sql.md"
	"skills/charles-coding/standards/languages/javascript-typescript.md"
	"skills/charles-coding/standards/languages/html-css.md"
	"skills/charles-coding/standards/languages/rust.md"
	"skills/charles-coding/standards/stacks/react.md"
	"skills/charles-coding/standards/stacks/vue.md"
	"skills/charles-coding/standards/stacks/android.md"
	"skills/charles-coding/standards/stacks/nodejs.md"
	"skills/charles-coding/standards/domains/ai-ml.md"
	"${TEXT}"
	"${ARCHITECTURE}"
	"${COLLABORATION}"
	"${REPORTING}"
)

for header_file in "${HEADER_FILES[@]}"; do
	expect_in_file "${header_file}" "创建日期：" "文件头模板(全角冒号)在 ${header_file}"
done

# 七、注释黑话词表：check.sh 里的词表(码点书写)必须逐词出现在 comments.md 的禁用词清单里
JARGON_WORDS=$(grep -m1 '^FORBIDDEN_JARGON_PATTERN=' "${CHECK_SH}" | cut -d"'" -f2 \
	| perl -CSD -pe 's/\\x\{([0-9a-f]+)\}/chr(hex($1))/ge' | tr '|' '\n')
JARGON_COUNT=$(printf '%s\n' "${JARGON_WORDS}" | grep -c . | tr -d ' ')
JARGON_MISS=""

while IFS= read -r jargon_word; do

	if [ -z "${jargon_word}" ]; then
		continue
	fi

	if ! grep -qF -- "${jargon_word}" "${TEXT}"; then
		JARGON_MISS="${JARGON_MISS} ${jargon_word}"
	fi

done <<< "${JARGON_WORDS}"

if [ "${JARGON_COUNT}" -gt 0 ] && [ -z "${JARGON_MISS}" ]; then
	pass "注释黑话词表与 text.md 同源(${JARGON_COUNT} 词)"
else
	fail "注释黑话词表与 text.md 不同源，缺失:${JARGON_MISS}"
fi

# 八、仓库自身不得含被禁字符(与 check.sh 检查一同源的三条 perl 规则)
FORBIDDEN_HITS=$(git ls-files | grep -vE '\.(png|jpe?g|gif|webp|ico|svg|pdf|zip|gz|tar|jar|woff2?|ttf|eot|lock)$' | while IFS= read -r tracked_file; do
	perl -CSD -ne 'print "'"${tracked_file}"' L$.: $_" if /[\x{2018}\x{2019}\x{201c}\x{201d}\x{300c}-\x{300f}\x{ff02}\x{ff07}\x{2010}-\x{2015}\x{2212}\x{2e3a}\x{2e3b}\x{ff0d}\x{1F300}-\x{1FAFF}\x{1F1E6}-\x{1F1FF}\x{FE0F}]/' "${tracked_file}" 2>/dev/null
done)

if [ -z "${FORBIDDEN_HITS}" ]; then
	pass "仓库自身无被禁字符"
else
	fail "仓库自身含被禁字符:"
	printf '%s\n' "${FORBIDDEN_HITS}" | head -10 | sed 's/^/         /'
fi

# 五、编排引擎与 skill 的同源文件
TEAM_CHECKER="tools/team/check_verification.py"
TEMPLATE_CHECKER="templates/project-template/.github/scripts/check_verification.py"

if cmp -s "${TEAM_CHECKER}" "${TEMPLATE_CHECKER}"; then
	pass "合并条件校验脚本与脚手架副本逐字一致"
else
	fail "合并条件校验脚本与脚手架副本不一致: ${TEAM_CHECKER} vs ${TEMPLATE_CHECKER}"
fi

# 角色默认模型：models.md 表格与 support.py 的 DEFAULT_MODELS 一致
MODEL_DIFF=$(python3 - <<'PY'
import pathlib
import re
import sys
sys.path.insert(0, "tools/team")
import support
table = {}
for line in pathlib.Path("skills/charles-coding/models.md").read_text(encoding="utf-8").splitlines():
    match = re.match(r"^\| (captain|coder|verifier|reviewer) \| (\S+) \| (\S+) \|", line)
    if match:
        table[match.group(1)] = f"{match.group(2)} {match.group(3)}"
if table != support.DEFAULT_MODELS:
    print(f"models.md={table} support.py={support.DEFAULT_MODELS}")
PY
)

if [ -z "${MODEL_DIFF}" ]; then
	pass "角色默认模型在 models.md 与 support.py 中一致"
else
	fail "角色默认模型不一致: ${MODEL_DIFF}"
fi

# 引擎读取的角色指令必须保留引擎填充的占位符，否则规范原文不会被内联
check_placeholders() {
	local file="$1"
	shift
	for placeholder in "$@"; do
		expect_in_file "skills/charles-coding/roles/${file}" "{${placeholder}}" "角色指令 ${file} 含占位符 ${placeholder}"
	done
}

check_placeholders "coder.md" hard_rules language_rules playbook doc_rules files shared_files ci_command extra
check_placeholders "verifier.md" hard_rules sha base files rebuttal
check_placeholders "reviewer.md" hard_rules sha base
check_placeholders "captain-plan.md" task plan_doc min_tasks max_tasks
check_placeholders "captain-review.md" hard_rules sha base shared_files
check_placeholders "captain-triage.md" hard_rules sha base source findings ci_command

# 引擎内联的红线取自 SKILL.md 的"交付红线"一节，标题改名会让组员拿不到红线
expect_in_file "skills/charles-coding/SKILL.md" "## 交付红线" "SKILL.md 保留引擎读取的交付红线标题"
# 分支命名：规则与引擎一致
expect_in_file "skills/charles-coding/standards/rules/git.md" "agents/feature/<任务>-<n>" "git 规范写明组员分支命名"
expect_in_file "tools/team/engine.py" 'return f"feature/{self.task_id}"' "引擎的任务分支为 feature/<任务>"
expect_in_file "tools/team/engine.py" '"branch": f"agents/feature/{self.task_id}-{number}"' "引擎的组员分支为 agents/feature/<任务>-<n>"
expect_in_file "tools/team/support.py" 'markdown_section(text, "交付红线")' "引擎按交付红线标题抽取原文"

# 证据 ref 在引擎、校验脚本、workflow 三处一致
for evidence_file in tools/team/support.py tools/team/check_verification.py templates/project-template/.github/workflows/independent-verification.yml; do
	expect_in_file "${evidence_file}" "refs/notes/charles-coding-verify" "证据 ref 一致 (${evidence_file})"
done

# ruleset 要求的两项检查与 workflow 的 job 名一致
expect_in_file "tools/team/ruleset-main.json" '"context": "ci"' "ruleset 要求 ci"
expect_in_file "tools/team/ruleset-main.json" '"context": "independent-verification"' "ruleset 要求 independent-verification"
expect_in_file "templates/project-template/.github/workflows/verify.yml" "name: ci" "脚手架 CI 有名为 ci 的汇总 job"
expect_in_file "templates/project-template/.github/workflows/independent-verification.yml" "name: independent-verification" "独立验证 workflow 的 job 名为 independent-verification"

# 验证者探测测试目录：角色指令与引擎的忽略规则一致
expect_in_file "skills/charles-coding/roles/verifier.md" "verify_probe/" "验证者指令写明探测测试目录"
expect_in_file "tools/team/support.py" 'PROBE_DIR_NAME = "verify_probe"' "引擎忽略同一个探测测试目录"

# README 规范与脚手架 README 同源：章节顺序一致，中文默认、英文可选
README_RULES="skills/charles-coding/standards/domains/docs-markdown.md"
TEMPLATE_README="templates/project-template/README.md"
expect_in_file "${README_RULES}" "README.en.md" "README 规范写明英文版放 README.en.md"
expect_in_file "${README_RULES}" '`README.md` 默认用中文' "README 规范写明默认中文"
expect_in_file "${TEMPLATE_README}" '<h1 align="center">' "脚手架 README 标题居中"
readme_order=$(grep -E '^## ' "${TEMPLATE_README}" | tr '\n' ' ')
if [ "${readme_order}" = "## 简介 ## 特性 ## 架构 ## 快速开始 ## 使用 ## 文档 ## 开发 ## 贡献 ## 许可证 " ]; then
	pass "脚手架 README 章节顺序与规范一致"
else
	fail "脚手架 README 章节顺序与规范不一致: ${readme_order}"
fi
for section in "## 简介" "## 特性" "## 快速开始" "## 使用" "## 文档" "## 开发" "## 贡献" "## 许可证"; do
	expect_in_file "${README_RULES}" "\`${section}\`" "README 规范列出 ${section}"
done

echo "==============================="
echo "通过 ${PASS_COUNT} 项，失败 ${FAIL_COUNT} 项"

if [ "${FAIL_COUNT}" -gt 0 ]; then
	exit 1
fi

exit 0
