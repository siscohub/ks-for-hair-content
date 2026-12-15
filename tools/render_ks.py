"""KS for Hair — brand-matched designs (owner's poster style: cream, brown-gold serif, script accents, logo).
Usage: python3 render_ks.py spec.json outdir
spec: {"post": {...}, "story": {...}}  each optional. Fields:
  kicker, title (CAPS serif headline), script (handwritten accent line), body (lines, \n), cta (story),
  footer (post), swatch ("#hex" -> hair-strand colour sample), swatch_label, rows ([[label, value], ...] for formula cards)
HIDE_BODY=1 hides everything below the headline (for reel reveal).
Top-level "theme": "xmas" (emerald), "xmas_red" (burgundy), "xmas_snow" (winter white), "xmas_lights" (fairy lights) or "xmas_gift" (red gift wrap): luxe Christmas look — dark festive background,
gold logo and gold headline, hanging baubles, bokeh lights, snow (owner's request 9 Dec 2026).
"""
import json, sys, pathlib, html, os, math, random
from playwright.sync_api import sync_playwright

T = pathlib.Path(__file__).resolve().parent
F = T / "node_modules/@fontsource"
def ff(fam, file, w=400, style="normal"):
    return f"@font-face{{font-family:{fam};font-weight:{w};font-style:{style};src:url(file://{F}/{file})}}"
FONTS = (ff("Serif", "cormorant-garamond/files/cormorant-garamond-latin-600-normal.woff2", 600)
         + ff("Serif", "cormorant-garamond/files/cormorant-garamond-latin-700-normal.woff2", 700)
         + ff("Script", "great-vibes/files/great-vibes-latin-400-normal.woff2")
         + ff("Sans", "lato/files/lato-latin-400-normal.woff2") + ff("Sans", "lato/files/lato-latin-700-normal.woff2", 700))
LOGO = (T / "assets/ks_logo.png").as_uri()
HIDE = ".reveal{visibility:hidden}" if os.environ.get("HIDE_BODY") else ""
# REEL_SAFE=1 (reels only, 15 Dec 2026): Instagram covers the top of a reel with its buttons and crops it to 3:4 in the
# profile grid, which hid the logo. Keep logo + text inside the safe zone (about 290 px top, 350 px bottom of 1920).
REEL_SAFE = os.environ.get("REEL_SAFE")
SAFE_CSS = ".wrap{top:290px!important;bottom:350px!important}body{--lw:300px!important;--gap:40px!important}"

CSS = FONTS + """
*{margin:0;box-sizing:border-box}
body{width:var(--w);height:var(--h);overflow:hidden;position:relative;font-family:Sans;color:#3B2A20;
 background:radial-gradient(ellipse at 70% 20%,#F6EDE3 0%,#EBDCCB 55%,#E2CFBA 100%)}
.frame{position:absolute;inset:34px;border:2px solid #B89466;border-radius:6px}
.wrap{position:absolute;inset:80px 86px;display:flex;flex-direction:column;align-items:center;text-align:center}
.logo{width:var(--lw);height:auto}
.orn{color:#B89466;font-size:30px;letter-spacing:10px;margin:10px 0 6px}
.kicker{font-weight:700;font-size:24px;letter-spacing:6px;text-transform:uppercase;color:#9A7448;margin-top:var(--gap)}
.title{white-space:nowrap;max-width:100%;font-family:Serif;font-weight:700;font-size:var(--ts);line-height:1.0;color:#6B4423;text-transform:uppercase;margin-top:14px;letter-spacing:1px}
.script{font-family:Script;font-size:var(--ss);color:#8A6237;margin-top:2px;line-height:1.1}
.heart{color:#8A6237}
.rule{display:flex;align-items:center;gap:16px;margin:22px 0;color:#8A6237;font-size:26px}
.rule:before,.rule:after{content:"";width:120px;height:2px;background:#B89466}
.panel{background:rgba(250,244,236,.78);border:2px solid #D7C1A3;border-radius:28px;padding:34px 40px;width:100%;display:flex;gap:34px;align-items:center;text-align:left}
.strand{flex:0 0 var(--sw);height:calc(var(--sw)*1.55);border-radius:var(--sw) var(--sw) 40px 40px;
 background:linear-gradient(100deg,rgba(255,255,255,.18) 0 6%,transparent 6% 12%,rgba(0,0,0,.10) 12% 15%,transparent 15% 30%,rgba(255,255,255,.14) 30% 33%,transparent 33% 52%,rgba(0,0,0,.10) 52% 55%,transparent 55% 74%,rgba(255,255,255,.16) 74% 77%,transparent 77%),
 linear-gradient(180deg,rgba(0,0,0,.25),rgba(255,255,255,.08) 40%,rgba(0,0,0,.18)),var(--c);box-shadow:0 10px 24px rgba(80,50,20,.25)}
.slabel{font-family:Script;font-size:34px;color:#8A6237;text-align:center;margin-top:8px}
.rows{flex:1;display:flex;flex-direction:column;gap:var(--rg,16px)}
.row .k{font-weight:700;font-size:21px;letter-spacing:3px;text-transform:uppercase;color:#9A7448}
.row .v{font-family:Serif;font-weight:700;font-size:var(--vs);color:#3B2A20;line-height:1.1}
.body{font-size:var(--bs);line-height:1.6;color:#4A3A30;white-space:pre-line}
.note{font-size:var(--ns);color:#7A6455;margin-top:22px;line-height:1.45;white-space:pre-line}
.cta{margin-top:auto;background:#6B4423;color:#F6EDE3;font-weight:700;font-size:34px;letter-spacing:2px;padding:26px 60px;border-radius:70px}
.foot{margin-top:auto;font-family:Script;font-size:46px;color:#8A6237}
.small{font-size:20px;letter-spacing:4px;color:#7A6455;margin-top:6px}
"""

