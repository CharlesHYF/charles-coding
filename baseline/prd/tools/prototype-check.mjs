/**
 * 校验单个原型目录的主题、参考对照表、写死样式、阶梯、界面编号、状态按钮与交付规格
 * 创建日期：2026-11-20
 * 修改日期：2026-11-20
 */

import { readFileSync, existsSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import vm from "node:vm";

const FILL_MARK = "[待填]";
const THEME_FILE = "theme.js";
const TAILWIND_FILE = "vendor/tailwind.js";
const REFERENCES_FILE = "references.md";
const SPEC_FILE = "spec.md";
const SCRIPT_FILE = "app.js";
const REFERENCE_ASSET_DIR = "assets/references/";
const NO_REFERENCE_PREFIX = "无：";

// 跳过的子目录：第三方文件与图片素材不是原型页面
const SKIPPED_DIRS = [
	"vendor",
	"assets",
];

// 间距只许用这些阶梯值，单位是 theme.js 里的 spacing.unit
const SPACING_STEPS = [
	"0",
	"0.5",
	"1",
	"1.5",
	"2",
	"3",
	"4",
	"5",
	"6",
	"8",
	"10",
	"12",
	"16",
	"20",
	"24",
];

// 受阶梯约束的间距类前缀
const SPACING_PREFIXES = [
	"p",
	"px",
	"py",
	"pt",
	"pr",
	"pb",
	"pl",
	"ps",
	"pe",
	"m",
	"mx",
	"my",
	"mt",
	"mr",
	"mb",
	"ml",
	"ms",
	"me",
	"gap",
	"gap-x",
	"gap-y",
	"space-x",
	"space-y",
	"inset",
	"inset-x",
	"inset-y",
	"top",
	"right",
	"bottom",
	"left",
	"start",
	"end",
];

const REQUIRED_STATE_VALUES = [
	"empty",
	"loading",
	"success",
	"error",
];

const REQUIRED_SPEC_SECTIONS = [
	"## Token",
	"## 组件规格",
	"## 布局",
];

// Tailwind 自带的调色板名：主题已清空这些颜色，写了不会生效，只会让页面缺色
const PALETTE_COLOR_REGEX = /^(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d{2,3}$|^(?:white|black)$/;
const COLOR_PREFIX_REGEX = /^(?:bg|text|border(?:-[trblxyse])?|ring|outline|fill|stroke|from|via|to|divide|accent|caret|decoration|placeholder)-(.+)$/;
const FONT_SIZE_REGEX = /^text-((?:xs|sm|base|lg|[0-9]?xl))$/;
const RADIUS_REGEX = /^rounded(?:-(?:[trblse]{1,2}))?-((?:none|xs|sm|md|lg|[0-9]?xl|full))$/;
const SHADOW_REGEX = /^shadow-((?:2xs|xs|sm|md|lg|[0-9]?xl|inner|none))$/;
const FONT_FAMILY_REGEX = /^font-(sans|serif|mono)$/;
const ARBITRARY_VALUE_REGEX = /[a-z0-9)]-\[[^\]\s]+\]/;
const HEX_COLOR_REGEX = /(?<![\w&])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\w-])/;
const INLINE_STYLE_REGEX = /\sstyle\s*=\s*["']/;
const VISIBLE_ID_REGEX = /REQ-[0-9]+\.[0-9]+-[0-9]{3}|Task-[0-9]{3}/g;
const URL_REGEX = /^https?:\/\/\S+/;

const problems = [];

const reportProblem = (message) => {
	problems.push(message);
};

const listHtmlFiles = (root, current = root) => {
	const found = [];

	for (const name of readdirSync(current).sort()) {
		const full = join(current, name);

		if (statSync(full).isDirectory()) {
			if (current === root && SKIPPED_DIRS.includes(name)) {
				continue;
			}

			found.push(...listHtmlFiles(root, full));
			continue;
		}

		if (name.endsWith(".html")) {
			found.push(full);
		}
	}

	return found;
};

const lineOf = (text, index) => text.slice(0, index).split("\n").length;

const loadTokens = (themePath) => {
	const sandbox = {
		module: {
			exports: {},
		},
	};

	try {
		vm.runInNewContext(readFileSync(themePath, "utf8"), sandbox, { filename: themePath });
	} catch (error) {
		reportProblem(`${themePath} 执行失败：${error.message}`);
		return null;
	}

	const tokens = sandbox.module.exports.PROTOTYPE_TOKENS;

	if (!tokens) {
		reportProblem(`${themePath} 没有导出 PROTOTYPE_TOKENS`);
		return null;
	}

	return tokens;
};

const flattenTokens = (tokens) => {
	const flat = new Map();

	for (const [category, items] of Object.entries(tokens)) {
		for (const [name, entry] of Object.entries(items)) {
			flat.set(`${category}.${name}`, String(entry[0]));
		}
	}

	return flat;
};

const readTableRows = (markdown, heading) => {
	const start = markdown.indexOf(`${heading}\n`);

	if (start === -1) {
		return null;
	}

	const rest = markdown.slice(start + heading.length + 1);
	const nextHeading = rest.search(/^## /m);
	const section = nextHeading === -1 ? rest : rest.slice(0, nextHeading);
	const rows = section.split("\n").filter((line) => line.trim().startsWith("|"));

	// 去掉表头与分隔行
	return rows.slice(2).map((line) => line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim()));
};

const isValidSource = (protoDir, cell) => {
	if (cell.includes(FILL_MARK)) {
		return true;
	}

	if (URL_REGEX.test(cell)) {
		return true;
	}

	if (cell.startsWith(NO_REFERENCE_PREFIX)) {
		return cell.length > NO_REFERENCE_PREFIX.length;
	}

	const assetPath = cell.split(/\s+/)[0];

	return assetPath.startsWith(REFERENCE_ASSET_DIR) && existsSync(join(protoDir, assetPath));
};

const checkThemeFiles = (protoDir, htmlFiles) => {
	if (!existsSync(join(protoDir, THEME_FILE))) {
		reportProblem(`${protoDir} 是旧形态原型，缺少 ${THEME_FILE}。迁移：从骨架 prototype/ 复制 ${THEME_FILE}、${TAILWIND_FILE}、${REFERENCES_FILE}、${SPEC_FILE}，按视觉参考改 token 值，页面改用骨架里的类重写并删掉 style.css；迁移前不检查写死样式与阶梯`);
		return;
	}

	if (!existsSync(join(protoDir, TAILWIND_FILE))) {
		reportProblem(`${protoDir} 缺少 ${TAILWIND_FILE}(从骨架 prototype/vendor/ 原样复制)`);
	}

	for (const file of htmlFiles) {
		const html = readFileSync(file, "utf8");
		const themeAt = html.search(/<script[^>]+src="[^"]*theme\.js"/);
		const tailwindAt = html.search(/<script[^>]+src="[^"]*vendor\/tailwind\.js"/);

		if (themeAt === -1 || tailwindAt === -1 || themeAt > tailwindAt) {
			reportProblem(`${file} 的 <head> 要先引 ${THEME_FILE} 再引 ${TAILWIND_FILE}`);
		}
	}
};

const checkReferences = (protoDir, htmlFiles) => {
	const referencesPath = join(protoDir, REFERENCES_FILE);

	if (!existsSync(referencesPath)) {
		reportProblem(`${protoDir} 缺少 ${REFERENCES_FILE}(做原型前确认的参考产品，见 prototype.md 的参考同类产品)`);
		return;
	}

	const markdown = readFileSync(referencesPath, "utf8");
	const visualRows = readTableRows(markdown, "## 视觉参考");
	const pageRows = readTableRows(markdown, "## 页面参考");

	if (!visualRows || visualRows.length === 0) {
		reportProblem(`${referencesPath} 的"视觉参考"一节至少要有一行`);
	}

	if (!pageRows) {
		reportProblem(`${referencesPath} 缺少"页面参考"一节`);
		return;
	}

	for (const row of visualRows ?? []) {
		if (!isValidSource(protoDir, row[1] ?? "")) {
			reportProblem(`${referencesPath} 视觉参考 ${row[0]} 的来源不合法：${row[1] ?? "未写"}(写 http(s) 链接、${REFERENCE_ASSET_DIR} 下存在的截图，或"${NO_REFERENCE_PREFIX}理由")`);
		}
	}

	const listedPages = new Set(pageRows.map((row) => row[0].split("#")[0]));

	for (const row of pageRows) {
		if (!isValidSource(protoDir, row[1] ?? "")) {
			reportProblem(`${referencesPath} ${row[0]} 的结构参考来源不合法：${row[1] ?? "未写"}(写 http(s) 链接、${REFERENCE_ASSET_DIR} 下存在的截图，或"${NO_REFERENCE_PREFIX}理由")`);
		}
	}

	for (const file of htmlFiles) {
		const page = relative(protoDir, file);

		if (!listedPages.has(page)) {
			reportProblem(`${page} 不在 ${referencesPath} 的页面参考表里`);
		}
	}
};

const checkHardcodedStyles = (file, text) => {
	const checks = [
		[INLINE_STYLE_REGEX, "内联 style(样式写成 token 对应的类)"],
		[ARBITRARY_VALUE_REGEX, "Tailwind 任意值(只用 token 对应的类)"],
		[HEX_COLOR_REGEX, "写死的颜色(用 token 类，SVG 写 var(--color-*) 或 currentColor)"],
	];

	for (const [pattern, label] of checks) {
		const global = new RegExp(pattern.source, "g");

		for (const match of text.matchAll(global)) {
			reportProblem(`${file}:${lineOf(text, match.index)} ${label}：${match[0].trim()}`);
		}
	}
};

const checkClassNames = (file, html, tokenNames) => {
	for (const match of html.matchAll(/\sclass\s*=\s*"([^"]*)"/g)) {
		const line = lineOf(html, match.index);

		for (const rawToken of match[1].split(/\s+/).filter(Boolean)) {
			const utility = rawToken.split(":").pop().replace(/^!/, "").replace(/^-/, "");

			for (const prefix of SPACING_PREFIXES) {
				const spacing = utility.match(new RegExp(`^${prefix}-([0-9]+(?:\\.[0-9]+)?)$`));

				if (spacing && !SPACING_STEPS.includes(spacing[1])) {
					reportProblem(`${file}:${line} 间距 ${rawToken} 不在阶梯内(可用 ${SPACING_STEPS.join("、")})`);
				}
			}

			if (!tokenNames) {
				continue;
			}

			const colorMatch = utility.match(COLOR_PREFIX_REGEX);

			if (colorMatch && PALETTE_COLOR_REGEX.test(colorMatch[1].split("/")[0])) {
				reportProblem(`${file}:${line} 颜色 ${rawToken} 不是主题里的颜色(可用 ${tokenNames.color.join("、")})`);
			}

			const rules = [
				[FONT_SIZE_REGEX, tokenNames.text, "字号"],
				[RADIUS_REGEX, [...tokenNames.radius, "none"], "圆角"],
				[SHADOW_REGEX, [...tokenNames.shadow, "none"], "阴影"],
				[FONT_FAMILY_REGEX, tokenNames.font, "字体"],
			];

			for (const [pattern, allowed, label] of rules) {
				const found = utility.match(pattern);

				if (found && !allowed.includes(found[1])) {
					reportProblem(`${file}:${line} ${label} ${rawToken} 不在主题里(可用 ${allowed.join("、")})`);
				}
			}
		}
	}
};

