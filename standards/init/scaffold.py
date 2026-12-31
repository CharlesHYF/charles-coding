"""生成新工程的独立基线，已有目录一律只读。
创建日期：2026-12-14
修改日期：2026-12-15
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

STACKS = [
    "skill",
    "toolkit",
    "python-cli",
    "static",
    "go",
    "gin",
    "fastapi",
    "rust-cli",
    "rust-service",
    "node",
    "vue",
    "react",
    "next",
    "java",
    "kotlin",
    "android",
]


def sources(stack, name):
    files = {}
    setup = "python3 --version"
    build = "python3 scripts/check.py"
    test = "python3 -m unittest discover -s tests"
    dev = build
    if stack in ("skill", "toolkit"):
        for role in (
            [name] if stack == "skill" else [name + "-create", name + "-review"]
        ):
            root = ("skills/" if stack == "toolkit" else "") + role + "/"
            files[root + "SKILL.md"] = (
                f"---\nname: {role}\ndescription: {'检查' if role.endswith('-review') else '整理'} {name} 的输入与输出。\n---\n\n按[输入规则](references/input.md)核对用户材料。调用 scripts/check.py 读取标准输入，报告非空行数。\n"
            )
            files[root + "references/input.md"] = (
                "只处理用户提供的文本。缺输入时请求材料，不编造记录。"
            )
            files[root + "scripts/check.py"] = (
                "import sys\nprint(sum(bool(line.strip()) for line in sys.stdin))"
            )
        files["tests/test_entry.py"] = """import unittest,subprocess,sys
from pathlib import Path
class Check(unittest.TestCase):
    def test_install(self):
        entries=list(Path(".").glob("*/SKILL.md"))+list(Path(".").glob("skills/*/SKILL.md"))
        self.assertTrue(entries)
        for entry in entries:
            self.assertIn("name: "+entry.parent.name,entry.read_text())
            self.assertTrue((entry.parent/"references/input.md").is_file())
            self.assertEqual(subprocess.check_output([sys.executable,entry.parent/"scripts/check.py"],input=b"one\\n\\ntwo").strip(),b"2")"""
    elif stack == "python-cli":
        files["main.py"] = (
            'import argparse\ncli=argparse.ArgumentParser()\ncli.add_argument("name")\nprint("Hello",cli.parse_args().name)'
        )
        build = "python3 -m py_compile main.py"
        dev = "python3 main.py World"
        files["tests/test_cli.py"] = """import sys,subprocess,unittest
class Check(unittest.TestCase):
    def test_args(self):
        cmd=[sys.executable,"main.py"]
        self.assertEqual(subprocess.check_output(cmd+["World"]),b"Hello World\\n")
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)"""
    elif stack == "static":
        files.update(
            {
                "index.html": '<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>计数</title><link rel="stylesheet" href="main.css"><button>0</button><script src="main.js"></script></html>',
                "main.css": "body{margin:0}button{box-sizing:border-box;margin:20vh 35vw;width:30vw;padding:2rem;font-size:2rem}",
                "main.js": "const b=document.querySelector('button');b.onclick=()=>b.textContent=Number(b.textContent)+1;",
            }
        )
        files["test.cjs"] = (
            "const vm=require('node:vm'),assert=require('node:assert/strict');const b={textContent:0};vm.runInNewContext(require('fs').readFileSync('main.js','utf8'),{document:{querySelector:()=>b}});b.onclick();assert.equal(b.textContent,1)"
        )
        test = "node --test test.cjs"
        build = "node --check main.js"
        dev = "python3 -m http.server 8000 --bind 127.0.0.1"
    elif stack in ("go", "gin"):
        gin = stack == "gin"
        setup = (
            "if test -f go.sum; then go mod download && go mod verify; else go mod tidy; fi"
            if gin
            else "go version"
        )
        files["go.mod"] = (
            "module example.com/"
            + name
            + "\n\ngo 1.24\n"
            + ("require github.com/gin-gonic/gin v1.11.0" if gin else "")
        )
        files["main.go"] = (
            'package main\nimport ("net/http";"log";"os"'
            + (';"github.com/gin-gonic/gin"' if gin else "")
            + ")\nfunc handler() http.Handler {"
            + (
                'm:=gin.New();m.GET("/health",func(c *gin.Context){c.String(200,"ok")})'
                if gin
                else 'm:=http.NewServeMux();m.HandleFunc("GET /health",func(w http.ResponseWriter,r *http.Request){w.Write([]byte("ok"))})'
            )
            + ';return m}\nfunc main(){p:=os.Getenv("PORT");if p==""{p="8080"};log.Fatal(http.ListenAndServe("127.0.0.1:"+p,handler()))}'
        )
        files["main_test.go"] = (
            'package main\nimport ("testing";"net/http/httptest")\nfunc TestStatus(t *testing.T){for path,code:=range map[string]int{"/health":200,"/missing":404}{w:=httptest.NewRecorder();handler().ServeHTTP(w,httptest.NewRequest("GET",path,nil));if w.Code!=code{t.Fatal(path)}}}'
        )
        build = "go build -o app ."
        test = "go test -count=1 ./..."
        dev = "go run ."
    elif stack == "fastapi":
        files["requirements.txt"] = """annotated-doc==0.0.7
