"""Sisco app ad (1080x1920, ~14.5 s, no voice) — light, airy "floating UI" style.

Owner's request 3 Dec 2026 ("اعمل دعاية متل هيدي للآب تبعي", reference: a light 3D-UI gold-signals ad).
Original visuals in Sisco colours. Compliance: no user counts, no win rate / accuracy, no profit
numbers, no prices; the example card is labelled as an example; disclaimer at the end.

Scenes: 1) tilted chart card straightens while the gold line draws — "أغلب الناس / لسا ما بيعرفوا يقروا الشارت"
2) notification cards slide in — "كل حركة بتوصلك عالموبايل"  3) idea card with entry / stop loss / targets
4) logo, tagline, CTA "الرابط بالبايو", disclaimer.

Usage: python3 make_app_ad.py out.mp4
Needs: pycairo, Pillow (raqm), numpy, ffmpeg, tools/node_modules/@fontsource/cairo.
"""
import math, pathlib, random, re, subprocess, sys
import numpy as np
import cairo
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FD = ROOT / "tools/node_modules/@fontsource/cairo/files"
LOGO = ROOT / "tools/assets/sisco_logo.jpg"
MUSIC = sorted((ROOT / "tools/assets/music").glob("ad_sisco*.m4a"))  # own ad track (owner asked for different music, 4 Dec 2026)
W, H, FPS, T_END = 1080, 1920, 30, 14.5
INK = (15, 36, 51); SUB = (84, 104, 122); TEAL = (22, 170, 154); BLUE = (59, 111, 216)
GREEN = (31, 181, 122); RED = (229, 72, 77); GOLD = (214, 160, 40); WHITE = (255, 255, 255)
_c = {}


def F(w, s, lat=False):
    k = ("f", w, s, lat)
    if k not in _c:
        _c[k] = ImageFont.truetype(str(FD / f"cairo-{'latin' if lat else 'arabic'}-{w}-normal.woff2"), s)
    return _c[k]


def txt(text, size, w=800, col=INK, lat=False):
    """Rich text; *x* = teal accent. Arabic runs RTL; lat=True for Latin-only strings."""
    k = (text, size, w, col, lat)
    if k in _c:
        return _c[k]
    f = F(w, size, lat)
    kw = {} if lat else {"direction": "rtl", "language": "ar"}
    parts = [(p.strip("*"), TEAL if p.startswith("*") else col) for p in re.findall(r"\*[^*]+\*|[^*]+", text)]
    d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    ws = [d0.textlength(p, font=f, **kw) for p, _ in parts]
    img = Image.new("RGBA", (int(sum(ws)) + 12, int(size * 1.8)), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    x = img.width - 6 if not lat else 6
    for (p, c), wd in zip(parts, ws):
        if not lat:
            x -= wd
        d.text((x, 0), p, font=f, fill=c + (255,), **kw)
        if lat:
            x += wd
    _c[k] = img
    return img


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def put(fr, img, cx, cy, a=1.0, s=1.0):
    if a <= 0.01:
        return
    if s != 1:
        img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.BICUBIC)
    if a < 1:
        img = img.copy(); img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    fr.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))


def shadowed(img, r=28, off=18, op=60):
    pad = r * 2
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    sh.paste((40, 90, 140, op), (pad, pad + off, pad + img.width, pad + img.height + off), img.getchannel("A"))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(r)))
    out.alpha_composite(img, (pad, pad))
    return out


def rrect(w, h, rad, fill, border=None):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], rad, fill=fill, outline=border, width=2 if border else 0)
    return im


def logo(size):
    k = ("logo", size)
    if k not in _c:
        lg = Image.open(LOGO).convert("RGBA").resize((size, size), Image.LANCZOS)
        m = Image.new("L", (size, size), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, size - 1, size - 1], size // 4, fill=255)
        lg.putalpha(m); _c[k] = lg
    return _c[k]


# ------------------------------------------------------------------ background
def background():
    y = np.linspace(0, 1, H)[:, None, None]
    top, bot = np.array([246, 251, 254]), np.array([206, 228, 244])
    a = top * (1 - y) + bot * y + np.zeros((H, W, 3))
    yy, xx = np.mgrid[0:H, 0:W]
    for cx, cy, r, col in ((880, 420, 520, (150, 220, 230)), (150, 1500, 600, (170, 200, 245))):
        g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r)))[..., None]
        a = a * (1 - 0.35 * g) + np.array(col) * 0.35 * g
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