const removeStatebar = (html) => {
	const start = html.search(/<div[^>]*class="[^"]*\bstatebar\b[^"]*"/);

	if (start === -1) {
		return html;
	}

	let depth = 0;
	const tagPattern = /<\/?div\b[^>]*>/g;
	tagPattern.lastIndex = start;

	for (const tag of html.matchAll(tagPattern)) {
		if (tag.index < start) {
			continue;
		}

		depth += tag[0].startsWith("</") ? -1 : 1;

		if (depth === 0) {
			return html.slice(0, start) + html.slice(tag.index + tag[0].length);
		}
	}

	return html.slice(0, start);
};

const checkVisibleIds = (file, html) => {
	// 只看页面上能看到的文字：去掉注释、脚本、样式、状态切换条与全部标签属性
	const visible = removeStatebar(html)
		.replace(/<!--[\s\S]*?-->/g, "")
		.replace(/<script[\s\S]*?<\/script>/g, "")
		.replace(/<style[\s\S]*?<\/style>/g, "")
		.replace(/<[^>]+>/g, " ");

	for (const match of visible.matchAll(VISIBLE_ID_REGEX)) {
		reportProblem(`${file} 界面上出现了编号 ${match[0]}(需求与任务编号写在文档里，不放进产品界面)`);
	}
};

