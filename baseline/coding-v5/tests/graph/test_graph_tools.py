# -*- coding: utf-8 -*-
"""
画图工具测试：ASCII 对齐校验与 .drawio 结构校验；在线导出依赖网络与 Chrome，不在这里跑
创建日期：2026-12-01
修改日期：2026-12-01
"""

import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "graph"))
import check_ascii  # noqa: E402
import validate_drawio  # noqa: E402

GOOD_DRAWIO = (pathlib.Path(__file__).resolve().parent / "fixtures" / "good.drawio").read_text(encoding="utf-8")


class AsciiCheckTest(unittest.TestCase):
    """
    ASCII 图：中文按两列计算对齐，非 ASCII 画线字符与制表符被拦
    """

    def test_aligned_box_with_chinese_passes(self) -> None:
        lines = ["+--------+     +------+", "| 负责人 | --> | lead |", "+--------+     +------+"]
        self.assertEqual(check_ascii.check_block(lines, 1, "图"), [])

    def test_misaligned_box_is_reported(self) -> None:
        lines = ["+------+", "| 负责人 |", "+------+"]
        problems = check_ascii.check_block(lines, 1, "图")
        self.assertEqual(len(problems), 1)
        self.assertIn("边线错位", problems[0])

    def test_unicode_box_chars_and_tabs_are_reported(self) -> None:
        problems = check_ascii.check_block(["┌─┐", "|\ta|"], 1, "图")
        joined = "\n".join(problems)
        self.assertIn("非 ASCII 画线字符", joined)
        self.assertIn("制表符", joined)

    def test_markdown_only_checks_ascii_fences(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "doc.md"
            path.write_text("```text\n+------+\n| 负责人 |\n+------+\n```\n\n```ascii\n+--+\n|ab|\n+--+\n```\n", encoding="utf-8")
            self.assertEqual(check_ascii.check_path(path), [])

    def test_repository_diagrams_are_aligned(self) -> None:
        proc = subprocess.run([sys.executable, str(ROOT / "tools" / "graph" / "check_ascii.py"), str(ROOT / "skills"), str(ROOT / "README.md")], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout)


class DrawioValidateTest(unittest.TestCase):
    """
    .drawio 结构：根单元格、连线几何、端点、注释
    """

    def test_good_file_passes(self) -> None:
        errors, warnings = validate_drawio.check_xml(GOOD_DRAWIO, "好")
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_self_closing_edge_is_error(self) -> None:
        broken = GOOD_DRAWIO.replace('source="a" target="b">\n          <mxGeometry relative="1" as="geometry" />\n        </mxCell>', 'source="a" target="b" />')
        errors, _ = validate_drawio.check_xml(broken, "坏")
        self.assertTrue(any_contains(errors, "relative"))

    def test_missing_root_and_dangling_target(self) -> None:
        broken = GOOD_DRAWIO.replace('<mxCell id="1" parent="0" />', "").replace('target="b"', 'target="zzz"')
        errors, _ = validate_drawio.check_xml(broken, "坏")
        self.assertTrue(any_contains(errors, "根单元格"))
        self.assertTrue(any_contains(errors, "zzz"))

    def test_double_dash_comment_is_error(self) -> None:
        errors, _ = validate_drawio.check_xml(GOOD_DRAWIO.replace("<root>", "<root><!-- a -- b -->"), "坏")
        self.assertTrue(any_contains(errors, "注释"))

    def test_off_grid_coordinate_is_warning(self) -> None:
        errors, warnings = validate_drawio.check_xml(GOOD_DRAWIO.replace('x="40" y="40"', 'x="45" y="40"', 1), "偏")
        self.assertEqual(errors, [])
        self.assertTrue(any_contains(warnings, "x=45"))

    def test_repository_diagrams_are_valid(self) -> None:
        files: list[str] = []
        for path in sorted((ROOT / "assets" / "diagrams").glob("*.drawio")):
            files.append(str(path))
        self.assertTrue(files)
        proc = subprocess.run([sys.executable, str(ROOT / "tools" / "graph" / "validate_drawio.py"), *files], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        for path in files:
            self.assertTrue(pathlib.Path(path).with_suffix(".png").exists(), f"{path} 缺少同名 PNG")


def any_contains(items: list[str], needle: str) -> bool:
    """
    列表中是否有元素包含指定文本
    """
    for item in items:
        if needle in item:
            return True
    return False


if __name__ == "__main__":
    unittest.main()