# ------------------------------------------------------------------ chart card (cairo) + perspective
rng = np.random.default_rng(11)
_pts = np.cumsum(rng.normal(0.35, 1.0, 70)); _pts[45:52] -= np.linspace(0, 5, 7); _pts[52:] -= 5
_pts = (_pts - _pts.min()) / (_pts.max() - _pts.min())
CW, CH = 880, 600


def chart_card(frac):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, CW, CH); c = cairo.Context(surf)
    c.new_sub_path(); r = 36
    c.arc(CW - r, r, r, -math.pi / 2, 0); c.arc(CW - r, CH - r, r, 0, math.pi / 2)
    c.arc(r, CH - r, r, math.pi / 2, math.pi); c.arc(r, r, r, math.pi, 1.5 * math.pi); c.close_path()
    c.set_source_rgba(1, 1, 1, 0.97); c.fill()
    x0, x1, y0, y1 = 50, CW - 50, 190, CH - 70
    c.set_line_width(1); c.set_source_rgba(0.1, 0.3, 0.45, 0.08)
    for i in range(5):
        yy = y0 + (y1 - y0) * i / 4; c.move_to(x0, yy); c.line_to(x1, yy); c.stroke()
    n = max(2, int(len(_pts) * frac))
    xs = np.linspace(x0, x1, len(_pts))[:n]; ys = (y1 - _pts * (y1 - y0))[:n]
    g = cairo.LinearGradient(0, y0, 0, y1); g.add_color_stop_rgba(0, 0.09, 0.67, 0.6, 0.28); g.add_color_stop_rgba(1, 0.09, 0.67, 0.6, 0)
    c.move_to(xs[0], y1); [c.line_to(x, y) for x, y in zip(xs, ys)]; c.line_to(xs[-1], y1); c.close_path(); c.set_source(g); c.fill()
    c.set_line_width(5); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_source_rgba(0.09, 0.67, 0.6, 1)
    c.move_to(xs[0], ys[0]); [c.line_to(x, y) for x, y in zip(xs, ys)]; c.stroke()
    c.set_source_rgba(0.09, 0.67, 0.6, 1); c.arc(xs[-1], ys[-1], 9, 0, 2 * math.pi); c.fill()
    c.set_source_rgba(0.84, 0.63, 0.16, 1); c.arc(CW - 110, 95, 42, 0, 2 * math.pi); c.fill()
    surf.flush()
    im = Image.frombuffer("RGBA", (CW, CH), bytes(surf.get_data()), "raw", "BGRA", 0, 1).copy()
    im.alpha_composite(txt("Au", 34, 800, WHITE, lat=True), (CW - 110 - 24, 70))
    im.alpha_composite(txt("الذهب مقابل الدولار", 40, 800), (CW - 170 - txt("الذهب مقابل الدولار", 40).width, 52))
    im.alpha_composite(txt("XAU / USD", 30, 600, SUB, lat=True), (CW - 170 - txt("XAU / USD", 30, 600, SUB, lat=True).width, 112))
    im.alpha_composite(txt("رسم توضيحي", 24, 600, SUB), (60, 60))
    return im


def coeffs(src, dst):
    m = []
    for (x, y), (u, v) in zip(dst, src):
        m.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); m.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    return np.linalg.solve(np.array(m, float), np.array(src, float).reshape(8))


def tilt(img, k):
    """k=1: strongly tilted (rotated in 3D), k=0: flat."""
    w, h = img.size
    pad = 200
    dw, dh = w + pad * 2, h + pad * 2
    sk = 0.22 * k; tl = 0.10 * k
    dst = [(pad + w * sk * 0.6, pad + h * tl), (pad + w * (1 - sk * 0.2), pad - h * tl * 0.6),
           (pad + w * (1 - sk * 0.2), pad + h * (1 + tl * 0.4)), (pad + w * sk * 0.6, pad + h * (1 - tl))]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    return img.transform((dw, dh), Image.PERSPECTIVE, coeffs(src, dst), Image.BICUBIC)


