/**
 * 核对隔离样例的交互、异常恢复、定位和多视口布局
 * 创建日期：2026-12-14
 * 修改日期：2026-12-31
 */
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const { pathToFileURL } = require("node:url");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const dir = fs.mkdtempSync(path.join(process.argv[2], "preview-"));
const reader = path.join(dir, "view");
execFileSync(process.env.PYTHON || "python3", [
	"skills/charles-prd-new/scripts/shared/product/publish.py",

	"standards/product/example.md",

	"order-launch",

	"--out",

	reader,
]);

async function check(browser, width) {
	const p = await browser.newPage({
		viewport: {
			width,
			height: 880,
		},
		offline: true,
	});
	const errors = [];
	p.on("pageerror", (e) => errors.push(e.message));
	p.on("request", (r) => {
		if (!r.url().startsWith("file:")) errors.push(r.url());
	});
	p.setDefaultTimeout(3500);
	const click = (id) => p.click("#" + id);
	const text = (id) => p.textContent("#" + id);

	async function open(name, scene = "") {
		const file =
			name === "reader"
				? path.join(reader, "reader.html")
				: path.resolve("skills/charles-prototype/assets/shared/prototype", name + ".html");
		await p.goto(pathToFileURL(file).href + "?case=" + scene);
		await p.evaluate(() => document.fonts.ready);
		assert(
			await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
			name + " overflow " + width,
		);
		if (!scene) await p.screenshot({
			path: path.join(dir, name + width + ".png"),
		});
	}

	const focus = async (id) => assert.equal(await p.evaluate(() => document.activeElement.id), id);
	const isDocked = width >= 1200;

	async function setConsole(isOpen) {
		const now = (await p.getAttribute("#consoleToggle", "aria-expanded")) === "true";
		if (now !== isOpen) await click("consoleToggle");
	}

	async function pick() {
		await p.click('[data-id="0"]');
		await p.click('[data-id="1"]');
		assert.match(await text("sum"), /200\.00/);
		await click("cancelOrders");
		await focus("cancel");
	}

	await open("orders");
	assert(await p.isVisible("#console"));
	assert.equal(await p.getAttribute("#consoleToggle", "aria-expanded"), String(isDocked));

	if (width === 1360) {
		const cell = p.locator(".order-sub").first();
		const [before, after, clipped, align] = await cell.evaluate((node) => {
			const row = node.closest("tr");
			const height = row.offsetHeight;
			node.textContent = "12345678901234567890".repeat(30);
			checkOverflow();
			return [
				height,

				row.offsetHeight,

				node.scrollWidth > node.clientWidth,

				getComputedStyle(node.closest("td")).textAlign,
			];
		});
		assert.equal(before, after);
		assert.equal(clipped, true);
		assert.equal(align, "left");

		for (let count = 0; count < 2; count++) {
			await cell.hover();
			await p.waitForSelector("#orderTip");
			await p.mouse.move(1, 1);
			assert(await p.isHidden("#orderTip"));
		}

		await cell.focus();
		await p.waitForSelector("#orderTip");
		await p.keyboard.press("Enter");
		await p.waitForSelector("#orderDetail[open]");
		assert.equal(await p.textContent("#orderDetail p"), await cell.textContent());
		await p.keyboard.press("Escape");
		await cell.click();
		await p.waitForSelector("#orderDetail[open]");
		await p.keyboard.press("Escape");
		await open("orders");
	}

	if (width >= 1360) {
		assert.equal(await p.locator("#list tr").count(), 8);
		assert(
			await p
				.locator("#list tr")
				.last()
				.evaluate((row) => row.getBoundingClientRect().bottom <= innerHeight),
		);
		await p.click('[data-view="paid"]');
		assert.equal(await p.locator("#list tr").count(), 3);
		assert(await p.isDisabled("#all"));
		await p.click('[data-view="青禾纸品"]');
		assert.match(await text("title"), /青禾纸品/);
		await click("clear");
	}

	const start = await p
		.locator("#list tr")
		.first()
		.evaluate((row) => row.getBoundingClientRect().top + scrollY);
	await p.press('[data-id="0"]', "Space");
	await p.keyboard.press("Alt+p");
	assert.equal(await p.getAttribute("#consoleToggle", "aria-expanded"), String(!isDocked));
	assert.equal(await p.locator("#list :checked:focus").count(), 1);
	await p.keyboard.press("Alt+p");
	assert.equal(await p.locator("#list :checked:focus").count(), 1);
	assert.equal(
		await p
			.locator("#list tr")
			.first()
			.evaluate((row) => row.getBoundingClientRect().top + scrollY),
		start,
	);
	await click("next");
	assert.equal(await p.locator("#list :checked").count(), 0);
	await click("prev");
	await p.fill("#search", "no-match");
	assert.match(await text("list"), /清空筛选/);
	await click("clear");
	await setConsole(true);

	for (const [state, expected] of [
		[
			"loading",

			/正在加载/,
		],

		[
			"empty",

			/尚无采购单/,
		],

		[
			"error",

			/加载失败/,
		],
	]) {
		await p.click('[data-state="' + state + '"]');
		assert.match(await text("list"), expected);
		assert(await p.isDisabled("#cancelOrders"));
	}

	await setConsole(isDocked);
	await click("retry");
	await pick();
	await p.keyboard.press("Escape");
	await p.waitForSelector("#modal", {
		state: "hidden",
	});
	await focus("cancelOrders");
	assert.equal(await p.locator("#list :checked").count(), 2);
	await click("cancelOrders");
	await click("submit");
	await p.waitForSelector("#modal", {
		state: "hidden",
	});
	assert.match(await text("note"), /已作废 2/);
	await setConsole(true);
	await p.check("#role");
	assert(await p.isHidden("#bar"));
	await open("orders", "&review=0");
	assert.equal(await p.locator("#console").count(), 0);
	await open("orders", "bogus");
	assert.equal(await p.locator("#role").count(), 0);
	await open("orders", "failure");
	assert(await p.isVisible("#console"));
	await pick();
	await click("submit");
	await p.waitForFunction(() => document.querySelector("#submit").textContent.includes("重试"));
	await focus("submit");
	assert.match(await text("warning"), /重试/);
	assert.match(await text("rows"), /200\.00/);
	await click("cancel");
	assert.equal(await p.locator("#list :checked").count(), 2);
	await open("orders", "partial");
	await pick();
	await click("submit");
	await p.waitForFunction(() => document.querySelector("#submit").textContent.includes("重试"));
	await focus("submit");
	assert.match(await text("warning"), /重试/);
	assert.match(await text("rows"), /71\.70/);
	assert.doesNotMatch(await text("rows"), /128\.30/);
	await click("submit");
	await p.waitForSelector("#modal", {
		state: "hidden",
	});

	if (width === 390) {
		await open("orders", "timeout");
		await pick();
		await click("submit");
		await p.waitForSelector("#check", {
			timeout: 14000,
		});
		assert.match(await text("note"), /未知/);
		assert(await p.isDisabled('[data-id="0"]'));
		await click("check");
		assert.match(await text("note"), /已核对 2/);
	}

	await open("shop");

	for (const scene of [
		"price",

		"late",

		"sold",
	]) {
		await open("shop", scene);
		await click("B");

		if (scene === "sold") {
			await p.waitForFunction(() => document.querySelector("#stock").textContent.includes("售罄"));
			assert(await p.isDisabled("#buy"));
			await click("A");
		}

		if (scene === "late") {
			await p.waitForTimeout(850);
			assert.match(await text("price"), /299/);
		}

		await click("buy");
		await focus("edit");

		if (scene === "price") {
			assert.match(await text("delta"), /299.*319/);
			await click("edit");
			await focus("buy");
			await click("buy");
			assert.match(await text("total"), /319/);
		}

		await click("confirm");
		await focus("again");
		assert(await p.isVisible("#receipt"));
	}

	if (width === 360) await p.setViewportSize({
		width,
		height: 640,
	});
	await open("article");

	if (width === 360) {
		assert(
			await p
				.locator(".entry")
				.nth(2)
				.evaluate((node) => {
					const box = node.getBoundingClientRect();
					return node.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2));
				}),
		);
		await p.setViewportSize({
			width,
			height: 880,
		});
	}

	await p.click('[data-topic="远足"]');
	await click("open");
	await click("size");
	await click("back");
	await focus("open");
	assert(await p.isHidden("#extra"));
	await open("reader");
	assert(await p.isHidden("#empty"));
	assert.equal(await p.locator("#AC-002 a.scene").count(), 1);
	await p.fill("input", "AC-001");
	await p.press("input", "Enter");
	await p.waitForSelector("#AC-001:target:focus");
	await p.click("#AC-001 .tool");
	assert.match(await p.inputValue("#feedback textarea"), /order-launch.*reader.html#AC-001/s);
	const position = await p.locator("#close").boundingBox();
	const button = await p.locator("#copy").boundingBox();
	const panel = await p.locator("#feedback").boundingBox();

	async function checkNotice(expected) {
		const region = p.locator("#feedback .notice[role=status]");
		assert.equal(await region.count(), 1);
		assert.equal(await region.evaluate(el => getComputedStyle(el).position), "fixed");
		assert.equal(await p.getByText(expected.at(-1), {
			exact: true,
		}).count(), 1);
		assert.deepEqual(await p.evaluate(() => window.feedbackLog), expected);
		assert.deepEqual(await p.locator("#copy").boundingBox(), button);
		assert.deepEqual(await p.locator("#close").boundingBox(), position);
		assert.deepEqual(await p.locator("#feedback").boundingBox(), panel);
	}

	await p.evaluate(() => {
		window.feedbackLog = [];
		const target = document.querySelector("#feedback .notice");
		const observer = new MutationObserver(records => {
			for (const record of records) {
				for (const node of record.addedNodes) {
					if (node.textContent) window.feedbackLog.push(node.textContent);
				}
			}
		});
		observer.observe(target, {
			childList: true,
		});

		Object.defineProperty(navigator, "clipboard", {
			value: {
				writeText: async () => {
					throw new Error("RAW_PRIVATE_ERROR");
				},
			},
			configurable: true,
		});
	});
	await click("copy");
	assert.match(await p.textContent("#feedback .notice"), /手动复制/);
	assert.equal(await p.getByText("RAW_PRIVATE_ERROR").count(), 0);
	const failure = "无法自动复制，已选中文本，请手动复制";
	await checkNotice([
		failure,
	]);
	await p.evaluate(() => {
		navigator.clipboard.writeText = async () => {};
	});
	await click("copy");
	assert.match(await p.textContent("#feedback .notice"), /已复制定位/);
	const expected = [
		failure,

		"已复制定位",
	];
	await checkNotice(expected);
	await p.evaluate(() => {
		window.copyCount = 0;
		navigator.clipboard.writeText = () => new Promise(resolve => {
			window.copyCount++;
			window.finishCopy = resolve;
		});
		const copy = document.querySelector("#copy");
		copy.click();
		copy.click();
	});
	assert.equal(await p.evaluate(() => window.copyCount), 1);
	assert.equal(await p.getAttribute("#copy", "aria-busy"), "true");
	assert.deepEqual(await p.locator("#copy").boundingBox(), button);
	await p.keyboard.press("Escape");
	await p.waitForFunction(() => !document.querySelector("#copy").hasAttribute("aria-busy"));
	await p.click("#AC-001 .tool");
	await p.evaluate(() => window.finishCopy());
	assert.equal(await p.textContent("#feedback .notice"), "");
	assert.deepEqual(await p.evaluate(() => window.feedbackLog), expected);
	await p.keyboard.press("Escape");
	await p.click("#clear");
	const popup = p.waitForEvent("popup");
	await p.click("#Task-001 a.scene");
	const scenePage = await popup;
	await scenePage.waitForSelector("#list tr");
	assert.match(scenePage.url(), /prototype\/orders\.html\?case=partial$/);
	assert.equal(await scenePage.locator("#role").isChecked(), false);
	await scenePage.close();
	await p.fill("input", "200.00");
	await p.press("input", "Enter");
	await p.waitForSelector("#AC-001:target:focus");
	await focus("AC-001");
	await p.fill("input", "no-such-item");
	assert(await p.isVisible("#empty"));
	await p.press("input", "Escape");
	assert.equal(await p.locator("nav a:visible").count(), 5);
	assert.deepEqual(errors, []);
	await p.close();
	console.log(width, "OK");
}

(async () => {
	const browser = await chromium.launch({
		executablePath: process.env.CHROME_BIN,
	});

	try {
		console.log(dir, browser.version());
		for (const width of [
			1360,

			820,

			390,

			360,
		]) await check(browser, width);
	} finally {
		await browser.close();
		console.log("离线浏览器已关闭");
	}
})().catch((e) => {
	console.error(e);
	process.exitCode = 1;
});
