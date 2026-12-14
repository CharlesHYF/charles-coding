# 可重演的交互路径

在浏览器本地打开下列文件，直接复制时保留 assets/shared 下 prototype 和 handoff 的相对位置与字体许可。样例只用本地数据，刷新或重置可重新开始。正式项目先换成目标用户、业务词汇、状态和有授权的资产。

- [采购订单](../../../assets/shared/prototype/orders.html) 选中前两笔，核对 200.00，按 Escape 应回到批量作废。切换采购岗，核对不可作废。地址后加 ?case=partial、?case=failure 或 ?case=timeout 分别观察部分成功、全部失败或超过十秒未知。未知项不重放。
- [购物详情](../../../assets/shared/prototype/shop.html) 切换 B 规格。?case=price 在确认页观察 299.00 至 319.00，?case=late 观察迟到报价，?case=sold 验证售罄与改选。模拟确认不产生费用。
- [内容阅读](../../../assets/shared/prototype/article.html) 选择远足，进入文章，滚动到中段调整字号后返回。?case=direct 从深链接进入，?case=missing 缺图时复验。

先看[代表页](04.md)，按[交互状态](02.md)及[离线交接](03.md)记录截图、可达路径、失败与恢复。若订单和消费应用并存，分别确定操作密度和主要动作。
