"""Build the Buy Zebra Blinds homepage.

Reads src/index.html (the template), src/site.config.json and the Light Atlas data, renders the
repeated parts (navigation, collection, FAQ, map, illustrations, structured data) from one source
so visible text and structured data always match, then writes two builds:

  site/     production files for the GitHub repository (deployed by Cloudflare Pages)
  preview/  the same page for review in Claude, with relative paths and a small review helper

It also computes the SHA-256 hashes of every inline script and style for the Content Security
Policy, writes them into _headers and the page's meta CSP, fingerprints the JS file names and
refuses to finish if a dash character, an unresolved placeholder or invalid JSON-LD slips in.
Run: python3 tools/build.py
"""
import base64, csv, hashlib, html, json, math, pathlib, re, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
DATA = ROOT / "data"          # places.json (264 towns) and light-profiles.json (the Light Atlas figures)
CFG = json.load(open(SRC / "site.config.json"))
URL = CFG["url"].rstrip("/")
E = html.escape

# ----------------------------------------------------------------------------------------
# Content that appears both on the page and in structured data (one source, never two)
# ----------------------------------------------------------------------------------------
TITLE = "Zebra Blinds, Made to Measure Since 1980 | Buy Zebra Blinds"
DESCRIPTION = ("Keep the daylight, lose the 4 pm glare. Zebra, roller, blackout and smart blinds, "
               "made to measure by a Cochin family since 1980. Five-year warranty.")
OG_TITLE = "Keep the daylight. Lose the glare."
OG_DESCRIPTION = ("Zebra, roller, blackout and smart blinds, made to measure for South Indian light "
                  "by a Cochin blind-making family since 1980. Plan it yourself, or book a consultation.")
H1 = "Zebra blinds and window blinds, made for South Indian light"

COLLECTION = [
    ("zebra", "Zebra blinds", "/blinds/zebra-blinds/", "Two banded layers in one blind: daylight and view, or privacy, with one pull."),
    ("roller", "Roller blinds", "/blinds/roller-blinds/", "One clean panel of fabric, light-filtering to full blackout."),
    ("blackout", "Blackout blinds", "/blinds/blackout-blinds/", "For the afternoon nap and the 6 am sun."),
    ("sunscreen", "Sunscreen blinds", "/blinds/sunscreen-blinds/", "The view stays, the glare goes."),
    ("roman", "Roman blinds", "/blinds/roman-blinds/", "Soft folds of fabric, for a room that wants the look of a curtain."),
    ("venetian", "Venetian, wooden and PVC blinds", "/blinds/venetian-blinds/", "Slats you tilt, from aluminium for kitchens to real wood for studies, and PVC that shrugs off bathroom steam."),
    ("vertical", "Vertical blinds", "/blinds/vertical-blinds/", "For sliding doors and wide office glass."),
    ("honeycomb", "Honeycomb blinds", "/blinds/honeycomb-blinds/", "Cells of trapped air between the sun and your AC."),
    ("motor", "Motorised blinds", "/motorised-blinds/", "Any of the above, on a remote, an app or your voice."),
    ("outdoor", "Balcony blinds and shutters", "/outdoor/balcony-blinds/", "For sit-outs, terraces and villas."),
    ("curtain", "Curtains", "/curtains/", "Sheer, blackout and ripple-fold, in fabrics that don't hold the monsoon damp, on their own or over a blind."),
]

FAQS = [
    ("What does Buy Zebra Blinds make?",
     "Buy Zebra Blinds makes the full range of window blinds and smart motorised blinds in its own factory: zebra, roller, blackout, sunscreen, Roman, Venetian, wooden, PVC, vertical, honeycomb and bamboo blinds, balcony and outdoor blinds, shutters, and curtains. Every blind and curtain is made to measure for its window."),
    ("Are zebra blinds good for Indian homes?",
     "Zebra blinds suit most Indian living rooms and bedrooms because one blind gives you both daylight and privacy, which South Indian homes need at different hours. For a bedroom that must go fully dark, a blackout roller is the better choice; for a west window with a view you want to keep, a sunscreen blind."),
    ("How much do blinds cost in India?",
     "Market listings in India price zebra blinds from about ₹51 to ₹230 per sq ft for the fabric and basic mechanism, and fitted, branded systems cost more. Buy Zebra Blinds quotes per window, including GST, once we have the measurements, yours or our consultant's, because fabric, mechanism, size and motorisation change the price far more than the square footage does."),
    ("Which areas does Buy Zebra Blinds serve?",
     "Buy Zebra Blinds serves homes and buildings across Kerala, Tamil Nadu and Karnataka, in 264 cities and towns from Thiruvananthapuram to Kalaburagi. Enter your PIN code on our Where We Work page to see the page for your town. The rest of India follows in the next stage."),
    ("How long do made-to-measure blinds take?",
     "Your delivery date, or your fitting date if our team is fitting, is confirmed with your quote, once fabrics and mechanisms are chosen, because made-to-measure blinds are cut for your windows only after your measurements are approved and you order."),
    ("Do your motorised blinds work with Alexa and Google Home?",
     "Yes. Buy Zebra Blinds motorised blinds work with most leading motor brands and with Amazon Alexa and Google Home, so you can open, close and schedule them by voice, app or remote. Our specialist checks your Wi-Fi and the nearest power point from your photos, or at the window during a home visit."),
    ("What happens to motorised blinds in a power cut?",
     "A blind with a rechargeable battery motor keeps working through a power cut, because it doesn't draw on the mains while it runs. Mains-wired motors stop until power returns unless they are on your inverter. Every motor can still be operated by its remote or by hand."),
    ("Which blinds are best for the monsoon?",
     "For rooms that take monsoon damp, choose PVC blinds, aluminium Venetian blinds or moisture-resistant polyester fabrics, and avoid real wood and natural bamboo in bathrooms and sea-facing rooms. Blinds dry faster than heavy curtains and don't hold the smell of the rain for a week."),
    ("Can blinds keep a room cooler?",
     "Blinds keep a room cooler by stopping sunlight before it crosses the floor and warms it. They work best on west and east windows, where the low sun reaches several metres into a room. Honeycomb blinds trap a layer of air, and sunscreen fabrics cut the heat while keeping the view."),
    ("Do I need curtains as well as blinds?",
     "You don't need both, because a blind controls light, heat and privacy on its own. Many living rooms look better with both, though: a zebra or blackout blind does the light work, and a sheer or ripple-fold curtain adds softness and absorbs sound. Buy Zebra Blinds makes both, so they are planned to work together at one window."),
    ("Are your blinds safe for children?",
     "Yes. Buy Zebra Blinds offers cordless and motorised operation, so there is no hanging cord within a child's reach. Where a chain is used, it is fixed with a tensioner to the wall, which is the practice hospitals and schools ask of us too."),
]

MEGA = [
    ("Blinds", [("Zebra blinds", "/blinds/zebra-blinds/"), ("Roller blinds", "/blinds/roller-blinds/"), ("Blackout blinds", "/blinds/blackout-blinds/"),
                ("Sunscreen blinds", "/blinds/sunscreen-blinds/"), ("Roman blinds", "/blinds/roman-blinds/"), ("Venetian blinds", "/blinds/venetian-blinds/"),
                ("Wooden blinds", "/blinds/wooden-blinds/"), ("PVC blinds", "/blinds/pvc-blinds/"), ("Vertical blinds", "/blinds/vertical-blinds/"),
                ("Honeycomb blinds", "/blinds/honeycomb-blinds/"), ("Sheer blinds", "/blinds/sheer-blinds/"), ("Pleated blinds", "/blinds/pleated-blinds/")]),
    ("For special windows", [("Skylight blinds", "/blinds/skylight-blinds/"), ("Shaped windows", "/blinds/shaped-window-blinds/"), ("Integral blinds", "/blinds/integral-blinds/"),
                             ("Panel blinds", "/blinds/panel-blinds/"), ("Conservatory blinds", "/blinds/conservatory-blinds/"), ("Bamboo blinds", "/blinds/bamboo-blinds/"),
                             ("Tie-up blinds", "/blinds/tie-up-blinds/"), ("All blinds", "/blinds/")]),
    ("Smart, outdoor and curtains", [("Motorised blinds", "/motorised-blinds/"), ("Curtains", "/curtains/"), ("Motorised curtains", "/curtains/motorised-curtains/"),
                                     ("Balcony blinds", "/outdoor/balcony-blinds/"), ("Awnings", "/outdoor/awnings/"), ("Outdoor blinds", "/outdoor/"),
                                     ("Shutters", "/shutters/"), ("Plantation shutters", "/shutters/plantation-shutters/")]),
    ("By room", [("Living room", "/rooms/living-room-blinds/"), ("Bedroom", "/rooms/bedroom-blinds/"), ("Children's room", "/rooms/kids-room-blinds/"),
                 ("Kitchen", "/rooms/kitchen-blinds/"), ("Bathroom", "/rooms/bathroom-blinds/"), ("Home office", "/rooms/home-office-blinds/"), ("All rooms", "/rooms/")]),
]

