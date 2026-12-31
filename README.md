<h1 align="center">charles-coding</h1>
<p align="center">从产品原型、需求评审到编码与交付的 15 个独立 Skill</p>
<div align="center">

![Python](https://img.shields.io/badge/Python-3.10%2B-376996) [![Release](https://img.shields.io/badge/Release-v1.1.0-3159D5)](https://github.com/CharlesHYF/charles-coding/releases/tag/v1.1.0) [![Toolkit CI](https://github.com/CharlesHYF/charles-coding/actions/workflows/ci.yml/badge.svg)](https://github.com/CharlesHYF/charles-coding/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/License-MIT-166455)](LICENSE)

</div>

[HTML 使用手册](docs/guide/index.html) · [PDF 手册](output/pdf/charles-coding-guide.pdf) · [快速安装](#快速开始) · [试跑订单样例](#使用) · [选择入口](#选择入口) · [开发与验证](#开发)

## 简介
charles-coding 把产品、设计和工程任务拆成 15 个可单独安装的 Skill。你可以从一句模糊的需求开始，也可以直接指定一个入口，生成原型、审查代码或运行测试。

发布版本 v1.1.0

新增 `charles-ui-ux`，贯通需求澄清、交互原型、编码和分层测试。查看[发布说明](https://github.com/CharlesHYF/charles-coding/releases/tag/v1.1.0)。

## 特性
- **按场景选入口**。默认单 Agent，需要分工和独立复验时显式调用 `charles-auto`。
- **先看操作，再读规则**。可点击的离线原型和需求阅读页通过任务编号关联。
- **按需读取规范**。27 个编码分册从同一份公共原件分发，只读取当前任务涉及的语言、框架与规则。

## 截图
在采购列表勾选两笔未付款订单，核对合计 **¥200.00**。右下角是原型控制台，可以切换列表状态、角色和下次提交结果。正式截图在地址后加 `?review=0` 去掉控制台。

![栈桥采购订单列表，两笔订单共 200 元，控制台预设部分失败](docs/images/orders.png)

## 快速开始
### 用 Make 安装到 Codex
macOS 或 Linux 需要 Git、Make、Python 3.10 以上版本和已初始化的 Codex。先克隆完整仓库，再预览写入范围。

```sh
git clone https://github.com/CharlesHYF/charles-coding.git
cd charles-coding
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r packaging/requirements.txt
make preview TARGET="$HOME/.codex/skills"
```

确认目录后安装全部 15 个入口。只想试用一个时，在预览和安装命令末尾都加 `SKILL=charles-prototype`。

```sh
make sync TARGET="$HOME/.codex/skills"
test -f "$HOME/.codex/skills/charles-prototype/SKILL.md" && echo "原型入口已安装"
```

重新打开客户端会话，检查技能列表中是否出现 `charles-prototype`。目录冲突时先核实已有内容，工具不会直接接管同名的手工安装。

### 其他客户端与手动安装
- 执行 `make preview` 查看检测到的客户端，执行 `make` 向它们同步。会检查用户目录下已有的 .agents、.codex、.claude、.cursor、.gemini、.trae、.rovodev 目录。
- 只安装到某处时传入 `TARGET` 的绝对路径，父目录必须存在，且目标应在仓库之外。
- 不使用 Make 时，直接复制 [skills](skills/) 下所需的完整子目录到客户端的 skills 目录，保留 references、scripts 和 assets。手工安装的目录也需手工更新与移除。

## 使用
### 从一句话开始
对 charles-mode 说"我想删一条聊天记录，先给方案"。先区分本机隐藏、账号多端删除和双方撤回，再确定断网、重试和恢复。每次只确认影响下一步的决定。调整已有界面则可以直接说"只改订单表格的间距，检查相同控件"。
需求确认后按任务维护 [spec](standards/product/spec-template.md) 与 [tasks](standards/product/tasks-template.md)。一般功能由同一 Agent 按需完成设计、HTML 模拟前端、模块评审、分步编码和复核。迭代实跑相关用例，交付实跑全量。见[本次方案](docs/tasks/skills-workflow/spec.md)及[进度](docs/tasks/skills-workflow/tasks.md)。

### 试跑订单样例
安装后在支持 Skill 的会话中输入以下请求。不同客户端可从技能菜单选择同名入口。

> 使用 charles-prototype 做一个采购订单列表。审批岗可勾选未付款订单，作废前核对合计，取消保留选择，部分失败时只重试失败项。请给我离线原型。

也可以直接在仓库根目录打开随包样例，无需模型、服务或真实订单。macOS 用 `open`，Linux 可改用 `xdg-open`。

```sh
open skills/charles-prototype/assets/shared/prototype/orders.html
```

1. 在右下角原型控制台的下次提交结果中选择部分失败。窄屏时先点标题栏展开，也可按 Alt + P（Mac 上为 Option + P）。
2. 勾选前两笔订单，点击批量作废。确认框默认聚焦取消，按 Escape 返回列表后两笔仍选中。
3. 再次打开并确认。第一笔已作废，弹窗只保留 **PO-202612-1057，¥71.70**。再次提交只重试这一笔。

![实测部分失败后只重试 71.70 元的订单](docs/images/retry.png)

### 从需求查看原型
用下面的命令从同一份 Markdown 生成阅读页。打开输出目录中的 reader.html，搜索 Task-001 并进入关联场景，或用 AC-001 定位取消时的验收要求。

```sh
out="$(mktemp -d)"
python3 skills/charles-prd-new/scripts/shared/product/publish.py standards/product/example.md order-launch --out "$out/view"
open "$out/view/reader.html"
```

### 选择入口
| 入口 | 适合的请求 |
| --- | --- |
| [charles-mode](skills/charles-mode/SKILL.md) | "客户老说导出不好用，我也不知道该改哪儿，先帮我理清楚。" |
| [charles-init](skills/charles-init/SKILL.md) | 新工程脚手架，已有项目接入，CI 和环境 |
| [charles-feature](skills/charles-feature/SKILL.md) | 新增业务行为，先设计和评审模块 |
| [charles-debug](skills/charles-debug/SKILL.md) | 复现故障、分析根因、最小修复与回归 |
| [charles-refactor](skills/charles-refactor/SKILL.md) | 保持行为的结构调整与迁移 |
| [charles-review](skills/charles-review/SKILL.md) | 只读审查实现差异、影响和测试缺口 |
| [charles-test](skills/charles-test/SKILL.md) | 制订计划、隔离运行、汇总当轮证据与恢复 |
| [charles-graph](skills/charles-graph/SKILL.md) | 从同一份业务关系生成 Mermaid、文本或 Draw.io |
| [charles-ui-ux](skills/charles-ui-ux/SKILL.md) | 评审界面、设计关键屏，处理数据溢出、组件、动效与复杂功能引导 |
| [charles-prototype](skills/charles-prototype/SKILL.md) | 先做可操作原型，验证正常和失败路径 |
| [charles-prd-new](skills/charles-prd-new/SKILL.md) | 从想法建立需求、验收项和阅读页 |
| [charles-prd-legacy](skills/charles-prd-legacy/SKILL.md) | 从实现还原事实，区分观察和正式需求 |
| [charles-prd-update](skills/charles-prd-update/SKILL.md) | 从冻结稿派生变更，追踪影响 |
| [charles-prd-review](skills/charles-prd-review/SKILL.md) | 核对需求、原型与交接证据 |
| [charles-auto](skills/charles-auto/SKILL.md) | 显式调用后组织需求、界面、原型与工程任务，依赖宿主委派、隔离和独立身份 |

### 更多使用示例
| 请求 | 可核对的结果 |
| --- | --- |
| 使用 charles-mode，帮我弄清为什么导出总要等很久，先别改文件 | 明确复现条件、推荐首步和停止位置 |
| 使用 charles-review，只读审查当前差异 | 按风险排序的问题、文件位置、触发条件和验证建议 |
| 使用 charles-test，先列计划，再跑获准的回归 | 应跑与实跑清单、失败原因、跳过与未覆盖范围 |

更多原型包括[购物变价](skills/charles-prototype/assets/shared/prototype/shop.html)和[长文阅读](skills/charles-prototype/assets/shared/prototype/article.html)。请从本地打开 HTML，保留字体和许可目录。

### 更新与卸载
在干净的工具包仓库内更新，再对同一目标同步。卸载是单独操作，先预览。仅管理本工具写入并记录的文件，遇到用户改动会停下。

```sh
git pull --ff-only
make sync TARGET="$HOME/.codex/skills"
```

```sh
make preview ACTION=uninstall TARGET="$HOME/.codex/skills"
make uninstall TARGET="$HOME/.codex/skills"
```

## 文档
[编码分册](standards/coding/guide.md) · [Markdown 与 README](standards/coding/domains/docs-markdown.md) · [同步与恢复](docs/modules/sync.md) · [需求总览](docs/modules/toolkit.md) · [技术架构](docs/modules/architecture.md)

## 开发
公共规则只编辑 `standards/`，依赖关系维护在 [skills.json](packaging/skills.json)。运行以下命令检查受管副本和本轮测试，浏览器、脚手架与 CI 复验步骤见[维护指南](docs/maintenance.md)。

```sh
make build
make verify
make acceptance
```

### 环境与发布
CI 采用 Python 3.13、PyYAML 6.0.3 和 Node.js 24。离线浏览器及排版验证使用 [npm 锁文件](tests/browser/package-lock.json) 中的 `@vue/compiler-dom@3.5.39`、`typescript@5.9.3`、`postcss@8.5.14`、`playwright-core@1.58.2` 和 `mermaid@12.0.0`。只阅读手册无需安装这些工具。
正式发版用 vX.Y.Z。不兼容改动递增主版本，兼容新增功能递增次版本，修复递增修订号，低位归零。按最大影响判断，不确定先与 Charles 确认。同期更新标签、发布说明、相关 README、框架和依赖说明。开发、构建、同步均不自动改号。

## 贡献
遵循[项目约定](AGENTS.md)，提交前核对测试证据与 README，按任务建立 PR。

## 许可证
本项目采用 [MIT 许可证](LICENSE)。随包字体另按[字体许可](standards/handoff/OFL.txt)分发。
