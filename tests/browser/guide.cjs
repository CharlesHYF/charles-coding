/**
 * 在离线桌面与触屏环境检查使用手册，按需生成同源 A4 PDF
 * 创建日期：2026-12-31
 * 修改日期：2026-12-31
 */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const { chromium } = require("playwright-core");

const source = path.resolve("docs/guide/index.html");
const output = path.resolve("output/pdf/charles-coding-guide.pdf");
const names = JSON.parse(fs.readFileSync("packaging/skills.json", "utf8"))
	.entries.map((item) => item.name)
	.sort();

async function check(browser, width) {
	const mobile = width < 600;
	const p = await browser.newPage({
		viewport: {
			width,
			height: mobile ? 740 : 900,
		},
		isMobile: mobile,
		hasTouch: mobile,
		deviceScaleFactor: mobile ? 2 : 1,
		reducedMotion: mobile ? "reduce" : "no-preference",
		offline: true,
	});
	const errors = [];
	p.setDefaultTimeout(4600);
	p.on("pageerror", (e) => errors.push(e.message));
	p.on("request", (request) => {
		if (!request.url().startsWith("file:")) errors.push(request.url());
	});
	await p.goto(pathToFileURL(source).href);
	await p.evaluate(() => document.fonts.ready);
	const interact = (selector) => (mobile ? p.tap(selector) : p.click(selector));
	const visible = (selector) => p.locator(selector).waitFor({
		state: "visible",
	});
	const checkWidth = async () =>
		assert(
			await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
			"水平溢出 " + width + " " + p.url(),
		);
	await checkWidth();
	assert.equal(await p.locator(".page:visible").count(), 1);
	assert.equal(await p.locator(".page").count(), 8);
	assert.equal(await p.locator("#pdf").evaluate((a) => a.href), pathToFileURL(output).href);
	assert.deepEqual((await p.locator(".catalog dt").allTextContents()).map((t) => t.trim()).sort(), names);

	if (mobile) {
		assert(await p.locator("#nav").evaluate((el) => el.scrollWidth <= el.clientWidth + 1));
		assert.equal(
			await p
				.locator(".copy")
				.first()
				.evaluate((el) => getComputedStyle(el).transitionDuration),
			"0s",
		);
	}

	for (const [index, role] of [
		"charles-mode",

		"charles-ui-ux",

		"charles-debug",

		"charles-mode",
	].entries()) {
		const button = '[data-scenario="' + index + '"]';
		await interact(button);
		assert.equal(await p.getAttribute(button, "aria-pressed"), "true");
		assert.equal(await p.textContent("#role"), role);
		assert((await p.textContent("#prompt")).includes(role));
		assert(
			await p.locator(button).evaluate((el) => {
				const [icon, label] = el.children;
				const mid = (node) => {
					const r = node.getBoundingClientRect();
					return r.top + r.height / 2;
				};
				return Math.abs(mid(icon) - mid(label)) <= 0.5;
			}),
		);
		await checkWidth();
	}

	await p.evaluate(() => {
		Object.defineProperty(navigator, "clipboard", {
			value: {
				writeText: () =>
					new Promise((resolve) => {
						window.finish = resolve;
					}),
			},
			configurable: true,
		});
	});
	const copy = "#quick .copy";
	const button = p.locator(copy);
	const location = await button.boundingBox();

	if (mobile) {
		await interact(copy);
		assert.equal(await button.evaluate((node) => getComputedStyle(node).transform), "none");
	} else {
		await p.mouse.move(location.x + location.width / 2, location.y + location.height / 2);
		await p.mouse.down();
		await p.waitForFunction((selector) => {
			const control = document.querySelector(selector);

			return control.matches(":active") && control.getBoundingClientRect().width < control.offsetWidth;
		}, copy);
		assert.equal(await p.textContent("#toast"), "");
		await p.mouse.up();
	}

	assert.equal(await p.textContent("#toast"), "");
	await p.evaluate(() => window.finish());
	await p.waitForFunction(() => document.querySelector("#toast").textContent.includes("已复制"));
	await p.waitForFunction((selector) => {
		const control = document.querySelector(selector);

		return !control.matches(":active") && getComputedStyle(control).transform === "none";
	}, copy);
	assert.deepEqual(await button.boundingBox(), location);
	await p.evaluate(() => {
		navigator.clipboard.writeText = async () => {
			throw new Error("RAW_PRIVATE_ERROR");
		};
	});
	await interact(copy);
	assert.match(await p.textContent("#toast"), /手动复制/);
	assert.equal(await p.getByText("RAW_PRIVATE_ERROR").count(), 0);
	assert(
		await p.evaluate(
			() => window.getSelection().toString().trim() === document.querySelector("#prompt").textContent.trim(),
		),
	);
	await interact('[data-scenario="0"]');
	await interact("#exampleLink");
	await visible("#requirements");
	await interact('[data-choice="local"]');
	await visible("#local");
	assert.match(await p.innerText("#branch"), /重登/);
	await interact('[data-choice="everyone"]');
	assert.match(await p.innerText("#branch"), /撤回/);
	await interact('[data-choice="account"]');
	assert.match(await p.innerText("#branch"), /查询/);
	await interact("#find");
	await visible("#lookup");
	await p.fill("#search", "no-such-topic");
	await visible("#nothing");
	await p.fill("#search", "Toast");
	await p.press("#search", "Enter");
	await visible("#experience");
	await visible(".search-target");
	assert.match(await p.textContent(".search-target"), /Toast/i);
	await interact("#tour");
	await visible("#walk");
	await interact("#forward");
	await interact("#back");
	await interact("#skip");
	assert.equal(await p.evaluate(() => document.activeElement.id), "tour");
	await interact("#tour");
	await p.keyboard.press("Escape");
	assert(await p.isHidden("#walk"));
	await interact("#tour");
	for (let i = 0; i < 3; i++) await interact("#forward");
	assert(await p.isHidden("#walk"));
	assert.match(await p.textContent("#count"), /0/);
	await interact("#pay");
	assert.match(await p.textContent("#result"), /待确认/);
	await interact("#pay");
	assert(await p.isDisabled("#pay"));
	assert.match(await p.textContent("#count"), /1/);
	assert.match(await p.textContent("#result"), /已付款/);
	await interact("#reset");
	assert.match(await p.textContent("#count"), /0/);
	await p.keyboard.press("Control+k");
	await p.fill("#search", "charles-refactor");
	await p.press("#search", "Enter");
	await visible("#index");
	assert.match(await p.textContent(".search-target"), /charles-refactor/);

	for (const name of await p.locator(".page").evaluateAll((els) => els.map((el) => el.id))) {
		await p.evaluate((id) => {
			location.hash = id;
		}, name);
		await visible("#" + name);
		await checkWidth();
	}

	if (width === 1360) {
		await p.setViewportSize({
			width: 794,
			height: 1123,
		});
		await p.emulateMedia({
			media: "print",
		});
		const sections = await p.locator(".page").evaluateAll((pages) =>
			pages.map((section) => {
				const end = section.querySelector("footer");
				return [
				section.id,

				section.offsetHeight,

				end.getBoundingClientRect().top - end.previousElementSibling.getBoundingClientRect().bottom,
			];
			}),
		);

		for (const [id, height, space] of sections) {
			assert(
				height > 1100 && height <= 1123 && space >= 6,
				id + " 印刷分页或页脚冲突 " + height + "/" + space,
			);
		}

		assert.equal(await p.locator("#branch dl:visible").count(), 1);
		assert.equal(await p.locator(".answers>div:visible").count(), 3);

		if (process.argv.includes("--pdf")) {
			await p.reload();
			const pdf = await p.pdf({
				preferCSSPageSize: true,
				printBackground: true,
				outline: true,
				tagged: true,
			});
			assert.equal((pdf.toString("latin1").match(/\/Type\s*\/Page\b/g) || []).length, 8);
			fs.mkdirSync(path.dirname(output), {
				recursive: true,
			});
			fs.writeFileSync(output, pdf);
		}

		assert(fs.readFileSync(output).subarray(0, 5).equals(Buffer.from("%PDF-")));
	}

	assert.deepEqual(errors, []);
	await p.close();
	console.log("Guide", width, "OK");
}

(async () => {
	const browser = await chromium.launch({
		executablePath: process.env.CHROME_BIN,
	});

	try {
		for (const width of [
			1360,

			820,

			390,

			360,
		]) await check(browser, width);
	} finally {
		await browser.close();
	}
})().catch((error) => {
	console.error(error);
	process.exitCode = 1;
});
