#!/usr/bin/env python3
"""Build the WMDE cursor themes from their SVG sources.

Usage: build.py <icons-dir>

Writes four themes into <icons-dir> (normally /usr/share/icons):

    WMDE-cursors                dark arrow, Qogir shapes (the default)
    WMDE-cursors-white          white arrow, Qogir shapes
    WMDE-Classic-cursors        dark arrow, We10XOS shapes recoloured
    WMDE-Classic-cursors-white  white arrow, We10XOS shapes

Each theme carries both formats: `cursors/` (Xcursor, for clients that draw their own
cursor) and `cursors_scalable/` (SVG plus metadata.json, the KDE layout the compositor
rasterises at the exact output scale).

Needs only python3 and rsvg-convert. Nothing is written into the source tree.
"""

import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent

# The sources draw every shape on a 32-unit canvas and declare it as nominal size 24.
CANVAS = 32
BASE_NOMINAL = 24
NOMINAL_SIZES = (24, 30, 36, 48, 60, 72)

THEMES = (
    # directory, index Name, source set, svg directory, recolour to a dark arrow
    ("WMDE-cursors", "WMDE Cursors", "qogir", "svg", False),
    ("WMDE-cursors-white", "WMDE Cursors White", "qogir", "svg-Dark", False),
    ("WMDE-Classic-cursors", "WMDE Classic Cursors", "classic", "svg", True),
    ("WMDE-Classic-cursors-white", "WMDE Classic Cursors White", "classic", "svg", False),
)

# CSS cursor names a Wayland client may ask for, with the legacy names that also count.
# A theme missing one of these fails the build: a client would get the fallback arrow.
REQUIRED = {
    "default": ("left_ptr", "arrow"),
    "pointer": ("hand2", "hand"),
    "text": ("xterm",),
    "wait": ("watch",),
    "progress": ("left_ptr_watch",),
    "help": ("question_arrow", "left_ptr_help"),
    "crosshair": ("cross",),
    "move": ("fleur",),
    "not-allowed": ("crossed_circle",),
    "ew-resize": ("h_double_arrow", "sb_h_double_arrow"),
    "ns-resize": ("v_double_arrow", "sb_v_double_arrow"),
    "nw-resize": ("top_left_corner",),
    "ne-resize": ("top_right_corner",),
    "sw-resize": ("bottom_left_corner",),
    "se-resize": ("bottom_right_corner",),
    "w-resize": ("left_side",),
    "e-resize": ("right_side",),
    "n-resize": ("top_side",),
    "s-resize": ("bottom_side",),
    "grab": (),
    "grabbing": (),
    "col-resize": (),
    "row-resize": (),
    "all-scroll": (),
    "copy": (),
    "alias": (),
    "no-drop": (),
    "cell": (),
    "context-menu": (),
    "vertical-text": (),
    "zoom-in": (),
    "zoom-out": (),
    "nwse-resize": (),
    "nesw-resize": (),
}

# We10XOS draws each body as an outline element in #151515 followed by its fill in white.
# The dark variant swaps exactly those pairs; badge circles and the white glyphs on them
# come outside a pair and keep their colours.
OUTLINE = "#151515"
WHITES = ("#fff", "#ffffff", "#fefefe")
COLOUR = re.compile(r'(fill|stroke)(="|:)(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b')
# The magnifier's second pair is its lens and glyph, already dark-on-white in both variants.
FIRST_PAIR_ONLY = ("zoom-in", "zoom-out")


def to_dark(svg: str, first_pair_only: bool = False) -> str:
    pending = 0
    swapped = 0

    def swap(m: re.Match) -> str:
        nonlocal pending, swapped
        prop, sep, colour = m.group(1), m.group(2), m.group(3).lower()
        if first_pair_only and swapped:
            return m.group(0)
        if colour == OUTLINE:
            pending += 1
            return f"{prop}{sep}#ffffff"
        if pending and prop == "fill" and colour in WHITES:
            pending -= 1
            if not pending:
                swapped += 1
            return f"{prop}{sep}{OUTLINE}"
        return m.group(0)

    return COLOUR.sub(swap, svg)


def read_config(path: Path):
    """The 24-nominal frames of one shape: [(svg name, xhot, yhot, delay)]."""
    frames = []
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[0] != str(BASE_NOMINAL):
            continue
        delay = int(parts[4]) if len(parts) > 4 else 0
        name = Path(parts[3]).stem
        frames.append((name, int(parts[1]), int(parts[2]), delay))
    if not frames:
        sys.exit(f"{path}: no {BASE_NOMINAL}-nominal frames")
    return frames


def read_aliases(path: Path):
    """cursorList lines are `<link name> <target>`."""
    pairs = []
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 2:
            pairs.append((parts[0], parts[1]))
    return pairs


