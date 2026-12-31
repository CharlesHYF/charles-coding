---
name: charles-graph
description: 从业务描述或代码提取关系，创建、检查、转换 Mermaid、ASCII 或可编辑 Draw.io 图。仅查看时不改源图。
metadata:
  version: "v1.1.0"
---

# 绘图与核验
编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。确认读者、要回答的问题、证据与交付位置。先列节点、关键边、异常去向和未知关系，区分现状与建议。已有图准确时保留节点标识，增量修改。

用[绘图方法](references/shared/graph/usage.md)选一种合适格式。时序图要有参与者和消息顺序，状态图写转换条件，架构图标边界和方向。检查源图语义、目标渲染、文字可读性及导出一致性，分别报告结果。

按需查阅[分步规则](references/shared/graph/guide.md)。
