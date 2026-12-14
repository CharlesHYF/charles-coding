/**
 * 用无头 Chrome 打开 diagrams.net 在线查看器渲染 .drawio，按图的边界导出 PNG，并核对标签都已渲染
 * 创建日期：2026-12-01
 * 修改日期：2026-12-01
 */
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { deflateRawSync } from "node:zlib";

// 只支持 Chromium 内核浏览器（导出依赖 Chrome DevTools Protocol），按顺序取第一个存在的
const CHROME_CANDIDATES = [
	process.env.CHROME_PATH || "",
	"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
	"/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
	"/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
	"/Applications/Chromium.app/Contents/MacOS/Chromium",
	"/usr/bin/google-chrome",
	"/usr/bin/microsoft-edge",
	"/usr/bin/brave-browser",
	"/usr/bin/chromium",
	"/usr/bin/chromium-browser",
];
const VIEWER_BASE = "https://viewer.diagrams.net/?highlight=0000ff&nav=0&toolbar=0&border=60";
const EDITOR_BASE = "https://app.diagrams.net/?grid=0&pv=0&border=10&edit=_blank";
const RENDER_TIMEOUT_MS = 60000;
const DEVICE_SCALE = 2;

// draw.io 加载时会对解压结果做 decodeURIComponent，因此先百分号编码再压缩，中文标签才不会报 URI malformed
function compress(xml) {
	const encoded = encodeURIComponent(xml);

	return deflateRawSync(Buffer.from(encoded, "utf-8"), { level: 9 }).toString("base64");
}

/**
 * 把 .drawio 的 XML 编码进查看器链接，图内容只在 # 之后，不会发给服务器
 */
export function viewerUrl(xml) {
	return `${VIEWER_BASE}#R${encodeURIComponent(compress(xml))}`;
}

/**
 * 在线编辑链接：在 app.diagrams.net 中直接打开，可编辑后另存或导出
 */
export function editorUrl(xml) {
	const payload = JSON.stringify({ type: "xml", compressed: true, data: compress(xml) });

	return `${EDITOR_BASE}#create=${encodeURIComponent(payload)}`;
}

/**
 * 从 .drawio 中取出所有带文字的单元格标签，用于核对渲染结果
 */
export function expectedLabels(xml) {
	const labels = [];
	const pattern = /<mxCell\b[^>]*\bvalue="([^"]+)"/g;
	let match = pattern.exec(xml);

	while (match !== null) {
		// 先完整解码实体，再去掉 html 标签；"<=3" 这类文字不是标签，保留
		const decoded = match[1]
			.replace(/&#xa;|&#10;|&#xA;/g, " ")
			.replace(/&lt;/g, "<")
			.replace(/&gt;/g, ">")
			.replace(/&quot;/g, "\"")
			.replace(/&amp;/g, "&");
		const plain = decoded
			.replace(/<\/?[a-zA-Z][^>]*>/g, " ")
			.replace(/\s+/g, " ")
			.trim();

		if (plain) {
			labels.push(plain);
		}

		match = pattern.exec(xml);
	}

	return labels;
}

function findChrome() {
	for (const candidate of CHROME_CANDIDATES) {
		if (candidate && existsSync(candidate)) {
			return candidate;
		}
	}

	throw new Error("没有找到 Chromium 内核浏览器（Chrome、Edge、Brave、Chromium），可用 CHROME_PATH 指定可执行文件");
}

function sleep(ms) {
	return new Promise((resolve) => {
		setTimeout(resolve, ms);
	});
}

async function waitForPort(profileDir) {
	const portFile = join(profileDir, "DevToolsActivePort");

	// 冷启动的 Chrome 有时要十几秒才写出端口文件
	for (let attempt = 0; attempt < 300; attempt += 1) {
		if (existsSync(portFile)) {
			return readFileSync(portFile, "utf-8").split("\n")[0];
		}

		await sleep(100);
	}

	throw new Error("Chrome 调试端口未就绪");
}

/**
 * 最小的 CDP 客户端：发命令、等结果
 */
class DevTools {
	constructor(socket) {
		this.socket = socket;
		this.nextId = 1;
		this.pending = new Map();
		socket.addEventListener("message", (event) => {
			const message = JSON.parse(event.data);

			if (message.id && this.pending.has(message.id)) {
				const { resolve, reject } = this.pending.get(message.id);
				this.pending.delete(message.id);

				if (message.error) {
					reject(new Error(message.error.message));
				} else {
					resolve(message.result);
				}
			}
		});
	}

	send(method, params = {}) {
		const id = this.nextId;
		this.nextId += 1;

		return new Promise((resolve, reject) => {
			this.pending.set(id, { resolve, reject });
			this.socket.send(JSON.stringify({ id, method, params }));
		});
	}

	async evaluate(expression) {
		const result = await this.send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });

		return result.result.value;
	}
}

