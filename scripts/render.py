#!/usr/bin/env python3
"""Render every ad in content/ads.json to a 1080x1080 PNG in images/.

Usage: python3 scripts/render.py [--only johnson-01]
Needs Google Chrome or Chromium on PATH (GitHub's ubuntu runners have it).

Real product photos: drop a cut-out PNG (transparent background) or JPG into
content/photos/ named <brand>-NN.png (one ad) or <brand>.png (all ads of that brand),
e.g. content/photos/hikoki.png. It replaces the illustration on the ad.
"""
import base64, html, json, math, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "content", "config.json")))
ADS = json.load(open(os.path.join(ROOT, "content", "ads.json")))

# sky moods rotate weekly so the feed never looks the same two weeks running
MOODS = [
    dict(glow="#f4a261", far="#5b6f9a", mid="#3d4f7a", near="#26365c", snow="#fde8d7"),  # dawn
    dict(glow="#8fd3ff", far="#6b8fb5", mid="#46698f", near="#2c4a6b", snow="#ffffff"),  # day
    dict(glow="#ff7e8a", far="#7a5c8f", mid="#523f6e", near="#33284d", snow="#ffe1e6"),  # dusk
    dict(glow="#7f8cff", far="#3b4677", mid="#2a3360", near="#1b2145", snow="#dfe6ff"),  # night
]

DEFS = """<defs>
<filter id="sh" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="22" stdDeviation="22" flood-color="#000" flood-opacity=".45"/></filter>
<filter id="gl" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="10"/></filter>
<linearGradient id="steel" x1="0" x2="1"><stop offset="0" stop-color="#8b939e"/><stop offset=".45" stop-color="#eef1f4"/><stop offset=".55" stop-color="#d4d9df"/><stop offset="1" stop-color="#7d8590"/></linearGradient>
<linearGradient id="steelv" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f2f4f6"/><stop offset="1" stop-color="#a7aeb7"/></linearGradient>
<linearGradient id="warm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff4cf"/><stop offset=".6" stop-color="#f3c66b"/><stop offset="1" stop-color="#b9822d"/></linearGradient>
<linearGradient id="acc" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c2}"/><stop offset="1" stop-color="{c2d}"/></linearGradient>
<linearGradient id="dark" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2e3238"/><stop offset="1" stop-color="#0d0f12"/></linearGradient>
<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{far}"/><stop offset="1" stop-color="{glow}"/></linearGradient>
<linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".35"/><stop offset=".4" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>"""


def dzong(x, y, s=1.0, wall="#f3efe6"):
    """Small dzong silhouette: white walls, red khemar band, golden roof."""
    return (f'<g transform="translate({x},{y}) scale({s})">'
            f'<rect x="-60" y="-34" width="120" height="34" fill="{wall}"/>'
            f'<rect x="-60" y="-34" width="120" height="7" fill="#8e2b1f"/>'
            f'<path d="M-68 -34 L-50 -48 L50 -48 L68 -34Z" fill="#c9a227"/>'
            f'<rect x="-22" y="-70" width="44" height="22" fill="{wall}"/>'
            f'<rect x="-22" y="-70" width="44" height="5" fill="#8e2b1f"/>'
            f'<path d="M-30 -70 L-14 -82 L14 -82 L30 -70Z" fill="#c9a227"/><rect x="-2" y="-92" width="4" height="10" fill="#c9a227"/>'
            + "".join(f'<rect x="{-50 + k * 20}" y="-20" width="6" height="9" fill="#3b2a20"/>' for k in range(6))
            + '</g>')


def flags():
    cols = ["#2f6fd6", "#ffffff", "#d7392f", "#2fa35b", "#f2c230"]
    out = ['<path d="M560 150 Q820 250 1080 160" stroke="#ffffff88" stroke-width="2" fill="none"/>']
    for k in range(13):
        t = k / 12
        x = (1 - t) ** 2 * 560 + 2 * (1 - t) * t * 820 + t * t * 1080
        y = (1 - t) ** 2 * 150 + 2 * (1 - t) * t * 250 + t * t * 160
        out.append(f'<path d="M{x - 13:.0f} {y:.0f} h26 l-3 34 h-20z" fill="{cols[k % 5]}" opacity=".92" '
                   f'transform="rotate({(t - .5) * 18:.0f} {x:.0f} {y:.0f})"/>')
    return "".join(out)


