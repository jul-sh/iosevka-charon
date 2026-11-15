"""Exercise generated outlines and attachment through the pinned optical/height range."""
import math
import subprocess
import tempfile
import unittest
from pathlib import Path

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen, replayRecording
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.varLib.varStore import VarStoreInstancer
import uharfbuzz as hb

from scripts.caleuche_variable import KERBEROS, variable


def polygon(*contours):
    pen = TTGlyphPen(None)
    for points in contours:
        pen.moveTo(points[0])
        for point in points[1:]:
            pen.lineTo(point)
        pen.closePath()
    return pen.glyph()


def rectangle(left, bottom, right, top):
    return polygon([(left, bottom), (left, top), (right, top), (right, bottom)])


def static_font(path, profile):
    """Small authored shapes expose body, counters, components, dots and fixed ascenders."""
    x, cap = profile['x_height'], profile['cap_height']
    glyphs = {'.notdef': rectangle(0, 0, 200, 200),
              'x': rectangle(50, 0, 350, x), 'a': rectangle(50, 0, 350, x),
              'a.alt': rectangle(60, 0, 340, x),
              'H': rectangle(50, 0, 350, cap), 'A': rectangle(50, 0, 350, cap),
              'h': polygon([(50, 0), (50, 741), (150, 741), (150, x),
                            (350, x), (350, 0), (250, 0), (250, x - 80),
                            (150, x - 80), (150, 0)]),
              'p': rectangle(50, -233, 150, x),
              'o': polygon([(50, 0), (50, x), (350, x), (350, 0)],
                           [(125, 80), (275, 80), (275, x - 80), (125, x - 80)]),
              'i': polygon([(50, 0), (50, x), (150, x), (150, 0)],
                           [(60, x + 60), (60, x + 100), (140, x + 100), (140, x + 60)]),
              'hyphen': rectangle(50, 200, 350, 240),
              'acutecomb': rectangle(50, 20, 100, 60)}
    for name, base, left, bottom in (('aacute', 'a', 125, x),
                                    ('hcircumflex', 'h', 25, 741),
                                    ('Aacute', 'A', 125, cap)):
        pen = TTGlyphPen(glyphs)
        pen.addComponent(base, (1, 0, 0, 1, 0, 0))
        pen.addComponent('acutecomb', (1, 0, 0, 1, left, bottom))
        glyphs[name] = pen.glyph()
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder(list(glyphs))
    builder.setupCharacterMap({ord(c): c for c in 'xaHAhpoi'} |
                              {ord('-'): 'hyphen', 0xE1: 'aacute', 0x125: 'hcircumflex',
                               0xC1: 'Aacute', 0x301: 'acutecomb'})
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics({g: (0 if g == 'acutecomb' else 443, 50) for g in glyphs})
    builder.setupHorizontalHeader(ascent=960, descent=-245)
    builder.setupNameTable({'familyName': 'Iosevka Caleuche', 'styleName': 'Regular',
                            'psName': path.stem, 'uniqueFontIdentifier': path.stem})
    style = path.stem.split('-', 1)[1]
    weight = next((w for name, w in [('Light', 300), ('Medium', 500), ('Bold', 700)] if style.startswith(name)), 400)
    builder.setupOS2(sxHeight=x, sCapHeight=cap, usWeightClass=weight,
                     fsSelection=1 if style.endswith('Italic') else 0)
    builder.setupPost(italicAngle=-14.3 if style.endswith('Italic') else 0)
    builder.setupMaxp()
    builder.font['head'].macStyle = 2 if style.endswith('Italic') else 0
    addOpenTypeFeaturesFromString(builder.font, f'''
        markClass acutecomb <anchor 75 20> @TOP;
        feature mark {{
            pos base x <anchor 200 {x + 20}> mark @TOP;
            pos base a <anchor 200 {x + 20}> mark @TOP;
            pos base h <anchor 100 761> mark @TOP;
            pos base H <anchor 200 {cap + 20}> mark @TOP;
        }} mark;
        feature kern {{ pos H x -20; }} kern;
        feature salt {{ sub a by a.alt; }} salt;
    ''')
    builder.save(path)


def bounds(glyph_set, name):
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    return pen.bounds


def contour_areas(glyph_set, name):
    recording = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(recording)
    contours, current = [], []
    for operation in recording.value:
        current.append(operation)
        if operation[0] in ('closePath', 'endPath'):
            pen = AreaPen({})
            replayRecording(current, pen)
            contours.append(pen.value)
            current = []
    return contours


