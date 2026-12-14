---
name: charles-coding-graph
description: Use when drawing any diagram - flowcharts, state machines, architecture, component, sequence, ER or deployment views - for code, docs, READMEs or presentations. Internal diagrams (code comments, module docs, PRs, terminal) are pure-ASCII text checked for CJK-aware alignment; external diagrams are editable .drawio files rendered online in diagrams.net and exported to PNG with headless Chrome, no draw.io desktop required.
metadata:
  version: "5.0.0"
  author: Charles <w1400214654@outlook.com>
---

# Charles Coding Graph

> 画图规范。先判断给谁看：**对内用 ASCII，对外用 drawio + PNG**。两种都要过校验脚本，不靠肉眼判断对齐与连线。

## 对内还是对外

| 读者与位置 | 形式 | 规范 |
| --- | --- | --- |
| 开发者与 Agent：源码注释、模块文档、PR 描述、终端输出、AGENTS.md | 纯 ASCII 文本图 | [references/ascii.md](references/ascii.md) |
| 外部读者：README、对外文档、评审与汇报材料 | `.drawio` 源文件 + 导出的 PNG | [references/drawio.md](references/drawio.md) |

同一张图两边都要时，ASCII 版放模块文档，drawio 版放 README；两版的节点与连线必须一致。

## 对内：ASCII

1. 按 [ascii.md](references/ascii.md) 选图式（流程、状态机、组件关系、时序），只用 `+ - | > < v ^` 画线，标签可以写中文
2. Markdown 中用信息串为 `ascii` 的代码块包住图
3. 校验对齐（中文按两列计算）：
   ```bash
   python3 <skill 目录>/tools/graph/check_ascii.py <文件或目录>
   ```
   `[NG]` 必须改到通过

## 对外：drawio + PNG

1. 按 [drawio.md](references/drawio.md) 写 `.drawio`：先规划网格再写坐标，配色、间距、连线出入点、菱形分支按其中的表执行
2. 结构校验：
   ```bash
   python3 <skill 目录>/tools/graph/validate_drawio.py <名称>.drawio
   ```
3. 在线渲染并导出 PNG（无头 Chromium 内核浏览器打开 diagrams.net 在线查看器，按图的实际边界截取 2 倍清晰度；支持 Chrome、Edge、Brave、Chromium，可用 `CHROME_PATH` 指定；不需要安装 draw.io 桌面版）：
   ```bash
   node <skill 目录>/tools/graph/export_png.mjs <名称>.drawio <名称>.png
   ```
   导出时核对 `.drawio` 中每个标签都出现在渲染结果里，缺失即 `[NG]`
4. 打开导出的 PNG 看一遍：重叠、文字被线穿过、箭头压在拐点、连线穿过无关图形，按 [drawio.md](references/drawio.md) 的"常见问题"修，最多修两轮
5. 给用户在线编辑链接，方便直接在 diagrams.net 里改：
   ```bash
   node <skill 目录>/tools/graph/export_png.mjs --url <名称>.drawio
   ```
6. 交付：`.drawio` 与 `.png` 放在同一目录、同名（项目中默认 `docs/diagrams/`，本仓为 `assets/diagrams/`），README 引用 PNG；改图时两个文件一起更新

隐私：图内容只放在链接的 `#` 之后，浏览器不会把它发给服务器；但渲染脚本从 diagrams.net 加载，离线环境无法导出。

## 交付闸门
- ASCII 图：`check_ascii.py` 通过
- drawio 图：`validate_drawio.py` 通过，`export_png.mjs` 导出成功且无缺失标签，PNG 已人工过目
- `.drawio` 与 `.png` 同名同目录，引用处指向 PNG
