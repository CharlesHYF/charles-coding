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
