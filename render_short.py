"""render_short.py — 1080x1920 / 30fps Glass-HUD Shorts Compositor for `escalator-standing-only` (JA v01).

Strictly follows COMMON_STANDARDS.md & PRODUCTION_GUIDE.md (v1.19):
- Safe zone: all primary text, pills, gauges & notes strictly inside x=[58..880], y=[296..1420]
- Pure Aoede voiceover (`out/voice_ja_v01.wav`, zero atempo) + subtle synthesized transition chimes
- Loudness normalized to -15.5 LUFS / TP -1.5 dBFS
"""

import argparse
import math
import os
import struct
import subprocess as sp
import wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FPS = 30

TEAL = "#7ce6ce"
EMERALD = "#3ee8a8"
GOLD = "#ffc470"
CYAN = "#5ce1ff"
CORAL = "#ff6860"
WHITE = "#f2f7fb"
MUTED = "#b8cedc"

NOTO_PREFIX = os.environ.get(
    "NOTO_CJK_PREFIX",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-",
)
_FONTS = {}


def get_font(size: int, bold: bool = True):
    key = (size, bold)
    if key not in _FONTS:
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
        _FONTS[key] = ImageFont.truetype(path, size, index=0)
    return _FONTS[key]


def draw_text_vcenter(d: ImageDraw.ImageDraw, x: int, y_center: float, text: str, font, fill):
    bbox = d.textbbox((0, 0), text, font=font)
    y = round(y_center - (bbox[1] + bbox[3]) / 2.0)
    d.text((x, y), text, font=font, fill=fill)


