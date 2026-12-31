---
name: charles-prd-new
description: 从愿望或业务想法建立新产品工作稿、功能地图、任务、需求与验收。支持续写新建工作稿和离线阅读交付。
metadata:
  version: "v1.1.1"
---

# 新产品定义
按[需求探索与任务交接](references/shared/product/discovery.md)在对话中评审。先调查和逐轮推演，确认后默认写 spec.md 和 tasks.md，阅读页按需生成。

涉及操作结果时区分返回位置与提示渠道。单次结果用 Toast，字段校验就近，持续不可用保留恢复入口。用文档检查的 --feedback-only 对照项目 PROMPT.md 与规格，矛盾先核对再写入。

编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。先问谁在什么场景完成什么，拿一个真实例子检验理解。沿价值、替代方式、失败代价和反例挑战假设，已知事实不重复问。先确认最小闭环与明确不做的范围，再展开功能地图。未决规则记录责任人与影响。用户只想梳理时不生成实现。

按[Markdown 与离线阅读](references/shared/product/usage.md)核对工作稿标识、索引、阅读页与交接。需要界面时先验证[原型](references/shared/prototype/examples.md)，再生成阅读页。仅授权文档时停在文档。

按需查阅[分步规则](references/shared/prd-new/guide.md)。交接前核对[定位与商用许可](references/shared/handoff/contract.md)。

需要结构复核时，按[场景检查](references/shared/product/usage.md)使用 `--audit new`。只读检查不生成派生文件。
