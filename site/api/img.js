// GET /w/<id>/card.png (rewritten to /api/img?id=<id>): a share link's image, streamed out of
// blob storage so it works with private stores. never changes once written, so cache hard.
import { load, validId } from "./_store.js";

export default async function handler(req, res) {
  const id = String(req.query.id || "");
  const png = validId(id) ? await load(`w/${id}.png`) : null;
  if (!png) return res.status(404).send("not found");
  res.setHeader("Content-Type", "image/png");
  res.setHeader("Cache-Control", "public, max-age=31536000, immutable");
  return res.status(200).send(png);
}
