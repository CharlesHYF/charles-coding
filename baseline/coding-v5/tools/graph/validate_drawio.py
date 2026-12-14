# -*- coding: utf-8 -*-
"""
.drawio 结构校验：根单元格、id 唯一、父节点存在、连线几何与端点、坐标对齐网格、注释合法
创建日期：2026-12-01
修改日期：2026-12-01
"""

import argparse
import pathlib
import re
import sys
import xml.etree.ElementTree as ElementTree

GRID = 10
# 箭头末段太短会让箭头压在拐点上
MIN_NODE_SIZE = 20


def check_xml(text: str, label: str) -> tuple[list[str], list[str]]:
    """
    校验一份 .drawio 文本，返回 错误 与 警告
    """
    errors: list[str] = []
    warnings: list[str] = []
    for comment in re.findall(r"<!--(.*?)-->", text, re.S):
        if "--" in comment:
            errors.append(f"{label}: XML 注释里出现 --，draw.io 会解析失败")
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        errors.append(f"{label}: XML 解析失败：{error}")
        return errors, warnings
    diagrams = root.findall("diagram")
    if root.tag != "mxfile" or not diagrams:
        errors.append(f"{label}: 根元素必须是 mxfile 且至少包含一个 diagram")
        return errors, warnings
    for diagram in diagrams:
        page = diagram.get("name", "未命名页")
        model = diagram.find("mxGraphModel")
        if model is None or model.find("root") is None:
            errors.append(f"{label} [{page}]: 缺少 mxGraphModel/root，压缩格式的 diagram 请先解压")
            continue
        cells = model.find("root").findall("mxCell")
        check_cells(cells, f"{label} [{page}]", errors, warnings)
    return errors, warnings


def check_cells(cells: list[ElementTree.Element], label: str, errors: list[str], warnings: list[str]) -> None:
    """
    校验一页的单元格：根单元格、id、父节点、连线与几何
    """
    ids: dict[str, ElementTree.Element] = {}
    for cell in cells:
        cell_id = cell.get("id", "")
        if not cell_id:
            errors.append(f"{label}: 有单元格缺少 id")
            continue
        if cell_id in ids:
            errors.append(f"{label}: id {cell_id} 重复")
        ids[cell_id] = cell
    if "0" not in ids or "1" not in ids or ids["1"].get("parent") != "0":
        errors.append(f"{label}: 缺少根单元格 id=0 与 id=1（parent=0）")
    for cell_id, cell in ids.items():
        if cell_id in ("0", "1"):
            continue
        parent = cell.get("parent")
        if parent not in ids:
            errors.append(f"{label}: 单元格 {cell_id} 的父节点 {parent} 不存在")
        geometry = cell.find("mxGeometry")
        if cell.get("edge") == "1":
            check_edge(cell, cell_id, geometry, ids, label, errors)
        elif cell.get("vertex") == "1":
            check_vertex(cell_id, geometry, label, errors, warnings)


def check_edge(cell: ElementTree.Element, cell_id: str, geometry: ElementTree.Element | None, ids: dict[str, ElementTree.Element], label: str, errors: list[str]) -> None:
    """
    连线必须有 relative=1 的几何，端点必须存在
    """
    if geometry is None or geometry.get("relative") != "1":
        errors.append(f"{label}: 连线 {cell_id} 缺少 <mxGeometry relative=\"1\" as=\"geometry\"/>，不会渲染")
    for end in ("source", "target"):
        ref = cell.get(end)
        if ref is not None and ref not in ids:
            errors.append(f"{label}: 连线 {cell_id} 的 {end} {ref} 不存在")
    if cell.get("source") is None and cell.get("target") is None and geometry is not None and geometry.find("mxPoint") is None:
        errors.append(f"{label}: 连线 {cell_id} 既没有端点也没有坐标点")


def check_vertex(cell_id: str, geometry: ElementTree.Element | None, label: str, errors: list[str], warnings: list[str]) -> None:
    """
    图形必须有几何；坐标与尺寸建议对齐 10 像素网格
    """
    if geometry is None:
        errors.append(f"{label}: 图形 {cell_id} 缺少 mxGeometry")
        return
    for key in ("x", "y", "width", "height"):
        raw = geometry.get(key)
        if raw is None:
            continue
        value = float(raw)
        if value % GRID != 0:
            warnings.append(f"{label}: 图形 {cell_id} 的 {key}={raw} 不是 {GRID} 的倍数")
        if key in ("width", "height") and value < MIN_NODE_SIZE:
            warnings.append(f"{label}: 图形 {cell_id} 的 {key}={raw} 过小")


def main() -> int:
    """
    命令行入口：错误时退出码 1，警告只输出不失败
    """
    parser = argparse.ArgumentParser(description=".drawio 结构校验")
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()
    all_errors: list[str] = []
    for raw in args.paths:
        path = pathlib.Path(raw)
        errors, warnings = check_xml(path.read_text(encoding="utf-8"), str(path))
        all_errors.extend(errors)
        for warning in warnings:
            sys.stdout.write(f"[WARN] {warning}\n")
    for error in all_errors:
        sys.stdout.write(f"[NG] {error}\n")
    if all_errors:
        return 1
    sys.stdout.write(f"[OK] .drawio 结构校验通过（{len(args.paths)} 个文件）\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
