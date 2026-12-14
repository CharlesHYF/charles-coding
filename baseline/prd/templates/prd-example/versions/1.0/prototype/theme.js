/**
 * 原型主题：全部 token 与组件类的唯一来源，生成 Tailwind 样式块插入页面
 * 名字固定不改，值按选定的视觉参考改；改了值同步 spec.md 的 Token 表
 */

/**
 * 每个 token 是 [值, 用途]；字号的值写成 "字号/行高"
 * check.sh 会读这个对象，与 spec.md 的 Token 表逐项比对
 */
const PROTOTYPE_TOKENS = {
	color: {
		"primary": ["#3d63f5", "主色：主按钮、链接、选中态"],
		"primary-hover": ["#3454d1", "主按钮悬停"],
		"primary-soft": ["#eaeffe", "主色浅底：选中行、聚焦外环、信息提示底色"],
		"on-primary": ["#ffffff", "主色底上的文字"],
		"success": ["#12a150", "成功、已完成"],
		"success-soft": ["#e3f4ea", "成功标签底色"],
		"warning": ["#d98a00", "警告、待处理"],
		"warning-soft": ["#fbf1df", "警告标签底色"],
		"danger": ["#e5484d", "错误、危险操作、驳回"],
		"danger-soft": ["#fce9e9", "错误标签底色、校验错误底色"],
		"info": ["#3c70c6", "中性提示"],
		"info-soft": ["#e7eef8", "中性标签底色"],
		"bg": ["#f6f6f3", "页面背景"],
		"surface": ["#ffffff", "卡片、弹窗、表格背景"],
		"surface-2": ["#f1f0ec", "表头、次级区块背景、悬停行"],
		"border": ["#e4e3dd", "分割线、卡片与输入框边框"],
		"border-strong": ["#cfcdc6", "输入框悬停边框、强调分割"],
		"text": ["#18181a", "正文、标题"],
		"text-2": ["#5f5e5a", "次要文字、表单标签"],
		"text-3": ["#8f8d87", "辅助说明、占位文字、禁用文字"],
		"overlay": ["rgba(16, 16, 18, 0.42)", "弹窗遮罩"],
		"chart-1": ["#3d63f5", "图表系列一"],
		"chart-2": ["#14b8a6", "图表系列二"],
		"chart-3": ["#f59e0b", "图表系列三"],
		"chart-4": ["#ec4899", "图表系列四"],
		"chart-5": ["#8b5cf6", "图表系列五"],
		"chart-6": ["#64748b", "图表系列六"],
	},
	text: {
		"xs": ["12px/16px", "辅助说明、标签、表格次要信息"],
		"sm": ["13px/20px", "表格正文、表单标签"],
		"base": ["14px/22px", "正文默认字号"],
		"lg": ["16px/24px", "卡片标题、弹窗标题"],
		"xl": ["20px/28px", "页面标题"],
		"2xl": ["24px/32px", "指标卡数值"],
		"3xl": ["32px/40px", "落地页首屏标题"],
	},
	spacing: {
		"unit": ["4px", "间距单位，只用阶梯值 0、0.5、1、1.5、2、3、4、5、6、8、10、12、16、20、24"],
		"control": ["40px", "按钮与输入框高度"],
		"control-sm": ["34px", "紧凑按钮与输入框高度"],
		"sidebar": ["240px", "后台侧栏宽度"],
		"topbar": ["56px", "顶栏高度"],
	},
	radius: {
		"sm": ["8px", "标签、小按钮"],
		"md": ["12px", "按钮、输入框、卡片"],
		"lg": ["16px", "弹窗、大卡片"],
		"full": ["999px", "胶囊标签、头像"],
	},
	shadow: {
		"sm": ["0 1px 2px rgba(20, 20, 15, 0.06), 0 1px 1px rgba(20, 20, 15, 0.03)", "卡片"],
		"md": ["0 6px 16px -4px rgba(20, 20, 15, 0.1), 0 2px 4px rgba(20, 20, 15, 0.04)", "下拉、悬浮操作条"],
		"lg": ["0 24px 48px -12px rgba(20, 20, 15, 0.24), 0 8px 16px -8px rgba(20, 20, 15, 0.1)", "弹窗"],
	},
	font: {
		"sans": ["\"PingFang SC\", \"HarmonyOS Sans SC\", \"Microsoft YaHei\", system-ui, sans-serif", "全部界面文字"],
		"mono": ["ui-monospace, \"SF Mono\", Menlo, monospace", "单号、金额、代码"],
	},
	breakpoint: {
		"sm": ["640px", "手机横屏"],
		"md": ["768px", "平板竖屏，后台侧栏在此以下收起"],
		"lg": ["1024px", "平板横屏与小屏笔记本"],
		"xl": ["1280px", "桌面"],
	},
};

/**
 * 组件类：同一种组件在所有页面长得一样，尺寸与状态写进 spec.md 的组件规格
 * 只用 token 对应的类，不写具体数值
 */
