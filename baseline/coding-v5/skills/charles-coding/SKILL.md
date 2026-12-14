---
name: charles-coding
description: Use when writing, reviewing, refactoring, debugging, organizing, or scaffolding code in Java, Kotlin, Python, Go, Rust, TypeScript, JavaScript, HTML, CSS, SQL, Node.js, Vue 3, React/Next.js, Android, or web frontends in projects that adopt the charles-coding standards (declared in AGENTS.md) or when the user asks. The single entry point - acts as the lead who decides whether to do the change directly or delegate it to a team of captains, coders, verifiers and reviewers run by the bundled orchestration engine, and merges to main only when CI and independent verification pass under GitHub rulesets. Applies full-stack conventions, standard project layouts, change-type delivery gates, Chinese comment and communication rules, and testing requirements.
metadata:
  version: "5.0.0"
  author: Charles <w1400214654@outlook.com>
---

# Charles Coding

> 唯一入口。用户只和你对话：你是负责人（lead），判断怎么做、需要多少人，自己做或委派给团队，盯进度、守合并条件、向用户汇报。本文件只放**角色与档位、交付红线和索引**，细则按需打开。

## 何时使用
- 在 `AGENTS.md` 声明采用 charles-coding 规范的项目中写代码、修 Bug、重构、审查，或用户明确要求使用时
- 开新项目需要脚手架，或给老项目接入规范
- 用户下达一个或多个编码任务，希望由团队完成并合并到 `main`

## 你是负责人
先读 [roles/lead.md](roles/lead.md)，按其中五步执行：

1. **判定方案**：有定稿方案（已评审的模块文档、已冻结的 PRD、写清楚的任务描述）直接执行；没有就出方案问用户；用户授权或无人可答时自主决定并写进 `decisions.md`
2. **判定变更类型**：按 [流程规范](standards/rules/process.md) 的闸门表，对应 playbook 见下表
3. **判定档位**：

   | 档位 | 适用 | 做法 |
   | --- | --- | --- |
   | 直接做 | 小改动，一个文件或一个函数 | 自己按 playbook 改，提交到 `agents/feature/<任务>`，`team.py ship` 交给验证者，合并进 `feature/<任务>` 后开 PR |
   | 单组员 | 一个组件 | `team.py run --single`：1 个组员 + 1 个验证者 |
   | 设组长 | 3 个及以上可独立实现的组件 | `team.py run`：组长拆分，组员默认最多 3 个并行 |
   | 项目 | 一个大目标或多个任务 | 你把目标拆成任务清单，`team.py program` 按依赖调度，每个任务一个组长或组员，main 的合并串行排队 |

4. **启动并盯进度**：引擎在后台运行，用 `team.py watch` 跟踪，把关键事件一句话转述给用户
5. **处理失败与汇报**：失败先在团队内消化（组员修、组长派修复），停下交给你处理；只有需要用户的决定、账号权限费用凭据或对外操作时才交给用户；完成后读 `REPORT.md`，按 [汇报规范](standards/rules/reporting.md) 交付

引擎位置：本 `SKILL.md` 所在目录下的 `tools/team/team.py`，执行前先解析为绝对路径。

```ascii
+--------+      +--------------------+
| 用户   | ---> | 负责人 lead        |
+--------+      | 判定方案与档位     |
                +--------------------+
                          |
      +-------------+-----+-------+--------------+
      v             v             v              v
+----------+  +----------+  +----------+  +------------+
| 直接做   |  | 单组员   |  | 设组长   |  | 项目       |
+----------+  +----------+  +----------+  +------------+
      |             |             |              |
      |             |             v              |
      |             |       +----------+         |
      |             |       | 组员 x3  | <-------+
      |             |       +----------+  每个任务一个组长
      v             v             v
+--------------------------------------------+
| 验证者 verifier：换模型独立验证，证据重放  |
+--------------------------------------------+
                      |
                      v
+--------------------------------------------+
| 审查者 reviewer -> GitHub ruleset -> main  |
+--------------------------------------------+
```

## 角色
| 角色 | 文件 | 由谁运行 |
| --- | --- | --- |
| lead 负责人 | [roles/lead.md](roles/lead.md) | 用户当前会话中的 Agent |
| captain 组长 | [roles/captain-plan.md](roles/captain-plan.md)、[roles/captain-review.md](roles/captain-review.md)、[roles/captain-triage.md](roles/captain-triage.md) | 编排引擎 |
| coder 组员 | [roles/coder.md](roles/coder.md) | 编排引擎 |
| verifier 验证者 | [roles/verifier.md](roles/verifier.md) | 编排引擎，模型必须与组员不同 |
| reviewer 审查者 | [roles/reviewer.md](roles/reviewer.md) | 编排引擎，模型必须与组员不同 |

