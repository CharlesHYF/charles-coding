"""将 B01 清单解析成只读资源计划，不写入 skills 或客户端。"""

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from .checks import Paths, links, local, metadata, parts
from .manifest import KINDS, LEVEL, Invalid, Row, parse, require

NAMES = frozenset(
    "charles-" + n
    for n in (
        "init",
        "feature",
        "debug",
        "refactor",
        "review",
        "test",
        "auto",
        "graph",
        "prototype",
        "ui-ux",
        "prd-new",
        "prd-legacy",
        "prd-update",
        "prd-review",
        "mode",
    )
)
TEAM = "团队专用"
SECRET = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:ghp_|github_pat_)[a-zA-Z0-9_]{20,}"
)
PRIVATE_TYPES = {
    ".md",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".py",
    ".sh",
    ".png",
    ".jpg",
    ".svg",
    ".css",
    ".html",
    ".js",
    ".bin",
}


@dataclass(frozen=True)
class Scope:
    """由调用方提供已核实的最低状态，清单不能自行批准降级或新增。"""

    minimum: dict[str, str]
    changes: dict[str, str] = field(default_factory=dict)
    checks: frozenset[str] = frozenset()
    team_hashes: frozenset[str] = frozenset()

    @classmethod
    def for_batch(
        cls,
        base: dict[str, str] | None,
        required: dict[str, str],
        approved: dict[str, tuple[str, str]],
        checks: frozenset[str],
    ) -> "Scope":
        """合并调用方已核实的历史和批次。空历史仅表示已确认的首次引入。"""
        require(base is not None, "缺少已核实的比较基点")
        levels = dict(base)
        changes = {}
        for name, state in required.items():
            if name not in levels or LEVEL[state] > LEVEL[levels[name]]:
                levels[name] = state
        for name, (state, ref) in approved.items():
            require(
                name in levels
                and ref
                and LEVEL[state] >= LEVEL[required.get(name, "退役")],
                f"{name} 范围批准与本批要求冲突",
            )
            changes[name] = ref
            levels[name] = state
        return cls(levels, changes, checks)

    def check(self, entries: dict[str, Row]) -> None:
        """已批准的降级须同时匹配调整后的最低状态和批准记录。"""
        require(
            self.minimum and entries.keys() == self.minimum.keys(),
            f"入口范围不符 {sorted(entries.keys() ^ self.minimum.keys())}",
        )
        for name, row in entries.items():
            require(
                name in NAMES and row["state"] == self.minimum[name],
                f"{name} 未批准的状态变更",
            )
            require(
                row.get("changeRef") == self.changes.get(name), f"{name} 范围依据不符"
            )
            if LEVEL[row["state"]] > 0:
                require(row["evidenceRef"] in self.checks, f"{name} 验证依据未登记")


# M1.1 首次引入，正式入口与测试夹具的范围绝不合并。
M11_NAMES = NAMES - {"charles-ui-ux"}
PLANNING = Scope.for_batch({}, dict.fromkeys(M11_NAMES, "规划"), {}, frozenset())
CURRENT = Scope.for_batch(
    PLANNING.minimum, dict.fromkeys(NAMES, "可试用"), {}, frozenset({"V04", "M7", "UX01"})
)
SAMPLE = Scope.for_batch({}, {"charles-test": "可试用"}, {}, frozenset({"C01", "C04"}))


def _children(root: Path, folder: str) -> list[str]:
    path = root / folder
    if not path.exists() and not path.is_symlink():
        return []
    return sorted(p.name for p in local(root, folder, True).iterdir())


