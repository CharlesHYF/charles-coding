# 按任务选择编码规范
先按本入口确认权限、阶段和交付目标。只读下表命中的文件及相关小节，链接仅供定位，不递归展开。按实际变更、受影响接口、构建文件和测试目标选栈。多应用分别判断，同轮同内容读一次。仅讨论或查找时不加载无关实现规范。
## 工作阶段
| 触发条件 | 读取范围 |
| --- | --- |
| 开始或恢复工作 | 需核对变更等级、审批或豁免时查[流程](rules/process.md)，涉及分工或澄清时查[协作](rules/collaboration.md) |
| 新增、修改或审查代码 | [通用格式与实现](rules/common.md)，涉及新增标识、接口或模型时查[命名](rules/naming.md)，文件头、注释和用户文案查[文本](rules/text.md) |
| 初始化、分层或调整依赖 | [架构](rules/architecture.md)，再按受影响栈定位 |
| 编写或评审文档 | [Markdown 与 README](domains/docs-markdown.md)，改代码也要核 README 是否同步 |
| 用例、验证或分析测试缺口 | [测试](domains/testing.md)，隔离和实跑以当前入口的测试协议为准 |
| 日志、配置、部署、模型 | 分别选[日志](domains/logging.md)、[环境与运维](domains/devops.md)、[AI 与机器学习](domains/ai-ml.md) |
| 提交、PR 或交付 | 仅在相应阶段查[Git](rules/git.md)和[汇报](rules/reporting.md) |
## 语言与框架
| 文件或工程证据 | 追加分册 |
| --- | --- |
| go.mod、.go | [Go](languages/go.md) |
| Cargo.toml、.rs | [Rust](languages/rust.md) |
| pyproject.toml、.py | [Python](languages/python.md) |
| .java、.kt、.kts | 按源码选 [Java](languages/java.md) 或 [Kotlin](languages/kotlin.md)，Android 模块加 [Android](stacks/android.md) |
| SQL、DDL、迁移、索引或 ORM 映射 | [SQL](languages/sql.md) |
| .html、.css、样式或页面结构 | [HTML 与 CSS](languages/html-css.md)，涉及浏览器工程再查下行的 Web 分册 |
| .js、.ts、.jsx、.tsx、.vue | [JavaScript 与 TypeScript](languages/javascript-typescript.md)，按运行端加 [Node.js](stacks/nodejs.md) 或 [Web](stacks/web.md)，实际使用时才加 [Vue](stacks/vue.md) 或 [React](stacks/react.md) |
## 前端交付前
每次写入或审查 Vue、React、HTML、JS、TS、JSX、TSX 和 CSS 时同时核对[排版执行协议](frontend/layout.md)。模板与样式还需 HTML/CSS 分册。新增文件时重新计算范围。不要仅凭工具退出码推断未覆盖条款。
## 使用边界
例如只审查 Python 查询就查通用、Python 和 SQL 相关段落，未获授权不执行查询。只改 README 直接查文档分册。遇到未列技术栈，核对项目配置、原生工具和相邻实现，明确适配依据与未覆盖项。示例不授权改动，不强制引入新依赖。已确认的入口流程与项目决策优先，版本仅在正式发版时写入，团队仅显式调用。

### 前端操作和错误
在原型、开发、调试与评审中先找项目通用消息组件和拦截器。短暂操作反馈优先走 Toast 或等价通知，严禁把 errorMsg 和平台异常原样显示。字段错就近提示，阻塞状态和未确认结果保留恢复入口，核对消息去重和真实回执。前端文件变更跑排版检查，沿前端排版协议的操作结果检查步骤核对 F18 至 F21。项目指令、实际渲染与测试预期冲突时先查明决定，不把临时推断写进 PROMPT.md。
