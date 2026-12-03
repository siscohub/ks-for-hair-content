"""Animated chart-pattern reel for SiscoHub (1080x1920, ~25 s, no voice).

Style (owner's request 3 Dec 2026): the chart draws itself candle by candle, the viewer is asked
"شراء ولا بيع؟" with a 3-2-1 countdown, then the pattern is explained step by step on the chart
(parts highlighted, name, the key line, breakout, measured move), and a short outro with the logo.
All visuals are original and synthetic (no real prices), Sisco colours, no third-party branding.

Usage: python3 make_pattern_reel.py spec.json out.mp4
spec: {"pattern": "bull_flag" | "bear_flag" | "double_bottom" | "double_top",
       "seed": 3 (optional, varies the candles),
       "hook": "+شراء+ ولا ^بيع^؟" (optional title override),
       "outro": "شو النموذج الجاي؟" (optional)}
Title markup: *teal*  +green+  ^red^.
Needs: pycairo, Pillow with raqm, numpy, ffmpeg, tools/node_modules/@fontsource/cairo.
"""
import json, math, pathlib, random, re, subprocess, sys
import numpy as np
import cairo
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FD = ROOT / "tools/node_modules/@fontsource/cairo/files"
LOGO = ROOT / "tools/assets/sisco_logo.jpg"
MUSIC = sorted((ROOT / "tools/assets/music").glob("sisco*.m4a"))
W, H, FPS = 1080, 1920, 30
BG = (11, 15, 20)
TEAL = (53, 198, 179); BLUE = (91, 139, 239); GREEN = (38, 214, 140); RED = (240, 82, 92)
GOLD = (245, 196, 81); WHITE = (243, 241, 234); GREY = (120, 126, 136)
CX0, CX1, CY0, CY1 = 70, 920, 660, 1420          # chart box (inside TikTok/IG safe zone)


def font(w, size):
    return ImageFont.truetype(str(FD / f"cairo-arabic-{w}-normal.woff2"), size)


def font_lat(w, size):
    return ImageFont.truetype(str(FD / f"cairo-latin-{w}-normal.woff2"), size)


# ---------------------------------------------------------------- text (PIL, Arabic shaping via raqm)
_cache = {}
COLS = {"*": TEAL, "+": GREEN, "^": RED}


def rich(text, size, weight=800, base=WHITE, latin=False):
    """Render a rich RTL line to an RGBA image (cached)."""
    key = (text, size, weight, base, latin)
    if key in _cache:
        return _cache[key]
    f = font_lat(weight, size) if latin else font(weight, size)
    parts = [(m, COLS.get(m[0], base)) for m in re.findall(r"\*[^*]+\*|\+[^+]+\+|\^[^^]+\^|[^*+^]+", text)]
    parts = [(p.strip("*+^") if p[0] in COLS else p, c) for p, c in parts]
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    kw = {} if latin else {"direction": "rtl", "language": "ar"}
    widths = [d0.textlength(p, font=f, **kw) for p, _ in parts]
    tw = int(sum(widths)) + 16
    img = Image.new("RGBA", (tw, int(size * 1.9)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = tw - 8 if not latin else 8
    for (p, c), w in zip(parts, widths):
        if not latin:
            x -= w
        d.text((x + 3, 4), p, font=f, fill=(0, 0, 0, 170), **kw)
        d.text((x, 0), p, font=f, fill=c + (255,), **kw)
        if latin:
            x += w
    _cache[key] = img
    return img


def paste(frame, img, cx, cy, alpha=1.0, scale=1.0):
    if alpha <= 0:
        return
    if scale != 1.0:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BILINEAR)
    if alpha < 1:
        a = img.getchannel("A").point(lambda v: int(v * alpha))
        img = img.copy(); img.putalpha(a)
    frame.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))


def tag(text, col, size=34, fg=(10, 14, 18)):
    key = ("tag", text, col, size)
    if key in _cache:
        return _cache[key]
    t = rich(text, size, 800, fg)
    img = Image.new("RGBA", (t.width + 30, int(size * 1.75)), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius=14, fill=col + (240,))
    img.alpha_composite(t, (15, int((img.height - t.height) / 2) + 4))
    _cache[key] = img
    return img


