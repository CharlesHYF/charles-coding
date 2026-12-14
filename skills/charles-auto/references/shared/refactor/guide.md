# 按任务选读

只打开当前步骤需要的条目。

- [职责与执行边界](01.md)
- [质量审视与重构决策](02.md)
- [结构与依赖治理规范](03.md)
- [方案、验证与迁移规范](04.md)
- [重构执行与交付规范](05.md)

## 迁移批次

以调用方和场景组合生成唯一 cases，例如 api/拒绝、worker/重试。运行 [compare.py](../../../scripts/shared/refactor/compare.py) 时标准输入传 JSON，指定 beforeRevision、afterRevision、baselinePassed、rollback、与用户改动有无 overlap、benefit（同条件测量）及 before、after 两个数组。每行填写 id、revision、passed、独立 evidence、input、output、error、permission、state、effects。无副作用写空数组，额外对照字段列入 extra。时间或随机量先固定来源并保存原始记录。

每批先对比旧入口和适配层，再迁移一个调用方并回归。differences 非空或 gaps 未清时暂停下一批并验证回退点。仅当 removeAdapter 为真且 consumers 中所有已盘点调用方状态均为 migrated，才可考虑拆除。另验外部消费者、兼容窗口和回退演练。声明的收益须附同口径测量，否则标未测量。
