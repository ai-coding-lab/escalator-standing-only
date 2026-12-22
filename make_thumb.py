"""make_thumb.py — 1080x1920 Photorealistic Thumbnail Generator for `escalator-standing-only` (JA v02 / EN v01).

Uses the clean textless generated underground-station escalator contrast image (`assets/escalator_bg_clean.png`),
highlighting the human queue contrast (left: sparse walking lane with empty steps vs right: both sides filled)
with NO numbers and ONLY the punchy copy:
- JA: 「歩かない方が / 運べる？」
- EN: "Stand Still to / Move More?"
"""

import argparse
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
NOTO_PREFIX = os.environ.get(
    "NOTO_CJK_PREFIX",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-",
)


def get_font(size: int, bold: bool = True):
    suffix = "Bold.ttc" if bold else "Regular.ttc"
    path = NOTO_PREFIX + suffix
    if not os.path.exists(path):
        for c in [
            f"/usr/share/fonts/opentype/noto/NotoSansCJK-{suffix}",
            f"/usr/share/fonts/noto-cjk/NotoSansCJK-{suffix}",
        ]:
            if os.path.exists(c):
                path = c
                break
    return ImageFont.truetype(path, size, index=0)


def draw_stroked_text(d: ImageDraw.ImageDraw, pos, text, font, fill, stroke_fill=(8, 12, 20, 255), stroke_w=13):
    d.text(pos, text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=["ja", "en"], default="ja")
    args = ap.parse_args()

    src = Path("assets/escalator_bg_clean.png")
    base = Image.open(src).convert("RGBA")
    bw, bh = base.size
    scale = max(W / bw, H / bh)
    nw, nh = int(round(bw * scale)), int(round(bh * scale))
    base = base.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - W) // 2
    y0 = (nh - H) // 2
    base = base.crop((x0, y0, x0 + W, y0 + H))

    # Top dark gradient scrim so headline pops effortlessly without hiding the people below
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(460):
        a = int(205 * (1.0 - y / 460.0) ** 1.35)
        vd.line([(0, y), (W, y)], fill=(6, 10, 18, a))
    base.alpha_composite(vig)

    d = ImageDraw.Draw(base)

    if args.lang == "en":
        t1, t2 = "Standing Still", "Moves More?"
        f_l1 = get_font(124, True)
        f_l2 = get_font(132, True)
        x1 = (W - int(d.textlength(t1, font=f_l1))) // 2
        x2 = (W - int(d.textlength(t2, font=f_l2))) // 2
        draw_stroked_text(d, (x1, 78), t1, f_l1, (250, 252, 255, 255), stroke_w=14)
        draw_stroked_text(d, (x2, 224), t2, f_l2, (92, 245, 192, 255), stroke_w=15)
        out_path = Path("out/escalator-standing-only-en_v01_thumb.png")
    else:
        t1, t2 = "歩かない方が", "運べる？"
        f_l1 = get_font(124, True)
        f_l2 = get_font(140, True)
        x1 = (W - int(d.textlength(t1, font=f_l1))) // 2
        x2 = (W - int(d.textlength(t2, font=f_l2))) // 2
        draw_stroked_text(d, (x1, 78), t1, f_l1, (250, 252, 255, 255), stroke_w=14)
        draw_stroked_text(d, (x2, 224), t2, f_l2, (92, 245, 192, 255), stroke_w=15)
        out_path = Path("out/escalator-standing-only_v02_thumb.png")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    rgb = base.convert("RGB")
    rgb.save(out_path, format="PNG", optimize=True)
    if out_path.stat().st_size > 1_900_000:
        q = rgb.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
        q.save(out_path, format="PNG", optimize=True)
    print(f"Saved {out_path} ({out_path.stat().st_size / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    main()