annotated-types==0.8.0
anyio==4.16.0
certifi==2026.11.20
click==8.5.1
fastapi==0.168.0
h11==0.16.0
httpcore==1.0.9
httpx==0.29.0
idna==3.22
opentelemetry-api==1.46.1
pydantic==2.14.4
pydantic_core==2.50.5
starlette==1.10.0
typing-inspection==0.4.5
typing_extensions==4.16.0
uvicorn==0.57.0"""
        files["main.py"] = (
            'from fastapi import FastAPI\napp=FastAPI()\n@app.get("/health")\ndef health(): return {"status":"ok"}'
        )
        files["tests/test_api.py"] = """import unittest
from fastapi.testclient import TestClient
from main import app
class API(unittest.TestCase):
    def test_health(self):
        with TestClient(app) as c:
            self.assertEqual(c.get("/health").json(),{"status":"ok"})
            self.assertEqual(c.get("/missing").status_code,404)"""
        setup = "python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt"
        test = ".venv/bin/python -m unittest discover -s tests"
        dev = ".venv/bin/python -m uvicorn main:app"
        build = ".venv/bin/python -m py_compile main.py"
    elif stack.startswith("rust-"):
        files["Cargo.toml"] = f'[package]\nname="{name}"\nedition="2021"'
        files["src/main.rs"] = (
            """fn greet(who:&str)->String {format!("Hello {who}")}
