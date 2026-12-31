"""离线检查 Markdown 正文和项目 README，按文件及行号报告可复核的问题
创建日期：2026-12-15
修改日期：2026-12-31
"""

import argparse
import json
from urllib.parse import unquote, urlsplit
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


def content_issues(path: Path, root: Path) -> list[str]:
    """按显式根目录检查本地 Markdown 链接和 Make 目标，不执行文档命令。"""
    root = root.resolve()
    text = path.read_text(encoding="utf-8-sig")
    errors = []
    for number, line in body(text.splitlines()).items():
        line = re.sub(r"`[^`]*`", "", line)
        for href in re.findall(r"\[[^\]]*\]\(([^)]+)\)", line):
            target = urlsplit(href.split(" ")[0])
            if target.scheme or target.netloc or target.path.startswith("/"):
                continue
            link = (path.parent / unquote(target.path)).resolve() if target.path else path.resolve()
            if not link.is_relative_to(root) or not link.exists():
                errors.append(f"{number} 本地目标不存在或越界 {href}")
            elif target.fragment and link.suffix == ".md" and link.is_file():
                if re.fullmatch("L[0-9]+(-L[0-9]+)?", target.fragment):
                    continue
                titles = body(link.read_text(encoding="utf-8-sig").splitlines()).values()
                anchors = {re.sub(r"[^\w -]", "", v.lstrip("# ").lower()).replace(" ", "-")
                           for v in titles if v.startswith("#")}
                if unquote(target.fragment).lower() not in anchors:
                    errors.append(f"{number} 找不到标题 {href}")
    if path.name.startswith("README"):
        make = path.parent / "Makefile"
        if make.is_file() and not make.is_symlink():
            targets = set()
            for line in make.read_text().splitlines():
                if re.match(r"^[\w.-][\w. -]*:", line):
                    targets.update(line.partition(":")[0].split())
            for number, line in enumerate(text.splitlines(), 1):
                for command in re.findall(r"(?:^\s*|`)make ([\w.-]+)(?![\w.=-])", line):
                    if command not in targets:
                        errors.append(f"{number} 未找到静态 Make 目标 {command}")
        registry = path.parent / "packaging/skills.json"
        if registry.resolve().is_relative_to(root) and registry.is_file():
            count = len(json.loads(registry.read_text())["entries"])
            for number, line in enumerate(text.splitlines(), 1):
                for value in re.findall(r"(\d+) 个(?:可单独安装的|独立) Skill", line):
                    if int(value) != count:
                        errors.append(f"{number} 清单有 {count} 个 Skill")
    return errors


def version_issues(path: Path, release: str | None = None) -> list[str]:
    """只比对明确标记和相邻的锁定依赖，不猜测其他数字的含义。"""
    errors = []
    lines = body(path.read_text(encoding="utf-8-sig").splitlines())
    labels = []
    for number, line in lines.items():
        match = re.fullmatch(r"(?:发布版本|Release)\s+(\S+)", line.strip())
        if match:
            value = match.group(1).strip("`")
            labels.append(value)
            if not re.fullmatch(r"v(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}", value):
                errors.append(f"{number} 发布号应为 vX.Y.Z")
    if release is not None and labels != [release]:
        errors.append(f"1 须有唯一发布版本 {release}")
    if len(labels) > 1:
        errors.append("1 发布版本重复")
    manifests = [path.parent / "package.json"]
    if (path.parent / "packaging/skills.json").is_file():
        manifests.append(path.parent / "tests/browser/package.json")
    for manifest in manifests:
        if not manifest.is_file() or not manifest.resolve().is_relative_to(path.parent.resolve()):
            continue
        data = json.loads(manifest.read_text())
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        for name, pin in deps.items():
            if not re.fullmatch(r"\d+\.\d+\.\d+", pin):
                continue
            pattern = r"`" + re.escape(name) + r"@([^`]+)`"
            for number, line in lines.items():
                if any(v != pin for v in re.findall(pattern, line)):
                    errors.append(f"{number} 清单锁定 {name}@{pin}")
    return errors


def main() -> int:
    """按显式文件范围执行，项目首页选项同时检查同目录语言入口"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--readme", action="store_true", help="对 README.md 增查项目首页结构"
    )
    parser.add_argument("--root", type=Path, help="同时检查根目录内链接和静态命令")
    parser.add_argument("--release", help="正式发版时逐份核对 README 的发布版本")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    if args.release is not None and not any(p.name.startswith("README") for p in args.files):
        parser.error("发版核对需要 README")
    failed = False
    for path in args.files:
        if path.is_symlink() or not path.is_file():
            parser.error(f"需要普通文件 {path}")
        issues = check(path, args.readme and path.name == "README.md")
        if path.name.startswith("README"):
            issues.extend(version_issues(path, args.release))
        if args.root:
            if not path.resolve().is_relative_to(args.root.resolve()):
                parser.error("文档越界")
            issues.extend(content_issues(path, args.root))
        for error in issues:
            print(f"{path}:{error}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
