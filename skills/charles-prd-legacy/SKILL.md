---
name: charles-prd-legacy
description: 依据现有界面、代码、流程与访谈还原真实产品现状，补录缺失或过期的需求，保留观察依据和冲突。
metadata:
  version: "v1.1.1"
---

# 存量产品补录
按[需求探索与任务交接](references/shared/product/discovery.md)在对话中评审。只还原时只要求可核实的观察证据，单列预期缺口，不虚构需求和验收。

涉及操作结果时区分返回位置与提示渠道。单次结果用 Toast，字段校验就近，持续不可用保留恢复入口。用文档检查的 --feedback-only 对照项目 PROMPT.md 与规格，矛盾先核对再写入。

编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。先固定产品、环境、时间和获准查看的角色。只读盘点入口和不可达状态。用 OBS 逐条区分实测、代码线索、转述和推断，给出证据位置与缺口。冲突保留双方说法，经业务确认再映射为正式 REQ，改进建议单列。

按[Markdown 与离线阅读](references/shared/product/usage.md)核对工作稿标识、索引、阅读页与交接。需要界面时先验证[原型](references/shared/prototype/examples.md)，再生成阅读页。仅授权文档时停在文档。

按需查阅[分步规则](references/shared/prd-legacy/guide.md)。交接前核对[定位与商用许可](references/shared/handoff/contract.md)。

需要结构复核时，按[场景检查](references/shared/product/usage.md)使用 `--audit legacy`。只读检查不生成派生文件。
