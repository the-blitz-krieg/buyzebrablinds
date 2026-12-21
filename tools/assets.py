"""Build the brand asset files for buyzebrablinds.in from the brand kit's logo geometry.

Writes optimised SVGs (logo, one-colour logos, symbol, favicon, Open Graph master) and renders
the PNG icons and the Open Graph image with headless Chrome, so every file comes from one source.
Run: python3 tools/assets.py
"""
import base64, json, pathlib, subprocess, struct, io
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
BRAND = SRC / "assets" / "brand"
ICONS = SRC / "assets" / "icons"
BRAND.mkdir(parents=True, exist_ok=True)
ICONS.mkdir(parents=True, exist_ok=True)

parts = json.load(open(ROOT / "tools" / "logo-parts.json"))
(BUY_D, _, BUY_T), (BLINDS_D, _, BLINDS_T) = parts["paths"]

NAVY, SAGE, CHAR, CREAM = "#162C4A", "#729068", "#272727", "#FAF6F2"
# The Z Cut: eight bars, a diagonal cut through the middle five forms a hidden Z.
SYMBOL_D = ("M0 0h100v12H0z M0 22h70.5l-12 12H0z M85.5 22H100v12H73.5z M0 44h48.5l-12 12H0z "
            "M63.5 44H100v12H51.5z M0 66h26.5l-12 12H0z M41.5 66H100v12H29.5z M0 88h100v12H0z")

GRAD = ('<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="50" x2="100" y2="50">'
        f'<stop offset="0" stop-color="{NAVY}"/><stop offset="1" stop-color="{SAGE}"/></linearGradient>')


def logo(sym_fill, buy_fill, blinds_fill, grad=True):
    defs = f"<defs>{GRAD}</defs>" if grad else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 335 100" width="335" height="100" role="img" aria-label="Buy Zebra Blinds">'
            f"<title>Buy Zebra Blinds</title>{defs}"
            f'<path d="{SYMBOL_D}" fill="{sym_fill}"/>'
            f'<path d="{BUY_D}" fill="{buy_fill}" transform="translate({BUY_T})"/>'
            f'<path d="{BLINDS_D}" fill="{blinds_fill}" transform="translate({BLINDS_T})"/></svg>\n')


def symbol(fill="url(#g)", grad=True, extra=""):
    defs = f"<defs>{GRAD}</defs>" if grad else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100" role="img" aria-label="Buy Zebra Blinds">'
            f"<title>Buy Zebra Blinds</title>{defs}{extra}<path d=\"{SYMBOL_D}\" fill=\"{fill}\"/></svg>\n")


def stacked(sym_fill="url(#g)"):
    # Symbol centred above the two-line wordmark, as in the kit's stacked logo.
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 211 226" width="211" height="226" role="img" aria-label="Buy Zebra Blinds">'
            f"<title>Buy Zebra Blinds</title><defs>{GRAD}</defs>"
            f'<g transform="translate(55.45 0)"><path d="{SYMBOL_D}" fill="{sym_fill}"/></g>'
            f'<path d="{BUY_D}" fill="{NAVY}" transform="translate(-3.26,170)"/>'
            f'<path d="{BLINDS_D}" fill="{SAGE}" transform="translate(39.43,216)"/></svg>\n')


files = {
    BRAND / "logo.svg": logo("url(#g)", NAVY, SAGE),
    BRAND / "logo-charcoal.svg": logo(CHAR, CHAR, CHAR, grad=False),
    BRAND / "logo-white.svg": logo("#FFFFFF", "#FFFFFF", "#C9D8C2", grad=False),
    BRAND / "logo-stacked.svg": stacked(),
    BRAND / "logo-mark.svg": symbol(),
    SRC / "logo-mark.svg": symbol(),
    # Favicon: the gradient symbol; white in dark browser chrome, as the kit's reversed version.
    SRC / "favicon.svg": symbol(extra='<style>@media (prefers-color-scheme:dark){path{fill:#fff}}</style>'),
}
for p, s in files.items():
    p.write_text(s)

