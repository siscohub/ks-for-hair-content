"""Sisco "what happened today" ad (1080x1920, ~15 s, no voice) built from a real SiscoApp signals screenshot.

Owner's request 10 Dec 2026 ("اعمل دعاية للـ Sisco app بالصورة شو صار فيون يعملوا trading").
The screenshot is shown inside a phone frame; the signal cards and their "TP hit" badges are highlighted.
Compliance: the per-target $ amounts are blurred (ad platforms reject profit figures), the text says
the app also reports stop losses, and the outro states that past results do not guarantee future ones.

Usage: python3 make_results_ad.py screenshot.png out.mp4 [--date "10 كانون الأول"] [--blur x0,y0,x1,y1 ...]
Default blur box fits the 780x1688 SignalsScreen ($ column of the first card).
"""
import argparse, math, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import make_app_ad as A          # shared text/shape helpers (same folder)

W, H, FPS, T_END = 1080, 1920, 30, 15.0
BG0, BG1 = (10, 16, 24), (4, 8, 14)
TEAL, GREEN, RED, GOLD, CREAM, SUB = (53, 198, 179), (38, 214, 140), (240, 82, 92), (232, 196, 106), (240, 242, 245), (150, 160, 172)


def background():
    y = np.linspace(0, 1, H)[:, None, None]
    a = np.array(BG0) * (1 - y) + np.array(BG1) * y + np.zeros((H, W, 3))
    yy, xx = np.mgrid[0:H, 0:W]
    for cx, cy, r, col in ((200, 380, 500, (20, 90, 84)), (900, 1500, 600, (20, 50, 110))):
        g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r)))[..., None]
        a = a + np.array(col) * 0.55 * g
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def phone(shot, sw=600):
    s = shot.resize((sw, int(shot.height * sw / shot.width)), Image.LANCZOS)
    bez = 22
    ph = Image.new("RGBA", (s.width + bez * 2, s.height + bez * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(ph)
    d.rounded_rectangle([0, 0, ph.width - 1, ph.height - 1], 70, fill=(22, 26, 32, 255), outline=(70, 78, 90, 255), width=3)
    m = Image.new("L", s.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, s.width - 1, s.height - 1], 50, fill=255)
    ph.paste(s, (bez, bez), m)
    return A.shadowed(ph, 40, 26, 120), sw / shot.width, bez


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shot"); ap.add_argument("out")
    ap.add_argument("--date", default="")
    ap.add_argument("--blur", nargs="*", default=["615,755,720,1100"])
    a = ap.parse_args()
    shot = Image.open(a.shot).convert("RGB")
    for b in a.blur:
        x0, y0, x1, y1 = map(int, b.split(","))
        reg = shot.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(9))
        shot.paste(reg, (x0, y0))
    bg = background()
    global BAND
    BAND = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    band = np.zeros((H, W, 4), np.uint8); band[..., :3] = BG0
    alpha = np.clip(np.concatenate([np.full(330, 235), np.linspace(235, 0, 120), np.zeros(H - 450)]), 0, 255)
    band[..., 3] = alpha[:, None].astype(np.uint8); BAND = Image.fromarray(band, "RGBA")
    ph, sc, bez = phone(shot)
    pad = 80                                     # shadowed() padding (r*2)
    # card areas in screenshot coords (SignalsScreen layout)
    sell_card = (32, 390, 748, 1145); buy_card = (32, 1172, 748, 1530)
    tp_rows = [(60, 815, 720, 888), (60, 890, 720, 962)]
    badge2 = (470, 595, 592, 642); badge1 = (466, 1375, 588, 1422)

    def to_screen(box, px, py, s):
        x0, y0, x1, y1 = box
        f = lambda x, y: (px + (pad + bez + x * sc) * s, py + (pad + bez + y * sc) * s)
        return (*f(x0, y0), *f(x1, y1))

    music = random.choice(A.MUSIC) if A.MUSIC else None
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music), "-filter_complex",
                f"[1:a]atrim=0:{T_END},volume=1.0,afade=t=in:d=0.2,afade=t=out:st={T_END - 1.2}:d=1.2[a]", "-map", "0:v", "-map", "[a]"]
    cmd += ["-t", str(T_END), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", a.out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    E = A.ease
    for fi in range(int(T_END * FPS)):
        t = fi / FPS
        fr = bg.copy()
        # phone motion: rises in (0–1.2), sits; zooms on SELL card (3–7.5); pans to BUY card (7.5–10.5); leaves at 11.2
        s = 0.78; px = W / 2 - ph.width * s / 2; py = 560 + (1 - E(t / 1.2)) * 900
        z1 = E((t - 3.0) / 0.9) * (1 - E((t - 7.4) / 0.8)); z2 = E((t - 7.6) / 0.9) * (1 - E((t - 10.6) / 0.6))
        if z1 > 0 or z2 > 0:
            s = 0.78 + 0.32 * max(z1, z2)
            focus_y = (pad + bez + (390 if z1 >= z2 else 1180) * sc)
            px = W / 2 - ph.width * s / 2
            py = 560 * (1 - max(z1, z2)) + (720 - focus_y * s) * max(z1, z2)
        leave = E((t - 11.0) / 0.6)
        py += leave * 1400
        if leave < 1:
            pimg = ph.resize((int(ph.width * s), int(ph.height * s)), Image.BILINEAR)
            fr.alpha_composite(pimg, (int(px), int(py)))
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
            def ring(box, col, t0, t1):
                if t0 <= t < t1:
                    k = E((t - t0) / 0.35) * (1 - E((t - t1 + 0.3) / 0.3))
                    x0, y0, x1, y1 = to_screen(box, px, py, s)
                    puls = 4 + 3 * math.sin((t - t0) * 7)
                    d.rounded_rectangle([x0 - puls, y0 - puls, x1 + puls, y1 + puls], 22, outline=col + (int(255 * k),), width=5)
            ring(badge2, GREEN, 4.0, 7.3)
            for i, row in enumerate(tp_rows):
                ring(row, GREEN, 4.6 + i * 0.5, 7.3)
            ring(badge1, GREEN, 8.4, 10.5)
            fr.alpha_composite(ov)
        # dark band behind the headlines so the phone never clashes with them
        fr.alpha_composite(BAND)
        # headlines (top)
        def head(line1, line2, t0, t1, c2=SUB):
            k = E((t - t0) / 0.35) * (1 - E((t - t1) / 0.3))
            if k > 0:
                A.put(fr, A.txt(line1, 76, 900, CREAM), W / 2, 190, k, 0.92 + 0.08 * k)
                if line2:
                    A.put(fr, A.txt(line2, 46, 700, c2), W / 2, 295, k)
        head("شو صار *اليوم* على سيسكو؟", a.date or "تنبيهات حقيقية من التطبيق", 0.2, 3.0)
        head("فكرة بيع على *NAS100*".replace("*NAS100*", "*الناسداك*"), "ضربت الهدف الأول والتاني", 3.2, 7.4, GREEN)
        head("وفكرة شراء على *الذهب*", "ضربت الهدف الأول", 7.6, 10.7, GREEN)
        # message (after phone leaves)
        k = E((t - 11.3) / 0.4)
        if k > 0:
            A.put(fr, A.shadowed(A.logo(220), 30, 16, 120), W / 2, 560, k, 0.85 + 0.15 * k)
            A.put(fr, A.txt("كل تنبيه فيه دخول، ستوب، و*أهداف*", 60, 900, CREAM), W / 2, 790, k)
            A.put(fr, A.txt("ومنخبّرك لما يضرب هدف أو ستوب", 44, 700, SUB), W / 2, 880, E((t - 11.6) / 0.4))
            k3 = E((t - 12.1) / 0.4)
            ct = A.txt("حمّل التطبيق، الرابط بالبايو", 50, 800, (10, 20, 24))
            pill = A.rrect(ct.width + 90, 120, 60, TEAL + (255,)); pill.alpha_composite(ct, (45, 20))
            A.put(fr, A.shadowed(pill, 20, 12, 120), W / 2, 1060, k3, 0.92 + 0.08 * k3 + 0.02 * math.sin(max(0, t - 12.5) * 6))
            A.put(fr, A.txt("siscohub.onrender.com/welcome", 34, 600, SUB, lat=True), W / 2, 1190, k3)
            A.put(fr, A.txt("مش كل فكرة بتربح، والنتائج السابقة ما بتضمن نتائج جاية", 30, 600, SUB), W / 2, 1480, k3)
            A.put(fr, A.txt("معلومات تعليمية مش نصيحة مالية، والتداول فيه مخاطر عالية", 30, 600, SUB), W / 2, 1530, k3)
        pr.stdin.write(fr.convert("RGB").tobytes())
    pr.stdin.close()
    if pr.wait():
        sys.exit("ffmpeg failed")


if __name__ == "__main__":
    main()