def contour_points(font, name):
    coordinates, ends, _ = font['glyf'][name].getCoordinates(font['glyf'])
    start = 0
    for end in ends:
        yield list(coordinates[start:end + 1])
        start = end + 1


def box(points):
    return min(x for x, _ in points), min(y for _, y in points), max(x for x, _ in points), max(y for _, y in points)


def signed_area(points):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2


def base_anchor(font, name):
    for lookup in font['GPOS'].table.LookupList.Lookup:
        for table in lookup.SubTable:
            kind = lookup.LookupType
            if kind == 9:
                kind, table = table.ExtensionLookupType, table.ExtSubTable
            if kind == 4 and name in table.BaseCoverage.glyphs:
                index = table.BaseCoverage.glyphs.index(name)
                return table.BaseArray.BaseRecord[index].BaseAnchor[0]
    raise AssertionError(f'Missing above-mark base anchor for {name}')


def shape(font_data, text, location):
    font = hb.Font(hb.Face(font_data))
    font.set_variations(location)
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer)
    return [(info.codepoint, position.x_offset, position.y_offset, position.x_advance)
            for info, position in zip(buffer.glyph_infos, buffer.glyph_positions)]


def placed_mark(font, data, text, location):
    """Measure rendered attachment, including fonts with invisible mark helpers."""
    shaped = shape(data, text, location)
    glyph_set = font.getGlyphSet(location=location)
    visible = [(row, bounds(glyph_set, font.getGlyphName(row[0]))) for row in shaped]
    visible = [(row, box) for row, box in visible if box is not None]
    if len(visible) != 2:
        raise AssertionError(f'Expected two drawn glyphs in {text!r}, got {len(visible)}')
    (base_position, base), (mark_position, mark) = visible
    return (mark[1] + mark_position[2] - base[3] - base_position[2],
            mark[3] - mark[1], sum(row[3] for row in shaped))


