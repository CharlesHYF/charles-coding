"""B01 清单格式与依赖引用。只接受已知字段，不解释清单里的命令。"""

import json
from typing import Any

Row = dict[str, Any]
KINDS = {"规则": "references", "脚本": "scripts", "资产": "assets"}
LEVEL = {"退役": -1, "规划": 0, "可试用": 1, "可发布": 2}


class Invalid(ValueError):
    """资源合同不成立。"""


def require(ok: object, message: str) -> None:
    """在首个不可信输入处停止展开。"""
    if not ok:
        raise Invalid(message)


def _unique(pairs: list[tuple[str, Any]]) -> Row:
    result = {}
    for key, value in pairs:
        require(key not in result, f"重复键 {key}")
        result[key] = value
    return result


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def _fields(
    row: Row,
    where: str,
    text: str = "",
    lists: str = "",
    children: str = "",
    optional: str = "",
) -> None:
    require(isinstance(row, dict), f"{where} 应为对象")
    required = set(text.split() + lists.split() + children.split())
    unknown = row.keys() - required - set(optional.split())
    require(not unknown, f"{where} 未知字段 {sorted(unknown)}")
    require(required <= row.keys(), f"{where} 缺字段 {sorted(required - row.keys())}")
    for key in text.split():
        require(_text(row[key]), f"{where}.{key} 应为非空字符串")
    for key in lists.split() + children.split():
        items = row[key]
        require(isinstance(items, list), f"{where}.{key} 应为列表")
        if key in lists.split():
            require(
                all(map(_text, items)) and len(set(items)) == len(items),
                f"{where}.{key} 存在无效或重复项",
            )
        if key in {"uses", "targets", "scenes"}:
            require(items, f"{where}.{key} 不能为空")


def _resource(row: Row, where: str, licenses: dict[str, Row]) -> None:
    require(row["audience"] in ("通用", "团队专用"), f"{where}.audience 无效")
    require(type(row.get("executable")) is bool, f"{where}.executable 应为布尔值")
    key = row["license"]
    require(key in licenses, f"{where}.license 未知许可 {key}")
    require(set(row["uses"]) <= set(licenses[key]["uses"]), f"{where} 许可用途不足")


def _entry(row: Row, where: str, licenses: dict[str, Row]) -> None:
    _fields(
        row,
        where,
        "name state root",
        "groups capabilities",
        optional="private dynamic evidenceRef changeRef",
    )
    name, state = row["name"], row["state"]
    require(
        state in LEVEL and row["root"] == "skills/" + name, f"{where} 状态或目录不符"
    )
    for key in ("changeRef", "evidenceRef"):
        if key in row:
            require(_text(row[key]), f"{where}.{key} 无效")
    if LEVEL[state] <= 0:
        require(state != "退役" or row.get("changeRef"), f"{name} 缺退役依据")
        require(
            "private" not in row and "dynamic" not in row,
            f"{name} 非启用入口不得声明实体",
        )
        return
    require(row.get("evidenceRef"), f"{name} 缺验证依据")
    private = row.get("private")
    _fields(private, where + ".private", "defaultLicense", "uses", "exceptions")
    lic = licenses.get(private["defaultLicense"])
    require(lic and set(private["uses"]) <= set(lic["uses"]), f"{name} 默认许可无效")
    paths = set()
    for i, ex in enumerate(private["exceptions"]):
        loc = f"{name}.private.exceptions[{i}]"
        _fields(ex, loc, "path license audience purpose", "uses", optional="executable")
        _resource(ex, loc, licenses)
        require(ex["path"] not in paths, f"{loc} 重复私有路径")
        paths.add(ex["path"])
    require(isinstance(row.get("dynamic"), list), f"{name}.dynamic 应为列表")
    for i, link in enumerate(row["dynamic"]):
        _fields(link, f"{name}.dynamic[{i}]", "owner scene check", "targets")


def parse(raw: bytes) -> dict[str, dict[str, Row]]:
    """校验格式和所有引用，包括未使用的资源组。"""
    try:
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise Invalid("清单不是有效 UTF-8 JSON") from exc
    _fields(doc, "清单", children="entries groups files licenses")
    result = {}
    for kind in ("licenses", "files", "groups", "entries"):
        table: dict[str, Row] = {}
        result[kind] = table
        for i, row in enumerate(doc[kind]):
            loc = f"{kind}[{i}]"
            if kind == "licenses":
                _fields(row, loc, "id origin evidence terms", "uses notices")
            elif kind == "files":
                _fields(
                    row,
                    loc,
                    "id source kind path license audience",
                    "uses",
                    optional="executable",
                )
                _resource(row, loc, result["licenses"])
                require(
                    row["kind"] in KINDS
                    and (not row["executable"] or row["kind"] == "脚本"),
                    f"{loc} 类型或执行位错误",
                )
            elif kind == "groups":
                _fields(row, loc, "id audience", "requires files scenes")
                require(row["audience"] in ("通用", "团队专用"), f"{loc}.audience 无效")
            else:
                _entry(row, loc, result["licenses"])
            key = row["name" if kind == "entries" else "id"]
            require(key not in table, f"{loc} 标识重复 {key}")
            table[key] = row
    for row in result["entries"].values():
        for group in row["groups"]:
            require(group in result["groups"], f"{row['name']} → 未知组 {group}")
    for group, row in result["groups"].items():
        for file in row["files"]:
            require(file in result["files"], f"{group} → 未知文件 {file}")
        for dep in row["requires"]:
            require(dep in result["groups"], f"{group} → 未知组 {dep}")
    done: set[str] = set()

    def visit(group: str, chain: list[str]) -> None:
        if group in done:
            return
        require(group not in chain, "循环依赖 " + " → ".join(chain + [group]))
        for dep in result["groups"][group]["requires"]:
            visit(dep, chain + [group])
        done.add(group)

    for group in result["groups"]:
        visit(group, [])
    return result
