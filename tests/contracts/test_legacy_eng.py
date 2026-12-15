"""
验证独立审查证据与工程入口的实际行为
创建日期：2026-12-15
修改日期：2026-12-15
"""

import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / ".github/scripts/check_verification.py"
NOTES = "refs/notes/charles-coding-verify"


def tool(skill: str, name: str) -> dict[str, Any]:
    """
    读取实际分发的工程助手
    """
    return runpy.run_path(
        str(ROOT / f"skills/charles-{skill}/scripts/shared/{skill}/{name}.py")
    )


class Repository(unittest.TestCase):
    """
    每项测试单独建仓，隔离宿主身份、钩子与引用
    """

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.repo = self.home / "repo"
        self.env = {
            "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
            "HOME": str(self.home),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ALLOW_PROTOCOL": "file",
            "PYTHONDONTWRITEBYTECODE": "1",
            "LC_ALL": "C",
        }

    def command(self, *args: str, data: str = "") -> subprocess.CompletedProcess[str]:
        """
        运行本地命令并保留退出状态和原始输出
        """
        return subprocess.run(
            args,
            check=False,
            input=data,
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def git(self, *args: str) -> str:
        """
        任何仓库准备错误都必须使测试失败
        """
        result = self.command("git", *args)
        result.check_returncode()
        return result.stdout.strip()

    def initialize(self) -> str:
        """
        建立与外部仓库无关的初始分支
        """
        self.git("init", "-q", "-b", "main", "--template=")
        self.git("config", "user.name", "Charles")
        self.git("config", "user.email", "w1400214654@outlook.com")
        return self.commit("start")

    def commit(self, name: str) -> str:
        """
        为指定步骤写入可区分的提交内容
        """
        (self.repo / name).write_text(name + "\n")
        self.git("add", ".")
        self.git("commit", "-qm", "test: 验证 " + name)
        return self.git("rev-parse", "HEAD")


class VerificationNotes(Repository):
    """
    通过真实提交、父子关系和 Git notes 验证检查器
    """

    def setUp(self) -> None:
        super().setUp()
        self.repo.mkdir()
        self.base = self.initialize()
        self.git("switch", "-qc", "feature/export")

    def note(self, commit: str, value: object) -> None:
        """
        仅向本测试的私有仓库写入样例
        """
        self.git("notes", "--ref", NOTES, "add", "-f", "-m", json.dumps(value), commit)

    def record(
        self, sha: str, role: str = "task-verifier", **fields: object
    ) -> dict[str, Any]:
        """
        固定提交、基点和角色后只改变被测条件
        """
        return {
            "schema": 1,
            "role": role,
            "verified_sha": sha,
            "base_sha": self.base,
            "author": {"agent_id": "developer"},
            "verifier": {"agent_id": "reviewer"},
            "ci": {"cmd": "make verify", "exit_code": 0},
            "commands": [],
            "findings": [],
            "verdict": "pass",
            **fields,
        }

    def check(self, accepted: bool, *extra: str) -> str:
        """
        拒绝须有可理解的诊断，脚本异常不计为拒绝成功
        """
        result = self.command(
            sys.executable,
            "-I",
            "-B",
            str(CHECKER),
            "--base",
            self.base,
            "--head",
            "HEAD",
            *extra,
        )
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(
            result.returncode, 0 if accepted else 1, result.stdout + result.stderr
        )
        self.assertIn("[OK]" if accepted else "[NG]", result.stdout)
        return result.stdout

    def integrate(self, task: str) -> tuple[str, str]:
        """
        生成真实双亲提交和对应任务记录
        """
        parent = self.git("rev-parse", "HEAD")
        self.git("switch", "-qc", "agents/feature/" + task)
        child = self.commit(task)
        self.note(child, self.record(child, base_sha=parent, author={"agent_id": task}))
        self.git("switch", "-q", "feature/export")
        self.git("merge", "-q", "--no-ff", "-m", "merge: " + task, child)
        head = self.git("rev-parse", "HEAD")
        self.note(
            head, self.record(head, "pr-reviewer", verifier={"agent_id": "auditor"})
        )
        return child, head

    def test_integration(self) -> None:
        """
        两个任务都须取得证据，审查者不能是任一任务作者
        """
        first, _ = self.integrate("alpha")
        _, head = self.integrate("beta")
        output = self.check(True)
        self.assertIn("merge: alpha", output)
        self.assertIn("merge: beta", output)
        self.note(
            head, self.record(head, "pr-reviewer", verifier={"agent_id": "alpha"})
        )
        self.check(False)
        self.note(head, self.record(head, "pr-reviewer"))
        self.git("notes", "--ref", NOTES, "remove", first)
        self.check(False)

    def test_missing_and_direct(self) -> None:
        """
        单亲提交不能靠合并标题冒充已验任务
        """
        _, head = self.integrate("alpha")
        self.git("notes", "--ref", NOTES, "remove", head)
        self.check(False)
        self.git("commit", "-q", "--allow-empty", "-m", "merge: beta")
        direct = self.git("rev-parse", "HEAD")
        self.note(direct, self.record(direct, "pr-reviewer"))
        self.check(False)

    def test_child_binding(self) -> None:
        """
        任务自验与从错误起点验证都不能支持集成
        """
        child, _ = self.integrate("alpha")
        for field in ({"verifier": {"agent_id": "developer"}}, {"base_sha": child}):
            with self.subTest(field=field):
                self.note(child, self.record(child, **field))
                self.check(False)

    def test_task_fork(self) -> None:
        """
        默认分支前移时仍依据分叉点检查完整任务
        """
        partial = self.commit("first")
        head = self.commit("second")
        fork = self.base
        self.git("switch", "-q", "main")
        self.base = self.commit("other")
        self.git("switch", "-q", "feature/export")
        self.note(head, self.record(head, base_sha=fork))
        self.check(True)
        for invalid in (self.base, partial, head):
            with self.subTest(invalid=invalid):
                self.note(head, self.record(head, base_sha=invalid))
                self.check(False)

    def test_note_claims(self) -> None:
        """
        已验证提交、结论、重放与阻塞发现分别核验
        """
        head = self.commit("export")
        self.note(head, self.record(head))
        self.check(True)
        for fields in (
            {"verified_sha": self.base},
            {"verdict": "fail"},
            {"ci": {"cmd": "make verify", "exit_code": 2}},
            {"ci": {"cmd": "make verify", "exit_code": False}},
            {
                "commands": [
                    {
                        "cmd": "make test",
                        "replayed": True,
                        "claimed_exit": 0,
                        "exit_code": 1,
                    }
                ]
            },
            {"findings": [{"severity": "blocking", "message": "遗漏边界"}]},
            {"role": "unknown"},
        ):
            with self.subTest(fields=fields):
                self.note(head, self.record(head) | fields)
                self.check(False)

    def test_verifier_identity(self) -> None:
        """
        身份缺失、空白和仅大小写不同的作者均不得通过
        """
        head = self.commit("identity")
        for identity in ("", "  ", "developer", "DEVELOPER"):
            with self.subTest(identity=identity):
                self.note(head, self.record(head, verifier={"agent_id": identity}))
                self.check(False)
        missing = self.record(head)
        del missing["verifier"]
        self.note(head, missing)
        self.check(False)

    def test_malformed_note(self) -> None:
        """
        畸形证据须报告拒绝原因，避免把解析异常当作审核结论
        """
        head = self.commit("parse")
        self.git("notes", "--ref", NOTES, "add", "-m", "{", head)
        self.check(False)
        for value in (
            ["note"],
            "bad",
            self.record(head, ci="success"),
            self.record(head, commands=[1]),
            self.record(head, findings=["bad"]),
        ):
            with self.subTest(value=value):
                self.note(head, value)
                self.check(False)

    def test_sync_without_task(self) -> None:
        """
        只同步主干不产生已验证的任务合并
        """
        self.git("switch", "-q", "main")
        self.base = self.commit("newbase")
        self.git("switch", "-q", "feature/export")
        self.git("merge", "-q", "--no-ff", "-m", "sync: main", self.base)
        head = self.git("rev-parse", "HEAD")
        self.note(head, self.record(head, "pr-reviewer"))
        self.check(False)

    def test_inverse(self) -> None:
        """
        对照真实撤销、同人复核及夹带其他变更的撤销
        """
        self.base = self.commit("change")
        self.git("revert", "--no-edit", self.base)
        head = self.git("rev-parse", "HEAD")
        self.note(head, self.record(head, "revert-verifier", reverts=self.base))
        self.check(True)
        self.note(
            head,
            self.record(
                head,
                "revert-verifier",
                reverts=self.base,
                verifier={"agent_id": "developer"},
            ),
        )
        self.check(False)
        (self.repo / "other").write_text("extra\n")
        self.git("add", "other")
        self.git("commit", "--amend", "--no-edit", "-q")
        amended = self.git("rev-parse", "HEAD")
        self.note(amended, self.record(amended, "revert-verifier", reverts=self.base))
        self.check(False)

    def test_revert_unknown_target(self) -> None:
        """
        无效目标仅作 Git 数据处理，不能触发附带命令
        """
        head = self.commit("target")
        self.note(
            head, self.record(head, "revert-verifier", reverts="HEAD; touch unexpected")
        )
        self.check(False)
        self.assertFalse((self.repo / "unexpected").exists())

    def test_rerun(self) -> None:
        """
        声称通过仍不能掩盖检查方的重跑失败
        """
        head = self.commit("run")
        self.note(head, self.record(head))
        self.check(True, "--rerun", "git rev-parse --verify HEAD")
        self.check(False, "--rerun", "git rev-parse --verify refs/heads/missing")


class ProjectTemplate(Repository):
    """
    用新模板实跑本地 Git 约束和检查命令
    """

    def setUp(self) -> None:
        super().setUp()
        tool("init", "scaffold")["scaffold"](self.repo, "python-cli", "demo")
        self.head = self.initialize()

    def push_input(self, commit: str, branch: str) -> subprocess.CompletedProcess[str]:
        """
        使用 Git 的标准输入格式调用钩子，不发起网络请求
        """
        line = f"refs/heads/agents/feature/report {commit} refs/heads/{branch} {'0' * len(self.head)}\n"
        return self.command("sh", ".githooks/pre-push", "origin", data=line)

    def test_default_branch(self) -> None:
        """
        缺少远端默认分支时先阻塞，核实本地配置后按目标判断
        """
        self.assertNotEqual(self.push_input(self.head, "feature/report").returncode, 0)
        self.git("config", "charles.defaultBranch", "feature/release")
        self.assertNotEqual(self.push_input(self.head, "feature/release").returncode, 0)
        accepted = self.push_input(self.head, "feature/report")
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertIn("Ran 1 test", accepted.stderr)
        self.git(
            "symbolic-ref",
            "refs/remotes/origin/HEAD",
            "refs/remotes/origin/feature/report",
        )
        self.assertNotEqual(self.push_input(self.head, "feature/report").returncode, 0)

    def test_candidate_changes(self) -> None:
        """
        即使分支允许也不能推送旧提交、脏候选或验证失败的提交
        """
        self.git("config", "charles.defaultBranch", "main")
        current = self.commit("ready")
        self.assertNotEqual(self.push_input(self.head, "feature/report").returncode, 0)
        self.assertEqual(self.push_input(current, "feature/report").returncode, 0)
        (self.repo / "local").touch()
        self.assertNotEqual(self.push_input(current, "feature/report").returncode, 0)
        (self.repo / "main.py").write_text("raise SystemExit(1)\n")
        broken = self.commit("broken")
        rejected = self.push_input(broken, "feature/report")
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("Ran 1 test", rejected.stderr)

    def test_make_and_lint(self) -> None:
        """
        默认入口只显示帮助，规范失败后独立业务测试仍执行
        """
        help_result = self.command("make")
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("make setup", help_result.stdout)
        self.assertEqual(self.git("status", "--porcelain"), "")
        (self.repo / "binary.dat").write_bytes(b"\xff\x00")
        self.assertEqual(self.command("make", "lint").returncode, 0)
        agents = self.repo / "AGENTS.md"
        original = agents.read_text()
        agents.write_text(original + "\n## 规则\n\n段落\n")
        result = self.command("make", "verify")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("标题后有空行", result.stdout)
        self.assertIn("Ran 1 test", result.stderr)
        agents.write_text(original)
        agents.unlink()
        self.assertNotEqual(self.command("make", "lint").returncode, 0)

    def test_adoption_preserves_user_hooks(self) -> None:
        """
        自定义钩子和构建入口冲突时整批停止，保留原始内容
        """
        source = self.home / "fresh"
        tool("init", "scaffold")["scaffold"](source, "python-cli", "demo", ci=True)
        self.git("config", "core.hooksPath", "team-hooks")
        hooks = self.repo / "team-hooks"
        hooks.mkdir()
        existing = hooks / "pre-commit"
        existing.write_text("exit 7\n")
        for name in ("Makefile", ".githooks/pre-push"):
            (self.repo / name).write_text("custom\n")
        adopt = tool("init", "adopt")
        keys = ["Makefile", ".githooks/pre-push", ".github/workflows/ci.yml"]
        plan, digest = adopt["plan"](self.repo, source, keys)
        self.assertEqual(set(plan["conflicts"]), set(keys[:2]))
        backup = self.home / "backup"
        with self.assertRaises(ValueError):
            adopt["apply"](self.repo, source, keys, digest, backup)
        self.assertFalse(backup.exists())
        self.assertFalse((self.repo / keys[2]).exists())
        self.assertEqual(existing.read_text(), "exit 7\n")
        self.assertEqual(self.git("config", "core.hooksPath"), "team-hooks")
        for name in keys[:2]:
            self.assertEqual((self.repo / name).read_text(), "custom\n")


class TeamControl(unittest.TestCase):
    """
    检查依赖、执行身份与受信回执的组合
    """

    def test_dependency_chain(self) -> None:
        """
        失败只阻断依赖路径，补验后按依赖顺序恢复
        """
        dispatch = tool("auto", "control")["dispatch"]
        options = {"explicit": True, "scope": "feature", "limit": 3, "budget": 6}
        jobs = []
        for name, needs in (
            ("api", []),
            ("page", ["api"]),
            ("audit", ["page"]),
            ("docs", []),
        ):
            jobs.append(
                {
                    "id": name,
                    "needs": needs,
                    "workspace": "work/" + name,
                    "owner": name,
                    "writes": [name],
                    "state": "ready",
                    "approved": True,
                    "cost": 1,
                    "base": "start",
                }
            )
        jobs[0]["state"] = "failed"
        self.assertEqual(dispatch(jobs, **options), ["docs"])
        jobs[0]["state"] = "passed"
        self.assertEqual(dispatch(jobs, **options), ["page", "docs"])
        jobs[1]["state"] = "passed"
        self.assertEqual(dispatch(jobs, **options), ["audit", "docs"])
        for invalid in (["audit"], ["absent"]):
            jobs[0]["needs"] = invalid
            with self.assertRaisesRegex(ValueError, "前置缺失或循环"):
                dispatch(jobs, **options)

    def test_receipt_provenance(self) -> None:
        """
        修复者不能改写身份自验，回执冲突或来源相同不能合并
        """
        permitted = tool("auto", "control")["permitted"]
        binding = {
            "repo": "project",
            "pr": 4,
            "head": "candidate",
            "base": "target",
            "tree": "tree",
            "task": "export",
            "attempt": 1,
            "mode": "auto",
        }
        sources = {"ci": "builder", "independent": "audit"}
        options = {
            "authorized": True,
            "authors": ["coder", "répair"],
            "trusted": sources,
        }
        ci = {
            "role": "ci",
            "source": "builder",
            "binding": binding,
            "fresh": True,
            "status": "passed",
            "actor": "runner",
            "evidence": "ci-log",
        }
        review = dict(
            ci, role="independent", source="audit", actor="peer", evidence="report"
        )
        self.assertTrue(permitted(binding, [ci, review], **options))
        for rows in (
            [ci],
            [review],
            [ci, dict(review, actor="RE\u0301PAIR")],
            [ci, review, dict(review, evidence="conflict")],
            [ci, dict(review, binding=dict(binding, tree="other"))],
            [ci, dict(review, evidence="")],
        ):
            with self.subTest(rows=rows):
                self.assertFalse(permitted(binding, rows, **options))
        options["trusted"] = {"ci": "builder", "independent": "BUILDER"}
        self.assertFalse(
            permitted(binding, [ci, dict(review, source="BUILDER")], **options)
        )


class DiagramExport(unittest.TestCase):
    """
    验证中文标签、有向边及可编辑的绘图对象
    """

    def setUp(self) -> None:
        self.render = tool("graph", "render")["render"]
        self.graph = {
            "nodes": {"order": "下单", "check": "核对", "retry": "重试"},
            "edges": [
                ["order", "check", "提交"],
                ["check", "retry", "失败"],
                ["retry", "check", "再次核对"],
            ],
        }

    def test_drawio_connections(self) -> None:
        """
        XML 特殊字符可往返，回边与普通边都有真实端点和相对几何
        """
        self.graph["nodes"]["order"] = '订单 <A> & "B"'
        parsed = ElementTree.fromstring(self.render(self.graph, "drawio"))
        root = parsed.find("./diagram/mxGraphModel/root")
        self.assertIsNotNone(root)
        cells = root.findall("mxCell")
        vertices = {}
        relations = []
        for cell in cells:
            if cell.get("vertex") == "1":
                vertices[cell.attrib["id"]] = cell.attrib["value"]
            if cell.get("edge") == "1":
                relations.append(
                    (cell.attrib["source"], cell.attrib["target"], cell.attrib["value"])
                )
                geometry = cell.find("mxGeometry")
                self.assertIsNotNone(geometry)
                self.assertEqual(geometry.get("relative"), "1")
                self.assertEqual(geometry.get("as"), "geometry")
        self.assertEqual(
            vertices, {"norder": '订单 <A> & "B"', "ncheck": "核对", "nretry": "重试"}
        )
        self.assertCountEqual(
            relations,
            [
                ("norder", "ncheck", "提交"),
                ("ncheck", "nretry", "失败"),
                ("nretry", "ncheck", "再次核对"),
            ],
        )

    def test_ascii_and_invalid_links(self) -> None:
        """
        中文边与回路逐行可读，标签控制字符和缺失端点须拒绝
        """
        self.assertEqual(
            self.render(self.graph, "ascii").splitlines(),
            [
                "[order] 下单",
                "[check] 核对",
                "[retry] 重试",
                "[order] -- 提交 --> [check]",
                "[check] -- 失败 --> [retry]",
                "[retry] -- 再次核对 --> [check]",
            ],
        )
        for style in ("drawio", "mermaid", "ascii"):
            for edge in (
                ["check", "removed", "取消"],
                ["order", "check", "含\t制表符"],
            ):
                with (
                    self.subTest(style=style, edge=edge),
                    self.assertRaises(ValueError),
                ):
                    self.render(dict(self.graph, edges=[edge]), style)

    def test_mermaid_text_and_palette(self) -> None:
        """
        Mermaid 默认带配色与换行宽度，节点换行转为 br，超长标签拒绝
        """
        self.graph["nodes"]["check"] = "核对状态\n核对合计"
        themed = self.render(self.graph, "mermaid").splitlines()
        self.assertTrue(themed[0].startswith("%%{init: "))
        self.assertIn('"wrappingWidth": 200', themed[0])
        self.assertEqual(themed[1], "flowchart TB")
        self.assertIn('  n_check["核对状态<br>核对合计"]', themed)
        plain = self.render(self.graph, "mermaid", False).splitlines()
        self.assertEqual(plain[0], "flowchart TB")
        drawio = self.render(self.graph, "drawio")
        self.assertIn("fillColor=#F8FAFC", drawio)
        self.assertNotIn("fillColor", self.render(self.graph, "drawio", False))
        long_node = dict(
            self.graph, nodes=self.graph["nodes"] | {"order": "下" * 13}
        )
        long_edge = dict(self.graph, edges=[["order", "check", "提" * 9]])
        for graph in (long_node, long_edge):
            with self.subTest(graph=graph), self.assertRaises(ValueError):
                self.render(graph, "mermaid")
        self.assertIn("下" * 13, self.render(long_node, "ascii"))


    def test_drawio_layout(self) -> None:
        """
        分支、跨层与回边连线不穿过其他节点，节点不重叠且对齐 10 单位网格
        """
        graph = {
            "nodes": {
                "a": "提交",
                "b": "审核",
                "c": "补件",
                "d": "复核",
                "e": "完成",
            },
            "edges": [
                ["a", "b", ""],
                ["b", "c", "缺材料"],
                ["b", "d", "齐全"],
                ["c", "e", ""],
                ["d", "e", ""],
                ["b", "e", "免审"],
                ["a", "e", "撤回"],
                ["e", "b", "重开"],
            ],
        }
        root = ElementTree.fromstring(self.render(graph, "drawio"))
        boxes = {}
        for cell in root.iter("mxCell"):
            if cell.get("vertex") == "1":
                geometry = cell.find("mxGeometry")
                frame = []
                for name in ("x", "y", "width", "height"):
                    value = float(geometry.get(name))
                    self.assertEqual(value % 10, 0, f"{cell.get('id')} 未对齐网格")
                    frame.append(value)
                boxes[cell.get("id")] = frame
        names = list(boxes)
        for index, first in enumerate(names):
            for second in names[index + 1 :]:
                self.assertFalse(
                    overlaps(boxes[first], boxes[second], 0),
                    f"{first} 与 {second} 重叠",
                )
        for cell in root.iter("mxCell"):
            if cell.get("edge") != "1":
                continue
            source, target = cell.get("source"), cell.get("target")
            for start, end in edge_segments(cell, boxes[source], boxes[target]):
                for name, frame in boxes.items():
                    if name in (source, target):
                        continue
                    self.assertFalse(
                        segment_hits(start, end, frame),
                        f"{source} 到 {target} 的连线穿过 {name}",
                    )


def overlaps(first: list[float], second: list[float], inset: float) -> bool:
    """
    判断两个矩形在收缩 inset 后是否相交
    """
    return (
        first[0] + inset < second[0] + second[2] - inset
        and second[0] + inset < first[0] + first[2] - inset
        and first[1] + inset < second[1] + second[3] - inset
        and second[1] + inset < first[1] + first[3] - inset
    )


def segment_hits(
    start: tuple[float, float], end: tuple[float, float], frame: list[float]
) -> bool:
    """
    判断水平或垂直线段是否穿过矩形内部
    """
    box = [
        min(start[0], end[0]),
        min(start[1], end[1]),
        abs(end[0] - start[0]),
        abs(end[1] - start[1]),
    ]
    inner = [frame[0] + 1, frame[1] + 1, frame[2] - 2, frame[3] - 2]
    return (
        box[0] <= inner[0] + inner[2]
        and inner[0] <= box[0] + box[2]
        and box[1] <= inner[1] + inner[3]
        and inner[1] <= box[1] + box[3]
    )


def edge_segments(
    cell: ElementTree.Element, source: list[float], target: list[float]
) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """
    按 Draw.io 连接约束和拐点还原连线。没有约束和拐点时按两节点中心之间的直线处理
    """
    style = {}
    for item in cell.get("style", "").split(";"):
        if "=" in item:
            key, value = item.split("=", 1)
            style[key] = value
    if "exitX" in style:
        start = (
            source[0] + source[2] * float(style["exitX"]),
            source[1] + source[3] * float(style["exitY"]),
        )
        end = (
            target[0] + target[2] * float(style["entryX"]),
            target[1] + target[3] * float(style["entryY"]),
        )
    else:
        start = (source[0] + source[2] / 2, source[1] + source[3] / 2)
        end = (target[0] + target[2] / 2, target[1] + target[3] / 2)
    points = [start]
    for point in cell.iter("mxPoint"):
        points.append((float(point.get("x")), float(point.get("y"))))
    points.append(end)
    segments = []
    for index in range(len(points) - 1):
        segments.append((points[index], points[index + 1]))
    return segments


class LayoutCheck(unittest.TestCase):
    """
    验证 Mermaid 版式检查的几何判定和缺依赖时的结论
    """

    def setUp(self) -> None:
        self.script = ROOT / "skills/charles-graph/scripts/shared/graph/layout.cjs"

    def inspect(self, data: dict[str, Any], source: str) -> list[dict[str, Any]]:
        """
        调用分发后的检查脚本判定一份几何数据
        """
        code = (
            "const m = require(process.argv[1]);"
            "const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
            "process.stdout.write(JSON.stringify(m.inspect(input.data, input.source)));"
        )
        process = subprocess.run(
            ["node", "-e", code, str(self.script)],
            input=json.dumps({"data": data, "source": source}),
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        return json.loads(process.stdout)

    def test_geometry_problems(self) -> None:
        """
        折弯、箭头落在菱形侧边、穿节点、标签偏离与压线、出界回连和自动换行各被识别
        """

        def box(x: float, y: float, w: float, h: float) -> dict[str, float]:
            return {"x": x, "y": y, "w": w, "h": h}

        def line(*points: tuple[float, float]) -> list[dict[str, float]]:
            result = []
            for x, y in points:
                result.append({"x": x, "y": y})
            return result

        def node(name: str, frame: dict[str, float], diamond: bool = False) -> dict:
            return {
                "id": name,
                "diamond": diamond,
                "box": frame,
                "lines": 1,
                "breaks": 0,
            }

        nodes = [
            node("A", box(0, 0, 100, 40)) | {"lines": 3},
            node("B", box(0, 200, 100, 40)),
            node("C", box(200, 100, 80, 80), True),
            node("D", box(120, 180, 40, 40)),
        ]
        jog = line((50, 40), (50, 100), (54, 100), (54, 200))
        side = line((100, 20), (220, 20), (220, 115))
        cross = line((100, 210), (240, 210), (240, 180))
        back = line((240, 100), (240, -30), (50, -30), (50, 0))
        edges = []
        for name, points in (
            ("L_A_B_0", jog),
            ("L_A_C_0", side),
            ("L_B_C_0", cross),
            ("L_C_A_0", back),
        ):
            edges.append({"id": name, "route": points, "samples": points})
        data = {
            "nodes": nodes,
            "edges": edges,
            "labels": [
                {"id": "L_A_C_0", "box": box(400, 400, 40, 20), "text": "远处"},
                {"id": "L_B_C_0", "box": box(140, 195, 30, 20), "text": "压线"},
            ],
            "clusters": [{"id": "S", "box": box(-10, -10, 130, 60)}],
        }
        found = set()
        for problem in self.inspect(data, "flowchart TB\n"):
            edge = problem.get("edge", {})
            found.add(
                (problem["level"], problem["check"], edge.get("from"), edge.get("to"))
            )
        self.assertLessEqual(
            {
                ("失败", "折弯", "A", "B"),
                ("失败", "箭头", "A", "C"),
                ("失败", "标签偏离", "A", "C"),
                ("失败", "穿节点", "B", "C"),
                ("失败", "标签压线", "B", "C"),
                ("失败", "出界回连", "C", "A"),
                ("警告", "自动换行", None, None),
            },
            found,
        )
        direct = line((50, 40), (50, 200))
        straight = {
            "nodes": [node("A", box(0, 0, 100, 40)), node("B", box(0, 200, 100, 40))],
            "edges": [{"id": "L_A_B_0", "route": direct, "samples": direct}],
            "labels": [],
            "clusters": [],
        }
        self.assertEqual(self.inspect(straight, "flowchart TB\n"), [])

    def test_missing_renderer(self) -> None:
        """
        找不到 Mermaid 时输出未验证和缺失项，退出码为 2
        """
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / "graph.mmd"
            source.write_text("flowchart TB\n  A --> B\n")
            env = dict(os.environ)
            env.pop("MERMAID_JS", None)
            missing = str(Path(work) / "none.js")
            process = subprocess.run(
                ["node", str(self.script), str(source), "--mermaid", missing],
                cwd=work,
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            self.assertEqual(process.returncode, 2)
            result = json.loads(process.stdout)
            self.assertEqual(result["result"], "未验证")
            self.assertTrue(result["missing"][0].startswith("mermaid.min.js"))
            names = []
            for path in Path(work).iterdir():
                names.append(path.name)
            self.assertEqual(names, ["graph.mmd"])
