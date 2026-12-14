# 有界压测

先确认接口、写操作、批量任务的强制要求、业务目标和容量风险。缺授权时在 checks 标记 stressRequired 并保留待验证。普通测试授权不包括发压。

只对隔离合成数据调用 load.measure。提供 authorized、isolated、target、dataset、resources、rate、seconds、count、warmup、minimum、budget、stop 及可选 maxError。按秒限速，单并发。sample 必须遵守剩余时长和费用，返回 ok、cost、protect。外部适配器负责资源保护、在途请求和异常停止。cleanup 返回 drained、data、released，三项确认前不得复用共享环境。

分开预热与稳态，列样本数、吞吐、p95、错误率、资源峰值和停止原因。失败优先，保护停止且证据不足则待验，无目标只报告观察值。按项目要求保存脱敏脚本和报告，不自动连接线上环境。
