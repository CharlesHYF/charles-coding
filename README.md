<h1 align="center">charles-coding</h1>
<p align="center">从产品原型、需求评审到编码与交付的 14 个独立 Skill</p>
<div align="center">

![Python](https://img.shields.io/badge/Python-3.10%2B-376996) [![Toolkit CI](https://github.com/CharlesHYF/charles-coding/actions/workflows/ci.yml/badge.svg?branch=feature%2Ftoolkit-1)](https://github.com/CharlesHYF/charles-coding/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/License-MIT-166455)](LICENSE)

</div>

## 简介
用一个目标开始，由 charles-mode 帮你选入口。也可以直接选专业 Skill，单独复制目录即可使用。当前为试用候选，CI 徽章对应本次集成分支。

## 特性
- 默认单 Agent。仅显式调用 charles-auto 启动团队。
- 先用可交互原型验证任务，再从 Markdown 生成离线阅读页。
- 26 个编码分册按任务、语言和技术栈选读，公共文件由 Make 同步。

## 快速开始
可直接复制 `skills/<入口名>/` 整个目录，也可用 Make 管理。手工复制的目录不会被 Make 接管。仓库开发使用带完整历史的 Git、Make、Python 3.10+ 和 POSIX 文件锁。先在根目录准备依赖，再用临时目录试用。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r packaging/requirements.txt
demo="$(mktemp -d)"
make preview TARGET="$demo/skills"
make sync TARGET="$demo/skills"
make sync TARGET="$demo/skills"
make preview ACTION=uninstall TARGET="$demo/skills"
make uninstall TARGET="$demo/skills"
```

- `make preview` 只给出计划。指定 `TARGET` 时使用仓库外的绝对路径，父目录须存在。
- **直接执行 `make` 或 `make sync` 会写入本机。** 自动识别 HOME 下已存在的 .agents、.codex、.claude、.cursor、.gemini、.trae、.rovodev，在各自 skills 目录同步。只装一个可加 `SKILL=charles-test`。
- `make uninstall` 默认仅预览。用 TARGET 限定目录，或用 `ALL=1` 明确卸载所有已识别目标。保留用户文件和旧入口。同名目录无归属记录、文件被手改或路径冲突时停止。
- 保留目标根的 .charles-coding.json。中断时保留 .charles-coding.pending，按原目标集合重新执行，补偿前会核对现场。详见[同步约定](docs/modules/sync.md)。
- 修改公共规则只编辑 [standards](standards/) 和[分发清单](packaging/skills.json)。`make build` 更新仓库内受管 shared 副本，不安装。将原件、清单和生成结果一并校验提交。

## 使用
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
| [charles-prototype](skills/charles-prototype/SKILL.md) | 先做可操作原型，验证正常和失败路径 |
| [charles-prd-new](skills/charles-prd-new/SKILL.md) | 从想法建立需求、验收项和阅读页 |
| [charles-prd-legacy](skills/charles-prd-legacy/SKILL.md) | 从实现还原事实，区分观察和正式需求 |
| [charles-prd-update](skills/charles-prd-update/SKILL.md) | 从冻结稿派生变更，追踪影响 |
| [charles-prd-review](skills/charles-prd-review/SKILL.md) | 核对需求、原型与交接证据 |
| [charles-auto](skills/charles-auto/SKILL.md) | 明确授权后组织工程任务，依赖宿主委派、隔离和独立身份 |

### 离线样例
用浏览器打开[订单复核](skills/charles-prototype/assets/shared/prototype/orders.html)、[移动商品页](skills/charles-prototype/assets/shared/prototype/shop.html)或[内容页](skills/charles-prototype/assets/shared/prototype/article.html)。样例字体只含有限字形，新增文稿需核验缺字、回退和导出用途，见[字体说明](skills/charles-prototype/references/shared/handoff/fonts.md)。

```bash
prd=skills/charles-prd-new
src="$prd/references/shared/product/example.md"
python3 "$prd/scripts/shared/product/publish.py" "$src" order-launch --id Task-001
view="$(mktemp -d)/view"
python3 "$prd/scripts/shared/product/publish.py" "$src" order-launch --out "$view"
echo "$view/reader.html"
```

阅读包包括原文、JSON 索引、阅读页、字体和许可。输出要求新目录。可另按已核准的用途用 Chrome 导出 PDF、LibreOffice 导出 DOCX。初始化模板及平台限制见[栈清单](skills/charles-init/references/shared/init/templates.md)。

## 文档
- [编码规范索引](standards/coding/guide.md)与[Markdown 和 README](standards/coding/domains/docs-markdown.md)是公共原件。工程入口按变更选读，产品与绘图入口只带文档规则，路由入口只做选择。
- [全局需求](docs/modules/toolkit.md)、[技术架构](docs/modules/architecture.md)、[同步约定](docs/modules/sync.md)与[迁移台账](docs/m0/migration.csv)说明交付边界。
- [本地试用范围](docs/m0/delivery.md)和[逐项复验](docs/m0/independent.md)保留各候选当时的实测结果与限制。

## 开发
修改规范只编辑 standards 中的原件。新增或移除分册时同步维护分发清单、索引和合同测试。在仓库根目录检查文档并构建，核对生成差异后进行完整验证。

```bash
python3 standards/coding/check_docs.py --readme README.md standards/coding/guide.md standards/coding/*/*.md
make build
make verify
```

### 构建与故障恢复
当前用例通过临时 Git 仓库验证实际生成，详见 [B02 验证记录](docs/m0/b02.md)。构建不会自行安装依赖、修改版本或发布。

发生中断时保留本地忽略区 `.charles-coding/b02.json`。回到原工作区、原分支及原提交后运行 `make build`，先恢复未确认事务，再重新预检。若发现人工修改，保留现场和备份，核实冲突后再处理。不要直接删除记录或将其提交。

若已提交副本本身错误，普通构建会停止。已启用实体时可用 `python3 -B -m tools.resources.build repair --path <受管相对路径>` 查看修复计划，多个路径须分别传入。核对来源、许可、原件及差异，明确批准后用同一组路径附加 `--approve <计划摘要>`。修复不自动暂存，原基点在提交并复核修复前仍会报漂移。

### 检查资源清单
在仓库根目录用 Python 3.10 以上运行 `.venv/bin/python -B -m tools.resources`，检查[候选清单](packaging/skills.json)。该命令不会生成文件或安装 Skill。

实体样本位于 [tests/fixtures/b01](tests/fixtures/b01/)，单独模拟 charles-test。校验入口元数据使用 PyYAML 6.0.3（MIT），工具不会自行下载。开发者可在独立虚拟环境中按[锁定的 wheel 摘要](packaging/requirements.txt)准备依赖。离线准备时为安装命令增加 `--no-index --find-links <已核实的本地目录>`。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r packaging/requirements.txt
.venv/bin/python -B -m tools.resources --sample
.venv/bin/python -B -m unittest discover -s tests/contracts -p test_resources.py -v
.venv/bin/python -B -m unittest discover -s tests/contracts -p test_build.py -v
```

样本输出列出包内目标、来源、依赖链、场景、权限、许可和摘要。退出码 0 表示当前范围检查成功，1 表示输入不合规或读取失败，2 表示参数错误或校验器不可用。详见 [B01 验证记录](docs/m0/b01.md)。

历史问题见[现状审查](docs/audit.md)，产品需求与原型约定见 [PRD 方案](docs/modules/prd.md)。

### 为项目生成静态测试计划
在工具包根目录使用可信解释器，将 /path/to/project 替换为允许读取的项目路径。第一条只读设计，第二条演示已获得订单测试授权的定向计划。

```bash
.venv/bin/python -I -B standards/testing/plan.py /path/to/project
printf '%s\n' '{"intent":"run","authority":"local-request","allow":["collect","test"],"apps":["apps/orders"]}' | .venv/bin/python -I -B standards/testing/plan.py /path/to/project --stdin
```

两条命令都只向标准输出返回 JSON。先看 gaps，再看 suites 中的选区、来源和待核实项。不会运行项目命令或写入项目。详见 [V01 计划字段与核权规则](standards/testing/planning.md)和[验证记录](docs/m0/v01.md)。

### 在隔离副本中运行已审核的测试
仅用于获准执行的可信项目，需要支持进程组和 waitid 的 POSIX 环境。仓库自验使用 Node 24 和 Python 3.13。以下命令预检候选，创建临时副本，完成后删除。它不会启动项目测试。

```bash
printf '%s\n' '{"request":{"intent":"run","task":"orders","authority":"user-request","allow":["collect","test"]}}' | .venv/bin/python -I -B standards/testing/execute.py /path/to/project
```

确认授权、运行器、隔离和回执状态后，按[执行协议](standards/testing/execution.md)补上 review、ledger 并追加 `--run`。支持工作区、Git 暂存区及指定提交。每次尝试独立创建副本和 HOME，外部资源无法隔离时阻塞相关项。临时目录不提供系统级沙箱。详见 [V02 验证记录](docs/m0/v02.md)。运行后依据[结果与恢复](standards/testing/results.md)核对缺口、覆盖率、阶段限制和断点。

### R04 至 R06 产品、选型和整体复验
[复验范围和限制](docs/m0/r04-r06.md) · [分项证据](docs/m0/evidence.csv) · [云端检查](https://github.com/CharlesHYF/charles-coding/actions)

在仓库外准备浏览器依赖，避免污染工作区校验。设置 CHROME_BIN 为已安装的 Chrome 可执行文件绝对路径。在仓库根目录执行以下命令。输出包含临时预览目录和分辨率结果。

```bash
demo="$(mktemp -d)"
cp tests/browser/package*.json "$demo/"
npm --prefix "$demo" ci --ignore-scripts --prefer-offline --no-audit --no-fund
NODE_PATH="$demo/node_modules" CHROME_BIN="${CHROME_BIN:?}" node tests/browser/check.cjs "$demo"
```

### R03 工程入口复验
[整改设计](docs/modules/r03.md) · [六项复验及限制](docs/m0/r03.md) · [隔离用例](tests/contracts/test_engineering.py)


### R01 与 R02 复验
[整改设计](docs/modules/r01-r02.md) · [复验记录](docs/m0/r01-r02.md) · [行为场景](tests/fixtures/behaviors.json)

```bash
make acceptance
.venv/bin/python -B -m tools.acceptance --full
.venv/bin/python -B -m tools.acceptance --trace /absolute/path/to/trace.json
```

`make acceptance` 只读核对条款、历史证据、入口与公共规范。使用 --full 输出逐编号 JSON，可在仓库外另存。--trace 输入脱敏事件数组，按实际调用顺序保留所有动作。模拟记录和宿主观察分开核对。轨迹符合预期只说明这次观测匹配，不能自动签收需求。完整合同回归仍用 `make verify`。

同步中断时保留所有目标的 .charles-coding.pending 文件。恢复须使用同一批真实目标。确认前按备份补偿，确认后只清理。升级前先用原同步器处理旧格式中断记录。不要用缩小目标、删除标记或手改摘要的方式跳过恢复。

默认阅读包仅供本地内部使用。评审及外发请遵循[接收范围说明](skills/charles-prd-new/references/shared/product/usage.md)，用 --audience 和 --policy 绑定范围。核对批准条目、实际受限字段、许可和接收者。工具只生成目录，不执行外发。

### 独立校验
在仓库根目录运行下列命令。默认优先选择 `.venv/bin/python`，也可用 `PYTHON=路径` 指定已安装锁定依赖的解释器。

```bash
make verify
make verify SNAPSHOT=staged
make verify SNAPSHOT=commit REV=HEAD FORMAT=json
```

默认检查工作区，列出范围内的未跟踪和忽略路径。暂存区取完整索引，提交校验接受 HEAD 或固定提交编号。后两种模式按 Git 对象提取工具、测试、样本和资源。未暂存的修复不会进入候选。若运行中输入发生变化，请对新对象重新校验。

校验需要完整 Git 历史。浅克隆可在允许联网时先执行 `git fetch --unshallow`。工作区和暂存区以 HEAD 比较，普通提交默认使用父提交。验证合并提交时用 `VERIFY_BASE=<目标分支完整提交号>` 指定第一父提交。校验会核对首次引入前的主干、批准清单和历史入口状态。根目录大小写变体、路径碰撞及入库的 `.charles-coding/` 会在提取前被拒绝。

每组在独立临时目录运行。校验不会先执行写回构建、自动安装依赖或修改暂存区。校验会运行候选代码，临时目录不提供安全沙箱，请只运行已授权的可信候选。外层调度器来自当前工作区，调整测试集合或依赖锁时须独立复核 [批准的测试身份和锁摘要](tools/verify.py)。

CI 使用完整历史，并校对调度器、报告工具、Makefile 和依赖锁的 SHA-256。调整这四项时应在评审中核对工作流的对应摘要。工作流本身仍需独立审查。

Make 默认输出中文摘要，`FORMAT=json` 输出一份含输入摘要、各组结果和未验证范围的报告。非零退出时先检查缺件、差异或阻塞组。覆盖 14 个入口及隔离样本，范围见[本地验证记录](docs/m0/delivery.md)。

`blocked` 统计因缺少依赖而不能运行的实例，属于 `notStarted` 的一部分。组级取消或超时另查 `blockedGroups`、`notStartedGroups` 和各组回执。参数错误与环境阻塞都返回非零，以 `result` 区分。

[pstack 接入评估](docs/pstack.md) 记录了可复用的做法和与默认单 Agent 流程的冲突。

### 来源
下表版本号仅标识历史来源。工具包和全部 Skill 在正式发版时才写入版本号。目录保留原始文件、授权文件和软链。Git 树摘要与对应提交一致。仅把这些目录用作回归基线，避免直接将整个仓库注册到 Skill 搜索路径。

| 目录 | 来源 | 提交 |
| --- | --- | --- |
| [Coding 4.0](baseline/coding-v4/) | charles-coding-skill v4.0.0 | daab577445f6beabd5a34654ecea8649e4a9b693 |
| [Coding 5.0](baseline/coding-v5/) | charles-coding-skill v5.0.0 | ef9ef2b41182961b1a96562204d38bdd05395c90 |
| [PRD](baseline/prd/) | charles-prd-skill 本地 main，含两笔未推送提交 | 5bb41ea160678a2546aaafdae7c0c648bbd3fefe |

### 持续集成
[GitHub Actions](.github/workflows/ci.yml) 在推送到 main 或 feature/*、提交 PR 和手动触发时运行。资源、同步与全套合同测试、Coding 4.0、Coding 5.0、编排与绘图、PRD、ShellCheck 六组检查并行执行。main 每次提交独立运行，其他同一引用的新运行取消旧运行。独立检查失败后其他组继续执行。

PRD 按 tools/package-lock.json 缓存 npm 下载包，每次用 npm ci 按锁文件安装。资源作业按 packaging/requirements.txt 缓存 pip 下载，每次核对依赖摘要及实际检出提交，并对该提交运行独立校验。测试结果不进入缓存。

### 本地验证
先准备上述依赖并运行 `make verify`，再从仓库根目录运行下列历史回归与静态检查。编排测试使用模拟 Agent。

```bash
set -e
(cd baseline/coding-v4 && bash tests/run_tests.sh && bash tests/check_structure.sh && bash tests/check_consistency.sh)
(cd baseline/coding-v5 && bash tests/run_tests.sh && bash tests/check_structure.sh && bash tests/check_consistency.sh && bash tests/test_git_commands.sh && bash tests/test_template_make.sh && bash tests/run_team_tests.sh)
(cd baseline/prd/tools && npm ci --prefer-offline --ignore-scripts --no-audit --no-fund)
(cd baseline/prd && bash tests/run_tests.sh && bash tests/check_structure.sh)
find baseline -type d -name node_modules -prune -o -type f \( -name '*.sh' -o -name pre-push \) -print0 | xargs -0 shellcheck --severity=warning
actionlint .github/workflows/ci.yml
```

## 贡献
遵循[项目约定](AGENTS.md)，提交前核对测试证据与 README，按任务建立 PR。

## 许可证
本项目采用 [MIT 许可证](LICENSE)。随包字体另按[字体许可](standards/handoff/OFL.txt)分发。
