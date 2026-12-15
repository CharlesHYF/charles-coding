// 用本地 Chrome 渲染 Mermaid 流程图并按实际几何检查版式
// 创建日期：2026-12-15
// 修改日期：2026-12-15
'use strict';

const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { pathToFileURL } = require('node:url');

const JOG_MIN = 12;
const ARROW_GAP = 10;
const VERTEX_GAP = 10;
const LABEL_INSET = 1;
const LABEL_GAP = 8;
const NODE_INSET = 2;
const RENDER_BUDGET = 15000;
const CHROME_TIMEOUT = 60000;
const SCALE = 2;
const CHROME_PATHS = [
	'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
	'/Applications/Chromium.app/Contents/MacOS/Chromium',
	'/usr/bin/google-chrome',
	'/usr/bin/google-chrome-stable',
	'/usr/bin/chromium',
	'/usr/bin/chromium-browser',
	'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
];
const MERMAID_FILE = path.join('node_modules', 'mermaid', 'dist', 'mermaid.min.js');

/**
 * 解析命令行参数。
 * @param {string[]} args 去掉 node 与脚本路径后的参数
 * @returns {{file: string, mermaid: string, chrome: string, out: string}} 参数对象
 */
function parseArgs(args) {
	const options = { file: '', mermaid: '', chrome: '', out: '' };
	for (let index = 0; index < args.length; index += 1) {
		const name = args[index];
		if (name === '--mermaid' || name === '--chrome' || name === '--out') {
			options[name.slice(2)] = args[index + 1] || '';
			index += 1;
		} else if (!options.file) {
			options.file = name;
		} else {
			throw new Error(`无法识别的参数 ${name}`);
		}
	}
	if (!options.file) {
		throw new Error('用法：node layout.cjs <图.mmd 或 文档.md> [--mermaid mermaid.min.js] [--chrome 浏览器] [--out 目录]');
	}
	return options;
}

/**
 * 读取待检查的图。Markdown 取全部 mermaid 围栏，其他文件整份当作一张图。
 * @param {string} file 源文件路径
 * @returns {{line: number, code: string}[]} 图源码与起始行号
 */