const checkStateButtons = (file, html) => {
	if (!/class="[^"]*\bstatebar\b/.test(html)) {
		return;
	}

	const values = new Set([...html.matchAll(/data-state-btn="([^"]+)"/g)].map((match) => match[1]));
	const missing = REQUIRED_STATE_VALUES.filter((value) => !values.has(value));

	if (missing.length > 0) {
		reportProblem(`${file} 的状态按钮缺少 data-state-btn 取值：${missing.join("、")}(四种状态固定为 ${REQUIRED_STATE_VALUES.join("、")})`);
	}
};

const checkSpec = (protoDir, tokens) => {
	const specPath = join(protoDir, SPEC_FILE);

	if (!existsSync(specPath)) {
		reportProblem(`${protoDir} 缺少 ${SPEC_FILE}(Token、组件规格、布局三节，给工程师按数值还原)`);
		return;
	}

	const markdown = readFileSync(specPath, "utf8");

	for (const section of REQUIRED_SPEC_SECTIONS) {
		if (!markdown.includes(`${section}\n`)) {
			reportProblem(`${specPath} 缺少"${section.replace("## ", "")}"一节`);
		}
	}

	if (!tokens) {
		return;
	}

	const expected = flattenTokens(tokens);
	const written = new Map();

	for (const row of readTableRows(markdown, "## Token") ?? []) {
		written.set(`${row[0]}.${row[1]}`, (row[2] ?? "").replace(/^`|`$/g, ""));
	}

	for (const [key, value] of expected) {
		if (!written.has(key)) {
			reportProblem(`${specPath} 的 Token 表缺少 ${key}，theme.js 里是 ${value}`);
		} else if (written.get(key) !== value) {
			reportProblem(`${specPath} 的 Token 表 ${key} 写的是 ${written.get(key)}，theme.js 里是 ${value}`);
		}
	}

	for (const key of written.keys()) {
		if (!expected.has(key)) {
			reportProblem(`${specPath} 的 Token 表多出 ${key}，theme.js 里没有`);
		}
	}
};

