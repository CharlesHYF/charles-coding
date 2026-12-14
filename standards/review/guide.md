# 按任务选读

只打开当前步骤需要的条目。

- [D01 入口、输入与交付边界 至 D04 两项独立判断](01.md)
- [D05 按实际变化选择检查项 至 D08 发现、证据与优先级](02.md)
- [D09 结论与放行边界 至 D11 复审与中断恢复](03.md)
- [D12 协作、成本与外部操作](04.md)

## 多候选复审

用 Python 运行 [findings.py](../../../scripts/shared/review/findings.py)，标准输入传 JSON。base 为共同基点，requested 将候选名映射到各自摘要，observed 以同名键记录 base、snapshot、complete、diff（有无差异）及 findings。每条发现含稳定根因键 cause、location、priority、impact、fix、verify，强制项加 mandatory。根因键包含业务边界与触发条件，不能仅按行号复用。

previous 按根因保留 id 和 history。复发沿用编号并追加本轮证据。拆并时给新根因分配新号，lineage 将新键映射到旧键列表，保留双向关系。unconfirmed 逐项补验，不能推断关闭。仅在 commentAuthorized 为真且未取消、在线时核对 receipts。每个编号保存 base、targets、evidence、status 和 manualEdit。sent 跳过，未知先查询，仅确认 absent 且对象未变才可补发。发前重新核对 PR、权限及评论原文，发后记回执。脚本只给建议。