# ---------------------------------------------------------------- synthetic candles
def ohlc(closes, rng, wick=1.2):
    o, h, l, c = [], [], [], []
    prev = closes[0] - 0.5
    for x in closes:
        op = prev + rng.normal(0, 0.25)
        hi = max(op, x) + abs(rng.normal(0, wick))
        lo = min(op, x) - abs(rng.normal(0, wick))
        o.append(op); h.append(hi); l.append(lo); c.append(x); prev = x
    return np.array(o), np.array(h), np.array(l), np.array(c)


def seg(a, b, n, rng, noise=1.0, ease=False):
    k = np.linspace(0, 1, n + 1)[1:]
    if ease:
        k = k ** 1.4
    return a + (b - a) * k + rng.normal(0, noise, n)


def build_flag(rng):
    base = 2 + rng.normal(0, 0.7, 6)
    pole = seg(2, 42, 13, rng, 1.3)
    k = np.arange(14)
    flag = 42 - 9 * k / 13 + 3.2 * np.sin(k * 1.15 + 0.6) + rng.normal(0, 0.5, 14)
    brk = seg(flag[-1], flag[-1] + 50, 16, rng, 1.4, ease=True)
    closes = np.concatenate([base, pole, flag, brk])
    o, h, l, c = ohlc(closes, rng)
    i_p0, i_p1, i_f0, i_f1 = 6, 18, 19, 32
    # channel lines through the flag
    xs = np.arange(i_f0, i_f1 + 1)
    slope = np.polyfit(xs, c[i_f0:i_f1 + 1], 1)[0]
    up = max(h[i] - slope * i for i in xs); lo_ = min(l[i] - slope * i for i in xs)
    upper = lambda i: up + slope * i
    lower = lambda i: lo_ + slope * i
    i_b = next(i for i in range(i_f1 + 1, len(c)) if c[i] > upper(i) + 0.6)
    pole_h = c[i_p1] - l[i_p0]
    return dict(o=o, h=h, l=l, c=c, n_pre=i_f1 + 1, i_p0=i_p0, i_p1=i_p1, i_f0=i_f0, i_f1=i_f1,
                upper=upper, lower=lower, i_b=i_b, pole_h=pole_h, pole_low=l[i_p0])


def build_double(rng):
    a = seg(62, 22, 16, rng, 1.3)
    b = seg(a[-1], 40, 8, rng, 1.0)
    cc = seg(b[-1], 22.5, 8, rng, 1.0)
    d = seg(cc[-1], 39, 8, rng, 1.0)
    e = seg(d[-1], 66, 14, rng, 1.3, ease=True)
    closes = np.concatenate([a, b, cc, d, e])
    o, h, l, c = ohlc(closes, rng)
    i_b1 = int(np.argmin(l[10:20])) + 10
    i_b2 = int(np.argmin(l[28:36])) + 28
    i_n = int(np.argmax(h[i_b1:i_b2])) + i_b1
    neck = h[i_n]
    i_pre = 40
    i_b = next(i for i in range(i_b2 + 2, len(c)) if c[i] > neck + 0.6)
    depth = neck - min(l[i_b1], l[i_b2])
    return dict(o=o, h=h, l=l, c=c, n_pre=i_pre, i_b1=i_b1, i_b2=i_b2, i_n=i_n, neck=neck, i_b=i_b, depth=depth)


def mirror(g):
    """Bullish → bearish: flip prices."""
    g = dict(g)
    o, h, l, c = -g["o"], -g["l"], -g["h"], -g["c"]
    g.update(o=o, h=h, l=l, c=c)
    return g


# ---------------------------------------------------------------- scripts (timeline of events)
T_DRAW, T_CNT, T_LOOK, T_PARTS, T_NAME, T_LINE, T_BRK, T_SIG, T_OUT, T_END = 0, 3.0, 6.2, 8.0, 11.2, 13.6, 15.6, 19.4, 22.8, 25.8

