# Buy Zebra Blinds website (buyzebrablinds.in)

The complete website: 408 pages, built as static HTML by `tools/build.py` and served by Cloudflare Pages
from this repository, with two small Pages Functions for the forms and the "your town" estimate.

| What | Count |
|---|---|
| Homepage | 1 |
| Core pages (about, pricing, DIY, consultation, samples, trade, export, Journal home, legal and the rest) | 40 |
| Blinds, shutters, outdoor and curtain pages | 31 |
| Location pages: 3 states and 264 towns (Kerala 68, Tamil Nadu 108, Karnataka 88) | 267 |
| Journal: 55 posts and 10 category hubs | 65 |
| Language homepages: Malayalam, Tamil, Kannada and Hindi | 4 |
| In the sitemaps (everything above except the thank-you page) | 407 |


## What is in here

| Folder or file | What it is |
|---|---|
| `site/` | The finished website. Cloudflare Pages serves this folder as it is; there is no build step on Cloudflare. |
| `functions/api/lead.js` | Form handler: checks, cleans and forwards each enquiry by email. Stores nothing. |
| `functions/api/near.js` | Finds the visitor's nearest town from Cloudflare's location estimate. No redirects, nothing stored. |
| `content/` | The source of every page: Markdown with front matter (core, products, locations, blog). |
| `src/` | Templates, CSS, JavaScript, fonts, icons, `_headers`, `robots.txt`, `security.txt` and `site.config.json`. |
| `data/` | Towns with coordinates, Light Atlas figures (`light-atlas-2027.csv`), team PIN prefixes, site data. |
| `tools/` | `build.py` (the build), `pages.py` (inner pages), `lang.py` (language homepages), `seo_files.py` (sitemaps, llms files, 404), `assets.py` (logos and icons). |
| `workers/bzb-mailer/` | The small Worker that sends form enquiries to the inbox (deployed separately, no public address). |


## Rebuilding

    python3 tools/build.py

Then commit and push: Cloudflare publishes `main` within a minute or two, and every other branch gets a
private preview address that search engines are told not to index.

The build stops if anything is wrong: a long or short dash anywhere, an unfilled `{{placeholder}}`, a
broken internal link, invalid JSON-LD, or a leftover editing marker. It also lists the settings in
`src/site.config.json` that are still empty.

To add a blog post, put a new Markdown file in `content/blog/` with the same front matter as the others,
rebuild and push. It appears in the Journal, its category hub, the sitemap, `llms.txt` and
`llms-full.txt` by itself.


## Cloudflare set-up

| Setting | Value |
|---|---|
| Pages project | `buyzebrablinds`, connected to this repository, production branch `main` |
| Build command / output | none / `site` (Functions are read from the root `functions/` folder) |
| Custom domains | `buyzebrablinds.in`; `www` redirects to it with a 301 |
| Environment | `TURNSTILE_SECRET` (secret), service binding `MAILER` to the `bzb-mailer` Worker |
| SSL/TLS | Full (strict), Always Use HTTPS, TLS 1.2 minimum; HSTS is sent by `_headers` |
| Bots | "Block AI bots" off and "Managed robots.txt" off, so our own `robots.txt` is the only one served |
| WAF | Custom rule refusing archive crawlers (Internet Archive, Wayback, Heritrix, Archive-It and similar) by user agent |
| Rate limiting | `/api/` limited per visitor IP |
| Email inbox | hello@buyzebrablinds.in at Mailbux (MX `my.mailbux.com`, SPF `include:msg25.com`) |
| Form email | Cloudflare Email Sending from website@buyzebrablinds.in, through the `bzb-mailer` Worker, to hello@ only |
| Turnstile | Widget "Buy Zebra Blinds forms" (managed, invisible to most people) |

Once the site has run cleanly for a few weeks, the domain can be submitted at hstspreload.org.

This repository uses SHA-256 object IDs (GitHub's public preview from December 2026), so commit IDs are 64
characters long. Cloudflare Pages builds from it normally. Use Git 2.41 or newer to clone it.


## Security

- Content Security Policy with `default-src 'none'`, no `unsafe-inline` and no `unsafe-eval`. The one
  inline script (Google Tag Manager's loader) and the homepage's one style block are allowed by SHA-256
  hash, computed at every build; every other page uses the shared stylesheet. Sent as a header and
  repeated in a meta tag.
- `frame-ancestors 'none'` and `X-Frame-Options: DENY`, `base-uri 'none'`, `form-action 'self'`,
  `object-src 'none'`, HSTS with preload, `nosniff`, strict referrer policy, COOP and CORP, and a
  Permissions-Policy that allows only location and the compass sensors on this site.
- No script builds HTML from strings: no `innerHTML`, no `eval`. Everything from storage, the network or
  the visitor is validated and written as text, and navigation only goes to town pages on our own list.
- `/api/lead` accepts only same-site JSON POSTs of up to 8 KB: an origin allowlist, a strict allowlist for
  every field, a hidden honeypot, a minimum fill time, Cloudflare Turnstile, and a per-IP rate limit at
  the edge. Values are cleaned of control characters and escaped before they reach an email. No CORS, no
  other methods, no storage.
- The mail Worker can send only to the one verified inbox, has no public address, and logs no enquiry.
- No third-party scripts other than Google Tag Manager (Consent Mode v2, everything denied until the
  visitor allows it), no cookies of our own, no runtime dependencies, and a `security.txt` contact.
- GitHub: keep two-factor sign-in on, protect `main` (no force pushes), and keep secret scanning on.
  No secret is ever stored in this repository.


## Search, answer engines and AI

- Every page: unique title and description, canonical, Open Graph and Twitter cards, one H1, breadcrumbs,
  and one JSON-LD graph (Organization, WebSite, WebPage and BreadcrumbList, plus Service, FAQPage,
  BlogPosting, Blog, CollectionPage, Dataset, HowTo or Article where they fit). FAQ answers in the schema
  are the same words shown on the page.
- Location pages carry the town's coordinates, its own Light Profile (when glare starts, how far the
  5 pm sun reaches into a west room, zero shadow days) and Service schema with the area served.
- `sitemap.xml` is an index of three sitemaps (pages, places, journal). `robots.txt` welcomes every search
  engine and AI crawler by name and turns away archive crawlers. `llms.txt` lists every page with a short
  summary; `llms-full.txt` holds the full text of the site in Markdown.
- The Light Atlas is published as an open dataset (CSV, CC BY 4.0) at `/data/light-atlas-2027.csv`.
- hreflang links the English homepage and the four language homepages; inner pages are English only.


## Still to fill in (`src/site.config.json`, then rebuild)

- `phone_display`, `phone_e164`, `whatsapp_e164`: the phone button and every WhatsApp link switch on by
  themselves. Until then those links go to the contact page.
- `hours`, `same_as` (social profiles, for the Organization schema).
- `projects` and `reviews`: real installations and real customer reviews only. The sections and the
  Projects page appear once there are entries, and never before.
- Legal details for the Privacy and Terms pages (registered name and address, grievance officer). The
  pages use safe fallbacks until then, and should be read by a lawyer before they are relied on.
- The four language homepages should be checked by native speakers.
