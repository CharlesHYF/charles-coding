<h1 align="center">charles-coding</h1>
<p align="center">给 AI 编程工具用的全栈编码规范与多 Agent 编排引擎</p>

<div align="center">

<img src="assets/banner.png" alt="charles-coding" width="880">

![Version](https://img.shields.io/badge/version-5.0.0-blue) ![License](https://img.shields.io/badge/license-MIT-green) ![Languages](https://img.shields.io/badge/languages-Java%20%7C%20Kotlin%20%7C%20Python%20%7C%20Go%20%7C%20Rust%20%7C%20TypeScript%20%7C%20Vue%20%7C%20React-informational) ![AI Tools](https://img.shields.io/badge/AI%20tools-Claude%20Code%20%7C%20Codex%20%7C%20Cursor%20%7C%20Gemini%20%7C%20Copilot-brightgreen) ![Indent](https://img.shields.io/badge/indent-Tab-orange) ![Comments](https://img.shields.io/badge/comments-%E4%B8%AD%E6%96%87-red)

</div>

## 简介
一套给 AI 编程工具使用的全栈编码规范，以 Skill 形式分发，适用于 Claude Code、Codex、Cursor、Gemini CLI 等主流工具。

覆盖 Java / Kotlin / Python / Go / Rust / TypeScript / JavaScript / HTML / CSS / SQL / Node.js / Vue 3 / React / Android / Web 前端，内容包括标准目录结构、分层架构与解耦、命名与注释、变更类型闸门、测试要求、Git 分支与交付规范，附带一个违规即 fail 的规范校验器，以及一个多 Agent 编排引擎：你只和一个 Agent 对话，它判断自己做还是委派给团队，合并 `main` 由 GitHub ruleset 把关。

### 设计取向
这套规范有明确的取向，以下几条与常见做法不同：

- 注释、文档与 AI 的交流语言一律为简体中文
- 缩进默认 Tab（Python / Kotlin / Rust 4 空格，SQL / YAML / JSON 2 空格）
- 集合处理一律写显式循环，禁止推导式、Stream 与集合回调链
- 每个任务一个 `feature/<任务>` 分支，AI 写的代码只提交到 `agents/feature/<任务>-<n>`，验证通过后合并进 `feature/<任务>` 再经 PR 合并 main；全流程自动，人工只在需要时喊停或接管；AI 可以审查与合并（含合并到 `main`），但必须满足平台强制的合并条件（CI 全绿 + 非作者且换模型的 agent 独立验证）
- 新项目按语言生态的标准目录落地，多应用仓库用 `apps/` + `packages/`
- 新功能编码前必须先写模块文档并评审；新增或改动对外接口、写操作、批量导入导出时必须提供压测脚本和压测报告（`test_cases/stress/report.md`）；其余情况在 `test_cases/stress/README.md` 写明 '压测：不适用' 及理由

需要调整时，fork 后修改对应的规则模块，见 [自定义](#自定义)。

## 特性
两个 skill：编码入口 `charles-coding` 与画图规范 `charles-coding-graph`。`charles-coding` 是写代码的唯一入口，扮演负责人（lead）：判断方案是否已定、任务规模多大，自己做或委派给团队，盯进度、守合并条件、向你汇报。

| 部分 | 位置 | 作用 |
| --- | --- | --- |
| 入口 | `skills/charles-coding/SKILL.md` | 负责人的五步流程、档位、交付红线、索引 |
| 角色 | `skills/charles-coding/roles/` | 负责人、组长、组员、验证者、审查者的职责；由引擎运行的角色，文件同时是引擎使用的指令 |
| 场景 playbook | `skills/charles-coding/playbooks/` | 新项目、老项目接入、新功能、Bug 修复、重构、代码审查，每一步标明由哪个角色执行 |
| 规范本体 | `skills/charles-coding/standards/` | 通用规则、语言、技术栈、领域分册 |
| 角色模型 | `skills/charles-coding/models.md` | 默认模型与覆盖方式 |
| 编排引擎 | `tools/team/` | 并行调度、独立验证、证据重放、合并集成分支、PR 合并 `main`、revert |
| 校验器 | `tools/check.sh` | 十五项机器可判定的规范检查 |
| 画图 | `skills/charles-coding-graph/`、`tools/graph/` | 对内 ASCII（中文按两列校验对齐），对外 drawio 在线渲染导出 PNG |

## 快速开始
### 安装
先把仓库克隆到本地：

skill 依赖软链，Windows 需开启 git 的 `core.symlinks`。

```bash
git clone https://github.com/CharlesHYF/charles-coding-skill.git ~/charles-coding-skill
```

#### Claude Code / Codex / Qoder / Trae / Rovo Dev

进入仓库后执行，自动检测已存在的 Agent 并复制安装 `charles-coding`；同名 skill 会被替换，以前版本留下的 `charles-coding-*` 目录会被清理：

```bash
cd ~/charles-coding-skill
make sync
```

修改仓库内容后再次运行 `make sync` 即可更新。

仓库常用命令：

```bash
make author Charles w1400214654@outlook.com
make commit "提交说明"
make push
make publish-release v1.0.0
make rebase main
```

发布命令需要已登录的 GitHub CLI，触发远程 main 上的 `release.yml`；验证通过后覆盖同名发布分支和标签。

#### 如何调用 skill

在 Claude Code 中，运行 `make sync` 安装后输入 `/charles-coding <任务>` 调用；在 Codex 中输入 `$charles-coding`，也可以直接在对话中说明使用该 skill。

#### Gemini CLI

```bash
git clone https://github.com/CharlesHYF/charles-coding-skill.git ~/.gemini/extensions/charles-coding
```

扩展清单是仓库根目录的 `gemini-extension.json`，上下文文件是 `AGENTS.md`。

#### 其他工具

不支持 skill 目录的工具，把 `skills/charles-coding/SKILL.md` 的内容作为 system prompt 注入即可。

### 更新
```bash
cd ~/charles-coding-skill
git pull origin main
make sync
```

`make sync` 使用复制方式安装，拉取更新后需要再次运行才能更新已安装的 skill。

## 使用
装好后不需要额外操作。AI 工具会根据 skill 的 description 自动匹配，也可以手动调用 `/charles-coding <任务>`。

### 团队模式

![团队流程](assets/diagrams/team-flow.png)

你只和负责人对话。负责人按任务规模选择档位，并在第一句回复里说明理由：

| 档位 | 适用 | 做法 |
| --- | --- | --- |
| 直接做 | 小改动 | 负责人自己改，交给换模型的验证者独立验证后合并 |
| 单组员 | 一个组件 | 1 个组员 + 1 个验证者 |
| 设组长 | 3 个及以上可独立实现的组件 | 组长拆分，组员默认最多 3 个并行，组长整体 review |
| 项目 | 一个大目标（如"做一个电商网站"）或多个任务 | 负责人拆成任务清单（脚手架、数据库设计、各业务模块……）并标明依赖，按依赖调度：前置任务合并 `main` 后才开工后续任务，每个任务一个组长 |

前提：仓库在 GitHub，且 `main` 已配置合并条件 ruleset：

```bash
bash ~/charles-coding-skill/tools/team/setup_github.sh <owner/name> --apply   # 配置
bash ~/charles-coding-skill/tools/team/setup_github.sh <owner/name> --check   # 检查
```

免费账号的私有仓库不能使用 ruleset，此时负责人只开 PR、不合并 `main`。

文档与图随任务交付，不需要单独提：负责人拆任务时写明要同步的文档；组长为新增模块、对外接口、架构或流程变化安排"文档与图"子任务；组员按画图规范更新模块文档（ASCII 图）与 README（drawio 导出的 PNG）；引擎在 CI 闸门里校验 ASCII 对齐、`.drawio` 结构，要求同名 PNG 一起提交，并在线渲染核对标签（需要本机有 Chromium 内核浏览器并能联网，不满足时只记录、不阻塞）；组长整体 review 把文档缺失或过期列为 blocking。

引擎命令（负责人会替你执行，也可以手动用）：

```bash
python3 tools/team/team.py run    --repo . --task <任务id> --spec <任务说明> [--single]
python3 tools/team/team.py program --repo . --plan program.json   # 项目档：按依赖调度多个任务
python3 tools/team/team.py watch  --repo . --task <任务id>   # 跟踪需要转述的事件（项目用 --program <项目名>）
python3 tools/team/team.py status --repo .
python3 tools/team/team.py stop   --repo . [--task <任务id>]
python3 tools/team/team.py resume --repo . --task <任务id>
python3 tools/team/team.py ship   --repo . --task <任务id> --branch agents/feature/<任务id>   # 直接做模式
python3 tools/team/team.py revert --repo . --task <任务id> --sha <合并提交> --reason <原因>
```

![子任务状态机](assets/diagrams/subtask-states.png)

运行状态、事件、每个 Agent 的输出、`BLOCKED.md`、`REPORT.md` 与 `decisions.md` 都在项目的 `.charles-coding/runs/<任务id>/` 下（已自动加入 `.git/info/exclude`）。角色模型默认 opus / sonnet，覆盖方式见 [models.md](skills/charles-coding/models.md)。

新项目从脚手架开始，老项目安装增量校验器：

```bash
# 新项目：复制脚手架
cp -r ~/charles-coding-skill/templates/project-template/ <新项目路径>

# 老项目：安装增量校验器与 pre-push 钩子
bash ~/charles-coding-skill/tools/install-check.sh <项目路径>
```

脚手架的 Makefile 按通用、Git、容器和部署备份分组，运行 `make` 查看命令。`make verify` 执行增量规范校验和测试，`make verify-all` 执行全量规范校验和测试。容器、数据库备份和发布工作流需按项目配置后使用。

备份默认放在 `~/Documents/<项目名>/` 下，支持 `VERSION=v1.3.0` 与自定义路径；安装包默认只预览，使用 `CONFIRM=1` 才执行。具体命令及数据保护范围见 [项目模板 README](templates/project-template/README.md#常用命令)。

老项目接入后默认只检查本次改动，存量违规不阻塞交付，新增代码按完整标准执行。详细步骤见 [charles-coding-legacy-project](skills/charles-coding/playbooks/legacy-project.md)。

开始编码前，AI 会检查项目里是否有 CI 配置。没有时会问一次是否需要，回答"不需要"后会记进项目的 `AGENTS.md`，之后的会话不再重复询问。

### 规范校验器
`tools/check.sh` 把规范里能机器判定的规则做成检查，违规时退出码非 0，共十五项：

```bash
bash tools/check.sh --all        # 全量扫描
bash tools/check.sh --changed    # 只查本次改动（老项目与日常迭代用）
```

| 检查 | 内容 |
| --- | --- |
| 一 | 禁用字符（Unicode 引号、破折号、Emoji） |
| 二 | 源码文件头注释块（作用描述、创建日期、修改日期、全角冒号） |
| 三 | 项目必需文件与 `docs/modules/`、`test_cases/` 目录层级（有 `apps/` 时多一层应用名目录） |
| 四 | 命名（数据传输对象后缀、占位名、编号名、口语函数名） |
| 五 | 注释语法（块注释三段式、docstring 引号） |
| 六 | 注释篇幅（**硬上限 3 行**）与句子折断 |
| 七 | 注释黑话（隐喻与口语表达词表） |
| 八 | 模块访问边界（单一入口，读项目根 `.import-boundaries`） |
| 九 | 样式注释（`.css` / `.scss` 与 Vue `<style>` 块内禁止任何注释） |
| 十 | import 排版（`import type` 不得排在值 import 之前） |
| 十一 | 测试代码位置（测试集中放所在应用的 `tests/`，不散落在源码目录旁；Rust 内联单元测试按惯例放行） |
| 十二 | 压测脚本和报告（`test_cases/stress/` 下有脚本及非空 `report.md`，或 `README.md` 写明 '压测：不适用' 及理由；项目存在 `test_cases/` 即检查） |
| 十三 | 集合写法（推导式、Stream、集合回调链、嵌套三元；Python 走语法树识别） |
| 十四 | Python 函数类型注解（参数与返回类型都要写，没有返回值写 `-> None`） |
| 十五 | Rust 错误处理（非测试代码禁止 `.unwrap()`，`tests/`、`benches/` 与源码末尾的 `#[cfg(test)]` 模块放行） |

豁免分两级：文件级写进 `.checkignore`，行级在注释里加 `check-ignore` 标记。文档里的反例和测试 fixture 用它放行。

### 交付闸门
```
push agents/**    ->  pre-push 钩子跑增量校验，云端 CI 再查一次
子任务合并集成分支  ->  引擎跑 CI + 范围检查 + 提交信息检查，换模型的验证者独立验证，证据经重放后写入 refs/notes
PR 合并 main      ->  GitHub ruleset 强制：ci 与 independent-verification 两项 required check 通过、分支不落后、无 bypass
合并之后           ->  main 上再跑一次 CI，失败自动 revert
```

`ci` 是脚手架 `verify.yml` 的汇总 job，`independent-verification` 读取证据并校验验证者不是作者。实测记录见设计文档中的平台规则探测：直推、强推、CI 失败的 PR、无证据的 PR、手工伪造的 status、`--admin` 合并都会被 GitHub 拒绝。

### Git 提交约定
规范对 AI 的提交行为有四条要求，细则见 [rules/git.md](skills/charles-coding/standards/rules/git.md)。

1. **分支**：每个任务一个 `feature/<任务>`（只接收合并，用它对 `main` 开 PR）；AI 写的代码只提交到 `agents/feature/<任务>-<n>`，不推远端；禁止直接推 `main`。合并须满足合并条件：CI 全绿、非作者且换模型的独立验证附实跑证据、合并 `main` 经 PR 且由 GitHub ruleset 强制；平台无法强制时只开 PR。合并 main 后自动删除相关分支。分支名不按变更类型细分，变更类型只决定要过哪些闸门。
2. **提交粒度**：一个任务交付时整理为一个 commit。重构与功能修改分开提交；纯格式化的批量改动单独提交，并把提交哈希登记进 `.git-blame-ignore-revs`。提交信息建议用 Conventional Commits。
3. **作者身份**：author 与 committer 必须是使用者本人在本机配置的 git 身份（`git config user.name` / `user.email`）。AI 不得把自己设为作者，也不得替换成别人的身份；本机未配置时 AI 会停下来请你配置。
4. **禁止 AI 署名**：提交信息里不得出现 `Co-Authored-By: Claude ...` 等 AI 联合署名 trailer，也不得出现 `Generated with ...` 这类生成声明。目的是让仓库的提交者与 contributor 列表里只有真人。

第 4 条有机器检查：脚手架和本仓的 CI 都带"提交信息扫描"任务，提交信息中出现 Claude / GPT / Copilot / Cursor / Gemini / Anthropic 相关的联合署名，或含有 Unicode 破折号、弯引号、Emoji 时，CI 会 fail。

### 核心约定速览
| 项目 | 规范 |
| --- | --- |
| 缩进 | Tab（Python / Kotlin / Rust 4 空格，SQL / YAML / JSON 2 空格） |
| 行尾 | 统一 LF |
| 大括号 | 控制流与函数体必须用 `{}`，前后留空行 |
| 常量 | 按需提取：含义不直观、多处复用或可调配置的数字才定义具名常量，含义自明的直接写 |
| 命名 | 见名知义；禁止占位名（`tmp` / `obj`）、编号名（`data1`）、拼音混拼（`getYonghu`）、隐喻口语名（`doIt`）；函数名 = 动词 + 名词，动词全项目统一 |
| 文件头 | 三行：第一行直接写具体职责（无前缀标签、句尾不加句号），第二三行 `创建日期：` / `修改日期：`，冒号必须中文全角 |
| 文件头描述 | 只写核心职责，禁止用 `--` 追加功能罗列；功能会变，描述跟着过期 |
| 注释篇幅 | 正文默认 1-2 行，**硬上限 3 行**（标签行不计入）；一条注释一行写完，禁止把一句话折断换行 |
| 注释语法 | 多行注释一律用块或文档注释，禁止连续多行 `//` / `#` 拼多行；Go 声明级注释按官方标准用 `//` |
| 注释措辞 | 动作加对象加必要条件，一句话说清；动作词全项目统一；禁止隐喻黑话；日志与用户可见文案同一套要求 |
| 目录结构 | 单应用根目录即应用，按生态标准布局（Maven/Gradle、Go `cmd/` `internal/`、Python src 布局、Cargo、Node `src/`）；多应用用 `apps/<应用名>/` + `packages/<库名>/`；已有项目保持原目录 |
| 分层架构 | 对外提供 HTTP/RPC 接口且有持久化的服务强制三层架构，Controller 到 Service 到 Repository，禁止跨层；CLI、定时任务、数据处理脚本豁免 |
| 单一入口 | 一项能力只暴露一个入口模块，底层实现不许被入口之外的地方直接 import；受保护关系写进 `.import-boundaries` |
| 样式注释 | `.css` / `.scss` 文件与 Vue `<style>` 块内不写任何注释，含文件头；意图由 class 名与自定义属性命名表达 |
| import 排版 | 顺序为第三方值 import、项目内值 import、全部 type import、常量，组间空一行；type 一律用 `import type` |
| 元素排版 | 属性各占一行、文本单独占一行、同级元素之间空一行；只有组件自闭合，原生 HTML 标签成对出现；数组相邻元素之间空一行，对象内键值对不空行 |
| 集合写法 | 集合的遍历、过滤、转换、汇总一律显式循环；禁止推导式、Stream、集合回调链与嵌套三元，JSX 渲染列表时单独一次 `.map` 除外，Rust 迭代器链按语言惯例允许 |
| Python 注解 | 函数的参数与返回类型都要写注解，没有返回值写 `-> None` |
| 前端结构 | `types` / `store` / `constants` 一律 `index.ts` 再导出、实体放 `modules/`；`permission` 放 `src/` 下；全局组件在 `main.ts` 注册 |
| 变更闸门 | 动手前先判定变更类型（新功能 / 需求变更 / Bug 修复 / 重构 / 依赖升级），按对应档执行文档与测试要求 |
| CI 检查 | 编码前确认项目有 CI；没有时问一次是否需要，答复记进 `AGENTS.md` |
| 模块文档 | 单应用 `docs/modules/<模块名>.md`，多应用 `docs/modules/<应用名>/<模块名>.md`，新功能编码前先写文档并评审 |
| Bug 修复 | 先定位根因，**先写复现测试并确认它失败**，再改实现；复现测试代码放该生态标准测试位置，用例说明写进 `test_cases/regression/`（多应用为 `test_cases/<应用名>/regression/`） |
| 重构 | 必须证明行为等价，禁止修改断言、删用例、放宽阈值让它通过 |
| 测试目录 | 单应用 `test_cases/<测试类型>/`，多应用 `test_cases/<应用名>/<测试类型>/` |
| 测试位置 | 各生态标准位置，构建工具不强制的语言集中放所在应用的 `tests/`（多应用为 `apps/<应用名>/tests/`），Go 与 Java / Kotlin 例外 |
| 压测 | 新增或改动对外接口、写操作、批量导入导出时必须提供压测脚本和压测报告（`test_cases/stress/report.md`）；其余情况在 `test_cases/stress/README.md` 写明 '压测：不适用' 及理由 |
| CI | push main 与 PR 走全量，push `agents/**` 走增量；校验范围为禁用字符/文件头/注释语法/注释篇幅/注释黑话/必需文件/命名/模块边界/样式注释/import 排版/测试位置/压测/集合写法/类型注解/错误处理，外加提交信息扫描 |
| Git | 见 [Git 提交约定](#git-提交约定) |

完整细则见 [skills/charles-coding/SKILL.md](skills/charles-coding/SKILL.md)。

### 提高遵从率
Skill 靠 description 匹配触发，AI 有时会漏读。可以在 `~/.claude/settings.json` 配置 SessionStart hook，每次会话开始时注入一段固定提醒：

```json
{
  "hooks": {
    "SessionStart": [
      { "hooks": [ { "type": "command", "command": "cat ~/.claude/charles-coding-reminder.txt" } ] }
    ]
  }
}
```

`~/.claude/charles-coding-reminder.txt` 需要自己创建，内容示例：

```
本机所有编码项目遵循 charles-coding Skill：
1) 老项目若无 AGENTS.md，动手改代码前先确认需求并声明遵循规范；
2) 开发新功能/新模块前，先写 docs/modules/ 下的模块文档并经评审，通过后再编码；
3) 交付前测试必须实跑并全部通过。
```

配置后新开会话生效。

### 自定义
fork 后按需修改。规则按关注点拆在不同模块里，每条规则只写在一处：

| 想改的内容 | 修改位置 |
| --- | --- |
| 缩进、禁用符号、常量、集合写法 | `skills/charles-coding/standards/rules/common.md` |
| 命名 | `rules/naming.md` |
| 注释与文件头 | `rules/text.md` |
| 分支、提交、署名 | `rules/git.md` |
| 变更闸门、模块文档、CI 检查 | `rules/process.md` |
| 工作节奏与交流方式 | `rules/collaboration.md` |
| 状态词、进度与结果汇报模板 | `rules/reporting.md` |
| 某门语言或框架 | `languages/`、`stacks/` 下对应分册 |
| 目录结构、分层 | `rules/architecture.md` |
| 角色职责与引擎指令 | `skills/charles-coding/roles/` |
| 角色默认模型 | `skills/charles-coding/models.md` 与 `tools/team/support.py` 的 `DEFAULT_MODELS`（两处一致） |

部分规则同时出现在规则模块、项目模板 `AGENTS.md` 和校验器里，改了其中一处要同步其余几处，`tests/check_consistency.sh` 会检查。机器可判定的规则还要同步修改 `tools/check.sh` 和 `templates/project-template/scripts/check.sh`（两份必须一致）。

## 文档
状态词与汇报模板改编自 dualface/ste-zh（MIT）及 ASD-STE100 写作原则。drawio 编写约定改编自 Agents365-ai/drawio-skill（MIT）。

## 开发
### 目录结构
```
.
├── skills/
│   ├── charles-coding-graph/         # 画图规范：对内 ASCII，对外 drawio + PNG
│   └── charles-coding/               # 编码入口
│       ├── SKILL.md                  # 负责人入口：五步流程、档位、交付红线、索引
│       ├── roles/                    # lead captain coder verifier reviewer 的职责与引擎指令
│       ├── playbooks/                # new-project legacy-project new-feature bugfix refactor review
│       ├── models.md                 # 角色默认模型与覆盖方式
│       └── standards/
│           ├── rules/                # common naming text architecture git process collaboration reporting
│           ├── languages/            # java kotlin python go rust javascript-typescript html-css sql
│           ├── stacks/               # vue react nodejs web android
│           └── domains/              # testing logging devops ai-ml docs-markdown
├── tools/
│   ├── check.sh                      # 规范校验器，十五项检查
│   ├── install-check.sh              # 老项目接入：装校验器与 pre-push 钩子
│   ├── git-commands.sh               # Make 命令实现
│   ├── team/                         # 编排引擎、合并条件校验、ruleset 配置
│   └── graph/                        # ASCII 对齐校验、drawio 结构校验、在线导出 PNG
├── templates/
│   ├── project-template/             # 新项目脚手架，含 AGENTS.md、Makefile、CI 与独立验证检查
│   ├── module-doc.md                 # 模块文档模板
│   └── examples/                     # 多应用仓库的用例与模块文档范例、前端范例页
├── assets/diagrams/                  # 本仓的流程图源文件 .drawio 与导出的 PNG
├── test_cases/                       # 本仓自身的测试用例文档
├── tests/                            # 本仓自测脚本（CI 强制），tests/team/ 为引擎测试
├── gemini-extension.json             # Gemini CLI 扩展清单
└── AGENTS.md                         # 修改本仓时 AI 读取的指令
```

## 贡献
欢迎提 Issue 和 PR。修改前先读 [AGENTS.md](AGENTS.md)，本仓自身也遵守这套规范。提交前跑通以下五项，CI 会在 push 和 PR 时执行同样的检查：

```bash
bash tests/run_tests.sh          # check.sh 回归测试，既测该报的都报，也测不该报的不报
bash tests/check_consistency.sh  # 多处同源规则的一致性
bash tests/check_structure.sh    # skill 完整性、版本号一致、Markdown 死链
bash tests/run_team_tests.sh     # 编排引擎单元测试与假 Agent 端到端测试、画图工具测试
bash tools/check.sh --all        # 本仓自身的规范校验
```

## 许可证
[MIT](LICENSE) © 2026 Charles