async function connect(port, url) {
	let target = null;

	// 端口文件写出后 HTTP 服务可能还没就绪，短暂重试
	for (let attempt = 0; attempt < 30 && target === null; attempt += 1) {
		try {
			const response = await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(url)}`, { method: "PUT" });
			target = await response.json();
		} catch (error) {
			await sleep(200);
		}
	}

	if (target === null) {
		throw new Error("无法连接 Chrome 调试端口");
	}

	const socket = new WebSocket(target.webSocketDebuggerUrl);

	await new Promise((resolve, reject) => {
		socket.addEventListener("open", resolve);
		socket.addEventListener("error", reject);
	});

	return new DevTools(socket);
}

/**
 * 等查看器渲染出图，返回图的边界与页面中出现的全部文字
 */
async function waitForDiagram(devtools) {
	const deadline = Date.now() + RENDER_TIMEOUT_MS;
	// 页面里还有图标类的小 svg，取面积最大的那个作为图
	const probe = `(() => {
		let best = null;
		let bestArea = 0;
		for (const svg of document.querySelectorAll("svg")) {
			const rect = svg.getBoundingClientRect();
			const area = rect.width * rect.height;
			if (area > bestArea) { best = svg; bestArea = area; }
		}
		if (!best || bestArea < 40000 || best.querySelectorAll("g").length < 3) { return null; }
		// 图的边界取全部可见图元的并集，背景层与网格这类超大元素不计入
		let left = Infinity;
		let top = Infinity;
		let right = -Infinity;
		let bottom = -Infinity;
		for (const node of best.querySelectorAll("rect, path, ellipse, polygon, polyline, text, foreignObject div, image")) {
			const box = node.getBoundingClientRect();
			if (box.width <= 0 && box.height <= 0) { continue; }
			if (box.width > 6000 || box.height > 6000) { continue; }
			left = Math.min(left, box.left);
			top = Math.min(top, box.top);
			right = Math.max(right, box.right);
			bottom = Math.max(bottom, box.bottom);
		}
		if (!Number.isFinite(left)) { return null; }
		const pad = 24;
		return { x: left + window.scrollX - pad, y: top + window.scrollY - pad, width: right - left + pad * 2, height: bottom - top + pad * 2, text: best.textContent + " " + document.body.innerText };
	})()`;

	while (Date.now() < deadline) {
		const found = await devtools.evaluate(probe);

		if (found) {
			await sleep(800);

			return devtools.evaluate(probe);
		}

		await sleep(300);
	}

	throw new Error("查看器在超时时间内没有渲染出图，检查网络或 .drawio 内容");
}

/**
 * 导出主流程：渲染、核对标签、截取图区域为 PNG
 */
export async function exportPng(inputPath, outputPath) {
	const xml = readFileSync(inputPath, "utf-8");
	const profileDir = mkdtempSync(join(tmpdir(), "charles-graph-"));
	const chrome = spawn(findChrome(), [
		"--headless=new",
		"--disable-gpu",
		"--hide-scrollbars",
		"--remote-debugging-port=0",
		`--user-data-dir=${profileDir}`,
		"--window-size=2400,1800",
		"about:blank",
	], { stdio: "ignore" });

	try {
		const port = await waitForPort(profileDir);
		const devtools = await connect(port, "about:blank");
		await devtools.send("Emulation.setDeviceMetricsOverride", { width: 2400, height: 1800, deviceScaleFactor: DEVICE_SCALE, mobile: false });
		await devtools.send("Page.enable");
		await devtools.send("Page.navigate", { url: viewerUrl(xml) });
		const diagram = await waitForDiagram(devtools);
		const rendered = diagram.text.replace(/\s+/g, " ");
		const missing = [];

		for (const label of expectedLabels(xml)) {
			if (!rendered.includes(label)) {
				missing.push(label);
			}
		}

		const shot = await devtools.send("Page.captureScreenshot", {
			format: "png",
			captureBeyondViewport: true,
			clip: { x: diagram.x, y: diagram.y, width: diagram.width, height: diagram.height, scale: 1 },
		});
		writeFileSync(outputPath, Buffer.from(shot.data, "base64"));

		return { width: Math.round(diagram.width * DEVICE_SCALE), height: Math.round(diagram.height * DEVICE_SCALE), missing };
	} finally {
		chrome.kill("SIGTERM");
		await sleep(300);
		rmSync(profileDir, { recursive: true, force: true });
	}
}

if (import.meta.url === `file://${process.argv[1]}`) {
	const [inputPath, outputPath] = process.argv.slice(2);

	if (inputPath === "--url" && outputPath) {
		const xml = readFileSync(outputPath, "utf-8");
		process.stdout.write(`在线编辑：${editorUrl(xml)}\n在线查看：${viewerUrl(xml)}\n`);
		process.exit(0);
	}

	if (!inputPath || !outputPath) {
		process.stderr.write("用法: node export_png.mjs <输入.drawio> <输出.png>\n      node export_png.mjs --url <输入.drawio>\n");
		process.exit(2);
	}

	try {
		const result = await exportPng(inputPath, outputPath);
		process.stdout.write(`[OK] 已导出 ${outputPath}（${result.width}x${result.height}）\n`);

		if (result.missing.length > 0) {
			process.stdout.write(`[NG] 以下标签未在渲染结果中出现：${result.missing.join("、")}\n`);
			process.exit(1);
		}
	} catch (error) {
		process.stderr.write(`[NG] 导出失败：${error.message}\n`);
		process.exit(1);
	}
}
