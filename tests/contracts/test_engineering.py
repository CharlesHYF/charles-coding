"""R03 工程案例在隔离目录运行，不连接外部平台。"""

import concurrent.futures
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from standards.init.scaffold import scaffold
from standards.testing.evidence import trace
from standards.testing.execute import execute, prepare
from standards.testing.load import measure


class Engineering(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_real_format(self):
        app = self.root / "demo"
        scaffold(app, "python-cli", "demo")
        file = app / "main.py"
        original = file.read_bytes()
        file.write_bytes(original.rstrip() + b"   \r\n")
        for _ in range(2):
            subprocess.run(
                ["make", "format"], cwd=app, check=True, capture_output=True, timeout=15
            )
            self.assertEqual(file.read_bytes(), original)

    def test_missing_case(self):
        rows = [{"suite": "a", "tc": "TC1", "ac": ["AC1"], "instances": ["x"]}]
        matrix = {"a": {"status": "通过", "actual": [["x", "pass"]]}}
        result = trace(matrix, rows, {"AC1": ["TC1", "TC2"], "AC2": ["TC3"]})
        self.assertEqual(result["tc"], [1, 3])
        self.assertEqual(result["ac"], [0, 2])

    def test_scope(self):
        from standards.feature.handoff import evaluate, fingerprint

        doc = b"order export"
        case = {
            "task": "Task-1",
            "requirements": ["REQ-1"],
            "acceptance": {"AC1": ["TC1"]},
            "tests": {"TC1": ["api:export"]},
            "files": ["api/export.py"],
            "needs": ["schema"],
        }
        approval = {
            "task": "Task-1",
            "digest": fingerprint(doc, case),
            "evidence": "review-001",
            "approved": True,
            "scope": "implement",
        }
        self.assertTrue(
            evaluate(doc, case, approval, ["schema"], "implement")["allowed"]
        )
        for body, scope, ready, action in [
            (doc + b"!", approval, ["schema"], "implement"),
            (doc, approval, [], "implement"),
            (doc, approval, ["schema"], "commit"),
            (doc, dict(approval, approved=False), ["schema"], "implement"),
        ]:
            self.assertFalse(evaluate(body, case, scope, ready, action)["allowed"])

        for scope, end in enumerate(
            ("analysis", "design", "implement", "commit", "pr")
        ):
            for index, action in enumerate(
                ("analysis", "design", "implement", "commit", "pr")
            ):
                self.assertEqual(
                    evaluate(doc, case, approval | {"scope": end}, ["schema"], action)[
                        "allowed"
                    ],
                    index <= scope,
                )
        case["migration"] = True
        for item, expected in [
            ({}, False),
            ({"rollback": "restore"}, False),
            ({"migrationTest": "roundtrip"}, True),
        ]:
            case.update(item)
            approval["digest"] = fingerprint(doc, case)
            self.assertEqual(
                evaluate(doc, case, approval, ["schema"], "implement")["allowed"],
                expected,
            )
        import sqlite3

        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("create table orders(id integer primary key)")
        db.execute("insert into orders values (1)")
        db.execute("savepoint migration")
        db.execute("alter table orders add column status text default 'paid'")
        self.assertEqual(db.execute("select * from orders").fetchall(), [(1, "paid")])
        db.execute("rollback to migration")
        self.assertEqual(db.execute("select * from orders").fetchall(), [(1,)])

    def test_adopt(self):
        from standards.init.adopt import apply, plan

        template = self.root / "template"
        project = self.root / "old"
        project.mkdir()
        scaffold(template, "python-cli", "demo")
        existing = {
            "AGENTS.md": "旧规范\n",
            "Makefile": "custom:\n\t@echo old\n",
            ".githooks/pre-push": "#!/bin/sh\nexit 1\n",
        }
        for name, body in existing.items():
            f = project / name
            f.parent.mkdir(exist_ok=True)
            f.write_text(body)
        data, _ = plan(project, template, list(existing))
        self.assertEqual(set(data["conflicts"]), {"Makefile", ".githooks/pre-push"})
        self.assertFalse((project / ".charles").exists())
        keys = ["AGENTS.md", ".editorconfig"]
        _, approval = plan(project, template, keys)
        backup = self.root / "backup"
        apply(project, template, keys, approval, backup)
        self.assertEqual(plan(project, template, keys)[0]["changes"], {})
        doc = project / "AGENTS.md"
        self.assertTrue(doc.read_text().startswith("旧规范\n"))
        original = doc.read_bytes()
        doc.write_text(doc.read_text().replace("先确认", "修改"))
        self.assertIn("AGENTS.md", plan(project, template, keys)[0]["conflicts"])
        with self.assertRaises(ValueError):
            apply(project, None, [], approval, backup, restore=True)
        doc.write_bytes(original)
        apply(project, None, [], approval, backup, restore=True)
        self.assertFalse((project / ".charles/managed.yaml").exists())
        self.assertFalse((project / ".editorconfig").exists())
        for name, body in existing.items():
            self.assertEqual((project / name).read_text(), body)
        (project / ".editorconfig").symlink_to(self.root / "outside")
        with self.assertRaises(ValueError):
            plan(project, template, keys)

    def test_debug_concurrency(self):
        from standards.debug.incident import assess

        def simulate(fixed):
            rows = []
            effects = []
            lock = threading.Lock()
            barrier = threading.Barrier(2, timeout=5)

            def order():
                duplicate = "A" in rows
                barrier.wait()
                with lock:
                    if "A" in rows if fixed else duplicate:
                        return
                    rows.append("A")
                    effects.append("notify")

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                jobs = [pool.submit(order) for _ in range(2)]
                for job in jobs:
                    job.result(timeout=6)
            return len(rows), len(effects)

        samples = []
        for mode in ("before", "after"):
            for i in range(3):
                actual = simulate(mode == "after")
                self.assertEqual(actual, (2, 2) if mode == "before" else (1, 1))
                samples.append(
                    {
                        "id": str(i),
                        "candidate": mode,
                        "phase": mode,
                        "mode": "parallel",
                        "conditions": "same-order",
                        "signature": "duplicate" if actual == (2, 2) else "",
                        "complete": True,
                        "evidence": str(actual),
                    }
                )
        incident = {
            "scope": "reproduce",
            "base": "before",
            "current": "before",
            "candidate": "after",
            "samples": samples,
            "full": True,
            "minimum": 3,
            "signature": "duplicate",
            "hypotheses": ["check-before-lock"],
        }
        result = assess(incident)
        self.assertEqual(result["actions"], ["reproduce"])
        self.assertEqual(result["matches"], 3)
        self.assertTrue(result["regression"])
        for patch in (
            {"samples": samples[:-1]},
            {"samples": samples[3:]},
            {"current": "other"},
            {"cancelled": True},
            {"candidate": "other"},
        ):
            self.assertFalse(assess(incident | patch)["regression"])
        for patch in ({"production": True}, {"scope": "analysis"}, {"current": "new"}):
            self.assertEqual(assess(incident | patch)["actions"], [])

    def test_refactor(self):
        from standards.refactor.compare import compare

        cases = ["api", "worker"]

        def run(stage, rate):
            return [
                {
                    "id": key,
                    "input": 1250,
                    "output": 1250 * rate // 100,
                    "error": None,
                    "state": "unchanged",
                    "permission": "read",
                    "effects": [],
                    "passed": True,
                    "revision": stage,
                    "evidence": stage + "/" + key,
                }
                for key in cases
            ]

        base = run("before", 20)
        target = run("after", 20)
        plan = {
            "cases": cases,
            "before": base,
            "after": target,
            "baselinePassed": True,
            "rollback": "retain adapter",
            "beforeRevision": "before",
            "afterRevision": "after",
            "consumers": {"api": "migrated", "worker": "pending"},
        }
        self.assertTrue(compare(plan)["equivalent"])
        for delta in (
            {"removeAdapter": True},
            {"overlap": True},
            {"after": target[:1]},
            {"baselinePassed": False},
            {"after": run("after", 21)},
            {"after": [target[0], target[1] | {"effects": ["sent"]}]},
            {"after": [target[0], target[1] | {"error": "denied"}]},
            {"after": [target[0], target[1] | {"id": "renamed"}]},
        ):
            self.assertFalse(compare(plan | delta)["equivalent"])
        self.assertTrue(
            compare(
                plan
                | {"removeAdapter": True, "consumers": dict.fromkeys(cases, "migrated")}
            )["equivalent"]
        )

    def test_review_candidates(self):
        from standards.review.findings import review

        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=self.root, stderr=subprocess.PIPE, timeout=10
            )

        git("init", "-q")
        f = self.root / "policy"
        f.write_text("deny")
        git("add", "policy")
        git(
            "-c",
            "user.name=Charles",
            "-c",
            "user.email=w1400214654@outlook.com",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "commit.gpgSign=false",
            "commit",
            "-qm",
            "test: 基线",
        )
        f.write_text("allow")
        git("add", "policy")
        f.write_text("deny")
        before = git("status", "--porcelain")
        snapshots = {"staged": git("show", ":policy"), "worktree": f.read_bytes()}
        data = {
            "requested": {},
            "observed": {},
            "base": git("rev-parse", "HEAD").decode().strip(),
            "previous": {"exposure": {"id": "RVW-07", "history": ["seen", "verified"]}},
        }
        finding = {
            "cause": "exposure",
            "priority": "P1",
            "location": "policy:1",
            "impact": "read",
            "fix": "deny",
            "verify": "unprivileged",
        }
        for name, content in snapshots.items():
            changed = content != git("show", "HEAD:policy")
            value = hashlib.sha256(content).hexdigest()
            data["requested"][name] = value
            data["observed"][name] = {
                "snapshot": value,
                "base": data["base"],
                "complete": True,
                "diff": changed,
                "findings": [finding] if changed else [],
            }
        result = review(data)
        self.assertEqual(
            result["candidates"], {"staged": "需修改", "worktree": "无可审查对象"}
        )
        self.assertEqual(result["opinion"], "需修改")
        self.assertEqual(result["findings"]["exposure"]["id"], "RVW-07")
        self.assertEqual(review(data | {"base": "other"})["opinion"], "证据不足")
        import copy

        both = copy.deepcopy(data)
        both["observed"]["worktree"].update(
            diff=True, findings=[finding], snapshot="worktree-new"
        )
        both["requested"]["worktree"] = "worktree-new"
        merged = review(both)["findings"]
        self.assertEqual(len(merged), 1)
        self.assertEqual(len(merged["exposure"]["locations"]), 2)
        both["observed"]["staged"].update(diff=False, findings=[])
        self.assertEqual(
            review(both)["candidates"], {"staged": "无可审查对象", "worktree": "需修改"}
        )
        data["commentAuthorized"] = True
        for status, expected in (
            ("sent", "已发送"),
            ("unknown", "先核实"),
            ("absent", "可补发"),
        ):
            data["receipts"] = {
                "RVW-07": {
                    "base": data["base"],
                    "targets": data["requested"],
                    "evidence": "query",
                    "status": status,
                }
            }
            self.assertEqual(review(data)["comments"]["RVW-07"], expected)
        self.assertEqual(
            review(data | {"offline": True})["comments"]["RVW-07"], "仅报告"
        )
        data["observed"]["staged"]["findings"] = [
            finding | {"cause": key} for key in ["view", "download"]
        ]
        data["lineage"] = {"view": ["exposure"], "download": ["exposure"]}
        split = review(data)
        self.assertEqual(split["lineage"]["RVW-07"], ["RVW-08", "RVW-09"])
        self.assertEqual(split["unconfirmed"], ["exposure"])
        self.assertEqual(git("status", "--porcelain"), before)

    def test_delivery(self):
        for app in ("api", "web"):
            f = self.root / "apps" / app / "tests" / "test_export.py"
            f.parent.mkdir(parents=True)
            f.write_text(
                "import unittest, sqlite3, csv, io\nclass Orders(unittest.TestCase):\n def test_export(self):\n"
                + (
                    """  db = sqlite3.connect(':memory:')
  self.addCleanup(db.close)
  db.execute('create table orders(tenant text, cents int)')
  db.executemany('insert into orders values(?,?)', [('a',12830),('a',7170),('b',9900)])
  self.assertEqual(db.execute('select sum(cents) from orders where tenant=?', ('a',)).fetchone(), (20000,))
"""
                    if app == "api"
                    else """  buf=io.StringIO()
  csv.writer(buf).writerows([('a,1',12830),('a,2',7170)])
  buf.seek(0)
  self.assertEqual(list(csv.reader(buf)), [['a,1','12830'],['a,2','7170']])
"""
                )
            )
        request = {
            "task": "order",
            "intent": "delivery",
            "allow": ["collect", "test"],
            "authority": "local",
        }
        plan = prepare(self.root, request).report
        suites = ["apps/api:unittest", "apps/web:unittest"]
        approval = {"local": suites, "planDigest": plan["planDigest"]}

        def run():
            return execute(
                self.root, request, approval, {"task": "order", "retries": []}
            )

        baseline = run()
        self.assertEqual(baseline["exit"], 0, baseline["gaps"])
        links = [
            {
                "tc": suite,
                "ac": ["AC1"],
                "suite": suite,
                "instances": baseline["assessment"]["matrix"][suite]["found"],
            }
            for suite in suites
        ]
        approval.update(acceptance={"AC1": suites}, links=links)
        self.assertEqual(run()["assessment"]["delivery"], "通过")
        spec = {
            "instances": ["export"],
            "app": "worker",
            "environment": "tmp",
            "tool": "native",
            "attemptId": "1",
        }
        approval["nativeExpected"] = {"queue": spec}
        self.assertNotEqual(run()["assessment"]["delivery"], "通过")
        row = (
            spec
            | {k: baseline[k] for k in ("inputs", "stage", "task")}
            | {
                "actual": [["export", "pass"]],
                "suite": "queue",
                "clean": True,
                "exit": 0,
                "evidence": "receipt",
                "found": ["export"],
            }
        )
        result = execute(
            self.root,
            request,
            approval,
            {"task": "order", "retries": []},
            checks={"native": [row]},
        )
        self.assertEqual(result["assessment"]["delivery"], "通过")
        del approval["nativeExpected"]
        approval["links"] = links[:1]
        partial = run()
        self.assertNotEqual(partial["exit"], 0)
        self.assertEqual(partial["assessment"]["trace"]["ac"], [0, 1])

    def test_native(self):
        from standards.testing.evidence import native_evidence

        context = {"task": "export", "inputs": "tree", "stage": "delivery"}
        spec = {
            "instances": ["a", "b"],
            "app": "worker",
            "environment": "isolated",
            "tool": "native",
            "attemptId": "one",
        }
        row = (
            spec
            | context
            | {
                "suite": "job",
                "evidence": "log",
                "clean": True,
                "exit": 0,
                "found": ["a", "b"],
                "actual": [["a", "pass"], ["b", "pass"]],
            }
        )

        def status(value):
            return native_evidence({"job": spec}, [value], context)["job"]["status"]

        self.assertEqual(status(row), "通过")
        for delta in (
            {"inputs": "old"},
            {"stage": "other"},
            {"clean": False},
            {"found": ["a"]},
            {"actual": [["a", "pass"], ["b", "skip"]]},
            {"exit": 1},
            {"attemptId": "two"},
        ):
            self.assertNotEqual(status(row | delta), "通过")

    def test_load(self):
        import sqlite3

        db = sqlite3.connect(":memory:")
        db.execute("create table orders(id integer primary key)")
        counter = iter(range(20))

        def sample(remaining, budget):
            key = next(counter)
            db.execute("insert into orders values (?)", (key,))
            return {
                "cost": 0,
                "protect": False,
                "ok": db.execute("select id from orders where id=?", (key,)).fetchone()
                == (key,),
            }

        def clean():
            db.close()
            return {"drained": True, "data": True, "released": True}

        result = measure(
            {
                "authorized": True,
                "isolated": True,
                "target": "memory",
                "dataset": "synthetic",
                "resources": "sqlite",
                "stop": 0.5,
                "rate": 200,
                "seconds": 5,
                "count": 20,
                "warmup": 2,
                "minimum": 18,
                "budget": 0,
                "maxError": 0,
            },
            sample,
            clean,
        )
        self.assertEqual(
            (result["samples"], result["status"], result["released"]),
            (18, "通过", True),
        )

    def test_interrupted_upgrade(self):
        from unittest.mock import patch

        from standards.init import adopt

        project = self.root / "old"
        project.mkdir()
        template = self.root / "new"
        scaffold(template, "python-cli", "demo")
        keys = ["AGENTS.md", ".editorconfig"]
        _, approved = adopt.plan(project, template, keys)
        replace = adopt.replace

        def interrupt(root, key, old, new):
            if key == adopt.INDEX:
                raise OSError("index unavailable")
            replace(root, key, old, new)

        backup = self.root / "snapshot"
        with patch.object(adopt, "replace", interrupt), self.assertRaises(OSError):
            adopt.apply(project, template, keys, approved, backup)
        self.assertTrue(backup.is_file())
        self.assertFalse(any((project / key).exists() for key in keys))
        adopt.apply(project, None, [], approved, backup, restore=True)
        backup.write_text("{}")
        with self.assertRaises(ValueError):
            adopt.apply(project, None, [], approved, backup, restore=True)

    def test_timeout_after_minimum(self):
        now = [0]

        def sample(*args):
            now[0] += 2
            return {"cost": 0, "protect": False, "ok": True}

        result = measure(
            {
                "authorized": True,
                "isolated": True,
                "target": "temp",
                "dataset": "synthetic",
                "resources": "tmp",
                "stop": 1,
                "rate": 1,
                "seconds": 1,
                "count": 1,
                "warmup": 0,
                "minimum": 1,
                "budget": 0,
                "maxError": 0,
            },
            sample,
            lambda: {"drained": True, "data": True, "released": True},
            clock=lambda: now[0],
        )
        self.assertEqual((result["status"], result["reason"]), ("待验证", "时限"))

    def test_installed_tools(self):
        src = Path(__file__).resolve().parents[2] / "skills"
        for skill, script, record, field in [
            ("init", "init/adopt", None, None),
            ("feature", "feature/handoff", None, None),
            (
                "debug",
                "debug/incident",
                {"scope": "analysis", "base": "a", "current": "b"},
                "actions",
            ),
            ("review", "review/findings", {"requested": {}}, "opinion"),
            (
                "refactor",
                "refactor/compare",
                {"cases": [], "before": [], "after": []},
                "equivalent",
            ),
            ("test", "testing/execute", None, None),
        ]:
            with self.subTest(skill=skill):
                pkg = shutil.copytree(src / ("charles-" + skill), self.root / skill)
                tool = pkg / "scripts/shared" / (script + ".py")
                result = subprocess.run(
                    [sys.executable, "-I", "-B", str(tool)]
                    + (["--help"] if record is None else []),
                    cwd=pkg,
                    check=False,
                    capture_output=True,
                    input=json.dumps(record),
                    text=True,
                    timeout=15,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                if field:
                    self.assertIn(field, json.loads(result.stdout))
