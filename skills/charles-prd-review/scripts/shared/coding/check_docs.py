"""离线检查 Markdown 正文和项目 README，按文件及行号报告可复核的问题
创建日期：2026-12-15
修改日期：2026-12-15
"""

import argparse
import re
from pathlib import Path

BANNED = re.compile(
    r"[\U0001F300-\U0001FAFF\u2018\u2019\u201c\u201d\u300c-\u300f\uff02\uff07"
    r"\u2010-\u2015\u2212\uff0d\u2e3a\u2e3b]"
)
RULE = re.compile(r" {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})$")
SECTIONS = [
    "简介",
    "特性",
    "截图",
    "架构",
    "快速开始",
    "使用",
    "文档",
    "开发",
    "贡献",
    "许可证",
]


def body(lines: list[str]) -> dict[int, str]:
    """略过开头成对的 YAML 边界及围栏代码，保留原始行号"""
    start = 0
    if lines[:1] == ["---"] and "---" in lines[1:]:
        end = lines.index("---", 1)
        if any(re.match(r"^[^ #]+:", s) for s in lines[1:end]):
            start = end + 1
    result = {}
    fence = ""
    for index, line in enumerate(lines[start:], start + 1):
        if fence:
            if re.fullmatch(
                r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line
            ):
                fence = ""
        elif match := re.match(r"^ {0,3}(`{3,}|~{3,})", line):
            fence = match[1]
        else:
            result[index] = line
    return result


def readme(path: Path, content: dict[int, str]) -> list[str]:
    """检查项目首页结构，语言对照和徽章位置。图片渲染需另验"""
    errors = []
    text = "\n".join(content.values())
    if not re.match(r'<h1 align="center">.+</h1>', text):
        errors.append("1 README 缺居中项目标题")
    top = text.split("\n## ", 1)[0]
    badges = re.search(r'<div align="center">\s*(!\[.*)\s*</div>', top)
    if not badges or not re.search(r"!\[[^\]]+\]\([^)]+\)", badges[1]):
        errors.append("1 缺居中单行 Markdown 徽章")
    elif re.search(r"<(?:img|svg)\b", top, re.IGNORECASE) or any(
        not url.isascii() or re.search(r"\s|%(?![\da-fA-F]{2})", url)
        for url in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", badges[1])
    ):
        errors.append("1 徽章语法或地址转义错误")
    positions = [
        SECTIONS.index(v[3:])
        for v in content.values()
        if v.startswith("## ") and v[3:] in SECTIONS
    ]
    if positions != sorted(set(positions)):
        errors.append("1 README 章节顺序或重复异常")
    other = path.with_name("README.en.md")
    if other.exists():
        if other.is_symlink() or not other.is_file():
            return [*errors, "1 英文文档必须是普通文件"]
        english = "\n".join(
            body(other.read_text(encoding="utf-8").splitlines()).values()
        )
        if (
            "[English](README.en.md)" not in top
            or "[简体中文](README.md)" not in english.split("\n## ", 1)[0]
        ):
            errors.append("1 双语首页缺少相互链接")
        if len(re.findall("^## ", text, re.MULTILINE)) != len(
            re.findall("^## ", english, re.MULTILINE)
        ):
            errors.append("1 双语二级章节数量不一致")
    elif "](README.en.md)" in top:
        errors.append("1 英文入口目标不存在")
    return errors


def check(path: Path, project: bool = False) -> list[str]:
    """返回指定文件可自动判定的问题，不写文件或访问网络"""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    content = body(lines)
    errors = []
    for number, line in content.items():
        if RULE.fullmatch(line):
            errors.append(f"{number} 禁止水平分割线")
        if (
            re.match(r"^ {0,3}#{1,6}\s+", line)
            and number < len(lines)
            and not lines[number].strip()
        ):
            errors.append(f"{number} 标题后有空行")
        if BANNED.search(line):
            errors.append(f"{number} 请检查表情、引号与破折号")
    if project:
        errors.extend(readme(path, content))
    return errors


def main() -> int:
    """按显式文件范围执行，项目首页选项同时检查同目录语言入口"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--readme", action="store_true", help="对 README.md 增查项目首页结构"
    )
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    failed = False
    for path in args.files:
        if path.is_symlink() or not path.is_file():
            parser.error(f"需要普通文件 {path}")
        for error in check(path, args.readme and path.name == "README.md"):
            print(f"{path}:{error}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
