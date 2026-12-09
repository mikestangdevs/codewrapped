"""codewrapped: write the wrap folder (story page + every card) and open it.

<out>/index.html                  the story player, from assets/wrap.html with your stats inlined
<out>/cards/<card>-<size>.html    every card at every size (cheap: plain html)
<out>/png/<card>-<size>.png       pngs for one size (needs a chromium-family browser)
"""
import base64, concurrent.futures, functools, http.server, json, os, pathlib, socketserver, sys, webbrowser
from . import card, logos, roast

# file name -> how the renderer makes it
CARDS = {
    "receipt": lambda s, size, demo, redact: card.summary_html(s, size, demo, redact),
    "timecard": lambda s, size, demo, redact: card.timecard_html(s, "agents", size, demo),
    "models": lambda s, size, demo, redact: card.timecard_html(s, "models", size, demo),
    "review": lambda s, size, demo, redact: card.roast_html(s, size, demo, redact),
}
# the other forms live in their own modules; each exposes CARDS = {name: fn(s, size, demo, redact)}
for _mod in ("forms_a", "forms_b", "forms_c"):
    try:
        CARDS.update(__import__(f"{__package__}.{_mod}", fromlist=["CARDS"]).CARDS)
    except ImportError:
        pass
# story order: who you are, what you spent, when, who did it, then the paperwork piles up
ORDER = ["receipt", "badge", "leaderboard", "timecard", "schedule", "certificate", "models", "bingo",
         "citation", "invoice", "casefiles", "incident", "complaint", "review"]
CARDS = {k: CARDS[k] for k in ORDER if k in CARDS} | {k: v for k, v in CARDS.items() if k not in ORDER}
DEFAULT_PNGS = "all"  # every card slide in the story can then be saved
# title and one-line caption for each card, shown by the wrap page and the site
CARD_META = {
    "receipt": ("The receipt", "hours, tokens, the damage"),
    "badge": ("Hello, my name is", "your developer personality, on a sticker"),
    "leaderboard": ("The leaderboard", "your agents, ranked by hours on the clock"),
    "timecard": ("The time card", "which agent worked when"),
    "schedule": ("The shift schedule", "when you actually work, hour by hour"),
    "certificate": ("Employee of the year", "your favorite agent, framed"),
    "models": ("The models card", "who answered, by the week"),
    "bingo": ("Buzzword bingo", "every buzzword you typed, daubed"),
    "citation": ("The parking ticket", "cited for crimes against your agents"),
    "invoice": ("The invoice", "Agents & Associates LLP would like a word"),
    "casefiles": ("The case files", "your projects, in manila folders"),
    "incident": ("The incident report", "your longest session, documented"),
    "complaint": ("The complaint", "your agents filed a grievance. against you."),
    "review": ("The performance review", "findings: you. findings: them."),
}
STORY_JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "story.js")
ALIASES = {"summary": "receipt", "agents": "timecard", "roast": "review"}
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "wrap.html")


def card_names(spec):
    return list(CARDS) if spec.strip() == "all" else [card_name(c) for c in spec.split(",") if c.strip()]


def card_name(n):
    n = ALIASES.get(n.strip(), n.strip())
    if n not in CARDS:
        sys.exit(f"unknown card {n!r} (pick from {', '.join(CARDS)})")
    return n


def inline_json(x):
    # safe inside a <script> block
    return json.dumps(x, separators=(",", ":")).replace("</", "<\\/")


def write(s, out, size="portrait", pngs=("receipt", "timecard", "review"), demo=False, redact=False, png=True,
          progress=None):
    os.makedirs(os.path.join(out, "cards"), exist_ok=True)
    for name, make in CARDS.items():
        for sz in card.SIZES:
            with open(os.path.join(out, "cards", f"{name}-{sz}.html"), "w", encoding="utf-8") as fh:
                fh.write(make(s, sz, demo, redact))
    made = []
    if png and pngs:
        browser = card.find_chrome()
        if browser:
            os.makedirs(os.path.join(out, "png"), exist_ok=True)
            jobs = {f"png/{name}-{size}.png": CARDS[name](s, size, demo, redact) for name in pngs}
            if progress:
                progress(0, len(jobs))
            # each screenshot is its own headless browser launch; a few at once hides the startup cost
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
                futs = [ex.submit(card.shoot, page, os.path.join(out, rel), size, browser=browser) for rel, page in jobs.items()]
                for i, f in enumerate(concurrent.futures.as_completed(futs), 1):
                    f.result()
                    if progress:
                        progress(i, len(futs))
            made = list(jobs)
            # the share buttons attach the card itself; a page opened from disk can't read the
            # png files next to it, but it can load a script, so the bytes ride along in one
            with open(os.path.join(out, "png", "pngs.js"), "w", encoding="utf-8") as fh:
                data = {rel: base64.b64encode(open(os.path.join(out, rel), "rb").read()).decode() for rel in made}
                fh.write("window.CW_PNGS = " + json.dumps(data) + ";\n")
        else:
            print("codewrapped: no chrome/chromium/edge/brave found, skipping PNGs (the page still works).\n"
                  "  set CHROME=/path/to/browser or run: npx playwright install chromium", file=sys.stderr)
    # the story's "your agents have notes" page gets its own findings, not the review card's
    page = dict(s, roasts=roast.roasts(s, redact),
                notes=[(r["score"], r["who"], r["big"], r["line"]) for r in roast.surfaces(s, redact)["notes"]])
    try:
        from .forms_b import archetype
        name, tagline, reasons = archetype(s)
        page["archetype"] = {"name": name, "tagline": tagline, "reasons": reasons}
    except ImportError:
        name = None
    page["titles"] = roast.titles(s)
    page["post"] = roast.post(s, name, redact=redact)
    tpl = open(TEMPLATE, encoding="utf-8").read()
    files = {"png": made, "size": size, "cards": list(CARDS), "meta": {k: CARD_META.get(k) for k in CARDS},
             "logos": logos.all_svgs()}
    html = tpl.replace("/*__STATS__*/null", inline_json(page)).replace("/*__FILES__*/null", inline_json(files))
    if "/*__STORY_JS__*/" in html:  # the player shared with the site, inlined so the page stays one file
        html = html.replace("/*__STORY_JS__*/", open(STORY_JS, encoding="utf-8").read().replace("</script", "<\\/script"))
    index = os.path.join(out, "index.html")
    with open(index, "w", encoding="utf-8") as fh:
        fh.write(html)
    return index, made


def has_display():
    if sys.platform in ("darwin", "win32") or os.name == "nt":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def open_page(index):
    """open in the default browser; False when there is nowhere to show it (ssh, headless linux)"""
    if os.environ.get("SSH_CONNECTION") and sys.platform not in ("darwin", "win32") or not has_display():
        return False
    try:
        return webbrowser.open(pathlib.Path(index).absolute().as_uri())
    except webbrowser.Error:
        return False


def serve(out, host="127.0.0.1", port=8765):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=out)
    handler.log_message = lambda *a: None
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((host, port), handler) as httpd:
        shown = "localhost" if host in ("127.0.0.1", "localhost") else host
        print(f"serving your wrap at http://{shown}:{port}/  (ctrl-c to stop)")
        if host in ("127.0.0.1", "localhost"):
            print(f"  from another machine: ssh -L {port}:localhost:{port} <this host>, then open that url")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
