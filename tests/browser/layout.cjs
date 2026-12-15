// 用锁定版本的 Mermaid 和本机 Chrome 回归版式检查
// 创建日期：2026-12-15
// 修改日期：2026-12-15
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const SCRIPT = path.join(ROOT, 'skills/charles-graph/scripts/shared/graph/layout.cjs');
const FIXTURES = path.join(ROOT, 'tests/fixtures/graph');
const MERMAID = require.resolve('mermaid/dist/mermaid.min.js');

/**
 * 运行版式检查并解析输出。
 * @param {string} file 待检查文件
 * @param {string} out PNG 输出目录
 * @returns {{status: number, report: object}} 退出码与结果
 */
function check(file, out) {
	const args = [SCRIPT, file, '--mermaid', MERMAID, '--out', out];
	if (process.env.CHROME_BIN) {
		args.push('--chrome', process.env.CHROME_BIN);
	}
	const result = spawnSync(process.execPath, args, { encoding: 'utf8', timeout: 120000 });
	return { status: result.status, report: JSON.parse(result.stdout) };
}

/**
 * 汇总问题为 检查项 起点 终点 的字符串集合。
 * @param {object} report 检查结果
 * @returns {Set<string>} 问题集合
 */
function problemsOf(report) {
	const found = new Set();
	for (const diagram of report.diagrams) {
		for (const problem of diagram.problems) {
			const edge = problem.edge || {};
			found.add(`${problem.level} ${problem.check} ${edge.from || ''} ${edge.to || ''}`.trim());
		}
	}
	return found;
}

const out = fs.mkdtempSync(path.join(process.argv[2] || require('node:os').tmpdir(), 'layout-'));

const before = check(path.join(FIXTURES, 'before.mmd'), out);
assert.equal(before.status, 1);
assert.equal(before.report.result, '失败');
const found = problemsOf(before.report);
for (const expected of ['失败 出界回连 P A', '失败 折弯 H D', '失败 箭头 H D']) {
	assert(found.has(expected), `缺少 ${expected}，实际 ${[...found].join(' | ')}`);
}

const after = check(path.join(FIXTURES, 'after.mmd'), out);
assert.equal(after.status, 0, JSON.stringify(after.report));
for (const problem of problemsOf(after.report)) {
	assert(!problem.startsWith('失败'), problem);
}
assert(fs.statSync(after.report.diagrams[0].png).size > 0);

const document = path.join(out, 'doc.md');
const source = fs.readFileSync(path.join(FIXTURES, 'after.mmd'), 'utf8');
fs.writeFileSync(document, `# 示例\n\n\`\`\`mermaid\n${source}\`\`\`\n\n\`\`\`text\nflowchart TB\n\`\`\`\n`);
const markdown = check(document, out);
assert.equal(markdown.status, 0, JSON.stringify(markdown.report));
assert.equal(markdown.report.diagrams.length, 1);
assert.equal(markdown.report.diagrams[0].line, 3);

process.stdout.write('版式检查回归通过\n');
