"""从一份节点及有向边清单生成可编辑的流程图。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def render(doc, style):
    nodes = doc["nodes"]
    edges = doc["edges"]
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
    args = cli.parse_args()
    print(render(json.loads(args.file.read_text()), args.style))
