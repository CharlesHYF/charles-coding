# 负责人操作表
1. 从真实用户请求确定显式调用和团队终点。计划、未通过模块评审、无隔离工作区和无预算的事项停在相应节点。先登记原始任务、禁止动作、验收编号、所有者、依赖和费用上限。
2. [调度助手](../../../scripts/shared/auto/control.py) 的 dispatch 输入任务列表，每项含 id、needs、writes、cost、owner、workspace、base、approved、state。传入 explicit、具体场景 scope、并发 limit、剩余 budget、stopped。仅派发返回的 ready 编号，启动前记录 running，实测验收后记 passed。独立工作区和共享写入范围必须由负责人实际复核。
3. 向宿主委派时给出限定的修改范围、输入摘要、独立检查、停止点与必要资料，禁止再委派。收取结果后核对修改归属、测试记录、遗留进程及工作区。冲突只交给指定整合人。验证者以隔离上下文重验最终候选，不得由作者或修复者担任。
4. [集成与交付](04.md)按最新候选、基点与权威来源复查。permitted 仅核对已从独立控制端取得的事实，不能自行签发证明。平台限制、来源或最新授权缺失时停在本地。默认单人入口不使用合并判定。取消和恢复按[状态规则](03.md)处理。

跨平台自动团队工作需要宿主提供可核实身份、委派、撤销和隔离服务。本脚本仅计算派工与许可条件，不包含模型凭据或账号。不得将任务分派和实际执行混为一谈。

## 恢复、冲突与预算
可用 Python 运行本页调度助手，标准输入为 JSON，operation 选 dispatch、resume 或 permitted，arguments 按下述参数传入。结果只表示本次核对，禁止直接据此发起外部动作。

- dispatch 的 budget 是本批总上限，spent 为已结算，reserve 为验证预留。若使用剩余额度须先扣除已结算和预留，避免重复计费。在途 running、unknown、lost、cancelling 继续占用预算、工作区和并发。writer_limit 默认两名写入者，limit 为宿主实际总上限。reads 与 writes 使用同一仓库相对路径，workspace 统一使用核实后的真实目录，resources 列端口、数据库及其他互斥标识。不能计量或隔离时不派工。
- resume 的 saved 和 current 对照 project、task、base、scope、owner、attempt 和 inputs。current 另列 authorized、cancelled、merged、pending、access、exclusive、drained。独占与原执行停止必须由宿主证明。两轮净改善不足或框架已消耗重试时，设置 noProgress 或 retryConsumed，改为人工核对原因。
- permitted 接收 binding、receipts、trusted、authors、authorized 和 stopped。binding 锁定 repo、pr、head、base、tree、task、attempt、mode。各角色回执带相同 binding、role、source、actor、fresh、status、evidence。身份来自受保护控制端，作者集合包含修复者。合并前再核宿主身份、合并策略、授权终点和最新平台事实。

## 一项功能的写入归属
单人按阶段复用 agents/feature/order-pay，不派工。显式团队在相同已批准基线创建独立工作区，负责人统筹 #000-111，独占 docs/tasks/000-111/tasks.md、集成和进度。沿用项目已有目录时先映射角色和写入范围，无法验证的布局不交给本助手派发。仅经授权推送集成候选到 feature/order-pay，保留本地角色分支。

| role | scope | 本地分支 | 可声明写入范围 |
| --- | --- | --- | --- |
| request | prd-new / prd-update / prd-legacy | agents/feature/order-pay-request | docs/tasks/000-111/spec.md |
| design | ui-ux | agents/feature/order-pay-design | designs/000-111/ |
| prototype | prototype | agents/feature/order-pay-prototype | prototypes/000-111/ |
| coding | feature | agents/feature/order-pay-coding | 授权的工程文件、模块设计和测试，排除前三类目录 |

跨角色图使用 feature，写任务逐项传 role、feature（order-pay）、taskId（000-111）、branch。任务号、功能名或批准的基准提交 base 不一致时，整组不派发。其他独立专业 scope 仅可写对应角色范围。两种 review 只读。需求确认后交设计，原型读同一规格与设计，编码读评审通过的模块方案与验收规则。用 needs 表示依赖，输入变更先撤销受影响的通过状态。不可用不同身份名冒充独立验证。负责人复核实际 Git 分支、真实路径和最终差异，脚本只能核对声明。
