# Charles Coding -- Go
> charles-coding 的 Go 分册。**先遵循 [SKILL.md](../../SKILL.md) 的"全局约定"。**

## 能力范围
- API 服务、微服务、中间件、CLI 工具

## 技术栈与工具
- 版本：最新稳定版 Go
- 依赖管理：Go Modules (`go mod`)
- Web 框架：Gin
- ORM：GORM
- 项目结构：官方推荐的布局（`cmd/`, `internal/`, `pkg/` 等）
- 代码格式化：`gofmt` + `go vet`（强制）
- 额外检查：推荐 `golangci-lint` 开启常用 linter

## 项目布局
> 单应用仓库根目录即应用；多应用仓库里放在 `apps/<应用名>/` 下，目录内部同样按本节布局。仓库形态与已有项目的处理见 [architecture.md](../rules/architecture.md#项目目录结构)。

- 遵循 Go 官方推荐布局，按职责拆分，禁止把业务代码堆进 `main.go`：
  - `cmd/<程序名>/main.go`：每个可执行程序一个目录，入口只做装配（读配置、注入依赖、启动服务）
  - `internal/`：不对外的代码，Go 工具链禁止外部模块 import
  - `pkg/`：**仅当确实对外提供库时**才建，没有外部使用者就全部放 `internal/`
  - 测试 `xxx_test.go` 与被测源码同目录
- 服务示例（CLI、worker 同样适用，去掉 handler / repository 即可）：
  ```
  myservice/
  ├── cmd/
  │   └── myservice/
  │       └── main.go          # 入口，只做装配（读配置、注入依赖、启动服务）
  ├── internal/                # 项目私有代码，禁止被外部模块 import
  │   ├── handler/              # HTTP/Gin 路由与入参出参处理
  │   ├── service/               # 业务逻辑
  │   │   ├── order.go
  │   │   └── order_test.go      # 测试与源码同目录
  │   ├── repository/            # 数据访问（DB/缓存）
  │   └── model/                 # XxxRequest / XxxResponse、领域模型
  └── go.mod
  ```
- **请求/响应结构体统一放 `internal/model/`**：`XxxRequest` / `XxxResponse`，按业务域分文件（如 `user_model.go`），禁止散落在 handler 里现场定义

## 代码风格
- 使用 `gofmt` 统一格式化（注意：gofmt 用 Tab，与全局一致）
- **错误处理**：一律用 `fmt.Errorf("读取用户信息失败: %w", err)` 包装错误以保留调用链，禁止用 `%v`（会丢失底层错误类型，无法用 `errors.Is`/`errors.As` 判断）；上层用 `errors.Is(err, ErrTargetErr)` 判断哨兵错误、`errors.As(err, &customErr)` 提取自定义错误类型做进一步处理
- **并发**：优先使用 `goroutine` + `channel`，必要时使用 `sync` 原语；启动的 goroutine 必须能被外部取消（传入 `context.Context` 并在内部 `select` 监听 `ctx.Done()`），禁止起"野生"永不退出的 goroutine
- **context 传递**：所有跨层调用（handler → service → repository）的第一个参数一律是 `ctx context.Context`，用于传递超时、取消信号与请求级元数据（如 traceId）；禁止把 `context.Background()` 传到业务函数内部临时创建，应从最外层 handler 一路透传
- **defer / panic 约定**：
  - `defer` 用于资源释放（`file.Close()`、`db.Close()`、解锁），紧跟在资源获取语句之后，避免中间插入逻辑导致遗漏
  - **禁止**用 `panic` 做正常的错误处理流程；只在程序无法继续（如初始化失败）时使用
  - 每个 goroutine 内部若可能 panic，必须 `defer recover()` 兜底并记录日志，避免一个 goroutine panic 拖垮整个进程

## 集合处理写法
> 通用规则见 [common.md](../rules/common.md) 的"集合处理写法"。Go 标准库本身没有 Stream，要防的是把别的语言的写法搬进来。

- 集合的遍历、过滤、转换、汇总一律 `for range`，不合规的数据用 `continue` 提前跳过
- **禁止**自写泛型 `Map` / `Filter` / `Reduce` / `FlatMap` / `ForEach` 辅助函数
- **禁止**引入 `samber/lo` 这类函数式集合库
- **允许**：标准库 `slices` / `maps` 的 `Contains`、`Index`、`SortFunc` 这类单次调用
- `scripts/check.sh` 检查十三拦截 `go.mod` 与源码里的 `github.com/samber/lo`，以及 `func Map[` 这类泛型辅助函数定义

## 注释规范（Go 是全局"块注释优先"规则的例外）
- **所有注释一律用 `//`，多行也用连续 `//`**：Go 官方约定 doc comment 用 `//`，`gofmt` 与 `go doc` 都按这个约定处理。这是 [text.md](../rules/text.md) "多行注释用块注释"规则的明确例外
- **doc comment 以标识符名开头**：注释首个词必须是被注释的标识符名，如 `// GetUser 按 ID 查询用户，未命中返回 ErrUserNotFound。`
- **文件头同样用 `//`，与 `package` 之间空一行**：紧贴 `package` 的注释会被 `go doc` 当作包文档，文件头的日期会出现在包说明里，见下方模板
- 存量 Go 文件的 `/* */` 文件头保持原样，不需要迁移，`scripts/check.sh` 两种写法都放行；新建文件一律用 `//`
- 函数体内部的临时说明同样用 `//`

## 文件头模板
```go
// 用户业务逻辑
// 创建日期：2026-07-29
// 修改日期：2026-08-01

package service

// GetUser 按 ID 查询用户，未命中返回 ErrUserNotFound。
// 调用方需自行处理 ctx 取消，本函数不吞 context 错误。
func GetUser(ctx context.Context, id int64) (*model.User, error) {
```

## 测试
- 单元测试：标准库 `testing` + `testify/assert`
- Mock：接口抽象 + 手动 mock 或 `gomock`
- 风格：表驱动测试，覆盖率参见全局策略
