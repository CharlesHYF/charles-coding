# -*- coding: utf-8 -*-
"""
ASCII 图校验：只允许 ASCII 画线字符，按中文占两列计算显示宽度，检查方框边线是否对齐
创建日期：2026-12-01
修改日期：2026-12-01
"""

import argparse
import pathlib
import re
import sys
import unicodedata

# 画线只用这些 ASCII 字符；标签可以是中文
BOX_CHARS = set("+-|")
# Markdown 中需要校验的代码块信息串
FENCE_INFOS = ("ascii", "text-graph")
# 常见的非 ASCII 画线字符：制表符、箭头、圆点
FORBIDDEN_DRAWING = re.compile(r"[─-╿←-⇿■-◿•·]")


def char_width(char: str) -> int:
    """
    字符的显示宽度：东亚全角与宽字符占两列，其余占一列
    """
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return 2
    return 1


def to_columns(line: str) -> dict[int, str]:
    """
    把一行文本映射为 显示列 -> 字符；宽字符只登记起始列
    """
    columns: dict[int, str] = {}
    column = 0
    for char in line:
        columns[column] = char
        column += char_width(char)
    return columns


def top_borders(columns: dict[int, str]) -> list[tuple[int, int]]:
    """
    找出一行中的方框上边或下边：以 + 开头、中间全是 -、以 + 结尾的连续片段
    """
    borders: list[tuple[int, int]] = []
    positions = sorted(columns)
    index = 0
    while index < len(positions):
        start = positions[index]
        if columns[start] != "+":
            index += 1
            continue
        cursor = index + 1
        while cursor < len(positions) and columns[positions[cursor]] == "-" and positions[cursor] == positions[cursor - 1] + 1:
            cursor += 1
        if cursor < len(positions) and columns[positions[cursor]] == "+" and cursor > index + 1 and positions[cursor] == positions[cursor - 1] + 1:
            borders.append((start, positions[cursor]))
            index = cursor
            continue
        index += 1
    return borders


def check_block(lines: list[str], first_line: int, label: str) -> list[str]:
    """
    校验一段 ASCII 图：禁用字符、制表符、方框左右边线对齐与下边闭合
    """
    problems: list[str] = []
    grid: list[dict[int, str]] = []
    for offset, line in enumerate(lines):
        number = first_line + offset
        if "\t" in line:
            problems.append(f"{label}:{number}: 图中含制表符，改用空格")
        bad = FORBIDDEN_DRAWING.search(line)
        if bad:
            problems.append(f"{label}:{number}: 图中含非 ASCII 画线字符 {bad.group(0)!r}，改用 + - | > < v ^")
        grid.append(to_columns(line))
    closed: set[tuple[int, int, int]] = set()
    for row, columns in enumerate(grid):
        for left, right in top_borders(columns):
            if (row, left, right) in closed:
                continue
            below = row + 1
            sides_found = False
            while below < len(grid):
                cells = grid[below]
                left_char = cells.get(left, " ")
                right_char = cells.get(right, " ")
                if left_char == "+" and right_char == "+" and (left, right) in top_borders_set(cells):
                    closed.add((below, left, right))
                    break
                if left_char in "|+" and right_char in "|+":
                    sides_found = True
                    below += 1
                    continue
                if sides_found or left_char in "|+" or right_char in "|+":
                    problems.append(f"{label}:{first_line + below}: 方框边线错位，第 {left} 列或第 {right} 列不是 | （中文按两列计算）")
                break
    return problems


def top_borders_set(columns: dict[int, str]) -> set[tuple[int, int]]:
    """
    以集合形式返回一行中的边框片段
    """
    found: set[tuple[int, int]] = set()
    for border in top_borders(columns):
        found.add(border)
    return found


def markdown_blocks(path: pathlib.Path) -> list[tuple[int, list[str]]]:
    """
    取出 Markdown 中信息串为 ascii 或 text-graph 的代码块，返回起始行号与内容
    """
    blocks: list[tuple[int, list[str]]] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.startswith("```") and stripped[3:].strip() in FENCE_INFOS:
            start = index + 1
            end = start
            while end < len(lines) and not lines[end].strip().startswith("```"):
                end += 1
            blocks.append((start + 1, lines[start:end]))
            index = end + 1
            continue
        index += 1
    return blocks


def check_path(path: pathlib.Path) -> list[str]:
    """
    校验一个文件：Markdown 校验其中的图代码块，.txt 文件整体视为一张图
    """
    if path.suffix == ".md":
        problems: list[str] = []
        for first_line, lines in markdown_blocks(path):
            problems.extend(check_block(lines, first_line, str(path)))
        return problems
    return check_block(path.read_text(encoding="utf-8").splitlines(), 1, str(path))


def main() -> int:
    """
    命令行入口：传入文件或目录，目录下递归校验 .md 与 .txt
    """
    parser = argparse.ArgumentParser(description="ASCII 图对齐校验")
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()
    problems: list[str] = []
    checked = 0
    for raw in args.paths:
        target = pathlib.Path(raw)
        files: list[pathlib.Path] = []
        if target.is_dir():
            for suffix in ("*.md", "*.txt"):
                for found in sorted(target.rglob(suffix)):
                    files.append(found)
        else:
            files.append(target)
        for file in files:
            checked += 1
            problems.extend(check_path(file))
    for problem in problems:
        sys.stdout.write(f"[NG] {problem}\n")
    if problems:
        return 1
    sys.stdout.write(f"[OK] ASCII 图校验通过（{checked} 个文件）\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
