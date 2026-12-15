"""从一份节点及有向边清单生成可编辑的流程图。
创建日期：2026-12-14
修改日期：2026-12-15
"""

import argparse
import hashlib
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

NODE_WIDTH = 200
NODE_HEIGHT = 60
GAP_X = 60
GAP_Y = 100
MARGIN = 40
LANE_GAP = 20
SLOT_GAP = 10
EDGE_LABEL_WIDTH = 16
NODE_LINE_WIDTH = 24
PALETTE = {
    "node": "#F8FAFC",
    "border": "#CBD5E1",
    "text": "#0F172A",
    "line": "#64748B",
    "cluster": "#F1F5F9",
    "clusterBorder": "#E2E8F0",
    "label": "#FFFFFF",
}
FONT_STACK = "-apple-system, BlinkMacSystemFont, Segoe UI, PingFang SC, Microsoft YaHei, sans-serif"
MERMAID_INIT = (
    "%%{init: "
    + json.dumps(
        {
            "theme": "base",
            "themeVariables": {
                "fontFamily": FONT_STACK,
                "fontSize": "14px",
                "primaryColor": PALETTE["node"],
                "primaryBorderColor": PALETTE["border"],
                "primaryTextColor": PALETTE["text"],
                "lineColor": PALETTE["line"],
                "clusterBkg": PALETTE["cluster"],
                "clusterBorder": PALETTE["clusterBorder"],
                "edgeLabelBackground": PALETTE["label"],
                "tertiaryColor": PALETTE["label"],
            },
            "flowchart": {"wrappingWidth": 200},
        },
        ensure_ascii=False,
    )
    + "}%%"
)


def display_width(text: str) -> int:
    """按显示列宽计算长度，中文等宽字符占两列。"""
    width = 0
    for char in text:
        if unicodedata.east_asian_width(char) in ("W", "F"):
            width += 2
        else:
            width += 1
    return width


def find_back_edges(nodes: dict, edges: list) -> set[int]:
    """按节点声明顺序深度优先遍历，指向栈内节点的边记为回边。"""
    outgoing: dict[str, list[int]] = {}
    for key in nodes:
        outgoing[key] = []
    for index, edge in enumerate(edges):
        outgoing[edge[0]].append(index)
    state: dict[str, int] = {}
    back: set[int] = set()
    for start in nodes:
        if state.get(start):
            continue
        state[start] = 1
        stack = [[start, 0]]
        while stack:
            frame = stack[-1]
            if frame[1] < len(outgoing[frame[0]]):
                index = outgoing[frame[0]][frame[1]]
                frame[1] += 1
                target = edges[index][1]
                if state.get(target) == 1:
                    back.add(index)
                elif not state.get(target):
                    state[target] = 1
                    stack.append([target, 0])
            else:
                state[frame[0]] = 2
                stack.pop()
    return back


def rank_nodes(nodes: dict, edges: list, back: set[int]) -> dict[str, int]:
    """去掉回边后按最长路径分层，起点在第 0 层。"""
    indegree: dict[str, int] = {}
    rank: dict[str, int] = {}
    for key in nodes:
        indegree[key] = 0
        rank[key] = 0
    for index, edge in enumerate(edges):
        if index not in back:
            indegree[edge[1]] += 1
    queue = []
    for key in nodes:
        if indegree[key] == 0:
            queue.append(key)
    position = 0
    while position < len(queue):
        current = queue[position]
        position += 1
        for index, edge in enumerate(edges):
            if index in back or edge[0] != current:
                continue
            rank[edge[1]] = max(rank[edge[1]], rank[current] + 1)
            indegree[edge[1]] -= 1
            if indegree[edge[1]] == 0:
                queue.append(edge[1])
    return rank


def place_nodes(nodes: dict, edges: list, rank: dict[str, int]) -> dict[str, list[int]]:
    """同层按上层前驱的平均列排序，各层居中，返回节点左上角坐标。"""
    rows: dict[int, list[str]] = {}
    for key in nodes:
        rows.setdefault(rank[key], []).append(key)
    column: dict[str, float] = {}
    widest = 0
    for level in sorted(rows):
        entries = []
        for order, key in enumerate(rows[level]):
            total = 0.0
            count = 0
            for start, end, _ in edges:
                if end == key and start in column and rank[start] < level:
                    total += column[start]
                    count += 1
            entries.append((total / count if count else float(order), order, key))
        entries.sort()
        row = []
        for _, _, key in entries:
            column[key] = float(len(row))
            row.append(key)
        rows[level] = row
        widest = max(widest, len(row))
    positions: dict[str, list[int]] = {}
    for level, row in rows.items():
        offset = (widest - len(row)) * (NODE_WIDTH + GAP_X) // 2
        for index, key in enumerate(row):
            positions[key] = [
                offset + index * (NODE_WIDTH + GAP_X),
                level * (NODE_HEIGHT + GAP_Y),
            ]
    return positions


