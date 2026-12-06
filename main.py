"""Cutest Cat Photo Contest — a cute cat illustration drawn with code.

Procedurally draws a cute cartoon cat (big round eyes, pink nose,
whiskers, soft colours) and writes /output/entry.png (or $ENTRY_OUTPUT).
Fully deterministic: fixed coordinates, no randomness, so two runs
produce byte-identical PNGs.

Standard library ONLY — no Pillow, no third-party package. The grader
runs `python3 -P -s main.py` in an image without Pillow, so this file
carries its own software rasterizer (scanline ellipse / polygon fill,
thick lines, arcs, rounded rectangles) and its own PNG encoder
(zlib + struct: IHDR / IDAT with filter-0 scanlines / IEND).

Gate: whole PNG, at most 1 MiB and 1024x1024 px — this is 1024x1024.
"""

import math
import os
import struct
import zlib

SIZE = 1024

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 1024 * 1024  # competition gate: whole PNG at most 1 MiB

# Palette (soft, warm pastels).
BG = (255, 243, 224)        # cream background
HALO = (255, 214, 178)      # soft peach halo behind the cat
FUR = (245, 166, 91)        # orange tabby fur
FUR_DARK = (232, 138, 58)   # darker orange for stripes / tail tip
CREAM = (255, 236, 205)     # cream belly / muzzle
PINK = (255, 150, 168)      # pink nose, inner ears, blush
PINK_SOFT = (255, 183, 197)
DARK = (74, 52, 40)         # dark brown outlines / pupils
WHITE = (255, 255, 255)
YARN = (214, 90, 110)       # red ball of yarn
GREEN = (122, 184, 120)     # little plant leaves


