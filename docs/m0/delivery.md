# 14 个 Skill 本地交付记录
> 下文记录当时的验收结果。历史目录与旧作业的最终去向见[回归迁移与清理](retirement.md)。

2026-12-14，执行身份为当前单 Agent。macOS arm64，Python 3.13、PyYAML 6.0.3、Node 24。本次范围为本地候选构建、独立加载、隔离同步、原型和样例验证。未变更个人配置、远端分支、保护规则或发布状态。[阶段表](stages.csv)和[验收表](acceptance.csv)保留初始计划，增量结果见[证据索引](evidence.csv)。未附真实平台回执的条目不可升级为平台通过。

## 候选及实跑

| 提交 | 校验对象 | 本地通过数 |
| --- | --- | --- |
| 9b4018b | V03 结果、覆盖率、证据与恢复 | 175 |
| a4a3ed7 | V04 独立测试入口及历史边界 | 178 |
| e27c272 | U01–03 七类目录预检、事务与卸载 | 187 |
| 6362572 | M2–7 全部入口与跨模块合同 | 194 |
| b3190a5 | 派工核权、需求标识与全量同步回归 | 195 |

最后一项暂存输入摘要为 `25c41fb2fa6225158c46fdce39204dae118ae1be3e99f6493428260847b3a141`。按 [README](../../README.md) 准备环境，运行 `make verify SNAPSHOT=commit REV=$(git rev-parse b3190a5) FORMAT=json` 时使用该提交的完整 SHA。工作区、索引和提交独立取证。测试名称、输入、授权、候选或平台变化须按影响重跑。上述计数只包含合同用例，不包含浏览器、服务、宿主和历史回归。

## M1.2 与 M1.3

- V03a、V03b 在 [test_evidence](../../tests/contracts/test_evidence.py) 以临时项目、失败、跳过、并发、缺项和模拟 CI 检查发现差异、AC 与 TC、覆盖率、取消、断点、脱敏、缓存与交付限制。补跑缺口保持独立。平台响应和压测输入为样本。
- V04a、ALLa 在隔离 HOME 中用 macOS sandbox 禁网并拒读工作仓库，先只复制 charles-test，后复制全套。Codex app-server 的 skills/list 分别发现 1 和 14 项，无加载错误。以包内 execute.py 实跑临时 unittest 用例并取得通过回执。14 份入口另经 quick_validate 检查。发现、脚本执行与模型选择分开计。未实测模型逐条选读轨迹。
- U01a–U03a、ALLc 见 [test_sync](../../tests/contracts/test_sync.py)。真实 Make 试验在移走历史目录的副本中创建 7 个客户端父目录。预览不创建 skills。首次同步每处 409 个文件及一份归属清单，共写 2870 项，重复同步零写入。仅在副本内给 graph/usage.md 追加换行，7 处各更新 auto、debug、feature、graph、refactor 五份副本及一份清单，共 42 项。逐文件比对后加入用户文件，显式卸载清除入口并保留全部用户文件。路径模拟未运行其他六款客户端软件。

## M2 与 M3

[跨模块用例](../../tests/contracts/test_toolkit.py) 从单目录副本加载。16 类模板均生成并校验受管摘要、CI 与 Compose 声明，拒绝覆盖已有项目。以下运行使用临时工程，依赖准备与测试独立于模板生成检查。

| 模板 | 实测 | 未验证范围 |
| --- | --- | --- |
| K01–02 Skill 和工具包 | make setup、make verify，执行输入脚本，隔离 Codex 分别发现 1 和 2 个入口 | 模型触发、其他宿主 |
| K03、K10 Python 和 Rust CLI | 原生构建、正常参数和缺参退出 | 其他平台 |
| K04、K13–15 静态网页、Vue、React、Next | 构建、浏览器点击和状态变化。Next 首次依赖准备失败，修订后在新目录重新安装验证通过 | React 专项异常恢复及多浏览器 |
| K05–09、K11–12 Java、Kotlin、Go、Gin、FastAPI、Rust、Node 服务 | 原生验证通过，启动后回环访问健康及未知路由分别返回 200、404 | 部署环境及业务输入异常 |
| K16 Kotlin Android | 模板生成和静态检查。make setup 缺 Gradle，检出旧版缓存和 SDK 管理工具，未发现 SDK 35 平台 | 构建、模拟器、安装与首屏 |

模板工作流经 actionlint 检查，Compose 通过配置校验。常驻 Redis 为 unless-stopped，一次性测试探针禁用重启。未实际重启设备。动态栈由入口引导识别后适配。ENGa–d 的旧项目接入、评审前停点、回归和取消为操作规则，未用真实模型跑完整任务。绘图三种输出经过结构断言，并在断网 Chrome 用 Mermaid 渲染含四节点三条边的样例。未安装 Draw.io，未声称 PNG 交付。

## M4 与 M5

UIa、PRDa 使用 Chrome 离线验证 1360 和 390 两种宽度。订单样例选中 128.30 与 71.70 后合计 200.00，核对取消焦点、Escape 恢复、权限和部分失败。移动商品验证变价、等待及售罄，内容页验证字号与返回。阅读页搜索 AC-001 并跳转到对应段落。

四种 PRD 入口分别从副本解析工作稿，检查 Task-001 的引用与反向定位。缺项、重复、无编号、循环前置及未经批准的文件格式均拒绝。离线包从同一份原文生成，样本 SHA-256 为 `62cba1b04d22d532d2da2ddd07d724be3c484672afe979e927fcd669c4da23f0`。Chrome PDF 与 LibreOffice DOCX 核对五个编号及金额，DOCX 用 LibreOffice 重开。PDF 内嵌 Noto Sans SC 子集。原始许可和来源见[字体说明](../../skills/charles-prototype/references/shared/handoff/fonts.md)。新增字符和文档接收端回退必须单独检查。未做真实业务签批。

## M6 至 M8

- AUTOa、MODEa、PRa–c 核对 13 个路由目标、口语需求指引、显式调用、写入冲突、依赖环、预算、取消、身份、候选和过期证据。编排只在 auto 包内。角色与回执是合成输入，不能签发可信检查。未启动付费团队，未登录控制仓库或安装 GitHub App。按 [FZ01](validation.md) 保留远端停点。ALLb 无同条件模型计量，Token 节省比例未知。
- ENDa 对照 [迁移台账](migration.csv) 的 373 条路径及 Git 对象，与 baseline 完全一致。旧工具的 Coding 两套回归、Git 和 Make 样例、团队模拟、PRD 及 ShellCheck 在隔离副本执行通过。新入口仅分发 skills 下的文件。无历史目录的独立副本已执行构建、同步、卸载及本地校验。最后在无历史目录的工作区复跑 195 项全通过，输入摘要与 b3190a5 暂存候选相同。
- 历史来源的等价迁移尚未逐项签收。当前 Actions 中旧回归、PRD 锁及 ShellCheck 仍引用 baseline。真实平台身份、完整宿主执行、Android、独立恢复及清理后 CI 未全部取证。暂保留原件，发布包排除 baseline。仓库清理前需用独立回归替换历史作业，重验清理候选并核对可恢复性。未发版。
