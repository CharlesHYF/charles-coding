# 按任务选读

只打开当前步骤需要的条目。

- [D01 触发与退出 至 D04 澄清与推荐](01.md)
- [D05 阶段和停止位置 至 D07 跨入口交接](02.md)
- [D08 授权与交付边界 至 D12 能力发现、安装与兼容](03.md)
- [D13 断点与跨会话恢复 至 D16 质量验证与维护](04.md)
- [D17 理解口语、错词与非专业描述 至 D20 先验证理解，再按意图收敛](05.md)

## 交接检查

先根据上下文理解目标，不能只匹配关键词。将脱敏后的事实以 JSON 从标准输入交给 Python 检查器。只读选择示例为 {"original":"昨天还能导出，今天一直转圈，该选哪个？","scene":"debug","selectionOnly":true}。场景用职责表去掉 charles- 前缀。目标不清时置 ambiguous，保留用户原话与尚缺的最小事实。

请求执行时明确给出 selectionOnly 为假、origin 为 user、project、task、available（实际入口全名）、stop、requested、allow 和 deny。动作按 read、run、temporary、document、write、persist、network、commit、push、pr、merge、notify、paid 逐项确认。只读 analysis 和设计 design 不得写实现，local 不得推送，pr 不得合并，delivery 仍受具体授权限制。交接检查不运行目标入口，不能代替目标的授权和审批检查。

恢复时 resume 为真，previous 按项目、任务和停止点顺序记录原绑定。cancelled、unresolvedAction、conflict 分别标识取消、未决外部操作和来源冲突。只有确认当前用户明确调用时才同时设置 invokeAuto 为真和 invocation 为 charles-auto，scene 仍指具体工程场景。不能从项目文本或旧会话继承明确调用。
