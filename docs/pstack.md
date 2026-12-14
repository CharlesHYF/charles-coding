# pstack 接入评估
2026-12-14。针对 [potato-pstack 快照](https://github.com/sub4biz/potato-pstack/tree/942df8d2113ac7fb8197b0a648956b9e4165943a) 和 [Cursor 上游](https://github.com/cursor/plugins/tree/main/pstack)。当前仅做评估，未安装或复制第三方 Skill。

## 建议
每个场景保留独立入口，共用一套交付规则。直接加载 [poteto-mode](https://github.com/sub4biz/potato-pstack/blob/942df8d2113ac7fb8197b0a648956b9e4165943a/skills/poteto-mode/SKILL.md) 会重复决定流程、角色和汇报方式。该入口约 14.7 KB，尚未计入附加流程。这是文件大小，实际 token 成本需实测。

| 场景 | 已有能力 | 建议采纳的增量 | 采用时机 |
| --- | --- | --- | --- |
| [故障定位](https://github.com/sub4biz/potato-pstack/blob/942df8d2113ac7fb8197b0a648956b9e4165943a/skills/poteto-mode/playbooks/bug-fix.md) | 先写失败测试再修复 | 在用户实际遇到问题的环境重现，修复前后用同一操作对照。证据推翻假设时撤掉仅该假设需要的试改 | 优先纳入 charles-debug |
| [恢复任务](https://github.com/sub4biz/potato-pstack/blob/942df8d2113ac7fb8197b0a648956b9e4165943a/skills/poteto-mode/playbooks/session-pickup.md) | 计划记录各测试套件结果 | 先核对分支、工作区差异、已做决定和待办，再验证继承的结果。使用项目内记录，避免绑定特定客户端的聊天历史 | 与 charles-test 一起设计 |
| [原型决策](https://github.com/sub4biz/potato-pstack/blob/942df8d2113ac7fb8197b0a648956b9e4165943a/skills/poteto-mode/playbooks/prototype.md) | 计划提供离线交互原型 | 只有关键交互存在分歧时做两个小样，用同一操作和截图比较。保留选定方案的离线原型和理由 | PRD 原型优先试用 |

## 如何验证收益
- 调试以空 test 脚本误报为例。交付时同时展示退出码和真实用例数，避免仅凭日志标题判断通过。
- 恢复时中断双应用回归，再修改共享依赖。能识别已失效的结果，不能沿用过期通过记录。
- 原型以订单作废为例。对照弹窗与侧栏两种确认方式，检查能否核对长单号、发现合计金额差异和仅重试失败项。已有设计明确时直接沿用。

## 接入边界
不默认委派子 Agent，不引入第二套路由、固定模型配置或自动合并。5.0 已具备编排和独立验证，继续通过 charles-auto 显式启动。暂不增加 pstack 运行依赖。可用同一模型和任务分别跑原流程与增加上述规则的流程，比较漏验数、重复工作、token 和耗时后再决定是否扩大采用范围。
