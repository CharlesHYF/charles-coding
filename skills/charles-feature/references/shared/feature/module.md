# 模块名称

用一句话描述使用者和可核验结果。列出来源工作稿、Task、REQ、AC、依赖和范围外事项。

## 场景与边界
给出正常输入、状态转换、权限拒绝、并发重复请求、外部失败和恢复后结果。复杂分支在旁附图。已有行为保持项单列。

## 接口与数据
逐项列出方法、路径、鉴权、字段名、类型、单位、必填、限制、缺省及空值。给出可运行的成功请求和返回样例、错误码及失败响应。说明表、索引、事务边界、迁移、数据修复与回退。不涉及的项写明原因。

## 验收与实施
按 AC 列 TC、前提、动作、可观察结果、清理、验证层级和证据。拆分独立工作，记录前置、风险和撤回点。确认交付、性能和阶段全量要求。

## 评审记录
列出评审对象、问题、决定、未决项和批准依据。无明确批准停在此处。

## 示例工作稿 · 订单导出

以下为可替换样例，不能当作现有项目的需求或批准。先确认用户角色、来源、目标、约束及明确不做的功能。按复杂度裁剪，保留每个决定的依据和责任人。

运营人员导出本租户已支付订单。REQ-1 限当前筛选条件，不包含跨租户汇总。列表页提交时禁用重复点击，保留过滤条件。空结果显示原因，断网按原请求号查询。成功后显示下载有效期，过期可重新申请。轮询和下载都重新校验身份。

```mermaid
flowchart TD
  A[提交导出] --> B{有权限且范围合法}
  B -->|否| C[拒绝且不入队]
  B -->|是| D{请求号已存在}
  D -->|同参数| E[返回原任务]
  D -->|参数不同| F[冲突]
  D -->|否| G[事务创建任务与事件]
  G --> H[后台生成]
  H --> I[成功并设置过期时间]
  H --> J[失败后有限重试或人工恢复]
```

### 协议与存储

POST /exports 使用登录会话，租户来自服务端。Idempotency-Key 为必填非空字符串，最长 64 字符。JSON 字段 status 为必填枚举 paid，limit 为可选整数 1 至 1000，缺省 100，不接受 null。将下例指向隔离服务，使用测试身份。

```sh
curl -i -X POST "$BASE/exports" -H "Authorization: Bearer $TEST_TOKEN" -H 'Idempotency-Key: run-1' -H 'Content-Type: application/json' -d '{"status":"paid","limit":50}'
```

202 返回 {"id":"e1","state":"queued"}。GET /exports/e1 成功返回 {"id":"e1","state":"ready","expiresAt":"2030-01-02T00:00:00Z"}。id 是不透明字符串，state 可取 queued、running、ready、failed、expired，UTC 到期时间只在 ready 时出现。错误示例为 403 {"code":"FORBIDDEN"}，同键异参返回 409，参数非法返回 422。错误体不泄露其他租户对象。

新增 export_job，主键 id，tenant、actor、request_key 组成唯一索引，存请求摘要、状态、到期时间，按状态和创建时间索引。事务同时写事件表，消费者按任务号去重。先建表和索引再启用入口。失败时关闭入口、排空队列并恢复旧读取路径，保留历史任务，清表另行授权。

| Task 与依赖 | REQ / AC / TC | 前提、动作与断言 | 验证与清理 |
| --- | --- | --- | --- |
| T1 依赖 schema | REQ-1 / AC1 / TC1 | 授权用户两次提交同一请求，仅一个任务、一次通知 | API 与队列，核对事务后清测试租户 |
| T1 依赖 schema | REQ-1 / AC2 / TC2 | 越权提交返回 403，任务和事件均为零 | 接口拒绝与存储断言 |
| T2 依赖 T1 | REQ-1 / AC3 / TC3 | 断网恢复后显示同一任务，到期后不能下载 | 浏览器与可控时钟，恢复网络与时钟 |

### 实施核对

每个 Task 独立列出允许修改的文件及真实测试实例，迁移任务另列 migration、rollback、migrationTest。示例 T1 如下。

```json
{"task":"T1","requirements":["REQ-1"],"files":["api/export.py","tests/test_export.py"],"needs":["schema"],"acceptance":{"AC1":["TC1"],"AC2":["TC2"]},"tests":{"TC1":["api:duplicate"],"TC2":["api:denied"]},"unresolved":[]}
```

用 Python 运行 [handoff.py](../../../scripts/shared/feature/handoff.py) 加模块路径和任务 JSON 路径，首次返回摘要并阻止实施。把摘要与实际评审记录绑定。批准文件记录 task、digest、approved、evidence 和 scope（analysis、design、implement、commit、pr）。按实际完成情况追加 --ready schema 和 --approval 批准文件 --action implement。评审通过与动作授权分别核对，只取二者允许的范围。变更文稿、任务或交付范围时重新核对。不得推断推送、合并或上线许可。

每批保存失败基线、实现后结果、影响文件、未决风险及恢复入口。提交前按暂存候选验证，交付前按最终候选全量验证。按[交付报告格式](06.md)先列结论、阻塞与需要的决定，再展开任务、验收、测试、风险和回退。
