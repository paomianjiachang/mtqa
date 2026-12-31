import tempfile
import unittest
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from scripts.check_public import audit
from tableqa.archive import answer_digest, read, verify_files, write
from tableqa.calibrate import clean
from tableqa.compute import Engine, arithmetic, fmt, fraction, number, rounded
from tableqa.demo import run
from tableqa.policy import Policy
from tableqa.qwen import infer, locate
from tableqa.report import card
from tableqa.schema import convert, header_extent, valid, validate_answer
from tableqa.workbooks import Question, resolve_source

Q = Question(1, "t.png", "t.png", "structure", "恢复两列表头", "表", "json")


class CoreTests(unittest.TestCase):
    def test_synthetic_pipeline(self):
        result = run()
        self.assertEqual(result["answer"], "39")
        self.assertTrue(result["valid"])
        self.assertEqual(header_extent(result["header"]), (1, True))
        self.assertIn("163", result["trace"][0])

    def test_merged_cells(self):
        header = dict(rows=3, cols=2, cells=[[0, 0, 1, 2, "销量"]])
        self.assertTrue(valid(Q, convert(Q, header)))
        for cell in [
            [0, 1, 1, 1, "X"],
            [2, 1, 2, 1, "X"],
            [1, 0, 0, 1, "X"],
            [False, 1, 1, 1, "X"],
        ]:
            with self.subTest(cell=cell):
                bad = dict(header, cells=header["cells"] + [cell])
                self.assertFalse(valid(Q, convert(Q, bad)))
        self.assertFalse(valid(replace(Q, question="恢复整个表格"), convert(Q, header)))

    def test_bad_values(self):
        for typ, value in [
            ("number", "10%"),
            ("number", "NaN"),
            ("string", " "),
            ("json", '{"a":1,"a":2}'),
            ("json_array", "[null]"),
            ("json_array", "[NaN]"),
            ("json_array", "{}"),
        ]:
            with self.subTest(value=value):
                self.assertFalse(validate_answer(typ, "extract", value)["ok"])
        self.assertTrue(validate_answer("json_array", "extract", '[1,"",0]')["ok"])

    def test_decimal_and_rational(self):
        for expression in ("0.1+0.2", "max(2,9)-min(7,4)", "(3+5)/2", "-1.005"):
            self.assertEqual(Fraction(arithmetic(expression)), fraction(expression))
        self.assertEqual(fmt(Decimal("-1.005"), 2), "-1.01")
        self.assertEqual(rounded(Fraction(-1005, 1000), 2), Fraction(-101, 100))
        self.assertEqual(number("（1,230.50）"), "-1230.50")
        self.assertIsNone(number("2026年"))

    def test_operators_restricted(self):
        for function in (arithmetic, fraction):
            for expression in ("foo()", "1**5", "n", "2<<3"):
                with self.assertRaises(ValueError):
                    function(expression)
        with self.assertRaises(ValueError):
            Engine({1: Q}, {}, "1 1 0:0\n1 1 1:0")

    def test_compare_without_rewriting_output(self):
        self.assertEqual(clean("number", "1,000", 0), Decimal(1000))
        self.assertNotEqual(clean("string", "Ａ B", 0), clean("string", "ab", 0))
        self.assertEqual(clean("string", "Ａ B", 1), clean("string", "ab", 1))
        self.assertNotEqual(
            clean("json_array", "[1,2]", 1), clean("json_array", "[2,1]", 1)
        )
        self.assertEqual(
            answer_digest({1: "a", 2: "b"}), answer_digest({2: "b", 1: "a"})
        )

    def test_final_requires_stability_and_numeric_evidence(self):
        meta = {
            "category": "数值",
            "format": "number",
            "opts": {},
            "calc": {"result": "17"},
        }
        policy = Policy({1: Q}, {1: meta}, {1: "16"})
        option = {
            "id": 1,
            "value": "17",
            "signals": ["initial", "solve"],
            "positive": 12,
            "stable": 10,
        }
        self.assertIn(1, policy.final({}, [option]))
        for update in [
            dict(stable=9),
            dict(positive=11),
            dict(value="18"),
            dict(signals=["solo"]),
        ]:
            self.assertEqual(policy.final({}, [dict(option, **update)]), {})
        meta["proof"] = {"answer": "19"}
        self.assertEqual(policy.final({}, [option]), {})

    def test_source_and_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "058.pdf").touch()
            self.assertEqual(resolve_source("58.pdf", root), "058.pdf")
            with self.assertRaises(ValueError):
                resolve_source("../058.pdf", root)
            write(root / "manifest.json", {})
            with self.assertRaisesRegex(ValueError, "指纹"):
                verify_files(root)

    def test_localization(self):
        self.assertEqual(len(locate(Q, [], 120, 500)), 2)
        question = replace(Q, question_type="extract", question="销量多少")
        self.assertEqual(
            locate(question, [[0, 480, 110, 499, "销量", 1]], 120, 500),
            [[0, 270, 120, 500]],
        )

    def test_no_cloud_by_default(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "pages").mkdir()
            write(root / "pages/index.json", {})
            with (
                patch("tableqa.qwen.prepare", return_value=({}, "digest", {"id": 1})),
                patch("tableqa.qwen.os.environ.get", side_effect=AssertionError),
            ):
                self.assertEqual(infer({1: Q}, [1], root, root), {})
            self.assertEqual(read(root / "previews/1.json"), {"id": 1})
            self.assertFalse((root / "candidates").exists())
            with self.assertRaises(ValueError):
                infer({1: Q}, [1, 1], root, root)

    def test_html_escaping(self):
        raw = "<script>alert(0)</script>"
        item = dict(
            id=1,
            source="t#.png",
            category="结构",
            question=raw,
            base="",
            answer=raw,
            proof=None,
            revisions={},
            alternatives={"x": raw},
            pages=[],
        )
        html = card(item, Path("data"), Path("report"))
        self.assertNotIn(raw, html)
        self.assertIn("t%23.png", html)

    def test_release_guard(self):
        for name, data in [
            ("runs/data.json", b"{}"),
            ("docs/report.md", b"sk-" + b"Z" * 30),
            ("tests/a.py", b"a\0b"),
        ]:
            self.assertTrue(audit(name, "100644", "0", data))
        self.assertFalse(audit("tableqa/a.py", "100644", "0", b"print(1)"))
