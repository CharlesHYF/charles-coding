# 执行已审核的本地测试

先读 [V01 计划规则](planning.md)。设计请求只使用 plan.py。execute.py 会在项目外还原候选并创建临时文件。仅适用于已核实可离线、可独立重复的可信项目。临时目录和环境白名单无法阻断恶意代码、网络或绝对路径写入。无法证明边界时，使用外部隔离环境或保留阻塞。

## 两步调用

1. 仅在明确获准收集和执行后，通过标准输入提交包含 request 的 JSON，运行 `python -I -B standards/testing/execute.py 项目目录`。本步还原快照和核对计划，不启动项目命令。对若干选区只提供已授权的 apps 或 suites。candidate 可为 worktree、staged、commit，最后一种另给 revision 为 HEAD 或完整提交号。PR 先核对实际待测提交。Git 对象要求仓库根目录。工作区也可无 Git。
2. 核实 AGENTS.md、环境、必跑项、依赖、脚本和原生入口，必要时带 constraintsReviewed、conditions 或 equivalent 重新预检。对每个准备执行的套件核查命令拆分、运行器版本、框架与 CI 重试、文件选择、外部副作用和清理方式。仅在实际等价且隔离已落实时将套件标识列入 review.local。授权由调用者核实，摘要仅用于防止审核后输入变化。
3. 保留原 request，另传 review 和 ledger，追加 `--run`。下面的值仅示意结构。使用本次预检所得 planDigest，禁止从目标项目加载审核信息。

```json
{
  "request": {"intent":"run","task":"orders","authority":"user-request","allow":["collect","test"]},
  "review": {"planDigest":"从本次预检取得","local":[".:unittest"]},
  "ledger": {"task":"orders","state":{},"retries":[]}
}
```

路径和工具链采用可信宿主的绝对位置。Node 使用内置测试运行器及随附报告器，验证基准为 Node 24。Python 使用当前解释器的 unittest。Make、Shell 与 npm 仅展开已审核子命令，不执行任意脚本。相同应用、层级、环境及参数的入口只运行一次并引用同一份本轮证据。每个叶节点使用新副本，若依赖共享写入或需要未还原依赖，禁止批准。显式 review.diagnostics 为真时，另允许受限的常量退出和副本内标记诊断，两者均不能证明测试通过。

## 环境与中断

- 独立执行区、临时 HOME 和 TMPDIR 随本次创建，按设备、目录身份与进程组核验清理。仅传最小环境。自定义环境、外部数据库、通知、队列、浏览器或共享服务尚无本地受管适配时停止相关项。noNetwork 还要求调用方确认外部断网隔离并设置 review.offlineIsolation 为真。
- 默认串行，前置失败只阻塞相关下游。监控进程和输出，静默 120 秒留检查记录。时限按套件共用，取消或超时时停止当前组，确认清理后处理其余允许项。禁止自行脱离进程组。residual 非空时核实路径、设备号、目录身份及进程归属后人工清理，禁止按名称批量删除。
- ledger.state 按套件标识传入已核实的先前状态。新任务可为空。发生过中断时必须带回已有记录，只有确认未启动的项可标为「未启动」。运行中、已完成、结果未知及其等价入口均不重放。先在原运行端核对进程、回执、写入和清理。执行端只在本次会话发出事件，持久化与恢复由 V03 接入。
- ledger.retries 合并同任务各层记录。每项需 cause、first、layer、instance、evidence、used 和 resolved。仅 review.retry 为真且启动明确因 EAGAIN 失败、尚未执行、资源已清理、同根因尚无重试时自动再试一次。保存首次结果，返回的 retries 交给后续调用。断言失败不自动重试。记录不全、超额和未闭环均不得放行。
- stage 为 reproduce、repair、refactor-baseline 或 add 时区分复现、修复、重构基线和补测。调用 reproduction 前必须独立核实目标故障特征和同条件输入。保留原始失败。该函数只核对同任务实例事件与修复候选，无法凭错误文本判断业务根因。

## 读结果

预检返回 0 仅代表生成计划。执行返回 0 表示本次选择的本地检查已通过，1 表示失败、超时或确认零执行，2 表示其余未完成或阻塞。先读 status、gaps、suites 和 residual，再按 evidence 下标查 attempts 的退出、原生事件、时限、尝试与清理。未选项回查原计划。事件中的用例标识与参数必须使用脱敏数据，原始 stderr 只留摘要。不得据此直接宣称交付通过、逐项覆盖充分或历史无回退。