function readDiagrams(file) {
	const text = fs.readFileSync(file, 'utf8');
	if (!file.toLowerCase().endsWith('.md')) {
		return [{ line: 1, code: text }];
	}
	const diagrams = [];
	const lines = text.split(/\r?\n/);
	let fence = '';
	let language = '';
	let start = 0;
	let body = [];
	for (let index = 0; index < lines.length; index += 1) {
		const line = lines[index];
		if (fence) {
			const closing = new RegExp(`^ {0,3}${fence[0] === '`' ? '`' : '~'}{${fence.length},} *$`);
			if (closing.test(line)) {
				if (language === 'mermaid') {
					diagrams.push({ line: start, code: body.join('\n') });
				}
				fence = '';
			} else {
				body.push(line);
			}
			continue;
		}
		const opening = /^ {0,3}(`{3,}|~{3,})(.*)$/.exec(line);
		if (opening) {
			fence = opening[1];
			language = opening[2].trim();
			start = index + 1;
			body = [];
		}
	}
	return diagrams;
}

/**
 * 按参数、环境变量和常见位置查找 Mermaid 与 Chrome。
 * @param {{file: string, mermaid: string, chrome: string}} options 命令行参数
 * @returns {{mermaid: string, chrome: string, missing: string[]}} 找到的路径与缺失项
 */
function locateTools(options) {
	const mermaidCandidates = [options.mermaid, process.env.MERMAID_JS || ''];
	const roots = [process.cwd(), path.dirname(path.resolve(options.file))];
	for (const root of roots) {
		let current = root;
		while (true) {
			mermaidCandidates.push(path.join(current, MERMAID_FILE));
			const parent = path.dirname(current);
			if (parent === current) {
				break;
			}
			current = parent;
		}
	}
	const chromeCandidates = [options.chrome, process.env.CHROME_BIN || '', ...CHROME_PATHS];
	const found = { mermaid: '', chrome: '', missing: [] };
	for (const candidate of mermaidCandidates) {
		if (candidate && fs.existsSync(candidate)) {
			found.mermaid = path.resolve(candidate);
			break;
		}
	}
	for (const candidate of chromeCandidates) {
		if (candidate && fs.existsSync(candidate)) {
			found.chrome = candidate;
			break;
		}
	}
	if (!found.mermaid) {
		found.missing.push('mermaid.min.js：用 --mermaid 或 MERMAID_JS 指定，或在项目 node_modules 安装 mermaid');
	}
	if (!found.chrome) {
		found.missing.push('Chrome：用 --chrome 或 CHROME_BIN 指定');
	}
	return found;
}

/**
 * 在浏览器内渲染并采集节点、边、标签和子图的屏幕坐标，结果写入 #result。
 * 该函数被序列化后注入页面执行，不能引用外部变量。
 * @param {string} source Mermaid 源码
 * @returns {Promise<void>} 完成后结果写入页面
 */
async function measureInPage(source) {
	const output = document.getElementById('result');
	const toBox = (element) => {
		const rect = element.getBoundingClientRect();
		return { x: rect.left, y: rect.top, w: rect.width, h: rect.height };
	};
	try {
		mermaid.initialize({ startOnLoad: false });
		const rendered = await mermaid.render('graph-svg', source);
		document.getElementById('graph').innerHTML = rendered.svg;
	} catch (error) {
		output.textContent = JSON.stringify({ error: String(error && error.message ? error.message : error) });
		return;
	}
	await document.fonts.ready;
	const svg = document.querySelector('#graph svg');
	const step = 4;
	const data = { size: toBox(svg), nodes: [], edges: [], labels: [], clusters: [] };
	for (const element of svg.querySelectorAll('g.node')) {
		const match = /flowchart-(.+)-\d+$/.exec(element.id);
		const shape = element.querySelector('.label-container') || element;
		const paragraph = element.querySelector('.nodeLabel p') || element.querySelector('.nodeLabel');
		let lines = 0;
		let breaks = 0;
		if (paragraph) {
			const range = document.createRange();
			range.selectNodeContents(paragraph);
			const tops = new Set();
			for (const rect of range.getClientRects()) {
				if (rect.width > 0) {
					tops.add(Math.round(rect.top));
				}
			}
			lines = tops.size;
			breaks = paragraph.querySelectorAll('br').length;
		}
		data.nodes.push({
			id: match ? match[1] : element.id,
			diamond: shape.tagName === 'polygon' && shape.points.numberOfItems === 4,
			box: toBox(shape),
			lines,
			breaks,
			text: element.textContent.trim(),
		});
	}
	for (const element of svg.querySelectorAll('path.flowchart-link')) {
		const matrix = element.getScreenCTM();
		const toScreen = (point) => ({
			x: matrix.a * point.x + matrix.c * point.y + matrix.e,
			y: matrix.b * point.x + matrix.d * point.y + matrix.f,
		});
		const route = [];
		const encoded = element.getAttribute('data-points');
		if (encoded) {
			for (const point of JSON.parse(atob(encoded))) {
				route.push(toScreen(point));
			}
		}
		const samples = [];
		const total = element.getTotalLength();
		for (let distance = 0; distance < total; distance += step) {
			samples.push(toScreen(element.getPointAtLength(distance)));
		}
		samples.push(toScreen(element.getPointAtLength(total)));
		data.edges.push({ id: element.getAttribute('data-id') || element.id, route, samples });
	}
	for (const element of svg.querySelectorAll('g.edgeLabel g.label[data-id]')) {
		const box = toBox(element);
		if (box.w > 0 && box.h > 0) {
			data.labels.push({ id: element.getAttribute('data-id'), box, text: element.textContent.trim() });
		}
	}
	for (const element of svg.querySelectorAll('g.cluster')) {
		const rect = element.querySelector('rect');
		if (rect) {
			data.clusters.push({ id: element.id.replace(/^graph-svg-/, ''), box: toBox(rect) });
		}
	}
	output.textContent = JSON.stringify(data);
}

/**
 * 生成渲染页面。页面只加载本地 Mermaid，不访问网络。
 * @param {string} mermaidPath mermaid.min.js 路径
 * @param {string} source Mermaid 源码
 * @returns {string} HTML 文本
 */
function buildPage(mermaidPath, source) {
	const payload = JSON.stringify(source).replace(/</g, '\\u003c');
	return `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>body{margin:0;background:#fff}#result{display:none}</style>
<script src="${pathToFileURL(mermaidPath).href}"></script>
</head>
<body>
<div id="graph"></div>
<pre id="result"></pre>
<script>
${measureInPage.toString()}
measureInPage(${payload});
</script>
</body>
</html>
`;
}

/**
 * 调用无界面 Chrome，返回标准输出。
 * @param {string} chrome 浏览器路径
 * @param {string} profile 临时用户目录
 * @param {string[]} extra 附加参数
 * @param {string} url 页面地址
 * @returns {string} 标准输出
 */
function runChrome(chrome, profile, extra, url) {
	const args = [
		'--headless=new',
		'--disable-gpu',
		'--no-first-run',
		'--no-default-browser-check',
		'--allow-file-access-from-files',
		`--user-data-dir=${profile}`,
		`--virtual-time-budget=${RENDER_BUDGET}`,
		...extra,
		url,
	];
	return execFileSync(chrome, args, {
		encoding: 'utf8',
		timeout: CHROME_TIMEOUT,
		stdio: ['ignore', 'pipe', 'ignore'],
	});
}

/**
 * 渲染一张图，返回几何数据并导出同尺寸 PNG。
 * @param {{mermaid: string, chrome: string}} tools 工具路径
 * @param {string} source Mermaid 源码
 * @param {string} png PNG 输出路径
 * @returns {object} 页面采集的几何数据
 */
function renderDiagram(tools, source, png) {
	const work = fs.mkdtempSync(path.join(os.tmpdir(), 'charles-graph-render-'));
	try {
		const page = path.join(work, 'page.html');
		fs.writeFileSync(page, buildPage(tools.mermaid, source));
		const url = pathToFileURL(page).href;
		const dom = runChrome(tools.chrome, path.join(work, 'profile'), ['--dump-dom'], url);
		const match = /<pre id="result">([\s\S]*?)<\/pre>/.exec(dom);
		if (!match || !match[1]) {
			return { error: '渲染超时或页面没有输出结果' };
		}
		const data = JSON.parse(decodeEntities(match[1]));
		if (!data.error) {
			const width = Math.ceil(data.size.x + data.size.w);
			const height = Math.ceil(data.size.y + data.size.h);
			runChrome(
				tools.chrome,
				path.join(work, 'profile'),
				[
					`--screenshot=${png}`,
					`--window-size=${width},${height}`,
					`--force-device-scale-factor=${SCALE}`,
					'--hide-scrollbars',
				],
				url,
			);
		}
		return data;
	} finally {
		fs.rmSync(work, { recursive: true, force: true });
	}
}

/**
 * 还原 dump-dom 输出中的 HTML 实体。
 * @param {string} text 含实体的文本
 * @returns {string} 原始文本
 */
function decodeEntities(text) {
	return text
		.replace(/&quot;/g, '"')
		.replace(/&#39;/g, "'")
		.replace(/&lt;/g, '<')
		.replace(/&gt;/g, '>')
		.replace(/&amp;/g, '&');
}

/**
 * 去掉重合点并合并共线点，得到只含转折的折线。
 * @param {{x: number, y: number}[]} points 原始点列
 * @returns {{x: number, y: number}[]} 简化后的点列
 */
function simplify(points) {
	const result = [];
	for (const point of points) {
		const last = result[result.length - 1];
		if (last && Math.hypot(point.x - last.x, point.y - last.y) < 0.5) {
			continue;
		}
		if (result.length >= 2) {
			const before = result[result.length - 2];
			const cross = (last.x - before.x) * (point.y - last.y) - (last.y - before.y) * (point.x - last.x);
			const dot = (last.x - before.x) * (point.x - last.x) + (last.y - before.y) * (point.y - last.y);
			if (Math.abs(cross) < 0.5 && dot >= 0) {
				result[result.length - 1] = point;
				continue;
			}
		}
		result.push(point);
	}
	return result;
}

/**
 * 判断线段是否与矩形相交，矩形先向内收缩。
 * @param {{x: number, y: number}} start 线段起点
 * @param {{x: number, y: number}} end 线段终点
 * @param {{x: number, y: number, w: number, h: number}} box 矩形
 * @param {number} inset 收缩像素
 * @returns {boolean} 是否相交
 */
function segmentHitsBox(start, end, box, inset) {
	const left = box.x + inset;
	const right = box.x + box.w - inset;
	const top = box.y + inset;
	const bottom = box.y + box.h - inset;
	if (left >= right || top >= bottom) {
		return false;
	}
	let low = 0;
	let high = 1;
	const dx = end.x - start.x;
	const dy = end.y - start.y;
	const limits = [
		[-dx, start.x - left],
		[dx, right - start.x],
		[-dy, start.y - top],
		[dy, bottom - start.y],
	];
	for (const [direction, distance] of limits) {
		if (direction === 0) {
			if (distance < 0) {
				return false;
			}
			continue;
		}
		const ratio = distance / direction;
		if (direction < 0) {
			low = Math.max(low, ratio);
		} else {
			high = Math.min(high, ratio);
		}
		if (low > high) {
			return false;
		}
	}
	return true;
}

/**
 * 计算点到矩形的距离，点在矩形内时为 0。
 * @param {{x: number, y: number}} point 点
 * @param {{x: number, y: number, w: number, h: number}} box 矩形
 * @returns {number} 距离
 */
function distanceToBox(point, box) {
	const dx = Math.max(box.x - point.x, 0, point.x - (box.x + box.w));
	const dy = Math.max(box.y - point.y, 0, point.y - (box.y + box.h));
	return Math.hypot(dx, dy);
}

/**
 * 判断点是否在矩形内。
 * @param {{x: number, y: number}} point 点
 * @param {{x: number, y: number, w: number, h: number}} box 矩形
 * @returns {boolean} 是否在内
 */
function insideBox(point, box) {
	return point.x > box.x && point.x < box.x + box.w && point.y > box.y && point.y < box.y + box.h;
}

/**
 * 取矩形中心。
 * @param {{x: number, y: number, w: number, h: number}} box 矩形
 * @returns {{x: number, y: number}} 中心点
 */
function center(box) {
	return { x: box.x + box.w / 2, y: box.y + box.h / 2 };
}

/**
 * 从 Mermaid 边标识 L_起点_终点_序号 中拆出起点和终点。
 * @param {string} id 边标识
 * @param {Set<string>} nodeIds 已知节点标识
 * @returns {{from: string, to: string}} 起点和终点，无法拆分时为空串
 */
function splitEdgeId(id, nodeIds) {
	const body = id.replace(/^L_/, '').replace(/_\d+$/, '');
	const parts = body.split('_');
	for (let index = 1; index < parts.length; index += 1) {
		const from = parts.slice(0, index).join('_');
		const to = parts.slice(index).join('_');
		if (nodeIds.has(from) && nodeIds.has(to)) {
			return { from, to };
		}
	}
	return { from: '', to: '' };
}

/**
 * 读取流程图方向，缺省按 TB 处理。
 * @param {string} source Mermaid 源码
 * @returns {string} TB、BT、LR 或 RL
 */
function readDirection(source) {
	const match = /^\s*(?:flowchart|graph)\s+(TB|TD|BT|LR|RL)\b/m.exec(source);
	if (!match) {
		return 'TB';
	}
	return match[1] === 'TD' ? 'TB' : match[1];
}

/**
 * 判断一条边是否逆着图的方向走。
 * @param {string} direction 图方向
 * @param {{x: number, y: number}} from 起点中心
 * @param {{x: number, y: number}} to 终点中心
 * @returns {boolean} 是否为回边
 */
function isBackEdge(direction, from, to) {
	if (direction === 'TB') {
		return to.y < from.y - 1;
	}
	if (direction === 'BT') {
		return to.y > from.y + 1;
	}
	if (direction === 'LR') {
		return to.x < from.x - 1;
	}
	return to.x > from.x + 1;
}

/**
 * 按几何数据检查一张图的版式。
 * @param {object} data 页面采集的几何数据
 * @param {string} source Mermaid 源码
 * @returns {object[]} 问题列表，level 为失败或警告
 */
function inspect(data, source) {
	const problems = [];
	const nodes = new Map();
	for (const node of data.nodes) {
		nodes.set(node.id, node);
	}
	const nodeIds = new Set(nodes.keys());
	const labels = new Map();
	for (const label of data.labels) {
		labels.set(label.id, label);
	}
	const direction = readDirection(source);
	const edges = [];
	for (const edge of data.edges) {
		const ends = splitEdgeId(edge.id, nodeIds);
		const label = labels.get(edge.id);
		edges.push({
			id: edge.id,
			from: ends.from,
			to: ends.to,
			label: label ? label.text : '',
			route: simplify(edge.route),
			points: simplify(edge.samples),
		});
	}
	/**
	 * 记录一个问题。
	 * @param {string} level 失败或警告
	 * @param {string} check 检查项
	 * @param {object|null} edge 相关的边
	 * @param {string} detail 说明
	 * @returns {void}
	 */
	const report = (level, check, edge, detail) => {
		const problem = { level, check, detail };
		if (edge) {
			problem.edge = { from: edge.from, to: edge.to, label: edge.label };
		}
		problems.push(problem);
	};
	for (const edge of edges) {
		const route = edge.route;
		for (let index = 1; index + 2 < route.length; index += 1) {
			const length = Math.hypot(route[index + 1].x - route[index].x, route[index + 1].y - route[index].y);
			if (length < JOG_MIN) {
				report('失败', '折弯', edge, `两次转向之间只有 ${length.toFixed(1)} 像素`);
				break;
			}
		}
		const points = edge.points;
		let crossed = '';
		for (let index = 0; index + 1 < points.length && !crossed; index += 1) {
			for (const node of data.nodes) {
				if (node.id === edge.from || node.id === edge.to) {
					continue;
				}
				if (segmentHitsBox(points[index], points[index + 1], node.box, NODE_INSET)) {
					crossed = node.id;
					break;
				}
			}
		}
		if (crossed) {
			report('失败', '穿节点', edge, `连线经过节点 ${crossed}`);
		}
		const target = nodes.get(edge.to);
		const tip = points[points.length - 1];
		if (target && tip) {
			if (target.diamond) {
				const middle = center(target.box);
				const vertices = [
					{ x: middle.x, y: target.box.y },
					{ x: target.box.x + target.box.w, y: middle.y },
					{ x: middle.x, y: target.box.y + target.box.h },
					{ x: target.box.x, y: middle.y },
				];
				let nearest = Infinity;
				for (const vertex of vertices) {
					nearest = Math.min(nearest, Math.hypot(tip.x - vertex.x, tip.y - vertex.y));
				}
				if (nearest > VERTEX_GAP) {
					report('失败', '箭头', edge, `箭头落在菱形侧边，离最近顶点 ${nearest.toFixed(1)} 像素`);
				}
			} else if (distanceToBox(tip, target.box) > ARROW_GAP) {
				report('失败', '箭头', edge, `箭头离目标节点边框 ${distanceToBox(tip, target.box).toFixed(1)} 像素`);
			}
		}
		const source = nodes.get(edge.from);
		if (source && target) {
			const back = isBackEdge(direction, center(source.box), center(target.box));
			for (const cluster of data.clusters) {
				const fromInside = insideBox(center(source.box), cluster.box);
				const toInside = insideBox(center(target.box), cluster.box);
				let changes = 0;
				let previous = points.length ? insideBox(points[0], cluster.box) : false;
				for (const point of points) {
					const now = insideBox(point, cluster.box);
					if (now !== previous) {
						changes += 1;
						previous = now;
					}
				}
				if ((back && fromInside !== toInside) || (fromInside && toInside && changes >= 2)) {
					report('失败', '出界回连', edge, `连线绕出子图 ${cluster.id}`);
					break;
				}
			}
		}
	}
	for (const edge of edges) {
		const label = labels.get(edge.id);
		if (!label) {
			continue;
		}
		let attached = false;
		for (let index = 0; index + 1 < edge.points.length; index += 1) {
			if (segmentHitsBox(edge.points[index], edge.points[index + 1], label.box, -LABEL_GAP)) {
				attached = true;
				break;
			}
		}
		if (!attached) {
			report('失败', '标签偏离', edge, `标签离自己的连线超过 ${LABEL_GAP} 像素`);
		}
		let hit = '';
		for (const other of edges) {
			if (other.id === edge.id) {
				continue;
			}
			for (let index = 0; index + 1 < other.points.length; index += 1) {
				if (segmentHitsBox(other.points[index], other.points[index + 1], label.box, LABEL_INSET)) {
					hit = `压住 ${other.from} 到 ${other.to} 的连线`;
					break;
				}
			}
			if (hit) {
				break;
			}
		}
		if (!hit) {
			for (const node of data.nodes) {
				const overlapX = Math.min(label.box.x + label.box.w, node.box.x + node.box.w) - Math.max(label.box.x, node.box.x);
				const overlapY = Math.min(label.box.y + label.box.h, node.box.y + node.box.h) - Math.max(label.box.y, node.box.y);
				if (overlapX > LABEL_INSET && overlapY > LABEL_INSET) {
					hit = `压住节点 ${node.id}`;
					break;
				}
			}
		}
		if (hit) {
			report('失败', '标签压线', edge, hit);
		}
	}
	for (const node of data.nodes) {
		if (node.lines > node.breaks + 1) {
			report('警告', '自动换行', null, `节点 ${node.id} 实际 ${node.lines} 行，源码只分了 ${node.breaks + 1} 行`);
		}
	}
	return problems;
}

/**
 * 命令行入口：逐张渲染并检查，输出 JSON。
 * 退出码 0 为通过，1 为存在失败项，2 为未验证。
 * @returns {void}
 */
function main() {
	let options;
	try {
		options = parseArgs(process.argv.slice(2));
	} catch (error) {
		process.stderr.write(`${error.message}\n`);
		process.exit(2);
	}
	const diagrams = readDiagrams(options.file);
	const tools = locateTools(options);
	if (tools.missing.length) {
		process.stdout.write(`${JSON.stringify({ result: '未验证', missing: tools.missing }, null, 2)}\n`);
		process.exit(2);
	}
	if (!diagrams.length) {
		process.stdout.write(`${JSON.stringify({ result: '未验证', missing: ['文件中没有 mermaid 图'] }, null, 2)}\n`);
		process.exit(2);
	}
	const out = options.out || fs.mkdtempSync(path.join(os.tmpdir(), 'charles-graph-'));
	fs.mkdirSync(out, { recursive: true });
	const base = path.basename(options.file).replace(/\.[^.]+$/, '');
	const results = [];
	let failed = false;
	for (const diagram of diagrams) {
		const png = path.join(path.resolve(out), `${base}-L${diagram.line}.png`);
		const data = renderDiagram(tools, diagram.code, png);
		let problems;
		if (data.error) {
			problems = [{ level: '失败', check: '渲染', detail: data.error }];
		} else {
			problems = inspect(data, diagram.code);
		}
		for (const problem of problems) {
			if (problem.level === '失败') {
				failed = true;
			}
		}
		results.push({ line: diagram.line, png: data.error ? '' : png, problems });
	}
	const summary = {
		result: failed ? '失败' : '通过',
		renderer: { mermaid: tools.mermaid, chrome: tools.chrome },
		note: '版式检查只覆盖几何，业务语义与目视核对另行记录',
		diagrams: results,
	};
	process.stdout.write(`${JSON.stringify(summary, null, 2)}\n`);
	process.exit(failed ? 1 : 0);
}

if (require.main === module) {
	main();
}

module.exports = { readDiagrams, locateTools, renderDiagram, simplify, segmentHitsBox, inspect };
