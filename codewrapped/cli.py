"""codewrapped: spotify wrapped for your coding agents.

reads every coding agent's local history, writes a folder with your story page and every
card, and opens it in your browser. nothing leaves your machine.
"""
import argparse, datetime as dt, json, os, sys
from . import __version__, card, roast, sources, stats, term, view


def main(argv=None):
    year_now = dt.date.today().year
    ap = argparse.ArgumentParser(prog="codewrapped", description="spotify wrapped for your coding agents. runs locally, uploads nothing.")
    when = ap.add_mutually_exclusive_group()
    when.add_argument("--year", type=int, default=None, help=f"calendar year to wrap (default: {year_now})")
    when.add_argument("--all", action="store_true", help="all time instead of one year")
    when.add_argument("--since", default=None, help="7d | 365d | YYYY-MM-DD: from then until now")
    ap.add_argument("--out", default=None, help="output folder (default: ./codewrapped-<year>)")
    ap.add_argument("--size", default="portrait", choices=list(card.SIZES), help="size of the PNGs (the page has every size)")
    ap.add_argument("--cards", default=view.DEFAULT_PNGS, help="which cards get PNGs (default: all): " + ",".join(view.CARDS))
    ap.add_argument("--no-png", action="store_true", help="skip PNGs (no browser needed)")
    ap.add_argument("--no-open", action="store_true", help="don't open the page when done")
    ap.add_argument("--serve", nargs="?", const=8765, type=int, metavar="PORT", help="serve the page over http (for headless boxes)")
    ap.add_argument("--host", default="127.0.0.1", help="address for --serve (0.0.0.0 to reach it over your LAN/tailnet)")
    ap.add_argument("--only", default=None, help="comma list of agents to read: " + ",".join(k for k in sources.SOURCES if "-" not in k))
    ap.add_argument("--tz", default=None, help="IANA zone for weekday/hour (default: system local)")
    ap.add_argument("--json", default=None, help="also write the stats JSON here")
    ap.add_argument("--from-json", default=None, help="render from a saved stats JSON instead of reading logs")
    ap.add_argument("--redact-projects", action="store_true", help="keep project names off the cards and out of --json")
    ap.add_argument("--no-cache", action="store_true", help="re-read every log instead of reusing the cache")
    ap.add_argument("--demo", action="store_true", help="stamp DEMO on the cards (for synthetic data)")
    ap.add_argument("--quiet", action="store_true", help="no header, no animation: just the summary line and the path")
    ap.add_argument("--version", action="version", version=f"codewrapped {__version__}")
    a = ap.parse_args(argv)
    t = term.Term(quiet=a.quiet)
    t.header(__version__, "spotify wrapped for your coding agents")

    if a.from_json:
        s = json.load(open(a.from_json, encoding="utf-8"))
    else:
        tz = stats.local_tz(a.tz)
        since = until = None
        if a.since:
            since, label, year = stats.parse_since(a.since, tz), stats.since_label(a.since), None
        elif a.all:
            label, year = "all time", None
        else:
            year = a.year or year_now
            since, until = stats.year_bounds(year, tz)
            label = str(year)
        collected = stats.collect(a.only.split(",") if a.only else None, not a.no_cache,
                                  lambda done, total: t.progress(done, total, "reading logs", count=False))
        t.status("tallying hours")
        s = stats.summarize(collected, since, tz, until)
        s["label"], s["year"] = label, year
    if not s["sessions"]:
        looked = ", ".join(dict.fromkeys(v[0] for v in sources.SOURCES.values()))
        sys.exit(f"no coding-agent history found for {s.get('label', 'that range')} (looked for {looked})")
    if a.redact_projects:
        s["top_projects"] = [(f"project {i}", h) for i, (_, h) in enumerate(s["top_projects"], 1)]
        s["longest_session"]["project"] = None
    if a.json:
        json.dump(s, open(a.json, "w", encoding="utf-8"), indent=1)

    if s.get("agents"):
        n = sum(1 for x in s["agents"] if x["sessions"])
        t.step(f"read {s['sessions']:,} sessions from {n} agent{'s' if n != 1 else ''}")
    out = a.out or f"codewrapped-{str(s.get('label', 'wrap')).replace(' ', '-')}"
    pngs = view.card_names(a.cards)
    index, made = view.write(s, out, a.size, pngs, a.demo, a.redact_projects, png=not a.no_png,
                             progress=lambda done, total: t.progress(done, total, "printing cards"))
    if made:
        t.step(f"printed {len(made)} card{'s' if len(made) != 1 else ''}")
    t.say()

    top = roast.roasts(s, a.redact_projects)
    line = f"{top[0][2]} {top[0][3]}" if top else None
    try:
        from .forms_b import archetype
        persona = archetype(s)[0]
    except ImportError:
        persona = None
    t.receipt(s, card.fmt_big, card.fmt_hours, line, index, made and (len(made), os.path.join(out, "png")), persona,
              [t for t, _ in roast.titles(s)])
    if a.serve:
        view.serve(out, a.host, a.serve)
    elif not a.no_open and not view.open_page(index):
        t.say("  (no browser to open here. copy the folder to your laptop, or run with --serve)")


if __name__ == "__main__":
    main()