PATTERNS = {
    "bull_flag":     dict(kind="flag", bear=False, name="علم *الثور*", en="Bull Flag",
                          parts=("السارية", "العلم"), line="راقب *هالخط*", sig="+إشارة شراء+ ممكنة",
                          sigsub="بس بعد الإغلاق فوق الخط", meas="طول السارية"),
    "bear_flag":     dict(kind="flag", bear=True, name="علم *الدب*", en="Bear Flag",
                          parts=("السارية", "العلم"), line="راقب *هالخط*", sig="^إشارة بيع^ ممكنة",
                          sigsub="بس بعد الإغلاق تحت الخط", meas="طول السارية"),
    "double_bottom": dict(kind="double", bear=False, name="القاع *المزدوج*", en="Double Bottom",
                          parts=("قاع أول", "قاع تاني"), line="راقب *خط العنق*", sig="+إشارة شراء+ ممكنة",
                          sigsub="بس بعد الإغلاق فوق خط العنق", meas="نفس العمق"),
    "double_top":    dict(kind="double", bear=True, name="القمة *المزدوجة*", en="Double Top",
                          parts=("قمة أولى", "قمة تانية"), line="راقب *خط العنق*", sig="^إشارة بيع^ ممكنة",
                          sigsub="بس بعد الإغلاق تحت خط العنق", meas="نفس العمق"),
}