def _private(root: Path, folder: str) -> list[str]:
    base = local(root, folder, True)
    result = []
    paths = Paths()

    def visit(prefix: str) -> None:
        for p in sorted((base / prefix).iterdir()):
            path = p.relative_to(base).as_posix()
            require(not p.is_symlink(), f"软链 {path}")
            if p.is_dir():
                paths.add(path, True)
                allowed = set(KINDS.values()) | {"agents"}
                require(
                    path.split("/")[0] in allowed
                    and not path.startswith("agents/")
                    and p.name.casefold() != "skill.md",
                    f"入口目录不允许 {path}",
                )
                if path not in {d + "/shared" for d in KINDS.values()}:
                    visit(path)
                continue
            paths.add(path)
            require(p.is_file(), f"特殊文件 {path}")
            if path not in {"SKILL.md", "agents/openai.yaml"}:
                require(
                    "/" in path
                    and path.split("/")[0] in KINDS.values()
                    and p.name.casefold() != "skill.md"
                    and not any(
                        x.startswith(".") or x in {"node_modules", "__pycache__"}
                        for x in path.split("/")
                    )
                    and (p.suffix.lower() in PRIVATE_TYPES or p.name == "LICENSE"),
                    f"未知私有文件 {path}",
                )
            result.append(path)

    visit("")
    require("SKILL.md" in result, f"{folder} 缺 SKILL.md")
    return result


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_resource(path: str) -> None:
    items = parts(path)
    require(
        not any(
            item.startswith(".") or item in {"node_modules", "__pycache__"}
            for item in items
        )
        and not path.casefold().endswith((".pem", ".key", ".bak", ".tmp", ".swp", "~")),
        f"禁止分发临时或敏感路径 {path}",
    )


class Package:
    """只在内存保存发布目标和来源链。"""

    def __init__(
        self, root: Path, doc: dict[str, dict[str, Row]], row: Row, scope: Scope
    ) -> None:
        self.root, self.doc, self.row, self.scope = root, doc, row, scope
        self.name = row["name"]
        self.paths = Paths()
        self.outputs: dict[str, Row] = {}
        self.markdown: dict[str, bytes] = {}
        self.notices: dict[str, str] = {}

    def _add(
        self, target: str, source: str, spec: Row, chain: list[str], scenes: set[str]
    ) -> None:
        try:
            self._read(target, source, spec, chain, scenes)
        except Invalid as exc:
            raise type(exc)(" → ".join(chain) + f" · {exc}") from exc

    def _read(
        self, target: str, source: str, spec: Row, chain: list[str], scenes: set[str]
    ) -> None:
        _safe_resource(target)
        _safe_resource(source)
        require(
            target == "SKILL.md" or target.split("/")[-1].casefold() != "skill.md",
            f"嵌套入口 {target}",
        )
        path = local(self.root, source)
        data = path.read_bytes()
        digest = _digest(data)
        require(not SECRET.search(data), f"疑似敏感内容 {source}")
        require(
            self.name == "charles-auto"
            or (spec["audience"] != TEAM and digest not in self.scope.team_hashes),
            f"禁止团队专用资源 {source}",
        )
        require(
            bool(path.stat().st_mode & 0o111) == spec["executable"],
            f"执行位不符 {source}",
        )
        lic = self.doc["licenses"][spec["license"]]
        evidence = local(self.root, lic["evidence"]).read_bytes()
        require(evidence.strip(), f"许可依据为空 {lic['id']}")
        for notice in lic["notices"]:
            self.notices[notice] = " → ".join(chain)
        item = {
            "source": source,
            "sha256": digest,
            "executable": spec["executable"],
            "size": len(data),
            "license": lic["id"],
            "notices": sorted(lic["notices"]),
            "terms": lic["terms"],
            "evidenceSha256": _digest(evidence),
            "audience": spec["audience"],
        }
        if target not in self.outputs:
            self.paths.add(target)
            self.outputs[target] = dict(**item, chains=[], uses=[], scenes=[])
        result = self.outputs[target]
        require(all(result[k] == v for k, v in item.items()), f"目标冲突 {target}")
        result["chains"].append(chain)
        result["uses"] = sorted(set(result["uses"]) | set(spec["uses"]))
        result["scenes"] = sorted(set(result["scenes"]) | scenes)
        if target.lower().endswith(".md"):
            self.markdown[target] = data
        if target in ("SKILL.md", "agents/openai.yaml"):
            metadata(data, self.name, target == "SKILL.md")

    def _group(self, key: str, chain: list[str], scenes: set[str]) -> None:
        group = self.doc["groups"][key]
        chain = chain + [key]
        require(
            self.name == "charles-auto" or group["audience"] != TEAM,
            "禁止团队专用组 " + " → ".join(chain),
        )
        scenes = scenes | set(group["scenes"])
        for dep in sorted(group["requires"]):
            self._group(dep, chain, scenes)
        for ident in sorted(group["files"]):
            file = self.doc["files"][ident]
            target = f"{KINDS[file['kind']]}/shared/{file['path']}"
            self._add(target, file["source"], file, chain + [ident], scenes)

    def plan(self) -> dict[str, Row]:
        """逐包检查引用闭包。私有文件与公共目标共用碰撞表。"""
        for key in sorted(self.row["groups"]):
            self._group(key, [self.name], set())
        private = self.row["private"]
        exceptions = {x["path"]: x for x in private["exceptions"]}
        default = {
            "license": private["defaultLicense"],
            "uses": private["uses"],
            "audience": "通用",
            "executable": False,
        }
        for path in _private(self.root, self.row["root"]):
            spec = exceptions.pop(path, default)
            require(
                not spec["executable"] or path.startswith("scripts/"),
                f"私有执行路径错误 {path}",
            )
            self._add(
                path, self.row["root"] + "/" + path, spec, [self.name, path], set()
            )
        require(not exceptions, f"{self.name} 缺例外文件 {sorted(exceptions)}")
        targets = set(self.outputs)
        for notice, chain in self.notices.items():
            require(notice in targets, f"{chain} 缺许可声明 {notice}")
            source = self.outputs[notice]["source"]
            require(
                local(self.root, source).read_bytes().strip(),
                f"{chain} 空许可声明 {notice}",
            )
        for owner, data in self.markdown.items():
            links(owner, data, targets)
        for ref in self.row["dynamic"]:
            require(ref["check"] in self.scope.checks, f"动态检查未登记 {ref['check']}")
            for path in [ref["owner"], *ref["targets"]]:
                parts(path)
                require(
                    path in targets, f"{self.name} → {ref['owner']} 动态依赖缺件 {path}"
                )
                self.outputs[path]["scenes"] = sorted(
                    set(self.outputs[path]["scenes"]) | {ref["scene"]}
                )
        return dict(sorted(self.outputs.items()))


