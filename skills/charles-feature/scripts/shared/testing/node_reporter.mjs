// 采集 Node 内置运行器的用例路径和原生结果
// 创建日期：2026-12-14
// 修改日期：2026-12-14
import { relative } from 'node:path';

export default async function* report(events) {
    const parents = [];
    for await (const { type, data } of events) {
        if (type === 'test:summary' && !data.file) {
            yield JSON.stringify(['end', '']) + '\n';
        }
        if (type === 'test:start') {
            parents.length = data.nesting;
            parents.push(data.name);
        }
        if (type !== 'test:pass' && type !== 'test:fail') continue;
        const file = relative(process.cwd(), data.file ?? process.cwd());
        // Node 会为未注册测试的文件合成一次通过事件。
        if (!data.nesting && data.column === 1 && data.line === 1 && data.name === file) continue;
        if (data.details.type === 'suite' && !data.skip && !data.todo) continue;
        const id = [file, ...parents.slice(0, data.nesting), data.name].join('/');
        const status = data.skip ? 'skip' : data.todo ? 'todo' :
            type === 'test:pass' ? 'pass' :
            data.details.error?.cause?.code === 'ERR_ASSERTION' ? 'failure' : 'error';
        yield JSON.stringify(['found', id]) + '\n';
        yield JSON.stringify([status, id]) + '\n';
    }
}
