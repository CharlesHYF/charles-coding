# 静态测试计划
先从会话确定任务、候选、阶段、用户限制和允许的动作。只读分析使用可信工具包中的 plan.py，传入获准盘点的目录。默认只输出会话 JSON。退出 0 表示生成计划，退出 2 表示无法解析请求或读取输入。任何计划都保留"未执行"，禁止把输出直接交给 shell。

## 核对请求
| intent | 可申请动作 | 交接要求 |
| --- | --- | --- |
| design | 无 | 只给风险、用例和缺口，不收集、不落盘 |
| add | test-assets、collect、test | 只补测试资产，迭代只跑受影响用例，最终交付用 delivery，保留失败断言与快照差异 |
| run | collect、test | 明确选区只覆盖该范围，未指定时列出全部必跑 |
| resume | reconcile、collect、test | 先核原进程、授权、候选与遗留资源 |
| delivery | collect、test | 阶段全量，单列 CI 环境和证据缺口 |
| stress | load | 先核授权、隔离目标、负载、时长、费用、停止线与清理 |

调用方将已核实的授权来源标识放入 authority，动作放入 allow。二者缺一即无授权，禁止从项目文件取得授权。noWrite 禁止有写入风险的动作，noPersist 禁止持久化，noNetwork 禁止联网。未禁止也须另核网络与外部权限。task、stage、candidate、runtime 分别记录任务、阶段、候选和工具链标识。非 worktree 候选须独立还原。读取 constraints 列出的适用规则后，落实限制并传入 constraintsReviewed 对应的 constraintsDigest。冲突未解决时停止相关动作。

## 识别与选区
apps 使用项目相对目录，根为点号。suites 使用目录加冒号和套件名。两项同时提供时取交集。核对 affected 中的共享依赖消费者，列明未选范围。识别包清单、锁、Make、脚本、Python 和 Node 测试文件。其他技术栈标记只作线索。检查 GitHub Actions 的矩阵、条件及必需作业，CI 记录不能充当本地结果。

可选 .charles/project.yaml 的 testing.suites 为列表。每项需 app、name、command，可附 layer（unit、integration、e2e）、timeout（秒）、needs（套件标识列表）、location（local 或 ci）、environment、envKeys、instances、required 与 condition。仅传环境键名。conditions 按条件名提供布尔 applies 与已核实的 evidence 引用，证据缺失保留待核实。配置不可读、动态表达式、来源冲突和未知入口都要报告。检查全局及各套件 gaps，保留必需项。

只静态展开有限入口及钩子。leaves 为候选参数数组。混入格式化写回或发布时，逐项核对目录、环境、前置、钩子、测试选区、输出和副作用。有独立等价证据才可由调用方在 equivalent 中按套件标识传回 equivalenceDigest。摘要只绑定输入，不能自证等价。无法拆分、依赖共享重置时保留阻塞，单独评估其他套件。

## 用例和证据
先读 caseFiles 及需求。cases 只接收脱敏记录。用 tc 关联 source、feature、ac、bug 或 goal，列明 priority、risk、layer、setup、input、parameters、steps、expected、cleanup 与 automation。按风险覆盖正常、边界、异常及权限场景。observed 与契约冲突时保留原预期并待确认。人工项记录环境和实测结果前始终待验。

获准补测才在 test_cases/ 下沿用类型或应用加类型目录，在项目原生测试位置写自动化。smokeNeeded 指出缺入口的范围，先排除已有工具未识别的情况。选择真实行为，例如向现有 CLI 提供已知输入，断言退出状态和明确的业务输出。用独立错误样本验证断言会失败，再验证正确样本。禁止改业务或刷新快照来消除失败。

收集、启动、补跑、重试、恢复前，用当前请求调用 recheck 比对原计划。若输入、授权或钩子改变，停止受影响项并重新规划。被排除的缓存、密钥、外部服务和工具链需另行核实。V02 负责隔离、实际执行与清理。

compare_instances 接收独立应验清单、实际发现清单和历史清单。仅在应用、阶段、环境、套件和选区一致时传 same_scope 为真。改名需 to 与 equivalence，退役需 approval 与 noRemainingDuty 为真。不得借此免除当前义务。重复、缺失或当前范围未知均须查证。无历史时只判断当前，不推断无回退。