# ------------------------------------------------------------------ notification + idea cards
def notif(title, sub, pill=None, pill2=None):
    card = rrect(900, 170, 40, (255, 255, 255, 236), (210, 232, 245, 255))
    card.alpha_composite(logo(96), (900 - 96 - 34, 37))
    t = txt("Sisco", 28, 800, TEAL, lat=True); card.alpha_composite(t, (900 - 150 - t.width, 22))
    a = txt(title, 38, 800); card.alpha_composite(a, (900 - 150 - a.width, 52))
    b = txt(sub, 28, 600, SUB); card.alpha_composite(b, (900 - 150 - b.width, 108))
    x = 34
    for p, col in ((pill, GREEN), (pill2, RED)):
        if p:
            pt = txt(p, 28, 800, WHITE); pl = rrect(pt.width + 36, 56, 28, col + (255,))
            pl.alpha_composite(pt, (18, 2)); card.alpha_composite(pl, (x, 57)); x += pl.width + 14
    nt = txt("الآن", 24, 600, SUB); card.alpha_composite(nt, (34, 14)) if not pill else None
    return shadowed(card, 24, 14, 50)


def idea_card():
    card = rrect(900, 700, 44, (255, 255, 255, 245), (210, 232, 245, 255))
    card.alpha_composite(logo(84), (900 - 84 - 40, 40))
    t = txt("فكرة شراء", 46, 900, GREEN); card.alpha_composite(t, (900 - 150 - t.width, 34))
    s = txt("XAUUSD", 30, 700, SUB, lat=True); card.alpha_composite(s, (900 - 150 - s.width, 96))
    ex = txt("مثال للتوضيح", 26, 700, SUB); pl = rrect(ex.width + 30, 50, 25, (232, 242, 250, 255)); pl.alpha_composite(ex, (15, 2))
    card.alpha_composite(pl, (40, 52))
    rows = [("منطقة الدخول", "محددة بكل تنبيه", BLUE), ("ستوب لوس", "دايماً موجود", RED),
            ("الأهداف", None, GREEN)]
    y = 190
    for label, val, col in rows:
        ImageDraw.Draw(card).rounded_rectangle([40, y, 860, y + 140], 30, fill=tuple(int(255 * 0.9 + v * 0.1) for v in col) + (255,))
        ImageDraw.Draw(card).rounded_rectangle([830, y + 30, 842, y + 110], 6, fill=col + (255,))
        lt = txt(label, 38, 800); card.alpha_composite(lt, (800 - lt.width, y + 18))
        if val:
            vt = txt(val, 30, 600, SUB); card.alpha_composite(vt, (800 - vt.width, y + 74))
        else:
            x = 800
            for tp in ("TP1", "TP2", "TP3"):
                tt = txt(tp, 28, 800, WHITE, lat=True); p = rrect(tt.width + 30, 50, 25, GREEN + (255,)); p.alpha_composite(tt, (15, 1))
                x -= p.width; card.alpha_composite(p, (x, y + 78)); x -= 14
        y += 160
    return shadowed(card, 30, 20, 55)


# ------------------------------------------------------------------ render
def words_in(fr, line, cy, t0, t, size=78, w=900, col=INK, step=0.12, a_all=1.0):
    ws = line.split(" ")
    k = sum(1 for i in range(len(ws)) if t >= t0 + i * step)
    if k == 0:
        return
    img = txt(" ".join(ws[:k]), size, w, col)
    full = txt(line.replace("*", ""), size, w, col)
    p = ease((t - t0 - (k - 1) * step) / 0.25)
    # right-aligned growth from the full line's right edge (RTL)
    x_right = W / 2 + full.width / 2
    put(fr, img, x_right - img.width / 2, cy, a_all * (0.6 + 0.4 * p))


