# charles-coding 工具包
Charles 已确认 14 个入口，包括 13 个可独立调用的专业 Skill 和可选的 charles-mode。公共规范统一维护，通过 make 同步。普通任务默认单 Agent，自动编排单独调用，两条路径遵循相同的基本交付标准。

## 版本管理
工具包与全部 Skill 从首个正式发行版起重新计版，不继承旧仓库版本。只有发版流程写入正式版本号。首发前不写占位版本，后续开发不提前写下一版。历史来源和第三方依赖各自保留原有版本。

## 选择工作方式
### 功能描述
`charles-coding` 仅为项目名。每个专业入口可独立匹配或直接调用。用户不确定该用哪个入口时可选 charles-mode。公共规范不注册为 Skill。发布包只发现正式入口，baseline 不参与安装。
### 入参要求
输入为用户目标、项目 AGENTS.md 和可选的显式入口。各入口优先读取 .charles/project.yaml，缺失时按任务识别项目，不强制先初始化。只有用户显式调用 `charles-auto` 才启动 多 Agent 编排。任务大小、失败次数和上下文余量不改变已选模式。

| 入口 | 参数与边界 | 返回 |
| --- | --- | --- |
| charles-feature | 新增能力或改变约定行为，接收需求 ID 或描述 | 模块文档与评审状态，通过后实现并验证 |
| charles-debug | 既定行为、实际表现、复现线索 | 根因、先失败后通过的回归证据 |
| charles-refactor | 不改变行为的范围 | 等价性证据，原断言保持 |
| charles-review | 指定差异 | 按严重度列出证据，默认只读 |
| charles-init | 新建、接入、升级或只读检查 | 最小可运行骨架、存量接入、规范升级或检查报告 |
| charles-auto | 显式委派、目标、可选预算 | 多 Agent 编排报告、验证结果和消耗 |
| charles-test | 项目、测试范围或上次运行记录 | 测试设计、执行、压测、补跑缺项及汇总 |
| charles-graph | 图的用途与描述 | 按场景生成并检查 Mermaid、ASCII 或 Draw.io 图 |
| charles-mode | 用户目标、已有上下文与限制 | 选择或按顺序串联适用入口，复杂任务先展示计划 |

### 返回与异常
默认采用单 Agent 流程。例子为 `$charles-debug 修复订单重复提交`，只读调试流程、适用栈和共同交付要求。自动模式复用同一场景，额外载入编排。缺少自动引擎时报告依赖，不能无声降级。初始化的提交、PR 与合并按 [charles-init](charles-init.md) 的授权范围执行。初始化按新建、接入、升级和只读检查分别处理，绘图按需引用。旧版已安装同名入口时先提示冲突，禁止静默覆盖。

## 验证与恢复
### 功能描述
本仓库执行本地验证和 GitHub Actions CI。按依赖锁文件缓存下载包，缓存未命中仍能完整安装。所有必跑测试每次执行。工具包用于其他项目时，遵循目标项目的验证要求。

所有写代码流程自动收尾，用户无需记得调用 charles-test。开始时按项目命令、受影响应用和依赖确定必跑集合。局部验证用于迭代，交付前执行项目要求的全量测试。规范检查失败也要继续执行能独立运行的测试。
### 入参要求
参数包括工作目录、代码快照（含未提交变更）、套件、命令、依赖、超时与日志位置。每完成一个套件即保存结果。
### 返回与异常
每项输出命令、退出码、耗时、实际执行证据和日志路径。失败、缺命令、零测试、超时、中断、被依赖阻塞均不能标为通过。独立套件继续，依赖项说明阻塞原因。恢复时可保留原始对照和进度证据，仅复用经核实仍有效的分析与非测试产物。历史通过记录不能抵扣当前阶段必跑验证。全部必跑项成功才能交付。预算用尽时保留进度并停止新委派，不能免验。

## 验收
- T01 同一修复默认不启动子 Agent，不读团队角色。跨模块任务和失败重试也保持单 Agent。显式调用 charles-auto 保留独立验证，两个入口均能在同一安装中被独立选中。
- T02 [两个复现样例](../audit.md) 中空脚本应失败，双应用应记录 a 失败和 b 已执行，整体失败。
- T03 中断后恢复能补齐遗漏项。改动共享依赖后不能复用旧的绿色结果。
- T04 新功能在评审前只输出方案，自动模式也遵守。修复模式保留复现失败证据。
- T05 固定模型、仓库快照和任务，分别对简单修复、跨模块功能跑三轮。对比 4.0 与新单人流程、5.0 与新自动流程，记录输入、缓存、输出 token、调用次数、耗时和验收通过率。无计量时标记未知。先确保验收无退化，再比较中位成本。