FOOTER = [
    ("Blinds", [("Zebra blinds", "/blinds/zebra-blinds/"), ("Roller blinds", "/blinds/roller-blinds/"), ("Blackout blinds", "/blinds/blackout-blinds/"),
                ("Sunscreen blinds", "/blinds/sunscreen-blinds/"), ("Roman blinds", "/blinds/roman-blinds/"), ("Venetian blinds", "/blinds/venetian-blinds/"),
                ("Honeycomb blinds", "/blinds/honeycomb-blinds/"), ("Motorised blinds", "/motorised-blinds/"), ("Curtains", "/curtains/"),
                ("Shutters", "/shutters/"), ("All blinds", "/blinds/")]),
    ("Plan and order", [("Do it yourself", "/diy/"), ("How to measure", "/diy/measure/"), ("How to fit", "/diy/fit/"), ("Order samples", "/samples/"),
                        ("Book a consultation", "/design-consultation/"), ("How blinds are priced", "/pricing/"), ("Warranty and care", "/warranty/"),
                        ("Questions about ordering", "/faq/")]),
    ("Company", [("About us", "/about/")] + ([("Projects and reviews", "/projects/")] if CFG.get("projects") else []) + [("For business", "/commercial/"), ("Architects and designers", "/trade/"),
                 ("Projects abroad", "/export/"), ("Furnishing from abroad", "/from-abroad/"), ("The Light Atlas", "/light-atlas/"),
                 ("Zero shadow day", "/zero-shadow-day/"), ("The journal", "/blog/"), ("Contact", "/contact/")]),
]

LEGAL = [("Privacy", "/privacy/"), ("Terms", "/terms/"), ("Cookies", "/cookies/"), ("Accessibility", "/accessibility/")]

# ----------------------------------------------------------------------------------------
# Data: the 264 towns, their coordinates and Light Atlas figures
# ----------------------------------------------------------------------------------------
places = json.load(open(DATA / "places.json"))
profiles = json.load(open(DATA / "light-profiles.json"))
STATE = {"kerala": "Kerala", "tamil-nadu": "Tamil Nadu", "karnataka": "Karnataka"}
towns = []
for p in sorted(places, key=lambda x: x["name"]):
    pr = profiles[p["url"]]
    z = pr["zero_shadow"]
    st = p["url"].split("/")[1]
    towns.append([p["url"], p["name"], round(p["lat"], 4), round(p["lon"], 4),
                  pr["midday_sun_north_days"], f'{z[0]["date"]} {z[0]["time"]}', f'{z[1]["date"]} {z[1]["time"]}', st])
TEAM = CFG["team_cities"]
name_of = {t[0]: t[1] for t in towns}
KOCHI = profiles["/kerala/kochi/"]
TOWNS_N = len(towns)
NORTH_MIN = min(t[4] for t in towns)
NORTH_MAX = max(t[4] for t in towns)


def fmt_date(d):
    y, m, dd = d.split("-")
    return f"{int(dd)} {['January','February','March','April','May','June','July','August','September','October','November','December'][int(m)-1]} {y}"

# ----------------------------------------------------------------------------------------
# SVG: sprite (logo and icons)
# ----------------------------------------------------------------------------------------
parts = json.load(open(ROOT / "tools" / "logo-parts.json"))
(BUY_D, _, BUY_T), (BLINDS_D, _, BLINDS_T) = parts["paths"]
SYMBOL_D = ("M0 0h100v12H0z M0 22h70.5l-12 12H0z M85.5 22H100v12H73.5z M0 44h48.5l-12 12H0z "
            "M63.5 44H100v12H51.5z M0 66h26.5l-12 12H0z M41.5 66H100v12H29.5z M0 88h100v12H0z")

ICONS = {
    # 32 x 32, drawn with currentColor strokes (fill none unless noted)
    "zebra": '<rect x="6" y="4" width="20" height="3" rx="1"/><path d="M8 7v19h16V7"/><path d="M8 11h16M8 15h16M8 19h16M8 23h16" stroke-width="2.4" opacity=".55"/>',
    "roller": '<rect x="5" y="4" width="22" height="4" rx="2"/><path d="M8 8v16h16V8"/><path d="M7 24h18"/>',
    "blackout": '<rect x="5" y="4" width="22" height="4" rx="2"/><path d="M8 8h16v16H8z" fill="currentColor" stroke="none" opacity=".85"/><path d="M7 24h18"/>',
    "sunscreen": '<rect x="5" y="4" width="22" height="4" rx="2"/><path d="M8 8v16h16V8M7 24h18"/><path d="M11 11h.01M15 11h.01M19 11h.01M13 14h.01M17 14h.01M21 14h.01M11 17h.01M15 17h.01M19 17h.01M13 20h.01M17 20h.01M21 20h.01" stroke-width="1.6" stroke-linecap="round"/>',
    "roman": '<rect x="6" y="4" width="20" height="3" rx="1"/><path d="M8 7v6c0 1.5 16 1.5 16 0V7M8 13v5c0 1.5 16 1.5 16 0v-5M8 18v5c0 1.5 16 1.5 16 0v-5"/>',
    "venetian": '<rect x="5" y="4" width="22" height="3" rx="1"/><path d="M7 10l18-1.5M7 14l18-1.5M7 18l18-1.5M7 22l18-1.5M7 26l18-1.5"/><path d="M16 7v19" opacity=".45"/>',
    "vertical": '<path d="M5 5h22"/><path d="M8 7v20M12.5 7v20M17 7v20M21.5 7v20M26 7v20" stroke-width="2.2"/>',
    "honeycomb": '<rect x="5" y="4" width="22" height="3" rx="1"/><path d="M8 9l4-2 4 2 4-2 4 2v4l-4 2-4-2-4 2-4-2zM8 17l4-2 4 2 4-2 4 2v4l-4 2-4-2-4 2-4-2z"/>',
    "motor": '<rect x="5" y="4" width="22" height="4" rx="2"/><path d="M8 8v12h16V8"/><circle cx="23" cy="25" r="3"/><path d="M15 23c1.5-1.5 3-1.5 4.5 0M13 21c2.6-2.6 5.8-2.6 8.4 0" opacity=".55"/>',
    "outdoor": '<path d="M4 6h24"/><path d="M6 6v12h20V6" opacity=".55"/><path d="M4 18h24M7 18v9M12 18v9M17 18v9M22 18v9M4 27h24"/>',
    "curtain": '<path d="M4 5h24"/><path d="M7 5c0 8 1 14 4 21H6M25 5c0 8-1 14-4 21h5"/><path d="M11 5c0 7-.5 12 1 15M21 5c0 7 .5 12-1 15" opacity=".55"/>',
    "sun": '<circle cx="16" cy="16" r="5"/><path d="M16 3v3M16 26v3M3 16h3M26 16h3M6.8 6.8l2.1 2.1M23.1 23.1l2.1 2.1M6.8 25.2l2.1-2.1M23.1 8.9l2.1-2.1"/>',
    "family": '<path d="M5 27V14l11-8 11 8v13"/><path d="M12 27v-8h8v8"/>',
    "spec": '<path d="M4 20l16-16 8 8-16 16z"/><path d="M9 15l2 2M12 12l3 3M15 9l2 2M18 6l3 3"/>',
    "shield": '<path d="M16 3l11 4v8c0 7-5 12-11 14C10 27 5 22 5 15V7z"/><path d="M11 16l3.5 3.5L21 13"/>',
    "compass": '<circle cx="16" cy="16" r="12"/><path d="M20.5 11.5l-2.8 6.2-6.2 2.8 2.8-6.2z"/>',
    "swatch": '<rect x="4" y="9" width="10" height="18" rx="1.5"/><path d="M14 13l6-4 6 9-12 8M14 24l11-7"/>',
    "tape": '<circle cx="13" cy="15" r="9"/><circle cx="13" cy="15" r="3"/><path d="M13 24h15v-5"/>',
    "check": '<circle cx="14" cy="14" r="9"/><path d="M21 21l7 7"/><path d="M10 14l3 3 5-6"/>',
    "drill": '<path d="M4 12h15l3 3v3H4z"/><path d="M22 15h7M9 18l-2 9h6l1-9"/>',
    "arrow": '<path d="M5 16h21M18 8l8 8-8 8"/>',
    "pin": '<path d="M16 29s9-8.4 9-15a9 9 0 0 0-18 0c0 6.6 9 15 9 15z"/><circle cx="16" cy="14" r="3.2"/>',
    "globe": '<circle cx="16" cy="16" r="12"/><path d="M4 16h24M16 4c4 4 4 20 0 24M16 4c-4 4-4 20 0 24"/>',
    "phone": '<path d="M8 4h5l2 6-3 2c1.5 3.5 4 6 7.5 7.5l2-3 6 2v5c0 1.2-1 2.5-2.5 2.5C13 26 6 19 5.5 6.5 5.5 5 6.8 4 8 4z"/>',
    "wa": '<path d="M16 4a12 12 0 0 0-10.4 18L4 28l6.2-1.6A12 12 0 1 0 16 4z"/><path d="M11.5 10.5c.5-1 1.6-1 2 0l1 2.4c.2.5 0 1-.4 1.4l-.8.8a8 8 0 0 0 3.6 3.6l.8-.8c.4-.4.9-.6 1.4-.4l2.4 1c1 .4 1 1.5 0 2-1.2.8-2.8 1-4.3.3a13 13 0 0 1-6-6c-.7-1.5-.5-3.1.3-4.3z"/>',
    "menu": '<path d="M5 9h22M5 16h22M5 23h22"/>',
    "close": '<path d="M8 8l16 16M24 8L8 24"/>',
    "chev": '<path d="M9 12l7 7 7-7"/>',
    "locate": '<circle cx="16" cy="16" r="7"/><path d="M16 3v6M16 23v6M3 16h6M23 16h6"/><circle cx="16" cy="16" r="2" fill="currentColor" stroke="none"/>',
    "search": '<circle cx="14" cy="14" r="8"/><path d="M20 20l7 7"/>',
    "voice": '<rect x="12" y="4" width="8" height="15" rx="4"/><path d="M7 15a9 9 0 0 0 18 0M16 24v4"/>',
    "battery": '<rect x="4" y="10" width="22" height="12" rx="2.5"/><path d="M28 14v4"/><path d="M8 14h8v4H8z" fill="currentColor" stroke="none"/>',
    "remote": '<rect x="10" y="3" width="12" height="26" rx="4"/><circle cx="16" cy="10" r="2.5"/><path d="M13.5 17h5M13.5 21h5"/>',
}


