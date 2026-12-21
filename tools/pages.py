"""Builds every page of buyzebrablinds.in except the homepage (which build.py renders from src/index.html).

Content: content/**/*.md (front matter + Markdown), settings: data/site-data.yml merged with src/site.config.json.
Every page gets: its own title, description, canonical, robots, Open Graph and Twitter tags, geo tags (town pages),
one JSON-LD graph, the shared header, footer and location/language panel, and links written straight into the HTML.

Rules carried over from the content package:
  <!--OPT key-->...<!--/OPT-->   kept only when the setting is set
  {{a.b}}                        a setting; an empty one removes the call-to-action it sits in
  {{> component args}}           rendered here (trust bar, light profile, atlas tables, post lists, Light Check)
  [IMAGE: ... | alt]             an empty photo slot: renders nothing until a real photo exists
  [FORM: ...]                    a real form, posted to /api/lead (or a browser-only tool for the PIN checker)
"""
import csv
import datetime as dt
import hashlib
import html
import json
import pathlib
import re
import sys

import markdown
import yaml
from markdown.extensions.toc import TocExtension

E = html.escape
DOT = " \u00b7 "


def front_matter(text):
    """The content files use simple 'key: value' front matter (values may contain colons), [a, b] lists and '- item' lists."""
    fm, key = {}, None
    for line in text.split("\n"):
        if not line.strip():
            continue
        m = re.match(r"^\s+-\s+(.*)$", line)
        if m and key:
            if not isinstance(fm.get(key), list):
                fm[key] = []
            fm[key].append(m.group(1).strip().strip('"'))
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s?(.*)$", line)
        if not m:
            continue
        key, v = m.group(1), m.group(2).strip()
        if v.startswith("[") and v.endswith("]"):
            inner = v[1:-1].strip()
            fm[key] = [x.strip().strip('"').strip("'") for x in inner.split(",")] if inner else []
        elif len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            fm[key] = v[1:-1]
        else:
            fm[key] = v
    return fm


