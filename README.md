<h1 align="center">charles-coding</h1>
<p align="center">把需求、编码与验证放在同一套 Skill 工具包中。</p>

## 当前阶段
[全局需求](docs/modules/toolkit.md)和[技术架构与实施方案](docs/modules/architecture.md)已定稿。当前进入 [M0 实施准备](docs/modules/m0.md)，可查阅[迁移台账](docs/m0/migration.csv)、[验收追溯表](docs/m0/acceptance.csv)及[可行性与成本验证计划](docs/m0/validation.md)。新版入口尚未实现或发布，本仓库未替换本机已安装的 Skill。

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
[GitHub Actions](.github/workflows/ci.yml) 在推送到 main 或 feature/*、提交 PR 和手动触发时运行。Coding 4.0、Coding 5.0、编排与绘图、PRD、ShellCheck 五组检查并行执行。同一 Git 引用的新运行取消旧运行。独立检查失败后其他组继续执行。

PRD 按 tools/package-lock.json 缓存 npm 下载包，每次用 npm ci 按锁文件安装。缓存缺失时从 registry 获取。其余检查使用运行环境自带工具，无需下载项目依赖。测试结果不进入缓存。

## 本地验证
从仓库根目录执行。编排测试使用模拟 Agent。

```bash
set -e
(cd baseline/coding-v4 && bash tests/run_tests.sh && bash tests/check_structure.sh && bash tests/check_consistency.sh)
(cd baseline/coding-v5 && bash tests/run_tests.sh && bash tests/check_structure.sh && bash tests/check_consistency.sh && bash tests/test_git_commands.sh && bash tests/test_template_make.sh && bash tests/run_team_tests.sh)
(cd baseline/prd/tools && npm ci --prefer-offline --ignore-scripts --no-audit --no-fund)
(cd baseline/prd && bash tests/run_tests.sh && bash tests/check_structure.sh)
find baseline -type d -name node_modules -prune -o -type f \( -name '*.sh' -o -name pre-push \) -print0 | xargs -0 shellcheck --severity=warning
actionlint .github/workflows/ci.yml
```
