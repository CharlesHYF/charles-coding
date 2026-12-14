<h1 align="center">charles-coding</h1>
<p align="center">把需求、编码与验证放在同一套 Skill 工具包中。</p>

## 当前阶段
[全局需求](docs/modules/toolkit.md)、[技术架构](docs/modules/architecture.md)、[M0 实施准备](docs/modules/m0.md)和 [M1.1 资源构建与生成差异](docs/modules/m1.1.md)已定稿。已实现 B01 清单解析、B02 资源生成与差异管理和 B03 独立校验。[M1.2 测试模块](docs/modules/m1.2.md)已定稿，V01 已实现静态测试计划，V02 已接入隔离执行。14 个入口均处于规划状态，正式构建写入零项。可查阅[迁移台账](docs/m0/migration.csv)、[验收追溯表](docs/m0/acceptance.csv)和[验证计划](docs/m0/validation.md)。

## 预览与构建公共副本

在带有 HEAD 的 Git 工作区运行。需要 Git、Make 和 Python 3.10 以上，文件事务使用 POSIX 目录操作和本地锁。检查实体入口时需先按下节准备 YAML 依赖，可用 PYTHON=.venv/bin/python 指定解释器。

| 命令 | 操作 |
| --- | --- |
| `make preview` | 在内存比较 Git 基点、现有文件和预期副本，不创建锁或恢复事务 |
| `make preview FORMAT=json` | 输出可供工具读取的文件动作、摘要、许可及来源链 |
| `make build` | 预检通过后更新受管 shared 文件，保留私有内容、原始规范和 Git 暂存区 |
| `make`、`make sync`、`make uninstall` | 同步尚未开放，返回非零，不写入客户端 |

当前用例通过临时 Git 仓库验证实际生成，详见 [B02 验证记录](docs/m0/b02.md)。构建不会自行安装依赖、修改版本或发布。

发生中断时保留本地忽略区 `.charles-coding/b02.json`。回到原工作区、原分支及原提交后运行 `make build`，先恢复未确认事务，再重新预检。若发现人工修改，保留现场和备份，核实冲突后再处理。不要直接删除记录或将其提交。

若已提交副本本身错误，普通构建会停止。已启用实体时可用 `python3 -B -m tools.resources.build repair --path <受管相对路径>` 查看修复计划，多个路径须分别传入。核对来源、许可、原件及差异，明确批准后用同一组路径附加 `--approve <计划摘要>`。修复不自动暂存，原基点在提交并复核修复前仍会报漂移。

## 检查资源清单
在仓库根目录用 Python 3.10 以上运行 `python3 -B -S -m tools.resources`，仅用标准库检查[正式规划清单](packaging/skills.json)。该命令不会生成文件或安装 Skill。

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

## 为项目生成静态测试计划

在工具包根目录使用可信解释器，将 /path/to/project 替换为允许读取的项目路径。第一条只读设计，第二条演示已获得订单测试授权的定向计划。

```bash
.venv/bin/python -I -B standards/testing/plan.py /path/to/project
printf '%s\n' '{"intent":"run","authority":"local-request","allow":["collect","test"],"apps":["apps/orders"]}' | .venv/bin/python -I -B standards/testing/plan.py /path/to/project --stdin
```

两条命令都只向标准输出返回 JSON。先看 gaps，再看 suites 中的选区、来源和待核实项。不会运行项目命令或写入项目。详见 [V01 计划字段与核权规则](standards/testing/planning.md)和[验证记录](docs/m0/v01.md)。

## 在隔离副本中运行已审核的测试

仅用于获准执行的可信项目，需要支持进程组和 waitid 的 POSIX 环境。仓库自验使用 Node 24 和 Python 3.13。以下命令预检候选，创建临时副本，完成后删除。它不会启动项目测试。

```bash
printf '%s\n' '{"request":{"intent":"run","task":"orders","authority":"user-request","allow":["collect","test"]}}' | .venv/bin/python -I -B standards/testing/execute.py /path/to/project
```

确认授权、运行器、隔离和回执状态后，按[执行协议](standards/testing/execution.md)补上 review、ledger 并追加 `--run`。支持工作区、Git 暂存区及指定提交。每次尝试独立创建副本和 HOME，外部资源无法隔离时阻塞相关项。临时目录不提供系统级沙箱。详见 [V02 验证记录](docs/m0/v02.md)。

## 独立校验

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

Make 默认输出中文摘要，`FORMAT=json` 输出一份含输入摘要、各组结果和未验证范围的报告。非零退出时先检查缺件、差异或阻塞组。当前只验证规划集合与隔离样本，详见 [M1.1 整体验收复验](docs/reviews/m1.1-acceptance.md)。

`blocked` 统计因缺少依赖而不能运行的实例，属于 `notStarted` 的一部分。组级取消或超时另查 `blockedGroups`、`notStartedGroups` 和各组回执。参数错误与环境阻塞都返回非零，以 `result` 区分。

## 已确认的设计
charles-coding 只作项目名。编码与 PRD 各场景独立调用。[公共规范与同步方案](docs/modules/sync.md) 约定通过 make 将一份公共规范分发到各入口。日常调用默认由单 Agent 完成。只有显式调用 `charles-auto` 才启动 多 Agent 编排。PRD 先重做交互原型，再重做需求阅读页。本仓库运行本地验证和 GitHub Actions CI。

[pstack 接入评估](docs/pstack.md) 记录了可复用的做法和与默认单 Agent 流程的冲突。

## 来源
下表版本号仅标识历史来源。工具包和全部 Skill 在正式发版时才写入版本号。目录保留原始文件、授权文件和软链。Git 树摘要与对应提交一致。仅把这些目录用作回归基线，避免直接将整个仓库注册到 Skill 搜索路径。

| 目录 | 来源 | 提交 |
| --- | --- | --- |
| [Coding 4.0](baseline/coding-v4/) | charles-coding-skill v4.0.0 | daab577445f6beabd5a34654ecea8649e4a9b693 |
| [Coding 5.0](baseline/coding-v5/) | charles-coding-skill v5.0.0 | ef9ef2b41182961b1a96562204d38bdd05395c90 |
| [PRD](baseline/prd/) | charles-prd-skill 本地 main，含两笔未推送提交 | 5bb41ea160678a2546aaafdae7c0c648bbd3fefe |

## 持续集成
[GitHub Actions](.github/workflows/ci.yml) 在推送到 main 或 feature/*、提交 PR 和手动触发时运行。资源与测试校验（B01–B03 和 V01–V02）、Coding 4.0、Coding 5.0、编排与绘图、PRD、ShellCheck 六组检查并行执行。同一 Git 引用的新运行取消旧运行。独立检查失败后其他组继续执行。

PRD 按 tools/package-lock.json 缓存 npm 下载包，每次用 npm ci 按锁文件安装。资源作业按 packaging/requirements.txt 缓存 pip 下载，每次核对依赖摘要及实际检出提交，并对该提交运行独立校验。测试结果不进入缓存。

## 本地验证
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
