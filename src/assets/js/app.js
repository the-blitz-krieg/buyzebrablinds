/*! Buy Zebra Blinds homepage script. No third-party code, no eval, no HTML strings: every value from
 storage, the network or the visitor is validated, and text is written with textContent or DOM methods.
 The page works without it: every link, form and section is plain HTML first. */
(function () {
  "use strict";

  var d = document, w = window, root = d.documentElement;
  var PREVIEW = root.hasAttribute("data-preview");
  var IST = 330;                       // India Standard Time, minutes ahead of UTC, all year
  var TOWNS_URL = "__TOWNS__";         // filled in by the build (fingerprinted file name)
  var DEFAULT = __DEFAULT__;           // Kochi, filled in by the build from the Light Atlas data
  var STATES = { "kerala": "Kerala", "tamil-nadu": "Tamil Nadu", "karnataka": "Karnataka" };
  var URL_RE = /^\/(kerala|tamil-nadu|karnataka)\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/;
  var ZSD_RE = /^(\d{4})-(\d{2})-(\d{2}) ((?:1[0-2]|[1-9]):[0-5]\d [ap]m)$/;
  var MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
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

  var towns = [];                      // validated list, loaded after first paint
  var current = DEFAULT, chosen = false;

  /* ---------- small helpers ---------- */
  function $(s, c) { return (c || d).querySelector(s); }
  function $$(s, c) { return Array.prototype.slice.call((c || d).querySelectorAll(s)); }
  function on(el, ev, fn, opt) { if (el) el.addEventListener(ev, fn, opt || false); }
  function load(k) { try { return w.localStorage.getItem(k); } catch (e) { return null; } }
  function save(k, v) { try { if (v === null) w.localStorage.removeItem(k); else w.localStorage.setItem(k, v); } catch (e) { /* storage off */ } }
  function sload(k) { try { return w.sessionStorage.getItem(k); } catch (e) { return null; } }
  function ssave(k, v) { try { w.sessionStorage.setItem(k, v); } catch (e) { /* storage off */ } }
  function num(x, a, b) { return typeof x === "number" && isFinite(x) && x >= a && x <= b; }
  function rad(x) { return x * Math.PI / 180; }
  function deg(x) { return x * 180 / Math.PI; }
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); }
  function el(tag, cls, text) { var e = d.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function norm(s) {
    s = String(s || "").toLowerCase();
    if (s.normalize) s = s.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    return s.replace(/[^a-z0-9]/g, "");
  }

  function validTown(t) {
    return Array.isArray(t) && t.length === 8 && typeof t[0] === "string" && URL_RE.test(t[0]) &&
      typeof t[1] === "string" && t[1].length > 0 && t[1].length < 48 &&
      num(t[2], 7, 19) && num(t[3], 73, 81) && num(t[4], 0, 200) &&
      typeof t[5] === "string" && ZSD_RE.test(t[5]) && typeof t[6] === "string" && ZSD_RE.test(t[6]) &&
      Object.prototype.hasOwnProperty.call(STATES, t[7]);
  }
  function parseTown(raw) {
    if (!raw || raw.length > 400) return null;
    try { var t = JSON.parse(raw); return validTown(t) ? t : null; } catch (e) { return null; }
  }
  function find(url) {
    for (var i = 0; i < towns.length; i++) if (towns[i][0] === url) return towns[i];
    return null;
  }

  var townsP = null;
  function getTowns() {
    if (!townsP) {
      townsP = (w.fetch ? fetch(TOWNS_URL, { credentials: "same-origin" }) : Promise.reject())
        .then(function (r) { return r.ok ? r.json() : []; })
        .then(function (a) { towns = Array.isArray(a) ? a.filter(validTown) : []; return towns; })
        .catch(function () { townsP = null; return towns; });
    }
    return townsP;
  }

  /* ---------- toast (status messages) ---------- */
  var toastEl = $("[data-toast]"), toastT = 0;
  function toast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add("on");
    clearTimeout(toastT);
    toastT = setTimeout(function () { toastEl.classList.remove("on"); }, 4200);
  }
  function go(url) {
    if (PREVIEW) { toast("On the live site this opens buyzebrablinds.in" + url); return; }
    w.location.assign(url);
  }

  /* ---------- the sun (NOAA solar position, checked against astral to within a minute) ---------- */
  function sunDay(lat, lon, y, m, day) {
    var a = Math.floor((14 - m) / 12), yy = y + 4800 - a, mm = m + 12 * a - 3;
    var jdn = day + Math.floor((153 * mm + 2) / 5) + 365 * yy + Math.floor(yy / 4) - Math.floor(yy / 100) + Math.floor(yy / 400) - 32045;
    var T = (jdn - 0.5 + (12 - IST / 60) / 24 - 2451545) / 36525;
    var L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360;
    var M = 357.52911 + T * (35999.05029 - 0.0001537 * T), Mr = rad(M);
    var e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
    var C = Math.sin(Mr) * (1.914602 - T * (0.004817 + 0.000014 * T)) + Math.sin(2 * Mr) * (0.019993 - 0.000101 * T) + Math.sin(3 * Mr) * 0.000289;
    var om = 125.04 - 1934.136 * T;
    var lam = L0 + C - 0.00569 - 0.00478 * Math.sin(rad(om));
    var eps = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60 + 0.00256 * Math.cos(rad(om));
    var dec = deg(Math.asin(Math.sin(rad(eps)) * Math.sin(rad(lam))));
    var yv = Math.pow(Math.tan(rad(eps / 2)), 2), L0r = rad(L0);
    var eqt = 4 * deg(yv * Math.sin(2 * L0r) - 2 * e * Math.sin(Mr) + 4 * e * yv * Math.sin(Mr) * Math.cos(2 * L0r) -
      0.5 * yv * yv * Math.sin(4 * L0r) - 1.25 * e * e * Math.sin(2 * Mr));
    var noon = 720 - 4 * lon - eqt + IST;
    function ha(h) {
      var x = (Math.sin(rad(h)) - Math.sin(rad(lat)) * Math.sin(rad(dec))) / (Math.cos(rad(lat)) * Math.cos(rad(dec)));
      return x < -1 || x > 1 ? null : deg(Math.acos(x));
    }
    var hs = ha(-0.833), h30 = ha(30);
    return {
      rise: hs === null ? null : noon - 4 * hs,
      set: hs === null ? null : noon + 4 * hs,
      low: h30 === null ? null : noon + 4 * h30,
      noonAlt: Math.round(90 - Math.abs(lat - dec))
    };
  }
  function hm(mins) {
    var t = Math.round(mins), h = Math.floor(t / 60) % 24, mi = t % 60;
    return (h % 12 || 12) + ":" + (mi < 10 ? "0" : "") + mi + (h < 12 ? " am" : " pm");
  }
  function todayIST() {
    var n = new Date(Date.now() + IST * 60000);
    return [n.getUTCFullYear(), n.getUTCMonth() + 1, n.getUTCDate()];
  }
  function nextZsd(t) {
    var td = todayIST(), key = td[0] * 10000 + td[1] * 100 + td[2];
    for (var i = 5; i <= 6; i++) {
      var m = ZSD_RE.exec(t[i]);
      if (m && (+m[1]) * 10000 + (+m[2]) * 100 + (+m[3]) >= key) return [(+m[3]) + " " + MONTHS[+m[2] - 1] + " " + m[1], m[4]];
    }
    var l = ZSD_RE.exec(t[5]);
    return l ? [(+l[3]) + " " + MONTHS[+l[2] - 1] + " " + l[1], l[4]] : null;
  }

  /* ---------- apply a town to the page ---------- */
  function setAll(key, text) { $$('[data-l="' + key + '"]').forEach(function (n) { n.textContent = text; }); }

  function applyTown(t, isChosen) {
    current = t; chosen = !!isChosen;
    var td = todayIST(), s = sunDay(t[2], t[3], td[0], td[1], td[2]);
    setAll("town", t[1]);
    $$("[data-when]").forEach(function (n) { n.textContent = "today"; });
    if (s.low !== null) setAll("glare", hm(s.low));
    if (s.set !== null) setAll("sunset", hm(s.set));
    if (s.rise !== null) setAll("sunrise", hm(s.rise));
    setAll("noonalt", s.noonAlt + "\u00b0");
    setAll("north", String(t[4]));
    var label = chosen ? t[1] : "Your town";
    setAll("townbtn", label);
    $$(".lcb").forEach(function (b) { b.setAttribute("title", chosen ? "Your town: " + t[1] + ". Change location or language" : "Choose your town or language"); });

    var mk = $("[data-sunset-mk]");
    if (mk && s.set !== null) mk.style.left = (s.set / 1440 * 100).toFixed(2) + "%";

    // Zero shadow day tile and the "your local page" card appear only for a town the visitor picked
    var zt = $("[data-zsd-you]");
    if (zt && chosen) {
      var z = nextZsd(t);
      $(".c", zt).textContent = t[1];
      if (z) { setAll("zsd", z[0]); setAll("zsdt", "at " + z[1]); }
      var b = $("button", zt); if (b) b.textContent = "Change town";
    }
    var local = $("[data-local]");
    if (local && chosen) {
      clear(local);
      local.appendChild(el("b", null, t[1] + ": "));
      var a = el("a", null, "see blinds in " + t[1] + ", with its own sun times");
      a.href = t[0];
      local.appendChild(a);
      local.appendChild(d.createTextNode(". "));
      var c = el("button", null, "Change");
      c.type = "button"; c.setAttribute("data-open-lp", "");
      local.appendChild(c);
    }
    $$(".lp-chip").forEach(function (c) { c.setAttribute("aria-pressed", chosen && c.getAttribute("data-u") === t[0] ? "true" : "false"); });
    placeOnMap(t);
  }

  /* ---------- map: your town marker, names on hover, a click opens the town page ---------- */
  var mp = $(".mp"), mw = $("[data-map]"), you = mp && $(".mp-you", mp), tip = null;
  var MAP = mp ? { latmax: +mp.getAttribute("data-latmax"), lonmin: +mp.getAttribute("data-lonmin"), k: +mp.getAttribute("data-k"), s: +mp.getAttribute("data-s") } : null;
  function mx(lon) { return (lon - MAP.lonmin) * MAP.k * MAP.s; }
  function my(lat) { return (MAP.latmax - lat) * MAP.s; }
  function placeOnMap(t) {
    if (!you || !chosen) return;
    you.setAttribute("transform", "translate(" + mx(t[3]).toFixed(1) + " " + my(t[2]).toFixed(1) + ")");
    you.removeAttribute("hidden");
  }
  function nearestOnMap(e) {
    if (!towns.length || !mp.getScreenCTM) return null;
    var m = mp.getScreenCTM(); if (!m) return null;
    var p = mp.createSVGPoint(); p.x = e.clientX; p.y = e.clientY;
    p = p.matrixTransform(m.inverse());
    var best = null, bd = 144;      // within 12 map units
    towns.forEach(function (t) {
      var dx = mx(t[3]) - p.x, dy = my(t[2]) - p.y, dd = dx * dx + dy * dy;
      if (dd < bd) { bd = dd; best = t; }
    });
    return best;
  }
  if (mp && mw) {
    tip = el("div", "mp-tip"); tip.hidden = true; tip.setAttribute("aria-hidden", "true"); mw.appendChild(tip);
    var raf = 0, lastE = null, hot = null;
    on(mp, "pointerenter", function () { getTowns(); });
    on(mp, "pointermove", function (e) {
      lastE = e;
      if (raf) return;
      raf = w.requestAnimationFrame(function () {
        raf = 0;
        hot = nearestOnMap(lastE);
        if (!hot) { tip.hidden = true; mp.classList.remove("hot"); return; }
        var r = mw.getBoundingClientRect();
        tip.textContent = hot[1] + ", " + STATES[hot[7]];
        tip.style.left = (lastE.clientX - r.left) + "px";
        tip.style.top = (lastE.clientY - r.top) + "px";
        tip.hidden = false; mp.classList.add("hot");
      });
    });
    on(mp, "pointerleave", function () { tip.hidden = true; hot = null; mp.classList.remove("hot"); });
    on(mp, "click", function (e) { var t = nearestOnMap(e); if (t) go(t[0]); });
  }

  /* ---------- location: saved choice, then a guess from Cloudflare, then Kochi ---------- */
  function near() {
    if (PREVIEW || !w.fetch || !/^(www\.)?buyzebrablinds\.in$/.test(w.location.hostname)) return;
    fetch("/api/near", { credentials: "omit", cache: "no-store", headers: { accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        var u = j && j.match && j.match.url;
        if (typeof u !== "string" || !URL_RE.test(u)) return;
        return getTowns().then(function () {
          var t = find(u);
          if (t && !load("bzb-town")) { ssave("bzb-near", JSON.stringify(t)); applyTown(t, true); }
        });
      })
      .catch(function () { /* stay on the default town */ });
  }
  function chooseTown(url, silent) {
    getTowns().then(function () {
      var t = find(url);
      if (!t) return;
      save("bzb-town", JSON.stringify(t));
      applyTown(t, true);
      closeLp();
      if (!silent) toast("Showing sun times and pages for " + t[1] + ".");
    });
  }

  // A town page shows today's sun for its own town, whatever town the visitor has chosen
  $$("[data-page-town]").forEach(function (box) {
    var ll = String(box.getAttribute("data-page-town") || "").split(","), la = +ll[0], lo = +ll[1];
    if (!num(la, 7, 19) || !num(lo, 73, 81)) return;
    var td = todayIST(), s = sunDay(la, lo, td[0], td[1], td[2]);
    var put = function (k, v) { var n = $('[data-pt="' + k + '"]', box); if (n && v) n.textContent = v; };
    put("when", "today");
    if (s.low !== null) put("glare", hm(s.low));
    if (s.set !== null) put("sunset", hm(s.set));
  });

  (function initTown() {
    var saved = parseTown(load("bzb-town"));
    if (saved) { applyTown(saved, true); return; }
    applyTown(DEFAULT, false);
    var guess = parseTown(sload("bzb-near"));
    if (guess) applyTown(guess, true); else near();
  })();

  /* ---------- header: scrolled state, mega menu, drawer ---------- */
  var hd = $(".hd"), ticking = false;
  function onScroll() {
    if (ticking) return;
    ticking = true;
    w.requestAnimationFrame(function () { ticking = false; if (hd) hd.classList.toggle("sc", w.pageYOffset > 8); });
  }
  on(w, "scroll", onScroll, { passive: true });
  onScroll();

  var dd = $("#dd-blinds"), ddb = dd && $("button", dd);
  function setMega(open) { if (!dd) return; dd.classList.toggle("open", open); ddb.setAttribute("aria-expanded", open ? "true" : "false"); }
  on(ddb, "click", function () { setMega(!dd.classList.contains("open")); });
  on(dd, "focusout", function (e) { if (!dd.contains(e.relatedTarget)) setMega(false); });
  on(d, "click", function (e) { if (dd && !dd.contains(e.target)) setMega(false); });

  var locks = 0;
  function lock(onOff) { locks = Math.max(0, locks + (onOff ? 1 : -1)); root.classList.toggle("lock", locks > 0); }

  // The drawer is display:none while closed (hidden), so it can never widen the page or be reached by Tab
  var dr = $("#dr"), mn = $(".mn"), drOpen = false, drT = 0;
  function openDr() {
    if (!dr || drOpen) return;
    drOpen = true; clearTimeout(drT); dr.hidden = false; mn.setAttribute("aria-expanded", "true"); lock(true);
    w.requestAnimationFrame(function () { w.requestAnimationFrame(function () { dr.classList.add("open"); }); });
    setTimeout(function () { var c = $("[data-close-dr]", dr); if (c) c.focus(); }, 80);
  }
  function closeDr(refocus) {
    if (!drOpen) return;
    drOpen = false; dr.classList.remove("open"); mn.setAttribute("aria-expanded", "false"); lock(false);
    drT = setTimeout(function () { dr.hidden = true; }, 320);
    if (refocus !== false && mn) mn.focus();
  }
  on(mn, "click", openDr);
  on($("[data-close-dr]"), "click", function () { closeDr(); });

  /* ---------- location and language panel ---------- */
  var lp = $("#lp"), lpq = $("#lp-q"), lpr = $("#lp-r"), lpMsg = $("[data-lp-msg]"), lpOpen = false, opener = null, lpT = 0;
  function openLp(from) {
    if (!lp || lpOpen) return;
    if (drOpen) closeDr(false);
    lpOpen = true; opener = from || d.activeElement;
    clearTimeout(lpT);
    lp.hidden = false; lock(true);
    w.requestAnimationFrame(function () {
      void lp.offsetWidth;
      lp.classList.add("open");
      setTimeout(function () {
        if (w.matchMedia("(pointer: fine)").matches) lpq.focus(); else { var h = $("#lp-h"); h.setAttribute("tabindex", "-1"); h.focus(); }
      }, 60);
    });
    getTowns().then(function () { search(lpq.value); });
  }
  function closeLp() {
    if (!lpOpen) return;
    lpOpen = false; lp.classList.remove("open"); lock(false);
    lpT = setTimeout(function () { lp.hidden = true; }, 220);
    if (opener && opener.focus && d.body.contains(opener)) opener.focus();
  }
  on(lp, "click", function (e) {
    if (e.target === lp || e.target.closest("[data-close-lp]")) { closeLp(); return; }
    var b = e.target.closest("[data-u]");
    if (b && lp.contains(b)) chooseTown(b.getAttribute("data-u"));
  });
  on(d, "click", function (e) {
    var b = e.target.closest && e.target.closest("[data-open-lp]");
    if (b) { e.preventDefault(); openLp(b); }
  });

  function hitsFor(q) {
    var n = norm(q), out = [];
    if (n.length < 1) return out;
    var targets = {};
    if (n.length >= 3) Object.keys(ALIAS).forEach(function (k) { if (k.indexOf(n) === 0) targets[ALIAS[k]] = 1; });
    towns.forEach(function (t) {
      var tn = norm(t[1]), i = tn.indexOf(n), score = null;
      if (targets[tn]) score = 0; else if (i === 0) score = 1; else if (i > 0) score = 2;
      if (score !== null) out.push([score, t]);
    });
    out.sort(function (a, b) { return a[0] - b[0] || (a[1][1] < b[1][1] ? -1 : 1); });
    return out.slice(0, 8).map(function (x) { return x[1]; });
  }
  function search(q) {
    if (!lpr) return;
    clear(lpr);
    var v = String(q || "").trim();
    if (/^\d{6}$/.test(v.replace(/\s/g, ""))) {
      var pin = v.replace(/\s/g, "");
      clear(lpMsg);
      lpMsg.appendChild(d.createTextNode("PIN codes are matched on our "));
      var a = el("a", null, "Where we work page");
      a.href = "/where-we-work/?q=" + encodeURIComponent(pin);
      lpMsg.appendChild(a);
      lpMsg.appendChild(d.createTextNode("."));
      return;
    }
    var hits = hitsFor(v);
    hits.forEach(function (t) {
      var li = el("li"), b = el("button");
      b.type = "button"; b.setAttribute("data-u", t[0]);
      b.appendChild(d.createTextNode(t[1]));
      b.appendChild(el("span", null, STATES[t[7]]));
      if (chosen && current[0] === t[0]) b.setAttribute("aria-current", "true");
      li.appendChild(b); lpr.appendChild(li);
    });
    lpMsg.textContent = !norm(v) ? "" : hits.length ? hits.length + (hits.length === 1 ? " town matches." : " towns match.") :
      "No town by that name yet. Try the nearest larger town, or a six-digit PIN code.";
  }
  var sT = 0;
  on(lpq, "input", function () { clearTimeout(sT); sT = setTimeout(function () { getTowns().then(function () { search(lpq.value); }); }, 90); });
  on(lpq, "keydown", function (e) {
    if (e.key === "ArrowDown") { var f = $("button", lpr); if (f) { e.preventDefault(); f.focus(); } }
    if (e.key === "Enter") { var g = $("button", lpr); if (g) { e.preventDefault(); chooseTown(g.getAttribute("data-u")); } }
  });
  on(lpr, "keydown", function (e) {
    var list = $$("button", lpr), i = list.indexOf(d.activeElement);
    if (i < 0) return;
    if (e.key === "ArrowDown" && i < list.length - 1) { e.preventDefault(); list[i + 1].focus(); }
    if (e.key === "ArrowUp") { e.preventDefault(); (i > 0 ? list[i - 1] : lpq).focus(); }
  });

  function kmBetween(la1, lo1, la2, lo2) {
    var dLa = rad(la2 - la1), dLo = rad(lo2 - lo1);
    var h = Math.pow(Math.sin(dLa / 2), 2) + Math.cos(rad(la1)) * Math.cos(rad(la2)) * Math.pow(Math.sin(dLo / 2), 2);
    return 12742 * Math.asin(Math.sqrt(h));
  }
  on($("[data-geo]"), "click", function () {
    if (!navigator.geolocation) { lpMsg.textContent = "This browser can't share its location. Search for your town instead."; return; }
    lpMsg.textContent = "Finding your nearest town\u2026";
    navigator.geolocation.getCurrentPosition(function (p) {
      var la = p.coords.latitude, lo = p.coords.longitude;
      getTowns().then(function () {
        var best = null, bk = Infinity;
        towns.forEach(function (t) { var k = kmBetween(la, lo, t[2], t[3]); if (k < bk) { bk = k; best = t; } });
        if (best && bk <= 60) chooseTown(best[0]);
        else lpMsg.textContent = "You seem to be outside the towns we serve. Search for the nearest one, or ask us about delivery.";
      });
    }, function (err) {
      lpMsg.textContent = err && err.code === 1 ? "Location is off for this site. Search for your town instead." : "We couldn't find your location. Search for your town instead.";
    }, { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 });
  });

  /* ---------- keyboard: Escape closes, Tab stays inside open dialogs ---------- */
  function trap(box, e) {
    var f = $$('a[href],button:not([disabled]),input:not([disabled]),[tabindex]:not([tabindex="-1"])', box)
      .filter(function (x) { return x.offsetWidth || x.offsetHeight || x === d.activeElement; });
    if (!f.length) return;
    var first = f[0], last = f[f.length - 1];
    if (e.shiftKey && (d.activeElement === first || !box.contains(d.activeElement))) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && d.activeElement === last) { e.preventDefault(); first.focus(); }
  }
  on(d, "keydown", function (e) {
    if (e.key === "Escape") {
      if (lpOpen) closeLp(); else if (drOpen) closeDr(); else if (dd && dd.classList.contains("open")) { setMega(false); ddb.focus(); }
    } else if (e.key === "Tab") {
      if (lpOpen) trap($(".lp-c", lp), e); else if (drOpen) trap(dr, e);
    }
  });

  /* ---------- which way does your window face? ---------- */
  var needle = $(".cp-needle"), dirName = $("[data-dir-name]"), cpMsg = $("[data-cp-msg]"), cpBtn = $("[data-compass]");
  var cards = $$(".dir"), angle = 270, NAMES = { 0: "North", 90: "East", 180: "South", 270: "West" };
  function setDir(h, live) {
    h = ((h % 360) + 360) % 360;
    var cur = ((angle % 360) + 360) % 360, delta = ((h - cur + 540) % 360) - 180;
    angle += delta;
    if (needle) needle.style.setProperty("--a", angle.toFixed(1) + "deg");
    var best = null, bd = 999;
    cards.forEach(function (c) {
      var a = +c.getAttribute("data-dir"), dd2 = Math.abs(((h - a + 540) % 360) - 180);
      if (dd2 < bd) { bd = dd2; best = c; }
    });
    cards.forEach(function (c) {
      var isOn = c === best;
      c.classList.toggle("on", isOn);
      var b = $(".dir-b", c); if (b) b.setAttribute("aria-pressed", isOn ? "true" : "false");
    });
    if (dirName && best) dirName.textContent = NAMES[best.getAttribute("data-dir")] + (live ? " (" + Math.round(h) + "\u00b0)" : "");
  }
  cards.forEach(function (c) {
    on($(".dir-b", c), "click", function () { if (compassOn) stopCompass(); setDir(+c.getAttribute("data-dir"), false); });
  });

  var compassOn = false, lastH = null, cpRaf = 0, cpTimer = 0;
  function onOrient(e) {
    var h = null;
    if (typeof e.webkitCompassHeading === "number" && isFinite(e.webkitCompassHeading)) h = e.webkitCompassHeading;
    else if (e.absolute && typeof e.alpha === "number" && isFinite(e.alpha)) h = 360 - e.alpha;
    if (h === null) return;
    lastH = h;
    if (cpRaf) return;
    cpRaf = w.requestAnimationFrame(function () { cpRaf = 0; setDir(lastH, true); });
  }
  function startCompass() {
    compassOn = true; lastH = null;
    cpBtn.setAttribute("aria-pressed", "true");
    cpBtn.lastChild.textContent = "Stop the compass";
    if (cpMsg) cpMsg.textContent = "Stand facing the window, hold the phone flat and point its top edge at the glass.";
    on(w, "deviceorientationabsolute", onOrient);
    on(w, "deviceorientation", onOrient);
    clearTimeout(cpTimer);
    cpTimer = setTimeout(function () {
      if (compassOn && lastH === null) { stopCompass(); if (cpMsg) cpMsg.textContent = "This phone isn't sharing a compass reading. Choose a direction below instead."; }
    }, 3500);
  }
  function stopCompass() {
    compassOn = false;
    w.removeEventListener("deviceorientationabsolute", onOrient);
    w.removeEventListener("deviceorientation", onOrient);
    if (cpBtn) { cpBtn.setAttribute("aria-pressed", "false"); cpBtn.lastChild.textContent = "Use my phone's compass"; }
    if (cpMsg && lastH !== null) cpMsg.textContent = "Direction saved. The card below is for your window.";
  }
  if (cpBtn && "DeviceOrientationEvent" in w && w.matchMedia && w.matchMedia("(pointer: coarse)").matches) {
    cpBtn.hidden = false;
    cpBtn.setAttribute("aria-pressed", "false");
    on(cpBtn, "click", function () {
      if (compassOn) { stopCompass(); return; }
      var DOE = w.DeviceOrientationEvent;
      if (DOE && typeof DOE.requestPermission === "function") {
        DOE.requestPermission().then(function (r) {
          if (r === "granted") startCompass(); else if (cpMsg) cpMsg.textContent = "Compass access wasn't allowed. Choose a direction below instead.";
        }).catch(function () { if (cpMsg) cpMsg.textContent = "Compass access wasn't allowed. Choose a direction below instead."; });
      } else startCompass();
    });
  }

  /* ---------- the zebra blind explainer ---------- */
  var zr = $("#zb-r"), zback = $("#zb-back"), zo = $("#zb-o"), zsvg = $(".zb-svg"), zbtn = $$("[data-zb]"), zState = "";
  var ZTEXT = {
    Open: "the sheer bands line up, and daylight and the view come through.",
    Soft: "the bands half overlap, so the light softens and the view turns to a blur.",
    Private: "the solid bands cover the gaps. The balcony opposite sees stripes, not you."
  };
  function setZ(v, fromRange) {
    v = Math.max(0, Math.min(100, +v || 0));
    if (zback) zback.style.transform = "translateY(" + (v * 0.2).toFixed(2) + "px)";
    if (!fromRange && zr) zr.value = String(v);
    var s = v < 25 ? "Open" : v < 75 ? "Soft" : "Private";
    zbtn.forEach(function (b) { b.setAttribute("aria-pressed", +b.getAttribute("data-zb") === v ? "true" : "false"); });
    if (zr) zr.setAttribute("aria-valuetext", s + ", " + Math.round(v) + "% closed");
    if (s !== zState && zo) {
      zState = s; clear(zo);
      zo.appendChild(el("b", null, s + ":"));
      zo.appendChild(d.createTextNode(" " + ZTEXT[s]));
    }
  }
  on(zr, "input", function () { if (zsvg) zsvg.classList.add("drag"); setZ(zr.value, true); });
  on(zr, "change", function () { if (zsvg) zsvg.classList.remove("drag"); });
  zbtn.forEach(function (b) { on(b, "click", function () { setZ(+b.getAttribute("data-zb"), false); }); });

  /* ---------- PIN code or town form ---------- */
  var pf = $("[data-pin]"), pq = $("#pin-q"), pm = $("[data-pin-m]");
  on(pq, "input", function () { if (pm) pm.textContent = ""; });
  on(pf, "submit", function (e) {
    var v = pq.value.replace(/\s+/g, " ").trim(), digits = v.replace(/\s/g, "");
    if (!v) { e.preventDefault(); pm.textContent = "Enter a six-digit PIN code or the name of your town."; pq.focus(); return; }
    if (/^\d+$/.test(digits)) {
      if (!/^[1-9]\d{5}$/.test(digits)) { e.preventDefault(); pm.textContent = "A PIN code has six digits and doesn't start with 0."; pq.focus(); return; }
      pq.value = digits;
      if (PREVIEW) { e.preventDefault(); toast("On the live site this checks PIN code " + digits + " on the Where we work page."); }
      return;
    }
    if (v.length > 40) { e.preventDefault(); pm.textContent = "That's longer than any town name we know. Try a PIN code."; return; }
    e.preventDefault();
    getTowns().then(function () {
      var h = hitsFor(v), exact = h.filter(function (t) { return norm(t[1]) === norm(v) || ALIAS[norm(v)] === norm(t[1]); })[0];
      if (exact || h.length === 1) { go((exact || h[0])[0]); return; }
      if (PREVIEW) { toast("On the live site this searches the Where we work page for \u201c" + v + "\u201d."); return; }
      w.location.assign("/where-we-work/?q=" + encodeURIComponent(v));
    });
  });

  /* ---------- consent for analytics (Google Consent Mode v2) ---------- */
  var cs = $("[data-consent]");
  function consent(state) {
    save("bzb-consent", state);
    if (typeof w.gtag === "function") w.gtag("consent", "update", { analytics_storage: state });
    if (cs) cs.hidden = true;
  }
  var choice = load("bzb-consent");
  if (cs && choice !== "granted" && choice !== "denied") {
    // Ask once the visitor starts reading, not over the first view. Nothing is measured until they agree.
    var asked = false;
    var ask = function () {
      if (asked) return;
      asked = true; cs.hidden = false;
      w.removeEventListener("scroll", onFirstScroll);
    };
    var onFirstScroll = function () { if (w.pageYOffset > w.innerHeight * 0.4) ask(); };
    on(w, "scroll", onFirstScroll, { passive: true });
    setTimeout(ask, 6000);
  }
  on($("[data-consent-allow]"), "click", function () { consent("granted"); toast("Thank you. Analytics cookies are on; you can change this any time under Cookie settings."); });
  on($("[data-consent-deny]"), "click", function () { consent("denied"); toast("Only essential storage is used. You can change this any time under Cookie settings."); });
  on($("[data-consent-open]"), "click", function () { if (cs) { cs.hidden = false; var b = $("[data-consent-allow]"); if (b) b.focus(); } });

  /* ---------- motion and the mobile action bar, only while they matter ---------- */
  if ("IntersectionObserver" in w) {
    var art = $("#art"), mapw = $("[data-map]");
    var vis = new IntersectionObserver(function (es) {
      es.forEach(function (en) { en.target.classList.toggle("paused", !en.isIntersecting); });
    }, { rootMargin: "80px" });
    if (art) vis.observe(art);
    if (mapw) vis.observe(mapw);

    var mb = $("[data-mb]"), heroCta = $(".hero .cta") || $(".p-hero .cta") || $(".p-hero h1"), ft = $(".ft"), past = false, foot = false;
    if (mb && heroCta && ft) {
      var mo = new IntersectionObserver(function (es) {
        es.forEach(function (en) {
          if (en.target === heroCta) past = !en.isIntersecting && en.boundingClientRect.top < 0;
          if (en.target === ft) foot = en.isIntersecting;
        });
        mb.classList.toggle("on", past && !foot);
      });
      mo.observe(heroCta); mo.observe(ft);
    }
  }

  /* ---------- a gentle reveal for content below the first screen (never the hero, never with reduced motion) ---------- */
  if ("IntersectionObserver" in w && !(w.matchMedia && w.matchMedia("(prefers-reduced-motion: reduce)").matches)) {
    var vh = w.innerHeight;
    var rio = new IntersectionObserver(function (es) {
      es.forEach(function (en) {
        if (!en.isIntersecting) return;
        var n = en.target;
        rio.unobserve(n);
        n.classList.add("in");
        setTimeout(function () { n.classList.remove("rv", "in"); n.style.transitionDelay = ""; }, 1300);
      });
    }, { rootMargin: "0px 0px -6% 0px" });
    $$(".sec h2, .bb p, .dir, .wy article, .co li, .steps li, .cn, .ev li, .sx li, .zs li, .zb-fig, .mp-w, .sy-art, .la-art, .day-bar, .fq, .ft-top").forEach(function (n) {
      if (n.closest(".hero") || n.getBoundingClientRect().top < vh) return;
      var i = Array.prototype.indexOf.call(n.parentNode.children, n);
      if (i > 0) n.style.transitionDelay = Math.min(i % 4, 3) * 80 + "ms";
      n.classList.add("rv");
      rio.observe(n);
    });
  }

  /* ---------- after first paint: load the towns list and re-check any saved town against it ---------- */
  function later() {
    getTowns().then(function () {
      if (!towns.length) return;
      var t = find(current[0]);
      if (chosen && !t) { save("bzb-town", null); applyTown(DEFAULT, false); return; }
      if (chosen && t && JSON.stringify(t) !== JSON.stringify(current)) { save("bzb-town", JSON.stringify(t)); applyTown(t, true); }
    });
  }
  if (d.readyState === "complete") setTimeout(later, 1200); else on(w, "load", function () { setTimeout(later, 1200); });

})();