def sprite():
    sym = [f'<symbol id="i-{k}" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{v}</symbol>'
           for k, v in ICONS.items()]
    logo = (f'<symbol id="logo" viewBox="0 0 335 100"><path class="lg-s" d="{SYMBOL_D}"/>'
            f'<path class="lg-a" d="{BUY_D}" transform="translate({BUY_T})"/>'
            f'<path class="lg-b" d="{BLINDS_D}" transform="translate({BLINDS_T})"/></symbol>')
    mark = f'<symbol id="mark" viewBox="0 0 100 100"><path class="lg-s" d="{SYMBOL_D}"/></symbol>'
    grad = ('<linearGradient id="bzbg" gradientUnits="userSpaceOnUse" x1="0" y1="50" x2="100" y2="50">'
            '<stop offset="0" stop-color="#162C4A"/><stop offset="1" stop-color="#729068"/></linearGradient>')
    return (f'<svg class="sprite" aria-hidden="true" focusable="false" width="0" height="0"><defs>{grad}</defs>'
            + logo + mark + "".join(sym) + "</svg>")


def ic(name, cls="ic"):
    return f'<svg class="{cls}" aria-hidden="true" focusable="false"><use href="#i-{name}"/></svg>'

# ----------------------------------------------------------------------------------------
# SVG: hero illustration (a South Indian living room at about 4:30 pm)
# ----------------------------------------------------------------------------------------

def bands(x0, x1, top, bottom, period, solid, extra_top=0):
    s, h = [], []
    y = top - extra_top
    while y < bottom:
        s.append((y, min(y + solid, bottom)))
        if y + solid < bottom:
            h.append((y + solid, min(y + period, bottom)))
        y += period
    return s, h


def rects(spans, x0, x1, cls):
    return "".join(f'<rect class="{cls}" x="{x0}" y="{a:.1f}" width="{x1 - x0}" height="{b - a:.1f}"/>' for a, b in spans)


def view(gid, x0, y0, x1, y1, scale=1.0):
    """The world outside the window: evening sky, a low sun, hills, a coconut palm and the flat opposite."""
    w, h = x1 - x0, y1 - y0
    X = lambda f: x0 + f * w
    Y = lambda f: y0 + f * h
    fronds = []
    cx, cy = X(.26), Y(.38)
    for ang, ln, col in [(-160, .36, "#5F7D55"), (-130, .40, "#6E8C64"), (-100, .30, "#5F7D55"), (-60, .38, "#729068"),
                         (-25, .40, "#5F7D55"), (10, .34, "#6E8C64"), (160, .28, "#4F6A47"), (35, .26, "#4F6A47")]:
        a = math.radians(ang)
        ex, ey = cx + math.cos(a) * ln * w, cy + math.sin(a) * ln * w * .62 + ln * w * .18
        mx, my = (cx + ex) / 2 + math.sin(a) * 10 * scale, (cy + ey) / 2 - abs(math.cos(a)) * 14 * scale
        fronds.append(f'<path d="M{cx:.1f} {cy:.1f}Q{mx:.1f} {my - 8 * scale:.1f} {ex:.1f} {ey:.1f}Q{mx:.1f} {my + 4 * scale:.1f} {cx:.1f} {cy:.1f}z" fill="{col}"/>')
    bwin = "".join(f'<rect x="{X(.70) + c * w * .085:.1f}" y="{Y(.36) + r * h * .1:.1f}" width="{w * .05:.1f}" height="{h * .055:.1f}" fill="#A7B8C3"/>'
                   for r in range(6) for c in range(3))
    return (f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="url(#{gid}sky)"/>'
            f'<circle cx="{X(.18):.1f}" cy="{Y(.30):.1f}" r="{w * .30:.1f}" fill="url(#{gid}sun)"/>'
            f'<circle cx="{X(.18):.1f}" cy="{Y(.30):.1f}" r="{w * .055:.1f}" fill="#FFF8E1"/>'
            f'<path d="M{x0} {Y(.78):.1f}C{X(.2):.1f} {Y(.70):.1f} {X(.38):.1f} {Y(.74):.1f} {X(.55):.1f} {Y(.69):.1f}S{X(.85):.1f} {Y(.66):.1f} {x1} {Y(.70):.1f}V{y1}H{x0}z" fill="#AEC2CC"/>'
            f'<rect x="{X(.66):.1f}" y="{Y(.30):.1f}" width="{w * .34:.1f}" height="{h * .72:.1f}" fill="#CBD5DA"/>'
            f'<rect x="{X(.66):.1f}" y="{Y(.30):.1f}" width="{w * .34:.1f}" height="{h * .03:.1f}" fill="#B8C5CC"/>'
            + bwin +
            f'<path d="M{X(.30):.1f} {y1}C{X(.30):.1f} {Y(.75):.1f} {X(.29):.1f} {Y(.55):.1f} {cx:.1f} {cy:.1f}" stroke="#6A6455" stroke-width="{7 * scale:.1f}" fill="none" stroke-linecap="round"/>'
            + "".join(fronds) +
            f'<ellipse cx="{X(.12):.1f}" cy="{Y(.96):.1f}" rx="{w * .22:.1f}" ry="{h * .08:.1f}" fill="#7E9A74"/>'
            f'<ellipse cx="{X(.52):.1f}" cy="{Y(.98):.1f}" rx="{w * .24:.1f}" ry="{h * .07:.1f}" fill="#8BA781"/>')


def defs(gid):
    return (f'<linearGradient id="{gid}sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8FAFC4"/><stop offset=".55" stop-color="#D9DCCB"/><stop offset="1" stop-color="#F4E4C4"/></linearGradient>'
            f'<radialGradient id="{gid}sun"><stop offset="0" stop-color="#FFF0C2" stop-opacity="1"/><stop offset=".45" stop-color="#FFE3A0" stop-opacity=".55"/><stop offset="1" stop-color="#FFE3A0" stop-opacity="0"/></radialGradient>'
            f'<linearGradient id="{gid}cass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#26406A"/><stop offset="1" stop-color="#132641"/></linearGradient>')