def build_pages(ctx):
    ROOT, SRC, CFG, URL = ctx["ROOT"], ctx["SRC"], ctx["CFG"], ctx["URL"]
    OUT = ROOT / "site"
    CONTENT = ROOT / "content"
    profiles = ctx["profiles"]
    towns = ctx["towns"]
    name_of = ctx["name_of"]
    STATE = ctx["STATE"]
    home = (OUT / "index.html").read_text()

    # ------------------------------------------------------------------ settings
    SD = yaml.safe_load(open(ROOT / "data" / "site-data.yml"))
    wa_num = re.sub(r"\D", "", CFG.get("whatsapp_e164", ""))
    SD["site"]["phone"] = CFG.get("phone_display", "")
    SD["site"]["whatsapp"] = CFG.get("whatsapp_display", "") or (("+" + wa_num) if wa_num else "")
    SD["site"]["whatsapp_link"] = f"https://wa.me/{wa_num}" if wa_num else ""
    SD["site"]["email"] = CFG.get("email", SD["site"]["email"])
    SD["site"]["gtm_id"] = CFG.get("gtm_id", "")
    SD["site"]["hours"] = CFG.get("hours", "") or SD["site"].get("hours", "")
    SD["legal"]["mail_provider"] = SD["legal"].get("mail_provider") or CFG.get("mail_provider", "")
    SD["light_check"]["enabled"] = True          # the in-browser Light Check is built (tools.js)
    TS_KEY = CFG.get("turnstile_sitekey", "")
    TODAY = dt.date.today()
    LAUNCH = CFG.get("legal_effective_date") or f"{TODAY.day} {TODAY.strftime('%B %Y')}"

    def setting(key):
        cur = SD
        if key == "logos.count_6":
            return len(SD.get("logos") or []) >= 6
        for part in key.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return None
        return cur

    def text_of(v):
        if v is None:
            return ""
        if isinstance(v, bool):
            return ""
        if isinstance(v, list):
            v = [str(x) for x in v]
            return v[0] if len(v) == 1 else ", ".join(v[:-1]) + " and " + v[-1] if v else ""
        return str(v)

    # Launch wording where a required company fact is still empty (each rule fires only while it is empty)
    FIXES = [
        ("site.legal_entity", r'\{\{site\.legal_entity\}\} \("Buy Zebra Blinds", "we"\)', 'Buy Zebra Blinds ("we")'),
        ("site.legal_entity", r"\{\{site\.legal_entity\}\}, \{\{site\.registered_address\}\}\. ", "Buy Zebra Blinds, Kochi (Cochin), Kerala, India. "),
        ("site.legal_entity", r"\{\{site\.legal_entity\}\}, \{\{site\.registered_address\}\}\.", "Buy Zebra Blinds, Kochi (Cochin), Kerala, India."),
        ("site.legal_entity", r"^\{\{site\.legal_entity\}\}\s*$", "Buy Zebra Blinds,"),
        ("site.registered_address", r"^\{\{site\.registered_address\}\}\s*$", "Kochi (Cochin), Kerala, India"),
        ("site.grievance_officer", r", \*\*\{\{site\.grievance_officer\}\}\*\*,", ""),
        ("site.grievance_officer", r"\{\{site\.grievance_officer\}\}, ", ""),
        ("legal.effective_date", r"\{\{legal\.effective_date\}\}", LAUNCH),
        ("payments.gateway", r"^- \*\*\{\{payments\.gateway\}\}\*\*.*$", ""),
        ("legal.mail_provider", r"^- \*\*\{\{legal\.mail_provider\}\}\*\*.*$", ""),
        ("site.whatsapp", r"^- \*\*WhatsApp:\*\* \[\{\{site\.whatsapp\}\}\]\(\{\{site\.whatsapp_link\}\}\)\..*$", ""),
        ("site.phone", r"^- \*\*Phone:\*\*.*\{\{site\.phone\}\}.*$", ""),
        ("site.phone", r"Contact: \{\{site\.phone\}\}, ", "Contact: "),
        ("site.phone", r"by phone on \{\{site\.phone\}\}, on \[WhatsApp\]\(\{\{site\.whatsapp_link\}\}\), or by email to ", "by email to "),
        ("site.whatsapp_link", r"on \[WhatsApp\]\(\{\{site\.whatsapp_link\}\}\), or ", ""),
    ]

    def resolve(md):
        # optional blocks
        def opt(m):
            return m.group(2) if setting(m.group(1)) else ""
        for _ in range(3):
            md = re.sub(r"<!--OPT ([\w.]+)-->(.*?)<!--/OPT-->", opt, md, flags=re.S)
        for key, pat, rep in FIXES:
            if not setting(key):
                md = re.sub(pat, rep, md, flags=re.M)
        return md

    def fill(text):
        def empty_link(m):
            key = m.group(2)
            if text_of(setting(key)):
                return m.group(0)
            return f"[{m.group(1)}](/contact/)" if key in ("site.whatsapp_link", "site.phone") else m.group(1)
        text = re.sub(r"\[([^\]]+)\]\(\{\{\s*([\w.]+)\s*\}\}\)", empty_link, text)
        return re.sub(r"\{\{(?!>)\s*([\w.]+)\s*\}\}", lambda m: text_of(setting(m.group(1))), text)

    # ------------------------------------------------------------------ content
    pages = {}
    for p in sorted(CONTENT.rglob("*.md")):
        raw = p.read_text()
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
        if not m:
            sys.exit(f"No front matter: {p}")
        fm = front_matter(m.group(1))
        rel = p.relative_to(CONTENT).parts
        kind = {"core": "core", "products": "product", "locations": "location", "blog": "post"}[rel[0]]
        if rel[0] == "blog" and rel[1] == "category":
            kind = "category"
        if fm["url"] == "/blog/":
            kind = "blog"
        if kind == "post" and not fm.get("parent"):
            fm["parent"] = f'/blog/category/{fm.get("category", "")}/' if fm.get("category") else "/blog/"
        fm["_kind"], fm["_body"], fm["_src"] = kind, m.group(2), str(p.relative_to(ROOT))
        pages[fm["url"]] = fm

    HIDDEN = {"/"}                                   # the homepage is rendered by build.py
    if not (SD.get("projects") or {}).get("items"):
        HIDDEN.add("/projects/")                     # shown only once there are real projects
    NOINDEX = {"/thank-you/"}
    live = {u: fm for u, fm in pages.items() if u not in HIDDEN}
    valid_urls = set(live) | {"/"}

    def short(u):
        fm = pages.get(u)
        if not fm:
            return u
        crumb = (fm.get("breadcrumb") or "").split(" \u203a ")
        return crumb[-1].strip() if crumb and crumb[-1].strip() else fm.get("h1", u)

    def desc(u, n=140):
        d = (pages.get(u) or {}).get("meta_description", "")
        return d if len(d) <= n else d[: n - 1].rsplit(" ", 1)[0] + "\u2026"

    def chain(u):
        out, seen = [], set()
        cur = u
        while cur and cur not in seen:
            seen.add(cur)
            out.append(cur)
            cur = (pages.get(cur) or {}).get("parent") or ("/" if cur != "/" else None)
        out.reverse()
        if out[0] != "/":
            out.insert(0, "/")
        return out

    CAT = {fm["url"].rstrip("/").split("/")[-1]: fm for fm in pages.values() if fm["_kind"] == "category"}
    POSTS = sorted([fm for fm in pages.values() if fm["_kind"] == "post"], key=lambda f: (str(f.get("published")), f["url"]), reverse=True)

    def cat_name(slug):
        return CAT[slug]["h1"] if slug in CAT else slug.replace("-", " ").capitalize()

    # ------------------------------------------------------------------ components
    TRUST = [x.strip() for x in SD["trust_bar"].split("\u00b7")]

    def trust_bar():
        return '<ul class="trust">' + "".join(f"<li>{E(x)}</li>" for x in TRUST) + "</ul>"

    def fmt_date(s):
        d = dt.date.fromisoformat(str(s))
        return f"{d.day} {d.strftime('%B %Y')}"

    def light_profile(u):
        lp = profiles.get(u)
        if not lp:
            return ""
        town = short(u)
        z = lp["zero_shadow"]
        items = [
            ("West-window glare starts, 15 April", lp["apr15"]["glare_starts"]),
            ("Sun across a west floor at 5 pm", f'{lp["apr15"]["west_reach_5pm_m"]:.1f} m'),
            ("Zero shadow days, 2027", f'{fmt_date(z[0]["date"])[:-5]} and {fmt_date(z[1]["date"])[:-5]}'),
            ("Midday sun in the northern sky", f'{lp["midday_sun_north_days"]} days a year'),
            ("Sunrise on 21 June", lp["june21"]["sunrise"]),
            ("Midday sun height, 21 December", f'{lp["dec21"]["noon_altitude"]}\u00b0'),
        ]
        lis = "".join(f"<li>{E(a)}<b>{E(b)}</b></li>" for a, b in items)
        return (f'<div class="p-lp"><h3>The Light Profile of {E(town)}</h3>'
                f'<p>Computed for {lp["lat"]:.2f}\u00b0 N, {lp["lon"]:.2f}\u00b0 E, for a window head 2.1 m above the floor.</p>'
                f'<ul>{lis}</ul><p class="p-src">From <a href="/light-atlas/">the Light Atlas</a>, free to use under CC BY 4.0.</p></div>')

    atlas_rows = list(csv.DictReader(open(ROOT / "data" / "light-atlas-2027.csv")))

    def atlas_table(state):
        rows = sorted([r for r in atlas_rows if r["state"] == state], key=lambda r: r["place"])
        body = "".join(
            f'<tr><td><a href="{E(r["url"])}">{E(r["place"])}</a></td><td>{E(r["apr15_glare_starts"])}</td>'
            f'<td>{float(r["apr15_west_reach_5pm_m"]):.1f} m</td><td>{E(r["midday_sun_north_days"])}</td>'
            f'<td>{E(r["jun21_sunrise"])}</td><td>{E(r["dec21_sunset"])}</td></tr>' for r in rows if r["url"] in valid_urls)
        return (f'<div class="p-tw wide"><table><caption class="vh">Light Atlas figures for {E(state)}</caption><thead><tr>'
                '<th scope="col">Town</th><th scope="col">West glare starts, 15 April</th><th scope="col">Sun reach at 5 pm, west</th>'
                '<th scope="col">Days of northern midday sun</th><th scope="col">Sunrise, 21 June</th><th scope="col">Sunset, 21 December</th>'
                f'</tr></thead><tbody>{body}</tbody></table></div>')

    def zsd_table(state):
        rows = sorted([r for r in atlas_rows if r["state"] == state], key=lambda r: r["zero_shadow_1"] + r["place"])
        body = "".join(
            f'<tr><td><a href="{E(r["url"])}">{E(r["place"])}</a></td><td>{fmt_date(r["zero_shadow_1"])} at {E(r["zero_shadow_1_time"])}</td>'
            f'<td>{fmt_date(r["zero_shadow_2"])} at {E(r["zero_shadow_2_time"])}</td></tr>' for r in rows if r["url"] in valid_urls)
        return (f'<div class="p-tw"><table><caption class="vh">Zero shadow days in {E(state)}, 2027</caption><thead><tr>'
                '<th scope="col">Town</th><th scope="col">First zero shadow day</th><th scope="col">Second zero shadow day</th>'
                f'</tr></thead><tbody>{body}</tbody></table></div>')

    def post_card(fm):
        cat = fm.get("category", "")
        return (f'<li><a href="{fm["url"]}"><small>{E(cat_name(cat))}</small><b>{E(fm["h1"])}</b>'
                f'<span>{E(desc(fm["url"], 150))}</span><em>{E(str(fm.get("read_time", "")))} read</em></a></li>')

    def post_list(args):
        items = POSTS
        if "category" in args:
            items = [f for f in POSTS if f.get("category") == args["category"]]
        if "limit" in args:
            items = items[: int(args["limit"])]
        return '<ul class="p-posts">' + "".join(post_card(f) for f in items) + "</ul>"

    def light_check():
        dirs = [("N", 0), ("NE", 45), ("E", 90), ("SE", 135), ("S", 180), ("SW", 225), ("W", 270), ("NW", 315)]
        names = {"N": "North", "NE": "North-east", "E": "East", "SE": "South-east", "S": "South", "SW": "South-west", "W": "West", "NW": "North-west"}
        btns = "".join(f'<button type="button" class="btn btn-o" data-lc-dir="{a}" aria-pressed="false" title="{names[d]}">{d}</button>' for d, a in dirs)
        return f'''<div class="p-tool" id="light-check-tool" data-light-check>
<h3>The Light Check</h3>
<p>Your town, then one window at a time. Everything is worked out in your browser and kept on this device only.</p>
<div class="p-f"><label for="lc-town">Your town</label><select id="lc-town" data-lc-town><option value="">Choose your town</option></select></div>
<div class="lc-row p-f">
<div><label for="lc-room">Room</label><select id="lc-room" data-lc-room><option value="living">Living room</option><option value="bedroom">Bedroom</option><option value="kids">Children's room</option><option value="kitchen">Kitchen</option><option value="bathroom">Bathroom</option><option value="office">Home office</option><option value="pooja">Pooja room</option></select></div>
<div><label for="lc-prob">What bothers you there</label><select id="lc-prob" data-lc-prob><option value="glare">Glare</option><option value="heat">Heat</option><option value="privacy">Privacy at night</option><option value="dark">Light when I sleep</option></select></div>
<div><label for="lc-name">Name this window <small>(optional)</small></label><input id="lc-name" data-lc-name maxlength="40" autocomplete="off" placeholder="Bedroom 1, west"></div>
</div>
<div class="p-f"><label id="lc-dir-l">Which way does the window face?</label><div class="lc-dirs" role="group" aria-labelledby="lc-dir-l">{btns}</div>
<button type="button" class="btn btn-o" data-lc-compass hidden>Use my phone's compass</button><p class="cp-msg" data-lc-msg aria-live="polite"></p></div>
<button type="button" class="btn btn-p" data-lc-add>Add this window</button>
<div class="lc-out" data-lc-out aria-live="polite"></div>
<div class="lc-plan" data-lc-plan hidden><button type="button" class="btn btn-o" data-lc-copy>Copy my Light Plan</button><button type="button" class="btn btn-o" data-lc-clear>Clear</button></div>
<noscript><p>The Light Check needs JavaScript. You can still book a free consultation, or send us a photo of each window.</p></noscript>
</div>'''

    def thank_you():
        return ('<div class="p-tool"><h3>We have your request</h3><p>A real person reads every request and replies within working hours. '
                'If you sent photos or measurements, keep them handy: the light specialist may ask about one window.</p></div>')

    def component(name, args):
        if name == "trust-bar":
            return trust_bar()
        if name == "light-profile":
            return light_profile(cur_url[0])
        if name == "light-atlas-table":
            return atlas_table(args.get("state", ""))
        if name == "zero-shadow-table":
            return zsd_table(args.get("state", ""))
        if name == "post-list":
            return post_list(args)
        if name == "light-check":
            return light_check()
        if name == "thank-you-message":
            return thank_you()
        return ""   # logo wall, reviews, showrooms, project lists: empty until real ones exist

    # ------------------------------------------------------------------ forms
    TIMES = [("any", "Any time"), ("morning", "Morning"), ("afternoon", "Afternoon"), ("evening", "Evening"), ("weekend", "Weekend")]

    def fld(name, label, kind="text", req=True, full=False, opts=None, extra="", hint=""):
        rid = f"f-{cur_form[0]}-{name}"
        lab = f'<label for="{rid}">{E(label)}{" <small>(optional)</small>" if not req else ""}</label>'
        r = " required" if req else ""
        if kind == "select":
            o = "".join(f'<option value="{v}">{E(t)}</option>' for v, t in opts)
            ctl = f'<select id="{rid}" name="{name}"{r}>{o}</select>'
        elif kind == "textarea":
            ctl = f'<textarea id="{rid}" name="{name}" maxlength="1000"{r}{extra}></textarea>'
        else:
            ctl = f'<input id="{rid}" name="{name}" type="{kind}"{r}{extra}>'
        return f'<div class="p-f{" full" if full else ""}">{lab}{ctl}<span class="err" aria-live="polite"></span></div>'

    def consent():
        rid = f"f-{cur_form[0]}-consent"
        return (f'<div class="p-chk full"><input type="checkbox" id="{rid}" name="consent" value="yes">'
                f'<label for="{rid}">You may send me occasional updates about my blinds and offers. (Optional. Your request is answered either way.)</label></div>')

    NAME = lambda: fld("name", "Your name", extra=' autocomplete="name" maxlength="80"')
    PHONE = lambda: fld("phone", "Mobile number", "tel", extra=' autocomplete="tel" inputmode="tel" maxlength="16" placeholder="98xxxxxxxx"')
    PIN = lambda: fld("pin", "PIN code", extra=' inputmode="numeric" autocomplete="postal-code" maxlength="6" pattern="[1-9][0-9]{5}"')
    EMAIL = lambda req=True: fld("email", "Email", "email", req, extra=' autocomplete="email" maxlength="120"')

    FORMS = {
        "consultation": ("Book your free consultation", "Tell us how to reach you and when suits you. A real person calls back to fix the time.",
                         lambda: [NAME(), PHONE(), PIN(),
                                  fld("mode", "How would you like it?", "select", opts=[("video", "By video, from anywhere"), ("home", "At home (in our team cities)")]),
                                  fld("time", "Best time to call", "select", opts=TIMES),
                                  fld("windows", "Number of windows", "number", False, extra=' min="1" max="99" inputmode="numeric"'),
                                  fld("rooms", "Which rooms", "text", False, True, extra=' maxlength="120" placeholder="Living room, two bedrooms"'), consent()]),
        "samples": ("Order fabric samples", f"Up to {SD['diy']['samples_max']} fabrics, by post. Write the fabric codes you'd like, or leave them blank and tell us the room: we'll choose with you.",
                    lambda: [NAME(), PHONE(), PIN(), fld("city", "Town or city", extra=' autocomplete="address-level2" maxlength="60"'),
                             fld("address", "Postal address", "text", True, True, extra=' autocomplete="street-address" maxlength="160"'),
                             fld("fabrics", "Fabric codes", "text", False, True, extra=' maxlength="120" placeholder="ZB-101, SC-305"'), consent()]),
        "fitting_call": ("Book a fitting call", "A short video call while you fit, at a time that suits you.",
                         lambda: [NAME(), PHONE(), PIN(), fld("time", "Best time", "select", opts=TIMES),
                                  fld("order", "Order reference", "text", False, extra=' maxlength="20" placeholder="BZB-12345"')]),
        "trade": ("Open a trade account", "For interior designers, architects and studios.",
                  lambda: [NAME(), fld("company", "Studio or firm", extra=' autocomplete="organization" maxlength="100"'), PHONE(), EMAIL(),
                           fld("city", "City", extra=' maxlength="60"'),
                           fld("work_type", "Type of work", "select", opts=[("residential", "Residential"), ("hospitality", "Hospitality"), ("commercial", "Commercial"), ("healthcare", "Healthcare"), ("other", "Other")]),
                           fld("notes", "Notes", "textarea", False, True)]),
        "project": ("Talk to our projects team", "Hotels, offices, hospitals, schools and developments.",
                    lambda: [NAME(), fld("company", "Company", extra=' autocomplete="organization" maxlength="100"'), PHONE(), EMAIL(),
                             fld("city", "City", extra=' maxlength="60"'),
                             fld("project_type", "Project type", "select", opts=[("hotel", "Hotel"), ("office", "Office"), ("hospital", "Hospital"), ("school", "School"), ("residential", "Residential development"), ("other", "Other")]),
                             fld("units", "Approximate number of windows", "number", extra=' min="1" max="99999" inputmode="numeric"'),
                             fld("month", "Target handover month", "month", False), fld("notes", "Notes", "textarea", False, True)]),
        "export": ("Send an export enquiry", "For projects outside India. We reply by email.",
                   lambda: [NAME(), fld("company", "Company", extra=' autocomplete="organization" maxlength="100"'), EMAIL(),
                            fld("phone", "Phone, with country code", "tel", extra=' autocomplete="tel" maxlength="16" placeholder="+44 20 7946 0000"'),
                            fld("country", "Country", extra=' autocomplete="country-name" maxlength="60"'),
                            fld("project_type", "Project type", "select", opts=[("hotel", "Hotel"), ("office", "Office"), ("hospital", "Hospital"), ("school", "School"), ("residential", "Residential development"), ("other", "Other")]),
                            fld("units", "Approximate number of blinds", "number", extra=' min="1" max="99999" inputmode="numeric"'),
                            fld("month", "Target delivery month", "month", False),
                            fld("standards", "Standards required", "text", False, True, extra=' maxlength="120" placeholder="EN 13120, BS 5867"'),
                            fld("notes", "Notes", "textarea", False, True)]),
        "contact": ("Send us a message", "We answer every message ourselves.",
                    lambda: [NAME(), PHONE(), PIN(),
                             fld("topic", "What it's about", "select", opts=[("new_blinds", "New blinds"), ("curtains", "Curtains"), ("project", "A project"), ("warranty", "Warranty"), ("other", "Something else")]),
                             fld("message", "Message", "textarea", True, True), consent()]),
    }
    FORM_KIND = {"fitting call": "fitting_call", "trade account": "trade", "projects enquiry": "project", "contact": "contact",
                 "export enquiry": "export", "sample order": "samples", "name": "consultation"}

    def form_html(spec):
        head = spec.split(":", 1)[0].strip().lower()
        if head.startswith("pin code checker"):
            return pin_checker()
        kind = FORM_KIND.get(head, "contact")
        cur_form[0] = kind
        title, intro, fields = FORMS[kind]
        ts = f'<div class="cf-turnstile p-ts" data-sitekey="{E(TS_KEY)}" data-size="flexible" data-theme="light"></div>' if TS_KEY else ""
        page_has_form[0] = True
        return (f'<form class="p-form" id="form" action="/api/lead" method="post" data-lead="{kind}" novalidate>'
                f'<h3>{E(title)}</h3><p>{E(intro)}</p><div class="p-fg">{"".join(fields())}</div>'
                f'<input type="hidden" name="kind" value="{kind}"><input type="hidden" name="page" value="{E(cur_url[0])}">'
                f'<div class="hp" aria-hidden="true"><label for="f-{kind}-web">Leave this empty</label><input id="f-{kind}-web" name="website" tabindex="-1" autocomplete="off"></div>'
                f'{ts}<button class="btn btn-p" type="submit">Send</button><p class="p-fmsg" role="status" hidden></p>'
                f'<p class="p-fnote">We use your details only to answer this request. <a href="/privacy/">Privacy notice</a>.</p></form>')

    def pin_checker():
        page_has_tool[0] = True
        return ('<div class="p-tool" data-pin-check><h3>Check your PIN code or town</h3>'
                '<p>Type a six-digit PIN code or the name of your town.</p>'
                '<form class="pin" action="/where-we-work/" method="get" role="search" novalidate>'
                '<label for="pc-q">PIN code or town</label><input id="pc-q" name="q" type="text" maxlength="40" autocomplete="postal-code" placeholder="682016 or Kochi" spellcheck="false">'
                '<button class="btn btn-p" type="submit">Check</button><p class="pin-m" data-pc-msg aria-live="polite"></p></form>'
                '<div class="p-res" data-pc-res></div></div>')

    # ------------------------------------------------------------------ Markdown to HTML
    def link_html(text, url, cls=""):
        ext = url.startswith("http")
        rel = ' rel="noopener noreferrer"' if ext else ""
        return f'<a{(" class=" + chr(34) + cls + chr(34)) if cls else ""} href="{E(url)}"{rel}>{inline(text)}</a>'

    def inline(t):
        t = E(t, quote=False)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<em>\1</em>", t)
        return t

    CTA_SEG = re.compile(r"^\[([^\]]+)\]\(([^)\s]*)\)$")

    def cta_row(line, first_primary=True):
        segs = [s.strip() for s in line.split("\u00b7")]
        out = []
        for s in segs:
            if re.search(r"\{\{[\w.]+\}\}", s) and not fill(s).strip(" ·") or re.search(r"\]\(\{\{[\w.]+\}\}\)", s) and not fill(re.search(r"\]\((\{\{[\w.]+\}\})\)", s).group(1)):
                continue
            s = fill(s)
            if re.search(r"(Call|Email us)\s*$", s) or s.strip() in ("Call", ""):
                continue
            m = CTA_SEG.match(s)
            if m:
                url = m.group(2)
                if url.startswith("mailto:") and not url[7:]:
                    continue
                if url.startswith("/") and not url.startswith("/data/") and url.split("#")[0].split("?")[0] not in valid_urls:
                    continue
                cls = "btn btn-p" if not out and first_primary else "btn btn-o"
                out.append(link_html(m.group(1), url, cls))
            elif s.startswith("Call "):
                num = s[5:].strip()
                if num:
                    out.append(f'<a class="btn btn-o" href="tel:{E(re.sub(r"[^+0-9]", "", num))}">Call {E(num)}</a>')
        return '<div class="p-ctarow">' + "".join(out) + "</div>" if out else ""

    def is_cta(line):
        """A call-to-action row is nothing but links (or 'Call ...') separated by middle dots."""
        if "\u00b7" not in line:
            return False
        segs = [x.strip() for x in line.split("\u00b7")]
        return all(CTA_SEG.match(x) or re.match(r"^Call\s+\S*$", x) for x in segs)

    def is_chips(line):
        return line.count("\u00b7") >= 1 and "[" not in line and len(line) < 220 and not line.endswith(".")

    def prep(md):
        """Line-level transforms before Markdown: components, forms, CTA rows, chips, empty photo slots."""
        out = []
        for line in md.split("\n"):
            s = line.strip()
            if s == "---":
                continue
            if s.startswith("[IMAGE:"):
                continue
            m = re.match(r"^\{\{>\s*([\w-]+)\s*(.*?)\}\}$", s)
            if m:
                args = dict(re.findall(r'(\w+)=(?:"([^"]*)"|(\S+))', m.group(2)) and
                            [(k, a or b) for k, a, b in re.findall(r'(\w+)=(?:"([^"]*)"|(\S+))', m.group(2))])
                h = component(m.group(1), args)
                if h:
                    out += ["", h, ""]
                continue
            m = re.match(r"^\[FORM:\s*(.*)\]$", s)
            if m:
                out += ["", form_html(fill(m.group(1))), ""]
                continue
            if is_cta(s):
                h = cta_row(s)
                if h:
                    out += ["", h, ""]
                continue
            if is_chips(s) and not s.startswith(("|", "#", "-", "*", ">")) and "{{" not in s:
                out += ["", '<ul class="p-chips">' + "".join(f"<li>{inline(x.strip())}</li>" for x in s.split("\u00b7")) + "</ul>", ""]
                continue
            out.append(line)
        return fill("\n".join(out))

    def md_to_html(md):
        conv = markdown.Markdown(extensions=["tables", "attr_list", "sane_lists", TocExtension(toc_depth="2-3")], output_format="html")
        h = conv.convert(md)
        # tables scroll sideways on phones
        h = re.sub(r"<table>", '<div class="p-tw"><table>', h).replace("</table>", "</table></div>")
        # external links
        h = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" rel="noopener noreferrer"', h)
        # links to pages that don't exist (yet) become plain text
        def chk(m):
            url = m.group(1)
            path = url.split("#")[0].split("?")[0]
            if url.startswith("/") and not url.startswith("/data/") and path not in valid_urls:
                missing_links.append((cur_url[0], url))
                return m.group(2)
            return m.group(0)
        h = re.sub(r'<a href="(/[^"]*)">(.*?)</a>', chk, h)
        # long lists of short items (neighbourhoods, towns) run in two columns
        def cols(m):
            items = re.findall(r"<li>(.*?)</li>", m.group(1), re.S)
            if len(items) >= 10 and all(len(re.sub("<[^>]+>", "", i)) <= 60 for i in items):
                return '<ul class="p-cols">' + m.group(1) + "</ul>"
            return m.group(0)
        h = re.sub(r"<ul>(.*?)</ul>", cols, h, flags=re.S)
        return h

    def plain(h):
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()

    # ------------------------------------------------------------------ shared chrome (taken from the built homepage)
    header = re.search(r'(<a class="skip".*?)<main id="main">', home, re.S).group(1)
    footer = re.search(r'(<footer class="ft">.*?)<script src="/assets/js/app\.', home, re.S).group(1)
    gtm_head = re.search(r"(<!-- Google Tag Manager, with Consent.*?<!-- End Google Tag Manager -->)", home, re.S).group(1)
    gtm_body = re.search(r"(<!-- Google Tag Manager \(noscript\) -->.*?<!-- End Google Tag Manager \(noscript\) -->)", home, re.S).group(1)
    sprite_html = re.search(r'(<svg class="sprite".*?</svg>)', home, re.S).group(1)
    app_js = re.search(r'<script src="(/assets/js/app\.[0-9a-f]+\.js)" defer></script>', home).group(1)
    home_css = re.search(r"<style>(.*?)</style>", home, re.S).group(1)
    css = home_css + ctx["minify_css"]((SRC / "assets" / "css" / "content.css").read_text())
    ch = hashlib.sha256(css.encode()).hexdigest()[:10]
    (OUT / "assets" / "css").mkdir(parents=True, exist_ok=True)
    (OUT / "assets" / "css" / f"site.{ch}.css").write_text(css)
    CSS_URL = f"/assets/css/site.{ch}.css"
    tools_src = (SRC / "assets" / "js" / "tools.js").read_text().replace("__TOWNS__", ctx["towns_url"])
    tools_js = ctx["minify_js"](tools_src)
    th = hashlib.sha256(tools_js.encode()).hexdigest()[:10]
    (OUT / "assets" / "js" / f"tools.{th}.js").write_text(tools_js)
    TOOLS_URL = f"/assets/js/tools.{th}.js"
    ic = ctx["ic"]
    MARK = '<svg class="mk" viewBox="0 0 100 100" aria-hidden="true" focusable="false"><use href="#mark"/></svg>'
    ORG = {"@id": f"{URL}/#organization"}
    ORG_NODE = {"@type": "Organization", "@id": f"{URL}/#organization", "name": "Buy Zebra Blinds", "url": f"{URL}/",
                "logo": {"@type": "ImageObject", "url": f"{URL}/assets/brand/logo-square.png", "width": 512, "height": 512},
                "email": SD["site"]["email"], "slogan": SD["brand"]["line"]}
    if CFG.get("same_as"):
        ORG_NODE["sameAs"] = CFG["same_as"]
    SITE_NODE = {"@type": "WebSite", "@id": f"{URL}/#website", "url": f"{URL}/", "name": "Buy Zebra Blinds", "publisher": ORG, "inLanguage": "en-IN"}
    OG_IMG = f"{URL}/og-default.jpg"

    def state_of(u):
        seg = u.strip("/").split("/")[0]
        return STATE.get(seg)

    # ------------------------------------------------------------------ JSON-LD
    def graph(fm, faqs, body_html):
        u = fm["url"]
        full = URL + u
        kinds = fm.get("schema") or []
        page_type = "WebPage"
        for k in ("AboutPage", "ContactPage", "CollectionPage"):
            if k in kinds:
                page_type = k
        if fm["_kind"] in ("category",) or (fm["_kind"] == "location" and fm.get("children")):
            page_type = "CollectionPage"
        crumbs = chain(u)
        bl = {"@type": "BreadcrumbList", "@id": full + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": "Home" if c == "/" else short(c), "item": URL + c} for i, c in enumerate(crumbs)]}
        wp = {"@type": page_type, "@id": full + "#webpage", "url": full, "name": fm["title"], "description": fm.get("meta_description", ""),
              "inLanguage": "en-IN", "isPartOf": {"@id": f"{URL}/#website"}, "breadcrumb": {"@id": full + "#breadcrumb"},
              "primaryImageOfPage": {"@type": "ImageObject", "url": OG_IMG, "width": 1200, "height": 630},
              "dateModified": str(fm.get("updated") or fm.get("published") or TODAY), "publisher": ORG}
        if fm.get("primary_keyword"):
            wp["keywords"] = ", ".join([fm["primary_keyword"]] + list(fm.get("secondary_keywords") or [])[:6])
        g = [ORG_NODE, SITE_NODE, wp, bl]
        if faqs:
            g.append({"@type": "FAQPage", "@id": full + "#faq", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]})
            wp["mainEntity"] = {"@id": full + "#faq"} if fm["_kind"] not in ("post",) else None
            if wp["mainEntity"] is None:
                del wp["mainEntity"]
        if fm["_kind"] == "location":
            lp = profiles.get(u)
            st = state_of(u)
            is_state = u.strip("/").count("/") == 0
            place = ({"@type": "State", "name": st} if is_state else
                     {"@type": "City" if fm.get("page_type") in ("City page",) else "Place", "name": short(u),
                      "containedInPlace": {"@type": "State", "name": st, "containedInPlace": {"@type": "Country", "name": "India"}}})
            if lp and not is_state:
                place["geo"] = {"@type": "GeoCoordinates", "latitude": lp["lat"], "longitude": lp["lon"]}
            g.append({"@type": "Service", "@id": full + "#service", "name": fm["h1"], "serviceType": "Made-to-measure window blinds and curtains",
                      "description": fm.get("meta_description", ""), "provider": ORG, "areaServed": place, "url": full,
                      "availableChannel": {"@type": "ServiceChannel", "serviceUrl": f"{URL}/design-consultation/"}})
            wp["about"] = {"@id": full + "#service"}
            kids = [c for c in (fm.get("children") or []) if c in valid_urls]
            if kids:
                g.append({"@type": "ItemList", "@id": full + "#places", "name": f"Towns in {short(u)}", "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "url": URL + c, "name": short(c)} for i, c in enumerate(kids)]})
        elif fm["_kind"] == "product" or "Product" in kinds or "Service" in kinds:
            g.append({"@type": "Service", "@id": full + "#service", "name": fm["h1"], "serviceType": fm["h1"],
                      "category": "Window blinds and curtains", "description": fm.get("meta_description", ""), "provider": ORG,
                      "areaServed": [{"@type": "State", "name": s} for s in ("Kerala", "Tamil Nadu", "Karnataka")], "url": full})
            wp["about"] = {"@id": full + "#service"}
        if fm["_kind"] == "post":
            words = len(plain(body_html).split())
            bp = {"@type": "BlogPosting", "@id": full + "#article", "headline": fm["h1"][:110], "description": fm.get("meta_description", ""),
                  "url": full, "mainEntityOfPage": {"@id": full + "#webpage"}, "datePublished": str(fm.get("published")),
                  "dateModified": str(fm.get("updated") or fm.get("published")), "inLanguage": "en-IN",
                  "author": {"@type": "Organization", "name": fm.get("author") or "The Buy Zebra Blinds design team", "url": f"{URL}/about/"},
                  "publisher": ORG, "image": {"@type": "ImageObject", "url": OG_IMG, "width": 1200, "height": 630},
                  "articleSection": cat_name(fm.get("category", "")), "keywords": ", ".join(fm.get("tags") or []), "wordCount": words,
                  "isPartOf": {"@id": f"{URL}/blog/#blog"}}
            rt = re.match(r"(\d+)", str(fm.get("read_time", "")))
            if rt:
                bp["timeRequired"] = f"PT{rt.group(1)}M"
            g.append(bp)
            wp["@type"] = "WebPage"
        if fm["_kind"] == "blog":
            wp["@type"] = "CollectionPage"
            g.append({"@type": "Blog", "@id": full + "#blog", "name": "The Buy Zebra Blinds journal", "url": full, "publisher": ORG,
                      "inLanguage": "en-IN", "blogPost": [{"@type": "BlogPosting", "headline": f["h1"][:110], "url": URL + f["url"],
                                                          "datePublished": str(f.get("published"))} for f in POSTS[:20]]})
        if fm["_kind"] == "category":
            items = [f for f in POSTS if f.get("category") == u.rstrip("/").split("/")[-1]]
            g.append({"@type": "ItemList", "@id": full + "#posts", "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "url": URL + f["url"], "name": f["h1"]} for i, f in enumerate(items)]})
            wp["mainEntity"] = {"@id": full + "#posts"}
        if "Dataset" in kinds:
            g.append({"@type": "Dataset", "@id": f"{URL}/light-atlas/#dataset", "name": "Buy Zebra Blinds Light Atlas 2027",
                      "description": ("Sun-path figures computed for 264 cities and towns in Kerala, Tamil Nadu and Karnataka: 2027 zero shadow "
                                      "days and times, when the April afternoon sun drops below 30 degrees, how far direct sun reaches into a room, "
                                      "solstice sunrise and sunset, and the number of days the midday sun stands in the northern sky."),
                      "url": f"{URL}/light-atlas/", "creator": ORG, "publisher": ORG,
                      "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True,
                      "temporalCoverage": "2027", "spatialCoverage": [{"@type": "Place", "name": s} for s in ("Kerala", "Tamil Nadu", "Karnataka")],
                      "variableMeasured": ["zero shadow day", "sun altitude", "sunrise", "sunset", "sun reach into a room"],
                      "keywords": ["zero shadow day", "sun path", "solar geometry", "South India", "Light Atlas"],
                      "distribution": {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{URL}/data/light-atlas-2027.csv"}})
        if "Article" in kinds and fm["_kind"] != "post":
            g.append({"@type": "Article", "@id": full + "#article", "headline": fm["h1"][:110], "description": fm.get("meta_description", ""),
                      "mainEntityOfPage": {"@id": full + "#webpage"}, "author": ORG, "publisher": ORG, "inLanguage": "en-IN",
                      "dateModified": str(fm.get("updated") or TODAY), "image": OG_IMG})
        if "HowTo" in kinds:
            steps = re.findall(r'<h3 id="([^"]*)">\s*(\d+)\.\s*(.*?)</h3>(.*?)(?=<h[23]|$)', body_html, re.S)
            if steps:
                g.append({"@type": "HowTo", "@id": full + "#howto", "name": fm["h1"], "description": fm.get("meta_description", ""),
                          "step": [{"@type": "HowToStep", "position": int(n), "name": plain(t), "text": plain(b)[:500], "url": f"{full}#{hid}"}
                                   for hid, n, t, b in steps]})
        return json.dumps({"@context": "https://schema.org", "@graph": g}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    # ------------------------------------------------------------------ page assembly
    missing_links, cur_url, cur_form, page_has_form, page_has_tool = [], [""], [""], [False], [False]
    out_pages = []
    hero_icon = ic("sun")

    for u, fm in sorted(live.items()):
        cur_url[0], page_has_form[0], page_has_tool[0] = u, False, False
        body = resolve(fm["_body"])
        # split: hero (after the H1, before the first H2) and the rest
        body = re.sub(r"^# .*\n", "", body.lstrip(), count=1)
        parts = re.split(r"(?m)^(?=## )", body, maxsplit=1)
        hero_md, rest_md = parts[0], parts[1] if len(parts) > 1 else ""
        hero_lines = [l for l in hero_md.split("\n")]
        tag = ""
        for i, l in enumerate(hero_lines):
            s = l.strip()
            if not s:
                continue
            m = re.match(r"^(\*\*|\*)([^*].*?)\1$", s)
            if m:
                tag = m.group(2)
                hero_lines[i] = ""
            break
        hero_html = md_to_html(prep("\n".join(hero_lines)))
        # trust bar and CTA row move into the hero's own slots
        trust_html = ""
        if '<ul class="trust">' in hero_html:
            trust_html = re.search(r'<ul class="trust">.*?</ul>', hero_html, re.S).group(0)
            hero_html = hero_html.replace(trust_html, "")
        ctas = re.findall(r'<div class="p-ctarow">.*?</div>', hero_html, re.S)
        cta_html = ctas[0].replace('class="p-ctarow"', 'class="cta"') if ctas else ""
        for c in ctas:
            hero_html = hero_html.replace(c, "")
        chips = re.findall(r'<ul class="p-chips">.*?</ul>', hero_html, re.S)
        for c in chips:
            hero_html = hero_html.replace(c, "")
        tools_in_hero = re.findall(r'<(?:form|div) class="p-(?:form|tool)".*?</(?:form|div)>\s*(?=<|$)', hero_html, re.S)
        lead_html = hero_html
        extra_after_hero = ""
        m = re.search(r'(<div class="p-tool" data-pin-check>.*?</div></div>)', lead_html, re.S)
        if m:
            extra_after_hero = m.group(1)
            lead_html = lead_html.replace(m.group(1), "")
        # a form that sits in the opening lines goes to the top of the page body, on white
        form_first = ""
        m = re.search(r'(<form class="p-form".*?</form>)', lead_html, re.S)
        if m:
            form_first = m.group(1)
            lead_html = lead_html.replace(m.group(1), "")
        lead_html = lead_html.strip()

        # body and FAQ
        faq_md = ""
        mm = re.search(r"(?m)^## Frequently asked questions\s*$", rest_md)
        if mm:
            faq_md = rest_md[mm.end():]
            rest_md = rest_md[: mm.start()]
        body_html = form_first + md_to_html(prep(rest_md))
        faqs, end_cta = [], ""
        if faq_md:
            nxt = re.search(r"(?m)^## ", faq_md)
            after = ""
            if nxt:
                after, faq_md = faq_md[nxt.start():], faq_md[: nxt.start()]
            fh = md_to_html(prep(faq_md))
            ends = re.findall(r'<div class="p-ctarow">.*?</div>', fh, re.S)
            if ends:
                end_cta = ends[-1]
                for e_ in ends:
                    fh = fh.replace(e_, "")
            for q, a in re.findall(r"<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|$)", fh, re.S):
                faqs.append((plain(q), a.strip()))
            if after:
                body_html += md_to_html(prep(after))
        if not end_cta:
            ends = re.findall(r'<div class="p-ctarow">.*?</div>\s*$', body_html, re.S)
            if ends:
                end_cta = ends[-1]
                body_html = body_html[: body_html.rfind(end_cta)]

        # contents list for long reads
        h2s = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body_html)
        toc = ""
        if fm["_kind"] in ("post", "core", "product") and len(h2s) >= 4:
            toc = ('<nav class="p-toc" aria-label="On this page"><b>On this page</b><ol>' +
                   "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in h2s) +
                   ('<li><a href="#faq">Questions</a></li>' if faqs else "") + "</ol></nav>")

        # eyebrow and meta
        crumbs = chain(u)
        kind = fm["_kind"]
        if kind == "post":
            cat = fm.get("category", "")
            eyebrow = f'<a href="/blog/category/{cat}/">{E(cat_name(cat))}</a>' if f"/blog/category/{cat}/" in valid_urls else E(cat_name(cat))
        elif kind == "location":
            st = state_of(u)
            eyebrow = "Where we work" if u.strip("/").count("/") == 0 else f"Blinds in {E(st)}"
        elif kind == "category":
            eyebrow = '<a href="/blog/">The journal</a>'
        elif len(crumbs) > 2:
            eyebrow = E(short(crumbs[-2]))
        else:
            eyebrow = "Buy Zebra Blinds"
        meta = ""
        if kind == "post":
            pub = fmt_date(fm["published"])
            meta = (f'<p class="p-meta"><span>{E(fm.get("author") or "The Buy Zebra Blinds design team")}</span>'
                    f'<span><time datetime="{fm["published"]}">{pub}</time></span><span>{E(str(fm.get("read_time", "")))} read</span></p>')
        bc = ('<nav class="p-bc" aria-label="Breadcrumb"><ol>' + "".join(
            (f'<li><a href="{c}">{"Home" if c == "/" else E(short(c))}</a></li>' if c != u else f'<li aria-current="page">{E(short(c))}</li>')
            for c in crumbs) + "</ol></nav>")

        # town pages: today's sun for this town, filled in by the page script
        sun = ""
        lp = profiles.get(u)
        if kind == "location" and lp:
            town = short(u)
            sun = (f'<div class="p-sun" data-page-town="{lp["lat"]},{lp["lon"]}">{hero_icon}<p><b>{E(town)}</b> <span data-pt="when">on 15 April</span>: '
                   f'west-window glare from <b data-pt="glare">{E(lp["apr15"]["glare_starts"])}</b>, sunset <b data-pt="sunset">{E(lp["apr15"]["sunset"])}</b>.</p></div>')

        chips_html = chips[0] if chips else ""
        hero = (f'<section class="p-hero" aria-labelledby="h1">{MARK}<div class="in">{bc}<p class="eb">{eyebrow}</p>'
                f'<h1 id="h1">{E(fm["h1"])}</h1>' + (f'<p class="p-tag">{inline(tag)}</p>' if tag else "") + meta +
                (f'<div class="p-lead" id="page-summary">{lead_html}</div>' if lead_html else "") + chips_html + sun + cta_html + trust_html +
                f"{extra_after_hero}</div></section>")

        # related
        rel_urls = []
        for key in ("related_posts", "money_link", "location_link", "related"):
            v = fm.get(key)
            for x in (v if isinstance(v, list) else [v] if v else []):
                if x in valid_urls and x not in rel_urls and x != u:
                    rel_urls.append(x)
        if kind == "post" and len(rel_urls) < 3:
            for f in POSTS:
                if f.get("category") == fm.get("category") and f["url"] != u and f["url"] not in rel_urls:
                    rel_urls.append(f["url"])
                if len(rel_urls) >= 4:
                    break
        rel = ""
        if rel_urls:
            def lab(x):
                k = pages[x]["_kind"]
                return {"post": "Guide", "location": "Nearby" if kind == "location" else "Where we work", "product": "Blinds",
                        "category": "Topic"}.get(k, "Read next")
            title = "Nearby towns" if kind == "location" else "Read next"
            rel = (f'<section class="p-rel" aria-labelledby="rel-h"><div class="in"><h2 id="rel-h">{title}</h2><ul class="p-cards">' +
                   "".join(f'<li><a href="{x}"><small>{lab(x)}</small><b>{E(pages[x]["h1"])}</b><span>{E(desc(x, 120))}</span></a></li>'
                           for x in rel_urls[:6]) + "</ul></div></section>")

        faq_sec = ""
        if faqs:
            items = "".join(
                f'<details class="fq"{" open" if i == 0 else ""}><summary><h3>{E(q)}</h3>{ic("chev", "fq-ic")}</summary>'
                f'<div class="fq-a">{a}</div></details>' for i, (q, a) in enumerate(faqs))
            faq_sec = (f'<section class="sec p-faq" id="faq" aria-labelledby="faq-h"><div class="in fqw"><div class="fqw-h"><h2 id="faq-h">Frequently asked questions</h2>'
                       f'<p class="mut">Straight answers, as we would give them at your window.</p>{end_cta}</div><div class="fqs">{items}</div></div></section>')
        elif end_cta:
            body_html += end_cta

        grid_cls = "p-grid has-toc" if toc else "p-grid"
        main = (f'<main id="main">{hero}<div class="p-main"><div class="in"><div class="{grid_cls}">{toc}'
                f'<article class="p-body{" p-wide" if kind in ("blog", "category") or u in ("/light-atlas/", "/zero-shadow-day/", "/where-we-work/") else ""}">{body_html}</article>'
                f"</div></div></div>{faq_sec}{rel}</main>")

        # head
        title = fm["title"]
        robots = "noindex, follow" if u in NOINDEX else "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"
        og_type = "article" if kind == "post" else "website"
        head = [
            f'<title>{E(title)}</title>',
            f'<meta name="description" content="{E(fm.get("meta_description", ""))}">',
            f'<meta name="robots" content="{robots}">',
            f'<link rel="canonical" href="{URL}{u}">',
            '<meta name="theme-color" content="#FAF6F2">', '<meta name="color-scheme" content="light">',
            '<meta name="format-detection" content="telephone=no">',
            f'<meta property="og:type" content="{og_type}">', '<meta property="og:site_name" content="Buy Zebra Blinds">',
            f'<meta property="og:title" content="{E(fm["h1"] if len(fm["h1"]) < 70 else title)}">',
            f'<meta property="og:description" content="{E(fm.get("meta_description", ""))}">',
            f'<meta property="og:url" content="{URL}{u}">', f'<meta property="og:image" content="{OG_IMG}">',
            '<meta property="og:image:type" content="image/jpeg">', '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">',
            '<meta property="og:image:alt" content="Buy Zebra Blinds: blinds made for South Indian light.">',
            '<meta property="og:locale" content="en_IN">', '<meta name="twitter:card" content="summary_large_image">',
            f'<meta name="twitter:title" content="{E(title)}">', f'<meta name="twitter:description" content="{E(fm.get("meta_description", ""))}">',
            f'<meta name="twitter:image" content="{OG_IMG}">',
        ]
        if kind == "post":
            head += [f'<meta property="article:published_time" content="{fm["published"]}">',
                     f'<meta property="article:modified_time" content="{fm.get("updated") or fm["published"]}">',
                     f'<meta property="article:section" content="{E(cat_name(fm.get("category", "")))}">']
            head += [f'<meta property="article:tag" content="{E(t)}">' for t in (fm.get("tags") or [])[:6]]
        if kind == "location" and lp:
            region = {"kerala": "IN-KL", "tamil-nadu": "IN-TN", "karnataka": "IN-KA"}[u.strip("/").split("/")[0]]
            head += [f'<meta name="geo.region" content="{region}">', f'<meta name="geo.placename" content="{E(short(u))}, {E(state_of(u))}, India">',
                     f'<meta name="geo.position" content="{lp["lat"]};{lp["lon"]}">', f'<meta name="ICBM" content="{lp["lat"]}, {lp["lon"]}">']
        elif kind == "location":
            region = {"kerala": "IN-KL", "tamil-nadu": "IN-TN", "karnataka": "IN-KA"}[u.strip("/").split("/")[0]]
            head += [f'<meta name="geo.region" content="{region}">', f'<meta name="geo.placename" content="{E(state_of(u))}, India">']
        head += [
            '<link rel="icon" href="/favicon.ico" sizes="32x32">', '<link rel="icon" href="/favicon.svg" type="image/svg+xml">',
            '<link rel="apple-touch-icon" href="/apple-touch-icon.png">', '<link rel="manifest" href="/site.webmanifest">',
            '<link rel="alternate" type="text/plain" title="LLMs.txt" href="/llms.txt">',
            '<link rel="alternate" type="text/plain" title="LLMs-full.txt" href="/llms-full.txt">',
            '<link rel="sitemap" type="application/xml" title="Sitemap" href="/sitemap.xml">',
            '<link rel="preload" href="/assets/fonts/manrope-latin.woff2" as="font" type="font/woff2" crossorigin>',
            f'<link rel="stylesheet" href="{CSS_URL}">',
        ]
        scripts = f'<script src="{app_js}" defer></script>'
        if page_has_form[0] or page_has_tool[0] or "data-light-check" in body_html:
            scripts += f'<script src="{TOOLS_URL}" defer></script>'
        if page_has_form[0] and TS_KEY:
            scripts += '<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>'
        ld = graph(fm, faqs, body_html)
        page = ("<!DOCTYPE html>\n" f'<html lang="en-IN" dir="ltr">\n<head>\n<meta charset="utf-8">\n{{{{CSP}}}}\n'
                '<meta name="viewport" content="width=device-width, initial-scale=1">\n' + "\n".join(head) + "\n" + gtm_head +
                f'\n<script type="application/ld+json">{ld}</script>\n</head>\n<body class="pg pg-{kind}">\n{gtm_body}\n{sprite_html}\n'
                f"{header}{main}\n{footer}{scripts}\n</body>\n</html>\n")
        out_pages.append((u, page, fm, faqs))

    return {"pages": out_pages, "missing_links": missing_links, "posts": POSTS, "all": pages, "live": live, "SD": SD,
            "short": short, "desc": desc, "plain": plain, "chain": chain, "NOINDEX": NOINDEX, "css_url": CSS_URL, "tools_url": TOOLS_URL}
