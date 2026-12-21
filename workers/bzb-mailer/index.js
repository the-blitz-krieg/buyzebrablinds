// bzb-mailer: delivers one website enquiry to the Buy Zebra Blinds inbox.
//
// This Worker has no public address: workers.dev, preview URLs and routes are all off. Its only caller is
// the website's /api/lead function, through a service binding named MAILER. The send_email binding is
// locked to a single verified destination address, so even a fault in this file could never email anyone
// else. /api/lead has already validated, cleaned and escaped every value before it gets here; this file
// checks the shape again anyway, because every layer should stand on its own.

const LIMIT = { subject: 200, text: 20000, html: 60000 };
const EMAIL = /^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$/;

const reply = (status) => new Response(null, { status, headers: { "cache-control": "no-store" } });

export default {
  async fetch(request, env) {
    if (request.method !== "POST") return new Response(null, { status: 405, headers: { allow: "POST" } });
    if (!(request.headers.get("content-type") || "").startsWith("application/json")) return reply(415);

    let m;
    try {
      m = await request.json();
    } catch {
      return reply(400);
    }
    if (!m || typeof m !== "object" || Array.isArray(m)) return reply(400);

    // Line breaks in a subject could start new mail headers, so they become spaces
    const subject = typeof m.subject === "string" ? m.subject.replace(/[\u0000-\u001F\u007F]/g, " ").trim().slice(0, LIMIT.subject) : "";
    const text = typeof m.text === "string" ? m.text.slice(0, LIMIT.text) : "";
    const html = typeof m.html === "string" ? m.html.slice(0, LIMIT.html) : "";
    const replyTo = typeof m.replyTo === "string" && EMAIL.test(m.replyTo) ? m.replyTo : "";
    if (!subject || !text) return reply(400);
    if (!env.EMAIL || !EMAIL.test(env.LEAD_FROM || "") || !EMAIL.test(env.LEAD_TO || "")) return reply(503);

    try {
      await env.EMAIL.send({
        from: { email: env.LEAD_FROM, name: "Buy Zebra Blinds website" },
        to: env.LEAD_TO,
        subject,
        text,
        ...(html ? { html } : {}),
        ...(replyTo ? { replyTo } : {}),
      });
    } catch (e) {
      // Log the error code only, never the enquiry itself
      console.error("send failed", e && e.code ? e.code : "unknown");
      return reply(502);
    }
    return reply(204);
  },
};
