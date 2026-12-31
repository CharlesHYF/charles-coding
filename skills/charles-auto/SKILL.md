---
name: charles-auto
description: 仅当用户显式调用 charles-auto 时组织团队。支持需求、UI/UX、原型、初始化、功能、调试、重构、审查和测试。讨论自动化或普通复杂请求不触发。
metadata:
  version: "v1.1.1"
---

涉及界面时读[界面验收](references/shared/ui-ux/guide.md)，先查同类入口与复杂功能引导。小步修改只验证影响面，最终交付实跑全量。只读任务保留原权限。

# 显式团队执行
涉及界面时，委派界面任务时将通知渠道与重复反馈列为验收项。按[消息通知](references/shared/ui-ux/components.md)核对现有 PROMPT.md 等项目指令。单次结果用 Toast，只提示一次，不挤动正文。返回原位只恢复页面与焦点。字段错误就近提示，持续阻塞保留恢复入口。

涉及实现、测试或审查时，根据本次任务和文件类型查[编码规范索引](references/shared/coding/guide.md)，只读命中分册。编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。核实用户确实发起本次调用、允许的专业场景、预算和终点。只有规划时不派工。团队不可用时说明缺口，未经用户同意不变更模式。

按[任务规则](references/shared/auto/01.md)拆分任务并指定唯一写入者。通过[编排接口](references/shared/auto/control.md)检查依赖、写入冲突、并发、预算和独立验证身份。仅使用宿主实际授权的委派能力。负责人保留决策权，子任务不递归委派。

需求与原型阶段从已核实的 charles-prd-*、charles-prototype 读取对应专业规则。缺少来源时报告依赖并保留其余可做的阶段。工程阶段选择[初始化](references/shared/init/guide.md)、[开发](references/shared/feature/guide.md)、[调试](references/shared/debug/guide.md)、[重构](references/shared/refactor/guide.md)、[审查](references/shared/review/guide.md)或[测试](references/shared/testing/planning.md)。独立复核原需求和同一候选，不能用角色名替代身份。取消时停止新动作，记录迟到结果。缺来源或平台证明时不得自动合并。

按需查阅[分步规则](references/shared/auto/guide.md)。实施与交付遵循[工程流程](references/shared/engineering/workflow.md)。复杂分支按[附图方法](references/shared/graph/usage.md)处理。交接前核对[定位与商用许可](references/shared/handoff/contract.md)。
