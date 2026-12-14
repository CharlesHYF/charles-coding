# -*- coding: utf-8 -*-
"""
编排引擎的基础能力：命令执行、git 操作、角色模型配置、规范原文抽取与提示词渲染
创建日期：2026-12-01
修改日期：2026-12-02
"""

import datetime
import os
import pathlib
import re
import subprocess
from typing import Any

TEAM_DIR = pathlib.Path(__file__).resolve().parent
NOTES_REF = "refs/notes/charles-coding-verify"
STATE_DIR_NAME = ".charles-coding"
# 验证者写探测测试的目录，与 roles/verifier.md 一致
PROBE_DIR_NAME = "verify_probe"

# 角色模型默认值，与 skill 目录下 models.md 保持一致
DEFAULT_MODELS: dict[str, str] = {
    "captain": "opus high",
    "coder": "sonnet high",
    "verifier": "opus high",
    "reviewer": "opus high",
}

# 变更类型到 playbook 文件名的映射
PLAYBOOK_FILES: dict[str, str] = {
    "new-feature": "new-feature.md",
    "bugfix": "bugfix.md",
    "refactor": "refactor.md",
}

# 文件扩展名到语言规范文件的映射
LANGUAGE_FILES: dict[str, str] = {
    ".java": "java.md",
    ".kt": "kotlin.md",
    ".kts": "kotlin.md",
    ".py": "python.md",
    ".go": "go.md",
    ".rs": "rust.md",
    ".ts": "javascript-typescript.md",
    ".tsx": "javascript-typescript.md",
    ".js": "javascript-typescript.md",
    ".jsx": "javascript-typescript.md",
    ".vue": "javascript-typescript.md",
    ".html": "html-css.md",
    ".css": "html-css.md",
    ".scss": "html-css.md",
    ".sql": "sql.md",
}