def make_events(spec):
    P = PATTERNS[spec["pattern"]]
    rng = np.random.default_rng(spec.get("seed", 3))
    g = build_flag(rng) if P["kind"] == "flag" else build_double(rng)
    sgn = -1 if P["bear"] else 1
    if P["bear"]:
        g = mirror(g)
    n = len(g["c"])
    E = []
    hook = spec.get("hook") or "+شراء+ ولا ^بيع^؟"
    E += [dict(k="title", t0=0.0, t1=T_LOOK, text=hook),
          dict(k="candles", t0=0.2, t1=T_CNT, a=0, b=g["n_pre"]),
          dict(k="count", t0=T_CNT, t1=T_LOOK, n=3)]
    last = g["n_pre"] - 1
    cl = g["c"][last]
    span = (g["h"].max() - g["l"].min())
    E.append(dict(k="guess", t0=T_CNT + 0.8, t1=T_LOOK, p0=(last, cl), p1=(last + 7, cl - sgn * span * 0.22)))
    E.append(dict(k="title", t0=T_LOOK, t1=T_PARTS, text="بس شوف *الشكل*"))
    if P["kind"] == "flag":
        p0, p1, f0, f1 = g["i_p0"], g["i_p1"], g["i_f0"], g["i_f1"]
        # channel lines (in mirrored space for bearish patterns)
        if P["bear"]:
            U = lambda i, L=g["lower"]: -L(i)
            Lw = lambda i, Uu=g["upper"]: -Uu(i)
        else:
            U, Lw = g["upper"], g["lower"]
        E.append(dict(k="title", t0=T_PARTS, t1=T_NAME, text=f"{P['parts'][0]} و*{P['parts'][1]}*"))
        polel, poleh = (g["l"][p0], g["h"][p1]) if not P["bear"] else (g["h"][p0], g["l"][p1])
        E.append(dict(k="poly", t0=T_PARTS, pts=[(p0 - 0.6, polel), (p1 + 0.5, poleh)], col=TEAL, w=7, arrow=True))
        E.append(dict(k="tag", t0=T_PARTS + 0.3, at=((p0 + p1) / 2 + 5, (polel + poleh) / 2 - sgn * span * 0.04), text=P["parts"][0], col=TEAL))
        box = [(f0 - 0.5, U(f0 - 0.5)), (f1 + 0.5, U(f1 + 0.5)), (f1 + 0.5, Lw(f1 + 0.5)), (f0 - 0.5, Lw(f0 - 0.5)), (f0 - 0.5, U(f0 - 0.5))]
        E.append(dict(k="poly", t0=T_PARTS + 1.3, pts=box, col=GOLD, w=4, fill=True))
        mid = (f0 + f1) / 2
        lbl_y = (Lw(mid) - sgn * span * 0.09)
        E.append(dict(k="tag", t0=T_PARTS + 1.7, at=(mid, lbl_y), text=P["parts"][1], col=GOLD))
        E.append(dict(k="title", t0=T_NAME, t1=T_LINE, text=P["name"], sub=P["en"], sublatin=True))
        key = U if not P["bear"] else Lw          # breakout line
        E.append(dict(k="title", t0=T_LINE, t1=T_SIG, text=P["line"]))
        E.append(dict(k="poly", t0=T_LINE, pts=[(f0 - 0.5, key(f0 - 0.5)), (g["i_b"] + 6, key(g["i_b"] + 6))], col=GOLD, w=6, glow=True, dur=1.2))
        i_b = g["i_b"]
        E.append(dict(k="candles", t0=T_BRK, t1=T_BRK + 2.4, a=g["n_pre"], b=n))
        brk_t = T_BRK + 2.4 * (i_b - g["n_pre"] + 1) / (n - g["n_pre"])
        E.append(dict(k="circle", t0=brk_t, at=(i_b, key(i_b))))
        ph = g["pole_h"]
        base0 = polel
        E.append(dict(k="arrow", t0=T_BRK + 1.0, x=p0 - 3.2, y0=base0, y1=base0 + sgn * ph, col=GOLD))
        E.append(dict(k="arrow", t0=T_BRK + 2.4, x=n + 2, y0=key(i_b), y1=key(i_b) + sgn * ph, col=TEAL))
        E.append(dict(k="tag", t0=T_BRK + 2.9, at=(n - 1.5, key(i_b) - sgn * span * 0.12), text=P["meas"], col=TEAL))
    else:
        b1, b2, neck = g["i_b1"], g["i_b2"], g["neck"] * sgn
        ext = (lambda i: g["l"][i]) if not P["bear"] else (lambda i: g["h"][i])
        E.append(dict(k="title", t0=T_PARTS, t1=T_NAME, text=f"{P['parts'][0]} و*{P['parts'][1]}*"))
        for j, (bi, t) in enumerate(((b1, T_PARTS + 0.2), (b2, T_PARTS + 1.2))):
            E.append(dict(k="circle", t0=t, at=(bi, ext(bi)), col=GOLD))
            E.append(dict(k="tag", t0=t + 0.3, at=(bi, ext(bi) - sgn * span * 0.1), text=P["parts"][j], col=GOLD))
        E.append(dict(k="poly", t0=T_PARTS + 2.0, pts=[(b1, ext(b1)), (b2, ext(b2))], col=GOLD, w=3, dash=True, dur=0.8))
        E.append(dict(k="title", t0=T_NAME, t1=T_LINE, text=P["name"], sub=P["en"], sublatin=True))
        E.append(dict(k="title", t0=T_LINE, t1=T_SIG, text=P["line"]))
        E.append(dict(k="poly", t0=T_LINE, pts=[(b1 - 6, neck), (g["i_b"] + 6, neck)], col=GOLD, w=6, glow=True, dur=1.2))
        E.append(dict(k="tag", t0=T_LINE + 0.8, at=(b1 - 3, neck + sgn * span * 0.07), text="خط العنق", col=GOLD))
        i_b = g["i_b"]
        E.append(dict(k="candles", t0=T_BRK, t1=T_BRK + 2.4, a=g["n_pre"], b=n))
        brk_t = T_BRK + 2.4 * (i_b - g["n_pre"] + 1) / (n - g["n_pre"])
        E.append(dict(k="circle", t0=brk_t, at=(i_b, neck)))
        d = g["depth"]
        E.append(dict(k="arrow", t0=T_BRK + 1.0, x=(b1 + b2) / 2, y0=neck, y1=neck - sgn * d, col=GOLD))
        E.append(dict(k="arrow", t0=T_BRK + 2.4, x=n + 2, y0=neck, y1=neck + sgn * d, col=TEAL))
        E.append(dict(k="tag", t0=T_BRK + 2.9, at=(n - 1.5, neck - sgn * span * 0.12), text=P["meas"], col=TEAL))
    E.append(dict(k="title", t0=T_SIG, t1=T_OUT, text=P["sig"], sub=P["sigsub"]))
    E.append(dict(k="note", t0=T_SIG + 1.0, t1=T_OUT, text="ولا نموذج بينجح كل مرة، والستوب أساسي"))
    E.append(dict(k="outro", t0=T_OUT, text=spec.get("outro") or "شو النموذج *الجاي*؟"))
    return g, E


