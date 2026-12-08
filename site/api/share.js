// POST /api/share: an opt-in share link for a wrap. Takes the 1200×630 share image the
// CLI renders (and nothing else from your logs), stores it, and returns /w/<id>, a page
// whose link preview is that image. Needs a Vercel Blob store connected to the project
// (BLOB_READ_WRITE_TOKEN).
import { randomBytes } from "node:crypto";
import { save } from "./_store.js";

const ALPHABET = "23456789abcdefghjkmnpqrstuvwxyz";
const MAX_BYTES = 2 * 1024 * 1024;
const PNG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

const newId = () => Array.from(randomBytes(10), b => ALPHABET[b % ALPHABET.length]).join("");
const text = (v, n) => (typeof v === "string" ? v.replace(/[\u0000-\u001f<>]/g, "").slice(0, n) : "");
const num = v => (Number.isFinite(v) && v >= 0 && v < 1e7 ? Math.round(v * 10) / 10 : 0);

export default async function handler(req, res) {
  // the wrap page is opened from disk (origin "null"), so any origin may post
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ error: "POST only" });

  const { image, meta = {} } = req.body || {};
  if (typeof image !== "string") return res.status(400).json({ error: "image missing" });
  const png = Buffer.from(image, "base64");
  // only the share image shape is accepted: a png, exactly 1200×630, under 2 MB
  if (png.length > MAX_BYTES || !png.subarray(0, 8).equals(PNG) || png.readUInt32BE(16) !== 1200 || png.readUInt32BE(20) !== 630) {
    return res.status(400).json({ error: "not a codewrapped share image" });
  }

  const id = newId();
  const info = {
    label: text(meta.label, 16),
    hours: num(meta.hours),
    archetype: text(meta.archetype, 40),
    agent: text(meta.agent, 40),
    created: new Date().toISOString(),
  };
  try {
    await save(`w/${id}.png`, png, "image/png");
    await save(`w/${id}.json`, JSON.stringify(info), "application/json");
  } catch (e) {
    return res.status(500).json({ error: "storage unavailable" });
  }
  return res.status(200).json({ id, url: `https://codewrapped.ai/w/${id}` });
}