def route_edges(
    edges: list, back: set[int], rank: dict[str, int], positions: dict[str, list[int]]
) -> list[dict]:
    """连线从节点底部出、顶部进，水平段只走层间空隙，跨层和回边绕到两侧通道。"""
    exits: dict[int, float] = {}
    entries: dict[int, float] = {}
    for key in positions:
        leaving = []
        arriving = []
        for index, (start, end, _) in enumerate(edges):
            if start == key:
                leaving.append((positions[end][0], index))
            if end == key:
                arriving.append((positions[start][0], index))
        leaving.sort()
        arriving.sort()
        for order, (_, index) in enumerate(leaving):
            exits[index] = round((order + 1) / (len(leaving) + 1), 2)
        for order, (_, index) in enumerate(arriving):
            entries[index] = round((order + 1) / (len(arriving) + 1), 2)
    left = 0
    right = 0
    lowest = 0
    highest = 0
    for key, (x, _) in positions.items():
        lowest = min(lowest, x)
        highest = max(highest, x + NODE_WIDTH)
    slots: dict[int, int] = {}

    def gap_line(level: int) -> int:
        """在第 level 层下方的空隙里取下一条水平线。"""
        used = slots.get(level, 0)
        slots[level] = used + 1
        step = SLOT_GAP * (used % (GAP_Y // SLOT_GAP - 1) + 1)
        return level * (NODE_HEIGHT + GAP_Y) + NODE_HEIGHT + step

    routes = []
    for index, (start, end, _) in enumerate(edges):
        source_x = positions[start][0] + NODE_WIDTH * exits[index]
        target_x = positions[end][0] + NODE_WIDTH * entries[index]
        points = []
        if index not in back and rank[end] == rank[start] + 1:
            middle = gap_line(rank[start])
            points.append((source_x, middle))
            points.append((target_x, middle))
        else:
            if index in back:
                right += 1
                lane = highest + LANE_GAP * right
            else:
                left += 1
                lane = lowest - LANE_GAP * left
            below = gap_line(rank[start])
            above = gap_line(rank[end] - 1)
            points.append((source_x, below))
            points.append((lane, below))
            points.append((lane, above))
            points.append((target_x, above))
        routes.append({"exit": exits[index], "entry": entries[index], "points": points})
    return routes


def check_mermaid_text(nodes: dict, edges: list) -> None:
    """检查 Mermaid 标签长度，节点每行和边标签超长时报错。"""
    for key, title in nodes.items():
        for line in title.split("\n"):
            if display_width(line) > NODE_LINE_WIDTH:
                raise ValueError(
                    f"节点 {key} 的一行超过 12 个汉字，请用换行拆分：{line}"
                )
    for start, end, label in edges:
        if display_width(label) > EDGE_LABEL_WIDTH:
            raise ValueError(
                f"{start} 到 {end} 的边标签超过 8 个汉字，请把说明写进节点：{label}"
            )


def compare(doc, baseline):
    for graph in (doc, baseline):
        render(graph, "ascii")

    def signature(graph):
        return {"nodes": graph["nodes"], "edges": sorted(map(tuple, graph["edges"]))}

    def digest(graph):
        return hashlib.sha256(
            json.dumps(signature(graph), sort_keys=True).encode()
        ).hexdigest()

    old, new = (signature(g) for g in (baseline, doc))
    return {
        "base": digest(baseline),
        "current": digest(doc),
        "equivalent": old == new,
        "changedNodes": sorted(
            k
            for k in old["nodes"].keys() | new["nodes"].keys()
            if old["nodes"].get(k) != new["nodes"].get(k)
        ),
        "removed": sorted(set(old["edges"]) - set(new["edges"])),
        "added": sorted(set(new["edges"]) - set(old["edges"])),
    }


def fences(text, expected):
    """逐块匹配预期源码，未知类型及缺失都要人工复核。"""
    found = []
    language = ""
    start = 0
    opening = None
    body = []
    for number, line in enumerate(text.splitlines(), 1):
        if opening:
            if re.fullmatch(
                r" {0,3}" + opening[0] + "{" + str(len(opening)) + ",} *", line
            ):
                if language == "mermaid":
                    found.append((start, "\n".join(body).strip()))
                opening = None
            else:
                body.append(line)
        elif match := re.fullmatch(r" {0,3}(`{3,}|~{3,})(.*)", line):
            opening, language = match[1], match[2].strip()
            start = number
            body = []
    if opening or not expected or [value for _, value in found] != expected:
        raise ValueError("图块未闭合、缺失、增加或与预期不符")
    return [line for line, _ in found]


def render(doc, style, themed=True):
    nodes = doc["nodes"]
    edges = doc["edges"]
    if (
        style not in ("drawio", "mermaid", "ascii")
        or not isinstance(nodes, dict)
        or not isinstance(edges, list)
    ):
        raise ValueError("图类型无效")
    if any(not isinstance(edge, (list, tuple)) or len(edge) != 3 for edge in edges):
        raise ValueError("关系缺项")
    if any(
        not isinstance(label, str) or re.search(r"[\x00-\x1f]", label)
        for label in [*(e[2] for e in edges)]
    ) or any(
        not isinstance(title, str)
        or re.search(r"[\x00-\x09\x0b-\x1f]", title)
        or not title.strip()
        for title in nodes.values()
    ):
        raise ValueError("标签无效")
    if len(set(map(tuple, edges))) != len(edges):
        raise ValueError("关系重复")
    if not nodes or any(not re.fullmatch("[A-Za-z][A-Za-z0-9_]*", k) for k in nodes):
        raise ValueError("节点标识无效")
    if any(a not in nodes or b not in nodes for a, b, _ in edges):
        raise ValueError("存在悬空边")
    if style == "ascii":
        return "\n".join(
            [f"[{k}] {' / '.join(v.split(chr(10)))}" for k, v in nodes.items()]
            + [f"[{a}] -- {label} --> [{b}]" for a, b, label in edges]
        )
    if style == "mermaid":

        def quote(text):
            if re.search("[<>%\n|]", text):
                raise ValueError("标签含特殊字符，请简化")
            return text.replace('"', "#quot;")

        check_mermaid_text(nodes, edges)
        header = MERMAID_INIT + "\n" if themed else ""
        lines = []
        for key, title in nodes.items():
            parts = []
            for part in title.split("\n"):
                parts.append(quote(part))
            lines.append(f'  n_{key}["{"<br>".join(parts)}"]')
        return header + "flowchart TB\n" + "\n".join(
            lines
            + [
                f'  n_{a} -->|"{quote(label)}"| n_{b}'
                if label
                else f"  n_{a} --> n_{b}"
                for a, b, label in edges
            ]
        )
    node_style = "rounded=1;whiteSpace=wrap;"
    edge_style = "edgeStyle=orthogonalEdgeStyle;endArrow=block;"
    if themed:
        node_style += (
            f"fillColor={PALETTE['node']};strokeColor={PALETTE['border']};"
            f"fontColor={PALETTE['text']};"
        )
        edge_style += (
            f"strokeColor={PALETTE['line']};fontColor={PALETTE['text']};"
            f"labelBackgroundColor={PALETTE['label']};"
        )
    doc = ET.Element("mxfile")
    root = ET.SubElement(
        ET.SubElement(ET.SubElement(doc, "diagram", name="流程"), "mxGraphModel"),
        "root",
    )
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")
    back = find_back_edges(nodes, edges)
    rank = rank_nodes(nodes, edges, back)
    positions = place_nodes(nodes, edges, rank)
    routes = route_edges(edges, back, rank, positions)
    smallest_x = 0.0
    smallest_y = 0.0
    for x, y in positions.values():
        smallest_x = min(smallest_x, x)
        smallest_y = min(smallest_y, y)
    for route in routes:
        for x, y in route["points"]:
            smallest_x = min(smallest_x, x)
            smallest_y = min(smallest_y, y)
    shift_x = MARGIN + (-int(smallest_x) + 9) // 10 * 10
    shift_y = MARGIN + (-int(smallest_y) + 9) // 10 * 10
    for key, title in nodes.items():
        node = ET.SubElement(
            root,
            "mxCell",
            id="n" + key,
            value=title,
            vertex="1",
            parent="1",
            style=node_style,
        )
        ET.SubElement(
            node,
            "mxGeometry",
            {
                "as": "geometry",
                "x": str(positions[key][0] + shift_x),
                "y": str(positions[key][1] + shift_y),
                "width": str(NODE_WIDTH),
                "height": str(NODE_HEIGHT),
            },
        )
    for i, (a, b, label) in enumerate(edges):
        edge = ET.SubElement(
            root,
            "mxCell",
            id="e" + str(i),
            source="n" + a,
            target="n" + b,
            value=label,
            parent="1",
            edge="1",
            style=edge_style
            + f"exitX={routes[i]['exit']};exitY=1;"
            + f"entryX={routes[i]['entry']};entryY=0;",
        )
        geometry = ET.SubElement(
            edge, "mxGeometry", {"as": "geometry", "relative": "1"}
        )
        waypoints = ET.SubElement(geometry, "Array", {"as": "points"})
        for x, y in routes[i]["points"]:
            ET.SubElement(
                waypoints, "mxPoint", {"x": f"{x + shift_x:g}", "y": f"{y + shift_y:g}"}
            )
    return ET.tostring(doc, encoding="unicode")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("file", type=Path)
    cli.add_argument("style", choices=["mermaid", "ascii", "drawio"])
    cli.add_argument("--compare", type=Path)
    cli.add_argument("--markdown", type=Path)
    cli.add_argument("--plain", action="store_true", help="不带默认配色，沿用项目图例")
    args = cli.parse_args()
    graph = json.loads(args.file.read_text())
    if args.markdown:
        if args.compare or args.style != "mermaid":
            cli.error("请单独核对 Mermaid")
        print(
            json.dumps(
                fences(
                    args.markdown.read_text(),
                    [
                        render(g, "mermaid", not args.plain)
                        for g in (graph if isinstance(graph, list) else [graph])
                    ],
                )
            )
        )
    elif args.compare:
        print(
            json.dumps(
                compare(graph, json.loads(args.compare.read_text())), ensure_ascii=False
            )
        )
    else:
        print(render(graph, args.style, not args.plain))
