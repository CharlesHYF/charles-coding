# Charles Coding -- Rust
> charles-coding 的 Rust 分册。**先遵循 [SKILL.md](../../SKILL.md) 的"全局约定"。**

## 能力范围
- API 服务、CLI 工具、系统组件、高性能库

## 技术栈与工具
- 版本：最新稳定版 Rust（stable 工具链），edition 用当前最新版
- 依赖与构建：Cargo，依赖写在 `Cargo.toml`，`Cargo.lock` 提交到版本库（可执行程序必须提交）
- 代码格式化：`rustfmt`（强制），缩进 4 空格，即 rustfmt 默认值，与 `.editorconfig` 的 `[*.rs]` 一致
- 静态检查：`clippy`（强制），警告一律按错误处理
- 错误类型：库代码用 `thiserror`，可执行程序入口可用 `anyhow`
- 日志：`tracing` + `tracing-subscriber`

## 项目布局
> 单应用仓库根目录即应用；多应用仓库里放在 `apps/<应用名>/` 下，目录内部同样按本节布局。仓库形态与已有项目的处理见 [architecture.md](../rules/architecture.md#项目目录结构)。

- 遵循 Cargo 标准布局：`src/main.rs`（可执行程序）或 `src/lib.rs`（库），多个可执行文件放 `src/bin/`，集成测试放 `tests/`，基准放 `benches/`，示例放 `examples/`
- 按职责拆分，禁止把业务代码堆进 `main.rs`：
  ```
  myservice/
  ├── src/
  │   ├── main.rs            # 入口，只做装配（读配置、初始化日志、启动服务）
  │   ├── lib.rs             # 对外公开的 API，集成测试经由它调用
  │   ├── handler/           # 路由与入参出参处理
  │   ├── service/           # 业务逻辑
  │   ├── repository/        # 数据访问（DB/缓存）
  │   ├── model/             # 请求、响应与领域模型
  │   └── error.rs           # 本 crate 的错误类型（thiserror）
  ├── tests/                 # 集成测试；单元测试写在源码末尾的 #[cfg(test)] 模块
  ├── benches/               # 基准测试（按需）
  ├── examples/              # 示例程序（按需）
  ├── Cargo.toml
  └── Cargo.lock
  ```
- 业务逻辑放进 `lib.rs` 暴露的模块，`main.rs` 只调用 `lib` 的公开 API，这样 `tests/` 才能测到业务代码

## 命名
> 通用规则见 [naming.md](../rules/naming.md)，占位名禁令与其他语言一致。

| 对象 | 写法 | 示例 |
| --- | --- | --- |
| 类型（struct / enum / type 别名）与 trait | UpperCamelCase | `OrderService`、`PaymentGateway` |
| 函数、方法、变量、模块 | snake_case | `get_order`、`order_count`、`mod order_service` |
| 常量与 static | SCREAMING_SNAKE_CASE | `MAX_RETRY_COUNT`、`static DEFAULT_REGION` |

- `tmp` / `obj` / `foo` / `stuff` / `do_it` / `data1` 这类占位名与编号名一律禁止，`scripts/check.sh` 检查四拦截
- 布尔用 `is_` / `has_` / `can_` / `should_` 前缀，集合用复数

## 错误处理
- **库代码用 `thiserror` 定义错误类型**：每个 crate 一个错误枚举放 `error.rs`，变体写清业务含义，底层错误用 `#[from]` 保留来源
- **可执行程序入口可用 `anyhow`**：`main` 与命令分发层返回 `anyhow::Result`，用 `.context("读取配置文件失败")` 补充上下文；库代码不返回 `anyhow::Error`
- **非测试代码禁止 `.unwrap()`**：错误用 `?` 向上传播，交给调用方决定如何处理；`scripts/check.sh` 检查十五拦截 `tests/` 与 `benches/` 以外的 `.unwrap()`
- **`.expect("...")` 只用于不可能失败的场景，并写明原因**：如 `.expect("正则字面量在编译期已确定，不会解析失败")`；不能用它代替错误处理，是否写明原因由 code review 核对
- **禁止吞掉错误**：不得用 `let _ = ...`、`.ok()`、`.unwrap_or_default()` 丢弃有意义的错误；确实可以忽略的，先打日志再继续
- **禁止**用 `panic!` 做正常的错误处理流程，只在程序无法继续时使用（如启动时必需配置缺失）
- 示例：
  ```rust
  // 正确：? 向上传播，入口统一处理
  pub fn load_order(path: &Path) -> Result<Order, OrderError> {
      let content = fs::read_to_string(path)?;
      let order = serde_json::from_str(&content)?;

      Ok(order)
  }

  // 禁止：非测试代码 unwrap
  let content = fs::read_to_string(path).unwrap();
  ```

## unsafe
- `unsafe` 块上方必须有 `// SAFETY:` 注释，说明为什么这里是安全的（满足了哪些前置条件）
- 能用安全写法实现的不用 `unsafe`；`unsafe` 块只包住必须的那几行，不包整段逻辑
  ```rust
  // SAFETY: index 已在上方与 len 比较过，必定在切片范围内
  let price = unsafe { prices.get_unchecked(index) };
  ```

## 日志
- 用 `tracing` 输出结构化日志，入口用 `tracing-subscriber` 初始化；要求同 [logging.md](../domains/logging.md)
- **禁止**用 `println!` / `eprintln!` 打日志；CLI 程序向用户输出的正常结果可以用 `println!`，需在该处用注释写明是命令输出
- 示例：
  ```rust
  tracing::info!(order_id = %order.id, "订单创建成功");

  // 命令输出：打印查询结果给用户
  println!("{}", report);
  ```

## 常量与魔法数字
> 通用规则见 [common.md](../rules/common.md) 的"常量与魔法数字规范"。

- 只有业务含义不直观或会被多处复用的数字才提为常量（`const MAX_RETRY_COUNT: u32 = 3;`）
- 一次性、含义自明的数字直接写，如 `0`、`1`、下标、`Duration::from_secs(30)` 这类参数名已说明单位的值

## 集合处理写法
> Rust 是 [common.md](../rules/common.md) "集合处理写法" 的例外：迭代器适配器是语言惯用写法，编译器与 clippy 围绕它优化，强制改成显式循环反而降低可读性，`scripts/check.sh` 检查十三不拦截 Rust。

- **允许**迭代器适配器链：`.iter().filter(..).map(..).sum()`、`.collect()`、`Option` / `Result` 的 `.map` / `.and_then` 等
- 一条链只做一件事，超过 3 个适配器或闭包超过一行时拆成具名中间变量或显式 `for` 循环，便于加日志和打断点
- 闭包里不写有副作用的逻辑（写库、发请求、改外部状态）；有副作用的遍历用 `for` 循环
- 需要提前返回错误时用 `for` 循环配 `?`，或 `collect::<Result<Vec<_>, _>>()`，不在闭包里吞错误

推荐：一条链只做一件事
```rust
let total: u64 = orders.iter().filter(|order| order.paid).map(|order| order.amount).sum();
```

拆开：步骤多或闭包变长时改为具名变量或显式循环
```rust
let mut total: u64 = 0;

for order in orders.iter() {
    if !order.paid {
        continue;
    }

    tracing::debug!(order_id = order.id, "计入已支付订单");
    total += order.amount;
}
```

## 注释规范
- 注释用中文，规则与 [text.md](../rules/text.md) 一致：一条注释一行写完，正文不超过 3 行
- **公开项（`pub` 的函数、类型、trait、常量）用 `///` 文档注释**，写在属性宏之上
- 函数体内部的临时说明用 `//`
- `unsafe` 块的 `// SAFETY:` 注释见上方"unsafe"一节

## 文件头模板
- 文件头用 `//` 三行：作用描述、`创建日期：YYYY-MM-DD`、`修改日期：YYYY-MM-DD`，冒号全角，与后续代码空一行
```rust
// 订单业务逻辑
// 创建日期：2026-12-01
// 修改日期：2026-12-01

use crate::error::OrderError;

/// 按 ID 查询订单，未命中返回 OrderError::NotFound
pub fn get_order(order_id: u64) -> Result<Order, OrderError> {
```

## 测试
- **单元测试按 Rust 惯例写在源码文件末尾的 `#[cfg(test)] mod tests`**，可以测试私有函数
- **集成测试放 `tests/`**（Cargo 集成测试目录），通过 `lib.rs` 暴露的公开 API 测试
- 测试代码里可以用 `.unwrap()` / `.expect()`，失败即测试失败；`scripts/check.sh` 检查十五把第一个 `#[cfg(test)]` 之后的代码、`tests/` 与 `benches/` 视为测试代码，内联测试模块因此要放在文件末尾
- 覆盖率参见全局策略，用 `cargo test` 运行

## 交付闸门
交付前以下命令必须全部通过，`scripts/test.sh` 检测到 `Cargo.toml` 时自动执行：
```bash
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
```
