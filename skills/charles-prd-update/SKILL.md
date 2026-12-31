---
name: charles-prd-update
description: 修改已有可信 PRD，增补功能或规划下一轮迭代。保护已冻结的版本、关联规则与历史产物。
metadata:
  version: "v1.1.1"
---

# 变更与迭代
按[需求探索与任务交接](references/shared/product/discovery.md)在对话中评审。按决定、受影响规则及其验收追踪变更。保留无关进度，已变更候选的验证重新执行。

涉及操作结果时区分返回位置与提示渠道。单次结果用 Toast，字段校验就近，持续不可用保留恢复入口。用文档检查的 --feedback-only 对照项目 PROMPT.md 与规格，矛盾先核对再写入。

编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。核对被修改的基线和目标工作稿。冻结基线仅取摘要和引用。建立 CHG 记录原行为、目标行为、原因、影响、迁移与兼容。反查所有受影响的任务、AC、角色、界面、阅读页与导出。分离新增、保留、废弃与待确认，重验相关组。

按[Markdown 与离线阅读](references/shared/product/usage.md)核对工作稿标识、索引、阅读页与交接。需要界面时先验证[原型](references/shared/prototype/examples.md)，再生成阅读页。仅授权文档时停在文档。

按需查阅[分步规则](references/shared/prd-update/guide.md)。交接前核对[定位与商用许可](references/shared/handoff/contract.md)。

需要结构复核时，按[场景检查](references/shared/product/usage.md)使用 `--audit update`。只读检查不生成派生文件。