LOGO_GOLD = (T / "assets/ks_logo_gold.png").as_uri()
XMAS_BG = {"xmas": ("#14513C", "#0A2E22", "#051A13"), "xmas_red": ("#7A1A26", "#4A0C16", "#2A050B")}
XMAS_CSS = """
body{color:#F4E9D6;background:radial-gradient(ellipse at 50% 30%,var(--b1) 0%,var(--b2) 55%,var(--b3) 100%)}
.frame{border:2px solid #C9A257;box-shadow:inset 0 0 0 8px rgba(201,162,87,.12)}
.title{background:linear-gradient(180deg,#FBE7B0 0%,#E2B865 45%,#B8873A 100%);-webkit-background-clip:text;background-clip:text;color:transparent;text-shadow:none;filter:drop-shadow(0 3px 6px rgba(0,0,0,.35))}
.kicker{color:#E2C27E}.script,.heart{color:#F4E9D6}.orn{color:#D9B26A}
.rule{color:#D9B26A}.rule:before,.rule:after{background:linear-gradient(90deg,transparent,#C9A257,transparent)}
.body{color:#F1E6D2}.note{color:#E6D7BE}.small{color:#D9C7A5}.foot{color:#E2C27E}
.panel{background:rgba(255,255,255,.06);border-color:rgba(201,162,87,.6)}.row .v{color:#F4E9D6}.row .k{color:#E2C27E}
.cta{background:linear-gradient(180deg,#F3D58E,#C9963F);color:#2A1A08;box-shadow:0 10px 30px rgba(0,0,0,.35),0 0 0 2px rgba(255,240,200,.35) inset}
.deco{position:absolute;inset:0;pointer-events:none;z-index:0}.wrap{z-index:1}
"""


