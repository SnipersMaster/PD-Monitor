"""python -m unittest reader.tests   (needs requirements-reader.txt)"""

import unittest
from pathlib import Path

from reading.profiles import PROFILES

from .engine import Unreadable, read_picture
from .extract import extract

SAMPLES = Path(__file__).parent.parent / "static/web/samples"
LAYOUTS = {category: layout for _name, category, layout in PROFILES}
SURE = 0.95


def line(text, x, y, confidence=0.99, width=80, height=20):
    return {"text": text, "confidence": confidence,
            "box": [[x, y], [x + width, y], [x + width, y + height], [x, y + height]]}


class ExtractTests(unittest.TestCase):
    TABLE = {"table": {"row": ["No"], "columns": {"fill": ["Fill"], "drain": ["Drain"]}}}

    def found(self, lines, layout):
        return {(f["key"], f["number"]): f["raw"] for f in extract(lines, layout)}

    def test_table(self):
        lines = [line("No", 0, 0), line("Fill", 200, 0), line("Drain", 400, 0),
                 line("1", 0, 60), line("2000", 200, 60), line("2100", 400, 62),
                 line("2", 0, 120), line("2200", 400, 120), line("1500", 200, 121),
                 line("3", 0, 180), line("7", 400, 180)]
        found = self.found(lines, self.TABLE)
        self.assertEqual(found, {("fill", 1): "2000", ("drain", 1): "2100", ("fill", 2): "1500", ("drain", 2): "2200"})

    def test_empty_cell_is_reported_as_empty(self):
        table = {"table": {"row": ["No"], "columns": {**self.TABLE["table"]["columns"], "uf": ["UF"]}}}
        lines = [line("No", 0, 0), line("Fill", 200, 0), line("Drain", 400, 0), line("UF", 600, 0),
                 line("1", 0, 60), line("2000", 200, 60), line("2100", 400, 60), line("100", 600, 60),
                 line("2", 0, 120), line("2300", 400, 120), line("300", 600, 120)]
        self.assertEqual(self.found(lines, table)["fill", 2], "")

    def test_nothing_to_read(self):
        for layout in LAYOUTS.values():
            self.assertEqual(extract([], layout), [])


class PhotoTests(unittest.TestCase):
    """The rule that matters: a value read wrongly must never look certain."""

    CAPD = [("07:10", "12:05", "2000", "2150", "150"), ("12:20", "17:00", "2000", "2100", "130"),
            ("17:15", "21:30", "2000", "2450", "450"), ("21:45", "06:50", "", "2480", "480")]

    def read(self, name, category):
        result = read_picture((SAMPLES / name).read_bytes(), LAYOUTS[category])
        return {(f["key"], f["number"]): f for f in result["fields"]}

    def check(self, found, truth, least_right):
        right = 0
        for place, value in truth.items():
            seen = found.get(place, {"raw": "", "confidence": 0})
            if seen["raw"].replace(" ", "") == value:
                right += 1
            elif seen["raw"] and seen["confidence"] >= SURE:
                hour = seen["raw"].split(":")[0]
                self.assertTrue(":" in value and int(hour) > 23, f"{place}: read {seen}, should be {value!r}")
        self.assertGreaterEqual(right, least_right)

    def test_capd_log(self):
        keys = ("capd_fill_time", "capd_drain_time", "capd_fill_volume", "capd_drain_volume", "capd_uf")
        truth = {(key, n): v for n, row in enumerate(self.CAPD, 1) for key, v in zip(keys, row)}
        self.check(self.read("capd-english.jpg", "capd_log"), {("capd_date", 0): "2026/12/20", **truth}, 19)

    def test_blood_pressure(self):
        truth = {("bp_systolic", 0): "134", ("bp_diastolic", 0): "82", ("pulse_rate", 0): "71"}
        self.check(self.read("blood-pressure.jpg", "blood_pressure"), truth, 3)

    def test_arabic_digits_are_never_certain(self):
        """The packaged model does not read Arabic-Indic digits, so these must come out unsure or empty."""
        for place, field in self.read("capd-arabic.jpg", "capd_log").items():
            if place[0].endswith(("volume", "uf", "time")):
                self.assertTrue(field["confidence"] < SURE or not any("0" <= c <= "9" for c in field["raw"]), (place, field))

    def test_not_a_picture(self):
        with self.assertRaises(Unreadable):
            read_picture(b"nothing", {})
