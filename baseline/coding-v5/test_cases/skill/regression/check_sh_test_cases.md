<!--
	规范校验器 check.sh 的回归测试用例，覆盖八项检查的拦截与放行行为
	创建日期：2026-09-21
	修改日期：2026-12-01
-->
# 规范校验器（tools/check.sh）-- 回归测试用例

> 模块简介：把确定性编码规则变成会 fail 的检查，共八项，支持全量与增量两种范围
> 执行方式：`bash tests/run_tests.sh`
> 测试框架：Bash 断言脚本，用临时目录构造 fixture 后跑 check.sh 比对输出

## 功能一：违规拦截

| 测试编号 | 优先级 | 测试用例 | 前置条件 | 输入内容 | 预计结果 | 实际结果 | 是否通过 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-CHK-001 | P0 | 禁用引号 | 合规骨架 | 文件含 Unicode 弯引号 | 检查一报非法引号 | 已拦截 | 通过 |
| TC-CHK-002 | P0 | 禁用破折号 | 合规骨架 | 文件含 em dash | 检查一报 Unicode 破折号 | 已拦截 | 通过 |
| TC-CHK-003 | P0 | Emoji | 合规骨架 | 文件含 Emoji | 检查一报 Emoji | 已拦截 | 通过 |
| TC-CHK-004 | P0 | 日期半角冒号 | 合规骨架 | 文件头写 `创建日期:` | 检查二报半角冒号 | 已拦截 | 通过 |
| TC-CHK-005 | P0 | 文件头前缀标签 | 合规骨架 | 首行写 `文件作用：` 或 `作用：` | 检查二报前缀标签 | 已拦截 | 通过 |
| TC-CHK-006 | P0 | 缺描述行（无 package） | 合规骨架 | 注释块只有两行日期 | 检查二报缺描述行 | 已拦截 | 通过 |
| TC-CHK-007 | P0 | 缺描述行（有 package） | 合规骨架 | Java 文件有 package 与 import，注释块只有日期 | 检查二报缺描述行，不把 package 当描述 | 已拦截 | 通过 |
| TC-CHK-008 | P0 | 缺必需文件 | 骨架缺 AGENTS.md | 项目根无 AGENTS.md | 检查三报缺失 | 已拦截 | 通过 |
| TC-CHK-009 | P0 | 多应用仓库模块文档层级错误 | 骨架含 apps/ | 模块文档直接放 docs/modules/ 根 | 检查三报层级违规 | 已拦截 | 通过 |
| TC-CHK-022 | P0 | 多应用仓库用例缺应用名目录 | 骨架含 apps/ | 用例放 test_cases/unit/ | 检查三报浅层用例 | 已拦截 | 通过 |
| TC-CHK-023 | P0 | 单应用仓库用例躺在根 | 单应用骨架 | 用例放 test_cases/ 根 | 检查三报浅层用例 | 已拦截 | 通过 |
| TC-CHK-024 | P0 | 无 backend/frontend 仍查压测 | 有 test_cases/，无 stress/ | 删除 test_cases/stress/ | 检查十二报缺压测目录 | 已拦截 | 通过 |
| TC-CHK-025 | P0 | 多应用测试散落 | 骨架含 apps/admin-web | apps/admin-web/src/ 下有 .test.ts | 检查十一提示集中放所在应用的 tests/ | 已拦截 | 通过 |
| TC-CHK-010 | P0 | 裸 VO 命名 | 合规骨架 | 定义 `class OrderVO` | 检查四报裸 VO | 已拦截 | 通过 |
| TC-CHK-011 | P0 | 占位名与口语函数名 | 合规骨架 | `const tmp`、`function doIt` | 检查四报无意义命名 | 已拦截 | 通过 |
| TC-CHK-012 | P0 | 块注释挤行 | 合规骨架 | `/** 正文 */` 写在一行 | 检查五报未三段式 | 已拦截 | 通过 |
| TC-CHK-013 | P0 | docstring 单引号 | 合规骨架 | Python 用 `'''` | 检查五报引号不统一 | 已拦截 | 通过 |
| TC-CHK-014 | P0 | 注释超长 | 合规骨架 | 注释块正文 4 行 | 检查六报超过 3 行 | 已拦截 | 通过 |
| TC-CHK-015 | P0 | 句子折断 | 合规骨架 | 注释行以逗号结尾折行 | 检查六报句子折断 | 已拦截 | 通过 |
| TC-CHK-016 | P0 | 注释黑话 | 合规骨架 | 注释含隐喻词表中的词 | 检查七报黑话 | 已拦截 | 通过 |
| TC-CHK-017 | P0 | YAML 缺文件头 | 合规骨架 | deploy.yml 无文件头 | 检查二纳入 YAML 并报缺失 | 已拦截 | 通过 |
| TC-CHK-018 | P0 | YAML 注释黑话 | 合规骨架 | deploy.yml 注释含黑话 | 检查七纳入 YAML 并报黑话 | 已拦截 | 通过 |
| TC-CHK-019 | P0 | Makefile 纳入校验 | 合规骨架 | Makefile 日期行用半角冒号 | 检查二按文件名识别并报错 | 已拦截 | 通过 |
| TC-CHK-020 | P0 | 绕过单一入口 | 配置了 .import-boundaries | store 直接 import utils/auth | 检查八报绕过入口 | 已拦截 | 通过 |
| TC-CHK-021 | P0 | Go 文件头紧贴 package | 合规骨架 | `//` 文件头下一行直接是 `package` | 检查五报文件头紧贴 package | 已拦截 | 通过 |

## 功能二：合规放行（防误报）

> 误报会让开发者绕过闸门，后果与漏报同级，因此每条都要有放行断言。

