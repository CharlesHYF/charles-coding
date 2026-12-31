# 构建、验证与恢复
下列命令均从仓库根目录执行。首次安装见[首页](../README.md)。R01 至 R06 是历史整改记录，执行时以当前命令和入口为准。

## 构建与故障恢复
当前用例通过临时 Git 仓库验证实际生成，详见 [B02 验证记录](../docs/m0/b02.md)。构建不会自行安装依赖、修改版本或发布。

发生中断时保留本地忽略区 `.charles-coding/b02.json`。回到原工作区、原分支及原提交后运行 `make build`，先恢复未确认事务，再重新预检。若发现人工修改，保留现场和备份，核实冲突后再处理。不要直接删除记录或将其提交。

若已提交副本本身错误，普通构建会停止。已启用实体时可用 `python3 -B -m tools.resources.build repair --path <受管相对路径>` 查看修复计划，多个路径须分别传入。核对来源、许可、原件及差异，明确批准后用同一组路径附加 `--approve <计划摘要>`。修复不自动暂存，原基点在提交并复核修复前仍会报漂移。

## 检查资源清单
在仓库根目录用 Python 3.10 以上运行 `.venv/bin/python -B -m tools.resources`，检查[候选清单](../packaging/skills.json)。该命令不会生成文件或安装 Skill。

