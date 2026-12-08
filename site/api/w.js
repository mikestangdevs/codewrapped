// GET /w/<id> (rewritten to /api/w?id=<id>): the page a share link points at. Its link
// preview is the wrap's share image; people who click through see the card and how to
// get their own.
import { load, validId } from "./_store.js";

const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export default async function handler(req, res) {
  const id = String(req.query.id || "");
  if (!validId(id)) return res.status(404).send("not found");
  let info;
  try {
    info = JSON.parse((await load(`w/${id}.json`)) || "null");
  } catch (e) {
    info = null;
  }
  if (!info) return res.status(404).send("not found");
  const hours = info.hours ? `${Math.round(info.hours).toLocaleString("en-US")} hours with my coding agents` : "My year with my coding agents";
  const title = `${hours}${info.label ? ` in ${info.label}` : ""} · codewrapped`;
  const desc = [info.archetype && `Developer personality: ${info.archetype}.`, info.agent && `Top agent: ${info.agent}.`,
    "Get your own wrap at codewrapped.ai."].filter(Boolean).join(" ");
  const img = `https://codewrapped.ai/w/${id}/card.png`;
  res.setHeader("Content-Type", "text/html; charset=utf-8");
  res.setHeader("Cache-Control", "public, max-age=300, s-maxage=86400");
  return res.status(200).send(`<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)}</title>
<meta name="description" content="${esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="https://codewrapped.ai/w/${id}">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(desc)}">
<meta property="og:image" content="${img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${esc(title)}">
<meta name="twitter:description" content="${esc(desc)}">
<meta name="twitter:image" content="${img}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<style>
body{margin:0;min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:28px;
 background:#161514;color:#f4f0e6;font:500 16px/1.5 "SF Mono",Menlo,monospace;padding:24px;box-sizing:border-box}
img{width:min(1200px,100%);height:auto;border-radius:14px;box-shadow:0 30px 60px rgba(0,0,0,.5)}
a{color:#161514;background:#f4f0e6;border-radius:999px;padding:12px 20px;text-decoration:none;font-weight:700}
code{color:#d9362b}
</style></head><body>
<img src="${img}" alt="${esc(title)}">
<a href="https://codewrapped.ai">Get your own wrap →</a>
<div>or run <code>uvx codewrapped-cli</code></div>
</body></html>`);
}
