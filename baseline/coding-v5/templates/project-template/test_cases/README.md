<!--
	测试用例目录说明
	创建日期：2026-08-01
	说明：详细范例见 reference/examples/test_cases/，正式项目需按模块补齐全部用例
-->
# test_cases/ 目录说明

> 按**测试类型（unit / smoke / e2e / blackbox / whitebox）**组织测试用例。单应用仓库直接按测试类型分目录；多应用仓库先按应用名、再按测试类型分两级，应用名与 `apps/<应用名>/` 一致。压测不分应用，统一放 `stress/`。

单应用仓库：
```
test_cases/
├── unit/              # 单元测试（login、user、order 等，按功能模块分文件）
├── smoke/             # 冒烟测试
├── blackbox/          # 黑盒测试
├── whitebox/          # 白盒测试
├── e2e/               # 端到端测试（前端应用）
└── stress/            # 压力/性能测试
    ├── README.md
    └── load-test.js
```

多应用仓库：
```
test_cases/
├── order-api/
│   ├── unit/          # apps/order-api 的单元测试
│   ├── smoke/         # apps/order-api 的冒烟测试
│   ├── blackbox/
│   └── whitebox/
├── admin-web/
│   ├── unit/          # apps/admin-web 的组件渲染与交互测试
│   ├── smoke/
│   └── e2e/           # apps/admin-web 的端到端测试
├── sync-worker/
│   ├── unit/
│   └── smoke/
└── stress/            # 压力/性能测试，不分应用
    ├── README.md
    └── load-test.js
```

## 要求
- 每个模块的**每个功能（func）都要写测试用例**，覆盖正向、异常、边界、并发场景
- 测试用例表格格式见 charles-coding skill 的 `skills/charles-coding/standards/domains/testing.md`
- 详细范例参考 [reference/examples/test_cases/](../../examples/test_cases/)

## 占位文件
新项目初始化后，在各目录下创建 `.gitkeep` 占位，待功能开发后逐个填写测试用例。
