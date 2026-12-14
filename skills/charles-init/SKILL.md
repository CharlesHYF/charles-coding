---
name: charles-init
description: 新建工程或 Skill、接入已有仓库、检查或升级工程规范、配置脚手架与 CI。保留旧项目技术栈和用户修改。
---

# 初始化与接入

先核对[操作边界](references/shared/common/boundaries.md)。先判定新建、接入、升级、检查或恢复。只读时不运行项目命令。确认用户选定的栈、目标、CI 与 Docker。已有答案不重问。

1. 盘点入口、锁、Git 引用、钩子、环境与现有验证基线。老项目按[升级保护](references/shared/init/04.md)比较受管原值、现场和预期，先列冲突与保留项。
2. 新项目读[模板说明](references/shared/init/templates.md)。在空路径生成骨架，按所选能力组合。未知栈先核原生工具和等效验收，不擅自换栈。现有项目只应用已授权差异，保留原命令。
3. 覆盖正常启动与错误路径。报告配置、实测、尚未验证的运行平台、重启条件和回退步骤。不要顺带开发业务功能。

按需查阅[分步规则](references/shared/init/guide.md)。实施与交付遵循[工程流程](references/shared/engineering/workflow.md)。

[旧项目接入与恢复](scripts/shared/init/adopt.py)的输入和停止条件见[操作说明](references/shared/init/templates.md)。先核对原始证据，脚本输出不授予权限。
