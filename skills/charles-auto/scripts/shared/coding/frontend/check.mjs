/**
 * 按真实语法读取前端源码。只生成局部空白与安全尾逗号改动。
 * 创建日期：2026-12-31
 * 修改日期：2026-12-31
 */
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

const load = createRequire(import.meta.url);
const tabs = count => "\t".repeat(count);
const sensitive = /^(pre|textarea|code|svg|math|title|option)$/i;
const inline = /^(a|b|em|i|span|small|strong|u|label|code|img|input|sup|sub)$/i;
// 只有明确的独立布局或按钮可视为文本边界。其余标签和自定义组件保守地按连续内容处理。
const textBoundary = /^(article|aside|blockquote|button|div|fieldset|footer|form|h[1-6]|header|li|main|nav|ol|p|section|table|tr|ul)$/i;

function plan(source, ext) {
	const edits = [];
	const manual = [];

	function issue(start, rule, reason) {
		manual.push({
			start,
			rule,
			reason,
		});
	}

	function replace(start, end, value, rule, reason) {
		const old = source.slice(start, end);

		if (old === value) {
			return;
		}

		if (start > end || old.replace(/[\s,]/gu, "") || value.replace(/[\s,]/gu, "")) {
			issue(start, rule, "保留注释或复杂表达式，请人工拆行");

			return;
		}

		edits.push({
			start,
			end,
			value,
			rule,
			reason,
		});
	}

	function before(start, depth, rule, blank = false) {
		let pos = start;

		while (pos > 0 && /\s/u.test(source[pos - 1])) {
			pos--;
		}

		replace(pos, start, (blank ? "\n\n" : "\n") + tabs(depth), rule, "按层级分行");
	}

	function parts(start, end, depth, rule) {
		const text = source.slice(start, end);

		if (!text.trim()) {
			return;
		}

		before(start + text.length - text.trimStart().length, depth, rule);
	}

	// 仅提示直接展示的高风险绑定，不能根据变量名推断真正的产品文案。
	function rawError(text, at) {
		const sourceValue = /^(?:[\w$]+\s*\??\.\s*)*(?:errorMsg|errorMessage|errMsg|error|err|exception|e\??\.(?:message|stack)|(?:res|response|result)(?:\??\.data)?\??\.(?:message|msg))\b/i;

		if (sourceValue.test(text.trim())) {
			issue(at, "F18", "疑似直接展示错误，请核实消息组件、脱敏文案与恢复操作");
		}
	}

	function markup() {
		const compiler = load("@vue/compiler-dom");
		const root = compiler.parse(source, {
			parseMode: ext === "vue" ? "sfc" : "html",
			comments: true,
		});

		function element(node, depth) {
			const { tag, props, children, loc } = node;
			const name = tag.toLowerCase();
			const childDepth = name === "html" ? depth : depth + 1;
			const start = loc.start.offset;
			const end = loc.end.offset;
			const last = props.at(-1);
			const bracket = source.indexOf(">", last ? last.loc.end.offset : start + 1);
			const close = loc.source.lastIndexOf("</");
			const inner = close < 0 ? end : start + close;

			if (bracket < 0 || props.some(p => p.name === "pre")) {
				return;
			}

			if (name === "style" || name === "script") {
				const lang = props.find(p => p.name === "lang")?.value?.content;
				const type = props.find(p => p.name === "type")?.value?.content;

				if (name === "style" && (!lang || lang === "css")) {
					css(bracket + 1, inner, ext === "vue" ? 0 : childDepth);
				} else if (name === "script" && (!type || /^(module|text\/javascript|application\/javascript)$/.test(type))) {
					script(bracket + 1, inner, lang || "js", ext === "vue" ? 0 : childDepth);
				}

				return;
			}

			if (sensitive.test(tag)) {
				return;
			}

			if (props.length && !(ext === "vue" && !depth && name === "template")) {
				for (const prop of props) {
					before(prop.loc.start.offset, depth + 1, props.length > 1 ? "F02" : "F03");
				}

				before(bracket - Number(Boolean(node.isSelfClosing)), depth, "F05");
			}

			if (node.isSelfClosing && compiler.parserOptions.isNativeTag?.(tag) && !compiler.parserOptions.isVoidTag?.(tag)) {
				issue(start, "F07", "非空原生元素须配对，核对闭合范围");
			}

			for (const prop of props) {
				if (prop.exp && (/^(text|html)$/.test(prop.name) || /^(message|content|description)$/.test(prop.arg?.content))) {
					rawError(prop.exp.loc.source, prop.loc.start.offset);
				}
			}

			if (close < 0 || !children.length) {
				return;
			}

			for (const child of children) {
				if (child.type === 5) {
					rawError(child.content.loc.source, child.loc.start.offset);
				}
			}

			const elements = children.filter(child => child.type === 1);
			const meaningful = children.filter(child => child.loc.source.trim());
			const contentStart = edits.length;

			if (meaningful.length === 1 && [
				2,

				5,
			].includes(meaningful[0].type)) {
				if (ext === "vue" || !inline.test(name) || /[\r\n]/.test(source.slice(bracket + 1, inner))) {
					parts(bracket + 1, inner, depth + 1, "F04");
					before(inner, depth, "F04");
				} else {
					issue(start, "F04", "内联文本的空格可能可见，请人工核对");
				}
			} else if (elements.length && meaningful.length === elements.length) {
				for (const [index, child] of elements.entries()) {
					const previous = elements[index - 1];

					if (ext === "html" && previous && (inline.test(previous.tag) || inline.test(child.tag)) &&
						previous.loc.end.offset === child.loc.start.offset) {
						issue(child.loc.start.offset, "F06", "相邻内联内容可能受空白影响");
					} else {
						before(child.loc.start.offset, childDepth, "F06", index > 0);
					}
				}

				before(inner, depth, "F04");
			}

			for (const child of elements) {
				element(child, childDepth);
			}

			// 换行可能引入可见的空白，Vue 也可能丢掉相邻标签间原有的空格。
			if (elements.length && edits.length > contentStart) {
				const mixed = children.some(child => child.type === 2 || child.type === 5);
				const adjacent = elements.some((child, i) => i && !textBoundary.test(child.tag) && !textBoundary.test(elements[i - 1].tag));

				if (mixed || adjacent) {
					const change = edits.slice(contentStart).find(edit => edit.rule === "F04" || edit.rule === "F06");

					if (change) {
						issue(change.start, change.rule, "换行可能改变混排或行内空白，请人工核对");
					}
				}
			}
		}

		for (const child of root.children) {
			if (child.type === 1) {
				element(child, 0);
			}
		}
	}

	function script(offset, end, language, baseDepth = 0) {
		const ts = load("typescript");
		const text = source.slice(offset, end);
		const tree = ts.createSourceFile("source." + language, text, ts.ScriptTarget.Latest, true);

		if (tree.parseDiagnostics.length) {
			throw new Error(ts.flattenDiagnosticMessageText(tree.parseDiagnostics[0].messageText, " "));
		}

		const pos = node => offset + node.getStart(tree);
		const finish = node => offset + node.end;

		function visit(node, depth) {
			const array = ts.isArrayLiteralExpression(node);
			const object = ts.isObjectLiteralExpression(node);
			const imports = ts.isNamedImports(node);
			const members = object ? node.properties : node.elements;
			const expand = array || object || (imports && (members.length > 3 || node.parent.parent.getText(tree).length > 100));
			const jsx = ts.isJsxElement(node);

			if (ts.isJsxExpression(node) && node.expression && !ts.isJsxAttribute(node.parent)) {
				rawError(node.expression.getText(tree), pos(node));
			}

			if (ts.isBinaryExpression(node) && node.operatorToken.kind === ts.SyntaxKind.EqualsToken && /\.(?:textContent|innerText|innerHTML)$/.test(node.left.getText(tree))) {
				rawError(node.right.getText(tree), pos(node.right));
			}

			if (ts.isCallExpression(node) && /(?:^|\.)(?:toast|message|ElMessage|notification|notify|alert)(?:\.(?:error|warning|info|show))?$/i.test(node.expression.getText(tree))) {
				for (const argument of node.arguments) {
					rawError(argument.getText(tree), pos(argument));
				}
			}

			if (expand && members.length && !members.some(ts.isOmittedExpression)) {
				const rule = array ? "F10" : imports ? "F11" : "F08";

				for (const [index, member] of members.entries()) {
					before(pos(member), depth + 1, rule, array && index > 0);
				}

				const last = members.at(-1);
				replace(finish(last), finish(node) - 1, ",\n" + tabs(depth), rule, "尾逗号与闭合缩进");
			}

			if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
				for (const prop of node.attributes.properties) {
					before(pos(prop), depth + 1, "F02");
				}

				if (node.attributes.properties.length) {
					before(finish(node) - (ts.isJsxSelfClosingElement(node) ? 2 : 1), depth, "F05");
				}

				if (ts.isJsxSelfClosingElement(node) && /^(div|button|span|iframe|section|article|p)$/.test(node.tagName.getText(tree))) {
					issue(pos(node), "F07", "普通标签使用成对写法");
				}
			}

			if (jsx && sensitive.test(node.openingElement.tagName.getText(tree))) {
				return;
			}

			if (jsx) {
				const children = node.children.filter(c => !ts.isJsxText(c) || c.getText(tree).trim());

				if (children.length === 1 && ts.isJsxText(children[0])) {
					const raw = text.slice(node.openingElement.end, node.closingElement.getStart(tree));

					if (/^\S.*\S$|^\S$/u.test(raw)) {
						before(finish(node.openingElement), depth + 1, "F04");
						before(pos(node.closingElement), depth, "F04");
					} else if (!raw.includes("\n")) {
						issue(pos(node), "F04", "保留 JSX 文本首尾空白");
					}
				} else if (children.length && children.every(c => ts.isJsxElement(c) || ts.isJsxSelfClosingElement(c))) {
					if (node.children.some(c => ts.isJsxText(c) && !c.text.includes("\n"))) {
						issue(pos(node), "F06", "保留 JSX 显式空白");
					} else {
						children.forEach((child, i) => before(pos(child), depth + 1, "F06", i > 0));
						before(pos(node.closingElement), depth, "F04");
					}
				}
			}

			if (ts.isBlock(node) || ts.isSourceFile(node)) {
				let previous;

				for (const item of node.statements) {
					const line = source.slice(0, pos(item)).split("\n").at(-1);

					if (/^[\t ]* /.test(line) && !line.trim()) {
						issue(pos(item), "F01", "语句使用 Tab 缩进");
					}

					if (previous) {
						const grouped = ts.isImportDeclaration(previous) && ts.isImportDeclaration(item);
						const kind = value => value.importClause?.isTypeOnly ? 2 : /^["'](@\/|\.)/.test(value.moduleSpecifier.getText(tree)) ? 1 : 0;

						if (grouped && kind(previous) > kind(item)) {
							issue(pos(item), "F11", "检查有副作用的导入，再调整导入顺序");
						}

						const gap = text.slice(previous.end, item.getStart(tree));
						const block = value => /}$/.test(value.getText(tree)) || ts.isFunctionDeclaration(value);

						if (!gap.trim() && (grouped ? kind(previous) !== kind(item) : ts.isImportDeclaration(previous) || block(previous) || block(item))) {
							before(pos(item), depth + (ts.isBlock(node) ? 1 : 0), "F12", true);
						}
					}

					previous = item;
				}
			}

			ts.forEachChild(node, child => {
				const nested = expand || ts.isBlock(node) || (jsx && node.children.includes(child));
				visit(child, depth + Number(nested));
			});
		}

		visit(tree, baseDepth);
	}

	function css(offset, end, baseDepth = 0) {
		const postcss = load("postcss");
		const sheet = postcss.parse(source.slice(offset, end), {
			from: undefined,
		});

		function walk(container, level) {
			for (const [index, child] of container.nodes.entries()) {
				const start = offset + child.source.start.offset;
				const block = Boolean(child.nodes);
				const rule = block ? "F14" : "F13";

				if (start !== 0) {
					before(start, level, rule, block && index > 0);
				}

				if (child.type === "rule" && child.selector.includes(",") && !/[("'[\]\\]/.test(child.selector)) {
					const comma = /,\s*/g;
					let match;

					while ((match = comma.exec(child.selector))) {
						replace(start + match.index, start + comma.lastIndex, ",\n" + tabs(level), "F14", "每行一个选择器");
					}
				}

				if (block && child.nodes.length) {
					walk(child, level + 1);
					before(offset + child.source.end.offset - 1, level, "F13");
				}
			}
		}

		walk(sheet, baseDepth);
	}

	if ([
		"html",

		"vue",
	].includes(ext)) {
		markup();
	} else if (ext === "css") {
		css(0, source.length);
	} else if (/^([cm]?[jt]s|[jt]sx)$/.test(ext)) {
		script(0, source.length, ext);
	} else {
		throw new Error("不支持的类型，需使用对应栈检查器");
	}

	return {
		edits,
		manual,
	};
}

export function inspect(source, ext) {
	const { edits, manual } = plan(source, ext);
	let next = source;
	let boundary = source.length + 1;

	for (const edit of edits.sort((a, b) => b.start - a.start)) {
		if (edit.end > boundary) {
			throw new Error("排版变更重叠，需人工核对");
		}

		next = next.slice(0, edit.start) + edit.value + next.slice(edit.end);
		boundary = edit.start;
	}

	return {
		next,
		issues: manual.concat(edits),
		manual,
	};
}

export function main(files, fix = false) {
	if (!files.length) {
		console.error("请明确传入需要检查的文件");
		process.exitCode = 2;
	}

	for (const file of files) {
		try {
			const info = fs.lstatSync(file);

			if (!info.isFile() || fs.realpathSync(file) !== fs.realpathSync(path.dirname(file)) + path.sep + path.basename(file) || info.nlink !== 1) {
				throw new Error("需要非链接的独立普通文件");
			}

			const raw = fs.readFileSync(file);
			const source = raw.toString("utf8");

			if (!Buffer.from(source).equals(raw) || source.includes("\0")) {
				throw new Error("需要 UTF-8 文本");
			}

			const ext = path.extname(file).slice(1);
			const result = inspect(source, ext);

			if (source.includes("\r") || !source.endsWith("\n")) {
				const ending = {
					start: source.length,
					rule: "F16",
					reason: "请在确认字符串语义后统一 LF 和文件尾换行",
				};

				result.issues.push(ending);
				result.manual.push(ending);
			}

			if (fix && !result.manual.length && result.next !== source) {
				if (inspect(result.next, ext).issues.length || fs.readFileSync(file, "utf8") !== source) {
					throw new Error("复验未通过或源文件已变化");
				}

				fs.writeFileSync(file, result.next);
				continue;
			}

			for (const item of result.issues) {
				const line = source.slice(0, item.start).split("\n").length;
				console.log(file + ":" + line + " " + item.rule + " " + item.reason);
			}

			if (result.issues.length) {
				process.exitCode = Math.max(1, process.exitCode || 0);
			}
		} catch (error) {
			console.error(file + " " + error.message);
			process.exitCode = 2;
		}
	}
}

if (process.argv[1] && pathToFileURL(fs.realpathSync(process.argv[1])).href === import.meta.url) {
	main(process.argv.slice(2));
}
