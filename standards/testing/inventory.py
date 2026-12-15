"""静态盘点。仅读普通文件，不导入项目代码，不调用构建或测试工具。"""

import hashlib
import json
import os
import re
import stat
from pathlib import Path

SKIP = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "vendor",
    "__pycache__",
    "dist",
    "out",
    "build",
    "target",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".next",
    ".gradle",
    "htmlcov",
    "test-results",
    "playwright-report",
}
STACKS = {
    "package.json": "node",
    "pyproject.toml": "python",
    "setup.py": "python",
    "setup.cfg": "python",
    "requirements.txt": "python",
    "go.mod": "go",
    "Cargo.toml": "rust",
    "pom.xml": "java",
    "build.gradle": "gradle",
    "build.gradle.kts": "gradle",
}
CONFIG = {
    ".charles/project.yaml",
    "Makefile",
    "scripts/test.sh",
    "package.json",
    "test.sh",
}
LABEL = re.compile(r"[\w@.][\w./@:+-]{0,159}")


def label(value: object) -> str:
    if (
        not isinstance(value, str)
        or not LABEL.fullmatch(value)
        or ".." in value.split("/")
    ):
        raise ValueError("标识或相对路径无效")
    return value


def unique(pairs: list) -> dict:
    out = {}
    for key, value in pairs:
        if not isinstance(key, str) or key in out:
            raise ValueError("重复或无效配置键")
        out[key] = value
    return out


def config(text: str, yaml_file: bool = False) -> dict:
    if not yaml_file:
        doc = json.loads(text, object_pairs_hook=unique)
    else:
        try:
            import yaml
        except ImportError as exc:
            raise ValueError("缺少 PyYAML 6.0.3") from exc
        if yaml.__version__ != "6.0.3":
            raise ValueError("YAML 解析器版本不符")

        class Loader(yaml.BaseLoader):
            def construct_mapping(self, node, deep=False):
                return unique(self.construct_pairs(node, deep))

        try:
            for event in yaml.parse(text, Loader=Loader):
                if getattr(event, "anchor", None) or getattr(event, "tag", None):
                    raise ValueError("不展开 YAML 锚点和标签")
            doc = yaml.load(text, Loader=Loader)
        except yaml.YAMLError as exc:
            raise ValueError("YAML 格式错误") from exc
    if not isinstance(doc, dict):
        raise TypeError("配置应为映射")
    return doc


def scan(root: Path) -> tuple[dict, dict, list]:
    """仅保留文件摘要和必要的配置文本。敏感文件不读正文。"""
    files = {}
    configs = {}
    gaps = []

    def visit(folder: Path):
        for entry in sorted(folder.iterdir()):
            path = entry.relative_to(root).as_posix()
            if entry.name in SKIP or path == ".charles/runs":
                continue
            mode = entry.lstat().st_mode
            if stat.S_ISDIR(mode):
                visit(entry)
                continue
            if not stat.S_ISREG(mode):
                gaps.append(f"链接或特殊文件待核实 {path}")
                continue
            if (
                entry.name.startswith(".env")
                or entry.suffix in {".key", ".pem", ".p12"}
                or path == ".charles/local.yaml"
            ):
                continue
            needed = (
                entry.name in CONFIG
                or path in CONFIG
                or path.endswith("/scripts/test.sh")
                or path.startswith(".github/workflows/")
                and entry.suffix in {".yaml", ".yml"}
            )
            with os.fdopen(os.open(entry, os.O_RDONLY | os.O_NOFOLLOW), "rb") as handle:
                h = hashlib.sha256()
                for chunk in iter(lambda: handle.read(131072), b""):
                    h.update(chunk)
                files[path] = [h.hexdigest(), bool(mode & 0o111)]
                if needed:
                    handle.seek(0)
                    data = handle.read(1048577)
                    if (
                        len(data) <= 1048576
                        and hashlib.sha256(data).hexdigest() != h.hexdigest()
                    ):
                        raise ValueError("配置在读取时发生变化")
                    if len(data) > 1048576:
                        gaps.append(f"配置过大 {path}")
                        continue
                    try:
                        configs[path] = data.decode("utf-8")
                    except UnicodeError:
                        gaps.append(f"配置编码待核实 {path}")

    visit(root)
    return files, configs, gaps