class CaleucheVariableTest(unittest.TestCase):
    @staticmethod
    def samples(profile):
        heights = KERBEROS['axes']['YTLC']
        knots = sorted((float(size), values) for size, values in profile['targets'].items())
        for optical, values in knots:
            for height, expected in zip(heights, values):
                yield optical, height, expected
        # Both neighboring optical banks and the two signed height intervals.
        for (left, a), (right, b) in zip(knots, knots[1:]):
            yield (left + right) / 2, 500, (a[1] + b[1]) / 2
        default = next(values for size, values in knots if size == KERBEROS['axes']['opsz'][1])
        yield KERBEROS['axes']['opsz'][1], 475, (default[0] + default[1]) / 2
        yield KERBEROS['axes']['opsz'][1], 525, (default[1] + default[2]) / 2

    def test_profiles_through_generated_fonts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for style, profile in KERBEROS['profiles'].items():
                with self.subTest(style=style):
                    source = root / f'IosevkaCaleuche-{style}.ttf'
                    for values in profile['targets'].values():
                        self.assertLess(values[0], values[1])
                        self.assertLess(values[1], values[2])
                    static_font(source, profile)
                    output = variable(source, root / 'variable')
                    data, vf = output.read_bytes(), TTFont(output)
                    axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in vf['fvar'].axes}
                    self.assertEqual(axes, {tag: tuple(values) for tag, values in KERBEROS['axes'].items()})
                    self.assertEqual(axes['YTLC'], (450, 500, 550))
                    advances = {g: m[0] for g, m in TTFont(source)['hmtx'].metrics.items()}
                    for opsz, ytlc, expected in self.samples(profile):
                        with self.subTest(opsz=opsz, YTLC=ytlc):
                            location = {'opsz': opsz, 'YTLC': ytlc}
                            font = instantiateVariableFont(vf, location)
                            glyph_set = font.getGlyphSet()
                            self.assertAlmostEqual(font['OS/2'].sxHeight, expected, delta=1)
                            for name in ('x', 'a', 'a.alt', 'o', 'p'):
                                self.assertAlmostEqual(bounds(glyph_set, name)[3], expected, delta=1)
                            self.assertEqual(bounds(glyph_set, 'H')[3], profile['cap_height'])
                            self.assertEqual(bounds(glyph_set, 'h')[3], 741)
                            self.assertAlmostEqual(list(contour_points(font, 'h'))[0][3][1], expected, delta=1)
                            self.assertEqual(bounds(glyph_set, 'p')[1], -233)
                            self.assertEqual({g: m[0] for g, m in font['hmtx'].metrics.items()}, advances)
                            self.assertEqual((font['hhea'].ascender, font['hhea'].descender), (960, -245))
                            self.assertEqual(font['OS/2'].sCapHeight, profile['cap_height'])
                            self.assertAlmostEqual(font['OS/2'].yStrikeoutPosition, expected * 0.6, delta=1)
                            kern = next(l for l in font['GPOS'].table.LookupList.Lookup if l.LookupType == 2)
                            self.assertEqual(kern.SubTable[0].PairSet[0].PairValueRecord[0].Value1.XAdvance, -20)
                            self.assertAlmostEqual(base_anchor(font, 'x').YCoordinate, expected + 20, delta=1)
                            self.assertEqual(base_anchor(font, 'h').YCoordinate, 761)
                            self.assertEqual(base_anchor(font, 'H').YCoordinate, profile['cap_height'] + 20)
                            # A counter keeps its winding, stroke bands and open interior when lowered.
                            outer, inner = list(contour_points(font, 'o'))
                            self.assertLess(signed_area(outer), 0)
                            self.assertGreater(signed_area(inner), 0)
                            ob, ib = box(outer), box(inner)
                            self.assertLess(ob[0], ib[0]); self.assertLess(ib[2], ob[2])
                            self.assertLess(ob[1], ib[1]); self.assertLess(ib[3], ob[3])
                            self.assertAlmostEqual(ob[3] - ib[3], 80, delta=1)
                            # Shared accents remain rigid; x-height accents follow both directions.
                            self.assertEqual(bounds(glyph_set, 'acutecomb'), (50, 20, 100, 60))
                            for name, base_top in (('aacute', expected), ('hcircumflex', 741),
                                                   ('Aacute', profile['cap_height'])):
                                accent = box(list(contour_points(font, name))[-1])
                                self.assertAlmostEqual(accent[1] - base_top, 20, delta=1)
                                self.assertAlmostEqual(accent[3] - accent[1], 40, places=7)
                            # Dots move less than the stem but remain clear at both height extremes.
                            stem, dot = [box(points) for points in contour_points(font, 'i')]
                            self.assertAlmostEqual(stem[3], expected, delta=1)
                            self.assertGreater(dot[1] - stem[3], 0)
                            self.assertAlmostEqual(dot[3] - dot[1], 40, places=7)
                            hyphen = bounds(glyph_set, 'hyphen')
                            self.assertAlmostEqual(hyphen[3] - hyphen[1], 40, places=7)
                            self.assertGreaterEqual(((hyphen[1] + hyphen[3]) / 2 - 220)
                                                    * (expected - profile['x_height']), -1)
                            if style.endswith('Italic'):
                                point = list(contour_points(font, 'x'))[0][1]
                                self.assertAlmostEqual(point[0] - 50,
                                    (point[1] - profile['x_height']) * math.tan(math.radians(14.3)), delta=1.5)
                            # Shape real combining sequences, avoiding Unicode precomposition.
                            for base, top in (('x', expected), ('h', 741), ('H', profile['cap_height'])):
                                shaped = shape(data, base + '\u0301', location)
                                self.assertEqual(len(shaped), 2)
                                self.assertEqual(sum(row[3] for row in shaped), 443)
                                self.assertAlmostEqual(shaped[-1][2] + 20 - top, 20, delta=2)

    @unittest.skipUnless(Path('fonts/iosevkacaleuche/variable').is_dir(), 'requires built fonts')
    def test_built_family(self):
        root = Path('fonts/iosevkacaleuche')
        self.assertEqual(len(list((root / 'variable').glob('*.ttf'))), len(KERBEROS['profiles']))
        for style, profile in KERBEROS['profiles'].items():
            with self.subTest(style=style):
                static = TTFont(root / f'IosevkaCaleuche-{style}.ttf')
                vf = TTFont(root / 'variable' / f'IosevkaCaleuche-{style}[YTLC,opsz].ttf')
                self.assertEqual({g: m[0] for g, m in static['hmtx'].metrics.items()},
                                 {g: m[0] for g, m in vf['hmtx'].metrics.items()})
                self.assertEqual({a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in vf['fvar'].axes},
                                 {tag: tuple(values) for tag, values in KERBEROS['axes'].items()})
                self.assertEqual((vf['hhea'].ascender, vf['hhea'].descender), (960, -245))
                self.assertAlmostEqual(vf['post'].italicAngle, -14.3 if style.endswith('Italic') else 0, places=4)
                cmap, base_set = vf.getBestCmap(), static.getGlyphSet()
                fixed = {c: bounds(base_set, cmap[ord(c)]) for c in 'Hhp'}
                static_data = (root / f'IosevkaCaleuche-{style}.ttf').read_bytes()
                variable_data = (root / 'variable' / f'IosevkaCaleuche-{style}[YTLC,opsz].ttf').read_bytes()
                attachments = {base: placed_mark(static, static_data, base + '\u0301', {}) for base in 'xhH'}
                # This is a representative geometry/attachment scan, not all glyphs at every location.
                representatives = [cmap[ord(c)] for c in 'HxohpagiáĥÁ-']
                source_marks = {name: bounds(base_set, name) for name in representatives}
                counter_areas = {cmap[ord(c)]: contour_areas(base_set, cmap[ord(c)]) for c in 'og'}
                for opsz, ytlc, expected in self.samples(profile):
                    location = {'opsz': opsz, 'YTLC': ytlc}
                    glyph_set = vf.getGlyphSet(location=location)
                    self.assertEqual({g: glyph_set[g].width for g in representatives},
                                     {g: static['hmtx'][g][0] for g in representatives})
                    self.assertAlmostEqual(bounds(glyph_set, cmap[ord('x')])[3], expected, delta=1)
                    for c, index in [('H', 3), ('h', 3), ('p', 1)]:
                        self.assertAlmostEqual(bounds(glyph_set, cmap[ord(c)])[index], fixed[c][index], delta=1)
                    for name, source_areas in counter_areas.items():
                        actual_areas = contour_areas(glyph_set, name)
                        self.assertEqual(len(actual_areas), len(source_areas))
                        self.assertTrue(all(a * b > 0 for a, b in zip(source_areas, actual_areas)),
                                        f'Collapsed or reversed bowl/counter in {style} {name} at {location}')
                    for c in 'ĥÁ':
                        name = cmap[ord(c)]
                        # Whole fixed-ascender/capital accents retain their original upper edge.
                        self.assertAlmostEqual(bounds(glyph_set, name)[3], source_marks[name][3], delta=1)
                    for base, (gap, mark_height, advance) in attachments.items():
                        actual_gap, actual_height, actual_advance = placed_mark(vf, variable_data, base + '\u0301', location)
                        self.assertAlmostEqual(actual_gap, gap, delta=2)
                        self.assertAlmostEqual(actual_height, mark_height, places=6)
                        self.assertEqual(actual_advance, advance)
                    values = VarStoreInstancer(vf['MVAR'].table.VarStore, vf['fvar'].axes, vf.normalizeLocation(location))
                    deltas = {r.ValueTag: values[r.VarIdx] for r in vf['MVAR'].table.ValueRecord}
                    self.assertAlmostEqual(vf['OS/2'].sxHeight + deltas['xhgt'], expected, delta=1)

    def test_build_plan_matches_pinned_metrics(self):
        # Use Iosevka's actual expression evaluator: no second parser/interpolator in tests.
        subprocess.run(['node', '--input-type=module', '-e', """
            import fs from 'node:fs';
            import assert from 'node:assert/strict';
            import TOML from './sources/iosevka/node_modules/@iarna/toml/toml.js';
            import {applyMetricOverride} from './sources/iosevka/packages/param/src/metric-override.mjs';
            const plan = TOML.parse(fs.readFileSync('sources/private-build-plans.toml', 'utf8')).buildPlans.IosevkaCaleuche;
            const reference = JSON.parse(fs.readFileSync('sources/caleuche-kerberos.json', 'utf8'));
            for (const [weight, name] of [[300, 'Light'], [400, 'Regular'], [500, 'Medium'], [700, 'Bold']]) {
                for (const [slope, suffix] of [['Upright', ''], ['Italic', 'Italic']]) {
                    const style = name === 'Regular' && suffix ? 'Italic' : name + suffix;
                    const shape = {weight: plan.weights[name].shape, width: 443, slopeAngle: plan.slopes[slope].angle};
                    const metrics = {};
                    applyMetricOverride(metrics, plan.metricOverride, {shape});
                    assert.equal(metrics.xHeight, reference.profiles[style].x_height);
                    assert.equal(metrics.cap, reference.profiles[style].cap_height);
                    assert.equal(metrics.ascender, reference.ascender);
                    assert.equal(metrics.descender, reference.descender);
                    assert.equal(shape.slopeAngle, suffix ? reference.italic_angle : 0);
                }
            }
        """], check=True, cwd=Path(__file__).resolve().parents[1])

    def test_rejects_stale_statics(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'IosevkaCaleuche-Regular.ttf'
            static_font(source, {'x_height': 461, 'cap_height': 703})
            with self.assertRaisesRegex(ValueError, 'rebuild statics'):
                variable(source, Path(tmp) / 'variable')


if __name__ == '__main__':
    unittest.main()
