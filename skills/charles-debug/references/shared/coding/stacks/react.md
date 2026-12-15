# React 规范
> 先查阅[编码规范索引](../guide.md)，按项目已确认的技术栈、布局和交付约束使用本册。

## 能力范围
- 单页应用、SSR/SSG 全栈应用、高交互性后台

## 技术栈（最优组合）
- 框架：Next.js 14+ (App Router)，SSR 优先
- 类型：TypeScript 严格模式
- 状态管理：Zustand（轻量全局态），React Context 仅用于主题/鉴权等少数场景
- 数据请求：TanStack Query (React Query) + axios
- **无感刷新 Token**：凡涉及登录鉴权的前端，axios **必须**实现无感刷新，响应拦截器捕获 401 时，用 refresh token 静默换取新 access token 后，仅在确认请求可安全重放时自动重试一次，写入结果未明时先查实际状态；并发请求需用队列/单飞（single-flight）避免重复刷新，刷新失败才跳转登录页。**例外**：刷新请求本身不递归刷新。若当前已在登录页，401 不触发刷新（登录接口本身返回 401 是凭证错误，直接向上抛出交由页面处理）
- 表单：React Hook Form + Zod 校验
- UI 方案：Tailwind CSS + shadcn/ui，构建可复用组件库
- 路由：Next.js 文件系统路由，动态路由采用 `[slug]` 形式

## 代码风格
- 类型：**强制 TypeScript**（严格模式），禁止用纯 JS 写组件或逻辑
- 组件：函数式组件 + Hooks
- 客户端组件：仅在必要时添加 `"use client";`，数据获取优先在服务端组件中进行
- 格式化：Prettier + ESLint（或 改用 Biome 统一处理）；用 Prettier 时设 `useTabs: true`，用 Biome 时设 `indentStyle: tab`
- **导入路径用别名 `@/`**：一律用 `@/xxx/xxx`（`@` 指向 `src`），**禁止**用 `../../xxx` 这类多级相对路径。在 `tsconfig.json` 的 `paths` 配置 `@/*` → `src/*`，先检查项目现有配置
- **文件头注释块**：每个 `.tsx` / `.ts` 文件最开头用块注释写一次作用描述与日期（见 [注释规范](../rules/text.md)），模板：
  ```tsx
  /**
   * 登录表单组件
   * 创建日期：2026-07-29
   * 修改日期：2026-08-01
   */
  "use client";

  export default function LoginForm() {
    ...
  }
  ```
- **命名**：组件文件夹/组件名 `PascalCase`（如 `LoginForm`）；自定义 Hook 文件与函数名一律 `useXxx` 前缀（如 `useAuth`、`useDebounce`），全局复用放 `src/hooks/`，页面私有放该路由 `_components/` 同级
- **列表渲染只用单次 `.map`**：JSX 里 `{list.map((item) => (...))}` 是集合处理写法的唯一例外（见 [common.md](../rules/common.md) 的"集合处理写法"），回调只返回元素；过滤、排序先在组件里用 `for...of` 算出具名变量，JSX 里不串 `.filter().map()`。核对 `{list.map(` 对应的实际 JSX 列表表达式，不扩大豁免范围
  ```tsx
  const paidOrders: Order[] = [];

  for (const order of orders) {
    if (order.paid) {
        paidOrders.push(order);
    }
  }

  return (
    <ul>
        {paidOrders.map((order) => (
            <li
                key={order.id}
            >
                {order.name}
            </li>
        ))}
    </ul>
  );
  ```

## 目录结构
> 单应用仓库在根目录，多应用仓库在 `apps/<应用名>/`，以下结构相对应用目录，仓库形态见 [architecture.md](../rules/architecture.md)。