def hero_svg():
    W, H = 600, 680
    gx0, gx1, gy0, gy1 = 80, 348, 74, 430       # glass
    fx0, fx1 = 82, 346                           # fabric
    ftop, fbot = 92, 344                         # fabric drop
    P, S = 30, 18
    solid, sheer = bands(fx0, fx1, ftop, fbot, P, S)
    bsolid, bsheer = bands(fx0, fx1, ftop, fbot, P, S, extra_top=P)

    cxw = (gx0 + gx1) / 2

    def floor_y(wy):
        """Where light through window height wy lands on the floor: bands higher up land nearer the viewer,
        and perspective stretches them as they come forward."""
        return 528 + 150 * ((430 - wy) / 338) ** 1.25

    def edge(Y):
        """Left and right x of the sun patch at floor height Y: it widens and drifts right as it comes forward."""
        k = 1 + (Y - 520) / 520 * .9
        sh = (Y - 520) * .6
        return cxw + (gx0 - cxw) * k + sh, cxw + (gx1 - cxw) * k + sh

    def stripe(y_top, y_bot, cls):
        Yt, Yb = floor_y(y_bot), floor_y(y_top)   # the lower edge of a band lands nearer the wall
        (a0, a1), (b0, b1) = edge(Yt), edge(Yb)
        return f'<path class="{cls}" d="M{a0:.1f} {Yt:.1f}H{a1:.1f}L{b1:.1f} {Yb:.1f}H{b0:.1f}z"/>'

    far0, far1 = edge(floor_y(ftop))
    shaft = (f'<path class="sh" d="M{gx0} 446H{gx1}L{far1:.1f} {floor_y(ftop):.1f}H{far0:.1f}z" fill="url(#hshaft)"/>')
    light = shaft + "".join(stripe(a, b, "lt") for a, b in sheer) + stripe(352, gy1, "lt0")
    tiles = "".join(f'<path d="M{x} 520L{x + (x - 300) * .38:.1f} 680"/>' for x in range(-150, 760, 75))
    tiles += "".join(f'<path d="M0 {y}H600"/>' for y in (546, 582, 628))
    leaves = []
    for (x, y, r, l, w, c) in [(58, 560, -32, 120, 30, "#5F7D55"), (70, 552, -8, 132, 30, "#729068"), (84, 560, 18, 118, 28, "#5F7D55"),
                               (50, 572, -58, 100, 26, "#86A27B"), (96, 572, 44, 104, 26, "#86A27B"), (64, 566, -20, 150, 22, "#4F6A47"),
                               (90, 566, 6, 146, 22, "#6E8C64")]:
        leaves.append(f'<g transform="translate({x} {y}) rotate({r})"><path d="M0 0C{w} {-l * .3:.0f} {w * .6:.0f} {-l * .8:.0f} 0 {-l}C{-w * .6:.0f} {-l * .8:.0f} {-w} {-l * .3:.0f} 0 0z" fill="{c}"/>'
                      f'<path d="M0 -4V{-l + 10}" stroke="#3F5838" stroke-width="1.2" opacity=".55"/></g>')
    return f'''<svg class="scene" viewBox="0 0 {W} {H}" role="img" aria-labelledby="scene-t">
<title id="scene-t">Illustration: a living room in the late afternoon. A zebra blind is partly lowered over a west window, and its sheer bands let soft stripes of sunlight fall across the floor.</title>
<defs>{defs("h")}
<linearGradient id="hwall" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F7F0E6"/><stop offset="1" stop-color="#ECE1D2"/></linearGradient>
<linearGradient id="hfloor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#E2D5C3"/><stop offset="1" stop-color="#D6C6B1"/></linearGradient>
<radialGradient id="hglow" cx=".34" cy=".1" r=".7"><stop offset="0" stop-color="#FFF4D8" stop-opacity=".85"/><stop offset="1" stop-color="#FFF4D8" stop-opacity="0"/></radialGradient>
<linearGradient id="hshaft" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF1CC" stop-opacity="0"/><stop offset=".45" stop-color="#FFEFC6" stop-opacity=".32"/><stop offset="1" stop-color="#FFE7AE" stop-opacity=".5"/></linearGradient>
<linearGradient id="hsteel" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#9AA2AA"/><stop offset=".45" stop-color="#E6E9EC"/><stop offset="1" stop-color="#8C949C"/></linearGradient>
<clipPath id="hglass"><rect x="{gx0}" y="{gy0}" width="{gx1 - gx0}" height="{gy1 - gy0}"/></clipPath>
<clipPath id="hfab"><rect x="{fx0}" y="{ftop}" width="{fx1 - fx0}" height="{fbot - ftop}"/></clipPath>
<clipPath id="hroom"><rect x="0" y="0" width="{W}" height="{H}"/></clipPath>
</defs>
<g clip-path="url(#hroom)">
<rect width="{W}" height="520" fill="url(#hwall)"/>
<rect y="520" width="{W}" height="160" fill="url(#hfloor)"/>
<g stroke="#000" stroke-opacity=".045" stroke-width="1.2">{tiles}</g>
<rect y="512" width="{W}" height="9" fill="#E7DCCC"/>
<rect y="520" width="{W}" height="160" fill="url(#hglow)"/>
<g class="frame-art"><rect x="452" y="128" width="112" height="146" fill="#000" opacity=".06" transform="translate(6 7)"/>
<rect x="452" y="128" width="112" height="146" fill="#FBF8F2"/><rect x="464" y="140" width="88" height="122" fill="#EADFD0"/>
<path d="M478 262V214a30 30 0 0 1 60 0v48z" fill="#CD4C3A"/><circle cx="522" cy="176" r="15" fill="#729068"/><rect x="464" y="236" width="88" height="26" fill="#7EA1BB" opacity=".9"/></g>
<rect x="64" y="58" width="300" height="388" fill="#FDFAF4"/>
<rect x="72" y="66" width="284" height="372" fill="#EFE6D8"/>
<g clip-path="url(#hglass)">{view("h", gx0, gy0, gx1, gy1)}
<rect x="212" y="{gy0}" width="5" height="{gy1 - gy0}" fill="#FDFAF4"/></g>
<g clip-path="url(#hfab)"><g class="zb-back">{rects(bsolid, fx0, fx1, "fb-s")}{rects(bsheer, fx0, fx1, "fb-h")}</g>
{rects(solid, fx0, fx1, "ff-s")}{rects(sheer, fx0, fx1, "ff-h")}</g>
<rect x="74" y="66" width="280" height="26" rx="4" fill="url(#hcass)"/><rect x="78" y="69" width="272" height="2" rx="1" fill="#fff" opacity=".2"/>
<rect x="{fx0}" y="{fbot}" width="{fx1 - fx0}" height="8" rx="2" fill="#1B304F"/>
<path d="M340 92V392" stroke="#C9BFAF" stroke-width="2.4" stroke-dasharray="1.5 3" stroke-linecap="round"/>
<rect x="52" y="446" width="324" height="12" rx="2" fill="#F8F3EA"/><rect x="58" y="458" width="312" height="6" fill="#000" opacity=".06"/>
<g class="light" clip-path="url(#hroom)">{light}</g>
<ellipse cx="300" cy="634" rx="46" ry="6" fill="#000" opacity=".08"/>
<ellipse cx="262" cy="567" rx="48" ry="10" fill="#D8CAB6"/><ellipse cx="262" cy="563" rx="48" ry="10" fill="#EEE5D8"/>
<rect x="258" y="570" width="8" height="58" fill="#3E4A5C"/><ellipse cx="262" cy="628" rx="24" ry="5" fill="#3E4A5C"/>
<path d="M245 553h34l-5 11h-24z" fill="url(#hsteel)"/><path d="M252 530h20l-2.5 24h-15z" fill="url(#hsteel)"/><ellipse cx="262" cy="530" rx="10" ry="2.2" fill="#C8CDD2"/>
<g class="steam" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" opacity=".8"><path d="M258 522c-4-6 4-9 0-15"/><path d="M266 520c-4-6 4-9 0-15"/></g>
<path d="M300 604H640V624H270z" fill="#000" opacity=".08"/>
<rect x="372" y="402" width="270" height="124" rx="26" fill="#729068"/><rect x="372" y="470" width="270" height="56" fill="#66845D"/>
<rect x="356" y="500" width="290" height="72" rx="16" fill="#7E9C75"/><rect x="356" y="540" width="290" height="46" rx="10" fill="#627F59"/>
<rect x="334" y="452" width="58" height="142" rx="24" fill="#6C8A63"/><rect x="337" y="452" width="52" height="12" rx="6" fill="#8BA781"/>
<rect x="350" y="590" width="8" height="18" fill="#3A3328"/>
<g transform="rotate(-10 453 467)"><rect x="410" y="430" width="86" height="74" rx="18" fill="#CD4C3A"/><rect x="410" y="470" width="86" height="34" rx="14" fill="#B6402F"/></g>
<g transform="rotate(6 533 471)"><rect x="490" y="436" width="86" height="70" rx="18" fill="#DDDD92"/><rect x="490" y="474" width="86" height="32" rx="14" fill="#C8C87C"/></g>
<ellipse cx="86" cy="668" rx="52" ry="7" fill="#000" opacity=".09"/>
{"".join(leaves)}
<path d="M16 586h88l-9 84H25z" fill="#F2EADF"/><path d="M60 586h44l-9 84H60z" fill="#E0D4C3"/><rect x="12" y="580" width="96" height="10" rx="3" fill="#F7F1E7"/>
</g></svg>'''

