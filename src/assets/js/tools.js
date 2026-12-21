/*! Buy Zebra Blinds page tools: the forms, the Light Check and the PIN code checker. No third-party code, no eval,
 no HTML strings: everything from storage, the network or the visitor is validated and written as text. */
(function () {
  "use strict";

  var d = document, w = window;
  var TOWNS_URL = "__TOWNS__";
  var IST = 330, HEAD = 2.1;
  var STATES = { "kerala": "Kerala", "tamil-nadu": "Tamil Nadu", "karnataka": "Karnataka" };
  var URL_RE = /^\/(kerala|tamil-nadu|karnataka)\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/;
  var ALIAS = {
    cochin: "kochi", ernakulam: "kochi", trivandrum: "thiruvananthapuram", calicut: "kozhikode", bangalore: "bengaluru",
    mysore: "mysuru", mangalore: "mangaluru", madras: "chennai", trichy: "tiruchirappalli", tiruchi: "tiruchirappalli",
    tuticorin: "thoothukudi", trichur: "thrissur", quilon: "kollam", alleppey: "alappuzha", cannanore: "kannur",
    palghat: "palakkad", tellicherry: "thalassery", belgaum: "belagavi", gulbarga: "kalaburagi", bijapur: "vijayapura",
    shimoga: "shivamogga", bellary: "ballari", hubli: "hubballi", tumkur: "tumakuru", tanjore: "thanjavur",
    udhagamandalam: "ooty", ootacamund: "ooty", kodagu: "coorgkodagu", coorg: "coorgkodagu", hospet: "hosapete",
    chikmagalur: "chikkamagaluru", davangere: "davanagere", kumily: "thekkady", mamallapuram: "mahabalipuram",
    kanchi: "kanchipuram", gadag: "gadagbetageri", tiruvalla: "thiruvalla", kanniyakumari: "kanyakumari"
  };

  function $(s, c) { return (c || d).querySelector(s); }
  function $$(s, c) { return Array.prototype.slice.call((c || d).querySelectorAll(s)); }
  function on(el, ev, fn, opt) { if (el) el.addEventListener(ev, fn, opt || false); }
  function el(tag, cls, text) { var e = d.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); }
  function load(k) { try { return w.localStorage.getItem(k); } catch (e) { return null; } }
  function save(k, v) { try { if (v === null) w.localStorage.removeItem(k); else w.localStorage.setItem(k, v); } catch (e) { /* storage off */ } }
  function rad(x) { return x * Math.PI / 180; }
  function deg(x) { return x * 180 / Math.PI; }
  function norm(s) {
    s = String(s || "").toLowerCase();
    if (s.normalize) s = s.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    return s.replace(/[^a-z0-9]/g, "");
  }
  function num(x, a, b) { return typeof x === "number" && isFinite(x) && x >= a && x <= b; }
  function validTown(t) {
    return Array.isArray(t) && t.length === 8 && typeof t[0] === "string" && URL_RE.test(t[0]) && typeof t[1] === "string" &&
      t[1].length > 0 && t[1].length < 48 && num(t[2], 7, 19) && num(t[3], 73, 81) && num(t[4], 0, 200) &&
      Object.prototype.hasOwnProperty.call(STATES, t[7]);
  }
  var towns = [], townsP = null;
  function getTowns() {
    if (!townsP) {
      townsP = fetch(TOWNS_URL, { credentials: "same-origin" })
        .then(function (r) { return r.ok ? r.json() : []; })
        .then(function (a) { towns = Array.isArray(a) ? a.filter(validTown) : []; return towns; })
        .catch(function () { townsP = null; return towns; });
    }
    return townsP;
  }
  function find(url) { for (var i = 0; i < towns.length; i++) if (towns[i][0] === url) return towns[i]; return null; }
  function search(q) {
    var n = norm(q), out = [], targets = {};
    if (!n) return out;
    if (n.length >= 3) Object.keys(ALIAS).forEach(function (k) { if (k.indexOf(n) === 0) targets[ALIAS[k]] = 1; });
    towns.forEach(function (t) {
      var tn = norm(t[1]), i = tn.indexOf(n), s = null;
      if (targets[tn]) s = 0; else if (i === 0) s = 1; else if (i > 0) s = 2;
      if (s !== null) out.push([s, t]);
    });
    out.sort(function (a, b) { return a[0] - b[0] || (a[1][1] < b[1][1] ? -1 : 1); });
    return out.map(function (x) { return x[1]; });
  }
  function push(ev) { try { (w.dataLayer = w.dataLayer || []).push(ev); } catch (e) { /* analytics off */ } }

  /* ================================================================ forms */
  var PHONE_IN = /^(?:\+?91[\s-]?)?[6-9]\d{9}$/;
  var RULES = {
    name: [/^[\p{L}][\p{L} .'\u2019]{1,79}$/u, "Please write your name in letters, 2 to 80 characters."],
    phone: [PHONE_IN, "Please give a 10-digit Indian mobile number."],
    pin: [/^[1-9]\d{5}$/, "A PIN code has six digits and doesn't start with 0."],
    email: [/^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})*\.[A-Za-z]{2,24}$/, "Please check the email address."],
    city: [/^[\p{L} .'\u2019-]{2,60}$/u, "Please write the town or city in letters."],
    company: [/^[\p{L}\p{N} &.,'\u2019()\/-]{2,100}$/u, "Please check the company name."],
    country: [/^[\p{L} .'\u2019-]{2,60}$/u, "Please write the country in letters."],
    address: [/^[\p{L}\p{N} ,.'\u2019\/#()&-]{5,160}$/u, "Please write the full postal address."],
    units: [/^[1-9]\d{0,4}$/, "Please give a number."],
    windows: [/^[1-9]\d?$/, "Please give a number from 1 to 99."],
    rooms: [/^[\p{L} ,]{0,120}$/u, "Rooms in words, separated by commas."],
    fabrics: [/^(?:[A-Za-z]{2,4}-\d{2,4})(?:[ ,]+[A-Za-z]{2,4}-\d{2,4}){0,7}$/, "Fabric codes look like ZB-101. Up to eight, separated by commas."],
    order: [/^BZB-\d{4,8}$/i, "Order references look like BZB-12345."],
    standards: [/^[\p{L}\p{N} ,.\/-]{0,120}$/u, "Letters, numbers and commas only."],
    month: [/^\d{4}-\d{2}$/, "Please choose a month."]
  };
  function checkField(f, kind) {
    var v = (f.value || "").trim(), rule = RULES[f.name], msg = "";
    if (f.name === "phone" && kind === "export") rule = [/^\+[1-9][\d\s]{7,18}$/, "Please give the number with its country code, starting with +."];
    if (f.required && !v) msg = "Please fill this in.";
    else if (v && rule && !rule[0].test(f.name === "phone" && kind === "export" ? v : v.replace(/\s+/g, f.name === "phone" ? "" : " "))) msg = rule[1];
    else if (v && (f.name === "message" || f.name === "notes") && v.length > 1000) msg = "Please keep this under 1,000 characters.";
    else if (f.name === "message" && f.required && v.length < 5) msg = "A few more words, please.";
    f.setAttribute("aria-invalid", msg ? "true" : "false");
    var err = f.parentNode && $(".err", f.parentNode);
    if (err) err.textContent = msg;
    return !msg;
  }
  function setMsg(form, ok, text) {
    var m = $(".p-fmsg", form);
    if (!m) return;
    m.className = "p-fmsg " + (ok ? "ok" : "no");
    m.textContent = text;
    m.hidden = false;
  }
  $$("form[data-lead]").forEach(function (form) {
    var kind = form.getAttribute("data-lead"), started = Date.now(), busy = false;
    $$("input,select,textarea", form).forEach(function (f) {
      on(f, "blur", function () { if (f.name && f.type !== "hidden" && f.value) checkField(f, kind); });
      on(f, "focus", function () { if (!form.getAttribute("data-started")) { form.setAttribute("data-started", "1"); push({ event: "form_start", form_kind: kind }); } });
    });
    on(form, "submit", function (e) {
      e.preventDefault();
      if (busy) return;
      var fields = $$("input[name],select[name],textarea[name]", form).filter(function (f) { return f.type !== "hidden" && f.name !== "website" && f.name !== "consent" && f.name.indexOf("cf-") !== 0; });
      var bad = fields.filter(function (f) { return !checkField(f, kind); });
      if (bad.length) { bad[0].focus(); push({ event: "form_error", form_kind: kind, field: bad[0].name }); return; }
      var data = { kind: kind, page: w.location.pathname, t: Math.round((Date.now() - started) / 1000) };
      fields.forEach(function (f) { var v = f.value.trim(); if (v) data[f.name] = f.name === "phone" && kind !== "export" ? v.replace(/\s+/g, "") : v; });
      var c = $("input[name=consent]", form); if (c && c.checked) data.consent = "yes";
      var hp = $("input[name=website]", form); data.website = hp ? hp.value : "";
      var ts = $("input[name='cf-turnstile-response']", form); if (ts) data.turnstile = ts.value;
      var btn = $("button[type=submit]", form);
      busy = true; if (btn) btn.disabled = true;
      setMsg(form, true, "Sending\u2026");
      fetch("/api/lead", { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" }, body: JSON.stringify(data) })
        .then(function (r) { return r.json().catch(function () { return { ok: false }; }).then(function (j) { j.status = r.status; return j; }); })
        .then(function (j) {
          if (j && j.ok) {
            setMsg(form, true, "Thank you. We have your request, and a real person will reply soon, usually the same working day.");
            push({ event: "generate_lead", form_kind: kind });
            form.reset();
            $$("[aria-invalid]", form).forEach(function (f) { f.removeAttribute("aria-invalid"); });
          } else if (j && j.status === 503) {
            setMsg(form, false, "Sorry, our online forms aren't switched on yet. Please try again a little later.");
          } else if (j && j.code === "verify") {
            setMsg(form, false, "Please wait for the security check to finish, then send again.");
          } else if (j && j.code === "field" && j.field) {
            var f = $("[name='" + String(j.field).replace(/[^a-z_]/g, "") + "']", form);
            if (f) { f.setAttribute("aria-invalid", "true"); f.focus(); }
            setMsg(form, false, "Please check the highlighted answer and send again.");
          } else {
            setMsg(form, false, "Sorry, that didn't go through. Please try again in a minute.");
          }
          if (w.turnstile && typeof w.turnstile.reset === "function") { try { w.turnstile.reset(); } catch (er) { /* widget gone */ } }
        })
        .catch(function () { setMsg(form, false, "You seem to be offline. Please check your connection and send again."); })
        .then(function () { busy = false; if (btn) btn.disabled = false; });
    });
  });

  /* ================================================================ PIN code checker (Where we work) */
  var pc = $("[data-pin-check]");
  if (pc) {
    var pf = $("form", pc), pq = $("#pc-q", pc), pm = $("[data-pc-msg]", pc), pr = $("[data-pc-res]", pc);
    var TEAM_STATE = { "kerala": ["/kerala/thiruvananthapuram/", "/kerala/kochi/", "/kerala/kozhikode/"], "tamil-nadu": ["/tamil-nadu/chennai/", "/tamil-nadu/coimbatore/", "/tamil-nadu/madurai/"], "karnataka": ["/karnataka/bengaluru/", "/karnataka/mysuru/", "/karnataka/mangaluru/"] };
    var link = function (t, note) {
      var a = el("a"); a.href = t[0]; a.appendChild(d.createTextNode(t[1])); a.appendChild(el("span", null, note || STATES[t[7]])); return a;
    };
    var run = function (raw) {
      var v = String(raw || "").replace(/\s+/g, " ").trim(), digits = v.replace(/\s/g, "");
      clear(pr); pm.textContent = "";
      if (!v) { pm.textContent = "Type a six-digit PIN code or the name of your town."; return; }
      getTowns().then(function () {
        if (/^\d+$/.test(digits)) {
          if (!/^[1-9]\d{5}$/.test(digits)) { pm.textContent = "A PIN code has six digits and doesn't start with 0."; return; }
          var p2 = +digits.slice(0, 2), st = p2 >= 67 && p2 <= 69 ? "kerala" : p2 >= 60 && p2 <= 64 ? "tamil-nadu" : p2 >= 56 && p2 <= 59 ? "karnataka" : "";
          if (!st) { pm.textContent = "PIN code " + digits + " is outside Kerala, Tamil Nadu and Karnataka, where we work in this first stage. A video consultation still works from anywhere."; return; }
          pm.textContent = "PIN code " + digits + " is in " + STATES[st] + ". Every town we serve there gets the do-it-yourself route and video consultations; our own team visits from these cities:";
          TEAM_STATE[st].forEach(function (u) { var t = find(u); if (t) pr.appendChild(link(t, "Our own team")); });
          var sp = find("/" + st + "/"); var a = el("a"); a.href = "/" + st + "/"; a.appendChild(d.createTextNode("Every town in " + STATES[st])); a.appendChild(el("span", null, "Full list")); pr.appendChild(a);
          push({ event: "area_check", check_type: "pin", state: st });
          return;
        }
        var hits = search(v).slice(0, 8);
        if (!hits.length) { pm.textContent = "We don't have a page for \u201c" + v.slice(0, 40) + "\u201d yet. Try the nearest larger town, or your PIN code."; return; }
        pm.textContent = hits.length === 1 ? "Here is your town's page:" : "Towns that match:";
        hits.forEach(function (t) { pr.appendChild(link(t)); });
        push({ event: "area_check", check_type: "town" });
      });
    };
    on(pf, "submit", function (e) { e.preventDefault(); run(pq.value); });
    var q = null;
    try { q = new URLSearchParams(w.location.search).get("q"); } catch (e) { q = null; }
    if (q && q.length <= 40) { pq.value = q; run(q); }
  }

  /* ================================================================ the Light Check */
  var lc = $("[data-light-check]");
  if (!lc) return;

  function jdn(y, m, day) {
    var a = Math.floor((14 - m) / 12), yy = y + 4800 - a, mm = m + 12 * a - 3;
    return day + Math.floor((153 * mm + 2) / 5) + 365 * yy + Math.floor(yy / 4) - Math.floor(yy / 100) + Math.floor(yy / 400) - 32045;
  }
  // Sun position at a minute of the day (IST): altitude and azimuth in degrees (NOAA method)
  function sunAt(lat, lon, y, m, day, minIST) {
    var T = (jdn(y, m, day) - 0.5 + (minIST - IST) / 1440 - 2451545) / 36525;
    var L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360;
    var M = 357.52911 + T * (35999.05029 - 0.0001537 * T), Mr = rad(M);
    var e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
    var C = Math.sin(Mr) * (1.914602 - T * (0.004817 + 0.000014 * T)) + Math.sin(2 * Mr) * (0.019993 - 0.000101 * T) + Math.sin(3 * Mr) * 0.000289;
    var om = 125.04 - 1934.136 * T, lam = L0 + C - 0.00569 - 0.00478 * Math.sin(rad(om));
    var eps = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60 + 0.00256 * Math.cos(rad(om));
    var dec = deg(Math.asin(Math.sin(rad(eps)) * Math.sin(rad(lam))));
    var yv = Math.pow(Math.tan(rad(eps / 2)), 2), L0r = rad(L0);
    var eqt = 4 * deg(yv * Math.sin(2 * L0r) - 2 * e * Math.sin(Mr) + 4 * e * yv * Math.sin(Mr) * Math.cos(2 * L0r) - 0.5 * yv * yv * Math.sin(4 * L0r) - 1.25 * e * e * Math.sin(2 * Mr));
    var tst = ((minIST - IST) + 4 * lon + eqt) % 1440; if (tst < 0) tst += 1440;
    var ha = tst / 4 - 180;
    var cz = Math.sin(rad(lat)) * Math.sin(rad(dec)) + Math.cos(rad(lat)) * Math.cos(rad(dec)) * Math.cos(rad(ha));
    cz = Math.max(-1, Math.min(1, cz));
    var zen = deg(Math.acos(cz)), alt = 90 - zen;
    var ca = (Math.sin(rad(lat)) * Math.cos(rad(zen)) - Math.sin(rad(dec))) / (Math.cos(rad(lat)) * Math.sin(rad(zen)) || 1e-9);
    ca = Math.max(-1, Math.min(1, ca));
    var az = ha > 0 ? (deg(Math.acos(ca)) + 180) % 360 : (540 - deg(Math.acos(ca))) % 360;
    return { alt: alt, az: az };
  }
  function hm(mins) {
    var t = Math.round(mins), h = Math.floor(t / 60) % 24, mi = t % 60;
    return (h % 12 || 12) + ":" + (mi < 10 ? "0" : "") + mi + (h < 12 ? " am" : " pm");
  }
  function onWindow(p, facing) { return p.alt > 2 && Math.cos(rad(p.az - facing)) > 0.08; }
  // the spans of time on a date when direct sun reaches a window facing `facing`
  function sunSpans(t, facing, y, m, day) {
    var spans = [], cur = null;
    for (var mi = 300; mi <= 1200; mi += 5) {
      var hit = onWindow(sunAt(t[2], t[3], y, m, day, mi), facing);
      if (hit && !cur) cur = [mi, mi];
      else if (hit) cur[1] = mi;
      else if (cur) { spans.push(cur); cur = null; }
    }
    if (cur) spans.push(cur);
    return spans;
  }
  function spanText(sp) {
    if (!sp.length) return "No direct sun";
    return sp.map(function (s) { return hm(s[0]) + " to " + hm(s[1]); }).join(", then ");
  }
  function reach(t, facing, minIST) {
    var p = sunAt(t[2], t[3], 2027, 4, 15, minIST);
    if (!onWindow(p, facing)) return null;
    return HEAD * Math.cos(rad(p.az - facing)) / Math.tan(rad(p.alt));
  }
  var DIRN = { 0: "North", 45: "North-east", 90: "East", 135: "South-east", 180: "South", 225: "South-west", 270: "West", 315: "North-west" };
  var ROOMS = { living: "Living room", bedroom: "Bedroom", kids: "Children's room", kitchen: "Kitchen", bathroom: "Bathroom", office: "Home office", pooja: "Pooja room" };
  var PROBS = { glare: "glare", heat: "heat", privacy: "privacy at night", dark: "light when sleeping" };

  function advise(t, w0) {
    var f = w0.dir, west = Math.cos(rad(f - 270)) > 0.5, east = Math.cos(rad(f - 90)) > 0.5, south = Math.cos(rad(f - 180)) > 0.5;
    var apr = sunSpans(t, f, 2027, 4, 15), dec = sunSpans(t, f, 2027, 12, 21), jun = sunSpans(t, f, 2027, 6, 21);
    var r4 = west ? reach(t, f, 960) : null, r5 = west ? reach(t, f, 1020) : null;
    var rows = [["Direct sun, 15 April", spanText(apr)], ["Direct sun, 21 December", spanText(dec)]];
    if (west && r5) rows.push(["Sun across the floor, 15 April", (r4 ? r4.toFixed(1) + " m at 4 pm, " : "") + r5.toFixed(1) + " m at 5 pm"]);
    if (east && jun.length) rows.push(["First sun, 21 June", hm(jun[0][0])]);
    if (Math.cos(rad(f)) > 0.5) rows.push(["Midday sun from the north", t[4] + " days a year"]);
    var pick, why, firstApr = apr.length ? hm(apr[0][0]) : "";
    if (w0.room === "bathroom") { pick = ["PVC blinds", "/blinds/pvc-blinds/"]; why = "They take steam and splashes, wipe clean and don't grow mould in the monsoon."; }
    else if (w0.room === "kitchen") { pick = ["PVC blinds", "/blinds/pvc-blinds/"]; why = "Grease and steam wipe straight off, and nothing soaks up cooking smells."; }
    else if (w0.prob === "dark" || ((w0.room === "bedroom" || w0.room === "kids") && w0.prob !== "glare" && w0.prob !== "heat")) {
      pick = ["Blackout blinds", "/blinds/blackout-blinds/"];
      why = east && jun.length ? "In June the sun reaches this window at " + hm(jun[0][0]) + ". Blackout fabric with side channels lets the morning wait until your alarm does." : "Blackout fabric keeps the room dark for sleep; side channels close the bright edges.";
      if (w0.room === "kids") why += " Choose it cordless or motorised, so there's no cord within reach.";
    }
    else if (w0.prob === "privacy") { pick = ["Zebra blinds", "/blinds/zebra-blinds/"]; why = "In the evening, slide the bands closed: the room keeps its glow and the building opposite sees stripes, not you."; }
    else if (w0.prob === "heat") {
      if (west || south) { pick = ["Honeycomb blinds", "/blinds/honeycomb-blinds/"]; why = "The air cells slow the heat building up behind the glass. Close them before the sun arrives" + (firstApr ? ", about " + firstApr + " in April" : "") + "."; }
      else { pick = ["Sunscreen blinds", "/blinds/sunscreen-blinds/"]; why = "They take the edge off the sun on the glass while keeping the room bright."; }
    }
    else if (w0.room === "pooja") { pick = ["Venetian blinds", "/blinds/venetian-blinds/"]; why = "Tilt the slats to soften the light on the lamp and the shelf, in a finish that suits the room."; }
    else if (west) { pick = ["Sunscreen blinds", "/blinds/sunscreen-blinds/"]; why = "They cut the glare" + (r5 ? ", which reaches " + r5.toFixed(1) + " m into the room by 5 pm in April," : "") + " and keep the view. 3% openness is the usual choice for a west window."; }
    else { pick = ["Zebra blinds", "/blinds/zebra-blinds/"]; why = "Daylight with the view when the bands line up, privacy when they close: one blind for the whole day."; }
    return { rows: rows, pick: pick, why: why };
  }

  var sel = $("[data-lc-town]", lc), room = $("[data-lc-room]", lc), prob = $("[data-lc-prob]", lc), nm = $("[data-lc-name]", lc);
  var out = $("[data-lc-out]", lc), planBar = $("[data-lc-plan]", lc), msg = $("[data-lc-msg]", lc), dirBtns = $$("[data-lc-dir]", lc);
  var dir = null, plan = { town: "", windows: [] };

  function readPlan() {
    try {
      var p = JSON.parse(load("bzb-plan") || "null");
      if (p && typeof p.town === "string" && Array.isArray(p.windows)) {
        plan.town = URL_RE.test(p.town) ? p.town : "";
        plan.windows = p.windows.filter(function (x) {
          return x && ROOMS[x.room] && PROBS[x.prob] && DIRN.hasOwnProperty(x.dir) && (typeof x.name === "string" && x.name.length <= 40);
        }).slice(0, 20);
      }
    } catch (e) { /* ignore a damaged plan */ }
  }
  function writePlan() { save("bzb-plan", JSON.stringify(plan)); }
  function setDir(a) {
    dir = a;
    dirBtns.forEach(function (b) { b.setAttribute("aria-pressed", +b.getAttribute("data-lc-dir") === a ? "true" : "false"); });
  }
  function render() {
    clear(out);
    var t = find(plan.town);
    planBar.hidden = !plan.windows.length || !t;
    if (!t) return;
    plan.windows.forEach(function (w0, i) {
      var a = advise(t, w0), card = el("div", "lc-card");
      var x = el("button", "x", "Remove"); x.type = "button"; x.setAttribute("data-i", String(i)); card.appendChild(x);
      card.appendChild(el("h4", null, (w0.name || ROOMS[w0.room]) + ", facing " + DIRN[w0.dir].toLowerCase()));
      var dl = el("dl");
      a.rows.forEach(function (r) { dl.appendChild(el("dt", null, r[0])); dl.appendChild(el("dd", null, r[1])); });
      card.appendChild(dl);
      var p = el("p"); p.appendChild(d.createTextNode("For " + PROBS[w0.prob] + ", we'd start with ")); var l = el("a", null, a.pick[0]); l.href = a.pick[1]; p.appendChild(l);
      p.appendChild(d.createTextNode(". " + a.why)); card.appendChild(p);
      out.appendChild(card);
    });
  }
  function planText() {
    var t = find(plan.town); if (!t) return "";
    var lines = ["My Light Plan for " + t[1] + " (Buy Zebra Blinds Light Check)"];
    plan.windows.forEach(function (w0, i) {
      var a = advise(t, w0);
      lines.push((i + 1) + ". " + (w0.name || ROOMS[w0.room]) + ", facing " + DIRN[w0.dir].toLowerCase() + ": " +
        a.rows.map(function (r) { return r[0] + ": " + r[1]; }).join("; ") + ". Start with " + a.pick[0] + ".");
    });
    lines.push("https://buyzebrablinds.in/diy/");
    return lines.join("\n");
  }

  getTowns().then(function () {
    var groups = {};
    towns.slice().sort(function (a, b) { return a[1] < b[1] ? -1 : 1; }).forEach(function (t) {
      if (!groups[t[7]]) { groups[t[7]] = el("optgroup"); groups[t[7]].label = STATES[t[7]]; }
      var o = el("option", null, t[1]); o.value = t[0]; groups[t[7]].appendChild(o);
    });
    ["kerala", "tamil-nadu", "karnataka"].forEach(function (k) { if (groups[k]) sel.appendChild(groups[k]); });
    readPlan();
    var saved = null;
    try { var s = JSON.parse(load("bzb-town") || "null"); if (Array.isArray(s) && URL_RE.test(s[0])) saved = s[0]; } catch (e) { saved = null; }
    var start = plan.town || saved || "/kerala/kochi/";
    if (find(start)) { sel.value = start; plan.town = start; }
    render();
  });

  on(sel, "change", function () { plan.town = URL_RE.test(sel.value) ? sel.value : ""; writePlan(); render(); });
  dirBtns.forEach(function (b) { on(b, "click", function () { setDir(+b.getAttribute("data-lc-dir")); msg.textContent = ""; }); });
  on($("[data-lc-add]", lc), "click", function () {
    if (!find(plan.town)) { msg.textContent = "Choose your town first."; sel.focus(); return; }
    if (dir === null) { msg.textContent = "Which way does the window face? Choose a direction, or use the compass."; return; }
    if (plan.windows.length >= 20) { msg.textContent = "That's twenty windows: copy your plan, then clear it to start a new one."; return; }
    var name = (nm.value || "").replace(/[^\p{L}\p{N} ,.'\u2019()\/-]/gu, "").trim().slice(0, 40);
    plan.windows.push({ name: name, room: ROOMS[room.value] ? room.value : "living", prob: PROBS[prob.value] ? prob.value : "glare", dir: dir });
    writePlan(); render(); nm.value = ""; msg.textContent = "Added. Add the next window, or copy your plan.";
    push({ event: "light_check", room: room.value, direction: DIRN[dir], problem: prob.value });
  });
  on(out, "click", function (e) {
    var x = e.target.closest && e.target.closest("button.x");
    if (!x) return;
    var i = +x.getAttribute("data-i");
    if (i >= 0 && i < plan.windows.length) { plan.windows.splice(i, 1); writePlan(); render(); }
  });
  on($("[data-lc-clear]", lc), "click", function () { plan.windows = []; writePlan(); render(); msg.textContent = "Cleared."; });
  on($("[data-lc-copy]", lc), "click", function () {
    var text = planText();
    if (!text) return;
    var done = function () { msg.textContent = "Copied. Paste it into WhatsApp or an email, or keep it for your Second Look."; };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, function () { msg.textContent = text; });
    else msg.textContent = text;
  });

  // phone compass: point the top edge of the phone at the glass
  var cb = $("[data-lc-compass]", lc), cOn = false, last = null;
  function onO(e) {
    var h = null;
    if (typeof e.webkitCompassHeading === "number" && isFinite(e.webkitCompassHeading)) h = e.webkitCompassHeading;
    else if (e.absolute && typeof e.alpha === "number" && isFinite(e.alpha)) h = 360 - e.alpha;
    if (h === null) return;
    last = h;
    var snap = Math.round(h / 45) % 8 * 45;
    setDir(snap);
    msg.textContent = "Facing " + DIRN[snap].toLowerCase() + " (" + Math.round(h) + "\u00b0). Steel grilles nearby can pull a compass off, so step back from them.";
  }
  function stop() { cOn = false; w.removeEventListener("deviceorientationabsolute", onO); w.removeEventListener("deviceorientation", onO); cb.textContent = "Use my phone's compass"; }
  if (cb && "DeviceOrientationEvent" in w && w.matchMedia && w.matchMedia("(pointer: coarse)").matches) {
    cb.hidden = false;
    on(cb, "click", function () {
      if (cOn) { stop(); return; }
      var go = function () { cOn = true; last = null; cb.textContent = "Done, use this direction"; on(w, "deviceorientationabsolute", onO); on(w, "deviceorientation", onO);
        setTimeout(function () { if (cOn && last === null) { stop(); msg.textContent = "This phone isn't sharing a compass reading. Choose the direction instead."; } }, 3500); };
      var DOE = w.DeviceOrientationEvent;
      if (DOE && typeof DOE.requestPermission === "function") DOE.requestPermission().then(function (r) { if (r === "granted") go(); else msg.textContent = "Compass access wasn't allowed. Choose the direction instead."; }, function () { msg.textContent = "Compass access wasn't allowed. Choose the direction instead."; });
      else go();
    });
  }
})();