def garland(w, h, seed=7):
    """Luxe Christmas decor (SVG): blurred gold bokeh lights, gold baubles hanging from the top on thin strings, sparkles, light snow."""
    r = random.Random(seed)
    g = ["<defs><filter id=bl x='-100%' y='-100%' width='300%' height='300%'><feGaussianBlur stdDeviation='18'/></filter><filter id=bl2 x='-100%' y='-100%' width='300%' height='300%'><feGaussianBlur stdDeviation='6'/></filter>"
         "<radialGradient id=gb cx='35%' cy='30%' r='75%'><stop offset='0' stop-color='#FFF4CC'/><stop offset='.35' stop-color='#E6BE6A'/><stop offset='1' stop-color='#8A5E22'/></radialGradient>"
         "<radialGradient id=rb cx='35%' cy='30%' r='75%'><stop offset='0' stop-color='#FF9AA0'/><stop offset='.35' stop-color='#C21F2F'/><stop offset='1' stop-color='#5E0A12'/></radialGradient>"
         "<radialGradient id=wb cx='35%' cy='30%' r='75%'><stop offset='0' stop-color='#FFFFFF'/><stop offset='.4' stop-color='#E9E2D6'/><stop offset='1' stop-color='#9C8F7C'/></radialGradient></defs>"]
    for _ in range(int(w * h / 60000)):   # bokeh
        x, y = r.uniform(0, w), r.uniform(0, h); rad = r.uniform(18, 60)
        g.append(f"<circle cx='{x:.0f}' cy='{y:.0f}' r='{rad:.0f}' fill='#F2C66B' opacity='{r.uniform(.06,.2):.2f}' filter='url(#bl)'/>")
    for _ in range(int(w * h / 25000)):   # small glowing dots
        x, y = r.uniform(0, w), r.uniform(0, h)
        g.append(f"<circle cx='{x:.0f}' cy='{y:.0f}' r='{r.uniform(3,7):.1f}' fill='#FFE3A1' opacity='{r.uniform(.2,.6):.2f}' filter='url(#bl2)'/>")
    for _ in range(int(w * h / 14000)):   # snow
        g.append(f"<circle cx='{r.uniform(0,w):.0f}' cy='{r.uniform(0,h):.0f}' r='{r.uniform(1.2,3.4):.1f}' fill='white' opacity='{r.uniform(.25,.7):.2f}'/>")
    def bauble(x, string, rad, grad):
        y = string + rad
        g.append(f"<line x1='{x}' y1='0' x2='{x}' y2='{string-6}' stroke='#D9B26A' stroke-width='1.6' opacity='.8'/>")
        g.append(f"<rect x='{x-rad*.28:.0f}' y='{string-10}' width='{rad*.56:.0f}' height='14' rx='3' fill='#D9B26A'/>")
        g.append(f"<circle cx='{x}' cy='{y}' r='{rad}' fill='url(#{grad})'/>")
        g.append(f"<ellipse cx='{x-rad*.32:.0f}' cy='{y-rad*.38:.0f}' rx='{rad*.22:.0f}' ry='{rad*.12:.0f}' fill='white' opacity='.7' transform='rotate(-30 {x-rad*.32:.0f} {y-rad*.38:.0f})'/>")
    def star(x, y, s):
        pts = []
        for i in range(8):
            rr = s if i % 2 == 0 else s * .22
            a = math.pi / 4 * i
            pts.append(f"{x+math.cos(a)*rr:.1f},{y+math.sin(a)*rr:.1f}")
        g.append(f"<polygon points='{' '.join(pts)}' fill='#FFF1C7' opacity='.9'/>")
    side = [(70, 150, 34, "gb"), (150, 70, 24, "rb"), (215, 230, 20, "wb")]
    for x, st, rad, gr in side:
        bauble(x, st, rad, gr); bauble(w - x, st + 20, rad, {"gb": "rb", "rb": "gb", "wb": "wb"}[gr])
    for _ in range(14):
        star(r.choice([r.uniform(40, 190), r.uniform(w - 190, w - 40)]), r.uniform(300, h - 60), r.uniform(6, 14))
    return f"<svg class=deco viewBox='0 0 {w} {h}' width='{w}' height='{h}'>{''.join(g)}</svg>"


# ---- more Christmas looks (owner asked for a different design, 12 Dec 2026) ----
LOGO_WHITE = (T / "assets/ks_logo_white.png").as_uri()
LOGO_NAVY = (T / "assets/ks_logo_navy.png").as_uri()
_BASE_X = ".deco{position:absolute;inset:0;pointer-events:none;z-index:0}.wrap{z-index:1}"


def _snowflake(x, y, s, col, op, rot):
    arms = []
    for i in range(6):
        a = rot + i * 60
        arms.append(f"<g transform='rotate({a:.0f} {x:.0f} {y:.0f})'>"
                    f"<line x1='{x}' y1='{y}' x2='{x}' y2='{y - s}' />"
                    f"<line x1='{x}' y1='{y - s*.55:.1f}' x2='{x - s*.22:.1f}' y2='{y - s*.75:.1f}' />"
                    f"<line x1='{x}' y1='{y - s*.55:.1f}' x2='{x + s*.22:.1f}' y2='{y - s*.75:.1f}' />"
                    f"<line x1='{x}' y1='{y - s*.3:.1f}' x2='{x - s*.14:.1f}' y2='{y - s*.42:.1f}' />"
                    f"<line x1='{x}' y1='{y - s*.3:.1f}' x2='{x + s*.14:.1f}' y2='{y - s*.42:.1f}' /></g>")
    return f"<g stroke='{col}' stroke-width='{max(2, s/22):.1f}' stroke-linecap='round' opacity='{op}'>{''.join(arms)}</g>"


