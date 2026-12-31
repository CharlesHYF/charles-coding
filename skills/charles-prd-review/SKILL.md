---
name: charles-prd-review
description: 只读检查需求完整性、原型一致性、开发交接与验收设计，复核变更遗漏及历史冻结。代码审查另行处理。
metadata:
  version: "v1.1.1"
---

# 需求评审
按[需求探索与任务交接](references/shared/product/discovery.md)在对话中评审。从遗漏的角色、失败、恢复、同类入口和实际下游反查规则。分开已确认事实和演示假设，逐项给出影响和建议。

涉及操作结果时区分返回位置与提示渠道。单次结果用 Toast，字段校验就近，持续不可用保留恢复入口。用文档检查的 --feedback-only 对照项目 PROMPT.md 与规格，矛盾先核对再写入。

编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。固定评审稿和读者，沿 Task 走查前提、角色、规则、失败恢复、边界与 AC。对照原型和证据，列出位置、复现路径、风险、具体修订建议及阻塞范围。分开判断文档质量、已获批准、可开发与产品实测。复审追踪原问题及新增问题，不代签、不自动改稿。

按[Markdown 与离线阅读](references/shared/product/usage.md)核对工作稿标识、索引、阅读页与交接。

按需查阅[分步规则](references/shared/prd-review/guide.md)。交接前核对[定位与商用许可](references/shared/handoff/contract.md)。

需要结构复核时，按[场景检查](references/shared/product/usage.md)使用 `--audit review`。只读检查不生成派生文件。
