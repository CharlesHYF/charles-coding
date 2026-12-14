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
from html import escape
from pathlib import Path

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


def publish(source, draft, out, *, formats=(), approved=()):
    doc = parse(source, draft)
    if not set(formats) <= set(approved) or not set(formats) <= {"pdf", "docx"}:
        raise ValueError("导出用途未获核准")
    if out.exists() or out.is_symlink():
        raise ValueError("请使用新的派生目录")
    body = json.dumps(doc, ensure_ascii=False).replace("<", "\\u003c")
    page = (ASSETS / "product/reader.html").read_text().replace("__DATA__", body)
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        tmp = Path(folder)
        for name in ("bridge.woff2", "OFL.txt"):
            shutil.copyfile(ASSETS / "handoff" / name, tmp / name)
        (tmp / "index.json").write_text(body)
        (tmp / "reader.html").write_text(page)
        shutil.copyfile(source, tmp / "source.md")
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
        if parse(tmp / "source.md", draft) != doc or parse(source, draft) != doc:
            raise ValueError("生成期间原文变化")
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
    args = cli.parse_args()
    if args.out:
        print(
            publish(
                args.source,
                args.draft,
                args.out,
                formats=args.approved_export,
                approved=args.approved_export,
            )
        )
    else:
        data = parse(args.source, args.draft)
        print(
            json.dumps(lookup(data, args.id) if args.id else data, ensure_ascii=False)
        )
