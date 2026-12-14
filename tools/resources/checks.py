"""可移植路径、入口元数据和包内引用校验。"""

import re
import stat
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .manifest import Invalid, require

DEVICE = re.compile(r"(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(\..*)?", re.IGNORECASE)


def parts(path: str) -> list[str]:
    """按原始分段检查，不能先用 Path 合并空段或上级路径。"""
    items = path.split("/")
    for item in items:
        require(
            item
            and item.isprintable()
            and not item.endswith((" ", "."))
            and not set(item).intersection('<>:"\\|?*')
            and not DEVICE.fullmatch(item),
            f"非法路径 {path!r}",
        )
    return items


class Paths:
    """保存每一级目录的原始拼写，兼容大小写不敏感的目标。"""

    def __init__(self) -> None:
        self.seen: dict[tuple[str, ...], tuple[str, bool]] = {}

    def add(self, path: str, directory: bool = False) -> None:
        """拒绝等价名称、文件前缀和重复对象。"""
        items = parts(path)
        key = ()
        for i, item in enumerate(items):
            key += (unicodedata.normalize("NFC", item).casefold(),)
            folder = directory or i + 1 < len(items)
            old = self.seen.get(key)
            require(
                not old or (folder and old == (item, True)), f"路径碰撞 {path} / {old}"
            )
            self.seen[key] = (item, folder)


def check_tree(records: list[tuple[str, str]]) -> None:
    """检查未展开的 Git 路径和模式，不读取工作区副本。"""
    paths = Paths()
    for path, mode in records:
        require(mode in ("100644", "100755"), f"不支持的对象 {path} {mode}")
        paths.add(path)


def local(root: Path, path: str, directory: bool = False) -> Path:
    """只读取受控根内真实存在的普通文件或目录。"""
    p = root
    items = parts(path)
    for i, item in enumerate(items):
        p = p / item
        try:
            mode = p.lstat().st_mode
        except OSError as exc:
            raise Invalid(f"缺件或不可读 {path}") from exc
        folder = directory or i + 1 < len(items)
        require(
            stat.S_ISDIR(mode) if folder else stat.S_ISREG(mode),
            f"软链或对象类型错误 {path}",
        )
    return p


class MissingParser(Invalid):
    """当前环境无法校验实体入口。"""


def metadata(data: bytes, name: str, front: bool) -> None:
    """只允许基础 YAML 数据，不构造自定义对象或展开别名。"""
    try:
        import yaml
    except ImportError as exc:
        raise MissingParser("缺少 PyYAML 6.0.3，实体校验阻塞") from exc
    if yaml.__version__ != "6.0.3":
        raise MissingParser("需要锁定的 PyYAML 6.0.3")
    text = data.decode("utf-8")
    if front:
        lines = text.splitlines()
        require(
            lines and lines[0] == "---" and "---" in lines[1:], f"{name} 缺入口头部"
        )
        text = "\n".join(lines[1 : lines.index("---", 1)])
    try:
        for event in yaml.parse(text, Loader=yaml.SafeLoader):
            require(
                not getattr(event, "anchor", None) and not getattr(event, "tag", None),
                f"{name} YAML 不支持锚点或标签",
            )
        node = yaml.compose(text, Loader=yaml.SafeLoader)

        def validate(obj: yaml.Node) -> None:
            if isinstance(obj, yaml.MappingNode):
                seen = set()
                for key, val in obj.value:
                    require(
                        key.tag == "tag:yaml.org,2002:str" and key.value not in seen,
                        f"{name} YAML 重复键或无效键",
                    )
                    seen.add(key.value)
                    validate(val)
            elif isinstance(obj, yaml.SequenceNode):
                for child in obj.value:
                    validate(child)

        validate(node)
        obj = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise Invalid(f"{name} YAML 格式错误") from exc
    require(isinstance(obj, dict), f"{name} YAML 应为映射")
    if front:
        require(
            obj.get("name") == name
            and isinstance(obj.get("description"), str)
            and obj["description"].strip(),
            f"{name} 入口名称或描述不符",
        )


def links(owner: str, data: bytes, targets: set[str]) -> None:
    """检查 Markdown 行内资源，跳过代码示例和外部资料。"""
    text = re.sub(
        r"(?ms)^ {0,3}(\x60{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1\s*$",
        "",
        data.decode("utf-8"),
    )
    text = re.sub(r"(\x60+).*?\1", "", text)
    require(
        not re.search(r"(?im)^ {0,3}\[[^\]]+\]:\s|<(?:img|script|link)\b", text),
        f"{owner} 含待核实的非行内资源引用",
    )
    for image, url in re.findall(
        r"(!?)\[[^\]]*\]\(\s*(<[^>]*>|(?:[^()\s]|\([^()]*\))+)", text
    ):
        url = url.strip("<>")
        require(url.isprintable() and not url.startswith("//"), f"{owner} 非法链接")
        ref = urlsplit(url)
        if ref.scheme:
            require(
                not image and ref.scheme in ("http", "https", "mailto"),
                f"{owner} 非离线资源",
            )
            continue
        if not ref.path:
            continue
        require(
            not re.search(r"%(?![0-9a-f]{2})|%2f|%5c|%25", ref.path, re.IGNORECASE),
            f"{owner} 链接转义有歧义",
        )
        result = owner.split("/")[:-1]
        for raw in ref.path.split("/"):
            item = unquote(raw, errors="strict")
            if item == ".":
                continue
            if item == "..":
                require(result, f"{owner} 链接越界")
                result.pop()
            else:
                result.extend(parts(item))
        target = "/".join(result)
        require(target in targets, f"{owner} 引用缺件 {target}")