def now_iso() -> str:
    """
    返回当前 UTC 时间的 ISO 字符串
    """
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_cmd(args: list[str] | str, cwd: pathlib.Path, timeout: float | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """
    执行命令并捕获输出；传字符串时走 shell
    """
    use_shell = isinstance(args, str)
    return subprocess.run(args, cwd=cwd, shell=use_shell, capture_output=True, text=True, timeout=timeout, env=env)


def git(cwd: pathlib.Path, *args: str, check: bool = True) -> str:
    """
    执行 git 子命令，返回去掉首尾空白的标准输出；check 为真时失败抛异常
    """
    proc = run_cmd(["git", *args], cwd)
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败：{proc.stderr.strip()[-600:]}")
    return proc.stdout.strip()


def tail(text: str, lines: int = 60) -> str:
    """
    截取文本末尾若干行
    """
    return "\n".join(text.splitlines()[-lines:])


def skill_dir() -> pathlib.Path:
    """
    定位 charles-coding skill 目录：安装后 tools 位于 skill 目录内，开发仓里 tools 位于仓库根目录
    """
    installed = TEAM_DIR.parent.parent
    if (installed / "roles").is_dir():
        return installed
    return TEAM_DIR.parent.parent / "skills" / "charles-coding"


def parse_model_lines(text: str) -> dict[str, str]:
    """
    解析模型配置文件：每行"角色: 模型 [推理强度]"，忽略注释与空行
    """
    models: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        role, value = stripped.split(":", 1)
        role = role.strip()
        if role in DEFAULT_MODELS and value.strip():
            models[role] = value.strip()
    return models


def load_models(repo: pathlib.Path, home: pathlib.Path | None = None) -> dict[str, dict[str, str]]:
    """
    按 项目配置 -> 用户配置 -> 默认值 的顺序合并角色模型，返回每个角色的 model 与 effort
    """
    merged = dict(DEFAULT_MODELS)
    user_home = home if home is not None else pathlib.Path.home()
    sources = [user_home / ".claude" / "rules" / "charles-coding-models.md", repo / ".claude" / "charles-coding-models.md"]
    for source in sources:
        if source.is_file():
            merged.update(parse_model_lines(source.read_text(encoding="utf-8")))
    result: dict[str, dict[str, str]] = {}
    for role, value in merged.items():
        parts = value.split()
        result[role] = {"model": parts[0], "effort": parts[1] if len(parts) > 1 else ""}
    return result


def model_conflicts(models: dict[str, dict[str, str]]) -> list[str]:
    """
    校验验证者与审查者的模型不能与组员相同，返回冲突说明
    """
    problems: list[str] = []
    coder_model = models["coder"]["model"]
    for role in ("verifier", "reviewer"):
        if models[role]["model"] == coder_model:
            problems.append(f"{role} 与 coder 使用同一模型 {coder_model}，独立验证要求换模型")
    return problems


def markdown_section(text: str, heading: str) -> str:
    """
    取出 Markdown 中某个二级标题下的内容（到下一个二级标题为止）
    """
    lines = text.splitlines()
    collected: list[str] = []
    inside = False
    for line in lines:
        if line.startswith("## "):
            if inside:
                break
            inside = line[3:].strip() == heading
            continue
        if inside:
            collected.append(line)
    return "\n".join(collected).strip()


def hard_rules() -> str:
    """
    返回 SKILL.md 的交付红线原文，内联给每个由引擎启动的角色
    """
    text = (skill_dir() / "SKILL.md").read_text(encoding="utf-8")
    return markdown_section(text, "交付红线")


def language_rules(files: list[str]) -> str:
    """
    按子任务涉及的文件扩展名内联对应语言规范原文；无法判断时返回空说明
    """
    chosen: list[str] = []
    for path in files:
        suffix = pathlib.Path(path).suffix
        name = LANGUAGE_FILES.get(suffix)
        if name and name not in chosen:
            chosen.append(name)
    if not chosen:
        return "（子任务文件未对应到具体语言，按交付红线与 AGENTS.md 执行）"
    parts: list[str] = []
    for name in chosen:
        path = skill_dir() / "standards" / "languages" / name
        if path.is_file():
            parts.append(path.read_text(encoding="utf-8"))
    return "\n\n".join(parts)


GRAPH_TOOLS = TEAM_DIR.parent / "graph"
DOC_KEYWORDS = ("文档", "README", "图", "drawio", "ASCII", "docs/")


def graph_skill_dir() -> pathlib.Path:
    """
    charles-coding-graph 与 charles-coding 是同级目录（安装后与开发仓里都一样）
    """
    return skill_dir().parent / "charles-coding-graph"


def needs_doc_rules(files: list[str], spec: str) -> bool:
    """
    子任务是否涉及文档与图：改 Markdown、drawio、PNG，或文件范围不限，或说明里提到文档与图
    """
    for path in files:
        if path == "*" or path.endswith((".md", ".drawio", ".png")) or path.startswith("docs/"):
            return True
    for keyword in DOC_KEYWORDS:
        if keyword in spec:
            return True
    return False


def doc_rules(files: list[str], spec: str) -> str:
    """
    涉及文档与图的子任务内联文档规范与画图规范原文，工具路径替换为本机绝对路径
    """
    if not needs_doc_rules(files, spec):
        return "（本子任务不涉及文档与图）"
    parts = [(skill_dir() / "standards" / "domains" / "docs-markdown.md").read_text(encoding="utf-8")]
    graph_dir = graph_skill_dir()
    for name in ("SKILL.md", "references/ascii.md", "references/drawio.md"):
        path = graph_dir / name
        if path.is_file():
            parts.append(path.read_text(encoding="utf-8").replace("<skill 目录>/tools/graph", str(GRAPH_TOOLS)))
    return "\n\n".join(parts)


def playbook(change_type: str) -> str:
    """
    返回变更类型对应的 playbook 原文
    """
    name = PLAYBOOK_FILES.get(change_type, "new-feature.md")
    return (skill_dir() / "playbooks" / name).read_text(encoding="utf-8")


def render(name: str, **values: Any) -> str:
    """
    读取 roles 目录下的提示词模板，去掉文件标题与引用说明后替换占位符
    """
    text = (skill_dir() / "roles" / name).read_text(encoding="utf-8")
    body: list[str] = []
    for line in text.splitlines():
        if not body and (line.startswith("# ") or line.startswith("> ") or not line.strip()):
            continue
        body.append(line)
    rendered = "\n".join(body)
    for key, value in values.items():
        rendered = rendered.replace("{" + key + "}", str(value))
    return rendered


def detect_github_repo(repo: pathlib.Path) -> str:
    """
    从 origin 远端地址解析 owner/name，不是 GitHub 远端时返回空串
    """
    url = git(repo, "remote", "get-url", "origin", check=False)
    match = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", url)
    if match:
        return match.group(1)
    return ""


def detect_base_branch(repo: pathlib.Path, remote: str) -> str:
    """
    取远端的默认分支（refs/remotes/<remote>/HEAD 指向的分支），取不到时依次看远端有没有 main、master
    """
    head = git(repo, "symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD", check=False)
    if head.startswith(f"{remote}/"):
        return head[len(remote) + 1:]
    for name in ("main", "master"):
        if git(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/{remote}/{name}", check=False):
            return name
    return "main"


def ensure_excluded(repo: pathlib.Path) -> None:
    """
    把引擎状态目录与验证者的探测测试目录写进 .git/info/exclude：避免被误提交，增量规范校验也不把探测文件当成改动
    """
    exclude = pathlib.Path(git(repo, "rev-parse", "--git-common-dir"))
    if not exclude.is_absolute():
        exclude = repo / exclude
    exclude = exclude / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    for entry in (f"{STATE_DIR_NAME}/", f"{PROBE_DIR_NAME}/"):
        current = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
        if entry not in current.splitlines():
            with exclude.open("a", encoding="utf-8") as handle:
                handle.write(("\n" if current and not current.endswith("\n") else "") + entry + "\n")


def set_union_attributes(repo: pathlib.Path, paths: list[str]) -> None:
    """
    在 .git/info/attributes 里为只追加的共享文件设置 merge=union，只影响本机合并，不提交到仓库
    """
    common = pathlib.Path(git(repo, "rev-parse", "--git-common-dir"))
    if not common.is_absolute():
        common = repo / common
    attributes = common / "info" / "attributes"
    attributes.parent.mkdir(parents=True, exist_ok=True)
    current = attributes.read_text(encoding="utf-8") if attributes.exists() else ""
    existing = current.splitlines()
    added: list[str] = []
    for path in paths:
        line = f"{path} merge=union"
        if line not in existing:
            added.append(line)
    if added:
        with attributes.open("a", encoding="utf-8") as handle:
            handle.write(("\n" if current and not current.endswith("\n") else "") + "\n".join(added) + "\n")