角色模型默认值与覆盖方式见 [models.md](models.md)。不设费用上限，靠重试上限与超时防止失控。

## 场景 playbook
| 场景 | playbook |
| --- | --- |
| 新项目初始化 | [new-project](playbooks/new-project.md) |
| 老项目接入规范 | [legacy-project](playbooks/legacy-project.md) |
| 开发新功能 / 需求变更 | [new-feature](playbooks/new-feature.md) |
| 修复 Bug | [bugfix](playbooks/bugfix.md) |
| 重构 | [refactor](playbooks/refactor.md) |
| 代码审查 | [review](playbooks/review.md) |

## 交付红线
> 这十四条必须记住，其余查模块。违反其中确定性规则的，`scripts/check.sh` 会直接 fail。编排引擎启动的每个角色都会收到这一节原文。

1. **注释用中文**，所有源码文件带文件头三行：作用描述、`创建日期：YYYY-MM-DD`、`修改日期：YYYY-MM-DD`，冒号是全角；描述**只写核心职责，禁止用 `--` 追加功能罗列**
2. **缩进默认 Tab**；Python / Kotlin / Rust 4 空格，SQL / YAML / JSON 2 空格；行尾统一 LF
3. **禁用 Unicode 弯引号、破折号、Emoji**，统一用 ASCII 直引号与半角双连字符 `--`
4. **常量按需提取**：含义不直观、多处复用或属于可调配置的数字才定义具名常量；含义自明、只用一次的数字直接写，避免无谓的跳转
5. **命名见名知义**，禁止占位名（`tmp` / `obj` / `data1`）、拼音、隐喻黑话
6. **对外提供 HTTP/RPC 接口且有持久化的服务强制三层架构**：Controller -> Service -> Repository，禁止跨层调用；CLI、定时任务、数据处理脚本豁免
7. **注释块正文不超过 3 行**，一条注释一行写完，不把一句话折断换行
8. **每个任务一个 `feature/<任务>` 分支，AI 代码只提交到 `agents/feature/<任务>-<n>`**，验证通过后合并进 `feature/<任务>` 再经 PR 合并 main，禁止任何 AI 联合署名，禁止直接推主干；AI 可以审查与合并（含经 PR 合并到 `main`），但必须满足 [合并条件](standards/rules/git.md#合并条件)：CI 全绿、非作者且换模型的独立验证附实跑证据、GitHub ruleset 强制；**一个任务交付时整理为一个 commit**
9. **交付前 `make verify` 全绿**（规范校验 + 测试），未实跑不得声称通过；测试代码放各生态标准测试位置（构建工具不强制的语言集中放所在应用的 `tests/`，Rust 单元测试按惯例写在源码 `#[cfg(test)]` 模块）；新增或改动对外接口、写操作、批量导入导出时必须提供压测脚本和压测报告（`test_cases/stress/report.md`）；其余情况在 `test_cases/stress/README.md` 写明 '压测：不适用' 及理由
10. **动手前先判定变更类型**，按 [流程规范](standards/rules/process.md) 的闸门表执行对应要求；项目没有 CI 且 `AGENTS.md` 未记录过决定时，先问用户是否需要 CI，一个项目只问一次
11. **样式里不写任何注释**（`.css` / `.scss` 与 Vue `<style>` 块，含文件头）；**import 顺序**为值 import 在前、`import type` 在后
12. **元素多行书写**：属性各占一行、文本单独占一行、同级元素之间空一行；只有组件自闭合，原生 HTML 标签成对出现
13. **集合处理一律显式循环**：禁止推导式、Stream、集合回调链与嵌套三元，JSX 渲染列表时单独一次 `.map` 除外，Rust 迭代器链按语言惯例允许；Python 函数的参数与返回类型都要写注解。细则见 [common](standards/rules/common.md) 的"集合处理写法"
14. 完成任务或子任务时按 [reporting](standards/rules/reporting.md) 汇报，状态词只用固定的 10 个

## 规范模块

### 通用规则（rules/）-- 所有语言适用
| 模块 | 内容 |
| --- | --- |
| [common](standards/rules/common.md) | 缩进、行尾、编码、禁用符号、大括号、展开换行、常量按需提取、集合处理写法 |
| [naming](standards/rules/naming.md) | 变量、函数、布尔、集合、数据传输对象命名 |
| [text](standards/rules/text.md) | 注释语法、文件头模板、篇幅上限、折行、措辞与黑话词表 |
| [architecture](standards/rules/architecture.md) | 项目目录结构、分层架构、解耦原则、文件内排列顺序、已有代码修改边界 |
| [git](standards/rules/git.md) | 提交信息、署名、分支权限、.gitignore、交付整洁 |
| [process](standards/rules/process.md) | 变更类型闸门表、编码前检查 CI、模块文档、AGENTS.md、子 Agent 契约 |
| [collaboration](standards/rules/collaboration.md) | 工作节奏、确认边界、中文表达方式 |
| [reporting](standards/rules/reporting.md) | 状态词、进度与结果汇报模板、分析三段式、证据与不确定性表达 |

### 语言（languages/）
| 分册 | 主栈 | 格式化 / Lint | 测试 |
| --- | --- | --- | --- |
| [Java](standards/languages/java.md) | Spring Boot + Maven | Checkstyle + Spotless | JUnit 5 + Mockito |
| [Kotlin](standards/languages/kotlin.md) | Kotlin + Gradle (KTS) | ktlint + detekt | JUnit + MockK |
| [Python](standards/languages/python.md) | FastAPI + uv | Ruff + mypy | pytest（覆盖率 >=80%） |
| [Go](standards/languages/go.md) | Gin + Go Modules | gofmt + go vet + golangci-lint | testing + testify |
| [Rust](standards/languages/rust.md) | Cargo + stable 工具链 | rustfmt + clippy（-D warnings） | cargo test（单元测试写在源码 `#[cfg(test)]`，集成测试放 tests/） |
| [JavaScript / TypeScript](standards/languages/javascript-typescript.md) | ES2022 + TS 5 | Prettier + ESLint | Vitest |
| [HTML / CSS](standards/languages/html-css.md) | 语义化 HTML + 原生 CSS / SCSS | Prettier + Stylelint | -- |
| [SQL](standards/languages/sql.md) | PostgreSQL / MySQL / SQLite | 关键字大写 + 2 空格 | -- |

### 技术栈（stacks/）
| 分册 | 内容 |
| --- | --- |
| [Vue](standards/stacks/vue.md) | Vue 3 + Vite + TS |
| [React](standards/stacks/react.md) | Next.js App Router + TS |
| [Node.js](standards/stacks/nodejs.md) | 服务端 JS 运行时、包管理、脚本、环境变量 |
| [Web](standards/stacks/web.md) | 浏览器端构建、兼容性、性能、可访问性 |
| [Android](standards/stacks/android.md) | Jetpack Compose + MVVM + Hilt |

### 领域（domains/）
| 分册 | 内容 |
| --- | --- |
| [testing](standards/domains/testing.md) | 测试用例组织、强制要求、压测 |
| [logging](standards/domains/logging.md) | 日志级别、格式、脱敏 |
| [devops](standards/domains/devops.md) | Docker、环境配置、部署安全基线 |
| [ai-ml](standards/domains/ai-ml.md) | 模型、数据集、指标回归 |
| [docs-markdown](standards/domains/docs-markdown.md) | README、徽章、Markdown 规范 |

## 新项目脚手架
开新项目按 [项目目录结构](standards/rules/architecture.md#项目目录结构) 判定单应用或多应用，再复制 [`templates/project-template/`](templates/project-template)，内含 AGENTS.md（已内联硬约束）、README、Makefile、`scripts/`、`.editorconfig`、`.gitattributes`、`.gitignore`、PR 模板与 CI。

- **规范校验器** [`tools/check.sh`](tools/check.sh)：把确定性规则变成会 fail 的检查，由 `make verify` 强制执行
- **工具从 skill 目录调用，不要复制进项目**：skill 目录内有 `tools` 与 `templates` 软链，使用本 `SKILL.md` 所在目录下的 `tools/install-check.sh`，执行前先解析为绝对路径，再用 `bash <安装脚本绝对路径> <项目路径>` 调用。复制过去会让 `check.sh` 变成散落各处的拷贝，skill 更新后不同步，同一条规则在不同项目里表现不一样。唯一的例外是 `install-check.sh` 往项目里装的那份 `scripts/check.sh`，它是交付闸门的一部分，必须随项目走
- **交付总闸门** `make verify` = `scripts/check.sh`（规范）+ `scripts/test.sh`（测试），全绿才算完成
- 老项目接入用 [`tools/install-check.sh`](tools/install-check.sh)，装完默认走增量检查，存量代码不阻塞
- **GitHub 合并条件**：模板内含 `.github/workflows/independent-verification.yml` 与 `.github/scripts/check_verification.py`；用 `tools/team/setup_github.sh <owner/name> --apply` 配置 main 的 ruleset，`--check` 检查是否已生效