const PROTOTYPE_COMPONENTS = `
@layer base {
	body {
		@apply bg-bg text-text text-base font-sans antialiased;
	}

	h1 {
		@apply text-xl font-semibold;
	}

	h2 {
		@apply text-lg font-semibold;
	}

	h3 {
		@apply text-lg font-semibold;
	}

	input[type="checkbox"],
	input[type="radio"] {
		@apply size-4 accent-primary;
	}
}

@layer components {
	.btn {
		@apply inline-flex h-control items-center justify-center gap-2 rounded-md border border-border bg-surface px-4 text-base text-text transition-colors hover:border-border-strong hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50;
	}

	.btn-primary {
		@apply border-primary bg-primary text-on-primary hover:border-primary-hover hover:bg-primary-hover;
	}

	.btn-danger {
		@apply border-danger bg-danger text-on-primary hover:opacity-90;
	}

	.btn-sm {
		@apply h-control-sm px-3 text-sm;
	}

	.field {
		@apply flex flex-col gap-1.5;
	}

	.field > label {
		@apply text-sm text-text-2;
	}

	.field.is-required > label::after {
		@apply text-danger;
		content: " *";
	}

	.input {
		@apply h-control w-full rounded-md border border-border bg-surface px-3 text-base text-text placeholder:text-text-3 hover:border-border-strong focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary-soft disabled:bg-surface-2 disabled:text-text-3;
	}

	.input.is-invalid {
		@apply border-danger focus:ring-danger-soft;
	}

	.field-error {
		@apply text-xs text-danger;
	}

	.card {
		@apply rounded-md border border-border bg-surface p-5 shadow-sm;
	}

	.tag {
		@apply inline-flex items-center rounded-sm px-2 py-0.5 text-xs font-medium;
	}

	.tag-success {
		@apply bg-success-soft text-success;
	}

	.tag-warning {
		@apply bg-warning-soft text-warning;
	}

	.tag-danger {
		@apply bg-danger-soft text-danger;
	}

	.tag-info {
		@apply bg-info-soft text-info;
	}

	.tag-muted {
		@apply bg-surface-2 text-text-3;
	}

	.table {
		@apply w-full border-collapse text-sm;
	}

	.table th {
		@apply h-10 border-b border-border bg-surface-2 px-3 text-left font-medium text-text-2;
	}

	.table td {
		@apply h-12 border-b border-border px-3 text-text;
	}

	.table tbody tr {
		@apply hover:bg-surface-2;
	}

	.link {
		@apply text-primary hover:underline;
	}

	.mask {
		@apply fixed inset-0 z-50 flex items-center justify-center bg-overlay p-4;
	}

	.modal {
		@apply w-full max-w-120 rounded-lg bg-surface p-6 shadow-lg;
	}

	.modal > h3 {
		@apply mb-3;
	}

	.state-block {
		@apply flex min-h-60 flex-col items-center justify-center gap-3 text-center text-sm text-text-3;
	}

	.state-block-error {
		@apply text-danger;
	}

	.kpi {
		@apply cursor-pointer rounded-md border border-border bg-surface p-5 shadow-sm transition-shadow hover:shadow-md;
	}

	.kpi__label {
		@apply text-sm text-text-2;
	}

	.kpi__value {
		@apply mt-2 text-2xl font-semibold text-text;
	}

	.toast {
		@apply fixed top-6 left-1/2 z-50 -translate-x-1/2 rounded-md bg-text px-4 py-2 text-sm text-on-primary shadow-md;
	}

	.statebar {
		@apply flex flex-wrap items-center gap-2 border-b border-border bg-text px-6 py-2 text-xs text-on-primary;
	}

	.statebar button {
		@apply rounded-sm border border-text-2 px-2 py-0.5 text-on-primary;
	}

	.statebar button.is-active {
		@apply border-primary bg-primary;
	}
}
`;

/**
 * 把 token 转成 Tailwind 的 @theme 块
 * 先清空 Tailwind 自带的同类取值，页面只能用这里定义的名字；static 让未被类名用到的变量也输出，SVG 可以直接写 var(--color-*)
 */
const buildThemeBlock = () => {
	const lines = [
		"--color-*: initial;",
		"--text-*: initial;",
		"--radius-*: initial;",
		"--shadow-*: initial;",
		"--font-sans: initial;",
		"--font-mono: initial;",
		"--font-serif: initial;",
		"--breakpoint-*: initial;",
	];

	Object.entries(PROTOTYPE_TOKENS.color).forEach(([name, [value]]) => {
		lines.push(`--color-${name}: ${value};`);
	});

	Object.entries(PROTOTYPE_TOKENS.text).forEach(([name, [value]]) => {
		const [size, lineHeight] = value.split("/");

		lines.push(`--text-${name}: ${size};`);
		lines.push(`--text-${name}--line-height: ${lineHeight};`);
	});

	Object.entries(PROTOTYPE_TOKENS.spacing).forEach(([name, [value]]) => {
		lines.push(name === "unit" ? `--spacing: ${value};` : `--spacing-${name}: ${value};`);
	});

	Object.entries(PROTOTYPE_TOKENS.radius).forEach(([name, [value]]) => {
		lines.push(`--radius-${name}: ${value};`);
	});

	Object.entries(PROTOTYPE_TOKENS.shadow).forEach(([name, [value]]) => {
		lines.push(`--shadow-${name}: ${value};`);
	});

	Object.entries(PROTOTYPE_TOKENS.font).forEach(([name, [value]]) => {
		lines.push(`--font-${name}: ${value};`);
	});

	Object.entries(PROTOTYPE_TOKENS.breakpoint).forEach(([name, [value]]) => {
		lines.push(`--breakpoint-${name}: ${value};`);
	});

	return `@theme static {\n${lines.join("\n")}\n}\n${PROTOTYPE_COMPONENTS}`;
};

// check.sh 在 Node 里读取 token 时没有 document，只导出对象，不插样式
if (typeof document !== "undefined") {
	const themeStyle = document.createElement("style");

	themeStyle.setAttribute("type", "text/tailwindcss");
	themeStyle.textContent = buildThemeBlock();
	document.head.appendChild(themeStyle);
}

if (typeof module !== "undefined") {
	module.exports = { PROTOTYPE_TOKENS };
}
