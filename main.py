"""Cutest Cat Photo Contest — a cute cat illustration drawn with code.

Procedurally draws a cute cartoon cat (big round eyes, pink nose,
whiskers, soft colours) with Pillow and writes /output/entry.png
(or $ENTRY_OUTPUT). Fully deterministic: fixed coordinates, no
randomness, so two runs produce byte-identical PNGs.

Gate: whole PNG, at most 1 MiB and 1024x1024 px — this is 1024x1024.
"""

import io
import os

from PIL import Image, ImageDraw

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


def draw_cat(d: ImageDraw.ImageDraw) -> None:
    # --- backdrop halo ---
    d.ellipse([112, 92, 912, 892], fill=HALO)

    # --- tail (curled around the right side) ---
    d.arc([640, 640, 950, 920], start=300, end=90, fill=FUR, width=52)
    d.arc([640, 640, 950, 920], start=300, end=330, fill=FUR_DARK, width=52)

    # --- body (sitting, pear-shaped) ---
    d.ellipse([272, 560, 752, 930], fill=FUR)
    # cream belly patch
    d.ellipse([382, 660, 642, 930], fill=CREAM)

    # --- back paws at the base ---
    d.ellipse([300, 850, 440, 930], fill=FUR)
    d.ellipse([584, 850, 724, 930], fill=FUR)
    # toe beans on the paws
    for cx in (342, 382):
        d.ellipse([cx - 12, 888, cx + 12, 912], fill=PINK_SOFT)
    for cx in (642, 682):
        d.ellipse([cx - 12, 888, cx + 12, 912], fill=PINK_SOFT)

    # --- front legs / paws ---
    d.rounded_rectangle([420, 760, 500, 920], radius=38, fill=FUR)
    d.rounded_rectangle([524, 760, 604, 920], radius=38, fill=FUR)
    d.ellipse([432, 884, 488, 924], fill=CREAM)
    d.ellipse([536, 884, 592, 924], fill=CREAM)

    # --- ears (triangles with pink inner ears) ---
    d.polygon([(330, 330), (392, 130), (470, 300)], fill=FUR)
    d.polygon([(694, 330), (632, 130), (554, 300)], fill=FUR)
    d.polygon([(362, 296), (394, 176), (442, 282)], fill=PINK)
    d.polygon([(662, 296), (630, 176), (582, 282)], fill=PINK)

    # --- head ---
    d.ellipse([282, 220, 742, 640], fill=FUR)
    # forehead stripes
    d.arc([440, 220, 584, 380], start=200, end=340, fill=FUR_DARK, width=14)
    d.arc([452, 240, 572, 360], start=200, end=340, fill=FUR_DARK, width=12)
    d.arc([468, 258, 556, 350], start=200, end=340, fill=FUR_DARK, width=10)
    # cheek stripes
    d.line([300, 420, 340, 428], fill=FUR_DARK, width=8)
    d.line([300, 452, 340, 452], fill=FUR_DARK, width=8)
    d.line([724, 420, 684, 428], fill=FUR_DARK, width=8)
    d.line([724, 452, 684, 452], fill=FUR_DARK, width=8)

    # --- blush ---
    d.ellipse([330, 520, 398, 566], fill=PINK_SOFT)
    d.ellipse([626, 520, 694, 566], fill=PINK_SOFT)

    # --- eyes (big and round) ---
    for cx in (408, 616):
        d.ellipse([cx - 52, 380, cx + 52, 484], fill=WHITE)
        d.ellipse([cx - 34, 398, cx + 34, 466], fill=DARK)
        d.ellipse([cx - 12, 406, cx + 16, 434], fill=WHITE)

    # --- muzzle, nose and mouth ---
    d.ellipse([452, 500, 572, 580], fill=CREAM)
    d.polygon([(496, 508), (528, 508), (512, 530)], fill=PINK)
    d.arc([470, 528, 512, 566], start=0, end=180, fill=DARK, width=6)
    d.arc([512, 528, 554, 566], start=0, end=180, fill=DARK, width=6)

    # --- whiskers ---
    for y0, y1 in ((486, 462), (512, 512), (538, 562)):
        d.line([300, y0, 440, y1], fill=DARK, width=5)
        d.line([724, y0, 584, y1], fill=DARK, width=5)

    # --- little bow on the left ear ---
    d.polygon([(392, 210), (352, 188), (352, 232)], fill=YARN)
    d.polygon([(392, 210), (432, 188), (432, 232)], fill=YARN)
    d.ellipse([382, 200, 402, 220], fill=(178, 62, 82))

    # --- ball of yarn at the cat's side ---
    d.ellipse([748, 830, 868, 950], fill=YARN)
    d.arc([756, 838, 860, 942], start=20, end=200, fill=(178, 62, 82), width=6)
    d.arc([756, 838, 860, 942], start=200, end=340, fill=(178, 62, 82), width=6)
    d.arc([700, 900, 780, 950], start=90, end=270, fill=YARN, width=6)


def render_png() -> bytes:
    """Draw the cat and return the PNG bytes (deterministic)."""
    img = Image.new("RGB", (SIZE, SIZE), BG)
    d = ImageDraw.Draw(img)
    draw_cat(d)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def validate_png(data: bytes) -> bytes:
    """Enforce the competition gate on the rendered PNG bytes.

    Checks the PNG signature, the 1 MiB size cap, and — by re-opening
    the bytes — the format, dimensions and colour mode, before
    anything is written to disk. Returns the validated bytes so
    callers write exactly what was checked.
    """
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("rendered bytes are not a PNG")
    if len(data) > MAX_BYTES:
        raise ValueError(
            "PNG is %d bytes, limit is %d" % (len(data), MAX_BYTES)
        )
    with Image.open(io.BytesIO(data)) as im:
        if im.format != "PNG":
            raise ValueError("rendered image is not PNG format")
        if im.size != (SIZE, SIZE):
            raise ValueError(
                "PNG is %s, must be %dx%d" % (im.size, SIZE, SIZE)
            )
        if im.mode != "RGB":
            raise ValueError("PNG mode is %s, must be RGB" % im.mode)
    return data


def main() -> None:
    data = validate_png(render_png())
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    if os.path.isdir(out):
        raise SystemExit("ENTRY_OUTPUT %r is a directory" % out)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
