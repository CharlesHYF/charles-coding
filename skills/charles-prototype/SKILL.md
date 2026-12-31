---
name: charles-prototype
description: 探索、还原或改进可交互产品原型与视觉设计，覆盖企业流程、消费端和移动交互。单独校验可用性时不修改产品需求。
metadata:
  version: "v1.1.1"
---

# 可交互原型
涉及界面时，为每个操作演示等待、成功、取消、失败与重试。按[消息通知](references/shared/ui-ux/components.md)核对现有 PROMPT.md 等项目指令。单次结果用 Toast，只提示一次，不挤动正文。返回原位只恢复页面与焦点。字段错误就近提示，持续阻塞保留恢复入口。

按[设计规范](references/shared/ui-ux/guide.md)复用已确认交互。每次编写 HTML、样式、脚本和框架组件都读[编码索引](references/shared/coding/guide.md)的前端排版协议。交付可离线打开的完整 HTML Mock 前端，默认放 prototypes/<任务号>/index.html，按需配本地 assets/ 和 mock/。覆盖实际状态、动效与失败恢复，复杂流程先评估引导。模拟逻辑禁止直接搬到生产。
编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。明确这是探索、现状还原、已批准规则的演示还是只读检查。记录角色、设备、目标、不可改项和场景证据。先用一条真实任务验证方向，探索假设单列。

1. 选读[通用设计](references/shared/prototype/ui-01.md)。面向消费用户另读[消费体验](references/shared/prototype/consumer-01.md)。按实际内容重构信息层次，不把后台表格照搬到消费端。
2. 按[交互样例](references/shared/prototype/examples.md)实现任务的初始、确认、取消、失败、重试与重置。默认干净产品界面，演示控制不混入产品。
3. 在宽屏和窄屏真实操作，验证键盘焦点、金额、角色变化、刷新和离线入口。只交付请求的源稿或可运行样例，分列模拟行为与真实产品证据。

按需查阅[分步规则](references/shared/prototype/guide.md)。交接前核对[定位与商用许可](references/shared/handoff/contract.md)。