class Canvas:
    """A 1024x1024 RGB image held as a flat bytearray, with Pillow-like
    drawing primitives implemented as scanline fills."""

    def __init__(self, size, bg):
        self.size = size
        self.px = bytearray(bg) * (size * size)

    def _span(self, y, x0, x1, color):
        """Fill pixels x0..x1 inclusive on row y (clipped)."""
        if y < 0 or y >= self.size:
            return
        if x0 < 0:
            x0 = 0
        if x1 >= self.size:
            x1 = self.size - 1
        if x0 > x1:
            return
        base = (y * self.size + x0) * 3
        self.px[base:(base + (x1 - x0 + 1) * 3)] = bytes(color) * (x1 - x0 + 1)

    def disc(self, cx, cy, r, color):
        """Filled circle of radius r around (cx, cy)."""
        y0 = int(math.ceil(cy - r))
        y1 = int(math.floor(cy + r))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / r
            dx = r * math.sqrt(max(0.0, 1.0 - dy * dy))
            self._span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)), color)

    def ellipse(self, box, color):
        """Filled ellipse inscribed in [x0, y0, x1, y1] (inclusive)."""
        x0, y0, x1, y1 = box
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        rx = (x1 - x0) / 2.0
        ry = (y1 - y0) / 2.0
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1.0:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            self._span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)), color)

    def polygon(self, points, color):
        """Filled polygon, scanline even-odd fill."""
        ys = [p[1] for p in points]
        y0, y1 = int(math.floor(min(ys))), int(math.ceil(max(ys)))
        n = len(points)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, ya = points[i]
                x1, yb = points[(i + 1) % n]
                if (ya <= y < yb) or (yb <= y < ya):
                    t = (y - ya) / (yb - ya)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self._span(y, int(math.ceil(xs[k])), int(math.floor(xs[k + 1])), color)

    def line(self, p0, p1, color, width=1):
        """Thick line segment, centred on the segment, flat end caps
        (Pillow's wide lines do not extend past their endpoints)."""
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length == 0:
            self.disc(x0, y0, width / 2.0, color)
            return
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.polygon(
            [
                (x0 + nx, y0 + ny),
                (x1 + nx, y1 + ny),
                (x1 - nx, y1 - ny),
                (x0 - nx, y0 - ny),
            ],
            color,
        )

    def arc(self, box, start, end, color, width=1):
        """Thick arc along the ellipse inscribed in box, angles in
        degrees measured clockwise from 3 o'clock (Pillow's convention),
        sweeping from start to end in increasing angle.

        Pillow strokes a wide arc INWARD: the outer edge sits exactly on
        the bbox outline and the inner edge is the ellipse inset by
        width-1, with flat caps at the start/end angles. So the arc is
        filled as an annulus sector: outer points from start to end,
        then inner points back from end to start.
        """
        x0, y0, x1, y1 = box
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        rx = (x1 - x0) / 2.0
        ry = (y1 - y0) / 2.0
        span = (end - start) % 360.0
        if span == 0.0:
            span = 360.0
        if width <= 1:
            steps = max(8, int(max(rx, ry) * math.radians(span)) + 1)
            for i in range(steps + 1):
                a = math.radians(start + span * i / steps)
                self.disc(cx + rx * math.cos(a), cy + ry * math.sin(a), 0.5, color)
            return
        inset = width - 1
        irx = rx - inset
        iry = ry - inset
        steps = max(8, int(span / 0.5) + 1)
        pts = []
        for i in range(steps + 1):
            a = math.radians(start + span * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        for i in range(steps, -1, -1):
            a = math.radians(start + span * i / steps)
            pts.append((cx + irx * math.cos(a), cy + iry * math.sin(a)))
        self.polygon(pts, color)

    def rounded_rectangle(self, box, radius, color):
        """Filled rectangle with rounded corners."""
        x0, y0, x1, y1 = box
        r = radius
        # Central bar + side bar, then four corner discs.
        self._rect(x0 + r, y0, x1 - r, y1, color)
        self._rect(x0, y0 + r, x1, y1 - r, color)
        # Four corner discs.
        for cx, cy in (
            (x0 + r, y0 + r),
            (x1 - r, y0 + r),
            (x0 + r, y1 - r),
            (x1 - r, y1 - r),
        ):
            self.disc(cx, cy, r, color)

    def _rect(self, x0, y0, x1, y1, color):
        for y in range(y0, y1 + 1):
            self._span(y, x0, x1, color)


def draw_cat(c):
    # --- backdrop halo ---
    c.ellipse([112, 92, 912, 892], HALO)

    # --- tail (curled around the right side) ---
    c.arc([640, 640, 950, 920], 300, 90, FUR, width=52)
    c.arc([640, 640, 950, 920], 300, 330, FUR_DARK, width=52)

    # --- body (sitting, pear-shaped) ---
    c.ellipse([272, 560, 752, 930], FUR)
    # cream belly patch
    c.ellipse([382, 660, 642, 930], CREAM)

    # --- back paws at the base ---
    c.ellipse([300, 850, 440, 930], FUR)
    c.ellipse([584, 850, 724, 930], FUR)
    # toe beans on the paws
    for cx in (342, 382):
        c.ellipse([cx - 12, 888, cx + 12, 912], PINK_SOFT)
    for cx in (642, 682):
        c.ellipse([cx - 12, 888, cx + 12, 912], PINK_SOFT)

    # --- front legs / paws ---
    c.rounded_rectangle([420, 760, 500, 920], 38, FUR)
    c.rounded_rectangle([524, 760, 604, 920], 38, FUR)
    c.ellipse([432, 884, 488, 924], CREAM)
    c.ellipse([536, 884, 592, 924], CREAM)

    # --- ears (triangles with pink inner ears) ---
    c.polygon([(330, 330), (392, 130), (470, 300)], FUR)
    c.polygon([(694, 330), (632, 130), (554, 300)], FUR)
    c.polygon([(362, 296), (394, 176), (442, 282)], PINK)
    c.polygon([(662, 296), (630, 176), (582, 282)], PINK)

    # --- head ---
    c.ellipse([282, 220, 742, 640], FUR)
    # forehead stripes
    c.arc([440, 220, 584, 380], 200, 340, FUR_DARK, width=14)
    c.arc([452, 240, 572, 360], 200, 340, FUR_DARK, width=12)
    c.arc([468, 258, 556, 350], 200, 340, FUR_DARK, width=10)
    # cheek stripes
    c.line([300, 420], [340, 428], FUR_DARK, width=8)
    c.line([300, 452], [340, 452], FUR_DARK, width=8)
    c.line([724, 420], [684, 428], FUR_DARK, width=8)
    c.line([724, 452], [684, 452], FUR_DARK, width=8)

    # --- blush ---
    c.ellipse([330, 520, 398, 566], PINK_SOFT)
    c.ellipse([626, 520, 694, 566], PINK_SOFT)

    # --- eyes (big and round) ---
    for cx in (408, 616):
        c.ellipse([cx - 52, 380, cx + 52, 484], WHITE)
        c.ellipse([cx - 34, 398, cx + 34, 466], DARK)
        c.ellipse([cx - 12, 406, cx + 16, 434], WHITE)

    # --- muzzle, nose and mouth ---
    c.ellipse([452, 500, 572, 580], CREAM)
    c.polygon([(496, 508), (528, 508), (512, 530)], PINK)
    c.arc([470, 528, 512, 566], 0, 180, DARK, width=6)
    c.arc([512, 528, 554, 566], 0, 180, DARK, width=6)

    # --- whiskers ---
    for y0, y1 in ((486, 462), (512, 512), (538, 562)):
        c.line([300, y0], [440, y1], DARK, width=5)
        c.line([724, y0], [584, y1], DARK, width=5)

    # --- little bow on the left ear ---
    c.polygon([(392, 210), (352, 188), (352, 232)], YARN)
    c.polygon([(392, 210), (432, 188), (432, 232)], YARN)
    c.ellipse([382, 200, 402, 220], (178, 62, 82))

    # --- ball of yarn at the cat's side ---
    c.ellipse([748, 830, 868, 950], YARN)
    c.arc([756, 838, 860, 942], 20, 200, (178, 62, 82), width=6)
    c.arc([756, 838, 860, 942], 200, 340, (178, 62, 82), width=6)
    c.arc([700, 900, 780, 950], 90, 270, YARN, width=6)


def _chunk(tag, data):
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def encode_png(canvas):
    """Encode the canvas as a PNG: 8-bit RGB, filter-0 scanlines."""
    raw = bytearray()
    row_len = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += canvas.px[y * row_len:(y + 1) * row_len]
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (
        PNG_SIGNATURE
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )


def render_png():
    """Draw the cat and return the PNG bytes (deterministic)."""
    c = Canvas(SIZE, BG)
    draw_cat(c)
    return encode_png(c)


def validate_png(data):
    """Enforce the competition gate on the rendered PNG bytes.

    Checks the PNG signature, the 1 MiB size cap, and — by parsing the
    chunks and inflating the IDAT data with zlib — that the image is
    1024x1024, 8-bit RGB, and made of filter-0 scanlines. Returns the
    validated bytes so callers write exactly what was checked.
    """
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("rendered bytes are not a PNG")
    if len(data) > MAX_BYTES:
        raise ValueError("PNG is %d bytes, limit is %d" % (len(data), MAX_BYTES))
    pos = len(PNG_SIGNATURE)
    idat = bytearray()
    width = height = bit_depth = color_type = None
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        if len(body) != length:
            raise ValueError("truncated PNG chunk %r" % tag)
        if tag == b"IHDR":
            width, height, bit_depth, color_type = struct.unpack(">IIBB", body[:10])
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break
        pos += 12 + length
    if width != SIZE or height != SIZE:
        raise ValueError("PNG is %sx%s, must be %dx%d" % (width, height, SIZE, SIZE))
    if bit_depth != 8 or color_type != 2:
        raise ValueError("PNG must be 8-bit RGB, got depth %s type %s" % (bit_depth, color_type))
    raw = zlib.decompress(bytes(idat))
    stride = 1 + SIZE * 3
    if len(raw) != SIZE * stride:
        raise ValueError("inflated IDAT has the wrong length")
    for y in range(SIZE):
        if raw[y * stride] != 0:
            raise ValueError("scanline %d does not use filter 0" % y)
    return data


def main():
    data = validate_png(render_png())
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    if os.path.isdir(out):
        raise SystemExit("ENTRY_OUTPUT %r is a directory" % out)
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