def scene(m):
    return f"""
<rect width="1080" height="1080" fill="url(#sky)" opacity=".55"/>
<circle cx="830" cy="430" r="190" fill="{m['glow']}" opacity=".35" filter="url(#gl)"/>
<path d="M0 640 L120 520 L210 580 L360 430 L470 520 L600 400 L720 500 L850 380 L1080 560 L1080 930 L0 930Z" fill="{m['far']}"/>
<path d="M360 430 L320 470 L350 465 L375 480 L400 455Z M600 400 L565 440 L595 432 L620 450 L640 438Z M850 380 L805 425 L840 418 L870 432 L895 420Z" fill="{m['snow']}" opacity=".9"/>
<path d="M0 760 L160 640 L300 720 L460 610 L640 720 L800 630 L1080 760 L1080 930 L0 930Z" fill="{m['mid']}"/>
{dzong(300, 705, .9)}
<path d="M0 860 L200 770 L420 840 L640 760 L880 840 L1080 790 L1080 930 L0 930Z" fill="{m['near']}"/>
{flags()}"""


def hero_johnson(n):
    return f"""<g transform="translate(600,330)" filter="url(#sh)">
<rect x="0" y="0" width="360" height="560" rx="14" fill="url(#steel)"/>
<rect x="110" y="18" width="140" height="56" rx="10" fill="#0b0f16"/>
<path d="M132 58 l18 -22 l18 22z" fill="{{c2}}"/><text x="196" y="60" font-size="36" font-weight="800" fill="{{c2}}" font-family="Inter,Arial">{n}</text>
<rect x="30" y="92" width="300" height="450" fill="url(#warm)"/>
<rect x="30" y="92" width="300" height="14" fill="#fffbe9"/>
<rect x="60" y="120" width="240" height="300" rx="4" fill="#fff" opacity=".22"/>
<line x1="44" y1="380" x2="316" y2="380" stroke="#8a5a1c" stroke-width="7" stroke-linecap="round"/>
<rect x="30" y="500" width="300" height="42" fill="#7a4f1a" opacity=".55"/>
<rect x="30" y="92" width="70" height="450" fill="url(#steel)"/><rect x="260" y="92" width="70" height="450" fill="url(#steel)"/>
<line x1="100" y1="92" x2="100" y2="542" stroke="#5d646d" stroke-width="3"/><line x1="260" y1="92" x2="260" y2="542" stroke="#5d646d" stroke-width="3"/>
<rect x="0" y="0" width="360" height="560" rx="14" fill="url(#glass)"/>
</g>
<g transform="translate(985,560)" filter="url(#sh)"><rect width="56" height="120" rx="10" fill="url(#steelv)"/>
<circle cx="28" cy="38" r="14" fill="{{c2}}"/><circle cx="28" cy="38" r="22" fill="{{c2}}" opacity=".35" filter="url(#gl)"/><circle cx="28" cy="84" r="14" fill="#8b939e"/></g>"""


def hero_ais(n):
    snow = "".join(f'<circle cx="{40 + (k * 73) % 350}" cy="{40 + (k * 131) % 420}" r="{3 + k % 3}" fill="#fff" opacity=".85"/>'
                   for k in range(26))
    return f"""<g transform="translate(570,300)" filter="url(#sh)">
<rect x="0" y="0" width="420" height="520" rx="10" fill="#f7f8f9"/>
<rect x="14" y="14" width="392" height="492" rx="6" fill="#d9dde1"/>
<clipPath id="pane"><rect x="30" y="30" width="360" height="460"/></clipPath>
<g clip-path="url(#pane)">
<rect x="30" y="30" width="360" height="460" fill="url(#sky)"/>
<path d="M30 330 L120 210 L190 280 L280 160 L390 300 L390 490 L30 490Z" fill="#7e93b4"/>
<path d="M120 210 L95 245 L120 238 L140 252Z M280 160 L250 200 L278 192 L305 205Z" fill="#fff"/>
<path d="M30 420 L160 340 L270 400 L390 350 L390 490 L30 490Z" fill="#4e6788"/>
{dzong(250, 410, .7)}
{snow}
<rect x="30" y="30" width="360" height="460" fill="url(#glass)"/>
<path d="M60 60 L170 60 L60 200Z" fill="#fff" opacity=".18"/>
</g>
<rect x="200" y="14" width="20" height="492" fill="#f7f8f9"/><rect x="204" y="14" width="3" height="492" fill="#c8cdd2"/>
<rect x="14" y="14" width="392" height="492" rx="6" fill="none" stroke="#fff" stroke-width="16"/>
<rect x="176" y="230" width="12" height="60" rx="6" fill="#b9bfc6"/><rect x="232" y="230" width="12" height="60" rx="6" fill="#b9bfc6"/>
<rect x="-30" y="510" width="480" height="34" rx="6" fill="#efe9e0"/>
<g transform="translate(330,450)"><path d="M0 0 h56 l-6 60 h-44z" fill="{{c2}}"/><path d="M56 14 a16 16 0 0 1 0 30" stroke="{{c2}}" stroke-width="8" fill="none"/>
<path d="M14 -10 q-10 -20 4 -36 M34 -10 q-10 -22 6 -44" stroke="#fff" stroke-width="5" fill="none" opacity=".7" stroke-linecap="round"/></g>
</g>"""


