/**
 * POST /api/lead  (Cloudflare Pages Function)
 * Receives the site's forms, checks where they come from, verifies Turnstile when it is configured, validates every
 * field against an allowlist and forwards the request by email. Stores nothing. Logs no personal data. Accepts no files.
 *
 *   kind=consultation   name, phone, pin, mode (video | home), time; optional windows, rooms
 *   kind=samples        name, phone, pin, address, city; optional fabrics (0 to 8 fabric codes)
 *   kind=fitting_call   name, phone, pin, time; optional order reference
 *   kind=project        name, phone, email, company, city, project_type, units; optional month, notes
 *   kind=trade          name, phone, email, company, city, work_type; optional notes
 *   kind=export         name, phone (international), email, company, country, project_type, units; optional month, standards, notes
 *   kind=contact        name, phone, pin, topic, message
 *
 * Delivery, in this order (Cloudflare Pages > Settings > Variables and bindings):
 *   MAILER             service binding to the bzb-mailer Worker (Cloudflare Email Routing, no keys needed), or
 *   MAIL_API_URL + MAIL_API_KEY (secret) + LEAD_TO + LEAD_FROM for a transactional mail provider.
 *   Neither set: the form answers 503 and the page says the forms are not switched on yet.
 * TURNSTILE_SECRET (secret) switches on the Turnstile check. ALLOWED_ORIGINS overrides the two allowed origins.
 * Abuse limits also run before this code: a Cloudflare rate-limiting rule on /api/*.
 */
import team from "../../data/team-pins.json"; // { "prefixes": { "682": "Kochi", ... } }

