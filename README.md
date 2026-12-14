<h1 align="center">charles-coding</h1>
<p align="center">把需求、编码与验证放在同一套 Skill 工具包中。</p>

## 当前阶段
[全局需求](docs/modules/toolkit.md)、[技术架构](docs/modules/architecture.md)、[M0 实施准备](docs/modules/m0.md)和 [M1.1 资源构建与生成差异](docs/modules/m1.1.md)已定稿。已实现 B01 清单解析和 B02 资源生成与差异管理。14 个入口均处于规划状态，正式构建写入零项。可查阅[迁移台账](docs/m0/migration.csv)、[验收追溯表](docs/m0/acceptance.csv)和[验证计划](docs/m0/validation.md)。

## 预览与构建公共副本

在带有 HEAD 的 Git 工作区运行。需要 Git、Make 和 Python 3.10 以上，文件事务使用 POSIX 目录操作和本地锁。检查实体入口时需先按下节准备 YAML 依赖，可用 PYTHON=.venv/bin/python 指定解释器。

| 命令 | 操作 |
| --- | --- |
| `make preview` | 在内存比较 Git 基点、现有文件和预期副本，不创建锁或恢复事务 |
| `make preview FORMAT=json` | 输出可供工具读取的文件动作、摘要、许可及来源链 |
| `make build` | 预检通过后更新受管 shared 文件，保留私有内容、原始规范和 Git 暂存区 |
| `make`、`make sync`、`make uninstall` | 同步尚未开放，返回非零，不写入客户端 |

当前用例通过临时 Git 仓库验证实际生成，详见 [B02 验证记录](docs/m0/b02.md)。B03 的独立校验尚未开放。构建不会自行安装依赖、修改版本或发布。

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
[GitHub Actions](.github/workflows/ci.yml) 在推送到 main 或 feature/*、提交 PR 和手动触发时运行。B01–B02、Coding 4.0、Coding 5.0、编排与绘图、PRD、ShellCheck 六组检查并行执行。同一 Git 引用的新运行取消旧运行。独立检查失败后其他组继续执行。

PRD 按 tools/package-lock.json 缓存 npm 下载包，每次用 npm ci 按锁文件安装。B01 按 packaging/requirements.txt 缓存 pip 下载，每次核对依赖摘要并实跑测试。测试结果不进入缓存。

## 本地验证
先运行上面的 B01 与 B02 检查，再从仓库根目录运行下列历史回归与静态检查。编排测试使用模拟 Agent。

```bash
set -e
(cd baseline/coding-v4 && bash tests/run_tests.sh && bash tests/check_structure.sh && bash tests/check_consistency.sh)
(cd baseline/coding-v5 && bash tests/run_tests.sh && bash tests/check_structure.sh && bash tests/check_consistency.sh && bash tests/test_git_commands.sh && bash tests/test_template_make.sh && bash tests/run_team_tests.sh)
(cd baseline/prd/tools && npm ci --prefer-offline --ignore-scripts --no-audit --no-fund)
(cd baseline/prd && bash tests/run_tests.sh && bash tests/check_structure.sh)
find baseline -type d -name node_modules -prune -o -type f \( -name '*.sh' -o -name pre-push \) -print0 | xargs -0 shellcheck --severity=warning
actionlint .github/workflows/ci.yml
```