# ----------------------------------------------------------------------------------------
# SVG: the zebra blind explainer (interactive: the back layer slides)
# ----------------------------------------------------------------------------------------

def zebra_svg():
    W, H = 520, 600
    gx0, gx1, gy0, gy1 = 46, 474, 46, 574
    fx0, fx1 = 50, 470
    ftop, fbot = 78, 556
    P, S = 40, 24
    solid, sheer = bands(fx0, fx1, ftop, fbot, P, S)
    bsolid, bsheer = bands(fx0, fx1, ftop, fbot, P, S, extra_top=P)
    return f'''<svg class="zb-svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="zb-t">
<title id="zb-t">A zebra blind seen from inside. Two layers of fabric, each banded in sheer and solid stripes, slide past each other to let in daylight or close for privacy.</title>
<defs>{defs("z")}<clipPath id="zglass"><rect x="{gx0}" y="{gy0}" width="{gx1 - gx0}" height="{gy1 - gy0}"/></clipPath>
<clipPath id="zfab"><rect x="{fx0}" y="{ftop}" width="{fx1 - fx0}" height="{fbot - ftop}"/></clipPath></defs>
<rect width="{W}" height="{H}" rx="8" fill="#EFE6D8"/>
<rect x="30" y="30" width="{W - 60}" height="{H - 46}" fill="#FDFAF4"/>
<g clip-path="url(#zglass)">{view("z", gx0, gy0, gx1, gy1, 1.4)}</g>
<g clip-path="url(#zfab)"><g class="zb-back" id="zb-back">{rects(bsolid, fx0, fx1, "fb-s")}{rects(bsheer, fx0, fx1, "fb-h")}</g>
{rects(solid, fx0, fx1, "ff-s")}{rects(sheer, fx0, fx1, "ff-h")}</g>
<rect x="38" y="44" width="{W - 76}" height="34" rx="5" fill="url(#zcass)"/><rect x="44" y="48" width="{W - 88}" height="2.5" rx="1" fill="#fff" opacity=".2"/>
<rect x="{fx0}" y="{fbot}" width="{fx1 - fx0}" height="10" rx="3" fill="#1B304F"/>
<path d="M456 78V560" stroke="#C9BFAF" stroke-width="3" stroke-dasharray="2 4" stroke-linecap="round"/>
</svg>'''

# ----------------------------------------------------------------------------------------
# SVG: compass for the light chooser
# ----------------------------------------------------------------------------------------

def compass_svg():
    ticks = []
    for d in range(0, 360, 15):
        a = math.radians(d - 90)
        r1 = 118 if d % 90 else 108
        ticks.append(f'<path d="M{130 + math.cos(a) * r1:.1f} {130 + math.sin(a) * r1:.1f}L{130 + math.cos(a) * 124:.1f} {130 + math.sin(a) * 124:.1f}"/>')
    lab = "".join(f'<text x="{x}" y="{y}" class="cp-l">{t}</text>' for t, x, y in [("N", 130, 34), ("E", 228, 135), ("S", 130, 236), ("W", 32, 135)])
    return f'''<svg class="cp" viewBox="0 0 260 260" aria-hidden="true" focusable="false">
<circle cx="130" cy="130" r="124" class="cp-ring"/><g class="cp-t">{"".join(ticks)}</g>{lab}
<path d="M205 118A76 76 0 1 1 55 118" class="cp-path"/>
<circle cx="72" cy="179" r="10" class="cp-sun"/>
<g class="cp-needle"><path d="M130 56l10 74h-20z" class="cp-n1"/><path d="M130 204l10-74h-20z" class="cp-n2"/><circle cx="130" cy="130" r="9" class="cp-hub"/></g>
</svg>'''

# ----------------------------------------------------------------------------------------
# SVG: dot map of the 264 towns (real coordinates; no invented geography)
# ----------------------------------------------------------------------------------------

def map_svg():
    lats = [t[2] for t in towns]; lons = [t[3] for t in towns]
    lat_max, lat_min = max(lats) + .35, min(lats) - .35
    lon_min, lon_max = min(lons) - .9, max(lons) + 1.5   # room for the labels east of Chennai
    k = math.cos(math.radians((lat_max + lat_min) / 2))
    S = 56.0
    W = (lon_max - lon_min) * k * S
    H = (lat_max - lat_min) * S
    px = lambda lon: (lon - lon_min) * k * S
    py = lambda lat: (lat_max - lat) * S
    dots = []
    for t in towns:
        if t[0] in TEAM:
            continue
        dots.append(f'<circle cx="{px(t[3]):.1f}" cy="{py(t[2]):.1f}" r="2.7"/>')
    team = []
    LEFT = {"/kerala/kochi/", "/kerala/kozhikode/", "/kerala/thiruvananthapuram/", "/karnataka/mysuru/"}
    for u in TEAM:
        t = next(x for x in towns if x[0] == u)
        x, y = px(t[3]), py(t[2])
        anchor, dx = ("end", -11) if u in LEFT else ("start", 11)
        team.append(f'<circle class="mp-team" cx="{x:.1f}" cy="{y:.1f}" r="5.5"/><text class="mp-lab" x="{x + dx:.1f}" y="{y + 4.5:.1f}" text-anchor="{anchor}">{E(t[1])}</text>')
    slabs = []
    for key, (la, lo) in {"karnataka": (15.55, 76.05), "kerala": (10.55, 75.05), "tamil-nadu": (10.55, 78.95)}.items():
        slabs.append(f'<text class="mp-st" x="{px(lo):.0f}" y="{py(la):.0f}" text-anchor="middle">{STATE[key]}</text>')
    return (f'<svg class="mp" viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-labelledby="mp-t" data-latmax="{lat_max:.4f}" data-lonmin="{lon_min:.4f}" data-k="{k:.6f}" data-s="{S}">'
            f'<title id="mp-t">Map of the {TOWNS_N} cities and towns Buy Zebra Blinds serves in Kerala, Tamil Nadu and Karnataka, each drawn as a dot at its real position. The nine cities with our own teams are labelled.</title>'
            + "".join(slabs) + f'<g class="mp-d">{"".join(dots)}</g>' + "".join(team)
            + '<g class="mp-you" hidden><circle class="mp-pulse" r="14"/><circle class="mp-dot" r="6.5"/></g></svg>')

# ----------------------------------------------------------------------------------------
# HTML fragments
# ----------------------------------------------------------------------------------------

def collection_html():
    out = []
    for i, (icon, name, url, desc) in enumerate(COLLECTION, 1):
        out.append(f'<li><a class="co-i" href="{url}"><span class="co-n">{i:02d}</span>{ic(icon, "co-ic")}'
                   f'<span class="co-t"><b>{E(name)}</b><span>{E(desc)}</span></span>{ic("arrow", "co-ar")}</a></li>')
    return "\n".join(out)


def faq_html():
    out = []
    for i, (q, a) in enumerate(FAQS):
        out.append(f'<details class="fq"{" open" if i == 0 else ""}><summary><h3>{E(q)}</h3>{ic("chev", "fq-ic")}</summary><div class="fq-a"><p>{E(a)}</p></div></details>')
    return "\n".join(out)


def mega_html():
    cols = []
    for head, links in MEGA:
        lis = "".join(f'<li><a href="{u}">{E(t)}</a></li>' for t, u in links)
        cols.append(f'<div class="mg-c"><p class="mg-h">{E(head)}</p><ul>{lis}</ul></div>')
    return "".join(cols)


