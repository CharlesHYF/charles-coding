---
name: charles-feature
description: 新增功能、改变业务规则或接口、设计和评审开发模块。既定行为出错交故障排查，纯内部整理走等价重构。
metadata:
  version: "v1.1.1"
---

涉及界面时读[界面验收](references/shared/ui-ux/guide.md)，先查同类入口与复杂功能引导。小步修改只验证影响面，最终交付实跑全量。只读任务保留原权限。

# 需求到实现
涉及界面时，写交互前定位已有通知组件和全局拦截器，明确哪一处负责提示。按[消息通知](references/shared/ui-ux/components.md)核对现有 PROMPT.md 等项目指令。单次结果用 Toast，只提示一次，不挤动正文。返回原位只恢复页面与焦点。字段错误就近提示，持续阻塞保留恢复入口。

涉及实现、测试或审查时，根据本次任务和文件类型查[编码规范索引](references/shared/coding/guide.md)，只读命中分册。编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。先用例子核实从什么状态、谁做什么、产生什么可观察结果。能从原文定位的要求不重问。仅讨论或评审时到约定位置停止。

1. 依[模块结构](references/shared/feature/03.md)和[模块模板](references/shared/feature/module.md)在 docs/modules/ 写设计，评审接口、数据、流程、权限和恢复。新功能没有通过评审绝不编码。
2. 按 AC 拆最小可验任务。编写失败用例，再实现正常、拒绝与补偿。每步核实影响范围。按 BDD 明确结果，逐条执行 TDD，查同类入口，复用当前包测试能力，不要求用户另调用入口。
3. 自审差异，验证提交前和交付阶段的完整候选。报已实现、未做、证据及下一停点。

按需查阅[分步规则](references/shared/feature/guide.md)。实施与交付遵循[工程流程](references/shared/engineering/workflow.md)。复杂分支按[附图方法](references/shared/graph/usage.md)处理。交接前核对[定位与商用许可](references/shared/handoff/contract.md)。

[任务授权核对](scripts/shared/feature/handoff.py)的输入和停止条件见[操作说明](references/shared/feature/module.md)。先核对原始证据，脚本输出不授予权限。
