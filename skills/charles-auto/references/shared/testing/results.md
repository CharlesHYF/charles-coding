# 结果与恢复

执行协议沿用 [本地隔离](execution.md)。执行时可传 checks。history 按套件标识提供同口径 scope、found、renames 和 retired。links 每项包含 tc、ac 列表、suite、instances。limits 以应用为键填写百分比，项目未指定时对每个受影响的后端核心变更填 80。lines 各项提供 app、source、base、metric、tool、lines 和 covered，行以路径和行号组合。无可执行行传空列表，无测量结果省略记录。前端与 Skill 用关键场景，不以行数替代。

先看 assessment.headline，再查 gaps、failures 和 matrix。按请求、项目、额外观察、交付限制分列，说明变动、实测、未做和待确认。失败与未完成并存时先报失败。实例按阶段、应用、环境、套件、用例和参数区分。定向通过不能代替全量。knownFailures 仅传当前 inputs 对应的 suite 和可比依据。observations 只作附注。缓存限同平台、架构、工具链、锁及构建配置的非测试产物。

有 CI 时传已核实的 candidate、base 和 ci 矩阵，从可信平台取得每项 name、source（工作流路径）、job、system、matrix（实际各轴取值，无轴为空对象）、candidate、base、status，与计划逐组合核对。仅提供名称或缺任何必需项均不能通过。不支持的动态组合保留待核实。以 evidence.gate 对 commit、push、pr、merged 独立核验任务、目标与授权。expected 须从已核准的阶段清单取得，以唯一检查名映射到 source 和 ciOnly，不能从已收到的回执推导。只有项目指定的 ciOnly 项可在前两阶段待运行。输出仅是证据，不执行远端动作。

## 断点

获准记录时传仓库外现有私有目录的绝对路径 storage 和 review.persist 为真。未授权或 noPersist 为真时只保留会话结果。每轮独立目录，写意图、资源身份、进程、原生事件、清理及最终摘要。用例名、参数、业务文本仅传脱敏标识。不可限制敏感输出时停止该项。

恢复仅用原执行 request 重建快照，带 storage、run 和 review.reconcile 为真调用 execute.py 加 --recover。读取不重放动作。失效、断尾、锁冲突或回执未知时先核进程、外部写入与清理。仅在 valid 为真、重新授权并复核资源后把 remaining 作为新的定向选区重新预检，继承重试记录。始终保留原失败，交付按最终候选全量重跑。

## 执行前锁定分母

评审通过的 review.acceptance 逐项列 TC，review.links 指定每条 TC 的全部套件与实例。例如以下片段须按发现清单替换，不能从实跑成功集合反推。

```json
{"acceptance":{"AC1":["TC1","TC2"]},"links":[{"tc":"TC1","ac":["AC1"],"suite":"api","instances":["success"]},{"tc":"TC2","ac":["AC1"],"suite":"api","instances":["denied"]}]}
```

每个应用单列 review.limits 覆盖门槛。外部原生工具在 review.nativeExpected 按独立套件名登记 instances、app、environment、tool、attemptId。检查原始日志与执行授权后向 checks.native 传回执数组。每条带 suite、上述应用及运行身份、task、inputs、stage、evidence、clean、exit、found 和 actual（实例名与 pass、failure 或 skip 组成的二元数组）。清单、发现与实际须逐项对应，缺失和跳过不能充当通过。回执核对不证明来源可信，不替代内置套件或必需 CI。分别报告本次请求、全项目、最终交付及未验证平台。