def footer_html():
    cols = []
    for head, links in FOOTER:
        lis = "".join(f'<li><a href="{u}">{E(t)}</a></li>' for t, u in links)
        cols.append(f'<div class="ft-c"><p class="ft-h">{E(head)}</p><ul>{lis}</ul></div>')
    where = ('<li><a href="/kerala/">Kerala</a></li><li><a href="/tamil-nadu/">Tamil Nadu</a></li><li><a href="/karnataka/">Karnataka</a></li>'
             + "".join(f'<li><a href="{u}">{E(name_of[u])}</a></li>' for u in TEAM)
             + f'<li><a href="/where-we-work/">All {TOWNS_N} towns</a></li>')
    cols.append(f'<div class="ft-c"><p class="ft-h">Where we work</p><ul class="ft-2">{where}</ul></div>')
    return "".join(cols)


def lang_html():
    return "".join(
        f'<li><a class="lp-lang" href="{l["path"]}" hreflang="{l["hreflang"]}" lang="{l["code"]}"'
        f'{" aria-current=\"true\"" if l["code"] == "en" else ""}><b>{E(l["native"])}</b>'
        f'{"" if l["code"] == "en" else "<span>" + E(l["label"]) + "</span>"}</a></li>' for l in CFG["languages"])


def team_links():
    """'A, B and C to D, E, ... and I', as written in home.md (Kerala's three first)."""
    names = [f'<a href="{u}">{E(name_of[u])}</a>' for u in TEAM]
    kl = [n for u, n in zip(TEAM, names) if u.startswith("/kerala/")]
    rest = [n for u, n in zip(TEAM, names) if not u.startswith("/kerala/")]
    join = lambda xs: ", ".join(xs[:-1]) + " and " + xs[-1] if len(xs) > 1 else xs[0]
    return join(kl) + " to " + join(rest)


def zsd_tiles():
    out = []
    for u in ("/kerala/kochi/", "/karnataka/bengaluru/", "/tamil-nadu/chennai/"):
        z = profiles[u]["zero_shadow"][0]
        out.append(f'<li><span class="c">{E(name_of[u])}</span><span class="d">{fmt_date(z["date"])}</span><span class="t">at {z["time"]}</span></li>')
    return "\n".join(out)


def team_chips():
    return "".join(f'<li><button type="button" class="lp-chip" data-u="{u}">{E(name_of[u])}</button></li>' for u in TEAM)

# ----------------------------------------------------------------------------------------
# Head: hreflang, Open Graph, structured data
# ----------------------------------------------------------------------------------------

def hreflang():
    tags = [f'<link rel="alternate" hreflang="{l["hreflang"]}" href="{URL}{l["path"]}">' for l in CFG["languages"]]
    tags.append(f'<link rel="alternate" hreflang="x-default" href="{URL}/">')
    return "\n".join(tags)


def og():
    img = f"{URL}/og-default.jpg"
    alts = "".join(f'\n<meta property="og:locale:alternate" content="{l["hreflang"].replace("-", "_")}">' for l in CFG["languages"] if l["code"] != "en")
    return f'''<meta property="og:type" content="website">
<meta property="og:site_name" content="{CFG["name"]}">
<meta property="og:title" content="{E(OG_TITLE)}">
<meta property="og:description" content="{E(OG_DESCRIPTION)}">
<meta property="og:url" content="{URL}/">
<meta property="og:image" content="{img}">
<meta property="og:image:secure_url" content="{img}">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Buy Zebra Blinds: blinds made for South Indian light. Zebra, roller and smart blinds, made to measure by a Cochin family since 1980.">
<meta property="og:locale" content="en_IN">{alts}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{E(OG_TITLE)}">
<meta name="twitter:description" content="{E(OG_DESCRIPTION)}">
<meta name="twitter:image" content="{img}">
<meta name="twitter:image:alt" content="Buy Zebra Blinds: blinds made for South Indian light.">'''


def jsonld():
    org = f"{URL}/#organization"
    web = f"{URL}/#website"
    page = f"{URL}/#webpage"
    areas = [{"@type": "State", "name": s, "containedInPlace": {"@type": "Country", "name": "India"}} for s in ("Kerala", "Tamil Nadu", "Karnataka")]
    areas += [{"@type": "City", "name": name_of[u], "url": f"{URL}{u}"} for u in TEAM]
    contact = {"@type": "ContactPoint", "contactType": "customer service", "email": CFG["email"], "areaServed": "IN", "availableLanguage": ["English"]}
    if CFG["phone_e164"]:
        contact["telephone"] = CFG["phone_e164"]
    graph = [
        {"@type": "Organization", "@id": org, "name": CFG["name"], "alternateName": ["buyzebrablinds.in", "Buy Zebra Blinds India"],
         "url": f"{URL}/", "email": CFG["email"],
         "logo": {"@type": "ImageObject", "@id": f"{URL}/#logo", "url": f"{URL}/assets/brand/logo-square.png", "contentUrl": f"{URL}/assets/brand/logo-square.png",
                  "width": 512, "height": 512, "caption": CFG["name"]},
         "image": {"@id": f"{URL}/#logo"},
         "description": ("Buy Zebra Blinds is a family-owned blind maker from Cochin, run by the second generation of a family that has made blinds since 1980. "
                         "It makes zebra, roller, blackout, sunscreen, Roman, Venetian, wooden, PVC, honeycomb and motorised blinds, shutters and curtains, "
                         "reads the light at each window before suggesting a blind, and lets customers plan and fit themselves with a specialist checking every measurement."),
         "slogan": CFG["brand_line"],
         "address": {"@type": "PostalAddress", "addressLocality": CFG["hq_locality"], "addressRegion": CFG["hq_region"], "addressCountry": "IN"},
         "areaServed": areas,
         "contactPoint": [contact],
         "brand": {"@type": "Brand", "name": CFG["name"], "logo": {"@id": f"{URL}/#logo"}, "slogan": CFG["brand_line"]},
         "knowsAbout": ["Zebra blinds", "Roller blinds", "Blackout blinds", "Sunscreen blinds", "Roman blinds", "Venetian blinds", "Honeycomb blinds",
                        "Motorised blinds", "Curtains", "Window shutters", "Made-to-measure window coverings", "Sun path and daylight in South Indian homes",
                        "Zero shadow day"],
         "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Blinds, curtains and shutters, made to measure",
                             "itemListElement": [{"@type": "OfferCatalog", "name": n, "url": f"{URL}{u}"} for _, n, u, _ in COLLECTION]}},
        {"@type": "WebSite", "@id": web, "url": f"{URL}/", "name": CFG["name"], "alternateName": "buyzebrablinds.in", "publisher": {"@id": org},
         "inLanguage": "en-IN",
         "potentialAction": {"@type": "SearchAction", "target": {"@type": "EntryPoint", "urlTemplate": f"{URL}/where-we-work/?q={{search_term_string}}"},
                             "query-input": "required name=search_term_string"}},
        {"@type": "WebPage", "@id": page, "url": f"{URL}/", "name": TITLE, "headline": H1, "description": DESCRIPTION,
         "isPartOf": {"@id": web}, "about": {"@id": org}, "publisher": {"@id": org}, "inLanguage": "en-IN",
         "primaryImageOfPage": {"@id": f"{URL}/#ogimage"}, "breadcrumb": {"@id": f"{URL}/#breadcrumb"},
         "datePublished": CFG["published"], "dateModified": CFG["modified"],
         "speakable": {"@type": "SpeakableSpecification", "cssSelector": ["#hero-summary", "#faq .fq-a"]},
         "mainEntity": {"@id": f"{URL}/#collection"},
         "significantLink": [f"{URL}/diy/", f"{URL}/design-consultation/", f"{URL}/blinds/zebra-blinds/", f"{URL}/light-atlas/", f"{URL}/where-we-work/"]},
        {"@type": "ImageObject", "@id": f"{URL}/#ogimage", "url": f"{URL}/og-default.jpg", "contentUrl": f"{URL}/og-default.jpg", "width": 1200, "height": 630,
         "caption": "Buy Zebra Blinds: blinds made for South Indian light"},
        {"@type": "BreadcrumbList", "@id": f"{URL}/#breadcrumb", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": f"{URL}/"}]},
        {"@type": "ItemList", "@id": f"{URL}/#collection", "name": "Every kind of blind, from one maker", "numberOfItems": len(COLLECTION),
         "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "url": f"{URL}{u}", "description": d} for i, (_, n, u, d) in enumerate(COLLECTION, 1)]},
        {"@type": "Service", "@id": f"{URL}/#diy", "name": "Do it yourself, with a light specialist checking every step", "serviceType": "Do-it-yourself blind planning, measuring check and fitting help",
         "provider": {"@id": org}, "url": f"{URL}/diy/", "areaServed": areas[:3],
         "description": "Read your light with the free Light Check, order samples by post, measure with our guide, and a light specialist checks every figure and photo before anything is made."},
        {"@type": "Service", "@id": f"{URL}/#consultation", "name": "Blind consultation by video or at home", "serviceType": "Window blind consultation, light reading and measuring",
         "provider": {"@id": org}, "url": f"{URL}/design-consultation/", "areaServed": areas,
         "description": "A consultation by video from anywhere, or at home in the cities where we have our own team. The consultant reads your light, shows you samples and, at home, measures every window."},
        {"@type": "FAQPage", "@id": f"{URL}/#faq", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQS]},
    ]
    # "</" is escaped so no text can ever close the script element early
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

