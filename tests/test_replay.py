"""Integration checks run when a private evidence pack is installed."""

import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote

from tableqa.archive import ANSWER_HASHES, DEFAULT_DATA, FINAL_HASH, read
from tableqa.replay import replay
from tableqa.workbooks import read_xlsx_answers, sha256_file


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.append(dict(attrs)["href"])


@unittest.skipUnless(
    (DEFAULT_DATA / "manifest.json").exists(), "private pack not installed"
)
class ReplayTests(unittest.TestCase):
    def test_protected_data_dir(self):
        with self.assertRaises(ValueError):
            replay(DEFAULT_DATA, DEFAULT_DATA / "out")

    def test_blind_replay(self):
        def guarded(path, *args, **kwargs):
            if path.resolve().is_relative_to((DEFAULT_DATA / "final").resolve()):
                self.fail("blind replay read a reference file")
            return op(path, *args, **kwargs)

        op = Path.open
        with tempfile.TemporaryDirectory() as d, patch.object(Path, "open", guarded):
            out = Path(d)
            result = replay(DEFAULT_DATA, out, verify_original=False)
            self.assertIsNone(result["original_match"])
            self.assertEqual(result["answer_digest"], ANSWER_HASHES[3])
            self.assertEqual(len(read(out / "prompts.json")), 77)
            study = read(out / "study.json")
            self.assertEqual(len(study), 19)
            self.assertIsNone(study[-1]["prior_score"])
            self.assertEqual(study[-1]["coordinate_matches"], 301)

    @unittest.skipUnless(
        (DEFAULT_DATA / "final/submit-83.5.xlsx").exists(), "no reference"
    )
    def test_full_replay(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            result = replay(DEFAULT_DATA, out)
            self.assertTrue(result["original_match"])
            for key, value in dict(
                questions=908,
                files=89,
                pages=97,
                coordinates=302,
                expressions=367,
                structures=39,
                checks=55,
                historical_runs=18,
                changes=[11, 9, 68, 12],
            ).items():
                self.assertEqual(result[key], value, key)
            original = DEFAULT_DATA / "final/submit-83.5.xlsx"
            self.assertEqual(sha256_file(original), FINAL_HASH)
            self.assertEqual(
                read_xlsx_answers(original), read_xlsx_answers(out / "submit.xlsx")
            )
            changes = read(out / "changes.json")
            self.assertEqual(len(changes), 12)
            for item in changes:
                self.assertEqual(item["revisions"]["r3"]["value"], item["answer"])
            report = Links()
            report.feed((out / "report.html").read_text(encoding="utf8"))
            self.assertEqual(len(report.hrefs), 908)
            if DEFAULT_DATA.drive == out.drive:
                for url in set(report.hrefs):
                    path = (out / unquote(url)).resolve()
                    self.assertTrue(
                        path.is_relative_to((DEFAULT_DATA / "raw/files").resolve())
                    )
                    self.assertTrue(path.is_file())
