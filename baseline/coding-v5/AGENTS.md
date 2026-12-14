# charles-coding-skill -- AI 工作指令

本仓是 Charles 的编码规范本体。**改这个仓库时，同样遵守它自己定义的规范**。

## 这是什么

一套跨工具的编码规范，两个 skill：编码入口 `skills/charles-coding/`（扮演负责人 lead）与画图规范 `skills/charles-coding-graph/`。

| 部分 | 作用 |
| --- | --- |
| `skills/charles-coding/SKILL.md` | 负责人入口：五步流程、档位、交付红线、索引 |
| `skills/charles-coding/roles/` | 各角色职责；由引擎运行的角色，文件同时是引擎读取的指令 |
| `skills/charles-coding/playbooks/` | 六个场景流程，每步标明执行角色 |
| `skills/charles-coding/standards/` | 规范本体 |
| `skills/charles-coding/models.md` | 角色默认模型 |
| `tools/team/` | 编排引擎、合并条件校验脚本、ruleset 配置 |
| `skills/charles-coding-graph/`、`tools/graph/` | 画图规范：对内 ASCII（`check_ascii.py`），对外 drawio（`validate_drawio.py`、`export_png.mjs` 在线渲染导出 PNG） |
| `assets/diagrams/` | 本仓流程图的 `.drawio` 与同名 PNG，改图时两个一起更新 |

规范细则在 `skills/charles-coding/standards/` 下的 `rules/`（通用规则）、`languages/`（语言）、`stacks/`（技术栈）、`domains/`（领域）。

本仓不维护 `docs/` 模块文档，新功能无需模块文档评审；其他项目仍遵循其适用规范。

## 交付红线

1. **改完必须跑通四项验证**，缺一不可：
   ```bash
   bash tests/run_tests.sh
   bash tests/check_consistency.sh
   bash tests/check_structure.sh
   bash tests/run_team_tests.sh
   ```
2. 改了 `tools/check.sh` 必须同步 `templates/project-template/scripts/check.sh`；改了 `tools/team/check_verification.py` 必须同步 `templates/project-template/.github/scripts/check_verification.py`；两组都必须逐字一致（一致性测试会校验）
3. 改了规则文本，检查 `tests/check_consistency.sh` 里对应的同源断言是否还成立
4. 新增规则时优先考虑能否被 `tools/check.sh` 机器验证，不能验证的写进"手动约定类"并如实标注
5. 版本号出现在四处，必须同步：两个 `skills/*/SKILL.md` 的 `metadata.version`、`gemini-extension.json`、README 徽章（以 `skills/charles-coding/SKILL.md` 为准，结构校验与一致性测试会比对）
6. 改了角色默认模型，`skills/charles-coding/models.md` 与 `tools/team/support.py` 的 `DEFAULT_MODELS` 要一起改；改了 `roles/` 下由引擎读取的指令，确认占位符仍与引擎一致（一致性测试会校验）
7. 本仓的 `make sync` 会覆盖本机已安装的 skill，只在使用者确认后执行

## 硬约束（本仓自身适用）

- 注释中文，源码文件头三行：作用描述、`创建日期：YYYY-MM-DD`、`修改日期：YYYY-MM-DD`，冒号全角
- Shell 缩进用 Tab，行尾 LF
- 禁用 Unicode 弯引号、破折号、Emoji，统一半角与 `--`
- 注释块正文不超过 3 行，一条注释一行写完
- 文档里需要展示违规写法时，该文件必须进 `.checkignore`，或在该行加 `check-ignore` 标记
- 提交到 `agents/feature/*` 分支，**禁止任何 AI 联合署名**，author 与 committer 必须是提交者本人的 git 身份

## 常用命令

```bash
CHARLES_SKIP_MODULE_DOCS=1 bash tools/check.sh --all  # 本仓不维护模块文档
bash tools/check.sh --changed      # 只查本次改动
bash tests/run_tests.sh            # check.sh 回归测试
bash tests/check_consistency.sh    # 多处同源规则一致性
bash tests/check_structure.sh      # 目录结构、版本号与链接
bash tests/run_team_tests.sh       # 编排引擎单元测试与假 Agent 端到端测试、画图工具测试
```

## 修改边界

- 规则文本与校验器是同源的：改了规则必须同步改校验器与测试，只改一边等于制造分叉
- 不要在 `skills/charles-coding/SKILL.md` 里堆细则，它只放路由、红线和索引，细则下沉到对应模块
- 第三方 skill 或工具的名称不写进规范正文
