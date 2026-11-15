"""Measure real variable outlines rather than copying reference height constants."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables.TupleVariation import TupleVariation

from scripts.sync_caleuche_kerberos import (
    FontPair, gvar_optical_supports, optical_breakpoints, snapshot, write_snapshot,
)


def variable_fixture(path, units=1000, version="2.001"):
    def rectangle(top):
        pen = TTGlyphPen(None)
        pen.moveTo((50, 0))
        pen.lineTo((50, top))
        pen.lineTo((350, top))
        pen.lineTo((350, 0))
        pen.closePath()
        return pen.glyph()

    scale = units / 1000
    builder = FontBuilder(units, isTTF=True)
    order = [".notdef", "x", "H"]
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap({ord("x"): "x", ord("H"): "H"})
    builder.setupGlyf({".notdef": rectangle(200 * scale), "x": rectangle(500 * scale),
                       "H": rectangle(700 * scale)})
    builder.setupHorizontalMetrics({name: (600, 50) for name in order})
    builder.setupHorizontalHeader(ascent=960, descent=-245)
    builder.setupNameTable({"familyName": "Kerberos Fixture", "styleName": "Regular",
                            "uniqueFontIdentifier": path.stem, "psName": path.stem,
                            "version": f"Version {version}"})
    builder.setupOS2(sxHeight=round(500 * scale), sCapHeight=round(700 * scale))
    builder.setupPost()
    builder.setupMaxp()
    builder.setupFvar([
        ("wght", 300, 400, 700, "Weight"), ("opsz", 6, 12, 72, "Optical Size"),
        ("GRAD", -50, 0, 100, "Grade"), ("YTLC", 450, 500, 550, "Lowercase Height"),
    ], [])
    font = builder.font
    font["avar"] = newTable("avar")
    font["avar"].segments = {tag: {-1: -1, 0: 0, 1: 1} for tag in ("wght", "opsz", "GRAD", "YTLC")}
    font["avar"].segments["opsz"].update({2 / 60: .15, 6 / 60: .45})

    def change(axis, support, amount):
        amount = round(amount * scale)
        return TupleVariation({axis: support}, [(0, 0), (0, amount), (0, amount), (0, 0)] + [(0, 0)] * 4)

    variations = [change("opsz", (-1, -2 / 3, 0), 40),
                  change("opsz", (0, .3, 1), -20),
                  change("wght", (-1, -1, 0), -10),
                  change("wght", (0, 1, 1), 30),
                  change("YTLC", (-1, -1, 0), -50),
                  change("YTLC", (0, 1, 1), 50),
                  change("GRAD", (0, 1, 1), 10)]
    font["gvar"] = newTable("gvar")
    font["gvar"].variations = {".notdef": [], "x": variations, "H": deepcopy(variations)}
    font.save(path)
    font.close()


def drawn_snapshot():
    names = ("Light", "Regular", "Medium", "Bold", "LightItalic", "Italic", "MediumItalic", "BoldItalic")
    return {"ascender": 741, "descender": -233,
            "profiles": {name: {"x_height": 400 + index, "cap_height": 690 + index,
                                "targets": {"12": [1, 2]}}
                         for index, name in enumerate(names)}}


class SyncCaleucheKerberosTest(unittest.TestCase):
    def test_discovers_avar_and_gvar_only_knots_without_decoding_deltas(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "roman.ttf"
            variable_fixture(path)
            with TTFont(path, lazy=True) as font:
                raw = gvar_optical_supports(font)
                decoded = {value for variations in font["gvar"].variations.values()
                           for variation in variations for value in variation.axes.get("opsz", ())}
                self.assertEqual(raw, decoded | {0})
                # Public 16 only exists as a gvar support; 14 and 18 are avar knots.
                self.assertEqual(optical_breakpoints(font), [6, 8, 12, 14, 16, 18, 72])

    def test_export_uses_menu_weights_visible_outlines_and_normalized_units(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            roman, italic = root / "roman.ttf", root / "italic.ttf"
            variable_fixture(roman)
            variable_fixture(italic, units=2000)
            pinned = drawn_snapshot()
            result = snapshot(pinned, FontPair(roman, italic))
            self.assertEqual(result["axes"], {"opsz": [6, 12, 72], "YTLC": [450, 500, 550]})
            self.assertEqual(result["profiles"]["Regular"]["targets"]["12"], [450, 500, 550])
            self.assertEqual(result["profiles"]["Italic"]["targets"]["12"], [450, 500, 550])
            self.assertEqual(result["profiles"]["Medium"]["targets"]["12"], [460, 510, 560])
            self.assertEqual(result["profiles"]["Light"]["targets"]["12"], [440, 490, 540])
            self.assertEqual(result["profiles"]["Bold"]["targets"]["12"], [480, 530, 580])
            for name, profile in pinned["profiles"].items():
                for field in ("x_height", "cap_height"):
                    self.assertEqual(result["profiles"][name][field], profile[field])
            self.assertEqual(result["ascender"], 741)
            for style, path in (("roman", roman), ("italic", italic)):
                self.assertEqual(result["font_sources"][style]["sha256"], sha256(path.read_bytes()).hexdigest())
            self.assertEqual(pinned, drawn_snapshot())

    def test_rejects_mixed_versions_and_does_not_rewrite_identical_snapshot(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            roman, italic = root / "roman.ttf", root / "italic.ttf"
            variable_fixture(roman)
            variable_fixture(italic, version="2.002")
            with self.assertRaisesRegex(ValueError, "versions differ"):
                snapshot(drawn_snapshot(), FontPair(roman, italic))
            destination = root / "metrics.json"
            self.assertTrue(write_snapshot(destination, drawn_snapshot()))
            os.utime(destination, ns=(1_000_000_000, 1_000_000_000))
            self.assertFalse(write_snapshot(destination, drawn_snapshot()))
            self.assertEqual(destination.stat().st_mtime_ns, 1_000_000_000)

    def test_cli_accepts_explicit_woff2_inputs_and_new_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = []
            for style in ("roman", "italic"):
                path = root / f"{style}.ttf"
                variable_fixture(path)
                with TTFont(path) as font:
                    font.flavor = "woff2"
                    webfont = root / f"{style}.woff2"
                    font.save(webfont)
                    paths.append(webfont)
            output = root / "new" / "snapshot.json"
            subprocess.run([sys.executable, "scripts/sync_caleuche_kerberos.py", "--roman", str(paths[0]),
                            "--italic", str(paths[1]), "--output", str(output)],
                           check=True, cwd=Path(__file__).resolve().parents[1], capture_output=True)
            result = json.loads(output.read_text())
            self.assertEqual(result["font_sources"]["roman"]["sha256"], sha256(paths[0].read_bytes()).hexdigest())
            self.assertEqual(result["profiles"]["Regular"]["targets"]["12"], [450, 500, 550])

    def test_rejects_a_font_replaced_during_measurement(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            roman, italic = root / "roman.ttf", root / "italic.ttf"
            variable_fixture(roman)
            variable_fixture(italic)
            calls = 0

            def opening(*args, **kwargs):
                nonlocal calls
                font = TTFont(*args, **kwargs)
                calls += 1
                if calls == 1:
                    variable_fixture(roman, version="2.002")
                return font

            with patch("scripts.sync_caleuche_kerberos.TTFont", side_effect=opening):
                with self.assertRaisesRegex(ValueError, "changed while measuring"):
                    snapshot(drawn_snapshot(), FontPair(roman, italic))


if __name__ == "__main__":
    unittest.main()
