---
name: charles-test
description: 设计或补充测试、运行已有测试、核对覆盖和交付证据、恢复中断验证，或在单独授权下评估负载。业务修复和 CI 发布不属于测试授权。
metadata:
  version: "v1.1.1"
---

涉及界面时读[界面验收](references/shared/ui-ux/guide.md)，先查同类入口与复杂功能引导。小步修改只验证影响面，最终交付实跑全量。只读任务保留原权限。

# 测试与验证
涉及界面时，断言一次操作的通知次数、输入保留、按钮位置及迟到回执。按[消息通知](references/shared/ui-ux/components.md)核对现有 PROMPT.md 等项目指令。单次结果用 Toast，只提示一次，不挤动正文。返回原位只恢复页面与焦点。字段错误就近提示，持续阻塞保留恢复入口。

涉及实现、测试或审查时，根据本次任务和文件类型查[编码规范索引](references/shared/coding/guide.md)，只读命中分册。编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

读[授权边界](references/shared/common/boundaries.md)，区分"怎么测""补测试""跑测试""接着跑""能否交付"和"能扛多少"。先给风险最大的可观察结果与验证范围。不要以缺少 Charles 配置为由要求初始化。

- 设计或补测读[计划](references/shared/testing/planning.md)。只设计时不跑发现、不写文件，直接列出用例、预期、风险和缺口。获准补测才写测试，失败原样保留。
- 本地执行读[隔离执行](references/shared/testing/execution.md)。用当前目录下的 [预检与运行器](scripts/shared/testing/execute.py)，先预检再核权，按批准选区执行。未知脚本、共享写入或无法隔离时阻塞相关入口，继续独立项。
- 恢复、覆盖、验收或汇报时读[结果](references/shared/testing/results.md)。先读摘要，核对运行身份与执行证据，不拼接历史结果。定向成功也要说明全量缺口。
- 只有明确评估负载时读[压测](references/shared/testing/stress.md)。普通执行不自动发压。

脚本使用 Python 3.10 以上，执行需要 POSIX 进程组及 waitid。Node 测试基准为 Node 24，YAML 解析使用 PyYAML 6.0.3。缺依赖不自行下载。静态辅助见[计划器](scripts/shared/testing/plan.py)。相对路径均从本 Skill 根目录解析。

执行前按[结果核对规则](references/shared/testing/results.md)锁定应验 AC、TC、原生实例和门槛。任何一项缺证都保留在交付缺口内。
