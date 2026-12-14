---
name: charles-prototype
description: 探索、还原或改进可交互产品原型与视觉设计，覆盖企业流程、消费端和移动交互。单独校验可用性时不修改产品需求。
---

# 可交互原型
编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。明确这是探索、现状还原、已批准规则的演示还是只读检查。记录角色、设备、目标、不可改项和场景证据。先用一条真实任务验证方向，探索假设单列。

1. 选读[通用设计](references/shared/prototype/ui-01.md)。面向消费用户另读[消费体验](references/shared/prototype/consumer-01.md)。按实际内容重构信息层次，不把后台表格照搬到消费端。
2. 按[交互样例](references/shared/prototype/examples.md)实现任务的初始、确认、取消、失败、重试与重置。默认干净产品界面，演示控制不混入产品。
3. 在宽屏和窄屏真实操作，验证键盘焦点、金额、角色变化、刷新和离线入口。只交付请求的源稿或可运行样例，分列模拟行为与真实产品证据。

按需查阅[分步规则](references/shared/prototype/guide.md)。交接前核对[定位与商用许可](references/shared/handoff/contract.md)。