# ----------------------------------------------------------------------------------------
# Assemble
# ----------------------------------------------------------------------------------------
GTM = CFG["gtm_id"]
GTM_HEAD = ("<!-- Google Tag Manager, with Consent Mode v2 defaults set before it loads -->\n<script>"
            "(function(w,d,s,l,i){w[l]=w[l]||[];function g(){w[l].push(arguments)}w.gtag=w.gtag||g;"
            "var c=null;try{c=w.localStorage.getItem('bzb-consent')}catch(e){}"
            "g('consent','default',{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',"
            "analytics_storage:c==='granted'?'granted':'denied',functionality_storage:'granted',security_storage:'granted',wait_for_update:500});"
            "w[l].push({'gtm.blocklist':['html','customScripts']});"
            "if(!/^(www\\.)?buyzebrablinds\\.in$/.test(w.location.hostname))return;"
            "w[l].push({'gtm.start':new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],"
            "j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src="
            "'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);"
            f"}})(window,document,'script','dataLayer','{GTM}');</script>\n<!-- End Google Tag Manager -->")
GTM_BODY = ("<!-- Google Tag Manager (noscript) -->\n"
            f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={GTM}" height="0" width="0" hidden title="Google Tag Manager"></iframe></noscript>\n'
            "<!-- End Google Tag Manager (noscript) -->")

wa_num = CFG["whatsapp_e164"].lstrip("+")
WA = (f"https://wa.me/{wa_num}?text=Hello%20Buy%20Zebra%20Blinds%2C%20here%20is%20a%20photo%20of%20my%20window") if wa_num else "/contact/"
PHONE_DISPLAY = CFG["phone_display"] or "Phone number to come"
PHONE_HREF = f"tel:{CFG['phone_e164']}" if CFG["phone_e164"] else "/contact/"

z1 = KOCHI["zero_shadow"][0]
REPL = {
    "TITLE": E(TITLE), "DESCRIPTION": E(DESCRIPTION), "CANONICAL": f"{URL}/", "HREFLANG": hreflang(), "OG": og(),
    "JSONLD": jsonld(), "GTM_HEAD": GTM_HEAD, "GTM_BODY": GTM_BODY, "SPRITE": sprite(), "H1": E(H1),
    "BRAND_LINE": E(CFG["brand_line"]), "HERO_SVG": hero_svg(), "ZEBRA_SVG": zebra_svg(), "COMPASS_SVG": compass_svg(),
    "COLLECTION": collection_html(), "MAP_SVG": map_svg(), "FAQ": faq_html(), "MEGA": mega_html(), "FOOTER_COLS": footer_html(),
    "LANGS": lang_html(), "TEAM_LINKS": team_links(), "TEAM_CHIPS": team_chips(), "TOWNS_N": str(TOWNS_N),
    "TOWNS_MORE": str(TOWNS_N - len(TEAM)), "NORTH_MIN": str(NORTH_MIN), "NORTH_MAX": str(NORTH_MAX),
    "K_GLARE": KOCHI["apr15"]["glare_starts"], "K_SUNSET": KOCHI["apr15"]["sunset"], "K_SUNRISE_JUN": KOCHI["june21"]["sunrise"],
    "K_NORTH": str(KOCHI["midday_sun_north_days"]), "K_DEC_NOON": str(KOCHI["dec21"]["noon_altitude"]), "K_ZSD": fmt_date(z1["date"]), "K_ZSD_T": z1["time"],
    "WA": E(WA), "PHONE_DISPLAY": E(PHONE_DISPLAY), "PHONE_HREF": E(PHONE_HREF), "EMAIL": CFG["email"],
    "GEO_REGION": CFG["hq_region_code"], "GEO_PLACE": f'{CFG["hq_locality"]}, {CFG["hq_region"]}, India', "GEO_POS": f'{CFG["hq_lat"]};{CFG["hq_lon"]}',
    "ICBM": f'{CFG["hq_lat"]}, {CFG["hq_lon"]}', "YEAR": "2026", "ZSD_TILES": zsd_tiles(),
    "IC_ARROW": ic("arrow", "ar"), "IC_PIN": ic("pin"), "IC_GLOBE": ic("globe"), "IC_PHONE": ic("phone"), "IC_WA": ic("wa"), "IC_MENU": ic("menu"),
    "IC_CLOSE": ic("close"), "IC_CHEV": ic("chev", "chev"), "IC_SUN": ic("sun"), "IC_FAMILY": ic("family", "wy-ic"), "IC_SPEC": ic("spec", "wy-ic"),
    "IC_SHIELD": ic("shield", "wy-ic"), "IC_SUNBIG": ic("sun", "wy-ic"), "IC_COMPASS": ic("compass", "st-ic"), "IC_COMPASS_SM": ic("compass"), "IC_SWATCH": ic("swatch", "st-ic"),
    "IC_TAPE": ic("tape", "st-ic"), "IC_CHECK": ic("check", "st-ic"), "IC_DRILL": ic("drill", "st-ic"), "IC_LOCATE": ic("locate"), "IC_SEARCH": ic("search"),
    "IC_VOICE": ic("voice", "mo-ic"), "IC_BATTERY": ic("battery", "mo-ic"), "IC_REMOTE": ic("remote", "mo-ic"),
}


def render(template, preview=False):
    s = template
    # Optional blocks: projects and reviews switch on only with real entries
    for key in ("projects", "reviews"):
        if not CFG.get(key):
            s = re.sub(r"<!--OPT %s-->.*?<!--/OPT-->\n?" % key, "", s, flags=re.S)
    # WhatsApp: its buttons appear only once a number exists; until then the alternatives show
    if wa_num:
        s = re.sub(r"<!--OPT nowa-->.*?<!--/OPT-->", "", s, flags=re.S)
    else:
        s = re.sub(r"<!--OPT wa-->.*?<!--/OPT-->", "", s, flags=re.S)
    # Phone: shown in the review build as a marked slot, left out of production until a number exists
    if not CFG.get("phone_e164") and not preview:
        s = re.sub(r"<!--OPT phone-->.*?<!--/OPT-->", "", s, flags=re.S)
    s = re.sub(r"<!--/?OPT[^>]*-->", "", s)
    if preview:
        s = re.sub(r"<!--LIVE-->.*?<!--/LIVE-->\n?", "", s, flags=re.S)
        s = s.replace("<!--PV-->", "").replace("<!--/PV-->", "")
    else:
        s = re.sub(r"<!--PV-->.*?<!--/PV-->\n?", "", s, flags=re.S)
        s = s.replace("<!--LIVE-->", "").replace("<!--/LIVE-->", "")
    for k, v in REPL.items():
        s = s.replace("{{%s}}" % k, v)
    left = [x for x in re.findall(r"\{\{[A-Z_]+\}\}", s) if x not in ("{{CSP}}", "{{APPJS}}", "{{PREVIEWJS}}")]
    if left:
        sys.exit(f"Unresolved placeholders: {sorted(set(left))}")
    return s


def sha(text):
    return "sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode()


def csp(page):
    scripts = [m for m in re.findall(r"<script>(.*?)</script>", page, flags=re.S)]
    styles = re.findall(r"<style>(.*?)</style>", page, flags=re.S)
    sh = " ".join(f"'{sha(x)}'" for x in scripts)
    st = " ".join(f"'{sha(x)}'" for x in styles)
    return ("default-src 'none'; "
            f"script-src 'self' {sh} https://www.googletagmanager.com https://challenges.cloudflare.com; "
            f"style-src 'self' {st}; "
            "img-src 'self' data: https://www.googletagmanager.com https://*.google-analytics.com https://*.g.doubleclick.net; "
            "font-src 'self'; "
            "connect-src 'self' https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com https://*.g.doubleclick.net; "
            "frame-src https://www.googletagmanager.com https://challenges.cloudflare.com; manifest-src 'self'; media-src 'self'; worker-src 'none'; object-src 'none'; "
            "base-uri 'none'; form-action 'self'"), sh, st


TERSER = next((p for p in (ROOT / "node_modules" / ".bin" / "terser", pathlib.Path(shutil.which("terser") or "/nonexistent"),
                            pathlib.Path("/tmp/tersertool/node_modules/.bin/terser")) if p.exists()), pathlib.Path("/nonexistent"))


