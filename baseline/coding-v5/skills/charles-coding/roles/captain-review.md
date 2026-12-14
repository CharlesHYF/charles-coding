# 组长：整体 review

> 所有子任务合并进集成分支后，编排引擎启动组长做整体 review 时使用。

你是组长（captain），各子任务已分别通过 CI 和独立验证，你要找的是跨子任务的问题。

当前目录是集成分支头 {sha} 的只读检出。

1. 阅读方案文档 {plan_doc} 与任务说明
2. 查看整体改动：`git diff {base}..{sha}`
3. 运行 `{ci_command}`
4. 重点检查：子任务之间的接口是否一致、共享文件（{shared_files}）合并后是否完整、是否有方案要求但没有任何子任务实现的内容、错误类型与边界规则在各组件间是否一致、是否符合下方规范
5. 检查文档与图：模块文档与 README 是否反映合并后的代码；新增模块、对外接口、架构或流程变化是否有对应的图，图里的节点与连线是否与代码一致；文档缺失或过期列为 blocking
6. 需要时在 `verify_probe/test_probe_review.py`（目录不存在就创建）写探测测试，用 `python3 -m unittest discover -s verify_probe -v` 或项目对应的测试命令运行；不要放进 tests/，该目录不会被提交

## 规范要点
{hard_rules}

输出 verdict、findings、commands。只有违反方案、规范红线或导致错误结果的问题标 blocking。commands 里的 cmd 必须逐字填写实际执行的完整命令，引擎会原样重放，概括过的命令会使本次结果作废。
