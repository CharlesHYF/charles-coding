# charles-coding 项目规范
遵循 Charles 的 charles-coding 编码规范。以下决定由 Charles 于 2026-12-14 确认。

- charles-coding 只作项目名。编码和 PRD 都按场景拆成独立 Skill。公共规范只在 standards/ 维护，由 make 按需分发和同步。
- 工具包和全部 Skill 从首次正式发布开始独立于历史仓库计版。仅发版时写入版本号。初始化、开发、构建、同步和普通 CI 不预填或递增版本。
- 默认单 Agent。只有用户显式调用 `charles-auto` 才启动 多 Agent 编排。项目规模、任务难度和测试失败均不触发自动升级。
- PRD 改版先做可交互产品原型，再做需求阅读页。
- 本仓库启用 GitHub Actions CI。交付前按 [README](README.md) 实跑本地检查，推送后确认 CI 通过。优先缓存可恢复的依赖下载，每次实跑测试。

## 开发与提交
- 新功能或新模块先在 docs/modules/ 写模块文档，评审通过后再编码。小改、Bug 修复和重构在提交或 PR 中说明豁免原因。
- agents/feature/* 只在本地开发并保留，不推送同名分支。远端通过 feature/* 开 PR，合并后保留任务分支。单 Agent 在 CI 通过后等待 Charles 手动合并。自动化模式在 CI 与独立验证通过后自动合并。PR 使用 Squash Merge。
- 提交作者为 Charles <w1400214654@outlook.com>，禁止 AI 联合署名。
- 回归测试使用现行入口和隔离夹具。历史快照由 Git 和 docs/m0/migration.csv 追溯，构建、安装和 CI 不依赖旧目录。