# ---------------------------------------------------------------- drawing
def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def background():
    img = Image.new("RGB", (W, H), BG)
    a = np.asarray(img).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(((xx - 200) ** 2 + (yy - 250) ** 2) / (2 * 520.0 ** 2)))
    glow2 = np.exp(-(((xx - 950) ** 2 + (yy - 1500) ** 2) / (2 * 600.0 ** 2)))
    a += glow[..., None] * np.array([7, 26, 24]) + glow2[..., None] * np.array([4, 9, 24])
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(grid)
    for x in range(0, W, 90):
        d.line([(x, 0), (x, H)], fill=(255, 255, 255, 8))
    for y in range(0, H, 90):
        d.line([(0, y), (W, y)], fill=(255, 255, 255, 8))
    img.alpha_composite(grid)
    logo = Image.open(LOGO).convert("RGBA").resize((86, 86))
    m = Image.new("L", (86, 86), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, 85, 85], 20, fill=255)
    img.paste(logo, (70, 96), m)
    t = rich("Sisco", 40, 800, WHITE, latin=True); img.alpha_composite(t, (166, 108))
    t2 = rich("Hub", 40, 800, TEAL, latin=True); img.alpha_composite(t2, (166 + t.width - 12, 108))
    paste(img, rich("رسم توضيحي مش أسعار حقيقية، محتوى تعليمي فقط", 24, 600, GREY), W / 2, 1478)
    return img


class Chart:
    def __init__(self, g):
        self.g = g
        n = len(g["c"])
        lo, hi = g["l"].min(), g["h"].max()
        pad = (hi - lo) * 0.12
        self.lo, self.hi = lo - pad, hi + pad
        self.cw = (CX1 - CX0) / (n + 4)
        self.n = n

    def X(self, i):
        return CX0 + (i + 0.5) * self.cw + self.cw * 0.5

    def Y(self, p):
        return CY1 - (p - self.lo) / (self.hi - self.lo) * (CY1 - CY0)


def rgb(c, a=1.0):
    return (c[0] / 255, c[1] / 255, c[2] / 255, a)