def resolve(root: Path, scope: Scope = PLANNING) -> dict[str, dict[str, Row]]:
    """解析指定隔离根目录。默认只接受 M1.1 已批准范围。"""
    require(root.is_dir() and not root.is_symlink(), "无效的清单根目录")
    doc = parse(local(root, "packaging/skills.json").read_bytes())
    entries = doc["entries"]
    scope.check(entries)
    enabled = {n for n, e in entries.items() if LEVEL[e["state"]] > 0}
    actual = set(_children(root, "skills"))
    require(actual == enabled, f"入口实体与声明不一致 {sorted(actual ^ enabled)}")
    sources = Paths()
    seen = set()
    for file in doc["files"].values():
        src = file["source"]
        require(src.startswith("standards/"), f"公共来源越界 {src}")
        parts(file["path"])
        if src not in seen:
            sources.add(src)
            seen.add(src)
    for lic in doc["licenses"].values():
        parts(lic["evidence"])
        require(
            lic["evidence"] == "LICENSE"
            or lic["evidence"].startswith(("standards/", "packaging/")),
            f"许可来源越界 {lic['id']}",
        )
        for notice in lic["notices"]:
            parts(notice)
    plans = {n: Package(root, doc, entries[n], scope).plan() for n in sorted(enabled)}
    # 即使资源尚未被入口使用，也不能提交悬空声明。
    used = {item["source"] for plan in plans.values() for item in plan.values()}
    for source in seen - used:
        _safe_resource(source)
        local(root, source)
    for lic in doc["licenses"].values():
        local(root, lic["evidence"])
    return plans