def decode_png(data: bytes):
    """Width, height and straight RGBA rows of an 8-bit RGBA PNG (what rsvg-convert writes)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat = 8, b""
    width = height = 0
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos : pos + 8])
        body = data[pos + 8 : pos + 8 + length]
        if kind == b"IHDR":
            width, height, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if (depth, colour, interlace) != (8, 6, 0):
                raise ValueError(f"unsupported PNG: depth {depth} colour {colour}")
        elif kind == b"IDAT":
            idat += body
        pos += 12 + length
    raw = zlib.decompress(idat)
    stride = width * 4
    out = bytearray(height * stride)
    prev = bytearray(stride)
    for y in range(height):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - 4] if i >= 4 else 0
            b = prev[i]
            c = prev[i - 4] if i >= 4 else 0
            if f == 1:
                line[i] = (line[i] + a) & 0xFF
            elif f == 2:
                line[i] = (line[i] + b) & 0xFF
            elif f == 3:
                line[i] = (line[i] + ((a + b) >> 1)) & 0xFF
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        out[y * stride : (y + 1) * stride] = line
        prev = line
    return width, height, out


def to_xcursor_pixels(rgba: bytearray) -> bytes:
    """Straight RGBA -> premultiplied ARGB words, little-endian (B, G, R, A bytes)."""
    out = bytearray(len(rgba))
    for i in range(0, len(rgba), 4):
        r, g, b, a = rgba[i], rgba[i + 1], rgba[i + 2], rgba[i + 3]
        out[i] = (b * a + 127) // 255
        out[i + 1] = (g * a + 127) // 255
        out[i + 2] = (r * a + 127) // 255
        out[i + 3] = a
    return bytes(out)


def render(svg: Path, px: int, tmp: Path):
    png = tmp / "frame.png"
    subprocess.run(
        ["rsvg-convert", "-w", str(px), "-h", str(px), "-o", str(png), str(svg)], check=True
    )
    return decode_png(png.read_bytes())


def write_xcursor(path: Path, images):
    """images: [(nominal, width, height, xhot, yhot, delay, pixels)], grouped by nominal."""
    toc, chunks = b"", b""
    pos = 16 + 12 * len(images)
    for nominal, w, h, xhot, yhot, delay, pixels in images:
        toc += struct.pack("<III", 0xFFFD0002, nominal, pos)
        chunk = struct.pack("<9I", 36, 0xFFFD0002, nominal, 1, w, h, xhot, yhot, delay) + pixels
        chunks += chunk
        pos += len(chunk)
    path.write_bytes(struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(images)) + toc + chunks)


def link_aliases(directory: Path, aliases):
    for name, target in aliases:
        link = directory / name
        if (directory / target).exists() and not link.exists() and not link.is_symlink():
            link.symlink_to(target)


def check_coverage(theme: str, directory: Path):
    missing = [
        css
        for css, legacy in REQUIRED.items()
        if not any((directory / n).exists() for n in (css, *legacy))
    ]
    if missing:
        sys.exit(f"{theme}: {directory.name} lacks {', '.join(missing)}")


def build_theme(dest: Path, directory: str, name: str, source: str, svg_dir: str, dark: bool):
    src = HERE / source
    out = dest / directory
    if out.exists():
        shutil.rmtree(out)
    xcursors = out / "cursors"
    scalable = out / "cursors_scalable"
    xcursors.mkdir(parents=True)
    scalable.mkdir()
    aliases = read_aliases(src / "cursorList")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for config in sorted((src / "config").glob("*.cursor")):
            shape = config.stem
            frames = read_config(config)
            shape_dir = scalable / shape
            shape_dir.mkdir()

            # The SVGs the shape is drawn from, recoloured once if the theme needs it.
            svgs = {}
            for frame, *_ in frames:
                text = (src / svg_dir / f"{frame}.svg").read_text()
                svg = shape_dir / f"{frame}.svg"
                svg.write_text(to_dark(text, frame in FIRST_PAIR_ONLY) if dark else text)
                svgs[frame] = svg

            (shape_dir / "metadata.json").write_text(
                json.dumps(
                    [
                        {
                            "filename": f"{frame}.svg",
                            "hotspot_x": xhot,
                            "hotspot_y": yhot,
                            "nominal_size": BASE_NOMINAL,
                            **({"delay": delay} if delay else {}),
                        }
                        for frame, xhot, yhot, delay in frames
                    ],
                    indent=4,
                )
                + "\n"
            )

            images = []
            for nominal in NOMINAL_SIZES:
                px = round(CANVAS * nominal / BASE_NOMINAL)
                for frame, xhot, yhot, delay in frames:
                    w, h, rgba = render(svgs[frame], px, tmp)
                    scale = nominal / BASE_NOMINAL
                    images.append(
                        (
                            nominal,
                            w,
                            h,
                            min(int(xhot * scale), w - 1),
                            min(int(yhot * scale), h - 1),
                            delay,
                            to_xcursor_pixels(rgba),
                        )
                    )
            write_xcursor(xcursors / shape, images)

    link_aliases(xcursors, aliases)
    link_aliases(scalable, aliases)
    check_coverage(directory, xcursors)
    check_coverage(directory, scalable)
    # A cursor-only theme by the icon theme spec: [Icon Theme] with no Directories, which is
    # what icon theme pickers use to leave it out. The Name says "Cursors" so it never reads
    # as the WMDE icon theme. No Hidden=true: the spec hides such a theme from every theme
    # picker, cursor pickers included.
    (out / "index.theme").write_text(
        f"[Icon Theme]\nName={name}\nComment=WMDE cursor theme\n"
    )


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        build_theme(dest, *theme)
        print(f"built {theme[0]}")


if __name__ == "__main__":
    main()