def minify_js(code):
    """Minify with terser if it is installed (comments starting /*! are kept); otherwise ship as is."""
    if not TERSER.exists():
        return code
    import subprocess
    r = subprocess.run([str(TERSER), "--compress", "passes=2", "--mangle", "--comments", "/^!/", "--ecma", "2017"],
                       input=code, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("terser failed: " + r.stderr)
    return r.stdout


def minify_css(css):
    """Remove comments and spare whitespace, never touching quoted strings (data URIs, font names)."""
    keep = []
    def stash(m):
        keep.append(m.group(0)); return f"\x00{len(keep) - 1}\x00"
    css = re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', stash, css)
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{};,>])\s*", r"\1", css)
    css = re.sub(r":\s+", ":", css)
    css = css.replace(";}", "}").strip()
    return re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], css)


def write_build(out, preview):
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    # static files
    for rel in ["assets/fonts", "assets/brand", "assets/icons"]:
        shutil.copytree(SRC / rel, out / rel)
    (out / "assets" / "js").mkdir(parents=True)
    (out / "assets" / "data").mkdir(parents=True)
    for f in ["favicon.svg", "favicon.ico", "apple-touch-icon.png", "logo-mark.svg", "og-default.svg", "og-default.png", "og-default.jpg", "site.webmanifest"]:
        shutil.copy(SRC / f, out / f)
    # data for the page script (loaded after first paint)
    tj = json.dumps(towns, ensure_ascii=False, separators=(",", ":"))
    th = hashlib.sha256(tj.encode()).hexdigest()[:10]
    (out / "assets" / "data" / f"towns.{th}.json").write_text(tj)
    TOWNS_FILE[preview] = f"/assets/data/towns.{th}.json"
    kochi = next(t for t in towns if t[0] == "/kerala/kochi/")
    js = ((SRC / "assets" / "js" / "app.js").read_text().replace("__TOWNS__", f"/assets/data/towns.{th}.json")
          .replace("__DEFAULT__", json.dumps(kochi, ensure_ascii=False)))
    if preview:
        js = js.replace('"/assets/data/', '"assets/data/')
    else:
        js = minify_js(js)          # the review copy stays readable; production ships minified
    jh = hashlib.sha256(js.encode()).hexdigest()[:10]
    (out / "assets" / "js" / f"app.{jh}.js").write_text(js)
    page = render(TEMPLATE, preview).replace("{{APPJS}}", f"/assets/js/app.{jh}.js")
    if not preview:
        page = re.sub(r"<style>(.*?)</style>", lambda m: "<style>" + minify_css(m.group(1)) + "</style>", page, count=1, flags=re.S)
    if preview:
        pj = (SRC / "assets" / "js" / "preview.js").read_text()
        ph = hashlib.sha256(pj.encode()).hexdigest()[:10]
        (out / "assets" / "js" / f"preview.{ph}.js").write_text(pj)
        page = page.replace("{{PREVIEWJS}}", f"/assets/js/preview.{ph}.js")
    policy, sh, st = csp(page)
    if not preview:
        page = page.replace("{{CSP}}", policy)
        hdr = (SRC / "_headers").read_text().replace("{{CSP_SCRIPT_HASHES}}", sh).replace("{{CSP_STYLE_HASHES}}", st)
        (out / "_headers").write_text(hdr)
        for f in ["robots.txt"]:
            shutil.copy(SRC / f, out / f)
        (out / ".well-known").mkdir()
        shutil.copy(SRC / ".well-known" / "security.txt", out / ".well-known" / "security.txt")
    else:
        page = page.replace("{{CSP}}", "")
        # Relative paths so the review copy runs from Claude's artifact host
        page = re.sub(r'(href|src)="/(assets|favicon|apple-touch|site\.web|og-default|logo-mark)', r'\1="\2', page)
        page = page.replace("url(/assets/", "url(assets/")
    if re.search(r"\{\{[A-Z_]+\}\}", page):
        sys.exit("Unresolved placeholder after build: " + str(re.findall(r"\{\{[A-Z_]+\}\}", page)))
    (out / "index.html").write_text(page)
    return page


TEMPLATE = (SRC / "index.html").read_text()
TOWNS_FILE = {}
prod = write_build(ROOT / "site", preview=False)
prev = write_build(ROOT / "preview", preview=True)
# Functions directory for Cloudflare Pages sits beside the site output
fn_out = ROOT / "functions"
if fn_out.exists():
    shutil.rmtree(fn_out)
shutil.copytree(SRC / "functions", fn_out)
shutil.copy(DATA / "places.json", ROOT / "functions" / "places.json")

# ----------------------------------------------------------------------------------------
# Every other page (tools/pages.py), then the sitemap, llms files and the 404 page
# ----------------------------------------------------------------------------------------
sys.path.insert(0, str(ROOT / "tools"))
import pages as pagegen  # noqa: E402
import seo_files  # noqa: E402

ctx = dict(ROOT=ROOT, SRC=SRC, CFG=CFG, URL=URL, profiles=profiles, towns=towns, name_of=name_of, STATE=STATE, ic=ic,
           minify_css=minify_css, minify_js=minify_js, towns_url=TOWNS_FILE[False])
built = pagegen.build_pages(ctx)
home_policy, _, home_st = csp(prod)
for u, page, fm, faqs in built["pages"]:
    policy, sh_, st_ = csp(page)
    page = page.replace("{{CSP}}", f'<meta http-equiv="Content-Security-Policy" content="{policy}">')
    if re.search(r"\{\{[\w.> ]+\}\}", page):
        sys.exit(f"Unresolved placeholder on {u}: {re.findall(r'[{][{][^}]+[}][}]', page)[:3]}")
    if "<!--OPT" in page or "[IMAGE:" in page or "[FORM:" in page:
        sys.exit(f"Unprocessed marker on {u}")
    dest = ROOT / "site" / u.strip("/") / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page)
import lang  # noqa: E402
for u, page in lang.build_lang_pages(ctx, built, prod):
    policy, _, _ = csp(page)
    page = page.replace("{{CSP}}", f'<meta http-equiv="Content-Security-Policy" content="{policy}">')
    dest = ROOT / "site" / u.strip("/") / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page)
seo_files.write_all(ctx, built, home=prod, extra=["/ml/", "/ta/", "/kn/", "/hi/"])
# the headers file carries the union of every page's inline hashes (they are the same GTM loader and the homepage style)
hdr = (ROOT / "site" / "_headers").read_text()
print(f"Built {len(built['pages'])} pages besides the homepage.")
if built["missing_links"]:
    from collections import Counter
    c = Counter(l for _, l in built["missing_links"])
    print("Links to pages that do not exist (shown as plain text):", ", ".join(f"{k} x{v}" for k, v in c.most_common(20)))

# ----------------------------------------------------------------------------------------
# Every internal link on every page must land on a built page or file
# ----------------------------------------------------------------------------------------
site_dir = ROOT / "site"
broken = {}
for f in site_dir.rglob("*.html"):
    for href in set(re.findall(r'(?:href|src)="(/[^"#?]*)', f.read_text())):
        target = site_dir / href.lstrip("/")
        if href.endswith("/"):
            target = target / "index.html"
        if not target.exists():
            broken.setdefault(href, []).append(str(f.relative_to(site_dir)))
if broken:
    for k, v in sorted(broken.items())[:30]:
        print("BROKEN", k, "on", len(v), "pages, e.g.", v[0])
    sys.exit("Broken internal links")

# ----------------------------------------------------------------------------------------
# Checks: no dashes, JSON-LD parses, placeholders reported
# ----------------------------------------------------------------------------------------
bad = []
for p in list((ROOT / "site").rglob("*")) + list((ROOT / "preview").rglob("*")) + list((ROOT / "functions").rglob("*")):
    if p.is_file() and p.suffix in {".html", ".js", ".json", ".txt", ".svg", ".webmanifest", ".xml", ".css", ".csv", ""}:
        t = p.read_text(errors="ignore")
        if "\u2014" in t or "\u2013" in t:
            bad.append(str(p))
if bad:
    sys.exit(f"Dash characters found in: {bad}")
for f in (ROOT / "site").rglob("*.html"):
    for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', f.read_text(), flags=re.S):
        json.loads(blk)
empty = [k for k, v in CFG.items() if v in ("", [], None) and not k.startswith("_")]
print(f"site/index.html {len(prod.encode()):,} B, preview/index.html {len(prev.encode()):,} B")
print("Placeholders still empty in site.config.json:", ", ".join(empty) or "none")