const main = () => {
	const protoDir = process.argv[2];

	if (!protoDir || !existsSync(protoDir)) {
		console.error("用法: prototype-check.mjs <prototype 目录>");
		process.exit(2);
	}

	const htmlFiles = listHtmlFiles(protoDir);
	const themePath = join(protoDir, THEME_FILE);
	const tokens = existsSync(themePath) ? loadTokens(themePath) : null;
	const tokenNames = tokens
		? Object.fromEntries(Object.entries(tokens).map(([category, items]) => [category, Object.keys(items)]))
		: null;

	checkThemeFiles(protoDir, htmlFiles);
	checkReferences(protoDir, htmlFiles);

	for (const file of htmlFiles) {
		const html = readFileSync(file, "utf8");

		// 旧形态整页要重写，逐行报写死样式没有意义
		if (tokens) {
			checkHardcodedStyles(file, html);
			checkClassNames(file, html, tokenNames);
		}

		checkVisibleIds(file, html);
		checkStateButtons(file, html);
	}

	const scriptPath = join(protoDir, SCRIPT_FILE);

	if (existsSync(scriptPath)) {
		const script = readFileSync(scriptPath, "utf8");

		if (tokens) {
			checkHardcodedStyles(scriptPath, script);
		}

		for (const match of script.matchAll(VISIBLE_ID_REGEX)) {
			reportProblem(`${scriptPath}:${lineOf(script, match.index)} 脚本里写了编号 ${match[0]}(需求与任务编号不放进产品界面)`);
		}
	}

	checkSpec(protoDir, tokens);

	for (const problem of problems) {
		console.log(problem);
	}
};

main();
