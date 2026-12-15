# charles-coding 现状审查
2026-12-14，范围为三个本地 Git 快照。未读取历史会话账单，以下不推断实际 token 节省比例。

## P0 测试结果可能失真
在两个独立临时目录中仅写入 `{"name":"empty-demo","private":true}`，4.0 放在 `frontend/package.json`，5.0 放在根目录 `package.json`。分别从临时目录运行对应模板的 `bash scripts/test.sh`（脚本使用绝对路径），两次均退出 0，输出实际执行 1 类。实际没有 test 脚本。两个版本都在 `npm test --if-present` 后无条件累加 RAN。见 [4.0 测试脚本](../baseline/coding-v4/templates/project-template/scripts/test.sh) 和 [5.0 测试脚本](../baseline/coding-v5/templates/project-template/scripts/test.sh)。

另建 5.0 双应用样例，apps/a 的 test 为 `exit 1`，apps/b 为 `touch ran`。总入口退出 1，b 未创建标记文件。脚本启用了 set -e，首个失败终止后续套件。符合快速失败的行为，但无法提供完整的回归结果。两个实验说明存在漏跑路径，不能据此断定过去所有中断的根因。

## P1 入口拆分与规则加载
4.0 已有 [规范入口](../baseline/coding-v4/skills/charles-coding-standards/SKILL.md) 和六个场景。直接打开 [Bug 修复](../baseline/coding-v4/skills/charles-coding-bugfix/SKILL.md) 加两份前置阅读共 16,704 字节，经规范入口再加 7,278 字节。其显性笔误例外与末尾必交复现测试存在歧义。5.0 的 [修复流程](../baseline/coding-v5/skills/charles-coding/playbooks/bugfix.md) 已区分用例说明与测试代码位置，可沿用。

5.0 的 [入口](../baseline/coding-v5/skills/charles-coding/SKILL.md)、lead 和 process 合计 33,839 字节。仅为文件大小，未计入模型缓存、工具结果、上下文压缩。[engine.py](../baseline/coding-v5/tools/team/engine.py) 在编码、验证、审查阶段反复插入 hard_rules，直接做也安排独立验证。串行修复和重试会增加调用。应先隔离自动入口，再按角色测量，保留自动模式的独立验证。

[lead.md](../baseline/coding-v5/skills/charles-coding/roles/lead.md) 允许清晰任务描述直接执行，[process.md](../baseline/coding-v5/skills/charles-coding/standards/rules/process.md) 要求新功能先评审。遇到本仓库规则时，清晰描述只免重复澄清，不能替代评审。

## P1 PRD 阅读与原型
[任务规范](../baseline/prd/skills/charles-prd-standards/rules/tasks.md) 已有 REQ、Task 和验收，保留编号可避免历史链接失效。[一键产出](../baseline/prd/skills/charles-prd-standards/rules/one-shot.md) 有多轮确认和导出流程，适合整包交付。单个开发任务只需按 ID 取关联规则和验收。

[示例原型](../baseline/prd/templates/prd-example/versions/1.0/prototype/index.html) 将原型状态、英文标签和角色提示常驻业务页面顶部。[主题文件](../baseline/prd/templates/prd-example/versions/1.0/prototype/theme.js) 和 spec 手工同步。改版优先隐藏调试控件、用真实任务验证信息层级、从主题生成规格。此处依据模板源码审查，视觉方向需通过实屏评审。

[示例 PRD](../baseline/prd/templates/prd-example/versions/1.0/prd.md) 的 REQ-1.0-003 要求二次确认时显示单号和合计金额。[Task-001](../baseline/prd/templates/prd-example/versions/1.0/tasks.md) 的正常路径只明确了数量，验收列表也未覆盖金额。只读取任务正文会漏掉上游要求。新版按 ID 交接时必须合并关联约束，并指出没有对应验收的条目。

## P0 双版本同时安装
5.0 的 [sync](../baseline/coding-v5/tools/git-commands.sh) 遍历 charles-coding-*，删除本版本没有的目录。[安装测试](../baseline/coding-v5/tests/test_git_commands.sh) 明确断言旧 bugfix 入口会消失，已在临时 HOME 中验证。因此不能依次执行两个版本的安装脚本实现共存。新安装器要按清单管理归属，支持预览、冲突提示和回滚。