# ---------- Open Graph master (1200 x 630) ----------
font_b64 = base64.b64encode((SRC / "assets/fonts/manrope-latin.woff2").read_bytes()).decode()
bars = []
# Big Z Cut on the right, bleeding off the edge, sunlight slanting through the cuts.
scale = 6.2
ox, oy = 690, 0
og = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<title>Buy Zebra Blinds: zebra and window blinds, made for South Indian light</title>
<defs>
<style>@font-face{{font-family:"Manrope";src:url(data:font/woff2;base64,{font_b64}) format("woff2");font-weight:200 800}}
text{{font-family:Manrope,Arial,sans-serif}}</style>
<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="50" x2="100" y2="50"><stop offset="0" stop-color="{NAVY}"/><stop offset="1" stop-color="{SAGE}"/></linearGradient>
<linearGradient id="sun" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF6CF" stop-opacity=".95"/><stop offset="1" stop-color="#DDDD92" stop-opacity=".5"/></linearGradient>
<clipPath id="c"><rect x="640" y="0" width="560" height="630"/></clipPath>
</defs>
<rect width="1200" height="630" fill="{CREAM}"/>
<rect x="640" width="560" height="630" fill="#EDE5DA"/>
<g clip-path="url(#c)">
<g transform="translate({ox} {oy - 20}) scale({scale})"><path d="{SYMBOL_D}" fill="url(#g)"/></g>
<path d="M915 0h70L760 630h-70z" fill="url(#sun)" opacity=".55"/>
<path d="M1035 0h40L850 630h-40z" fill="url(#sun)" opacity=".45"/>
</g>
<g transform="translate(72 64) scale(0.78)">
<path d="{SYMBOL_D}" fill="url(#g)"/>
<path d="{BUY_D}" fill="{NAVY}" transform="translate({BUY_T})"/>
<path d="{BLINDS_D}" fill="{SAGE}" transform="translate({BLINDS_T})"/>
</g>
<text x="72" y="290" font-size="62" font-weight="600" fill="#151515" letter-spacing="-1.4">Blinds made for</text>
<text x="72" y="362" font-size="62" font-weight="600" fill="#151515" letter-spacing="-1.4">South Indian light</text>
<text x="72" y="430" font-size="26" font-weight="400" fill="#272727">Zebra, roller and smart blinds, made to measure</text>
<text x="72" y="466" font-size="26" font-weight="400" fill="#272727">by a Cochin blind-making family since 1980.</text>
<rect x="72" y="520" width="436" height="52" rx="26" fill="{NAVY}"/>
<text x="98" y="553" font-size="21" font-weight="600" fill="#FFFFFF">Five-year warranty · buyzebrablinds.in</text>
<circle cx="606" cy="88" r="20" fill="#CD4C3A"/>
</svg>
'''
(SRC / "og-default.svg").write_text(og)
(BRAND / "og-default.svg").write_text(og)

# ---------- Render PNGs with headless Chrome ----------
from playwright.sync_api import sync_playwright

def page_html(svg, w, h, bg="transparent", pad=0):
    return (f'<!doctype html><html><head><style>html,body{{margin:0;background:{bg}}}'
            f'div{{width:{w}px;height:{h}px;display:grid;place-items:center}}'
            f'div svg{{width:{w - 2 * pad}px;height:{h - 2 * pad}px}}</style></head>'
            f'<body><div>{svg}</div></body></html>')

renders = []
sym = symbol()
renders += [
    ("apple-touch-icon.png", page_html(sym, 180, 180, CREAM, 36), 180, 180, False),
    ("icon-192.png", page_html(sym, 192, 192, CREAM, 38), 192, 192, False),
    ("icon-512.png", page_html(sym, 512, 512, CREAM, 100), 512, 512, False),
    ("icon-maskable-512.png", page_html(sym, 512, 512, CREAM, 128), 512, 512, False),
    ("favicon-48.png", page_html(sym, 48, 48, "transparent", 3), 48, 48, True),
    ("favicon-32.png", page_html(sym, 32, 32, "transparent", 2), 32, 32, True),
]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    for name, html, w, h, transparent in renders:
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg.set_content(html)
        pg.screenshot(path=str(ICONS / name), omit_background=transparent)
        pg.close()
    # Square logo for Organization schema (white ground, stacked logo).
    pg = b.new_page(viewport={"width": 512, "height": 512})
    pg.set_content(page_html(stacked(), 512, 512, "#FFFFFF", 70))
    pg.screenshot(path=str(BRAND / "logo-square.png"))
    pg.close()
    # Open Graph image
    pg = b.new_page(viewport={"width": 1200, "height": 630})
    pg.goto((SRC / "og-default.svg").as_uri())
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(SRC / "og-default.png"))
    pg.close()
    b.close()

# Move the root icons into place and build favicon.ico (32 + 48)
for n in ["apple-touch-icon.png"]:
    (SRC / n).write_bytes((ICONS / n).read_bytes())
im48 = Image.open(ICONS / "favicon-48.png").convert("RGBA")
im48.save(SRC / "favicon.ico", sizes=[(32, 32), (48, 48)])
# OG image as an optimised JPEG too (smaller for some crawlers); PNG stays the og:image
Image.open(SRC / "og-default.png").convert("RGB").save(SRC / "og-default.jpg", quality=88, optimize=True)
for p in sorted(list(SRC.glob("*.png")) + list(SRC.glob("*.ico")) + list(SRC.glob("*.svg")) + list(BRAND.iterdir()) + list(ICONS.iterdir())):
    print(f"{p.relative_to(ROOT)}  {p.stat().st_size:,} B")