实体样本位于 [tests/fixtures/b01](../tests/fixtures/b01/)，单独模拟 charles-test。校验入口元数据使用 PyYAML 6.0.3（MIT），工具不会自行下载。开发者可在独立虚拟环境中按[锁定的 wheel 摘要](../packaging/requirements.txt)准备依赖。离线准备时为安装命令增加 `--no-index --find-links <已核实的本地目录>`。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r packaging/requirements.txt
.venv/bin/python -B -m tools.resources --sample
.venv/bin/python -B -m unittest discover -s tests/contracts -p test_resources.py -v
.venv/bin/python -B -m unittest discover -s tests/contracts -p test_build.py -v
```

样本输出列出包内目标、来源、依赖链、场景、权限、许可和摘要。退出码 0 表示当前范围检查成功，1 表示输入不合规或读取失败，2 表示参数错误或校验器不可用。详见 [B01 验证记录](../docs/m0/b01.md)。

历史问题见[现状审查](../docs/audit.md)，产品需求与原型约定见 [PRD 方案](../docs/modules/prd.md)。

## 为项目生成静态测试计划
在工具包根目录使用可信解释器，将 /path/to/project 替换为允许读取的项目路径。第一条只读设计，第二条演示已获得订单测试授权的定向计划。

```bash
.venv/bin/python -I -B standards/testing/plan.py /path/to/project
printf '%s\n' '{"intent":"run","authority":"local-request","allow":["collect","test"],"apps":["apps/orders"]}' | .venv/bin/python -I -B standards/testing/plan.py /path/to/project --stdin
```

两条命令都只向标准输出返回 JSON。先看 gaps，再看 suites 中的选区、来源和待核实项。不会运行项目命令或写入项目。详见 [V01 计划字段与核权规则](../standards/testing/planning.md)和[验证记录](../docs/m0/v01.md)。

## 在隔离副本中运行已审核的测试
仅用于获准执行的可信项目，需要支持进程组和 waitid 的 POSIX 环境。仓库自验使用 Node 24 和 Python 3.13。以下命令预检候选，创建临时副本，完成后删除。它不会启动项目测试。

```bash
printf '%s\n' '{"request":{"intent":"run","task":"orders","authority":"user-request","allow":["collect","test"]}}' | .venv/bin/python -I -B standards/testing/execute.py /path/to/project
```

确认授权、运行器、隔离和回执状态后，按[执行协议](../standards/testing/execution.md)补上 review、ledger 并追加 `--run`。支持工作区、Git 暂存区及指定提交。每次尝试独立创建副本和 HOME，外部资源无法隔离时阻塞相关项。临时目录不提供系统级沙箱。详见 [V02 验证记录](../docs/m0/v02.md)。运行后依据[结果与恢复](../standards/testing/results.md)核对缺口、覆盖率、阶段限制和断点。

## R04 至 R06 产品、选型和整体复验
[复验范围和限制](../docs/m0/r04-r06.md) · [分项证据](../docs/m0/evidence.csv) · [云端检查](https://github.com/CharlesHYF/charles-coding/actions)

在仓库外准备浏览器依赖，避免污染工作区校验。直接在临时目录内执行 npm ci，避免 macOS 临时路径别名让 npm 把本地路径当成额外依赖。设置 CHROME_BIN 为已安装的 Chrome 可执行文件绝对路径。在仓库根目录执行以下命令。输出包含临时预览目录和分辨率结果。

```bash
demo="$(mktemp -d)"
cp tests/browser/package*.json "$demo/"
(cd "$demo" && npm ci --ignore-scripts --prefer-offline --no-audit --no-fund)
NODE_PATH="$demo/node_modules" CHROME_BIN="${CHROME_BIN:?}" node tests/browser/check.cjs "$demo"
```

## R03 工程入口复验
[整改设计](../docs/modules/r03.md) · [六项复验及限制](../docs/m0/r03.md) · [隔离用例](../tests/contracts/test_engineering.py)


## R01 与 R02 复验
[整改设计](../docs/modules/r01-r02.md) · [复验记录](../docs/m0/r01-r02.md) · [行为场景](../tests/fixtures/behaviors.json)

```bash
make acceptance
.venv/bin/python -B -m tools.acceptance --full
.venv/bin/python -B -m tools.acceptance --trace /absolute/path/to/trace.json
```

`make acceptance` 只读核对条款、历史证据、入口与公共规范。使用 --full 输出逐编号 JSON，可在仓库外另存。--trace 输入脱敏事件数组，按实际调用顺序保留所有动作。模拟记录和宿主观察分开核对。轨迹符合预期只说明这次观测匹配，不能自动签收需求。完整合同回归仍用 `make verify`。

同步中断时保留所有目标的 .charles-coding.pending 文件。恢复须使用同一批真实目标。确认前按备份补偿，确认后只清理。升级前先用原同步器处理旧格式中断记录。不要用缩小目标、删除标记或手改摘要的方式跳过恢复。

默认阅读包仅供本地内部使用。评审及外发请遵循[接收范围说明](../skills/charles-prd-new/references/shared/product/usage.md)，用 --audience 和 --policy 绑定范围。核对批准条目、实际受限字段、许可和接收者。工具只生成目录，不执行外发。

## 独立校验
在仓库根目录运行下列命令。默认优先选择 `.venv/bin/python`，也可用 `PYTHON=路径` 指定已安装锁定依赖的解释器。

```bash
make verify
make verify SNAPSHOT=staged
make verify SNAPSHOT=commit REV=HEAD FORMAT=json
```

默认检查工作区，列出范围内的未跟踪和忽略路径。暂存区取完整索引，提交校验接受 HEAD 或固定提交编号。后两种模式按 Git 对象提取工具、测试、样本和资源。未暂存的修复不会进入候选。若运行中输入发生变化，请对新对象重新校验。

校验需要完整 Git 历史。浅克隆可在允许联网时先执行 `git fetch --unshallow`。工作区和暂存区以 HEAD 比较，普通提交默认使用父提交。验证合并提交时用 `VERIFY_BASE=<目标分支完整提交号>` 指定第一父提交。校验会核对首次引入前的主干、批准清单和历史入口状态。根目录大小写变体、路径碰撞及入库的 `.charles-coding/` 会在提取前被拒绝。

每组在独立临时目录运行。校验不会先执行写回构建、自动安装依赖或修改暂存区。校验会运行候选代码，临时目录不提供安全沙箱，请只运行已授权的可信候选。外层调度器来自当前工作区，调整测试集合或依赖锁时须独立复核 [批准的测试身份和锁摘要](../tools/verify.py)。

CI 使用完整历史，并校对调度器、报告工具、Makefile 和依赖锁的 SHA-256。调整这四项时应在评审中核对工作流的对应摘要。工作流本身仍需独立审查。

Make 默认输出中文摘要，`FORMAT=json` 输出一份含输入摘要、各组结果和未验证范围的报告。非零退出时先检查缺件、差异或阻塞组。本轮覆盖 15 个入口及隔离样本。首次发布历史范围见[本地验证记录](../docs/m0/delivery.md)。

`blocked` 统计因缺少依赖而不能运行的实例，属于 `notStarted` 的一部分。组级取消或超时另查 `blockedGroups`、`notStartedGroups` 和各组回执。参数错误与环境阻塞都返回非零，以 `result` 区分。

[pstack 接入评估](../docs/pstack.md) 记录了可复用的做法和与默认单 Agent 流程的冲突。

## 现行回归
[工程对照](m0/regression-eng.md)和[产品对照](m0/regression-prd.md)列出保留与退役依据。make verify 内含工程和 PRD 迁移用例。安装验证使用全新临时目录，禁止将个人客户端目录作为试验目标。CI 另行运行 16 种脚手架的钩子和文档检查，以及离线浏览器回归。前者需要 ShellCheck，后者需要 npm、Node 24 和本机 Chromium 或 Chrome。

```sh
python3 -B tests/check_templates.py
npm ci --prefix tests/browser --prefer-offline --ignore-scripts --no-audit --no-fund
tmp="$(mktemp -d)"
CHROME_BIN="$(command -v google-chrome)" node tests/browser/check.cjs "$tmp"
```

macOS 将 CHROME_BIN 改为 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome 的完整路径并用引号包裹。仅在临时目录写入测试产物。安装 npm 依赖需要已有缓存或联网授权。浏览器交互阶段使用离线环境。

## 手册、排版和发布检查
在仓库外安装依赖的写法见上文 R04 至 R06。以下命令沿用该段的 demo 临时目录及已核实的 CHROME_BIN，从仓库根目录运行。HTML 是手册唯一原件。普通检查不改 PDF。更新手册时显式生成，再逐页检查。

```sh
export NODE_PATH="$demo/node_modules"
node tests/browser/format.cjs skills/charles-prototype/scripts/shared/coding/frontend
node standards/coding/frontend/check.mjs standards/prototype/orders.html standards/prototype/article.html standards/product/reader.html docs/guide/index.html
node tests/browser/layout.cjs "$demo"
node tests/browser/guide.cjs
node tests/browser/guide.cjs --pdf
pdfinfo output/pdf/charles-coding-guide.pdf
pdftoppm -scale-to 980 -png output/pdf/charles-coding-guide.pdf "$demo/guide"
python3 -B standards/coding/check_docs.py --readme --root . README.md
```

正式发布时核实 vX.Y.Z、变更级别与已确认标签。将同一版本写入 README 的发布版本和各入口 SKILL.md 的 metadata.version。更新 HTML 手册并重新导出 PDF。给上述文档检查追加 --release 和目标版本，逐份核对各语言与子应用的 README。固定的包名@版本对照 package.json，再核实锁文件与 CI。同步能力清单、用法、框架、运行时、更新记录和相关徽章。未发版不预写下一个号。当前工作流采用 15 个入口，历史 M1.1 规划样本保持原 14 个。
### 反馈回归
核对实际生效的项目指令和组件用法，保留原始反例。对明确选择的文件运行 python3 standards/coding/check_docs.py --feedback-only --root . PROMPT.md，路径替换为项目中确实存在的文件。确认文本围栏中的指令会被检查，源码示例不作为需求。F18 提示原始异常，F19 提示操作结果可能进入正文，F20 提示连续重复通知，F21 提示文档中的渠道冲突。逐项追踪来源并保留复核结果。
前端工具只查选定代码。浏览器回归另测复制拒绝、成功重试、快速连点、关闭后回执、提示数量、输入区和按钮位置。真实业务还应复核取消、拦截器已提示、字段校验与持续阻塞。静态规则不能证明所有组件和宿主会话都遵守要求。

## 历史来源
[回归迁移与清理](m0/retirement.md)列出保留项和退役边界。旧工程和 PRD 的原始 Git 对象由[迁移台账](m0/migration.csv)记录。可从[迁移前提交](https://github.com/CharlesHYF/charles-coding/tree/ce9a73decf5fd52867da01c1d7e770f47b0a275f)查看当时的来源与许可。日常构建、验证和安装不要求恢复旧目录。