def main(out):
    bg = background()
    card_cache = {}
    notifs = [notif("فكرة جديدة على الذهب", "شراء أو بيع، مع خطة كاملة"),
              notif("وصل السعر لمنطقة الدخول", "الفكرة صارت فعّالة"),
              notif("تحديث على الفكرة", "بتعرف أول بأول", "هدف", "ستوب")]
    idea = idea_card()
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if MUSIC:
        cmd += ["-stream_loop", "-1", "-i", str(random.choice(MUSIC)), "-filter_complex",
                f"[1:a]atrim=0:{T_END},volume=1.0,afade=t=in:d=0.2,afade=t=out:st={T_END - 1.2}:d=1.2[a]", "-map", "0:v", "-map", "[a]"]
    cmd += ["-t", str(T_END), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(int(T_END * FPS)):
        t = fi / FPS
        fr = bg.copy()
        # scene 1 (0–4.6): chart card
        if t < 5.2:
            frac = ease((t - 0.5) / 3.2)
            key = round(frac, 2)
            if key not in card_cache:
                card_cache[key] = chart_card(max(0.03, key))
            k = 1 - ease((t - 0.2) / 2.4)
            im = shadowed(tilt(card_cache[key], k), 30, 22, 55)
            a = ease(t / 0.5) * (1 - ease((t - 4.4) / 0.6))
            put(fr, im, W / 2, 1060 - 40 * (1 - ease(t / 2.6)) - 140 * ease((t - 4.4) / 0.8), a, 0.96 + 0.04 * (1 - k))
            fa = 1 - ease((t - 4.3) / 0.4)
            words_in(fr, "أغلب الناس", 360, 0.4, t, 70, 800, SUB, a_all=fa)
            words_in(fr, "لسا ما بيعرفوا *يقروا الشارت*", 465, 1.0, t, 70, 900, INK, 0.22, a_all=fa)
        # scene 2 (4.6–8.6): notifications
        if 4.5 <= t < 9.0:
            fa = 1 - ease((t - 8.4) / 0.5)
            words_in(fr, "كل حركة *بتوصلك*", 380, 4.7, t, 82, 900, INK, 0.18, a_all=fa)
            words_in(fr, "عالموبايل، أول بأول", 490, 5.2, t, 60, 700, SUB, 0.15, a_all=fa)
            for i, n in enumerate(notifs):
                t0 = 5.0 + i * 0.75
                p = ease((t - t0) / 0.5)
                if p <= 0:
                    continue
                y = 820 + i * 230
                put(fr, n, W / 2 + (1 - p) * 700, y, p * fa, 0.94 + 0.06 * p)
        # scene 3 (8.6–11.6): idea card
        if 8.5 <= t < 12.0:
            p = ease((t - 8.7) / 0.55); fa = 1 - ease((t - 11.4) / 0.5)
            words_in(fr, "دخول، ستوب، و*أهداف*", 360, 8.7, t, 82, 900, INK, 0.2, a_all=fa)
            words_in(fr, "واضحين بكل تنبيه", 470, 9.2, t, 60, 700, SUB, 0.15, a_all=fa)
            put(fr, idea, W / 2, 1070 + (1 - p) * 160, p * fa, 0.92 + 0.08 * p)
        # scene 4 (11.6–14.5): brand + CTA
        if t >= 11.6:
            p = ease((t - 11.6) / 0.5)
            put(fr, shadowed(logo(240), 30, 16, 60), W / 2, 640, p, 0.8 + 0.2 * p)
            s1 = txt("Sisco", 92, 800, INK, lat=True)
            put(fr, s1, W / 2, 860, p)
            p2 = ease((t - 12.0) / 0.4)
            put(fr, txt("تنبيهات *الذهب* عموبايلك", 66, 900), W / 2, 990, p2)
            p3 = ease((t - 12.4) / 0.4)
            ct = txt("سجّل هلق، الرابط بالبايو", 50, 800, WHITE)
            pill = rrect(ct.width + 90, 120, 60, TEAL + (255,)); pill.alpha_composite(ct, (45, 20))
            put(fr, shadowed(pill, 20, 12, 60), W / 2, 1160, p3, 0.9 + 0.1 * p3 + 0.02 * math.sin(max(0, t - 12.8) * 6))
            put(fr, txt("siscohub.onrender.com/welcome", 34, 600, SUB, lat=True), W / 2, 1290, p3)
            put(fr, txt("محتوى تعليمي وتنبيهات، مش نصيحة مالية. التداول فيه مخاطر", 28, 600, SUB), W / 2, 1560, p3)
        pr.stdin.write(fr.convert("RGB").tobytes())
    pr.stdin.close()
    if pr.wait():
        sys.exit("ffmpeg failed")


if __name__ == "__main__":
    main(sys.argv[1])
