"""Site-wide files for search and answer engines: sitemap index and child sitemaps, llms.txt, llms-full.txt,
the Light Atlas CSV, and the 404 page."""
import datetime as dt
import html
import re
import shutil

E = html.escape


def write_all(ctx, built, home, extra=()):
    ROOT, URL = ctx["ROOT"], ctx["URL"]
    OUT = ROOT / "site"
    live, pages, short, desc = built["live"], built["all"], built["short"], built["desc"]
    today = dt.date.today().isoformat()

    # ------------------------------------------------------------ sitemaps
    groups = {"pages": [("/", today)] + [(u, today) for u in extra], "places": [], "journal": []}
    for u, fm in sorted(live.items()):
        if u in built["NOINDEX"]:
            continue
        g = "places" if fm["_kind"] == "location" else "journal" if fm["_kind"] in ("post", "category", "blog") else "pages"
        groups[g].append((u, str(fm.get("updated") or fm.get("published") or today)))
    for g, rows in groups.items():
        body = "".join(f"<url><loc>{URL}{u}</loc><lastmod>{d}</lastmod></url>" for u, d in rows)
        (OUT / f"sitemap-{g}.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                              f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n')
    idx = "".join(f"<sitemap><loc>{URL}/sitemap-{g}.xml</loc><lastmod>{max(d for _, d in rows)}</lastmod></sitemap>"
                  for g, rows in groups.items())
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                     f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{idx}</sitemapindex>\n')
    total = sum(len(r) for r in groups.values())

    # ------------------------------------------------------------ Light Atlas data file
    (OUT / "data").mkdir(exist_ok=True)
    shutil.copy(ROOT / "data" / "light-atlas-2027.csv", OUT / "data" / "light-atlas-2027.csv")

    # ------------------------------------------------------------ llms.txt (llmstxt.org)
    base = (ROOT / "data" / "llms-base.txt").read_text()
    head = base.split("## Start here")[0].rstrip()
    def li(u, note=""):
        return f"- [{short(u) if u != '/' else 'Home'}]({URL}{u}){': ' + note if note else ''}"
    prods = sorted([u for u, f in live.items() if f["_kind"] == "product"], key=lambda u: short(u))
    hubs = [u for u in ("/blinds/", "/curtains/", "/shutters/", "/outdoor/", "/motorised-blinds/", "/rooms/") if u in live]
    states = [u for u in ("/kerala/", "/tamil-nadu/", "/karnataka/") if u in live]
    posts = built["posts"]
    lines = [head, "",
             "## Start here",
             li("/", "what we make, and the two ways to buy"),
             li("/diy/", "the Light Check, samples, the specialist check of every measurement, and fitting help"),
             li("/diy/measure/", "how to measure a window for a made-to-measure blind"),
             li("/diy/fit/", "fitting a blind yourself"),
             li("/design-consultation/", "free consultation by video anywhere, or at home in our team cities"),
             li("/about/", "the family, the factory and the standard"),
             li("/warranty/", "the five-year warranty, from the maker"),
             li("/faq/", "answers to the questions we are asked most"),
             "", "## Blinds, curtains and shutters"] + [li(u, desc(u, 110)) for u in hubs + prods] + [
             "", "## Original data",
             li("/light-atlas/", "sun-path figures for 264 South Indian towns, free under CC BY 4.0"),
             li("/zero-shadow-day/", "2027 zero shadow day dates and times for every town"),
             f"- [Light Atlas CSV]({URL}/data/light-atlas-2027.csv): every figure for every town, one row per town",
             "", "## Where we work"] + [li(u, desc(u, 110)) for u in states] + [
             li("/where-we-work/", "every town we serve, and the cities with our own team"),
             "", "## For business"] + [li(u, desc(u, 100)) for u in ("/commercial/", "/commercial/hotels/", "/commercial/offices/", "/commercial/hospitals/", "/commercial/schools/", "/commercial/developers/", "/trade/", "/export/", "/from-abroad/") if u in live] + [
             "", "## Guides"] + [li("/blog/", f"{len(posts)} guides on light, heat, damp and buying well")] + [
             f"- [{p['h1']}]({URL}{p['url']})" for p in posts] + [
             "", "## Optional",
             f"- [Every town page]({URL}/sitemap-places.xml): {len(groups['places'])} pages, one for each town, with its own sun figures",
             f"- [Full text of the site]({URL}/llms-full.txt)",
             li("/privacy/"), li("/terms/"), li("/contact/", "how to reach us"),
             f"- [Malayalam]({URL}/ml/), [Tamil]({URL}/ta/), [Kannada]({URL}/kn/), [Hindi]({URL}/hi/): an introduction in each language", ""]
    llms = "\n".join(lines)
    llms = re.sub(r"\]\(https://buyzebrablinds\.in/data/", f"]({URL}/data/", llms)
    (OUT / "llms.txt").write_text(llms)

    # ------------------------------------------------------------ llms-full.txt: every page as plain Markdown
    def clean_md(fm):
        b = fm["_body"]
        b = re.sub(r"<!--OPT [\w.]+-->.*?<!--/OPT-->", "", b, flags=re.S)
        b = re.sub(r"(?m)^\[(IMAGE|FORM):.*\]$\n?", "", b)
        b = re.sub(r"(?m)^\{\{>.*\}\}$\n?", "", b)
        b = re.sub(r"(?m)^.*\u00b7.*\]\(.*$\n?", "", b)            # call-to-action rows
        b = re.sub(r"\{\{[\w.]+\}\}", "", b)
        b = re.sub(r"(?m)^---$\n?", "", b)
        b = re.sub(r"\]\(/", f"]({URL}/", b)
        b = re.sub(r"\n{3,}", "\n\n", b).strip()
        return b
    full = [f"# Buy Zebra Blinds: full text of buyzebrablinds.in\n\n> Every public page of the site as plain Markdown, "
            f"generated on {today}. Summary and links: {URL}/llms.txt\n"]
    order = sorted(live.items(), key=lambda kv: ({"core": 0, "product": 1, "blog": 2, "category": 3, "post": 4, "location": 5}[kv[1]["_kind"]], kv[0]))
    for u, fm in order:
        if u in built["NOINDEX"]:
            continue
        body = clean_md(fm)
        body = re.sub(r"(?m)^# .*$", "", body, count=1).strip()
        full.append(f"\n\n---\n\n# {fm['h1']}\n\nURL: {URL}{u}\n\n{fm.get('meta_description', '')}\n\n{body}")
    (OUT / "llms-full.txt").write_text("".join(full) + "\n")

    # ------------------------------------------------------------ 404 page, built on a real page's shell
    shell = (OUT / "about" / "index.html").read_text()
    main404 = ('<main id="main"><section class="p-hero p-404" aria-labelledby="h1"><div class="in">'
               '<p class="eb">Page not found</p><h1 id="h1">This window doesn\'t open</h1>'
               '<p class="big">The page you asked for isn\'t here. It may have moved, or the address may have a typo. '
               'These will get you back to the light:</p>'
               '<div class="cta"><a class="btn btn-p" href="/">Home</a><a class="btn btn-o" href="/blinds/">All blinds</a>'
               '<a class="btn btn-o" href="/where-we-work/">Where we work</a><a class="btn btn-o" href="/blog/">The journal</a></div>'
               '</div></section></main>')
    p404 = re.sub(r'<main id="main">.*</main>', main404, shell, count=1, flags=re.S)
    p404 = re.sub(r"<title>.*?</title>", "<title>Page not found | Buy Zebra Blinds</title>", p404, count=1)
    p404 = re.sub(r'<meta name="robots" content="[^"]*">', '<meta name="robots" content="noindex, follow">', p404, count=1)
    p404 = re.sub(r'<link rel="canonical"[^>]*>\n?', "", p404, count=1)
    p404 = re.sub(r'<script type="application/ld\+json">.*?</script>\n?', "", p404, count=1, flags=re.S)
    p404 = re.sub(r'<meta (property|name)="(og|twitter):[^"]*" content="[^"]*">\n?', "", p404)
    (OUT / "404.html").write_text(p404)
    print(f"Sitemaps: {total} URLs ({', '.join(f'{g} {len(r)}' for g, r in groups.items())}); "
          f"llms.txt {len(llms):,} B; llms-full.txt {sum(len(x) for x in full):,} B")
