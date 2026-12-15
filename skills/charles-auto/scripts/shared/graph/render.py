"""从一份节点及有向边清单生成可编辑的流程图。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path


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


def render(doc, style):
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
        for label in [*nodes.values(), *(e[2] for e in edges)]
    ) or any(not title.strip() for title in nodes.values()):
        raise ValueError("标签无效")
    if len(set(map(tuple, edges))) != len(edges):
        raise ValueError("关系重复")
    if not nodes or any(not re.fullmatch("[A-Za-z][A-Za-z0-9_]*", k) for k in nodes):
        raise ValueError("节点标识无效")
    if any(a not in nodes or b not in nodes for a, b, _ in edges):
        raise ValueError("存在悬空边")
    if style == "ascii":
        return "\n".join(
            [f"[{k}] {v}" for k, v in nodes.items()]
            + [f"[{a}] -- {label} --> [{b}]" for a, b, label in edges]
        )
    if style == "mermaid":

        def quote(text):
            if re.search("[<>%\n|]", text):
                raise ValueError("标签含特殊字符，请简化")
            return text.replace('"', "#quot;")

        return "flowchart TB\n" + "\n".join(
            [f'  n_{k}["{quote(v)}"]' for k, v in nodes.items()]
            + [
                f'  n_{a} -->|"{quote(label)}"| n_{b}'
                if label
                else f"  n_{a} --> n_{b}"
                for a, b, label in edges
            ]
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
            style="rounded=1;whiteSpace=wrap;fillColor=#EDF5FF;strokeColor=#3762A6;",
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
            style="edgeStyle=orthogonalEdgeStyle;endArrow=block;",
        )
        ET.SubElement(edge, "mxGeometry", {"as": "geometry", "relative": "1"})
    return ET.tostring(doc, encoding="unicode")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("file", type=Path)
    cli.add_argument("style", choices=["mermaid", "ascii", "drawio"])
    cli.add_argument("--compare", type=Path)
    cli.add_argument("--markdown", type=Path)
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
                        render(g, "mermaid")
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
        print(render(graph, args.style))