fn main(){let a:Vec<_>=std::env::args().collect();if a.len()!=2{std::process::exit(2)}println!("{}",greet(&a[1]));}
#[test] fn greeting(){assert_eq!(greet("World"),"Hello World");}"""
            if stack == "rust-cli"
            else r"""use std::{io::{Read,Write},net::TcpListener};
fn status(s:&str)->&str{if s.starts_with("GET /health "){ "200 OK" }else{"404 Not Found"}}
fn main()->std::io::Result<()>{
    let port=std::env::var("PORT").unwrap_or("8080".into());
    for stream in TcpListener::bind(format!("127.0.0.1:{port}"))?.incoming(){
        let mut client=stream?;let mut buf=[0;4096];
        client.set_read_timeout(Some(std::time::Duration::from_secs(3)))?;
        if let Ok(n)=client.read(&mut buf){let s=status(&String::from_utf8_lossy(&buf[..n])).to_owned();
        let _=write!(client,"HTTP/1.1 {s}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{s}",s.len());}
    } Ok(())
}
#[test] fn health(){assert_eq!(status("GET /health HTTP/1.1"),"200 OK");assert_eq!(status("GET /x HTTP/1.1"),"404 Not Found");}"""
        )
        setup = "test -f Cargo.lock || cargo generate-lockfile"
        build = "cargo build --locked"
        test = "cargo test --locked"
        dev = "cargo run" + (" -- World" if stack == "rust-cli" else "")
    elif stack in ("node", "react", "vue", "next"):
        deps = {"react": "19.3.1", "react-dom": "19.3.1"}
        commands = {"dev": "vite", "build": "vite build"}
        if stack == "node":
            deps = {"@types/node": "26.6.5", "typescript": "6.0.3"}
            commands = {
                "dev": "node server.ts",
                "build": "tsc server.ts --target es2022 --module nodenext --types node --outDir dist",
            }
            files["server.ts"] = """import {createServer} from 'node:http';
export const server=createServer((req,res)=>{const ok=req.url==='/health';res.writeHead(ok?200:404);res.end(ok?'ok':'missing')});
if(!process.env.TEST_ONLY)server.listen(Number(process.env.PORT||8080),'127.0.0.1');"""
            files[
                "test.mjs"
            ] = """import assert from 'node:assert/strict';import {test} from 'node:test';
test('health',async t=>{process.env.TEST_ONLY='1';const {server}=await import('./dist/server.js');await new Promise(r=>server.listen(0,'127.0.0.1',r));t.after(()=>server.close());const url='http://127.0.0.1:'+server.address().port;assert.equal((await fetch(url+'/health')).status,200);assert.equal((await fetch(url+'/unknown')).status,404)})"""
        else:
            react = """import React,{useState} from 'react';
export default function Home(){const [n,set]=useState(0);return <button onClick={()=>set(n+1)}>{n}</button>}"""
            if stack == "next":
                deps["next"] = "16.5.1"
                commands = {
                    "dev": "next dev",
                    "build": "next build",
                    "start": "next start",
                }
                files["pages/index.jsx"] = react
            else:
                if stack == "vue":
                    deps = {"vue": "3.5.47"}
                    files["main.js"] = (
                        "import {createApp,h,ref} from 'vue';createApp({setup(){const n=ref(0);return ()=>h('button',{onClick:()=>n.value++},String(n.value))}}).mount('#app')"
                    )
                else:
                    files["main.jsx"] = (
                        react
                        + "\nimport {createRoot} from 'react-dom/client';createRoot(document.getElementById('app')).render(<Home/>);"
                    )
                deps["vite"] = "8.3.8"
                files["index.html"] = (
                    '<meta charset="utf-8"><div id="app"></div><script type="module" src="/main.'
                    + ("js" if stack == "vue" else "jsx")
                    + '"></script>'
                )
            deps["playwright"] = "1.65.1"
            files["test.mjs"] = (
                """import {test} from 'node:test';import assert from 'node:assert/strict';import {chromium} from 'playwright';import {spawn} from 'node:child_process';
test('click',async t=>{const port=process.env.TEST_PORT||'4173';const server=spawn('node_modules/.bin/"""
                + ("next" if stack == "next" else "vite")
                + "',"
                + (
                    "['start','-p',port,'-H','127.0.0.1']"
                    if stack == "next"
                    else "['preview','--port',port,'--strictPort','--host','127.0.0.1']"
                )
                + """);t.after(()=>server.kill());const browser=await chromium.launch({executablePath:process.env.CHROME_BIN});t.after(()=>browser.close());const page=await browser.newPage();for(let i=0;i<60;i++){if(server.exitCode!==null)throw Error('server exited');try{await page.goto('http://127.0.0.1:'+port);break}catch{await page.waitForTimeout(150)}}const button=page.locator('button');await button.click();await page.waitForFunction(()=>document.querySelector('button').textContent==='1');assert.equal(await button.textContent(),'1')})"""
            )
        files["package.json"] = json.dumps(
            {
                "name": name,
                "private": True,
                "type": "module",
                "scripts": {**commands, "test": "node --test test.mjs"},
                "dependencies": deps,
            },
            indent=2,
        )
        setup = "if test -f package-lock.json; then npm ci; else npm install; fi"
        test = "npm test"
        dev = "npm run dev"
        build = "npm run build"
    elif stack in ("java", "kotlin"):
        kotlin = stack == "kotlin"
        lang = "kotlin" if kotlin else "java"
        suffix = "kt" if kotlin else "java"
        files["pom.xml"] = (
            """<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion><parent><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-parent</artifactId><version>4.1.2</version></parent><groupId>demo</groupId><artifactId>"""
            + name
            + """</artifactId><version>working</version><properties><java.version>21</java.version></properties><dependencies>"""
            + "".join(
                "<dependency><groupId>"
                + g
                + "</groupId><artifactId>"
                + a
                + "</artifactId></dependency>"
                for g, a in [
                    ("org.springframework.boot", "spring-boot-starter-web"),
                    ("org.springframework.boot", "spring-boot-starter-test"),
                ]
                + (
                    [
                        ("org.jetbrains.kotlin", "kotlin-reflect"),
                        ("org.jetbrains.kotlin", "kotlin-stdlib"),
                    ]
                    if kotlin
                    else []
                )
            )
            + """</dependencies><build>"""
            + (
                """<sourceDirectory>src/main/kotlin</sourceDirectory><testSourceDirectory>src/test/kotlin</testSourceDirectory>"""
                if kotlin
                else ""
            )
            + """<plugins><plugin><groupId>org.springframework.boot</groupId><artifactId>spring-boot-maven-plugin</artifactId></plugin>"""
            + (
                """<plugin><groupId>org.jetbrains.kotlin</groupId><artifactId>kotlin-maven-plugin</artifactId><extensions>true</extensions></plugin>"""
                if kotlin
                else ""
            )
            + """</plugins></build></project>"""
        )
        files[f"src/main/{lang}/demo/App.{suffix}"] = (
            """package demo
import org.springframework.boot.autoconfigure.SpringBootApplication
import org.springframework.boot.runApplication
import org.springframework.web.bind.annotation.*
@SpringBootApplication(proxyBeanMethods=false)
@RestController
class App { @GetMapping("/health") fun health()="ok" }
fun main(args:Array<String>){runApplication<App>(*args)}"""
            if kotlin
            else """package demo;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.*;
@SpringBootApplication @RestController public class App {
    public static void main(String[] args){ SpringApplication.run(App.class,args); }
    @GetMapping("/health") public String health(){return "ok";}
}"""
        )
        files[f"src/test/{lang}/demo/AppTest.{suffix}"] = (
            "package demo; import org.junit.jupiter.api.Test; import org.junit.jupiter.api.Assertions;\n"
            + (
                'class AppTest { @Test fun check(){Assertions.assertEquals("ok",App().health())} }'
                if kotlin
                else 'class AppTest { @Test void check(){Assertions.assertEquals("ok",new App().health());} }'
            )
        )
        setup = "mvn -v"
        build = "mvn package"
        test = "mvn -DfailIfNoTests=true test"
        dev = "mvn spring-boot:run"
    else:
        files["settings.gradle.kts"] = (
            'pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }\ndependencyResolutionManagement { repositories { google(); mavenCentral() } }\nrootProject.name="'
            + name
            + '"'
        )
        files["build.gradle.kts"] = (
            'plugins { id("com.android.application") version "8.9.1"; kotlin("android") version "2.1.20" }\nandroid { namespace="demo.app"; compileSdk=35; defaultConfig { applicationId="demo.app"; minSdk=26; targetSdk=35 } }\ndependencies { testImplementation("junit:junit:4.13.2") }'
        )
        files["src/main/AndroidManifest.xml"] = (
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application android:label="Demo"><activity android:name=".MainActivity" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>'
        )
        files["src/main/java/demo/app/MainActivity.kt"] = (
            'package demo.app\nfun greeting()="Hello"\nclass MainActivity:android.app.Activity(){override fun onCreate(state:android.os.Bundle?){super.onCreate(state); setContentView(android.widget.TextView(this).apply{text=greeting()})}}'
        )
        files["src/test/java/demo/app/ViewTest.kt"] = (
            'package demo.app\nclass ViewTest { @org.junit.Test fun showsGreeting(){ org.junit.Assert.assertEquals("Hello",greeting()) } }'
        )
        setup = "gradle --version"
        dev = "gradle installDebug && adb shell am start -n demo.app/.MainActivity"
        build = "gradle assembleDebug"
        test = "gradle testDebugUnitTest"
    return files, setup, dev, build, test