def deco_snow(w, h, seed=3):
    r = random.Random(seed); g = []
    for x, y, s in ((90, 120, 90), (w - 110, 160, 120), (70, h - 160, 110), (w - 90, h - 120, 80), (w * .5, 40, 40)):
        g.append(_snowflake(x, y, s, "#9DB8D2", .55, r.randint(0, 30)))
    for _ in range(int(w * h / 26000)):
        x, y = r.uniform(0, w), r.uniform(0, h)
        if 150 < x < w - 150 and 260 < y < h - 260 and r.random() < .7:
            continue
        g.append(_snowflake(round(x), round(y), r.uniform(10, 22), "#B8CDE0", round(r.uniform(.35, .7), 2), r.randint(0, 60)))
    for _ in range(int(w * h / 9000)):
        g.append(f"<circle cx='{r.uniform(0,w):.0f}' cy='{r.uniform(0,h):.0f}' r='{r.uniform(1.5,4):.1f}' fill='#FFFFFF' opacity='{r.uniform(.5,.95):.2f}'/>")
    return f"<svg class=deco viewBox='0 0 {w} {h}' width='{w}' height='{h}'>{''.join(g)}</svg>"


def deco_lights(w, h, seed=5):
    r = random.Random(seed)
    g = ["<defs><filter id=gl x='-200%' y='-200%' width='500%' height='500%'><feGaussianBlur stdDeviation='9'/></filter>"
         "<filter id=bk x='-100%' y='-100%' width='300%' height='300%'><feGaussianBlur stdDeviation='22'/></filter></defs>"]
    for _ in range(int(w * h / 70000)):
        g.append(f"<circle cx='{r.uniform(0,w):.0f}' cy='{r.uniform(0,h):.0f}' r='{r.uniform(25,70):.0f}' fill='{r.choice(['#FFB347','#FFD27A','#FF8A5B'])}' opacity='{r.uniform(.06,.16):.2f}' filter='url(#bk)'/>")
    def string(y0, sag, n):
        pts = []
        for i in range(n + 1):
            t = i / n; x = -20 + (w + 40) * t; y = y0 + sag * 4 * t * (1 - t)
            pts.append((x, y))
        g.append("<polyline points='" + " ".join(f"{x:.0f},{y:.0f}" for x, y in pts) + "' fill='none' stroke='#3B2A1E' stroke-width='3'/>")
        for i in range(1, n):
            x, y = pts[i]; col = ["#FFD86B", "#FF6B5B", "#7FD6A8", "#FFB347", "#8FC7FF"][i % 5]
            g.append(f"<circle cx='{x:.0f}' cy='{y+22:.0f}' r='26' fill='{col}' opacity='.55' filter='url(#gl)'/>")
            g.append(f"<rect x='{x-6:.0f}' y='{y-2:.0f}' width='12' height='12' rx='2' fill='#5A4636'/>")
            g.append(f"<ellipse cx='{x:.0f}' cy='{y+22:.0f}' rx='10' ry='15' fill='{col}'/>")
            g.append(f"<ellipse cx='{x-3:.0f}' cy='{y+16:.0f}' rx='3' ry='5' fill='white' opacity='.7'/>")
    string(-10, 120, 9); string(h - 150, -60, 11)
    return f"<svg class=deco viewBox='0 0 {w} {h}' width='{w}' height='{h}'>{''.join(g)}</svg>"