def applications(files: dict, configs: dict, gaps: list) -> dict:
    apps = {}
    packages = {}
    names = {}

    def app(path):
        return apps.setdefault(
            path, {"stacks": set(), "sources": [], "depends": set(), "scripts": {}}
        )

    for path in files:
        p = Path(path)
        folder = p.parent.as_posix()
        if len(p.parts) >= 3 and p.parts[0] in {"apps", "packages", "services"}:
            app("/".join(p.parts[:2]))
        if p.name in STACKS:
            app(folder)["stacks"].add(STACKS[p.name])
            app(folder)["sources"].append(path)
        if p.name == "package.json" and path in configs:
            try:
                package = config(configs[path])
                scripts = package.get("scripts", {})
                if not isinstance(scripts, dict) or not all(
                    isinstance(v, str) for v in scripts.values()
                ):
                    raise ValueError
                app(folder)["scripts"] = scripts
                app(folder)["workspace"] = bool(package.get("workspaces"))
                packages[folder] = package
                if "name" in package:
                    name = label(package["name"])
                    if name in names:
                        gaps.append(f"重复工作区包名 {name}")
                    names[name] = folder
            except (TypeError, ValueError, RecursionError):
                gaps.append(f"包配置无法确认 {path}")
        if p.name == "Makefile" or p.name == "test.sh":
            app(p.parent.parent.as_posix() if p.parent.name == "scripts" else folder)[
                "sources"
            ].append(path)
        if p.suffix == ".py" and (
            p.name.startswith("test_") or p.name.endswith("_test.py")
        ):
            base = (
                "/".join(p.parts[: p.parts.index("tests")])
                if "tests" in p.parts
                else folder
            )
            app(base or ".")["stacks"].add("python")
        if re.search(r"\.test\.[cm]?js$", path):
            base = p.parent.parent if p.parent.name in {"test", "tests"} else p.parent
            app(base.as_posix())["stacks"].add("node")
    for folder, package in packages.items():
        for key in (
            "dependencies",
            "devDependencies",
            "optionalDependencies",
            "peerDependencies",
        ):
            deps = package.get(key, {})
            if not isinstance(deps, dict):
                gaps.append(f"依赖声明无效 {folder}")
                continue
            for name, spec in deps.items():
                if name in names:
                    apps[folder]["depends"].add(names[name])
                elif isinstance(spec, str) and spec.startswith(
                    ("workspace:", "file:", "link:")
                ):
                    gaps.append(f"本地依赖未解析 {folder} {name}")
    for row in apps.values():
        for key in ("stacks", "depends", "sources"):
            row[key] = sorted(row[key])
    return dict(sorted(apps.items()))


def ci_matrix(configs: dict, gaps: list) -> list:
    result = []
    for path, text in configs.items():
        if not path.startswith(".github/workflows/"):
            continue
        try:
            jobs = config(text, True)["jobs"]
            if not isinstance(jobs, dict) or not jobs:
                raise ValueError
            for key, job in jobs.items():
                matrix = job.get("strategy", {}).get("matrix", {})
                if (
                    not isinstance(matrix, dict)
                    or {"include", "exclude"} & matrix.keys()
                ):
                    raise ValueError
                axes = {}
                for axis, values in matrix.items():
                    if not isinstance(values, list) or not values:
                        raise ValueError
                    axes[label(axis)] = [label(v) for v in values]
                runner = job.get("runs-on", "")
                match = re.fullmatch(r"\$\{\{\s*matrix\.([\w-]+)\s*\}\}", runner)
                systems = axes[match[1]] if match else [label(runner)]
                result.append(
                    {
                        "source": path,
                        "job": label(key),
                        "systems": systems,
                        "runnerAxis": match[1] if match else None,
                        "matrix": axes,
                        "status": "待核实必需性和选区",
                        "location": "CI",
                    }
                )
        except (AttributeError, ValueError, KeyError, TypeError, RecursionError):
            gaps.append(f"CI 配置或运行矩阵待核实 {path}")
    return result
