# 角色模型配置

> 引擎启动每个角色时按下面的顺序取模型：项目配置 -> 用户配置 -> 本文件默认值。删掉某一行就回落到下一层。

## 默认值

| 角色 | 模型 | 推理强度 | 依据 |
| --- | --- | --- | --- |
| captain | opus | high | 拆分与整体 review 的质量决定返工量 |
| coder | sonnet | high | 实测单个子任务约 0.2 美元、30-60 秒，规范遵守良好 |
| verifier | opus | high | 必须与 coder 不同；实测与作者同模型时需推理的缺陷漏检（10/12），换模型 24/24，opus 误报最少 |
| reviewer | opus | high | 必须与 coder 不同 |

lead 是用户当前会话的模型，不在这里配置。

## 覆盖方式

用户配置写在 `~/.claude/rules/charles-coding-models.md`，项目配置写在仓库的 `.claude/charles-coding-models.md`，每个角色一行：

```text
# charles-coding 角色模型。每行一个角色，删掉一行就回落到默认值
captain: opus high
coder: sonnet high
verifier: opus high
reviewer: opus high
```

- 模型可写别名（`opus`、`sonnet`、`haiku`、`fable`）或完整模型 ID；推理强度可省略
- 用户对负责人说"把验证者换成 haiku"时，负责人改写用户配置文件中对应的一行
- 引擎启动时校验 verifier、reviewer 与 coder 不是同一模型，相同则拒绝启动并说明原因

## 费用

不设费用上限，目标是完成任务。防止失控靠两点：每种失败有重试上限，每次 Agent 调用有墙钟超时（组员 25 分钟、其他角色 15 分钟）。实际花费写在运行报告里。
