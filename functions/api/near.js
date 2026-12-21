/**
 * GET /api/near  (Cloudflare Pages Function)
 *
 * Returns the Buy Zebra Blinds town page nearest to the visitor, using the approximate position
 * Cloudflare already attaches to every request (request.cf). Nothing is stored, logged or cached,
 * so one visitor's town is never served to another. The page never changes or redirects by
 * location; this only fills in the "your town" details after the page has loaded.
 *
 * Response: {"match": {"url": "/kerala/kochi/", "name": "Kochi"}} or {"match": null}
 */
import places from "../places.json"; // [{ "url": "/kerala/kochi/", "name": "Kochi", "lat": 9.94, "lon": 76.26 }, ...]

const MAX_KM = 60;
const rad = (x) => (x * Math.PI) / 180;
const km = (la1, lo1, la2, lo2) => {
  const dLa = rad(la2 - la1), dLo = rad(lo2 - lo1);
  const h = Math.sin(dLa / 2) ** 2 + Math.cos(rad(la1)) * Math.cos(rad(la2)) * Math.sin(dLo / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
};
const HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "private, no-store",
  "x-content-type-options": "nosniff",
  "x-robots-tag": "noindex, nofollow",
  "cross-origin-resource-policy": "same-origin",
  "content-security-policy": "default-src 'none'; frame-ancestors 'none'",
};
const reply = (body, status = 200, extra = {}) =>
  new Response(JSON.stringify(body), { status, headers: { ...HEADERS, ...extra } });

export async function onRequestGet({ request }) {
  // Only our own pages may ask; a request carrying another site's Origin gets nothing.
  const origin = request.headers.get("origin");
  if (origin && !/^https:\/\/(www\.)?buyzebrablinds\.in$/.test(origin)) return reply({ match: null }, 403);

  const cf = request.cf || {};
  const lat = Number(cf.latitude), lon = Number(cf.longitude);
  if (cf.country !== "IN" || !Number.isFinite(lat) || !Number.isFinite(lon)) return reply({ match: null });

  let best = null, bestKm = Infinity;
  for (const p of places) {
    const d = km(lat, lon, p.lat, p.lon);
    if (d < bestKm) { bestKm = d; best = p; }
  }
  // Beyond 60 km we don't guess a town; the visitor picks one instead.
  return reply({ match: best && bestKm <= MAX_KM ? { url: best.url, name: best.name } : null });
}

// Every other method is refused.
export async function onRequest({ request }) {
  if (request.method === "GET" || request.method === "HEAD") return onRequestGet({ request });
  return reply({ error: "method not allowed" }, 405, { allow: "GET, HEAD" });
}
