"""make_thumb.py — 1080x1920 High-Impact Thumbnail Generator for `escalator-standing-only` (JA v01)."""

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


def draw_stroked_text(d: ImageDraw.ImageDraw, pos, text, font, fill, stroke_fill=(8, 14, 24, 255), stroke_w=10):
    d.text(pos, text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)


def main():
    base = Image.open("out/thumb_3d_hero.png").convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)

    # Subtle top vignette for crisp headline contrast
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(440):
        a = int(175 * (1.0 - y / 440.0) ** 1.4)
        vd.line([(0, y), (W, y)], fill=(6, 12, 22, a))
    for y in range(H - 260, H):
        a = int(165 * ((y - (H - 260)) / 260.0) ** 1.4)
        vd.line([(0, y), (W, y)], fill=(6, 12, 22, a))
    base.alpha_composite(vig)

    d = ImageDraw.Draw(base)

    # Bold 2-line headline in upper sky area
    f_big = get_font(104, True)
    draw_stroked_text(d, (64, 96), "両側立ちの方が", f_big, (248, 252, 255, 255), stroke_w=12)
    draw_stroked_text(d, (64, 224), "たくさん運べる？", f_big, (78, 242, 178, 255), stroke_w=12)

    # Side-by-side numeric comparison badges directly above/beside the two escalators
    f_lbl = get_font(36, True)
    f_num = get_font(62, True)
    f_unit = get_font(30, True)

    # Left badge (片側歩き 115人/分)
    lx0, ly0, lx1, ly1 = 54, 415, 495, 585
    d.rounded_rectangle((lx0, ly0, lx1, ly1), radius=22, fill=(38, 16, 18, 225), outline=(255, 110, 96, 255), width=4)
    d.text((lx0 + 28, ly0 + 18), "片側歩き", font=f_lbl, fill=(255, 155, 140, 255))
    d.text((lx0 + 28, ly0 + 74), "115", font=f_num, fill=(255, 255, 255, 255))
    d.text((lx0 + 170, ly0 + 102), "人 / 分", font=f_unit, fill=(230, 235, 240, 255))

    # Right badge (両側立ち 151人/分)
    rx0, ry0, rx1, ry1 = 585, 415, 1026, 585
    d.rounded_rectangle((rx0, ry0, rx1, ry1), radius=22, fill=(10, 38, 30, 228), outline=(62, 232, 168, 255), width=4)
    d.text((rx0 + 28, ry0 + 18), "両側立ち", font=f_lbl, fill=(108, 248, 194, 255))
    d.text((rx0 + 28, ry0 + 74), "151", font=f_num, fill=(108, 248, 194, 255))
    d.text((rx0 + 170, ry0 + 102), "人 / 分", font=f_unit, fill=(230, 250, 242, 255))

    # Bottom small caveat pill (strictly factual)
    f_sub = get_font(30, True)
    sub_txt = "長い・混雑時（ロンドン地下鉄実験）"
    tw = int(d.textlength(sub_txt, font=f_sub))
    bx0 = (W - (tw + 52)) // 2
    by0 = 1775
    d.rounded_rectangle((bx0, by0, bx0 + tw + 52, by0 + 66), radius=33, fill=(10, 20, 34, 225), outline=(124, 230, 206, 210), width=3)
    d.text((bx0 + 26, by0 + 14), sub_txt, font=f_sub, fill=(235, 245, 252, 255))

    out_path = Path("out/escalator-standing-only_v01_thumb.png")
    base.convert("RGB").save(out_path, format="PNG", optimize=True)
    print(f"Saved {out_path} ({out_path.stat().st_size / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    main()
