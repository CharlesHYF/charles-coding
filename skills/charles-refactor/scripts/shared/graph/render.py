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
    for i, (key, title) in enumerate(nodes.items()):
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
                "x": "130",
                "y": str(40 + i * 124),
                "width": "240",
                "height": "64",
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
            style=edge_style,
        )
        ET.SubElement(edge, "mxGeometry", {"as": "geometry", "relative": "1"})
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