## 需求评审顺序
1. [charles-init](charles-init.md) 已复审通过，需求定稿。尚未进入实现。
2. [charles-feature](charles-feature.md) 已复审通过，需求定稿。尚未进入实现。
3. [charles-debug](charles-debug.md) 已复审通过，需求定稿。尚未进入实现。
4. [charles-refactor](charles-refactor.md) 已复审通过，需求定稿。尚未进入实现。
5. [charles-review](charles-review.md) 已复审通过，需求定稿。尚未进入实现。
6. [charles-test](charles-test.md) 已复审通过，需求定稿。尚未进入实现。
7. [charles-auto](charles-auto.md) 已复审通过，需求定稿。尚未进入实现。
8. [charles-graph](charles-graph.md) 已复审通过，需求定稿。尚未进入实现。
9. [charles-prototype](charles-prototype.md)、[通用 UI](charles-prototype-ui.md)和 [C 端 UI](charles-prototype-consumer.md)已统一复审通过，需求定稿。字体商用要求适用于整个 [PRD 系列](prd.md)。尚未进入实现。
10. [charles-prd-new](charles-prd-new.md) 与[文档工程规范及阅读页专项](charles-prd-reader.md)共 31 项决定、118 条验收场景。[第二次统一复审](../reviews/charles-prd-new-recheck.md)通过，需求定稿。尚未进入实现。
11. [charles-prd-legacy](charles-prd-legacy.md) 十二项已确认，56 条验收场景。[第二次正式复审](../reviews/charles-prd-legacy-recheck.md)通过，需求定稿。尚未进入实现。
12. [charles-prd-update](charles-prd-update.md) 十二项已确认，58 条验收场景。[第二次正式复审](../reviews/charles-prd-update-recheck.md)通过，需求定稿。尚未进入实现。
13. [charles-prd-review](charles-prd-review.md) 十二项已确认，58 条验收场景。[第二次正式复审](../reviews/charles-prd-review-recheck.md)通过，需求定稿。尚未进入实现。
14. [charles-mode](charles-mode.md) 二十项已确认，含 84 条验收场景。[首审](../reviews/charles-mode.md)九项意见已处理，[复审通过](../reviews/charles-mode-recheck.md)，需求定稿。尚未进入实现。

## 全局需求一致性评审
14 个入口均已定稿。[首次全局评审](../reviews/toolkit-consistency.md)发现两项执行边界待选择、七项公共约定待补齐。尚未进入实现。

## 安装兼容性验收
T06 在临时 HOME 预置 4.0、5.0、PRD 和同前缀的用户自建 Skill。预览零写入，安装后两个模式可以分别调用，升级与卸载只操作由本工具包管理的文件。冲突中止时原文件内容保持不变，回滚后摘要与安装前相同。不得直接调用 5.0 的旧 sync。

## 首版发布结构
### 功能描述
根目录 skills/ 下每个可安装入口独占一个同名目录。入口为 SKILL.md，引用文件、脚本和模板随目录安装。上表九个入口与 [PRD 方案](prd.md) 中五个入口平级。共享规则由 [同步模块](sync.md) 分发。
### 入参要求
输入为选定的 Skill 目录和目标客户端。只在显式调用 charles-auto 时启用自动编排。迁移期间 CI 分别检查发布目录与历史版本。
### 返回与异常
入口名全局唯一。缺资源或断链阻止发布。源码基线不得注册为第二套同名入口。默认分支只能通过 PR 合入。单 Agent 在 CI 通过后由 Charles 手动合并。自动化模式在 CI 与独立验证均通过后自动合并。分支生命周期见 [charles-init](charles-init.md)。

## 迁移收尾
Charles 已确认迁移完成后删除仓库内的 baseline/。先迁移所需规范、模板、脚本、测试、许可和示例，替换 CI、README 和文档中的旧路径。在不含 baseline/ 的干净检出中验证构建、安装、测试与 CI，确认通过后移除快照。保留历史来源与提交记录，不删除原始仓库。
