#!/usr/bin/env python3
"""Refresh Caleuche's pinned variable-height targets from actual Kerberos fonts.

The drawn static metrics stay unchanged. Only the variable targets, axes and
input provenance are refreshed; no font is rebuilt by this command.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import tempfile

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SNAPSHOT = ROOT / "sources/caleuche-kerberos.json"
HEIGHTS = (450, 500, 550)
WEIGHTS = (("Light", 300), ("Regular", 400), ("Medium", 500), ("Bold", 700))


@dataclass(frozen=True)
class Checkout:
    directory: Path


@dataclass(frozen=True)
class FontPair:
    roman: Path
    italic: Path


def font_pair(source: Checkout | FontPair) -> FontPair:
    match source:
        case FontPair():
            return source
        case Checkout(directory):
            base = directory / "fonts/variable"
            return FontPair(base / "Kerberos[GRAD,YTLC,opsz,wght].ttf",
                            base / "Kerberos-Italic[GRAD,YTLC,opsz,wght].ttf")


def gvar_optical_supports(font: TTFont) -> set[float]:
    """Read tuple headers without unpacking millions of outline-point deltas."""
    if "gvar" not in font:
        return set()
    data = font.reader["gvar"]
    major, minor, count, shared_count, shared_offset, glyph_count, flags, offset = struct.unpack_from(
        ">HHHHIHHI", data)
    if (major, minor) != (1, 0):
        raise ValueError(f"unsupported gvar version {major}.{minor}")
    axes = [axis.axisTag for axis in font["fvar"].axes]
    if count != len(axes):
        raise ValueError("gvar and fvar axis counts differ")
    optical = axes.index("opsz")

    def coordinates(position):
        values = struct.unpack_from(f">{count}h", data, position)
        return tuple(value / 16384 for value in values), position + 2 * count

    shared, position = [], shared_offset
    for _ in range(shared_count):
        values, position = coordinates(position)
        shared.append(values)
    size = 4 if flags & 1 else 2
    offsets = struct.unpack_from(f">{glyph_count + 1}{'I' if size == 4 else 'H'}", data, 20)
    factor = 1 if size == 4 else 2
    supports = set()
    for start, end in zip(offsets, offsets[1:]):
        if start == end:
            continue
        position = offset + start * factor
        tuples, tuple_data = struct.unpack_from(">HH", data, position)
        header_end, position = position + tuple_data, position + 4
        for _ in range(tuples & 0x0FFF):
            _, tuple_flags = struct.unpack_from(">HH", data, position)
            position += 4
            if tuple_flags & 0x8000:
                peak, position = coordinates(position)
            else:
                peak = shared[tuple_flags & 0x0FFF]
            if tuple_flags & 0x4000:
                first, position = coordinates(position)
                last, position = coordinates(position)
            else:
                first = tuple(min(value, 0) for value in peak)
                last = tuple(max(value, 0) for value in peak)
            if position > header_end:
                raise ValueError("gvar tuple headers overrun their data offset")
            supports.update((first[optical], peak[optical], last[optical]))
    return supports


def inverse_map(value: float, mapping: dict[float, float]) -> set[float]:
    """All inverse coordinates, including both ends of a plateau."""
    points = sorted(mapping.items())
    values = set()
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if y1 < y0:
            raise ValueError("optical avar mapping must be monotone")
        if y0 == y1:
            if abs(value - y0) < 1e-10:
                values.update((x0, x1))
        elif y0 - 1e-10 <= value <= y1 + 1e-10:
            values.add(x0 + (value - y0) * (x1 - x0) / (y1 - y0))
    return values


def optical_breakpoints(font: TTFont) -> list[float]:
    axis = next(axis for axis in font["fvar"].axes if axis.axisTag == "opsz")
    mapping = dict(font["avar"].segments["opsz"]) if "avar" in font else {-1: -1, 0: 0, 1: 1}
    normalized = {-1.0, 0.0, 1.0, *mapping}
    for value in gvar_optical_supports(font):
        normalized.update(inverse_map(value, mapping))
    quantum = max(axis.defaultValue - axis.minValue, axis.maxValue - axis.defaultValue) / 16384
    values = []
    for value in sorted(normalized):
        size = axis.defaultValue + value * (axis.defaultValue - axis.minValue if value < 0
                                           else axis.maxValue - axis.defaultValue)
        # F2Dot14 coordinates approximate intended integer sizes. Collapse their
        # sub-unit encoding noise before adding masters to the paired font.
        size = float(round(size)) if abs(size - round(size)) <= quantum else round(size, 6)
        if axis.minValue - quantum <= size <= axis.maxValue + quantum:
            values.append(size)
    return sorted(set(values))


def x_height(font: TTFont, location: dict[str, float]) -> int:
    glyphs = font.getGlyphSet(location=location)
    name = font.getBestCmap().get(ord("x"))
    if name is None:
        raise ValueError("Kerberos font has no lowercase x")
    pen = BoundsPen(glyphs)
    glyphs[name].draw(pen)
    if pen.bounds is None:
        raise ValueError("Kerberos lowercase x has no outline")
    return round(pen.bounds[3] * 1000 / font["head"].unitsPerEm)


def fingerprint(path: Path) -> tuple[int, int, int, int]:
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def snapshot(pinned: dict, pair: FontPair) -> dict:
    sources, sizes, axis_range = {}, set(), None
    payloads, fingerprints = {}, {}
    for style, path in (("roman", pair.roman), ("italic", pair.italic)):
        before = fingerprint(path)
        payloads[style] = path.read_bytes()
        after = fingerprint(path)
        if before != after:
            raise ValueError(f"{path.name}: font changed while reading; retry the export")
        fingerprints[style] = after
    for style, path in (("roman", pair.roman), ("italic", pair.italic)):
        data = payloads[style]
        with TTFont(BytesIO(data), lazy=True) as font:
            axes = {axis.axisTag: axis for axis in font["fvar"].axes}
            missing = {"opsz", "wght", "GRAD", "YTLC"} - axes.keys()
            if missing:
                raise ValueError(f"{path.name}: missing axes {sorted(missing)}")
            optical = axes["opsz"]
            current_range = (optical.minValue, optical.defaultValue, optical.maxValue)
            if axis_range is not None and axis_range != current_range:
                raise ValueError("Roman and Italic optical-size ranges differ")
            axis_range = current_range
            for height in HEIGHTS:
                if not axes["YTLC"].minValue <= height <= axes["YTLC"].maxValue:
                    raise ValueError(f"{path.name}: YTLC {height} is outside the font's range")
            if not axes["GRAD"].minValue <= 0 <= axes["GRAD"].maxValue:
                raise ValueError(f"{path.name}: grade 0 is outside the font's range")
            version = (font["name"].getDebugName(5) or "").removeprefix("Version ").split(";")[0]
            sources[style] = {"file": path.name, "style": style, "version": version,
                              "sha256": sha256(data).hexdigest(), "bytes": len(data)}
            sizes.update(optical_breakpoints(font))
    if sources["roman"]["version"] != sources["italic"]["version"]:
        raise ValueError("Roman and Italic font versions differ")
    result = json.loads(json.dumps(pinned))
    result.update(reference="https://github.com/jul-sh/Kerberos", version=sources["roman"]["version"],
                  font_sources=sources, axes={"opsz": list(axis_range), "YTLC": list(HEIGHTS)},
                  optical_breakpoints=sorted(sizes))
    for style, path in (("roman", pair.roman), ("italic", pair.italic)):
        with TTFont(BytesIO(payloads[style]), lazy=True) as font:
            for label, weight in WEIGHTS:
                if style == "italic":
                    label = "Italic" if label == "Regular" else label + "Italic"
                profile = result["profiles"][label]
                profile["targets"] = {
                    format(optical, ".6f").rstrip("0").rstrip("."): [
                        x_height(font, {"wght": weight, "opsz": optical, "GRAD": 0, "YTLC": height})
                        for height in HEIGHTS]
                    for optical in sorted(sizes)
                }
    for style, path in (("roman", pair.roman), ("italic", pair.italic)):
        if fingerprint(path) != fingerprints[style]:
            raise ValueError(f"{path.name}: font changed while measuring; retry the export")
    return result


def write_snapshot(path: Path, result: dict) -> bool:
    data = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode()
    if path.exists() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".kerberos-", delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(data)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kerberos-dir", type=Path,
                        default=Path(os.environ.get("KERBEROS_DIR", ROOT.parent / "Kerberos")))
    parser.add_argument("--roman", type=Path)
    parser.add_argument("--italic", type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_SNAPSHOT)
    args = parser.parse_args()
    if (args.roman is None) != (args.italic is None):
        parser.error("--roman and --italic must be provided together")
    source = FontPair(args.roman, args.italic) if args.roman is not None else Checkout(args.kerberos_dir)
    pair = font_pair(source)
    result = snapshot(json.loads(DEFAULT_SNAPSHOT.read_text()), pair)
    changed = write_snapshot(args.output, result)
    print(f"{'Updated' if changed else 'Unchanged'} {args.output}: Kerberos {result['version']}, "
          f"{len(result['optical_breakpoints'])} optical knots, YTLC450/500/550")


if __name__ == "__main__":
    main()
