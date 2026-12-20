"""render_short.py — 1080x1920 / 30fps Glass-HUD Shorts Compositor for `escalator-standing-only` (JA v02).

v02 Upgrades:
- 0.00-3.80s: Tight diagonal close-up at the TOP EXIT (`shot0_exit_hook.mp4`) showing Left fast walker
  exiting first vs Right pairs stepping off nonstop, with ultra-minimal caption 「歩く人は速い。でも、全体は？」.
- Ambient moving blurred background (`assets/escalator_bg_clean.png`, heavily blurred & darkened with slow
  drift) blended cleanly behind the dark studio void so the 3D comparison CG & HUD stay razor-sharp while
  clearly signaling illustrative atmosphere (not real station footage).
- Verified TfL Holborn Pilot Report p.30 metric: 「約3割増」（~30% increase comparing same escalator across
  weeks; 115/151 completely removed).
- Measured closing: 「どの駅でも同じ結果になるわけではありません」.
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


def draw_pill(d: ImageDraw.ImageDraw, x: int, y: int, text: str, fg: str, bg: tuple, border: str, size: int = 19):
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
    d.rounded_rectangle((x0, cy, x0 + card_w, cy + card_h), radius=16, fill=(10, 20, 32, 212), outline=accent, width=2)
    d.rounded_rectangle((x0 + 14, cy + 14, x0 + 21, cy + card_h - 14), radius=4, fill=accent)

    f_size = 33
    while f_size > 21 and d.textlength(title, font=get_font(f_size, True)) > (card_w - 56):
        f_size -= 1
    draw_text_vcenter(d, x0 + 36, cy + card_h / 2.0, title, get_font(f_size, True), WHITE)

    ny_cur = cy + card_h + 10

    if compare_bar:
        # Relative visual bar (~30% gain, NO unverified 115/151 numbers)
        bh = 76
        d.rounded_rectangle((x0, ny_cur, x0 + card_w, ny_cur + bh), radius=12, fill=(10, 20, 32, 215), outline=(110, 175, 205, 115), width=1)
        f_s = get_font(19, True)
        draw_text_vcenter(d, x0 + 16, ny_cur + 22, "片側歩き", f_s, CORAL)
        d.rounded_rectangle((x0 + 112, ny_cur + 12, x0 + 112 + 370, ny_cur + 32), radius=6, fill=CORAL)
        draw_text_vcenter(d, x0 + 112 + 382, ny_cur + 22, "通常（基準）", f_s, MUTED)

        draw_text_vcenter(d, x0 + 16, ny_cur + 54, "両側立ち", f_s, EMERALD)
        d.rounded_rectangle((x0 + 112, ny_cur + 44, x0 + 112 + int(370 * 1.30), ny_cur + 64), radius=6, fill=EMERALD)
        draw_text_vcenter(d, x0 + 112 + int(370 * 1.30) + 12, ny_cur + 54, "約30%増", f_s, EMERALD)

    if legends:
        lh = 40
        d.rounded_rectangle((x0, ny_cur, x0 + card_w, ny_cur + lh), radius=10, fill=(10, 20, 32, 208), outline=(120, 175, 205, 110), width=1)
        f_l = get_font(18, True)
        cx = x0 + 16
        for lcol, ltxt in legends:
            d.rounded_rectangle((cx, ny_cur + 12, cx + 14, ny_cur + 26), radius=4, fill=lcol)
            draw_text_vcenter(d, cx + 20, ny_cur + lh / 2.0, ltxt, f_l, WHITE)
            cx += int(d.textlength(ltxt, font=f_l)) + 28

    if bottom_note:
        ny = 1362
        nh = 52
        bf_size = 19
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


def build_moving_blurred_bg(img_path: Path, total_dur: float, out_mp4: Path):
    """Create a slowly drifting, heavily blurred & darkened underground-station ambient background."""
    n_frames = int(round(total_dur * FPS))
    vf = (
        f"scale=1280:2276:force_original_aspect_ratio=increase,crop=1280:2276,"
        f"gblur=sigma=24,eq=brightness=-0.32:contrast=0.88:saturation=0.72,"
        f"zoompan=z='1.0+0.08*on/{n_frames}':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(1-on/{n_frames})*0.75':d={n_frames}:s=1080x1920:fps={FPS}"
    )
    sp.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(img_path),
        "-vf", vf, "-t", f"{total_dur:.3f}", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", str(out_mp4),
    ], check=True)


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


def composite_seg(bg_mp4: Path, bg_start: float, cg_seg: Path, hud_png: Path, dur: float, seg_out: Path):
    """Blend slowly-moving blurred station bg behind dark studio void (lighten keeps CG 100% crisp!) + overlay HUD."""
    fc = (
        f"[0:v]trim=start={bg_start:.3f}:duration={dur:.3f},setpts=PTS-STARTPTS,format=rgb24[bg];"
        f"[1:v]setpts=PTS-STARTPTS,format=rgb24[cg];"
        f"[bg][cg]blend=all_mode=lighten,format=rgba[merged];"
        f"[merged][2:v]overlay=0:0:format=auto,format=yuv420p[v]"
    )
    sp.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(bg_mp4), "-i", str(cg_seg), "-i", str(hud_png),
        "-filter_complex", fc, "-map", "[v]", "-an",
        "-t", f"{dur:.3f}", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p", str(seg_out),
    ], check=True)


def seg_specs_ja_v02():
    # Total: 3.80 + 7.20 + 4.75 + 4.40 + 6.55 = 26.70s (matches voice_ja_v02.wav 26.23s + 0.47s tail)
    return [
        {
            "id": "01_exit_hook",
            "src": "out/shot0_exit_hook.mp4",
            "src_start": 0.00,
            "src_end": 3.80,
            "dur": 3.80,
            "badge": "",
            "title": "歩く人は速い。でも、全体は？",
            "compare_bar": False,
            "legends": [],
            "bottom_note": "※背景はイメージ／比較は模式CG",
            "accent": CYAN,
            "bottom_accent": TEAL,
        },
        {
            "id": "02_holborn_30pct",
            "src": "out/shot1_long_escalator.mp4",
            "src_start": 0.00,
            "src_end": 7.20,
            "dur": 7.20,
            "badge": "ロンドン地下鉄 ホルボーン駅実験",
            "title": "混雑時に両側立ちで、運べる人数が約3割増",
            "compare_bar": True,
            "legends": [],
            "bottom_note": "出典：TfL ホルボーン駅パイロット報告書 p.30（別週比較）",
            "accent": EMERALD,
            "bottom_accent": EMERALD,
        },
        {
            "id": "03_empty_steps",
            "src": "out/shot1_long_escalator.mp4",
            "src_start": 12.35,
            "src_end": 17.10,
            "dur": 4.75,
            "badge": "長いエスカレーター（模式CG）",
            "title": "歩く人が少なく、歩行レーンが空き段だらけ",
            "compare_bar": False,
            "legends": [(CORAL, "赤い枠：使われない空き段"), (CYAN, "歩く人は少数")],
            "bottom_note": "※背景はイメージ／比較は模式CG",
            "accent": CORAL,
            "bottom_accent": CORAL,
        },
        {
            "id": "04_both_stand_gain",
            "src": "out/shot1_long_escalator.mp4",
            "src_start": 17.20,
            "src_end": 21.60,
            "dur": 4.40,
            "badge": "両側立ち（模式CG）",
            "title": "両側を埋めれば空き段が減り、多く降りられる",
            "compare_bar": False,
            "legends": [(EMERALD, "二列が埋まり、空き段を解消")],
            "bottom_note": "出典：TfL ホルボーン駅パイロット報告書 p.30",
            "accent": EMERALD,
            "bottom_accent": EMERALD,
        },
        {
            "id": "05_conditions_end",
            "src": "out/shot2_short_escalator.mp4",
            "src_start": 0.00,
            "src_end": 6.55,
            "dur": 6.55,
            "badge": "条件による違い（模式CG）",
            "title": "どの駅でも同じ結果になるわけではありません",
            "compare_bar": False,
            "legends": [(GOLD, "長さや混み具合で変わる"), (EMERALD, "効果が出やすいのは長く混雑した場面")],
            "bottom_note": "※背景はイメージ／比較は模式CG（TfL報告書 p.30）",
            "accent": GOLD,
            "bottom_accent": GOLD,
        },
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", type=Path, default=Path("out/voice_ja_v02.wav"))
    ap.add_argument("--out", type=Path, default=Path("out/escalator-standing-only_v02.mp4"))
    args = ap.parse_args()

    work = Path("out/build_ja_v02")
    work.mkdir(parents=True, exist_ok=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    specs = seg_specs_ja_v02()
    total_dur = sum(s["dur"] for s in specs)

    bg_mp4 = work / "bg_moving_blur.mp4"
    build_moving_blurred_bg(Path("assets/escalator_bg_clean.png"), total_dur + 0.5, bg_mp4)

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
            bottom_note=s["bottom_note"],
            accent=s["accent"],
            bottom_accent=s["bottom_accent"],
        )
        composite_seg(bg_mp4, t_acc, raw_seg, hud_png, s["dur"], fin_seg)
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