def hero_vk(n):
    tiles = [("Lights", "ON", True), ("Heater", "22°C", True), ("Geyser", "6:00 AM", False), ("Door cam", "Live", True)]
    t = []
    for k, (name, val, on) in enumerate(tiles):
        x, y = 22 + (k % 2) * 128, 190 + (k // 2) * 150
        fg = "#0b1030" if on else "#ffffff"
        t.append(f'<rect x="{x}" y="{y}" width="116" height="136" rx="18" fill="{"{c2}" if on else "#ffffff"}" '
                 f'opacity="{1 if on else .12}"/>'
                 f'<text x="{x + 14}" y="{y + 92}" font-size="19" font-weight="700" fill="{fg}">{name}</text>'
                 f'<text x="{x + 14}" y="{y + 118}" font-size="16" fill="{fg}" opacity=".8">{val}</text>'
                 f'<circle cx="{x + 30}" cy="{y + 36}" r="16" fill="{fg}" opacity=".85"/>')
    return f"""<g transform="translate(650,270)">
<circle cx="150" cy="300" r="250" fill="{{c2}}" opacity=".18" filter="url(#gl)"/>
<path d="M-60 220 a260 260 0 0 1 420 0 M-20 180 a200 200 0 0 1 340 0" stroke="{{c2}}" stroke-width="6" fill="none" opacity=".5" stroke-linecap="round"/>
<g filter="url(#sh)"><rect x="0" y="40" width="300" height="600" rx="44" fill="url(#dark)"/>
<rect x="12" y="52" width="276" height="576" rx="34" fill="#141a3a"/>
<rect x="110" y="62" width="80" height="20" rx="10" fill="#000"/>
<g font-family="Inter,Arial">
<text x="28" y="130" font-size="16" fill="#fff" opacity=".7">Good evening</text>
<text x="28" y="164" font-size="26" font-weight="800" fill="#fff">My Home · 21°C</text>
{''.join(t)}
<rect x="22" y="500" width="244" height="90" rx="18" fill="#fff" opacity=".1"/>
<text x="40" y="538" font-size="18" font-weight="700" fill="#fff">Scene: Evening prayers</text>
<text x="40" y="566" font-size="15" fill="{{c2}}">Choesham lights · Heater on</text>
</g>
<rect x="0" y="40" width="300" height="600" rx="44" fill="url(#glass)"/></g></g>"""


def hero_hikoki(n):
    sparks = "".join(f'<line x1="0" y1="0" x2="{70 * math.cos(a / 10):.0f}" y2="{70 * math.sin(a / 10):.0f}" '
                     f'stroke="{["#ffd166", "#ff9f1c", "#fff3b0"][a % 3]}" stroke-width="{3 + a % 3}" stroke-linecap="round"/>'
                     for a in range(-30, 32, 5))
    dust = "".join(f'<rect x="{(k * 37) % 90 - 40}" y="{(k * 53) % 70}" width="{10 + k % 3 * 6}" height="{8 + k % 2 * 6}" '
                   f'fill="#b9b2a7" transform="rotate({k * 23})"/>' for k in range(9))
    return f"""<g transform="translate(500,380) scale(.86) rotate(-8 230 250)">
<g filter="url(#sh)">
<rect x="372" y="118" width="120" height="14" rx="4" fill="#9aa1a9"/>
<path d="M380 118 l12 14 M404 118 l12 14 M428 118 l12 14 M452 118 l12 14 M476 118 l12 14" stroke="#5d646d" stroke-width="4"/>
<rect x="320" y="96" width="62" height="58" rx="10" fill="url(#steelv)"/>
<path d="M40 70 h250 q40 0 40 40 v40 q0 40 -40 40 h-250 q-30 0 -30 -30 v-60 q0 -30 30 -30z" fill="url(#acc)"/>
<path d="M60 86 h200" stroke="#fff" stroke-width="10" stroke-linecap="round" opacity=".35"/>
<circle cx="70" cy="130" r="26" fill="#111" opacity=".85"/><path d="M58 120 h24 M58 130 h24 M58 140 h24" stroke="{{c2}}" stroke-width="3"/>
<path d="M120 190 h110 l-30 170 h-110z" fill="url(#dark)"/>
<path d="M108 230 h96 M100 270 h96 M92 310 h96" stroke="#3a3f46" stroke-width="5"/>
<rect x="196" y="196" width="26" height="44" rx="8" fill="#111"/>
<rect x="40" y="350" width="220" height="90" rx="16" fill="url(#dark)"/>
<rect x="40" y="350" width="220" height="16" rx="8" fill="url(#acc)"/>
<text x="150" y="418" text-anchor="middle" font-size="34" font-weight="900" fill="#fff" font-family="Inter,Arial">36V</text>
</g>
<g transform="translate(500,125)"><circle r="40" fill="#ffd166" opacity=".55" filter="url(#gl)"/>{sparks}</g>
</g>
<g transform="translate(990,500)">{dust}</g>"""


HEROES = {"johnson": hero_johnson, "ais": hero_ais, "vk": hero_vk, "hikoki": hero_hikoki}

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;box-sizing:border-box}}
body{{width:1080px;height:1080px;font-family:'Inter','Helvetica Neue',Arial,sans-serif;color:#fff;background:{c1};position:relative;overflow:hidden}}
svg.bg{{position:absolute;inset:0}}
.shade{{position:absolute;inset:0;background:linear-gradient(90deg,{c1}f2 0%,{c1}d0 38%,{c1}00 62%),linear-gradient(180deg,{c1}e6 0%,{c1}00 30%)}}
.brand{{position:absolute;top:58px;left:64px;display:flex;align-items:center;gap:16px}}
.brand i{{width:46px;height:46px;border-radius:12px;background:linear-gradient(135deg,{c2},{c2d});box-shadow:0 6px 18px {c2}66}}
.brand b{{font-size:32px;letter-spacing:.3px}}
.copy{{position:absolute;left:64px;top:170px;width:560px}}
.kick{{display:inline-block;font-size:20px;font-weight:800;letter-spacing:3px;text-transform:uppercase;color:{c2};margin-bottom:22px}}
h1{{font-size:{hs}px;line-height:1.02;font-weight:900;letter-spacing:-2px;text-shadow:0 4px 24px #0006}}
h1 em{{font-style:normal;color:{c2}}}
p.s{{font-size:30px;line-height:1.32;margin-top:24px;color:#ffffffe6;max-width:520px;text-shadow:0 2px 12px #0008}}
ul{{list-style:none;margin-top:30px;padding:0;display:flex;flex-direction:column;gap:12px;align-items:flex-start}}
li{{font-size:24px;font-weight:600;padding:10px 20px 10px 14px;border-radius:40px;background:#ffffff1c;border:1.5px solid #ffffff38;
 backdrop-filter:blur(8px);display:flex;align-items:center;gap:12px}}
li:before{{content:'✓';width:30px;height:30px;border-radius:50%;background:{c2};color:{c1};display:flex;align-items:center;justify-content:center;font-weight:900;font-size:18px}}
.band{{position:absolute;left:0;right:0;bottom:150px;height:24px;background:{c1}}}
.band:after{{content:'';position:absolute;inset:6px 0;background:repeating-linear-gradient(90deg,#fff 0 18px,#8e2b1f 18px 26px,#f2c230 26px 34px,#8e2b1f 34px 42px,{c2} 42px 60px,#8e2b1f 60px 68px)}}
.cta{{position:absolute;left:0;right:0;bottom:0;height:150px;background:#fff;color:{c1};display:flex;align-items:center;justify-content:space-between;padding:0 56px}}
.btn{{background:linear-gradient(135deg,{c2},{c2d});color:{c1};font-size:{cs}px;font-weight:800;padding:22px 34px;border-radius:60px;white-space:nowrap;box-shadow:0 10px 24px {c2}66}}
.ct{{text-align:right;white-space:nowrap;font-size:22px;line-height:1.4;font-weight:600}}
.ct b{{font-size:26px;font-weight:900;display:block}}
img.photo{{position:absolute;right:30px;bottom:180px;max-width:520px;max-height:620px;filter:drop-shadow(0 24px 30px #0008)}}
</style></head><body>
<svg class="bg" viewBox="0 0 1080 1080">{defs}{scene}{hero}</svg>
<div class="shade"></div>{photo}
<div class="brand"><i></i><b>{brand}</b></div>
<div class="copy"><span class="kick">{tagline}</span><h1>{h}</h1><p class="s">{s}</p><ul>{bullets}</ul></div>
<div class="band"></div>
<div class="cta"><div class="btn">{cta} &rarr;</div><div class="ct"><b>{biz}</b>{phone} &middot; {loc}</div></div>
</body></html>"""


def shade(hexc, f):
    c = [int(hexc[i:i + 2], 16) for i in (1, 3, 5)]
    c = [max(0, min(255, int(v * f if f < 1 else v + (255 - v) * (f - 1)))) for v in c]
    return "#%02x%02x%02x" % tuple(c)


def headline(text):
    words = html.escape(text).split(" ")
    k = max(1, len(words) // 2)
    return " ".join(words[:k]) + " <em>" + " ".join(words[k:]) + "</em>"


def photo_for(key, n):
    for name in (f"{key}-{n:02d}", key):
        for ext in ("png", "jpg", "jpeg", "webp"):
            p = os.path.join(ROOT, "content", "photos", f"{name}.{ext}")
            if os.path.exists(p):
                mime = "jpeg" if ext in ("jpg", "jpeg") else ext
                return f'<img class="photo" src="data:image/{mime};base64,{base64.b64encode(open(p, "rb").read()).decode()}">'
    return ""


def find_chrome():
    for c in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        if shutil.which(c):
            return shutil.which(c)
    sys.exit("Chrome/Chromium not found")


def render_ad(key, ad, i, png, chrome=None, photo_n=None):
    """Render one ad dict to png. i picks the sky mood and floor number."""
    chrome = chrome or find_chrome()
    b = CFG["brands"][key]
    c2d, c2l = shade(b["c2"], .72), shade(b["c2"], 1.35)
    m = MOODS[i % 4]
    photo = photo_for(key, photo_n if photo_n is not None else i + 1)
    hero = "" if photo else HEROES[key](i % 13 + 2).replace("{c2}", b["c2"])
    defs = DEFS.replace("{c2}", b["c2"]).replace("{c2d}", c2d).replace("{far}", m["far"]).replace("{glow}", m["glow"])
    L = len(ad["h"])
    hs = 88 if L < 20 else 76 if L < 28 else 66
    page = PAGE.format(
        c1=b["c1"], c2=b["c2"], c2d=c2d, c2l=c2l,
        brand=html.escape(b["name"]), tagline=html.escape(b["tagline"]), h=headline(ad["h"]),
        s=html.escape(ad["s"]), bullets="".join(f"<li>{html.escape(x)}</li>" for x in ad["b"]),
        cta=html.escape(ad["cta"]), cs=30 if len(ad["cta"]) <= 22 else 25,
        biz=html.escape(CFG["business_name"]), phone=html.escape(CFG["phone"]),
        loc=html.escape(CFG.get("location") or CFG.get("website", "")), hs=hs, defs=defs, scene=scene(m), hero=hero,
        photo=photo)
    src = os.path.join(tempfile.mkdtemp(), "ad.html")
    open(src, "w").write(page)
    os.makedirs(os.path.dirname(png), exist_ok=True)
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--window-size=1080,1080", f"--screenshot={png}", "file://" + src],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return png


def main():
    only = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--only" else None
    chrome = find_chrome()
    out = os.path.join(ROOT, "images")
    for key, ads in ADS.items():
        if key == "hashtags":
            continue
        for i, ad in enumerate(ads):
            name = f"{key}-{i + 1:02d}"
            if only and name != only:
                continue
            render_ad(key, ad, i, os.path.join(out, name + ".png"), chrome)
            print("rendered", name)


if __name__ == "__main__":
    main()