| 测试编号 | 优先级 | 测试用例 | 输入内容 | 预计结果 | 实际结果 | 是否通过 |
| --- | --- | --- | --- | --- | --- | --- |
| TC-CHK-101 | P0 | 完全合规项目 | 全部文件符合规范 | 零违规，退出码 0 | 无告警 | 通过 |
| TC-CHK-102 | P0 | CSS 自定义属性 | `--bg-primary: #fff` | 不当作破折号或注释 | 无告警 | 通过 |
| TC-CHK-103 | P0 | JS 自减运算 | `remaining--` | 不当作注释行 | 无告警 | 通过 |
| TC-CHK-104 | P0 | URL 双斜杠 | `https://example.com` | 不当作行尾注释 | 无告警 | 通过 |
| TC-CHK-105 | P0 | 多参数 Javadoc | 三个 `@param` 加一个 `@return` | 标签行不计入篇幅 | 无告警 | 通过 |
| TC-CHK-106 | P0 | 框架基类命名 | `class PageUserVO` | Base/Abstract/Page 前缀放行 | 无告警 | 通过 |
| TC-CHK-107 | P1 | 业务术语 | 注释写"汇总包裹重量" | 非黑话词表中的词不报 | 无告警 | 通过 |
| TC-CHK-108 | P1 | 正文半角冒号 | UI 字符串含半角冒号 | 只校验日期行，不误伤正文 | 无告警 | 通过 |
| TC-CHK-109 | P0 | 描述行以括号结尾 | 描述行末尾是半角右括号 | 不当作代码行跳过 | 无告警 | 通过 |
| TC-CHK-110 | P0 | 入口文件自身引用 | useAuth 引用 utils/auth | 白名单内放行 | 无告警 | 通过 |
| TC-CHK-111 | P0 | 受保护模块自身 | utils/auth.ts 本身 | 不报自己引用自己 | 无告警 | 通过 |
| TC-CHK-112 | P0 | Go 文件头用 `//` | `//` 三行文件头，与 package 之间空一行 | 检查二识别描述行，检查五不要求块注释 | 无告警 | 通过 |
| TC-CHK-113 | P0 | 存量 Go 块注释文件头 | `/* */` 文件头紧贴 package | 不要求迁移 | 无告警 | 通过 |
| TC-CHK-114 | P0 | 单应用文档与用例 | docs/modules/<模块>.md、test_cases/<测试类型>/x.md | 检查三放行 | 无告警 | 通过 |
| TC-CHK-115 | P0 | 多应用按应用名分组 | docs/modules/<应用名>/x.md、test_cases/<应用名>/<测试类型>/x.md | 检查三放行 | 无告警 | 通过 |
| TC-CHK-116 | P0 | 已有项目原分组目录 | 无 apps/，用例在 test_cases/server/unit/ | 按单应用规则放行 | 无告警 | 通过 |
| TC-CHK-117 | P0 | 无 backend/frontend 声明压测不适用 | test_cases/stress/README.md 写明压测：不适用及理由 | 检查十二放行 | 无告警 | 通过 |
| TC-CHK-118 | P0 | 测试集中在应用 tests/ | apps/admin-web/tests/form.test.ts | 检查十一放行 | 无告警 | 通过 |

## 功能三：范围与豁免

| 测试编号 | 优先级 | 测试用例 | 前置条件 | 输入内容 | 预计结果 | 实际结果 | 是否通过 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-CHK-201 | P0 | 全量模式 | git 仓库有存量违规 | `check.sh --all` | 报出存量违规 | 已报出 | 通过 |
| TC-CHK-202 | P0 | 增量模式跳过存量 | 同上 | `check.sh --changed` | 不报未改动文件 | 已跳过 | 通过 |
| TC-CHK-203 | P0 | 增量模式合规通过 | 本次改动合规 | `check.sh --changed` | 退出码 0 | 退出码 0 | 通过 |
| TC-CHK-204 | P0 | 文件级豁免 | 存在 .checkignore | 违规文件写入 .checkignore | 该文件跳过全部检查 | 已跳过 | 通过 |
| TC-CHK-205 | P0 | 行级豁免 | 注释行带 check-ignore | 该行含黑话 | 该行不报违规 | 已跳过 | 通过 |
| TC-CHK-206 | P1 | 未配置边界 | 无 .import-boundaries | 存在跨模块引用 | 检查八跳过，不误报 | 已跳过 | 通过 |
| TC-CHK-207 | P1 | 违规退出码 | 存在任一违规 | 任意模式 | 退出码非 0 | 退出码 1 | 通过 |

## 功能四：汇报规则同源

> 执行方式：`bash tests/check_consistency.sh`。这些断言只检查文档同源，不判断实际回复是否符合汇报规则。

| 测试编号 | 优先级 | 测试用例 | 输入内容 | 预计结果 | 实际结果 | 是否通过 |
| --- | --- | --- | --- | --- | --- | --- |
| TC-CHK-301 | P0 | 状态词双源完整 | reporting.md 与模板 AGENTS.md | 两份文档均包含全部 10 个固定状态词 | 已验证：20 项状态词断言通过 | 通过 |
| TC-CHK-302 | P0 | 主 skill 汇报入口 | standards/SKILL.md | 包含 rules/reporting.md | 已验证：主 skill 入口断言通过 | 通过 |
| TC-CHK-303 | P0 | 六个工作流汇报入口 | 六个非 standards 工作流的 SKILL.md | 每份文档均包含 rules/reporting.md | 已验证：6 项工作流入口断言通过 | 通过 |
| TC-CHK-304 | P0 | 分析格式定义归位 | reporting.md 与 collaboration.md | reporting.md 包含分析输出格式定义，collaboration.md 引用 reporting.md | 已验证：定义与引用的 2 项断言通过 | 通过 |
