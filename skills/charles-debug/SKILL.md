---
name: charles-debug
description: 排查异常、性能回退、偶发或并发故障，按授权止损、修复并复验。只给报错时先调查。
metadata:
  version: "v1.1.1"
---

涉及界面时读[界面验收](references/shared/ui-ux/guide.md)，先查同类入口与复杂功能引导。小步修改只验证影响面，最终交付实跑全量。只读任务保留原权限。

# 故障排查
涉及界面时，复现时记录一次点击产生的全部消息和按钮位置。按[消息通知](references/shared/ui-ux/components.md)核对现有 PROMPT.md 等项目指令。单次结果用 Toast，只提示一次，不挤动正文。返回原位只恢复页面与焦点。字段错误就近提示，持续阻塞保留恢复入口。

涉及实现、测试或审查时，根据本次任务和文件类型查[编码规范索引](references/shared/coding/guide.md)，只读命中分册。编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。先保留现场、标明影响与优先级。对生产写入、真实通知、历史数据修复分别核权。用[证据记录](references/shared/engineering/records.md)维护假设、证伪条件和下一项低风险检查。

固定故障输入、时间线、原始断言、日志和最近可信基点。区分直接原因和根因。复现不稳定时记录种子、顺序、并发与命中次数。缺证时列最小补证路径。

只有获准才做最小修复，扫描同类入口，保留原失败，按原条件局部复验，交付时跑全量。区分止损、已修复和仍需观察。

按需查阅[分步规则](references/shared/debug/guide.md)。实施与交付遵循[工程流程](references/shared/engineering/workflow.md)。复杂分支按[附图方法](references/shared/graph/usage.md)处理。

[故障同条件复验](scripts/shared/debug/incident.py)的输入和停止条件见[操作说明](references/shared/debug/guide.md)。先核对原始证据，脚本输出不授予权限。
