---
name: charles-ui-ux
description: 设计或评审界面、用户路径、组件、字体、表格、长文本、图标对齐、动效审查与精简、移动触控、消息通知、设计偏好及复杂功能引导。适合从截图找问题、比较关键屏方案和复用现有设计体系。
metadata:
  version: "v1.1.1"
---

# 界面与体验
涉及界面时，设计操作反馈前先定渠道，标明谁负责通知。按[消息通知](references/shared/ui-ux/components.md)核对现有 PROMPT.md 等项目指令。单次结果用 Toast，只提示一次，不挤动正文。返回原位只恢复页面与焦点。字段错误就近提示，持续阻塞保留恢复入口。

先核对[操作边界](references/shared/common/boundaries.md)。只评审时按实际路径报告用户在哪里受阻、证据、原因、改法和复验动作。截图不能证明点击命中。只要方向时停在关键屏，不擅自开发。

读[设计入口](references/shared/ui-ux/guide.md)，按设备、内容和风险选择分册。先观察已有页面和组件，再决定复用、设计新状态或展示不同方向。已有项目先查已确认的设计偏好。按场景核对 Toast、移动端安全区和动画中断，区分保留、修正、移除。复杂功能必须评估是否需要引导。在聊天中展示关键差异、推荐和示例。需要完整模拟前端时，将已确认状态、转场、键盘和异常交给 charles-prototype。

写代码或评审源码时按照[编码索引](references/shared/coding/guide.md)与前端排版协议执行。写文档按[文档规范](references/shared/coding/domains/docs-markdown.md)并使用[文档检查](scripts/shared/coding/check_docs.py)。交接按[任务和资源约束](references/shared/handoff/contract.md)，记录真实渲染与未验证项。
