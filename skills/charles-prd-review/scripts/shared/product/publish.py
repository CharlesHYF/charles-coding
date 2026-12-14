"""从同一工作稿生成可反查的离线阅读包和按需导出源。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree
from zipfile import ZipFile

TOKEN = r"(?:Task|REQ|AC|DEC|OBS|CHG)-[0-9]+"
HERE = Path(__file__).resolve().parent
ASSETS = (
    HERE.parents[2] / "assets/shared" if HERE.parent.name == "shared" else HERE.parent
)


def parse(path, draft):
    raw = path.read_bytes()
    text = raw.decode()
    sections = list(re.finditer(r"^## (" + TOKEN + r") +([^\n]+)$", text, re.MULTILINE))
    if (
        not sections
        or not text.startswith("# ")
        or not text.splitlines()[0][2:].strip()
        or len(sections) != len(re.findall(r"^##(?:\s|$)", text, re.MULTILINE))
    ):
        raise ValueError("缺少标题或稳定标识")
    title, _, intro = text[: sections[0].start()].partition("\n")
    rows = {}
    for i, m in enumerate(sections):
        key = m[1]
        body = text[
            m.end() : sections[i + 1].start() if i + 1 < len(sections) else len(text)
        ].strip()
        if not body or key in rows or not m[2].strip():
            raise ValueError("重复或空条目 " + key)
        rows[key] = {
            "title": m[2].strip(),
            "body": body,
            "refs": sorted(set(re.findall(TOKEN, body))),
            "back": [],
            "line": text.count("\n", 0, m.start()) + 1,
        }
    for key, row in rows.items():
        for ref in row["refs"]:
            if ref not in rows:
                raise ValueError(key + " 缺少 " + ref)
            rows[ref]["back"].append(key)

    visited = set()

    def visit(key, path):
        if key in visited:
            return
        if key in path:
            raise ValueError("循环前置 " + " → ".join(path + [key]))
        for dep in re.findall(r"^前置[：:] *(.*)$", rows[key]["body"], re.MULTILINE):
            for ref in re.findall(TOKEN, dep):
                visit(ref, path + [key])
        visited.add(key)

    for key in rows:
        visit(key, [])
    return {
        "title": title[2:].strip(),
        "draft": draft,
        "intro": intro.strip(),
        "items": rows,
        "source": hashlib.sha256(raw).hexdigest(),
    }


def lookup(doc, key):
    chosen = {}
    todo = [key]
    while todo:
        k = todo.pop()
        if k not in chosen:
            chosen[k] = doc["items"][k]
            todo.extend(chosen[k]["refs"])
    return {"draft": doc["draft"], "source": doc["source"], "items": chosen}


RESTRICTED = re.compile(
    r"仅内部|内部专用|禁止外发|内部可见|internal[- ]only|confidential", re.IGNORECASE
)


def screen(text, forbidden):
    value = unescape(unquote(text))

    def normalized(s):
        return "".join(unicodedata.normalize("NFKC", s).casefold().split())

    folded = normalized(value)
    if RESTRICTED.search(value) or any(
        normalized(token) in folded for token in forbidden
    ):
        raise ValueError("受限内容未清除，停止生成")


def select(doc, audience, policy):
    if not isinstance(policy, dict) or audience not in ("review", "external"):
        raise ValueError("缺少接收范围")
    if any(
        policy.get(k) != v
        for k, v in (
            ("audience", audience),
            ("draft", doc["draft"]),
            ("source", doc["source"]),
        )
    ):
        raise ValueError("接收范围、稿件或原文已变化")
    keys = policy.get("items")
    denied = policy.get("forbidden")
    title = policy.get("title")
    for values in (keys, denied):
        if (
            not isinstance(values, list)
            or not values
            or not all(isinstance(v, str) and v.strip() for v in values)
        ):
            raise ValueError("需提供批准条目及受限值核查清单")
    if (
        not isinstance(title, str)
        or not title.strip()
        or len(title.splitlines()) != 1
        or len(set(keys)) != len(keys)
    ):
        raise ValueError("交付标题或条目无效")
    parts = ["# " + title.strip()]
    for key in keys:
        row = doc["items"].get(key)
        if not row or not set(row["refs"]) <= set(keys):
            raise ValueError("批准范围缺项或引用越界")
        parts.append(f"## {key} {row['title']}\n\n{row['body']}")
    text = "\n\n".join(parts) + "\n"
    screen(text + "\n" + doc["draft"], denied)
    return text


def inspect_bundle(folder, formats, forbidden):
    expected = {"source.md", "reader.html", "index.json", "bridge.woff2", "OFL.txt"} | {
        "requirements." + f for f in formats
    }
    if {f.name for f in folder.iterdir()} != expected:
        raise ValueError("派生包出现未核准的文件")
    for f in folder.iterdir():
        if f.is_symlink() or not f.is_file():
            raise ValueError("不允许外部引用")
        if f.name in ("bridge.woff2", "OFL.txt"):
            if f.read_bytes() != (ASSETS / "handoff" / f.name).read_bytes():
                raise ValueError("字体或许可不一致")
        elif f.suffix == ".docx":
            with ZipFile(f) as archive:
                for name in archive.namelist():
                    screen(name, forbidden)
                    if not name.endswith((".xml", ".rels")) or "comments" in name:
                        raise ValueError("非预期文档附件或批注")
                    raw = archive.read(name).decode()
                    screen(raw, forbidden)
                    screen("".join(ElementTree.fromstring(raw).itertext()), forbidden)
        elif f.suffix == ".pdf":
            for cmd in (
                ["pdftotext", str(f), "-"],
                ["pdfinfo", str(f)],
                ["pdfinfo", "-meta", str(f)],
                ["pdfinfo", "-url", str(f)],
            ):
                value = subprocess.run(
                    cmd, check=True, capture_output=True, text=True, timeout=30
                ).stdout
                if cmd[0] == "pdftotext" and not value.strip():
                    raise ValueError("无法核验 PDF 正文")
                screen(value, forbidden)
        else:
            screen(f.read_text(), forbidden)


def publish(source, draft, out, *, formats=(), approved=(), audience=None, policy=None):
    original = parse(source, draft)
    scoped = audience in ("external", "review")
    if not scoped and (policy is not None or audience not in (None, "internal")):
        raise ValueError("接收范围无效")
    if audience is None and RESTRICTED.search(source.read_text()):
        raise ValueError("受限稿件须明确内部用途或提供裁剪范围")
    selected = select(original, audience, policy) if scoped else None
    if not set(formats) <= set(approved) or not set(formats) <= {"pdf", "docx"}:
        raise ValueError("导出用途未获核准")
    if out.exists() or out.is_symlink():
        raise ValueError("请使用新的派生目录")
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        tmp = Path(folder)
        if scoped:
            (tmp / "source.md").write_text(selected)
        else:
            shutil.copyfile(source, tmp / "source.md")
        doc = parse(tmp / "source.md", draft)
        if not scoped and doc != original:
            raise ValueError("原文已改变")
        if scoped and list(doc["items"]) != policy["items"]:
            raise ValueError("派生范围不符")
        body = json.dumps(doc, ensure_ascii=False).replace("<", "\\u003c")
        page = (ASSETS / "product/reader.html").read_text().replace("__DATA__", body)
        for name in ("bridge.woff2", "OFL.txt"):
            shutil.copyfile(ASSETS / "handoff" / name, tmp / name)
        (tmp / "index.json").write_text(body)
        (tmp / "reader.html").write_text(page)

        if "docx" in formats:
            with tempfile.TemporaryDirectory() as scratch:
                base = Path(scratch)
                filename = base / "requirements.html"
                filename.write_text(
                    '<html><head><meta charset="UTF-8"></head><body><h1>'
                    + escape(doc["title"])
                    + "</h1><p>"
                    + escape(doc["intro"])
                    + "</p>"
                    + "".join(
                        "<h2>"
                        + k
                        + " "
                        + escape(v["title"])
                        + "</h2><p>"
                        + escape(v["body"]).replace("\n", "<br>")
                        + "</p>"
                        for k, v in doc["items"].items()
                    )
                    + "</body></html>"
                )
                office = (
                    shutil.which("soffice")
                    or "/Applications/LibreOffice.app/Contents/MacOS/soffice"
                )
                subprocess.run(
                    [
                        office,
                        "-env:UserInstallation=" + (base / "profile").as_uri(),
                        "--headless",
                        "--convert-to",
                        "docx:Office Open XML Text",
                        "--outdir",
                        str(tmp),
                        str(filename),
                    ],
                    check=True,
                    timeout=60,
                    capture_output=True,
                )
        if "pdf" in formats:
            chrome = (
                shutil.which("google-chrome")
                or shutil.which("chromium")
                or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
            )
            with tempfile.TemporaryDirectory() as profile:
                subprocess.run(
                    [
                        chrome,
                        "--headless",
                        "--disable-background-networking",
                        "--no-pdf-header-footer",
                        "--user-data-dir=" + profile,
                        "--print-to-pdf=" + str(tmp.resolve() / "requirements.pdf"),
                        (tmp / "reader.html").resolve().as_uri(),
                    ],
                    check=True,
                    timeout=60,
                    capture_output=True,
                )
        for fmt in formats:
            if not (tmp / ("requirements." + fmt)).stat().st_size:
                raise ValueError("空导出")
        if parse(tmp / "source.md", draft) != doc or parse(source, draft) != original:
            raise ValueError("生成期间原文变化")
        if scoped:
            inspect_bundle(tmp, formats, policy["forbidden"])
        tmp.rename(out)
    return doc["source"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("draft")
    cli.add_argument("--id")
    cli.add_argument("--out", type=Path)
    cli.add_argument(
        "--approved-export", action="append", choices=["docx", "pdf"], default=[]
    )
    cli.add_argument("--audience", choices=["internal", "review", "external"])
    cli.add_argument("--policy", type=Path)
    args = cli.parse_args()
    if not args.out and (args.policy or args.audience or args.approved_export):
        cli.error("交付参数必须指定输出目录")
    if args.out:
        print(
            publish(
                args.source,
                args.draft,
                args.out,
                audience=args.audience,
                policy=json.loads(args.policy.read_text()) if args.policy else None,
                formats=args.approved_export,
                approved=args.approved_export,
            )
        )
    else:
        data = parse(args.source, args.draft)
        print(
            json.dumps(lookup(data, args.id) if args.id else data, ensure_ascii=False)
        )
