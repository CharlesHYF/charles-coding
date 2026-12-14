# 工程回归迁移对照
对照 coding-v4 与 coding-v5 的 tests 目录，保留仍可由当前交付物判定的行为。旧路径仅作历史定位，测试不导入旧文件。来源见[迁移台账](migration.csv)，决定依据见[分册迁移记录](coding.md)、[同步合同](../modules/sync.md)和[项目规则](../../AGENTS.md)。

新增[工程回归测试](../../tests/contracts/test_legacy_eng.py)包含 19 个独立方法。下文的文件名以 tests/contracts 为根。已有覆盖指向现行用例，退役仅说明旧机制停止适用，未自动验证的约束仍需按项目实际检查。
## 两版共用套件
| 旧套件及原行为 | 新版核对位置 | 退役依据与边界 |
| --- | --- | --- |
| check_structure.sh 的目录、元数据、独立使用和内部链接 | test_resources.py 中 c01、c02、c03 检查入口与引用，test_package.py 的 test_isolated 检查隔离运行，test_toolkit.py 的 test_coding_routes 核对分发范围 | 场景入口和包内副本取代总入口及指向原仓库的软链。旧入口数、目录名和未发版时的版本一致性检查退出 |
| check_consistency.sh 的分册发现、工作规则、模板与脚本副本 | test_toolkit.py 的 test_coding_routes、test_document_policy、test_readme_contract，test_verify.py 的 test_c08_shared_omission，新增 test_make_and_lint | 唯一原件按清单生成副本。历史 README 版本徽章、检查编号、四处相同措辞和重复内联全部分册无现行合同。逐字节比对不能证明模型实际按需选读 |
| run_tests.sh 场景一至四及新版末尾二进制样例 | test_make_and_lint 在临时工程实跑默认帮助、合法检查、标题空行、缺 AGENTS.md 和二进制旁文件。test_candidate_changes 用实际 CLI 失败检查提交候选 | 新模板检查项目必需文件、Python 语法和指定文档。旧文件头回溯范围、行级诊断编号不再由通用脚本实现。二进制样例只证明新入口不把旁文件当正文 |
| run_tests.sh 场景五、六的忽略规则与增量选区 | test_verify.py 的 test_c09_staged_vs_commit、test_c09_execute_selected 区分实际候选，test_toolkit.py 的 test_local_config 另查 Git 忽略规则 | 文件及行级旧检查豁免、旧 changed 参数退出。Git 忽略与编码规范豁免含义不同，项目专项检查按原入口核实 |
| run_tests.sh 场景七至十及 v5 场景十一的架构、样式、导入、描述、测试位置、集合、类型和 Rust 例外 | test_coding_routes 核对对应分册，test_engineering.py 的 test_load 与 test_timeout_after_minimum 检验本地负载执行和超时 | 分册保留语义要求。旧脚本的全语言源码判定未移植，新模板不承诺自动识别每种语言违规。各栈仍需原生工具或逐项审查，压测另核权 |
## v5 的 Git 与模板
| 旧套件及原行为 | 新版核对位置 | 退役依据与边界 |
| --- | --- | --- |
| test_git_commands.sh 同步旧目录、保护其他入口 | test_sync.py 的 test_old、test_hand_edit、test_uninstall、test_real_packages | G07 与 G08 要求旧目录只提示，禁止沿用按前缀删除或覆盖的旧断言 |
| test_git_commands.sh 写入身份、提交和 rebase 到默认分支 | 新增 test_default_branch、test_candidate_changes，test_remediation.py 的 test_hooks、test_refspec | 新模板不生成 Git 操作目标。开发分支只在本地，远端走 feature/ 与 PR。禁止将默认分支切换和自动改写历史当作通过条件 |
| test_template_make.sh 多轮压缩、数据备份及安装包确认 | test_engineering.py 的 test_adopt、test_interrupted_upgrade 覆盖当前受管内容备份、恢复和后续编辑保护，新增 test_adoption_preserves_user_hooks | 旧版按发行版本命名的 ZIP、数据库导出和业务部署属于另行选定的扩展，基础模板不含此命令，不以本地接入测试代替部署验证 |
| team/test_legacy_install.py 测试入口、已有 Makefile、钩子管理器、已有工作流 | test_adoption_preserves_user_hooks 实测管理器、已有钩子、Makefile 冲突和整批停止。test_make_and_lint、test_candidate_changes 实跑生成命令，test_verify.py 的 test_c10_zero_and_skip 核验空跑和跳过 | 按文件预览与明确批准取代自动注册钩子、追加目标和覆盖工作流。未自动检测每种第三方钩子管理器和跨文件工作流的同名任务 |
| 同套件的主干识别、缺基点、临时探针及增量参数 | test_default_branch 区分缺默认分支、已核配置与远端 HEAD，test_task_fork 检查主干前移后的共同祖先，test_verify.py 的 test_c09_missing_basis 核验缺证 | 不猜默认分支，不生成旧引擎探针或转发过期参数。模板预推送核实际目标与提交，使用独立候选验证 |
## v5 的团队与证据
| 旧套件及原行为 | 新版核对位置 | 退役依据与边界 |
| --- | --- | --- |
| team/test_check_verification.py 的双任务、缺证、自验、伪合并、错误起点、陈旧记录和失败 CI | VerificationNotes 中 test_integration、test_missing_and_direct、test_child_binding、test_task_fork、test_note_claims、test_sync_without_task | 用临时 Git 仓库和真实双亲合并对当前平台脚本取证。仅同步主干不构成独立完成的任务 |
| 同套件的回滚、身份缺失、坏输入和命令执行 | test_inverse、test_revert_unknown_target、test_verifier_identity、test_malformed_note、test_rerun | 精确撤销与夹带新增文件对照，检查格式错误有诊断且无异常堆栈。命令重跑由检查方独立指定。Git notes 格式和内容检查不能证明上游写入者可信 |
| team/test_units.py 的计划合法性、重叠、依赖、调度保留、身份和规则注入 | 新增 test_dependency_chain、test_receipt_provenance，test_delivery.py 的 test_parallel、test_held_cost、test_independent，test_toolkit.py 的 test_dispatch、test_coding_routes | 当前按工作区、读写路径、预算、身份及来源核对。单写入者取代共享文件合并特例。旧模型默认值、引擎命令、会话名称和文本拼接模板退出，不能据模型名推断独立身份 |
| team/test_engine_flow.py 的依赖、阻塞、修复、争议、超限、停止与恢复 | test_dependency_chain 复验依赖失败后独立任务继续，test_receipt_provenance 拒绝修复者身份变体及冲突回执，test_delivery.py 的 test_resume、test_held_cost、test_parallel 核验恢复和冲突 | 旧模拟 Agent、自动切换复核者、强制合并冲突和重置分支不属于新版助手。原始争议由负责人裁决，实际执行、并发互斥和取消回执须由宿主证明 |
| 同套件的合并、拒绝未验证推送、发布、撤销、最新主干及审查阻塞 | VerificationNotes 的集成、回滚、重跑、基点与阻塞发现，ProjectTemplate 的预推送，test_toolkit.py 的 test_receipts | 旧 pre-receive 和 fake_agent.py 夹具随旧引擎退出。当前各层分别查本地候选、回执和可验证历史。未连接托管平台，不据此声称服务端强制保护、实际合并或部署通过 |
## v5 的绘图
| 旧套件及原行为 | 新版核对位置 | 退役依据与边界 |
| --- | --- | --- |
| graph/test_graph_tools.py 中 ASCII 中文、错位、非法线条与 Markdown 选区 | test_ascii_and_invalid_links 对照中文节点、逐行箭头、反向回路及 Tab 拒绝，test_delivery.py 的 test_fences 核对 Markdown 内 Mermaid 块 | 新助手从节点和有向边生成文本，不解析任意手绘框。中文列宽、框线错位及注释中的图仍按绘图 D07 核查，不用 Mermaid 测试替代 |
| 同套件的 Draw.io 根节点、有效连接器、悬空边、XML、网格及仓库图，team/test_engine_flow.py 的坏图与缺 PNG | test_drawio_connections 实际解析带特殊字符和回边的 XML，核端点、标签和相对几何。test_ascii_and_invalid_links 检查三格式拒绝悬空边，test_delivery.py 的 test_edges 核语义 | 改用生成结果代替静态 good.drawio。旧全仓扫描和固定引擎检查不适用。外来 XML 语法、网格提醒、浏览器渲染和正式交付的 PNG 对照仍需在具体交付环境核实 |
## 复验
在仓库根目录运行以下命令。测试仅依赖 Python 标准库、Git、Make 和模板使用的本地 shell。测试数据来自临时目录，工具从当前分发目录和平台脚本读取。
```sh
python3 -B -m unittest discover -s tests/contracts -p test_legacy_eng.py
ruff check --no-cache tests/contracts/test_legacy_eng.py
ruff format --no-cache --check tests/contracts/test_legacy_eng.py
```