def poly_partial(ctx, pts, frac):
    segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    lens = [math.dist(a, b) for a, b in segs]
    tot = sum(lens) * frac
    ctx.move_to(*pts[0])
    for (a, b), L in zip(segs, lens):
        if tot >= L:
            ctx.line_to(*b); tot -= L
        else:
            f = tot / L if L else 0
            ctx.line_to(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            break


def arrowhead(ctx, x, y, up, size=18):
    s = -1 if up else 1
    ctx.move_to(x, y); ctx.line_to(x - size * 0.7, y - s * size); ctx.line_to(x + size * 0.7, y - s * size); ctx.close_path()


def render(spec, out):
    g, E = make_events(spec)
    ch = Chart(g)
    bg = background()
    bgb = np.asarray(bg)[..., [2, 1, 0, 3]].copy()            # → BGRA for cairo
    nf = int(T_END * FPS)
    music = random.choice(MUSIC) if MUSIC else None
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music), "-filter_complex",
                f"[1:a]atrim=0:{T_END},volume=0.75,afade=t=in:d=0.5,afade=t=out:st={T_END - 1.5}:d=1.5[a]", "-map", "0:v", "-map", "[a]"]
    cmd += ["-t", str(T_END), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    outro_t = next(e["t0"] for e in E if e["k"] == "outro")

    def visible_candles(t):
        v = 0.0
        for e in E:
            if e["k"] == "candles" and t >= e["t0"]:
                v = max(v, e["a"] + (e["b"] - e["a"]) * min(1, (t - e["t0"]) / (e["t1"] - e["t0"])))
        return v

    for fi in range(nf):
        t = fi / FPS
        buf = bytearray(bgb.tobytes())
        surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, W, H, W * 4)
        ctx = cairo.Context(surf)
        dim = 1 - 0.75 * ease((t - outro_t) / 0.6) if t >= outro_t else 1.0
        # candles
        vc = visible_candles(t)
        for i in range(int(math.ceil(vc))):
            frac = min(1.0, vc - i) if i == int(vc) else 1.0
            o, h, l, c = g["o"][i], g["h"][i], g["l"][i], g["c"][i]
            col = GREEN if c >= o else RED
            x = ch.X(i)
            ctx.set_source_rgba(*rgb(col, dim * (0.4 + 0.6 * frac)))
            ctx.set_line_width(2.2)
            ctx.move_to(x, ch.Y(h)); ctx.line_to(x, ch.Y(l)); ctx.stroke()
            y0, y1 = ch.Y(max(o, c)), ch.Y(min(o, c))
            ctx.rectangle(x - ch.cw * 0.32, y0, ch.cw * 0.64, max(2.5, y1 - y0)); ctx.fill()
        # annotations
        for e in E:
            if t < e["t0"] or e["k"] in ("title", "candles", "count", "note", "outro", "tag"):
                continue
            if e.get("t1") and t > e["t1"] + 0.3:
                continue
            fade = 1.0
            if e.get("t1"):
                fade = 1 - ease((t - e["t1"]) / 0.3)
            p = ease((t - e["t0"]) / e.get("dur", 0.6))
            a = fade * dim
            if e["k"] == "guess":
                pts = [(ch.X(e["p0"][0]), ch.Y(e["p0"][1])), (ch.X(e["p1"][0]), ch.Y(e["p1"][1]))]
                ctx.set_dash([10, 9]); ctx.set_line_width(4); ctx.set_source_rgba(*rgb(RED, a))
                poly_partial(ctx, pts, p); ctx.stroke(); ctx.set_dash([])
            elif e["k"] == "poly":
                pts = [(ch.X(i), ch.Y(v)) for i, v in e["pts"]]
                if e.get("fill") and p >= 1:
                    ctx.move_to(*pts[0]); [ctx.line_to(*q) for q in pts[1:]]; ctx.close_path()
                    ctx.set_source_rgba(*rgb(e["col"], 0.13 * a)); ctx.fill()
                if e.get("glow"):
                    for w_, al in ((22, 0.10), (14, 0.18)):
                        ctx.set_line_width(w_); ctx.set_source_rgba(*rgb(e["col"], al * a)); poly_partial(ctx, pts, p); ctx.stroke()
                ctx.set_dash([12, 10] if e.get("dash") else [])
                ctx.set_line_width(e["w"]); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_source_rgba(*rgb(e["col"], a))
                poly_partial(ctx, pts, p); ctx.stroke(); ctx.set_dash([])
                if e.get("arrow") and p >= 1:
                    (x0, y0), (x1, y1) = pts[-2], pts[-1]
                    ang = math.atan2(y1 - y0, x1 - x0)
                    ctx.save(); ctx.translate(x1, y1); ctx.rotate(ang)
                    ctx.move_to(8, 0); ctx.line_to(-18, -12); ctx.line_to(-18, 12); ctx.close_path(); ctx.fill(); ctx.restore()
            elif e["k"] == "circle":
                x, y = ch.X(e["at"][0]), ch.Y(e["at"][1])
                col = e.get("col", WHITE)
                pulse = 1 + 0.5 * max(0, 1 - (t - e["t0"]) / 0.5)
                ctx.set_line_width(4); ctx.set_source_rgba(*rgb(col, a))
                ctx.arc(x, y, 22 * pulse * p + 0.1, 0, 2 * math.pi); ctx.stroke()
                ctx.arc(x, y, 5 * p + 0.1, 0, 2 * math.pi); ctx.fill()
            elif e["k"] == "arrow":
                x = ch.X(e["x"]); y0 = ch.Y(e["y0"]); y1 = ch.Y(e["y1"])
                ym = y0 + (y1 - y0) * p
                ctx.set_line_width(5); ctx.set_source_rgba(*rgb(e["col"], a))
                ctx.move_to(x - 16, y0); ctx.line_to(x + 16, y0); ctx.stroke()
                ctx.move_to(x, y0); ctx.line_to(x, ym); ctx.stroke()
                arrowhead(ctx, x, ym, y1 < y0); ctx.fill()
        # countdown ring
        for e in E:
            if e["k"] == "count" and e["t0"] <= t < e["t1"]:
                el = t - e["t0"]; tot = e["t1"] - e["t0"]
                num = e["n"] - int(el / (tot / e["n"]))
                cx, cy, r = W / 2, 540, 58
                ctx.set_line_width(7); ctx.set_source_rgba(1, 1, 1, 0.12); ctx.arc(cx, cy, r, 0, 2 * math.pi); ctx.stroke()
                ctx.set_source_rgba(*rgb(GOLD)); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * (1 - el / tot)); ctx.stroke()
                e["_num"] = max(1, num)
        surf.flush()
        frame = Image.frombuffer("RGBA", (W, H), bytes(buf), "raw", "BGRA", 0, 1).copy()
        # PIL layers: tags, titles, countdown number, note, outro
        for e in E:
            if t < e["t0"]:
                continue
            k = e["k"]
            if k == "tag":
                if t >= outro_t:
                    continue
                p = ease((t - e["t0"]) / 0.35)
                paste(frame, tag(e["text"], e["col"]), ch.X(e["at"][0]), ch.Y(e["at"][1]), p, 0.85 + 0.15 * p)
            elif k == "title" and t < e["t1"] + 0.25:
                p = ease((t - e["t0"]) / 0.35); f = 1 - ease((t - e["t1"]) / 0.25) if t > e["t1"] else 1
                paste(frame, rich(e["text"], 84, 900), W / 2, 330, p * f, 0.9 + 0.1 * p)
                if e.get("sub"):
                    ps = ease((t - e["t0"] - 0.35) / 0.35)
                    paste(frame, rich(e["sub"], 46, 800, GOLD, latin=e.get("sublatin", False)), W / 2, 440, ps * f)
            elif k == "count" and t < e["t1"]:
                paste(frame, rich(str(e.get("_num", e["n"])), 70, 800, WHITE, latin=True), W / 2, 548)
            elif k == "note" and t < e["t1"] + 0.25:
                p = ease((t - e["t0"]) / 0.4); f = 1 - ease((t - e["t1"]) / 0.25) if t > e["t1"] else 1
                paste(frame, rich(e["text"], 38, 700, (200, 204, 211)), W / 2, 1570, p * f)
            elif k == "outro":
                p = ease((t - e["t0"] - 0.3) / 0.5)
                lg = Image.open(LOGO).convert("RGBA").resize((220, 220))
                m = Image.new("L", (220, 220), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, 219, 219], 48, fill=255)
                lg.putalpha(m)
                paste(frame, lg, W / 2, 760, p, 0.85 + 0.15 * p)
                s1 = rich("Sisco", 64, 800, WHITE, latin=True); s2 = rich("Hub", 64, 800, TEAL, latin=True)
                sw = s1.width + s2.width - 16
                paste(frame, s1, W / 2 - sw / 2 + s1.width / 2, 950, p); paste(frame, s2, W / 2 + sw / 2 - s2.width / 2, 950, p)
                p2 = ease((t - e["t0"] - 0.9) / 0.5)
                paste(frame, rich(e["text"], 70, 900), W / 2, 1110, p2)
                paste(frame, rich("اكتبلنا بالتعليقات وتابعنا", 44, 700, (200, 204, 211)), W / 2, 1210, p2)
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait():
        sys.exit("ffmpeg failed")


if __name__ == "__main__":
    render(json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2])
