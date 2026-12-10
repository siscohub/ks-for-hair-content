"""Sisco promo from a real SiscoApp screen recording (1080x1920, recording length + ~3.5 s outro, no voice).

Owner's request 10 Dec 2026 ("اعمل فيديو وبعتلي ياه هون"): the recording plays inside a phone frame on the
dark Sisco background, with Arabic captions per section and an outro (logo, CTA, disclaimer).

Usage: python3 make_recording_ad.py recording.mp4 out.mp4 [--crop-top 130] [--captions captions.json]
captions.json: [[t_start, t_end, "line 1 (*accent*)", "line 2"], ...] in recording seconds.
"""
import argparse, json, math, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
import make_app_ad as A

W, H, FPS = 1080, 1920, 30
BG0, BG1 = (10, 16, 24), (4, 8, 14)
TEAL, GREEN, CREAM, SUB = (53, 198, 179), (38, 214, 140), (240, 242, 245), (150, 160, 172)
DEFAULT_CAPTIONS = [
    [0.0, 3.6, "شو بيصير *بحسابك* على سيسكو؟", "كل شي قدّامك، بالأرقام"],
    [3.6, 9.6, "النتايج كلها *واضحة*", "ربح وخسارة، بلا تخبية"],
    [9.6, 12.6, "دخول، ستوب و*أهداف*", "بكل إشارة، ومنحدّثها لحظة بلحظة"],
    [12.6, 99, "هدف ولا *ستوب*؟", "بتعرف فوراً، بتنبيه عموبايلك"],
]


def background():
    y = np.linspace(0, 1, H)[:, None, None]
    a = np.array(BG0) * (1 - y) + np.array(BG1) * y + np.zeros((H, W, 3))
    yy, xx = np.mgrid[0:H, 0:W]
    for cx, cy, r, col in ((200, 380, 500, (20, 90, 84)), (900, 1500, 600, (20, 50, 110))):
        g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r)))[..., None]
        a = a + np.array(col) * 0.55 * g
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rec"); ap.add_argument("out")
    ap.add_argument("--crop-top", type=int, default=130)
    ap.add_argument("--captions")
    a = ap.parse_args()
    caps = json.load(open(a.captions)) if a.captions else DEFAULT_CAPTIONS
    pr0 = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", a.rec], capture_output=True, text=True)
    rw, rh = map(int, pr0.stdout.strip().split(",")[:2])
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.rec], capture_output=True, text=True).stdout)
    ch = rh - a.crop_top
    ph_h = 1400; ph_w = int(rw * ph_h / ch)
    bez = 18
    frame_png = Image.new("RGBA", (ph_w + bez * 2, ph_h + bez * 2), (0, 0, 0, 0))
    ImageDraw.Draw(frame_png).rounded_rectangle([0, 0, frame_png.width - 1, frame_png.height - 1], 64, fill=(22, 26, 32, 255), outline=(70, 78, 90, 255), width=3)
    phone_bg = A.shadowed(frame_png, 40, 26, 120)
    mask = Image.new("L", (ph_w, ph_h), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, ph_w - 1, ph_h - 1], 48, fill=255)
    bg = background()
    band = np.zeros((H, W, 4), np.uint8); band[..., :3] = BG0
    band[..., 3] = np.clip(np.concatenate([np.full(330, 235), np.linspace(235, 0, 110), np.zeros(H - 440)]), 0, 255)[:, None].astype(np.uint8)
    band = Image.fromarray(band, "RGBA")
    OUT = 3.6; total = dur + OUT
    px = (W - phone_bg.width) // 2; py0 = 420 - 80
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", a.rec, "-vf", f"fps={FPS},crop={rw}:{ch}:0:{a.crop_top},scale={ph_w}:{ph_h}",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    music = random.choice(A.MUSIC) if A.MUSIC else None
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music), "-filter_complex",
                f"[1:a]atrim=0:{total},volume=1.0,afade=t=in:d=0.2,afade=t=out:st={total - 1.2}:d=1.2[a]", "-map", "0:v", "-map", "[a]"]
    cmd += ["-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", a.out]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    E = A.ease; last = None; nbytes = ph_w * ph_h * 3
    for fi in range(int(total * FPS)):
        t = fi / FPS
        fr = bg.copy()
        if t < dur:
            buf = dec.stdout.read(nbytes)
            if len(buf) == nbytes:
                last = Image.frombytes("RGB", (ph_w, ph_h), buf)
        leave = E((t - dur + 0.1) / 0.6)
        enter = 1 - E(t / 0.7)
        if last is not None and leave < 1:
            py = py0 + enter * 600 + leave * 1500
            fr.alpha_composite(phone_bg, (px, int(py)))
            fr.paste(last, (px + 80 + bez, int(py) + 80 + bez), mask)
        fr.alpha_composite(band)
        if t < dur:
            for c in caps:
                t0, t1, l1, l2 = c
                t1 = min(t1, dur - 0.2)
                k = E((t - t0) / 0.35) * (1 - E((t - t1) / 0.3))
                if k > 0:
                    A.put(fr, A.txt(l1, 64, 900, CREAM), W / 2, 185, k, 0.93 + 0.07 * k)
                    A.put(fr, A.txt(l2, 44, 700, GREEN), W / 2, 285, k)
        else:
            to = t - dur
            k = E((to - 0.3) / 0.4)
            A.put(fr, A.shadowed(A.logo(220), 30, 16, 120), W / 2, 560, k, 0.85 + 0.15 * k)
            A.put(fr, A.txt("تنبيهات الذهب والأسواق *عموبايلك*", 58, 900, CREAM), W / 2, 790, k)
            k3 = E((to - 0.8) / 0.4)
            ct = A.txt("حمّل التطبيق، الرابط بالبايو", 50, 800, (10, 20, 24))
            pill = A.rrect(ct.width + 90, 120, 60, TEAL + (255,)); pill.alpha_composite(ct, (45, 20))
            A.put(fr, A.shadowed(pill, 20, 12, 120), W / 2, 960, k3, 0.92 + 0.08 * k3 + 0.02 * math.sin(max(0, to - 1.2) * 6))
            A.put(fr, A.txt("siscohub.onrender.com/welcome", 34, 600, SUB, lat=True), W / 2, 1090, k3)
            A.put(fr, A.txt("النتائج السابقة ما بتضمن نتائج جاية", 30, 600, SUB), W / 2, 1480, k3)
            A.put(fr, A.txt("معلومات تعليمية مش نصيحة مالية، والتداول فيه مخاطر عالية", 30, 600, SUB), W / 2, 1530, k3)
        enc.stdin.write(fr.convert("RGB").tobytes())
    dec.stdout.close(); dec.wait()
    enc.stdin.close()
    if enc.wait():
        sys.exit("ffmpeg failed")


if __name__ == "__main__":
    main()
