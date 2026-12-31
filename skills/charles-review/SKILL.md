---
name: charles-review
description: 审查代码、提交差异、PR 和实现与需求的一致性。默认只读，验证、修复或发布评论另行核权。
metadata:
  version: "v1.1.0"
---

涉及界面时读[界面验收](references/shared/ui-ux/guide.md)，先查同类入口与复杂功能引导。小步修改只验证影响面，最终交付实跑全量。只读任务保留原权限。

# 代码审查
涉及实现、测试或审查时，根据本次任务和文件类型查[编码规范索引](references/shared/coding/guide.md)，只读命中分册。编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。先固定基点与候选，覆盖待审差异和受影响调用方。区分实现是否正确与是否满足用户要求。沿输入、状态变化、持久化和失败路径验证证据。未授权不运行项目代码。

按[发现格式](references/shared/engineering/records.md)先报具体问题，避免推测。复审逐条核对原问题及新增风险。只有明确授权修复才进入相应工程流程，修复后重验，不自行发布或合并。

按需查阅[分步规则](references/shared/review/guide.md)。实施与交付遵循[工程流程](references/shared/engineering/workflow.md)。

[候选与评论核对](scripts/shared/review/findings.py)的输入和停止条件见[操作说明](references/shared/review/guide.md)。先核对原始证据，脚本输出不授予权限。