def deco_gift(w, h, seed=9):
    r = random.Random(seed)
    g = ["<defs><linearGradient id=rib x1='0' x2='1'><stop offset='0' stop-color='#B8862E'/><stop offset='.5' stop-color='#F7DC8F'/><stop offset='1' stop-color='#B8862E'/></linearGradient>"
         "<linearGradient id=ribh x1='0' x2='0' y1='0' y2='1'><stop offset='0' stop-color='#B8862E'/><stop offset='.5' stop-color='#F7DC8F'/><stop offset='1' stop-color='#B8862E'/></linearGradient>"
         "<pattern id=dots width='46' height='46' patternUnits='userSpaceOnUse'><circle cx='23' cy='23' r='3' fill='white' opacity='.10'/></pattern></defs>",
         f"<rect width='{w}' height='{h}' fill='url(#dots)'/>"]
    rx = 120; ry = 120
    g.append(f"<rect x='{rx-22}' y='0' width='44' height='{h}' fill='url(#rib)'/>")
    g.append(f"<rect x='0' y='{ry-22}' width='{w}' height='44' fill='url(#ribh)'/>")
    # bow at the crossing
    for sx in (-1, 1):
        g.append(f"<path d='M{rx},{ry} C{rx+sx*40},{ry-90} {rx+sx*120},{ry-70} {rx+sx*95},{ry-10} C{rx+sx*80},{ry+20} {rx+sx*30},{ry+10} {rx},{ry} Z' fill='url(#rib)' stroke='#9C6F22' stroke-width='2'/>")
        g.append(f"<path d='M{rx},{ry} L{rx+sx*55},{ry+110} L{rx+sx*30},{ry+105} L{rx+sx*18},{ry+125} Z' fill='url(#ribh)' stroke='#9C6F22' stroke-width='2'/>")
    g.append(f"<circle cx='{rx}' cy='{ry}' r='20' fill='#E8C46C' stroke='#9C6F22' stroke-width='2'/>")
    for _ in range(16):
        x, y = r.choice([r.uniform(30, 90), r.uniform(w - 90, w - 30)]), r.uniform(320, h - 60)
        g.append(f"<path d='M{x:.0f},{y-12:.0f} L{x+3:.0f},{y-3:.0f} L{x+12:.0f},{y:.0f} L{x+3:.0f},{y+3:.0f} L{x:.0f},{y+12:.0f} L{x-3:.0f},{y+3:.0f} L{x-12:.0f},{y:.0f} L{x-3:.0f},{y-3:.0f} Z' fill='#FFF1C7' opacity='.85'/>")
    return f"<svg class=deco viewBox='0 0 {w} {h}' width='{w}' height='{h}'>{''.join(g)}</svg>"


EXTRA_THEMES = {
    "xmas_snow": ("""
body{color:#1E3A5F;background:linear-gradient(180deg,#FBFDFF 0%,#EAF2F9 55%,#D7E5F1 100%)}
.frame{border:2px solid #A9C1D9}.title{color:#1E3A5F}.kicker{color:#B3202A}.script,.heart{color:#B3202A}
.orn{color:#7E9DBD}.rule{color:#B3202A}.rule:before,.rule:after{background:#A9C1D9}
.body{color:#2C4763}.note,.small{color:#4E6984}.foot{color:#B3202A}
.panel{background:rgba(255,255,255,.75);border-color:#C3D5E6}.row .k{color:#B3202A}.row .v{color:#1E3A5F}
.cta{background:#B3202A;color:#FFFFFF;box-shadow:0 10px 24px rgba(179,32,42,.28)}
""" + _BASE_X, deco_snow, LOGO_NAVY),
    "xmas_lights": ("""
body{color:#F5E9D8;background:radial-gradient(ellipse at 50% 35%,#4A2E1F 0%,#2B1A12 55%,#140B07 100%)}
.frame{border:2px solid rgba(255,210,122,.55)}
.title{color:#FFD27A;text-shadow:0 0 18px rgba(255,190,90,.45)}.kicker{color:#FFB37A}.script,.heart{color:#FFF1DC}
.orn{color:#FFD27A}.rule{color:#FFD27A}.rule:before,.rule:after{background:rgba(255,210,122,.6)}
.body{color:#F3E6D3}.note,.small{color:#E2CFB6}.foot{color:#FFD27A}
.panel{background:rgba(255,255,255,.06);border-color:rgba(255,210,122,.45)}.row .k{color:#FFB37A}.row .v{color:#FFF1DC}
.cta{background:linear-gradient(180deg,#FFD98A,#F0A84A);color:#2B1A12;box-shadow:0 0 30px rgba(255,190,90,.35)}
.wrap{top:190px!important;bottom:200px!important}
""" + _BASE_X, deco_lights, LOGO_GOLD),
    "xmas_gift": ("""
body{color:#FFFFFF;background:radial-gradient(ellipse at 55% 35%,#D9262F 0%,#B3141E 55%,#7E0B12 100%)}
.frame{border:2px solid rgba(247,220,143,.8)}
.title{color:#FFFFFF;text-shadow:0 4px 0 rgba(120,10,15,.35)}.kicker{color:#F7DC8F}.script,.heart{color:#F7DC8F}
.orn{color:#F7DC8F}.rule{color:#F7DC8F}.rule:before,.rule:after{background:rgba(247,220,143,.8)}
.body{color:#FFF4F0}.note,.small{color:#FFE2DA}.foot{color:#F7DC8F}
.panel{background:rgba(255,255,255,.10);border-color:rgba(247,220,143,.6)}.row .k{color:#F7DC8F}.row .v{color:#FFFFFF}
.cta{background:#FFFFFF;color:#B3141E;box-shadow:0 10px 26px rgba(60,0,5,.35)}
.wrap{left:200px!important;top:200px!important}
""" + _BASE_X, deco_gift, LOGO_WHITE),
}