def draw_pill(d: ImageDraw.ImageDraw, x: int, y: int, text: str, fg: str, bg: tuple, border: str, size: int = 20):
    f = get_font(size, True)
    tw = d.textlength(text, font=f)
    px, py = 18, 8
    hh = size + py * 2
    d.rounded_rectangle((x, y, int(x + tw + px * 2), int(y + hh)), radius=hh // 2, fill=bg, outline=border, width=2)
    draw_text_vcenter(d, x + px, y + hh / 2.0, text, f, fg)
    return int(x + tw + px * 2)


def make_hud_overlay(
    out_path: Path,
    badge: str,
    title: str,
    legends=None,
    compare_bar: bool = False,
    col_labels=None,
    bottom_note: str = "",
    accent: str = EMERALD,
    bottom_accent: str = TEAL,
):
    """Build sleek transparent 1080x1920 HUD strictly inside v1.19 safe zone x=[58..880], y=[296..1420]."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    x0, y0 = 58, 296
    max_x = 880
    card_w = max_x - x0

    cy = y0
    if badge:
        draw_pill(d, x0, y0, badge, accent, (12, 26, 40, 218), accent, size=19)
        cy = y0 + 44

    card_h = 78
    d.rounded_rectangle((x0, cy, x0 + card_w, cy + card_h), radius=16, fill=(10, 20, 32, 208), outline=accent, width=2)
    d.rounded_rectangle((x0 + 14, cy + 14, x0 + 21, cy + card_h - 14), radius=4, fill=accent)

    f_size = 33
    while f_size > 22 and d.textlength(title, font=get_font(f_size, True)) > (card_w - 56):
        f_size -= 1
    draw_text_vcenter(d, x0 + 36, cy + card_h / 2.0, title, get_font(f_size, True), WHITE)

    ny_cur = cy + card_h + 10

    if col_labels:
        # Side-by-side compact pills aligned over Left & Right escalators (strictly inside x=[58..880])
        (l_txt, l_col), (r_txt, r_col) = col_labels
        pw = 398
        ph = 48
        # Left card
        d.rounded_rectangle((x0, ny_cur, x0 + pw, ny_cur + ph), radius=12, fill=(36, 16, 18, 215), outline=l_col, width=2)
        draw_text_vcenter(d, x0 + 18, ny_cur + ph / 2.0, l_txt, get_font(22, True), WHITE)
        # Right card
        rx0 = x0 + pw + 26
        d.rounded_rectangle((rx0, ny_cur, x0 + card_w, ny_cur + ph), radius=12, fill=(12, 34, 28, 215), outline=r_col, width=2)
        draw_text_vcenter(d, rx0 + 18, ny_cur + ph / 2.0, r_txt, get_font(22, True), WHITE)
        ny_cur += ph + 8

    if compare_bar:
        bh = 74
        d.rounded_rectangle((x0, ny_cur, x0 + card_w, ny_cur + bh), radius=12, fill=(10, 20, 32, 210), outline=(110, 175, 205, 110), width=1)
        f_s = get_font(19, True)
        # Row 1: 115人/分
        draw_text_vcenter(d, x0 + 16, ny_cur + 21, "片側歩き", f_s, CORAL)
        d.rounded_rectangle((x0 + 112, ny_cur + 11, x0 + 112 + int(470 * (115 / 151)), ny_cur + 31), radius=6, fill=CORAL)
        draw_text_vcenter(d, x0 + 124 + int(470 * (115 / 151)), ny_cur + 21, "115人/分", f_s, WHITE)
        # Row 2: 151人/分 (+31%)
        draw_text_vcenter(d, x0 + 16, ny_cur + 53, "両側立ち", f_s, EMERALD)
        d.rounded_rectangle((x0 + 112, ny_cur + 43, x0 + 112 + 470, ny_cur + 63), radius=6, fill=EMERALD)
        draw_text_vcenter(d, x0 + 124 + 470, ny_cur + 53, "151人/分 (+31%)", f_s, EMERALD)

    if legends:
        lh = 40
        d.rounded_rectangle((x0, ny_cur, x0 + card_w, ny_cur + lh), radius=10, fill=(10, 20, 32, 205), outline=(120, 175, 205, 105), width=1)
        f_l = get_font(18, True)
        cx = x0 + 16
        for lcol, ltxt in legends:
            d.rounded_rectangle((cx, ny_cur + 12, cx + 14, ny_cur + 26), radius=4, fill=lcol)
            draw_text_vcenter(d, cx + 20, ny_cur + lh / 2.0, ltxt, f_l, WHITE)
            cx += int(d.textlength(ltxt, font=f_l)) + 30

    if bottom_note:
        ny = 1362
        nh = 54
        bf_size = 20
        while bf_size > 15 and d.textlength(bottom_note, font=get_font(bf_size, True)) > (card_w - 40):
            bf_size -= 1
        f_b = get_font(bf_size, True)
        tw = int(d.textlength(bottom_note, font=f_b))
        bw = min(card_w, tw + 40)
        d.rounded_rectangle((x0, ny, x0 + bw, ny + nh), radius=12, fill=(10, 20, 32, 215), outline=bottom_accent, width=2)
        draw_text_vcenter(d, x0 + 20, ny + nh / 2.0, bottom_note, f_b, WHITE)

    im.save(out_path)


def synthesize_sfx(out_wav: Path, total_sec: float, events, sr: int = 48000):
    n = int(total_sec * sr)
    buf = [0.0] * n
    for t_ev, freqs, dur, amp in events:
        i0 = int(t_ev * sr)
        n_ev = int(dur * sr)
        for k in range(n_ev):
            idx = i0 + k
            if idx >= n:
                break
            t = k / sr
            env = math.exp(-t * (6.0 / max(0.15, dur))) * min(1.0, t / 0.012)
            v = sum(math.sin(2.0 * math.pi * f * t) for f in freqs) / len(freqs)
            buf[idx] += v * env * amp

    raw = bytearray()
    for s in buf:
        val = max(-1.0, min(1.0, s))
        raw.extend(struct.pack("<h", int(val * 32767)))

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(raw))


def build_cg_slice(cg_src: Path, src_start: float, src_end: float, dur: float, out: Path):
    slice_len = max(0.1, src_end - src_start)
    pts_factor = dur / slice_len
    sp.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(cg_src),
        "-vf", f"trim=start={src_start:.3f}:end={src_end:.3f},setpts=(PTS-STARTPTS)*{pts_factor:.6f},fps={FPS}",
        "-t", f"{dur:.3f}", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p", str(out),
    ], check=True)


def apply_hud(seg_in: Path, hud_png: Path, seg_out: Path):
    sp.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(seg_in), "-i", str(hud_png),
        "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto[v]",
        "-map", "[v]", "-an",
        "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p", str(seg_out),
    ], check=True)


def seg_specs_ja():
    # Total duration: 4.35 + 8.00 + 4.80 + 4.65 + 7.20 = 29.00s (matches voice_ja_v01.wav 28.57s + 0.43s tail)
    return [
        {
            "id": "01_hook_compare",
            "src": "out/shot1_long_escalator.mp4",
            "src_start": 0.00,
            "src_end": 4.35,
            "dur": 4.35,
            "badge": "模式シミュレーション（長い・混雑時）",
            "title": "両側に立つ方が、実はたくさん運べる",
            "col_labels": (("左：片側歩き（入口混雑）", CORAL), ("右：両側立ち（スムーズ）", EMERALD)),
            "compare_bar": False,
            "legends": [],
            "bottom_note": "※長いエスカレーター混雑時の仕組みを可視化した模式モデル",
            "accent": EMERALD,
            "bottom_accent": TEAL,
        },
        {
            "id": "02_holborn_data",
            "src": "out/shot1_long_escalator.mp4",
            "src_start": 4.35,
            "src_end": 12.35,
            "dur": 8.00,
            "badge": "ロンドン地下鉄 ホルボーン駅実験",
            "title": "毎分115人 → 両側立ちで151人に増加",
            "col_labels": None,
            "compare_bar": True,
            "legends": [],
            "bottom_note": "出典：ロンドン交通局（TfL）ホルボーン駅試験（高さ約23.4m）",
            "accent": CYAN,
            "bottom_accent": CYAN,
        },
        {
            "id": "03_empty_steps",
            "src": "out/shot1_long_escalator.mp4",
            "src_start": 12.35,
            "src_end": 17.15,
            "dur": 4.80,
            "badge": "長いエスカレーター（約23.4m）",
            "title": "歩く人が少なく、歩行レーンが空き段だらけ",
            "col_labels": None,
            "compare_bar": False,
            "legends": [(CORAL, "赤い枠：使われない空き段"), (CYAN, "歩く人は少数")],
            "bottom_note": "※長いほど歩く人が減り、立ち側入口に行列がたまりやすい",
            "accent": CORAL,
            "bottom_accent": CORAL,
        },
        {
            "id": "04_both_stand_gain",
            "src": "out/shot1_long_escalator.mp4",
            "src_start": 17.15,
            "src_end": 21.80,
            "dur": 4.65,
            "badge": "両側立ちの効果（混雑時）",
            "title": "両側を埋めると空き段が減り、約3割増",
            "col_labels": None,
            "compare_bar": False,
            "legends": [(EMERALD, "両側ぎっしり：空き段を解消して輸送力アップ")],
            "bottom_note": "出典：TfL ホルボーン駅試験・Harrison et al. (2016)",
            "accent": EMERALD,
            "bottom_accent": EMERALD,
        },
        {
            "id": "05_short_reversal",
            "src": "out/shot2_short_escalator.mp4",
            "src_start": 0.00,
            "src_end": 7.20,
            "dur": 7.20,
            "badge": "注意点：短いエスカレーター",
            "title": "短いと歩く人が増え、両側立ちは逆に減る",
            "col_labels": (("左：片側歩き（速い）", CYAN), ("右：両側立ち（詰まる）", GOLD)),
            "compare_bar": False,
            "legends": [],
            "bottom_note": "※両側立ちが有利なのは「長くて混雑した場面（目安18.5m超）」限定",
            "accent": GOLD,
            "bottom_accent": GOLD,
        },
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", type=Path, default=Path("out/voice_ja_v01.wav"))
    ap.add_argument("--out", type=Path, default=Path("out/escalator-standing-only_v01.mp4"))
    args = ap.parse_args()

    work = Path("out/build_ja_v01")
    work.mkdir(parents=True, exist_ok=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    specs = seg_specs_ja()
    seg_files = []
    t_acc = 0.0
    sfx_events = []

    for i, s in enumerate(specs):
        raw_seg = work / f"{s['id']}_raw.mp4"
        hud_png = work / f"{s['id']}_hud.png"
        fin_seg = work / f"{s['id']}.mp4"

        build_cg_slice(Path(s["src"]), s["src_start"], s["src_end"], s["dur"], raw_seg)
        make_hud_overlay(
            hud_png,
            badge=s["badge"],
            title=s["title"],
            legends=s.get("legends"),
            compare_bar=s.get("compare_bar", False),
            col_labels=s.get("col_labels"),
            bottom_note=s["bottom_note"],
            accent=s["accent"],
            bottom_accent=s["bottom_accent"],
        )
        apply_hud(raw_seg, hud_png, fin_seg)
        seg_files.append(fin_seg)

        if i == 1:
            sfx_events.append((t_acc + 0.05, [440.0, 587.33], 0.30, 0.12))
        elif i == 2:
            sfx_events.append((t_acc + 0.05, [392.0, 493.88], 0.32, 0.12))
        elif i == 3:
            sfx_events.append((t_acc + 0.05, [523.25, 659.25], 0.34, 0.14))
        elif i == 4:
            sfx_events.append((t_acc + 0.05, [440.0, 523.25, 659.25], 0.45, 0.15))
        t_acc += s["dur"]

    concat_txt = work / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in seg_files) + "\n")
    video_only = work / "video_only.mp4"
    sp.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c", "copy", str(video_only),
    ], check=True)

    sfx_wav = work / "sfx.wav"
    synthesize_sfx(sfx_wav, t_acc, sfx_events)

    fc = (
        f"[1:a]aresample=48000,apad=whole_dur={t_acc:.3f}[vox];"
        f"[2:a]aresample=48000,volume=0.35[sfx];"
        f"[vox][sfx]amix=inputs=2:duration=first:normalize=0,"
        f"acompressor=threshold=-18dB:ratio=2.5:attack=12:release=140:knee=4,"
        f"loudnorm=I=-15.5:TP=-1.5:LRA=9,"
        f"alimiter=limit=0.84:attack=5:release=60:asc=1:level=disabled,"
        f"afade=t=out:st={max(0.0, t_acc - 0.25):.3f}:d=0.18[aout]"
    )
    sp.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(video_only), "-i", str(args.audio), "-i", str(sfx_wav),
        "-filter_complex", fc, "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", str(args.out),
    ], check=True)
    print(f"Saved {args.out} ({t_acc:.2f}s, {args.out.stat().st_size / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    main()
