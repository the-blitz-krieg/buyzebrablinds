/*! Review helper, only in the copy shown in Claude. Links to pages that are built after approval
 show where they lead instead of opening an empty page. Not part of the production site. */
(function () {
  "use strict";
  var d = document, toastEl = d.querySelector("[data-toast]"), t = 0;
  var LANG = { "/ml/": "Malayalam", "/ta/": "Tamil", "/kn/": "Kannada", "/hi/": "Hindi" };
  function say(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add("on");
    clearTimeout(t);
    t = setTimeout(function () { toastEl.classList.remove("on"); }, 4200);
  }
  d.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a) return;
    var h = a.getAttribute("href") || "";
    if (h.charAt(0) === "#") return;
    if (h.indexOf("mailto:") === 0) { e.preventDefault(); say("On the live site this opens an email to " + h.slice(7) + "."); return; }
    if (h.indexOf("tel:") === 0) { e.preventDefault(); say("On the live site this calls " + h.slice(4) + "."); return; }
    if (h.charAt(0) === "/") {
      e.preventDefault();
      var path = h.split("?")[0];
      if (LANG[path]) { say("The " + LANG[path] + " homepage is built after you approve this design."); return; }
      if (path === "/") { window.scrollTo({ top: 0, behavior: "smooth" }); return; }
      say("This goes to buyzebrablinds.in" + h + ". That page is built after you approve the homepage.");
    }
  }, true);
})();