FIT_JS = "<script>document.querySelectorAll('.title').forEach(t=>{let f=parseFloat(getComputedStyle(t).fontSize);while(t.scrollWidth>t.parentElement.clientWidth&&f>40){f-=2;t.style.fontSize=f+'px'}})</script>"

def e(s): return html.escape(s or "")

def block(d, story):
    out = f"<img class=logo src='{LOGO}'><div class=orn>— ✦ —</div>"
    if d.get("kicker"): out += f"<div class=kicker>{e(d['kicker'])}</div>"
    out += f"<div class=title>{e(d['title']).replace(chr(10), '<br>')}</div>"
    if d.get("script"): out += f"<div class=script>{e(d['script'])} <span class=heart>♡</span></div>"
    out += "<div class=reveal style='width:100%;display:flex;flex-direction:column;align-items:center;flex:1'>"
    out += "<div class=rule>♥</div>"
    if d.get("swatch") or d.get("rows"):
        sw = ""
        if d.get("swatch"):
            sw = f"<div><div class=strand style='--c:{e(d['swatch'])}'></div><div class=slabel>{e(d.get('swatch_label',''))}</div></div>"
        rows = "".join(f"<div class=row><div class=k>{e(k)}</div><div class=v>{e(v)}</div></div>" for k, v in d.get("rows", []))
        body = f"<div class=body style='margin-top:6px'>{e(d['body'])}</div>" if d.get("body") and not rows else ""
        out += f"<div class=panel>{sw}<div class=rows>{rows}{body}</div></div>"
        if d.get("note"): out += f"<div class=note>{e(d['note'])}</div>"
    elif d.get("body"):
        out += f"<div class=body>{e(d['body'])}</div>"
    if story and d.get("cta"): out += f"<div class=cta>{e(d['cta'])}</div>"
    out += f"<div class=foot>{e(d.get('footer') or 'Dein Style. Dein Moment.')}</div>" if not story else "<div class=small>KS FOR HAIR · GRAZ</div>"
    out += "</div>"
    return out

def page(w, h, v, inner, theme=None):
    style = ";".join(f"--{k}:{x}" for k, x in v.items())
    xm = theme in XMAS_BG
    extra = XMAS_CSS if xm else ""
    deco = garland(w, h) if xm else ""
    if theme in EXTRA_THEMES:
        css_x, deco_fn, logo_x = EXTRA_THEMES[theme]
        extra = css_x; deco = deco_fn(w, h); inner = inner.replace(LOGO, logo_x)
    if xm:
        b1, b2, b3 = XMAS_BG[theme]; style += f";--b1:{b1};--b2:{b2};--b3:{b3}"
        inner = inner.replace(LOGO, LOGO_GOLD)
    safe = SAFE_CSS if (REEL_SAFE and h == 1920) else ""
    return f"<html><head><meta charset=utf-8><style>{CSS}{extra}{safe}{HIDE}</style></head><body style='--w:{w}px;--h:{h}px;{style}'>{deco}<div class=frame></div><div class=wrap>{inner}</div>{FIT_JS}</body></html>"

def main(spec, out):
    s = json.loads(pathlib.Path(spec).read_text(encoding="utf-8"))
    out = pathlib.Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    jobs = []
    if s.get("post"):
        jobs.append(("post", 1080, 1350, page(1080, 1350, {"lw": "300px", "gap": "18px", "ts": "88px", "ss": "70px", "bs": "34px", "sw": "170px", "vs": "38px", "ns": "20px"}, block(s["post"], False), s.get("theme"))))
    if s.get("story"):
        jobs.append(("story", 1080, 1920, page(1080, 1920, {"lw": "360px", "gap": "70px", "ts": "110px", "ss": "92px", "bs": "42px", "sw": "250px", "vs": "54px", "ns": "26px", "rg": "26px"}, block(s["story"], True), s.get("theme"))))
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--allow-file-access-from-files"])
        for name, w, h, doc in jobs:
            f = out / f"{name}.html"; f.write_text(doc, encoding="utf-8")
            pg = b.new_page(viewport={"width": w, "height": h}); pg.goto(f.as_uri()); pg.wait_for_timeout(500)
            pg.screenshot(path=str(out / f"{name}.png")); f.unlink()
        b.close()

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
