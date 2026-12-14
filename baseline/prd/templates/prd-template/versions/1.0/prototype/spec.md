# 交付规格
<!-- 工程师按这里的数值还原原型，用什么组件库都按数值映射；Token 一节必须与 theme.js 的 PROTOTYPE_TOKENS 逐项一致 -->

## Token
间距按 4px 单位取阶梯值 0、0.5、1、1.5、2、3、4、5、6、8、10、12、16、20、24，对应 0 到 96px，不用阶梯外的值。

| 类别 | 名称 | 值 | 用途 |
| --- | --- | --- | --- |
| color | primary | `#3d63f5` | 主色：主按钮、链接、选中态 |
| color | primary-hover | `#3454d1` | 主按钮悬停 |
| color | primary-soft | `#eaeffe` | 主色浅底：选中行、聚焦外环、信息提示底色 |
| color | on-primary | `#ffffff` | 主色底上的文字 |
| color | success | `#12a150` | 成功、已完成 |
| color | success-soft | `#e3f4ea` | 成功标签底色 |
| color | warning | `#d98a00` | 警告、待处理 |
| color | warning-soft | `#fbf1df` | 警告标签底色 |
| color | danger | `#e5484d` | 错误、危险操作、驳回 |
| color | danger-soft | `#fce9e9` | 错误标签底色、校验错误底色 |
| color | info | `#3c70c6` | 中性提示 |
| color | info-soft | `#e7eef8` | 中性标签底色 |
| color | bg | `#f6f6f3` | 页面背景 |
| color | surface | `#ffffff` | 卡片、弹窗、表格背景 |
| color | surface-2 | `#f1f0ec` | 表头、次级区块背景、悬停行 |
| color | border | `#e4e3dd` | 分割线、卡片与输入框边框 |
| color | border-strong | `#cfcdc6` | 输入框悬停边框、强调分割 |
| color | text | `#18181a` | 正文、标题 |
| color | text-2 | `#5f5e5a` | 次要文字、表单标签 |
| color | text-3 | `#8f8d87` | 辅助说明、占位文字、禁用文字 |
| color | overlay | `rgba(16, 16, 18, 0.42)` | 弹窗遮罩 |
| color | chart-1 | `#3d63f5` | 图表系列一 |
| color | chart-2 | `#14b8a6` | 图表系列二 |
| color | chart-3 | `#f59e0b` | 图表系列三 |
| color | chart-4 | `#ec4899` | 图表系列四 |
| color | chart-5 | `#8b5cf6` | 图表系列五 |
| color | chart-6 | `#64748b` | 图表系列六 |
| text | xs | `12px/16px` | 辅助说明、标签、表格次要信息 |
| text | sm | `13px/20px` | 表格正文、表单标签 |
| text | base | `14px/22px` | 正文默认字号 |
| text | lg | `16px/24px` | 卡片标题、弹窗标题 |
| text | xl | `20px/28px` | 页面标题 |
| text | 2xl | `24px/32px` | 指标卡数值 |
| text | 3xl | `32px/40px` | 落地页首屏标题 |
| spacing | unit | `4px` | 间距单位，只用阶梯值 0、0.5、1、1.5、2、3、4、5、6、8、10、12、16、20、24 |
| spacing | control | `40px` | 按钮与输入框高度 |
| spacing | control-sm | `34px` | 紧凑按钮与输入框高度 |
| spacing | sidebar | `240px` | 后台侧栏宽度 |
| spacing | topbar | `56px` | 顶栏高度 |
| radius | sm | `8px` | 标签、小按钮 |
| radius | md | `12px` | 按钮、输入框、卡片 |
| radius | lg | `16px` | 弹窗、大卡片 |
| radius | full | `999px` | 胶囊标签、头像 |
| shadow | sm | `0 1px 2px rgba(20, 20, 15, 0.06), 0 1px 1px rgba(20, 20, 15, 0.03)` | 卡片 |
| shadow | md | `0 6px 16px -4px rgba(20, 20, 15, 0.1), 0 2px 4px rgba(20, 20, 15, 0.04)` | 下拉、悬浮操作条 |
| shadow | lg | `0 24px 48px -12px rgba(20, 20, 15, 0.24), 0 8px 16px -8px rgba(20, 20, 15, 0.1)` | 弹窗 |
| font | sans | `"PingFang SC", "HarmonyOS Sans SC", "Microsoft YaHei", system-ui, sans-serif` | 全部界面文字 |
| font | mono | `ui-monospace, "SF Mono", Menlo, monospace` | 单号、金额、代码 |
| breakpoint | sm | `640px` | 手机横屏 |
| breakpoint | md | `768px` | 平板竖屏，后台侧栏在此以下收起 |
| breakpoint | lg | `1024px` | 平板横屏与小屏笔记本 |
| breakpoint | xl | `1280px` | 桌面 |

