# 固定模板

用 Python 3.10 以上运行 [scaffold.py](../../../scripts/shared/init/scaffold.py) 加新目录、栈标识、可选 --name 工程名。可选 --ci 生成 GitHub 工作流，--docker-cache 明确要求时附加 Redis 和一次性探针。脚本拒绝已存在的路径。已有工程先在另外的临时目录生成并与 .charles/managed.yaml 记录对照，按授权逐文件合并，不能直接写回。

| 场景 | 标识 | 现场验证 |
| --- | --- | --- |
| 独立技能、工具包 | skill、toolkit | 将生成的单目录分别复制到临时宿主，核对描述、资源与脚本 |
| 命令行 | python-cli、rust-cli | 正常参数及缺参分别检查文本和退出 |
| 静态网页 | static | Node 运行行为断言，浏览器实际加载和点击 |
| 服务 | go、gin、fastapi、rust-service、node、java、kotlin | Java 21 与 Maven、Go、Python venv、Cargo 或 Node 24。启动后请求 /health 与未知路由 |
| 网页 | react、vue、next | Node 24，准备 Playwright 或用 CHROME_BIN 指向可信浏览器。TEST_PORT 为本轮隔离端口 |
| 移动 | android | 准备 JDK、兼容 Gradle 与 Android SDK 35，先构建，再单独验证设备安装和首屏 |

逐项执行 make setup、make verify，核验并纳入适用的依赖锁。首次安装可能联网。获准才注册钩子，核实 Git 身份及远端。模板中的演示应用不直接用于生产。Docker 项目另按[服务环境](05.md)补全所选应用的镜像、健康检查和恢复验证。不在固定表中的技术栈走动态适配，先列原生初始化、构建、测试和验收方法。

## 本地 Git 检查

在获准接入前先核对现有 hooksPath 及每个钩子。已有检查通过原管理器串联，按路径和摘要查重，未确认归属不覆盖。新项目按 README 启用后核验中文首行与联合署名。推送钩子读取目标远端的本地 HEAD 记录，缺失时只能使用已核实的 charles.defaultBranch 配置。每次推送前核实默认分支未变。仅允许非默认的 feature/ 目标，混合推送逐条核验，禁止本地开发分支同名推送。

## 旧项目逐文件接入

1. 核实栈、当前分支、工作区和现有 CI。独立临时目录用同名、同栈、同选项生成模板。先看源码差异与依赖变更，检查已有 hooksPath、默认分支和用户任务。不要用模板替换现有业务入口。
2. 在支持 flock 的系统运行 [adopt.py](../../../scripts/shared/init/adopt.py)，参数为项目目录、--template 临时模板目录及每个入选文件的 --file 相对路径。对照旧清单、当前内容和新模板，仅预览 changes、conflicts 和 digest。已有 AGENTS.md、.gitignore 仅追加或更新 charles 标记区块。已有钩子、Makefile 或受管区块冲突须保留原文件，先分离可安全处理项。单独评审命令、调用顺序与退出码后手工合并冲突项。
3. 明确批准所选差异后原命令追加 --approve 摘要 --backup 项目外私有目录下的新文件绝对路径。备份含原文，不能提交。再预览应无差异，运行原有和新增验证。失败或中断时先核对现场，获准后用项目目录加 --restore --approve 原摘要 --backup 原路径恢复。存在后续修改时先比对，不强制恢复。
4. make format 只处理模板列出的源码换行与文件末尾，Go、Rust 增加原生格式化。扩展至旧工程前先调整受管列表。缓存命中和冷启动均执行测试。用独立 Compose 项目检查健康、探针、重启策略和数据持久化，容器重启、引擎重启、设备启动分别取证。

新项目配置采用 JSON 兼容的 YAML，默认分支按 main 生成，合入策略为 squash。接入时比对远端和设置。模板字段变化按清单核准，用户另加的顶层字段原值保留。无法区分归属、原有非 JSON 文本或字段已手改时停止自动合并。FastAPI 模板使用 Python 3.13 与固定依赖，依赖升级单独评审。模板 ci 仅执行常规验证，不能代替受信来源和独立验证。

## 首页与文档检查
按[文档分册](../coding/domains/docs-markdown.md)核实工程简介、真实入口与依赖。模板只放已知栈与 Python 要求。创建远端及工作流后补真实 CI 徽章，确认许可后再加许可证，发版后添加发布版本。不能用静态成功徽章代替平台状态。新项目的 make lint 调用 scripts/check_docs.py。已有项目保留维护者内容，先预览差异，逐项解决冲突。