- **路由页面**：Next.js App Router 强制以 `app/` 为路由目录（启用 `src/` 目录时为 `src/app/`，同一项目二选一），路由入口文件为框架约定的 `page.tsx` / `layout.tsx`（此处不改名为 `index`，遵循框架要求）
- **一切皆 `index`（非路由文件）**：每个组件独立一个文件夹，入口文件统一命名 `index.tsx`（`index.ts`、`index.css` 同理），即 `xxx/xxxx/index.tsx` 结构
- **页面私有组件就近放置**：只在某个路由页面用到、非全局的组件，放在该路由目录下的 `components/`（App Router 中前缀下划线 `_components/` 可避免被识别为路由段）；全局复用组件放到顶层 `src/components/`
- **`types` / `store` / `constants` 一律 index 化**：入口 `index.ts` 只做再导出，实体按业务域放 `modules/` 下，与 [vue.md](vue.md) 同一套结构
- **测试代码放应用根的 `tests/`**，不与源码混放，见 [testing.md](../domains/testing.md)
- 示例：
  ```
  <应用目录>/
  ├── src/
  │   ├── app/
  │   │   └── login/
  │   │       ├── page.tsx               # 路由入口（框架约定）
  │   │       └── _components/
  │   │           ├── LoginForm/index.tsx
  │   │           └── QrCode/index.tsx
  │   ├── components/                    # 全局复用组件（xxx/index.tsx）
  │   ├── types/
  │   │   ├── index.ts                   # 只做再导出
  │   │   └── modules/
  │   ├── store/
  │   │   ├── index.ts
  │   │   └── modules/
  │   ├── constants/
  │   │   ├── index.ts
  │   │   └── modules/
  │   ├── api/
  │   └── style/
  │       └── index.css
  └── tests/                             # 测试代码，不放进 src
  ```

## 类型、状态与常量
- 结构与命名和 [vue.md](vue.md) 完全一致：`types` / `store` / `constants` 各自 `index.ts` 做再导出，实体放 `modules/` 下
- 引用方从 `@/types`、`@/constants` 导入，**不直接导入 `modules/` 里的文件**
- 常量的 OPTIONS 数组与派生 MAP 的写法见 [vue.md 的常量小节](vue.md)

## 开发体验（dev）
- **Prettier 配置**：在项目的 `.prettierrc.json` 中使用 `useTabs: true`、`tabWidth: 2`、`printWidth: 100`、`singleAttributePerLine: true`、`htmlWhitespaceSensitivity: "ignore"`、`vueIndentScriptAndStyle: false`、`bracketSameLine: false`、`endOfLine: "lf"`、`semi: true`、`singleQuote: false` 和 `trailingComma: "all"`。键值独占一行并带尾逗号。对 JSON、JSONC、YML 和 YAML 覆写为 2 空格，与 `.editorconfig` 对齐
- **启动自动打开浏览器**：本地开发先核对项目实际的 `next dev --help`。仅在支持 `--open` 时配置 `"dev": "next dev --open"`，否则可用 `concurrently` 等配合 `open` / `opener` 在服务就绪后打开地址
- **codeInspectorPlugin**：dev 环境接入 `code-inspector-plugin`，点击页面元素直接跳到编辑器对应源码。在 `next.config` 的 webpack 钩子注册（仅开发生效）：
  ```ts
  import { codeInspectorPlugin } from "code-inspector-plugin";

  const nextConfig = {
    webpack: (config, { dev, isServer }) => {
        config.plugins.push(codeInspectorPlugin({ bundler: "webpack", dev, isServer }));
        return config;
    },
  };
  export default nextConfig;
  ```
  > 使用 Turbopack（`next dev --turbopack`）时按插件文档改用其 Turbopack 接入方式。

## 环境变量
- 需要环境配置时，按开发、测试和生产三套环境区分，另设共享默认值（Next.js 命名规范，点号分隔）：
  - `.env`：所有环境共享的默认值
  - `.env.development`：开发环境（`next dev` 时加载）
  - `.env.test`：测试环境（测试运行 / `NODE_ENV=test` 时加载）
  - `.env.production`：生产环境（`next build` / `next start` 时加载）
- 需暴露给浏览器的变量必须以 `NEXT_PUBLIC_` 前缀命名（如 `NEXT_PUBLIC_API_BASE_URL`），无前缀者仅服务端可读
- 含密钥的本地覆盖文件用 `.env.local` / `.env.*.local`，真实环境文件一律排除出 Git，仓库只提交脱敏示例，生产密钥由外部注入，测试不得回退到生产连接

## 样式
- **全局样式**统一放 `src/style/index.css`，在根 `layout.tsx` 一次性引入
- **组件/页面私有样式**就近放在对应组件目录（如 CSS Module `index.module.css`），不放全局
- 优先 Tailwind CSS，复杂样式抽取为自定义组件

## 测试
- 单元 / 组件测试：Vitest + @testing-library/react
- E2E 测试：Playwright
- 默认要求关键路径和公共组件有测试覆盖