def project_readme(name: str, stack: str) -> str:
    """生成可离线理解的首页，未确定仓库、许可证及版本时不宣称其状态"""
    badge = stack.replace("-", "--")
    return f"""<h1 align="center">{name}</h1>
<p align="center">基于 {stack} 的工程</p>
<div align="center">

![{stack}](https://img.shields.io/badge/stack-{badge}-285566) ![Python](https://img.shields.io/badge/Python-3.10%2B-376996)

</div>

## 简介
本工程提供 {stack} 的最小可运行示例。使用 Make 统一准备依赖、启动和验证。

## 快速开始
先安装 Git、Make、Python 3.10 以上版本和本栈工具链，在仓库根目录执行下列命令。

```sh
make setup
make verify
make dev
```

## 使用
运行 `make help` 查看入口。仅在获准后用 `git config core.hooksPath .githooks` 注册钩子。

## 开发
依赖安装完成后核验并提交锁文件。运行 `make lint` 检查项目文件与首页，交付前运行 `make verify`。运行 `make format` 处理受管源码的换行和文件尾空白，Go、Rust 另用原生格式化工具。
"""


def scaffold(target, stack, name, ci=False, docker=False):
    if not re.fullmatch("[a-z][a-z0-9-]{1,48}", name) or stack not in STACKS:
        raise ValueError("名称或技术栈无效")
    files, setup, dev, build, test = sources(stack, name)
    files.update(
        {
            "AGENTS.md": f"""# {name} 项目约定
本项目采用 {stack}。先确认范围与权限，检查已有改动，用简体中文说明风险与结果，只改获准文件，保留用户内容，禁止提交凭据。
## 开发
- 新功能先编写 docs/modules/ 下的模块文档并通过评审。修复、小改和等价重构在提交说明豁免原因。
- 标识符按语言惯例表达职责。分开入口、业务规则和外部访问，避免跨层绕过校验。文件头用中文说明职责、创建与修改日期，历史日期不可编造。
- 使用 UTF-8、LF 和 ASCII 直引号，不使用 Unicode 破折号或表情。Markdown 标题后紧接正文，不用水平分割线。
- 复杂界面先评估引导。前端变更按项目确认的排版协议执行只读检查和渲染复验，记录未能自动核实的条目。迭代只跑相关测试，最终交付实跑全量。
- 正式发版使用 vX.Y.Z，功能增次版本，修复增修订号。修改时同步各语言 README、框架及运行时版本，未发版不预填新版本。
## 验证与提交
- make setup 准备工具，make dev 启动，make build 构建，make test 实跑测试。交付前 make verify 全部通过，失败和未验证项如实报告。
- 本地使用 agents/feature/ 分支，保留且不推送同名分支。获准后推送 feature/ 并开 PR，禁止直推默认分支。只用 Charles 本人署名。默认单 Agent，CI 通过后等待手动 Squash Merge。
""",
            "README.md": project_readme(name, stack),
            "scripts/check_docs.py": (
                Path(__file__).parent.parent / "coding/check_docs.py"
            ).read_text(encoding="utf-8"),
            ".gitignore": ".env\n.env.*\n!.env.example\n!.env.*.example\n.venv/\n__pycache__/\n*.pyc\n.DS_Store\n.idea/\n.vscode/\n.charles/local.yaml\n.charles/cache/\n.charles/backups/\n.charles/runs/\nnode_modules/\n.next/\n.gradle/\nvolumes/\n*.log\n/target/\n/dist/\n/build/\n/app",
            ".editorconfig": "root = true\n[*]\ncharset = utf-8\nend_of_line = lf\ninsert_final_newline = true\n[*.{vue,tsx,jsx,ts,js,css,html}]\nindent_style = tab\nindent_size = 2",
            ".gitattributes": "* text=auto eol=lf",
            ".githooks/commit-msg": r"""#!/usr/bin/env python3
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text(encoding="utf-8")
subject = text.partition("\n")[0]
match = re.fullmatch(r"(?:feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(?:\([^()\r\n]+\))?!?: (.+)", subject)
if not match or not re.search(r"[\u3400-\u9fff]", match[1]):
    sys.exit("提交首行需要规范类型和中文摘要")
for line in text.splitlines():
    if re.match(r"\s*co-authored-by\s*:", line, re.I) and re.search(
        r"chatgpt|openai|claude|copilot|codex|gemini|cursor|anthropic|deepseek|\b(?:ai|bot)\b|\[bot\]", line, re.I
    ):
        sys.exit("禁止 AI 联合署名")
""",
            ".githooks/pre-push": """#!/bin/sh
set -eu
remote=${1:?缺少远端名称}
head=$(git rev-parse HEAD)
default=$(git symbolic-ref -q "refs/remotes/$remote/HEAD" || :)
prefix="refs/remotes/$remote/"
case "$default" in
  "$prefix"*) default=${default#"$prefix"} ;;
  '') default=$(git config --get charles.defaultBranch || :) ;;
  *) exit 1 ;;
esac
git check-ref-format "refs/heads/$default" || exit 1
seen=no
while read -r _ sha target _; do
  case "$target" in
    "refs/heads/$default"|refs/heads/agents/feature/*) exit 1 ;;
    refs/heads/feature/?*) ;;
    *) exit 1 ;;
  esac
  test "$sha" = "$head" || exit 1
  seen=yes
done
test "$seen" = yes || exit 1
test -z "$(git status --porcelain)" || exit 1
make verify
test "$head" = "$(git rev-parse HEAD)"
test -z "$(git status --porcelain)"
""",
            "scripts/check.py": """import pathlib,ast,sys,subprocess
root=pathlib.Path(".")
for name in ("README.md","AGENTS.md","Makefile",".charles/project.yaml","scripts/test.sh"):
    if not (root/name).read_text().strip():sys.exit(name)
for f in [*root.glob("*.py"),*root.glob("scripts/*.py"),*root.glob("tests/*.py")]:
    ast.parse(f.read_text())
docs = ["README.md", "AGENTS.md"]
if (root/"README.en.md").exists():
    docs.append("README.en.md")
subprocess.run([sys.executable, "scripts/check_docs.py", "--root", ".", "--readme", *docs], check=True)
""",
            "scripts/format.py": r"""from pathlib import Path
import json
import subprocess

root = Path.cwd()
for name in json.loads(Path(".charles/managed.yaml").read_text()):
    file = root / name
    if file.suffix not in (".py",".js",".ts",".jsx",".tsx",".vue",".mjs",".cjs",".css",".go",".rs",".java",".kt",".html",".json",".kts"):
        continue
    if not file.is_relative_to(root) or ".." in file.parts or file.resolve()!=file or file.stat().st_nlink!=1:
        raise ValueError(name)
    data = file.read_bytes()
    text = data.decode().replace("\r\n","\n")
    if file.suffix in (".go",".rs"):
        command = ["gofmt"] if file.suffix==".go" else ["rustfmt","--edition","2021"]
        text = subprocess.run(command,input=text,text=True,capture_output=True,check=True,timeout=30).stdout
    result = (text.rstrip()+"\n").encode()
    if result!=data:
        file.write_bytes(result)
""",
            "scripts/setup.sh": "#!/bin/sh\nset -eu\n" + setup,
            "scripts/test.sh": "#!/bin/sh\nset -eu\n" + test,
            "scripts/verify.sh": '#!/bin/sh\nset -eu\nresult=0\nfor task in lint build test; do make "$task" || result=1; done\nexit "$result"',
            "Makefile": ".PHONY: help setup build test dev lint lint-all format verify ci clean\nhelp:\n\t@echo 'make setup dev build test lint lint-all format verify ci clean'\nsetup:\n\tsh scripts/setup.sh\nbuild:\n\t"
            + build
            + "\ntest:\n\tsh scripts/test.sh\ndev:\n\t"
            + dev
            + """\nlint:
	python3 scripts/check.py
lint-all: lint
	git diff --check
format:
	python3 scripts/format.py
verify ci:
	sh scripts/verify.sh
clean:
	python3 -c 'from pathlib import Path; [p.unlink() for p in Path("__pycache__").glob("*.pyc") if not p.is_symlink()]'
""",
        }
    )
    cache = None
    if ci:
        files[".github/pull_request_template.md"] = (
            "## 目标与范围\n<!-- 说明需求、影响和排除范围 -->\n\n## 验证及证据\n<!-- 填写命令、结果与缺口 -->\n\n## 风险与回退\n<!-- 说明风险及恢复步骤 -->"
        )
        cache = {
            "node": "~/.npm",
            "react": "~/.npm",
            "vue": "~/.npm",
            "next": "~/.npm",
            "java": "~/.m2/repository",
            "kotlin": "~/.m2/repository",
            "fastapi": "~/.cache/pip",
            "gin": "~/go/pkg/mod",
            "go": "~/.cache/go-build",
            "rust-service": "~/.cargo/registry",
            "rust-cli": "~/.cargo/registry",
            "android": "~/.gradle/caches/modules-2",
        }.get(stack)
        files[".github/workflows/ci.yml"] = (
            """name: checks
on:
  push:
  pull_request:
  workflow_dispatch:
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
permissions:
  contents: read
jobs:
  verify:
    name: ci
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v6
        with:
          persist-credentials: false
"""
            + (
                """      - uses: actions/setup-python@v6
        with:
          python-version: "3.13"
"""
                if stack in ("python-cli", "fastapi")
                else ""
            )
            + (
                """      - uses: actions/setup-node@v6
        with:
          node-version: 24
"""
                if stack in ("node", "react", "vue", "next")
                else ""
            )
            + (
                """      - uses: actions/setup-java@v5
        with:
          distribution: temurin
          java-version: 21
"""
                if stack in ("java", "kotlin")
                else ""
            )
            + (
                """      - uses: actions/cache@v5
        with:
          path: """
                + cache
                + """
          key: ${{ runner.os }}-${{ runner.arch }}-"""
                + stack
                + """-${{ hashFiles('**/*.lock','**/package-lock.json','**/requirements.txt','**/go.sum','**/go.mod','**/Cargo.toml','**/package.json','**/pom.xml','**/*.gradle.kts','scripts/setup.sh') }}
"""
                if cache
                else ""
            )
            + """      - run: make setup
"""
            + (
                "      - run: npx playwright install --with-deps chromium\n"
                if stack in ("vue", "next", "react")
                else ""
            )
            + "      - run: make ci"
        )
    if docker:
        files["compose.yaml"] = """services:
  cache:
    image: redis:7-alpine
    restart: unless-stopped
    environment:
      TZ: Asia/Shanghai
    volumes:
      - ./volumes/${APP_ENV:-dev}/${INSTANCE:-default}/cache:/data
    logging:
      options: {max-size: 10m, max-file: "3"}
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 5
  probe:
    profiles: ["test"]
    image: redis:7-alpine
    restart: "no"
    depends_on:
      cache:
        condition: service_healthy
    command: ["redis-cli", "-h", "cache", "ping"]"""
        files[".env.example"] = "APP_ENV=dev\nINSTANCE=default"
    kind = (
        "cli"
        if stack.endswith("-cli")
        else "web"
        if stack in {"react", "vue", "next", "static"}
        else stack
        if stack in {"skill", "toolkit", "android"}
        else "service"
    )
    files[".charles/project.yaml"] = json.dumps(
        {
            "name": name,
            "stack": stack,
            "kind": kind,
            "defaultBranch": "main",
            "mergeStrategy": "squash",
            "ci": ci,
            "cache": cache,
            "dockerCache": docker,
        },
        indent=2,
    )
    target.mkdir()
    for key, text in files.items():
        path = target / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text.rstrip() + "\n")
        if key.endswith(".sh") or key.startswith(".githooks/"):
            path.chmod(0o755)
    (target / ".charles/managed.yaml").write_text(
        json.dumps(
            {k: hashlib.sha256((target / k).read_bytes()).hexdigest() for k in files},
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("target", type=Path)
    p.add_argument("stack", choices=STACKS)
    p.add_argument("--name", default="demo")
    p.add_argument("--ci", action="store_true")
    p.add_argument("--docker-cache", action="store_true")
    a = p.parse_args()
    try:
        scaffold(a.target, a.stack, a.name, a.ci, a.docker_cache)
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
