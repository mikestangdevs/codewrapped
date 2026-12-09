#!/usr/bin/env python3
"""Rebuild the landing page's sample wrap from site/fake.json (synthetic data).

  site/cards/<card>-<size>.html   every card in codewrapped.view.CARDS, every size
  site/index.html                 refreshed in place, between markers:
                                    __SITE_STATS__  the sample stats + FILES (card list, titles), so no
                                                    number on the page is hand-typed
                                    __STORY_JS__    codewrapped/assets/story.js, the player shared with
                                                    the CLI's wrap page, so the site stays one static file
  site/og.png                     with --png: the 1200×630 link preview (x, imessage, slack, ...)
Run from anywhere: python3 site/build_cards.py [--png]
"""
import html, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from codewrapped import card, logos, roast, view  # noqa: E402
from codewrapped.forms_b import archetype  # noqa: E402

STATS_RE = re.compile(r"/\*__SITE_STATS__\*/.*?/\*__END_SITE_STATS__\*/", re.S)
STORY_RE = re.compile(r"/\*__STORY_JS__\*/.*?/\*__END_STORY_JS__\*/", re.S)


def og_html(s):
    """the link preview: wordmark and pitch on the left, real cards fanned out on the right"""
    clear = "<style>html,body{background:transparent!important}body:before{display:none!important}</style>"

    def frame(name, x, y, rot, scale=.38):
        page = view.CARDS[name](s, "portrait", False, False).replace("</head>", clear + "</head>", 1)
        return (f'<iframe srcdoc="{html.escape(page, quote=True)}" style="position:absolute;left:{x}px;top:{y}px;'
                f'width:1080px;height:1350px;border:0;background:transparent;transform-origin:50% 50%;'
                f'transform:scale({scale}) rotate({rot}deg)"></iframe>')
    # each frame is 1080×1350 scaled about its centre, so offsets place the centre at (x + 540, y + 675)
    cards = frame("citation", 290, -350, -10) + frame("badge", 430, -375, 3) + frame("receipt", 555, -335, 10)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1200px;height:630px;overflow:hidden;background:{card.DESK}}}
body{{position:relative;font-family:{card.SANS};color:{card.PAPER}}}
body:before{{content:"";position:absolute;inset:0;background:radial-gradient(700px 520px at 78% 55%,rgba(255,236,200,.13),transparent 70%)}}
.dots{{position:absolute;left:0;right:0;bottom:0;height:120px;opacity:.5;
 background-image:radial-gradient(circle,{card.PAPER} 1.4px,transparent 1.6px);background-size:12px 12px;
 -webkit-mask-image:linear-gradient(transparent,#000 70%)}}
.l{{position:absolute;left:64px;top:0;bottom:0;width:500px;z-index:2;display:flex;flex-direction:column;justify-content:center}}
.mk{{display:flex;align-items:center;gap:14px;font-weight:800;font-size:30px;letter-spacing:-.5px}}
h1{{font-weight:900;font-size:58px;line-height:1.03;letter-spacing:-2px;margin-top:34px}}
p{{font:500 22px/1.45 {card.MONO};color:#b9b3a7;margin-top:22px}}
.cmd{{display:inline-block;margin-top:30px;font:600 22px {card.MONO};border:1.5px solid #4a4640;border-radius:12px;padding:13px 18px}}
.cmd b{{color:{card.STAMP}}}
</style></head><body><div class="dots"></div>
<div class="l"><div class="mk"><svg width="34" height="34" viewBox="0 0 26 26"><path d="M5 2h16v19l-2-1.6-2 1.6-2-1.6-2 1.6-2-1.6-2 1.6-2-1.6-2 1.6z" fill="{card.PAPER}"/><path d="M8.5 7h9M8.5 10.5h9M8.5 14h5" stroke="{card.DESK}" stroke-width="1.6"/><circle cx="17.5" cy="14.5" r="2.4" fill="{card.STAMP}"/></svg>codewrapped</div>
<h1>Spotify Wrapped for your coding agents.</h1>
<p>Fourteen forms of paperwork about you, printed from your local logs.</p>
<div class="cmd"><b>$</b> uvx codewrapped-cli</div></div>
{cards}</body></html>"""


def inline(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def replace_once(page, rx, text, what):
    page, n = rx.subn(lambda _: text, page)
    if n != 1:
        sys.exit(f"index.html: expected exactly one {what} block, found {n}")
    return page


def main():
    s = json.load(open(os.path.join(HERE, "fake.json")))
    s.setdefault("label", "2026"); s.setdefault("year", 2026)
    if s["label"] == "all time" and s.get("year"):
        s["label"] = str(s["year"])

    out = os.path.join(HERE, "cards")
    os.makedirs(out, exist_ok=True)
    for name, build in view.CARDS.items():
        for size in card.SIZES:
            with open(os.path.join(out, f"{name}-{size}.html"), "w", encoding="utf-8") as fh:
                fh.write(build(s, size, False, False))
    print(f"cards/: {len(view.CARDS)} cards × {len(card.SIZES)} sizes")

    # the same shape the CLI hands wrap.html, minus the per-day series the page never reads
    stats = {k: v for k, v in s.items() if not k.startswith("daily_")}
    stats["roasts"] = [list(r) for r in roast.roasts(s)]
    stats["notes"] = [[r["score"], r["who"], r["big"], r["line"]] for r in roast.surfaces(s)["notes"]]
    stats["archetype"] = dict(zip(("name", "tagline", "reasons"), archetype(s)))
    stats["titles"] = [list(t) for t in roast.titles(s)]
    files = {"cards": list(view.CARDS), "meta": {k: view.CARD_META.get(k) for k in view.CARDS}, "logos": logos.all_svgs()}
    story = open(os.path.join(os.path.dirname(HERE), "codewrapped", "assets", "story.js"), encoding="utf-8").read()

    index = os.path.join(HERE, "index.html")
    page = open(index, encoding="utf-8").read()
    page = replace_once(page, STATS_RE, f"/*__SITE_STATS__*/const STATS = {inline(stats)}, FILES = {inline(files)};/*__END_SITE_STATS__*/", "__SITE_STATS__")
    page = replace_once(page, STORY_RE, "/*__STORY_JS__*/\n" + story.replace("</script", "<\\/script") + "/*__END_STORY_JS__*/", "__STORY_JS__")
    open(index, "w", encoding="utf-8").write(page)
    print("index.html (sample stats + story.js)")

    if "--png" in sys.argv:
        png = os.path.join(HERE, "og.png")
        card.shoot(og_html(s), png, (1200, 630))
        print(png)


if __name__ == "__main__":
    main()
