/**
 * 隔离验证排版错误、只读检查与连续修复
 * 创建日期：2026-12-31
 * 修改日期：2026-12-31
 */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const root = path.resolve(process.argv[2] || "standards/coding/frontend");
const temp = fs.mkdtempSync(path.join(os.tmpdir(), "layout-"));
const run = (name, file, status) => {
	const result = spawnSync(process.execPath, [
		path.join(root, name + ".mjs"),

		file,
	], {
		encoding: "utf8",
		timeout: 15000,
	});

	assert.equal(result.status, status, result.stdout + result.stderr);

	return result.stdout;
};

try {
	const cases = {
		vue: "<template><section><span>名称</span><button type=\"button\">提交</button></section></template>\n",
		html: "<button type=\"button\">提交</button>\n",
		ts: 'import { A, B, C, D } from "lib";\nexport const choices = [{name:"可用",value:1},{name:"停用",value:0}] as const;\n',
		tsx: "const submit = <button type=\"button\">提交</button>;\n",
		css: ".first,.last{color:red;display:flex}.btn{margin:0}\n",
	};

	for (const [ext, input] of Object.entries(cases)) {
		const file = path.join(temp, "probe." + ext);
		fs.writeFileSync(file, input);
		assert.match(run("check", file, 1), /F\d\d/);
		assert.equal(fs.readFileSync(file, "utf8"), input);
		run("fix", file, 0);
		const fixed = fs.readFileSync(file, "utf8");
		assert.notEqual(fixed, input);
		run("check", file, 0);
		run("fix", file, 0);
		assert.equal(fs.readFileSync(file, "utf8"), fixed);

		if (ext === "ts") {
			assert.match(fixed, /A,\n\tB,/);
			assert.match(fixed, /},\n\n\t{/);
			assert.match(fixed, /as const;/);
		}

		if (ext === "vue") {
			assert.match(fixed, /<\/span>\n\n\t\t<button\n\t\t\ttype="button"\n\t\t>\n\t\t\t提交/);
		}
	}

	const mixed = path.join(temp, "mixed.vue");
	const fragments = [
		"<p>abc<span>def</span>ghi</p>",

		"<p>{{ price }}<strong><span>元</span></strong></p>",

		"<p><span>订</span><em>单</em></p>",

		"<p><mark>abc</mark><span>def</span></p>",

		"<p><PriceUnit>元</PriceUnit><abbr>起</abbr></p>",

		"<p><span>{{ first }}</span> <span>{{ last }}</span></p>",
	];

	for (const fragment of fragments) {
		const input = "<template>" + fragment + "</template>\n";
		fs.writeFileSync(mixed, input);
		assert.match(run("fix", mixed, 1), /F0[46].*空白/);
		assert.equal(fs.readFileSync(mixed, "utf8"), input);
	}

	const inlineHtml = path.join(temp, "inline.html");
	const title = "<p>已选<mark>两笔</mark>订单</p>\n";
	fs.writeFileSync(inlineHtml, title);
	assert.match(run("fix", inlineHtml, 1), /F04.*空白/);
	assert.equal(fs.readFileSync(inlineHtml, "utf8"), title);

	const leaks = {
		vue: "<template><p>{{ errorMsg }}</p></template>\n",
		tsx: "const bad = <div>{error.message}</div>;\n",
		js: "area.textContent = err.response.data.message;\n",
		ts: "toast.error(error?.message);\n",
	};

	for (const [ext, text] of Object.entries(leaks)) {
		const file = path.join(temp, "unsafe." + ext);
		fs.writeFileSync(file, text);
		assert.match(run("check", file, 1), /F18/);
		assert.match(run("fix", file, 1), /F18/);
		assert.equal(fs.readFileSync(file, "utf8"), text);
	}

	function rejectFeedback(ext, snippet, rule) {
		const file = path.join(temp, "feedback." + ext);
		const input = snippet + "\n";
		fs.writeFileSync(file, input);
		assert.match(run("check", file, 1), new RegExp(rule));
		assert.match(run("fix", file, 1), new RegExp(rule));
		assert.equal(fs.readFileSync(file, "utf8"), input);
	}

	rejectFeedback("js", 'const line = document.createElement("p");\nline.textContent = "登录失败，请重试";\npanel.appendChild(line);', "F19");
	rejectFeedback("js", "alert.textContent = mappedText;\noptions.before(alert);", "F19");
	rejectFeedback("html", "<div role=\"alert\">登录成功</div>", "F19");
	rejectFeedback("vue", "<template><ChAlert>{{ mappedText }}</ChAlert></template>", "F19");
	rejectFeedback("vue", "<template><p v-text=\"loginMessage\" /></template>", "F19");
	rejectFeedback("tsx", "const view = <ChAlert>{mappedText}</ChAlert>;", "F19");
	rejectFeedback("tsx", "const view = <p>{loginResult}</p>;", "F19");
	rejectFeedback("ts", 'toast.error("登录失败，请重试");\ntoast.error("登录失败，请重试");', "F20");
	rejectFeedback("js", 'toast.success("已保存");\nElMessage.success("已保存");', "F20");
	rejectFeedback("js", "ChUI.toast({message: mappedText});\nmessage.info(mappedText);", "F20");
	rejectFeedback("js", "toast({message: err.message});", "F18");
	rejectFeedback("js", "closeToast = toast({message: mappedText});\nChUI.toast.info(mappedText);", "F20");
	rejectFeedback("ts", "function finish() {\n\tconst close = toast.success(label);\n\treturn message.success(label);\n}", "F20");

	const notice = path.join(temp, "notice.ts");
	fs.writeFileSync(notice, 'toast.error("保存失败，请重试");\n');
	run("check", notice, 0);
	const valid = [
		'fieldHint.textContent = "请输入手机号";',

		'panel.textContent = "暂无可用的登录方式";',

		'toast.info("授权已取消");\ntoast.success("已保存");',

		'if (submitted) {\n\ttoast.info("已提交");\n} else {\n\ttoast.info("已提交");\n}',

		'function save() {\n\ttoast.success("已保存");\n}\n\nfunction retry() {\n\ttoast.success("已保存");\n}',
	];

	for (const snippet of valid) {
		fs.writeFileSync(notice, snippet + "\n");
		run("check", notice, 0);
	}

	const alias = path.join(temp, "alias");
	fs.symlinkSync(root, alias, "dir");

	const viaAlias = spawnSync(process.execPath, [
		path.join(alias, "check.mjs"),
	], {
		encoding: "utf8",
		timeout: 15000,
	});

	assert.equal(viaAlias.status, 2);
	const safe = path.join(temp, "text.html");
	const snippet = "<pre>  保持  \n  换行</pre>\n";
	fs.writeFileSync(safe, snippet);
	run("fix", safe, 0);
	assert.equal(fs.readFileSync(safe, "utf8"), snippet);
	fs.writeFileSync(safe, "<section><button>");
	run("fix", safe, 2);
	assert.equal(fs.readFileSync(safe, "utf8"), "<section><button>");
	console.log("五类前端反例、重复修复、保留空白、语法失败保护均通过");
} finally {
	fs.rmSync(temp, {
		recursive: true,
		force: true,
	});
}
