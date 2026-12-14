# Charles Coding -- 测试与压测
<!--
测试与压测规范
创建日期：2026-07-29
修改日期：2026-12-01
-->
> charles-coding 调试与测试规范分册。先遵循 [SKILL.md](../../SKILL.md)。

## 测试代码位置
> 用例文档放 `test_cases/`，测试代码放 `tests/`，两者不是一回事，不要混。

- **测试代码放各生态的标准测试位置**，位置相对应用目录计算：单应用仓库是根目录，多应用仓库是 `apps/<应用名>/`（如 `apps/<应用名>/tests/`），仓库形态见 [architecture.md](../rules/architecture.md#项目目录结构)
- **构建工具不强制的语言，测试代码一律集中到所在应用的 `tests/`**，禁止散落在源码目录旁：
  - 前端应用：`tests/`，禁止 `src/utils/foo.test.ts` 这种就近放置
  - Python：`tests/`
  - Node / TypeScript：`tests/`
  - Rust：`tests/`（Cargo 集成测试目录）放集成测试；单元测试按语言惯例写在源码文件末尾的 `#[cfg(test)] mod tests`
- **例外只有两类，因为构建工具强制**：
  - **Go**：`xxx_test.go` 必须与被测源码同包同目录，这是 Go 工具链的硬要求
  - **Java / Kotlin**：Maven 与 Gradle 固定读 `src/test/java` 与 `src/test/kotlin`
- 测试文件命名与被测文件对应，如 `tests/utils/format.test.ts` 对应 `src/utils/format.ts`
- 集中放置的理由：源码目录不被测试文件污染，打包无需额外排除规则，跨模块测试有明确归属

## 调试与测试
| 项目     | 规范                                                         |
| -------- | ------------------------------------------------------------ |
| 接口测试 | Postman                                                      |
| 调试方式 | 优先查看日志，万不得已才打断点                               |
| 覆盖率   | 后端核心逻辑 ≥80%；前端关键路径与公共组件必测；脚本/原型按需 |
| 用例文档 | 测试用例在 Markdown 中**用表格记录**，不用大段文字描述        |

### 测试用例表格格式
- 编写/交付测试用例文档时，**必须用 Markdown 表格**呈现，禁止只用几句话笼统描述
- 表头固定包含以下列（按此顺序）：**测试编号、优先级、测试用例、前置条件、输入内容、预计结果、实际结果、是否通过、备注**
  - 核心必填：测试编号、测试用例、输入内容、预计结果、实际结果、是否通过
  - `是否通过` 填 Pass / Fail，是明确的达标判定；`优先级` 用 P0-P3 或 高/中/低；无前置条件填 `-`
- 示例：

  | 测试编号 | 优先级 | 测试用例 | 前置条件     | 输入内容            | 预计结果             | 实际结果 | 是否通过 | 备注 |
  | -------- | ------ | -------- | ------------ | ------------------- | -------------------- | -------- | -------- | ---- |
  | TC-001   | P0     | 正常登录 | 账号已注册   | 正确的账号密码      | 登录成功，返回 token | 待填写   | 待填写   | -    |
  | TC-002   | P1     | 密码错误 | 账号已注册   | 正确账号 + 错误密码 | 提示密码错误         | 待填写   | 待填写   | -    |

### 测试用例强制要求
- **Agent 写完代码后必须提供测试用例**，放在项目根目录的 `test_cases/` 文件夹下，工整组织
- **按测试类型（unit / smoke / e2e / blackbox / whitebox）组织，多应用仓库先按应用名再按测试类型分两级**：
  - 单应用仓库：`test_cases/<测试类型>/x.md`，如 `test_cases/unit/login_test_cases.md`
  - 多应用仓库：`test_cases/<应用名>/<测试类型>/x.md`，如 `test_cases/order-api/unit/login_test_cases.md`、`test_cases/admin-web/smoke/smoke_test_cases.md`
- **必须实际运行并确保全部通过后再交付，禁止交付未验证的测试**
- **机器兜底的边界**：`make verify` 只硬保证两件事 -- `scripts/check.sh` 校验 `test_cases/` 结构存在(单应用按 `<类型>`、多应用按 `<应用名>/<类型>` 分目录)、`scripts/test.sh` 让自动化测试(mvn/go/pytest/cargo/npm)实跑且全绿;`test_cases/*.md` 里人工用例的 Pass/Fail 由 code review 核对,脚本不判定。确无自动化测试的原型/脚本项目,须显式 `ALLOW_NO_TESTS=1 make check` 放行,不允许静默跳过
- **功能验证在开发（dev）、测试（test）两套环境完成**；**生产（prod）仅做只读冒烟与配置加载校验**（连通性、配置能否正确加载、`/health` 探活），**严禁在 prod 执行写操作或全量用例**
- **各类测试统一归入 `test_cases/`**：单元测试之外，**压力测试、冒烟测试、黑盒测试、白盒测试**的用例与脚本都放在 `test_cases/` 下，按测试类型分子目录组织（多应用仓库在测试类型外再套一层 `<应用名>/`）：
  - `unit/`：单元测试（按功能模块分文件：login、user、order、product 等）
  - `smoke/`：冒烟测试
  - `blackbox/`：黑盒测试
  - `whitebox/`：白盒测试
  - `e2e/`：前端应用的端到端测试
  - `test_cases/stress/`：压力/性能测试（k6、JMeter、wrk 等脚本 + 结果），不分应用，统一放这里
  - 每个模块中**每个功能（func）都要写测试用例**，覆盖正向、异常、边界、并发的所有场景

### 压测规范
> 新增或改动对外接口、写操作、批量导入导出时必须提供压测脚本和压测报告；其余情况在 `test_cases/stress/README.md` 写明 '压测：不适用' 及理由。

- **提供压测脚本时，按本次新增或改动涉及的操作覆盖以下适用场景**：
  1. **所有写操作接口**（新增、修改、删除）
  2. **列表与分页查询接口**
  3. **批量操作与导入导出接口**
  4. **被其它模块依赖的核心读接口**
- 每个适用场景至少一个压测用例，阈值写进脚本由 k6 的 `thresholds` 自动判定 Pass / Fail
- **默认工具用 k6**：脚本统一放 `test_cases/stress/`，JMeter、wrk 作为备选（团队已有存量脚本或特殊协议场景可用）
- **阈值必须写进脚本代码，由脚本自动判定 Pass/Fail**，不允许压测完只看数字凭感觉判断，k6 用 `thresholds` 配置断言
- **压测报告**：实跑后在 `test_cases/stress/report.md` 记录日期、版本、环境与数据规模、场景与负载、执行命令、阈值、实际指标、通过或失败结论、瓶颈与后续处理；按场景分别记录，失败不得写成通过。
- 校验器仅检查报告文件存在且非空；内容是否真实、完整及达到阈值由人工评审。报告模板见 [`examples/stress-report-template.md`](../../templates/examples/stress-report-template.md)。
- **预留核心指标**：
  - QPS/RPS（每秒请求数）
  - P95/P99 延迟
  - 错误率（`http_req_failed` < 1%）
  - 并发 VU（虚拟用户数，阶梯加压：如 10 → 50 → 100 → 200）
  - TPS（每秒事务数）
  - 数据传输量
- **脚手架模板**：新项目直接参考 [`project-template/test_cases/stress/load-test.js`](../../templates/project-template/test_cases/stress/load-test.js) 起步，按目标接口改造阈值与压测阶梯；测试用例范例见 [`examples/test_cases/`](../../templates/examples/test_cases)
