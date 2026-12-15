---
name: charles-auto
description: 仅当用户显式调用 charles-auto 时组织工程团队。支持初始化、功能、调试、重构、代码审查和测试。讨论自动化、普通复杂请求或 PRD 不触发。
---

# 显式团队执行
涉及实现、测试或审查时，根据本次任务和文件类型查[编码规范索引](references/shared/coding/guide.md)，只读命中分册。编写或核对文档时读[Markdown 与 README](references/shared/coding/domains/docs-markdown.md)。获准执行时可用[文档检查](scripts/shared/coding/check_docs.py)核对目标文件。

先核对[操作边界](references/shared/common/boundaries.md)。核实用户确实发起本次调用、允许的工程场景、预算和终点。只有规划时不派工。团队不可用时说明缺口，未经用户同意不变更模式。

按[任务规则](references/shared/auto/01.md)拆分任务并指定唯一写入者。通过[编排接口](references/shared/auto/control.md)检查依赖、写入冲突、并发、预算和独立验证身份。仅使用宿主实际授权的委派能力。负责人保留决策权，子任务不递归委派。

选择[初始化](references/shared/init/guide.md)、[开发](references/shared/feature/guide.md)、[调试](references/shared/debug/guide.md)、[重构](references/shared/refactor/guide.md)、[审查](references/shared/review/guide.md)或[测试](references/shared/testing/planning.md)。独立复核原需求和同一候选，不能用角色名替代身份。取消时停止新动作，记录迟到结果。缺来源或平台证明时不得自动合并。

按需查阅[分步规则](references/shared/auto/guide.md)。实施与交付遵循[工程流程](references/shared/engineering/workflow.md)。复杂分支按[附图方法](references/shared/graph/usage.md)处理。交接前核对[定位与商用许可](references/shared/handoff/contract.md)。
