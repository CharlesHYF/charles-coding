# 公共规范与 Skill 同步
已确认一份公共规范，执行 `make` 即可同步。以下范围与冲突处理待评审。

## 公共规范分发
### 功能描述
`standards/` 是公共规范的唯一编辑位置。按通用规则、编码、测试、PRD 与语言栈分文件。每个 `skills/<name>/SKILL.md` 只写场景、执行顺序和按需阅读指引。该场景专属的 references、scripts、assets 放在同一目录。
### 入参要求
仓库维护一份入口与依赖的映射。每个入口显式列出需要的规范。比如 charles-debug 分发复现和测试规则，charles-prd-review 分发版本、编号和验收规则。只给 charles-auto 分发团队角色和编排脚本。
### 返回与异常
构建将声明的规则复制到各入口 references/shared/，保留内部相对路径。生成文件只由构建更新，随 Skill 一起发布。每个发布目录可单独复制使用，不依赖其他入口、原仓库路径或安装时联网。规范缺失、名称重复、路径越界、引用断开或生成内容过期时，校验失败并指出路径。

## 本机同步
### 功能描述
默认 `make` 与 `make sync` 等价。先生成和校验，再预检各客户端目标，最后只更新发生变化的受管文件。无需逐个工具执行安装命令。构建与同步依据文件内容判断变化，不依赖发版标签，也不生成或递增版本号。同步范围仅为本机，不执行提交、推送、发布或模型调用。
### 入参要求
默认识别已有的 ~/.agents、~/.codex、~/.claude、~/.cursor、~/.gemini、~/.trae、~/.rovodev。相同的真实目标目录只操作一次。指定 TARGET 时只同步到这一个 skills 目录，便于隔离测试。

| 命令 | 用途 |
| --- | --- |
| make | 构建、校验、同步本机 |
| make preview | 只列出新增、更新、未变、旧版残留和冲突，目标零写入 |
| make build | 仅更新发布目录中的公共规范副本 |
| make verify | 校验目录、依赖、生成差异并实跑测试，CI 使用隔离目录 |

### 返回与异常
输出各客户端的变更清单。首次同步遇到非受管同名目录、旧软链或本地手改时报告冲突，写入前停止。对已更名的旧 Skill 只给迁移提示，不按前缀删除。迁移需显式选择，先备份，再处理确认归属的条目，保留回滚路径。无目标时报错并提示指定 TARGET。中途写入失败时恢复本次已修改的文件。

## 验收
- S01 在临时 HOME 运行 make 两次，第二次没有文件变化。修改一条公共规则后只有依赖它的 Skill 更新。
- S02 只复制一个发布目录到空目录，所有必需引用、脚本与模板仍可用。普通场景不携带 多 Agent 编排引擎。
- S03 验证旧版目录、软链、同前缀第三方 Skill 和手工修改文件均受保护。预览不写入，冲突与失败不留下部分更新。
- S04 CI 检查实际入口集合、名称、内部链接与分发结果。缺文件、过期副本、多个同名入口、出现 charles-coding 总入口时均失败。

## 首次迁移对照
首次迁移先识别安装形态与内容差异。软链只处理链接本身，不写入指向的旧仓库。失效链接也要列入预览。历史目录有手动修改时，先保留差异再决定是否迁移。

| 旧入口 | 新位置或处理方式 |
| --- | --- |
| charles-coding 5.0 | charles-auto，旧名称不再注册 |
| charles-coding-graph | charles-graph |
| charles-prd-new-product、charles-new-product | charles-prd-new |
| charles-legacy-prd、charles-prd-legacy | charles-prd-legacy |
| charles-prd-add-feature、charles-prd-next-version | charles-prd-update |
| charles-prd-review | 保留名称，核对现有目录或链接归属 |
| charles-prd-standards | standards/prd/，发布时按需分发 |