const MAX_BODY = 8192; // a Turnstile token can be up to 2 KB; the longest text field is 1,000 characters
const ORIGINS = ["https://buyzebrablinds.in", "https://www.buyzebrablinds.in"];
const KINDS = {
  consultation: "consultation request",
  samples: "sample order",
  second_look: "Second Look request",
  fitting_call: "fitting call request",
  project: "projects enquiry",
  trade: "trade account request",
  export: "export enquiry",
  contact: "contact message",
};
const PROJECT_TYPES = new Set(["hotel", "office", "hospital", "school", "residential", "other"]);
const WORK_TYPES = new Set(["residential", "hospitality", "commercial", "healthcare", "other"]);
const TOPICS = new Set(["new_blinds", "curtains", "project", "warranty", "other"]);
const MODES = new Set(["video", "home"]);
const TIMES = new Set(["morning", "afternoon", "evening", "weekend", "any"]);
const RE = {
  name: /^[\p{L}][\p{L} .'’]{1,79}$/u,
  phone: /^(?:\+?91[\s-]?)?[6-9]\d{9}$/,
  intlPhone: /^\+[1-9]\d{7,14}$/, // export enquiries only, E.164 format
  pin: /^[1-9]\d{5}$/,
  page: /^\/[a-z0-9\-\/]{0,120}$/,
  rooms: /^[\p{L} ,]{0,120}$/u,
  windows: /^[1-9]\d?$/,
  address: /^[\p{L}\p{N} ,.'’\/#()&-]{5,160}$/u,
  city: /^[\p{L} .'’-]{2,60}$/u,
  fabric: /^[A-Z]{2,4}-\d{2,4}$/,
  order: /^BZB-\d{4,8}$/,
  email: /^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})*\.[A-Za-z]{2,24}$/,
  company: /^[\p{L}\p{N} &.,'’()\/-]{2,100}$/u,
  country: /^[\p{L} .'’-]{2,60}$/u,
  units: /^[1-9]\d{0,4}$/,
  month: /^20\d{2}-(0[1-9]|1[0-2])$/,
  standards: /^[\p{L}\p{N} ,.\/()&-]{0,200}$/u,
  text: /^[\p{L}\p{N}\p{Zs},.;:!?'’"()&@#%+\/\n₹-]{0,1000}$/u,
};

// Headers sent with every answer: never cached, never indexed, never framed, never sniffed, never read by
// another site, and nothing in the body can run even if a browser were tricked into rendering it.
const SAFE = {
  "cache-control": "no-store",
  "content-security-policy": "default-src 'none'; frame-ancestors 'none'",
  "cross-origin-resource-policy": "same-origin",
  "referrer-policy": "no-referrer",
  "x-content-type-options": "nosniff",
  "x-frame-options": "DENY",
  "x-robots-tag": "noindex, nofollow",
};

const json = (status, body) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json; charset=utf-8", ...SAFE } });

// Remove control characters (blocks header and log injection), collapse spaces, trim, cap length.
const clean = (v, max) =>
  typeof v === "string" ? v.replace(/[\u0000-\u001F\u007F]/g, " ").replace(/\s+/g, " ").trim().slice(0, max) : "";

const escapeHtml = (s) =>
  s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export async function onRequestPost({ request, env }) {
  // 1. Our own pages only
  const allowed = env.ALLOWED_ORIGINS ? String(env.ALLOWED_ORIGINS).split(",").map((s) => s.trim()) : ORIGINS;
  if (!allowed.includes(request.headers.get("origin") || "")) return json(403, { ok: false });

  // 2. Small JSON posts only. No multipart, so no files. A length is required.
  const type = request.headers.get("content-type") || "";
  if (!type.startsWith("application/json")) return json(415, { ok: false });
  const declared = request.headers.get("content-length");
  if (declared !== null && (!/^\d{1,5}$/.test(declared) || Number(declared) > MAX_BODY)) return json(413, { ok: false });
  let raw;
  try {
    raw = await request.text();
  } catch {
    return json(400, { ok: false });
  }
  if (new TextEncoder().encode(raw).length > MAX_BODY) return json(413, { ok: false });
  let data;
  try {
    data = JSON.parse(raw);
  } catch {
    return json(400, { ok: false });
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) return json(400, { ok: false });
  const form = { get: (k) => (Object.hasOwn(data, k) && (typeof data[k] === "string" || typeof data[k] === "number") ? String(data[k]) : null) };

  // 3. Honeypot and timing: real people never fill the hidden "website" field, and take more than 3 seconds
  if (clean(form.get("website"), 200)) return json(200, { ok: true });
  if (Number(form.get("t") || 0) < 3) return json(200, { ok: true });

  // 4. Turnstile, verified server side, when it is configured
  if (env.TURNSTILE_SECRET) {
    const token = clean(form.get("turnstile"), 2048);
    if (!token) return json(400, { ok: false, code: "verify" });
    let outcome = {};
    try {
      const verify = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
        method: "POST",
        body: new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: token, remoteip: request.headers.get("cf-connecting-ip") || "" }),
        signal: AbortSignal.timeout(5000),
      });
      outcome = await verify.json();
    } catch {
      return json(503, { ok: false, code: "verify" });
    }
    if (!outcome.success) return json(400, { ok: false, code: "verify" });
  }

  // 5. Validate every field against an allowlist
  const kind = clean(form.get("kind"), 20);
  if (!Object.hasOwn(KINDS, kind) || kind === "second_look") return json(422, { ok: false, code: "field", field: "kind" });

  const f = {
    name: clean(form.get("name"), 80),
    phone: clean(form.get("phone"), 20).replace(/[\s-]/g, ""),
    pin: clean(form.get("pin"), 6),
    page: clean(form.get("page"), 121),
    consent: form.get("consent") === "yes",
    mode: clean(form.get("mode"), 8).toLowerCase(),
    time: clean(form.get("time"), 12).toLowerCase(),
    windows: clean(form.get("windows"), 2),
    rooms: clean(form.get("rooms"), 120),
    address: clean(form.get("address"), 160),
    city: clean(form.get("city"), 60),
    fabrics: clean(form.get("fabrics"), 120).toUpperCase().replace(/\s+/g, ","),
    order: clean(form.get("order"), 12).toUpperCase(),
    email: clean(form.get("email"), 254),
    company: clean(form.get("company"), 100),
    country: clean(form.get("country"), 60),
    project_type: clean(form.get("project_type"), 20).toLowerCase(),
    work_type: clean(form.get("work_type"), 20).toLowerCase(),
    topic: clean(form.get("topic"), 20).toLowerCase(),
    units: clean(form.get("units"), 5),
    month: clean(form.get("month"), 7),
    standards: clean(form.get("standards"), 200),
    // Free text keeps line breaks but loses every other control character
    notes: typeof form.get("notes") === "string" ? form.get("notes").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0009\u000B-\u001F\u007F]/g, " ").trim().slice(0, 1000) : "",
    message: typeof form.get("message") === "string" ? form.get("message").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0009\u000B-\u001F\u007F]/g, " ").trim().slice(0, 1000) : "",
  };
  const needsPin = ["consultation", "samples", "second_look", "fitting_call", "contact"].includes(kind);
  const errors = [];
  if (!RE.name.test(f.name)) errors.push("name");
  if (!RE.phone.test(f.phone) && !(kind === "export" && RE.intlPhone.test(f.phone))) errors.push("phone");
  if (needsPin && !RE.pin.test(f.pin)) errors.push("pin");
  if (!needsPin && f.pin && !RE.pin.test(f.pin)) f.pin = "";
  if (f.page && !RE.page.test(f.page)) f.page = "";
  if (f.rooms && !RE.rooms.test(f.rooms)) errors.push("rooms");

  const rows = [["Request", KINDS[kind]], ["Name", f.name], ["Phone", f.phone], ["PIN code", f.pin || "not given"]];
  let note = "";

  if (kind === "consultation") {
    if (!MODES.has(f.mode)) errors.push("mode");
    if (!TIMES.has(f.time)) errors.push("time");
    if (f.windows && !RE.windows.test(f.windows)) errors.push("windows");
    // A home visit is only booked where we have our own team; anything else becomes a video consultation.
    const prefix = f.pin.slice(0, 3);
    const area = Object.hasOwn(team.prefixes, prefix) ? team.prefixes[prefix] : undefined;
    if (f.mode === "home" && !area) {
      f.mode = "video";
      note = "Home visit asked for outside a team area; offer video.";
    }
    rows.push(["Consultation", f.mode], ["Team area", area || "none"], ["Preferred time", f.time],
              ["Windows", f.windows || "not given"], ["Rooms", f.rooms || "not given"]);
  }
  if (kind === "samples") {
    const codes = f.fabrics.split(",").map((s) => s.trim()).filter(Boolean);
    if (!RE.address.test(f.address)) errors.push("address");
    if (!RE.city.test(f.city)) errors.push("city");
    if (codes.length > 8 || !codes.every((c) => RE.fabric.test(c))) errors.push("fabrics");
    rows.push(["Address", f.address], ["Town or city", f.city], ["Fabrics", codes.join(", ") || "to choose with us"]);
  }
  if (kind === "second_look") {
    if (!RE.windows.test(f.windows)) errors.push("windows");
    rows.push(["Windows", f.windows], ["Rooms", f.rooms || "not given"]);
  }
  if (kind === "fitting_call") {
    if (!TIMES.has(f.time)) errors.push("time");
    if (f.order && !RE.order.test(f.order)) errors.push("order");
    rows.push(["Preferred time", f.time], ["Order", f.order || "not given"]);
  }
  if (kind === "project" || kind === "export") {
    if (!RE.email.test(f.email)) errors.push("email");
    if (!RE.company.test(f.company)) errors.push("company");
    if (!PROJECT_TYPES.has(f.project_type)) errors.push("project_type");
    if (!RE.units.test(f.units)) errors.push("units");
    if (f.month && !RE.month.test(f.month)) errors.push("month");
    if (f.notes && !RE.text.test(f.notes)) errors.push("notes");
    if (kind === "project") {
      if (!RE.city.test(f.city)) errors.push("city");
      rows.push(["Email", f.email], ["Company", f.company], ["City", f.city]);
    } else {
      if (!RE.country.test(f.country)) errors.push("country");
      if (f.standards && !RE.standards.test(f.standards)) errors.push("standards");
      rows.push(["Email", f.email], ["Company", f.company], ["Country", f.country], ["Standards", f.standards || "not given"]);
    }
    rows.push(["Project type", f.project_type], ["Windows or blinds", f.units], ["Target month", f.month || "not given"], ["Notes", f.notes || "none"]);
  }
  if (kind === "trade") {
    if (!RE.email.test(f.email)) errors.push("email");
    if (!RE.company.test(f.company)) errors.push("company");
    if (!RE.city.test(f.city)) errors.push("city");
    if (!WORK_TYPES.has(f.work_type)) errors.push("work_type");
    if (f.notes && !RE.text.test(f.notes)) errors.push("notes");
    rows.push(["Email", f.email], ["Studio or firm", f.company], ["City", f.city], ["Type of work", f.work_type], ["Notes", f.notes || "none"]);
  }
  if (kind === "contact") {
    if (!TOPICS.has(f.topic)) errors.push("topic");
    if (!f.message || !RE.text.test(f.message)) errors.push("message");
    rows.push(["Topic", f.topic], ["Message", f.message]);
  }
  if (errors.length) return json(422, { ok: false, code: "field", field: errors[0] });

  rows.push(["Page", f.page || "not given"], ["Marketing consent", f.consent ? "yes" : "no"]);
  if (note) rows.push(["Note", note]);

  // 6. Forward by email. Every value is escaped; the subject carries only allowlisted text and digits.
  const subject = `New ${KINDS[kind]}${f.pin ? `, PIN ${f.pin}` : ""}`;
  const text = rows.map(([k, v]) => `${k}: ${String(v)}`).join("\n");
  const html =
    "<table>" + rows.map(([k, v]) => `<tr><th align="left">${k}</th><td>${escapeHtml(String(v)).replace(/\n/g, "<br>")}</td></tr>`).join("") + "</table>";
  const replyTo = RE.email.test(f.email) ? f.email : "";

  let sent;
  try {
    if (env.MAILER && typeof env.MAILER.fetch === "function") {
      sent = await env.MAILER.fetch("https://mailer.internal/send", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ subject, text, html, replyTo }),
        signal: AbortSignal.timeout(8000),
      });
    } else if (env.MAIL_API_URL && env.MAIL_API_KEY && env.LEAD_TO && env.LEAD_FROM) {
      sent = await fetch(env.MAIL_API_URL, {
        method: "POST",
        headers: { authorization: `Bearer ${env.MAIL_API_KEY}`, "content-type": "application/json" },
        body: JSON.stringify({ from: env.LEAD_FROM, to: [env.LEAD_TO], subject, html, text, ...(replyTo ? { reply_to: replyTo } : {}) }),
        signal: AbortSignal.timeout(8000),
      });
    } else {
      return json(503, { ok: false, code: "not_connected" });
    }
  } catch {
    return json(502, { ok: false, code: "send" });
  }
  if (!sent.ok) return json(502, { ok: false, code: "send" });

  return json(200, { ok: true, mode: kind === "consultation" ? f.mode : undefined });
}

// Every other method (GET, HEAD, OPTIONS, PUT, PATCH, DELETE and the rest) is refused. There is no CORS
// preflight answer, so no other website can call this endpoint from a visitor's browser.
export const onRequest = () => new Response(null, { status: 405, headers: { allow: "POST", ...SAFE } });