## 组件规格
尺寸与状态里的颜色、字号、圆角都是上表的 Token 名，没写的状态表示该组件没有这个状态。

| 组件 | 尺寸 | 状态 |
| --- | --- | --- |
| 按钮 | 高 control，左右内边距 16，圆角 md，字号 base，图标与文字间距 8 | 默认：底 surface，1px border 描边，文字 text<br>hover：底 surface-2，描边 border-strong<br>focus：2px primary 外框，偏移 2<br>disabled：不透明度 50%，不可点<br>loading：文字左侧 16px 转圈，按钮不可点 |
| 主按钮 | 同按钮 | 默认：底与描边 primary，文字 on-primary<br>hover：底与描边 primary-hover<br>focus、disabled、loading：同按钮 |
| 危险按钮 | 同按钮 | 默认：底与描边 danger，文字 on-primary<br>hover：不透明度 90%<br>focus、disabled、loading：同按钮 |
| 小按钮 | 高 control-sm，左右内边距 12，字号 sm | 各状态同所属按钮 |
| 输入框与下拉 | 高 control，左右内边距 12，圆角 md，字号 base，占位文字 text-3 | 默认：底 surface，1px border 描边<br>hover：描边 border-strong<br>focus：描边 primary，4px primary-soft 外环<br>disabled：底 surface-2，文字 text-3<br>error：描边 danger，下方 xs 字号 danger 错误文案，间距 6 |
| 表单字段 | 标签在上，字号 sm，颜色 text-2，标签与控件间距 6 | 默认：必填在标签后加 danger 色星号<br>error：同输入框 |
| 卡片 | 内边距 20，圆角 md，阴影 sm | 默认：底 surface，1px border 描边 |
| 标签 | 左右内边距 8，上下 2，圆角 sm，字号 xs，字重 500 | 成功：success-soft 底，success 字<br>警告：warning-soft 底，warning 字<br>错误：danger-soft 底，danger 字<br>中性：info-soft 底，info 字<br>已结束：surface-2 底，text-3 字 |
| 表格 | 表头高 40，行高 48，单元格左右内边距 12，字号 sm | 默认：表头底 surface-2，文字 text-2；行间 1px border 分割<br>hover：行底 surface-2<br>loading：整表替换为加载中状态块<br>error：整表替换为失败状态块 |
| 弹窗 | 最大宽度 480，内边距 24，圆角 lg，阴影 lg，标题字号 lg，按钮右对齐间距 8 | 默认：底 surface，遮罩 overlay |
| 指标卡 | 内边距 20，圆角 md，标签字号 sm，数值字号 2xl 字重 600，标签与数值间距 8 | 默认：底 surface，阴影 sm<br>hover：阴影 md |
| 状态块 | 最小高度 240，内容居中，字号 sm | 默认：文字 text-3<br>loading：文案"加载中"<br>error：文字 danger |
| 提示条 | 顶部居中距顶 24，左右内边距 16，上下 8，圆角 md，字号 sm，阴影 md | 默认：底 text，文字 on-primary，2 秒后消失 |

## 布局
| 页面类型 | 栅格与宽度 | 断点变化 |
| --- | --- | --- |
| 后台页面 | 侧栏宽 sidebar，顶栏高 topbar，内容区内边距 24，区块间距 16 | md 以下侧栏隐藏 |
| 后台表单页 | 字段两列，列间距 24，行间距 20；底部操作栏固定在视口底部 | md 以下字段改为一列 |
| 后台详情页 | 主区占三分之二，状态流转记录占三分之一，间距 16 | lg 以下改为上下排列 |
| 后台看板页 | 指标卡四列，图表两列，间距 16 | lg 以下指标卡两列、图表一列 |
| Web 入口页 | 内容最大宽度 1200 居中，左右内边距 24；首屏上下内边距 96 | md 以下首屏上下内边距 64，功能区块一列，顶部菜单隐藏 |
| 手机页面 | 视口宽 375，顶栏高 topbar，内容内边距 16，卡片间距 12，底部 Tab 高 64 | 不适用 |
