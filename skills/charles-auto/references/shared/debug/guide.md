# 按任务选读

只打开当前步骤需要的条目。

- [职责与复现规则](01.md)
- [故障分级与排查规则](02.md)
- [复现、生产排查与止损规则](03.md)
- [修复与防复发规则](04.md)
- [故障追踪与交付规则](05.md)

## 同条件复验

用 Python 运行 [incident.py](../../../scripts/shared/debug/incident.py)，从标准输入读一份 JSON。scope 为 analysis、reproduce 或 repair，base 与 current 是批准的基线及恢复时重新读取的基线，candidate 是修复对象。记录 cancelled、production、故障 signature、每组最低次数 minimum、全量是否通过 full 和 hypotheses。每个假设保存依据、反证、结论和下一步。

samples 每条含独立 id、phase（before 或 after）、candidate、conditions（环境、数据、调度与种子摘要）、mode、signature、complete 和 evidence。成功时 signature 为空字符串。先用屏障固定并发交错，记录写入和通知次数，再按相同条件重跑并补充随机样本。漏组、次数不足、复发、其他异常均不得归为已修复。无法复现时注明 alternativeEvidence 及可信度，只能支持有限处置。核对 actions、missing、regression 后另查生产恢复信号，工具不会自动采取生产动作。
