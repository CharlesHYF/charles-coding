# 老项目接入规范

> 给已有代码库接入规范时使用，包括团队模式。核心原则：**新代码严格，存量不阻塞**。全量开检会产生几百条违规而无法交付，那等于没接入。

## 前置阅读
- [交付红线](../SKILL.md)
- [变更类型闸门表](../standards/rules/process.md)

## 角色分工
接入由负责人直接做；存量违规的分批改写可以按 [refactor](refactor.md) 委派给组员。档位与角色定义见 [roles/lead.md](../roles/lead.md)。引擎强制的闸门不靠自觉：CI、范围检查、提交信息检查与验证证据重放由 `tools/team/team.py` 执行，合并 main 由 GitHub ruleset 把关。

## 步骤

### 1. 先摸清现状，不要先改代码
```bash
bash tools/check.sh > /tmp/baseline.txt 2>&1 || true
```
记录违规总数与分布，作为基线。**这一步只看不改。**

### 2. 装增量模式的校验器
```bash
bash tools/install-check.sh <项目路径> --github
```
它会做这些事：
- 复制 `check.sh` 到 `scripts/`；项目没有 `scripts/test.sh` 时复制脚手架的测试入口（按构建文件识别生态，`requirements.txt` / `setup.py` 布局的老 Python 项目有测试文件就执行，不设覆盖率门槛）
- 没有 `Makefile` 时创建；已有 `Makefile` 只追加缺失的目标：没有 `verify` 就补 `lint` / `verify` / `verify-all`（`verify` 走 `--changed` 增量）；项目已有自己的 `verify` 时不改它，另加 `ci` 目标，团队模式用 `--ci-command "make ci"`，并写进 `AGENTS.md`
- 主干的规范校验也改为增量：`pre-push` 推主干与 `verify.yml` 主干 push 都只查本次改动（`TRUNK_SCOPE=changed`），否则存量违规会让每次合并后的主干检查失败并触发回滚；存量清零后改回 `all`
- 装 `scripts/hooks/pre-push`；项目已有钩子管理（husky、lefthook、pre-commit 或自定义 `core.hooksPath`）时不改钩子路径，避免原有钩子静默失效，需要时在原有 pre-push 里调用它
- `--github`：复制独立验证 workflow 与证据校验脚本；项目没有名为 `ci` 的 job 时复制脚手架的 `verify.yml`。workflow 里的分支按项目默认分支替换，默认分支是 `master` 也不用改；编排引擎同样取远端默认分支

### 3. 确认增量范围正确
```bash
bash scripts/check.sh --changed
```
只应报本次改动文件的问题。如果它报了没动过的文件，说明 base 取错了，检查当前分支与 `main` 的关系。

增量检查按文件粒度：改到一个存量文件，整个文件的违规都会报出来。集合写法（检查十三）与 Python 类型注解（检查十四）在存量代码里命中最多，处理方式：
- 命中的存量写法单独一个提交，按 [refactor](refactor.md) 流程改写并证明行为等价，不和本次功能改动混在一起
- 确实不能动的文件加进 `.checkignore`，并在提交信息里写明原因

### 4. 补必需文件
老项目通常缺这几样，逐个补齐：
- `AGENTS.md`：按 [模板](../templates/project-template/AGENTS.md) 生成，内联硬约束清单；模板里的分支名换成项目默认分支，删掉项目没有的命令（如 `make docker-dev`、`scripts/setup.sh`），末尾补一节本项目说明：默认分支、CI 命令、存量违规基线、测试依赖的限制、仓库能否使用 ruleset
- `.editorconfig` / `.gitattributes`：从脚手架复制，按项目实际语言调整缩进
- `docs/modules/` 与 `test_cases/` 目录骨架
- CI：项目没有 CI 配置时问用户是否需要，按 [编码前检查 CI](../standards/rules/process.md) 处理，答复记进 `AGENTS.md`
- GitHub 合并条件：第 2 步的 `--github` 已复制所需文件，提交后执行 `tools/team/setup_github.sh <owner/name> --apply`。免费账号的私有仓库不能使用 ruleset，此时只开 PR、不合并默认分支，是否公开或升级由用户决定
- 测试依赖：CI 的测试 job 只装语言工具链，项目依赖（`pip install -r requirements.txt`、`npm ci` 等）按项目实际补进 `verify.yml`；依赖装不上（需要系统库）时，测试只覆盖不依赖它们的代码，并在 `AGENTS.md` 写明
- 没有任何测试：`make verify` 会失败，这是有意的。接入提交里先给第一个要改动的模块补特征测试（固定现有行为的测试），不用 `ALLOW_NO_TESTS=1` 绕过

### 5. 给存量违规排优先级
不要一次性全改。按这个顺序分批处理，每批一个独立提交：
1. 会导致实际问题的：缺 `.gitignore` 导致密钥入库、硬编码密钥
2. 影响协作的：文件头缺失、注释语言混乱
3. 纯格式的：缩进、引号、换行 -- 交给格式化工具一次性处理，单独一个提交

### 6. 确认存量提交不被误伤
纯格式化的批量提交会产生巨大 diff。在提交信息里写明"仅格式化，无行为变更"，并在 `.git-blame-ignore-revs` 里登记该提交哈希，避免污染 `git blame`。

## 交付闸门
- `make verify`（增量）全绿
- 基线违规数已记录在 `docs/` 下，有明确的分批收敛计划
- 新增代码不产生任何新违规
- 按 [结果汇报模板](../standards/rules/reporting.md) 交付
