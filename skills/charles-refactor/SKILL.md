---
name: charles-refactor
description: 行为保持不变的代码整理、依赖治理、拆分合并、渐进迁移与技术债评估。用户可见行为变化另行确认。
metadata:
  version: "v1.1.1"
---

涉及界面时读[界面验收](references/shared/ui-ux/guide.md)，先查同类入口与复杂功能引导。小步修改只验证影响面，最终交付实跑全量。只读任务保留原权限。

# 等价重构
涉及界面时，重构前后对比通知来源、次数和页面位置。按[消息通知](references/shared/ui-ux/components.md)核对现有 PROMPT.md 等项目指令。单次结果用 Toast，只提示一次，不挤动正文。返回原位只恢复页面与焦点。字段错误就近提示，持续阻塞保留恢复入口。

涉及实现、测试或审查时，根据本次任务和文件类型查[编码规范索引](references/shared/coding/guide.md)，只读命中分册。编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。先列可量化问题、收益、风险和不变项。以外部输入输出、错误、权限、数据、顺序与性能约束形成[等价对照](references/shared/engineering/records.md)。未授权执行只给方案。

先实跑基线，必需基线失败暂停实现。分离机械改名、结构迁移和清理。每步只改一个可回退单元，对照新旧行为并检查消费者。无法解释的差异停止并回退自有改动。交付前复跑全量，列出保留债务。

按需查阅[分步规则](references/shared/refactor/guide.md)。实施与交付遵循[工程流程](references/shared/engineering/workflow.md)。复杂分支按[附图方法](references/shared/graph/usage.md)处理。

[行为等价对照](scripts/shared/refactor/compare.py)的输入和停止条件见[操作说明](references/shared/refactor/guide.md)。先核对原始证据，脚本输出不授予权限。
