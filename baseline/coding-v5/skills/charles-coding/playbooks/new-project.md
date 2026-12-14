# 新项目初始化

> 从零开新项目时使用。目标是在写第一行业务代码之前，把规范闸门装好并验证它真的会 fail。

## 前置阅读
- [交付红线](../SKILL.md)
- 目标语言对应的 `languages/` 与 `stacks/` 分册

## 角色分工
新项目初始化由负责人直接做，不委派。档位与角色定义见 [roles/lead.md](../roles/lead.md)。引擎强制的闸门不靠自觉：CI、范围检查、提交信息检查与验证证据重放由 `tools/team/team.py` 执行，合并 main 由 GitHub ruleset 把关。

## 步骤

### 1. 判定仓库形态并复制脚手架
先按 [项目目录结构](../standards/rules/architecture.md#项目目录结构) 判定单应用还是多应用，再落目录。

把 [`templates/project-template/`](../templates/project-template) 整体复制为项目起点，包含 `AGENTS.md`、`README.md`、`Makefile`、`scripts/`、`.editorconfig`、`.gitattributes`、`.gitignore`、PR 模板与 CI 配置。

### 2. 装规范校验器
把 [`tools/check.sh`](../tools/check.sh) 复制到项目的 `scripts/check.sh`，确认 `make lint` 能跑通。

### 3. 装 pre-push 钩子
```bash
bash scripts/setup.sh
```
`setup.sh` 会执行 `git config core.hooksPath scripts/hooks`，把交付闸门装到本地。**这一步不能跳过**：推 `main` 时的全量 `make verify` 靠它拦截。

### 4. 按语言补技术栈配置
- 语言与框架选型写进 `README.md`
- 按对应分册补 `pom.xml` / `go.mod` / `pyproject.toml` / `package.json` 与格式化配置
- `.editorconfig` 按语言确认缩进（默认 Tab，Python、Kotlin 与 Rust 4 空格）

### 5. 验证闸门确实会 fail
**故意写一个违规文件**（例如文件头缺"创建日期："），跑 `make lint` 确认它报错，再删掉。闸门装了但不生效等于没装。

### 6. 写第一个模块文档
按 [模块文档模板](../templates/module-doc.md) 写模块文档（单应用 `docs/modules/<模块>.md`，多应用 `docs/modules/<应用名>/<模块>.md`），评审按负责人的方案判定执行，通过后才进入编码。

### 7. 配置 GitHub 合并条件
仓库推到 GitHub 后执行 `bash <skill 目录>/tools/team/setup_github.sh <owner/name> --apply`，再用 `--check` 确认 main 的 ruleset 已生效。免费账号的私有仓库不能使用 ruleset，此时 AI 只开 PR，不合并 main，告诉用户需要公开仓库或升级 GitHub Pro。

### 8. 补 AGENTS.md
脚手架里的 `AGENTS.md` 已内联硬约束清单，按项目实际补充常用命令（启动、构建、测试）与技术栈说明。**不要改成只写一句"遵循 charles-coding"**，原因见 [子 Agent 编排契约](../standards/rules/process.md)。

## 交付闸门
- `make verify` 全绿
- `docs/modules/` 下至少一个模块文档，`test_cases/` 下至少一个用例文档，层级符合仓库形态
- GitHub 仓库的 `setup_github.sh --check` 通过（私有仓库无法启用时已告知用户）
- `git config core.hooksPath` 已指向 `scripts/hooks`
- 按 [结果汇报模板](../standards/rules/reporting.md) 交付
