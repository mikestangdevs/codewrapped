// share-link storage on vercel blob. works with a private store (the default for new
// stores) or a public one: the image is always served through /w/<id>/card.png.
import { get, put } from "@vercel/blob";

const ACCESS = ["private", "public"];

export async function save(pathname, body, contentType) {
  let last;
  for (const access of ACCESS) {
    try {
      await put(pathname, body, { access, contentType, addRandomSuffix: false });
      return access;
    } catch (e) {
      last = e; // a store only accepts its own access level; try the other one
    }
  }
  throw last;
}

export async function load(pathname) {
  for (const access of ACCESS) {
    try {
      const found = await get(pathname, { access });
      if (found) return Buffer.from(await new Response(found.stream).arrayBuffer());
    } catch (e) {
      // wrong access level for this store, or not found
    }
  }
  return null;
}

export const validId = id => /^[2-9a-hj-km-np-z]{10}$/.test(id);
