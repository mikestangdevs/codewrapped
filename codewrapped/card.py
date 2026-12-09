"""codewrapped: the core cards, shared helpers, and html -> png via a headless browser.

The look: your agents are staff, you get the paperwork. Paper on a dark desk, monospace,
one stamp-red accent.
  summary_html   a receipt: hours per agent, tokens, totals, one barcode bar per day
  timecard_html  a punch time card: hours per agent (or model) per week
  roast_html     a performance review: findings about you, then about your agents
The other forms live in forms_a.py and forms_b.py; view.CARDS lists them all.
"""
import datetime as dt, glob, html, math, os, pathlib, random, re, shutil, subprocess, sys, tempfile
from . import roast

SITE = "codewrapped.ai"
SIZES = {"portrait": (1080, 1350), "square": (1080, 1080), "story": (1080, 1920)}

DESK = "#161514"
PAPER, CARDSTOCK = "#f4f0e6", "#efe5cc"
INK, INK2, RULE = "#1d1c1a", "#6f6a60", "#cfc7b4"
STAMP = "#d9362b"
MONO = '"SF Mono","JetBrains Mono",Menlo,"DejaVu Sans Mono",Consolas,monospace'
SANS = '"Helvetica Neue","SF Pro Display",Inter,Arial,sans-serif'


def fmt_big(n):
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= div:
            v = n / div
            return (f"{v:.2f}" if v < 10 else f"{v:.1f}" if v < 100 else f"{v:.0f}") + suf
    return f"{int(n):,}"


def fmt_hours(h):
    return f"{h:,.0f}" if h >= 100 else f"{h:,.1f}"


def fmt_hour(h):
    return "12am" if h == 0 else "12pm" if h == 12 else f"{h % 12}{'am' if h < 12 else 'pm'}"


def pretty_model(m):
    """claude-opus-5-5 -> Opus 5.5, grok-4.7-build -> Grok 4.7 Build, gpt-6.1-sol -> GPT-6.1 Sol"""
    m = m.split("/")[-1]
    for p in ("claude-", "models/"):
        m = m[len(p):] if m.startswith(p) else m
    out = []
    for part in m.replace("_", "-").split("-"):
        if part.isdigit() and out and out[-1][-1:].isdigit():
            out[-1] += "." + part
        elif part.isdigit() and len(part) == 8:  # date stamps like 20250514
            continue
        else:
            out.append(part.upper() if part in ("gpt", "glm") else part[:1].upper() + part[1:])
    return " ".join(out).replace("GPT ", "GPT-")


def days_range(s):
    r = s["range"]
    if not r["first_event"]:
        return []
    a = dt.date.fromisoformat((r["since"] or r["first_event"])[:10])
    b = dt.date.fromisoformat(r["last_event"][:10])
    return [a + dt.timedelta(days=i) for i in range((b - a).days + 1)]


def period(s):
    days = days_range(s)
    if not days:
        return s.get("label", "")
    a, b = days[0], days[-1]
    f = lambda d: d.strftime("%b ").upper() + str(d.day)
    return f"{f(a)} – {f(b)} {b.year}" if a.year == b.year else f"{f(a)} {a.year} – {f(b)} {b.year}"


def e(x):
    return html.escape(str(x))


def torn(n=46, depth=1.4, seed=7):
    """clip-path with a torn zigzag top and bottom edge"""
    rnd = random.Random(seed)
    top = [f"{i * 100 / n:.2f}% {(depth if i % 2 else 0) + rnd.uniform(0, .4):.2f}%" for i in range(n + 1)]
    bot = [f"{100 - i * 100 / n:.2f}% {100 - (depth if i % 2 else 0) - rnd.uniform(0, .4):.2f}%" for i in range(n + 1)]
    return "polygon(" + ",".join(top + bot) + ")"


def fit(text, room, base=1.6):
    """a style attribute that shrinks a headline number too long for its column (a quoted buzzword, say).
    base is the element's usual size in em of its parent, which an inline size is measured against."""
    n = len(str(text))
    return f' style="font-size:{base * room / n:.2f}em;letter-spacing:0"' if n > room else ""


def stamp(text, x, y, rot=-12, size=44, sub=None):
    subline = f'<div style="font-size:{size * .42:.0f}px;letter-spacing:2px;margin-top:4px">{e(sub)}</div>' if sub else ""
    return (f'<div class="stamp" style="left:{x:.0f}px;top:{y:.0f}px;transform:rotate({rot}deg);font-size:{size:.0f}px">'
            f'{e(text)}{subline}</div>')


def page(W, H, body, extra_css=""):
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{H}px;overflow:hidden}}
body{{background:{DESK};font-family:{MONO};color:{INK};-webkit-font-smoothing:antialiased;position:relative}}
body:before{{content:"";position:absolute;inset:0;background:
 radial-gradient(900px 700px at 20% 0%,rgba(255,240,210,.07),transparent 70%),
 repeating-linear-gradient(90deg,rgba(255,255,255,.012) 0 2px,transparent 2px 7px)}}
.sheet{{position:absolute;filter:drop-shadow(0 30px 40px rgba(0,0,0,.55)) drop-shadow(0 4px 6px rgba(0,0,0,.4))}}
.paper{{background:{PAPER};width:100%;height:100%;position:relative;overflow:hidden}}
.paper:after{{content:"";position:absolute;inset:0;pointer-events:none;background:
 radial-gradient(600px 400px at 85% 10%,rgba(120,100,60,.07),transparent 70%),
 radial-gradient(500px 500px at 10% 90%,rgba(120,100,60,.06),transparent 70%)}}
.stamp{{position:absolute;z-index:5;color:{STAMP};border:5px solid {STAMP};border-radius:10px;padding:8px 18px 10px;
 font-family:{SANS};font-weight:900;letter-spacing:3px;text-transform:uppercase;line-height:1;text-align:center;
 opacity:.86;mix-blend-mode:multiply;box-shadow:inset 0 0 0 3px {PAPER},inset 0 0 0 6px {STAMP};white-space:nowrap}}
.demo{{position:absolute;z-index:9;top:16px;right:16px;font:700 15px {MONO};letter-spacing:2px;color:{DESK};background:#f5d547;padding:5px 10px;border-radius:4px}}
{extra_css}
</style></head><body>{body}</body></html>"""


# ---------------------------------------------------------------------------- receipt

def barcode(s, w, h):
    days = days_range(s)
    if not days:
        return ""
    hours = s.get("daily_hours") or {}
    peak = max(hours.values() or [1]) or 1
    streak = set()
    if s.get("longest_streak_end") and s.get("longest_streak_days", 0) > 1:
        end = dt.date.fromisoformat(s["longest_streak_end"])
        streak = {end - dt.timedelta(days=i) for i in range(s["longest_streak_days"])}
    step = w / len(days)
    bw = max(1.0, step * .62)
    bars = []
    for i, d in enumerate(days):
        v = hours.get(d.isoformat(), 0)
        if v <= 0:
            continue
        bh = h * (.35 + .65 * math.sqrt(v / peak))
        col = STAMP if d in streak else INK
        bars.append(f'<rect x="{i * step:.2f}" y="{h - bh:.1f}" width="{bw:.2f}" height="{bh:.1f}" fill="{col}"/>')
    return f'<svg width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.0f} {h:.0f}">{"".join(bars)}</svg>'


def summary_html(s, size="portrait", demo=False, redact=False):
    W, H = SIZES[size]
    pw = {"square": 620, "portrait": 700, "story": 780}[size]
    ph = H - {"square": 70, "portrait": 90, "story": 150}[size]
    fs = {"square": 19, "portrait": 23, "story": 27}[size]
    left, top = (W - pw) // 2, (H - ph) // 2
    agents = [a for a in s.get("agents", []) if a["hours"] > 0]
    shown = agents[:{"square": 3, "portrait": 4, "story": 6}[size]]
    rest = agents[len(shown):]

    def row(l, r, cls=""):
        return f'<div class="r {cls}"><span>{l}</span><span>{r}</span></div>'
    dash = '<div class="dash"></div>'
    items = "".join(row(e(a["name"]), f"{fmt_hours(a['hours'])} h") for a in shown)
    if rest:
        items += row(f"Other ({len(rest)})", f"{fmt_hours(sum(a['hours'] for a in rest))} h")
    tk = s["tokens"]
    reread = tk.get("cache_read", 0) / tk["total"] if tk["total"] else 0
    lines = [row("Tokens", fmt_big(tk["total"]))]
    if reread > .3:
        lines.append(row("&nbsp;&nbsp;re-read (cache)", f"{reread * 100:.0f}%", "sub"))
    lines += [row("Tool calls", fmt_big(s["tool_calls"])), row("Prompts", f"{s.get('human_prompts', 0):,}")]
    if size != "square":
        lines += [row('Said "no"', f"{s['meme']['total']:,}"), row('Said "please"', f"{s.get('polite', 0):,}")]
    bh = s.get("busiest_hour")
    misc = [row("Streak", f"{s['longest_streak_days']} days")]
    if bh is not None:
        misc.append(row("Peak hour", fmt_hour(bh).upper()))
    if size == "story":
        misc.append(row("Longest sitting", f"{s['longest_session']['hours']:g} h"))
        misc.append(row("Busiest day", (s.get("busiest_weekday") or "-")[:3].upper()))
    top = roast.surfaces(s, redact)["note"]  # not one of the review card's findings
    note = ""
    if top and size != "square":
        note = f'<div class="note">CASHIER\'S NOTE: {e(top["big"])} {e(top["line"])}</div>'
    order = f"#{s['sessions']:06d}"
    n_agents = len(agents)
    body = f"""{'<div class="demo">DEMO DATA</div>' if demo else ''}
<div class="sheet" style="left:{left}px;top:50%;width:{pw}px;max-height:{ph}px;transform:translateY(-50%) rotate(-1.2deg)">
<div class="paper" style="clip-path:{torn()};padding:{fs * 2.6:.0f}px {fs * 2:.0f}px {fs * 2.8:.0f}px">
 <div class="c logo">CODEWRAPPED</div>
 <div class="c" style="color:{INK2}">your coding agents, itemized</div>
 {dash}
 {row("DATE", period(s))}{row("ORDER", order)}{row("SERVED BY", f"{n_agents} agent{'s' if n_agents != 1 else ''}")}
 {dash}
 {row("ITEM", "QTY", "hd")}{items}
 {dash}
 {''.join(lines)}
 {dash}
 {''.join(misc)}
 <div class="dash dbl"></div>
 <div class="r total"><span>TOTAL</span><span>{fmt_hours(s['active_hours'])} HRS</span></div>
 <div class="dash dbl"></div>
 {note}
 <div class="bc">{barcode(s, pw - fs * 4, fs * 3.4)}{stamp("paid in tokens", -fs * .6, fs * 1.4, -11, fs * 1.5)}</div>
 <div class="c" style="font-size:{fs * .7:.0f}px;letter-spacing:{fs * .3:.0f}px;color:{INK2}">{e(period(s).replace(' – ', ' · '))}</div>
 <div class="c" style="margin-top:{fs * .6:.0f}px">*** NO REFUNDS ON TOKENS ***</div>
 <div class="c" style="color:{INK2}">thank you, come again. (you will.) · <b style="color:{INK}">{e(SITE)}</b></div>
</div></div>"""
    css = f""".paper{{font-size:{fs}px;line-height:1.4}}
.c{{text-align:center}}
.logo{{font-family:{SANS};font-weight:900;font-size:{fs * 2.3:.0f}px;letter-spacing:-1px;line-height:1.1;margin-bottom:{fs * .2:.0f}px}}
.r{{display:flex;justify-content:space-between;gap:16px;white-space:nowrap}}
.r span:first-child{{overflow:hidden;text-overflow:ellipsis}}
.r.hd{{color:{INK2}}}
.r.sub{{color:{INK2};font-size:{fs * .85:.0f}px}}
.r.total{{font-family:{SANS};font-weight:900;font-size:{fs * 1.7:.0f}px;letter-spacing:-.5px;line-height:1.3}}
.dash{{border-top:2px dashed {INK};opacity:.55;margin:{fs * .5:.0f}px 0}}
.dash.dbl{{border-top:5px double {INK};opacity:.8}}
.note{{font-size:{fs * .8:.0f}px;line-height:1.45;margin:{fs * .4:.0f}px 0 {fs * .2:.0f}px;text-transform:uppercase}}
.bc{{display:flex;justify-content:center;margin-top:{fs * .6:.0f}px;position:relative}}"""
    return page(W, H, body, css)


# ---------------------------------------------------------------------------- time card

def short_name(n, k=9):
    n = n.replace("Claude Code", "Claude").replace("Gemini CLI", "Gemini").replace("Antigravity", "Antigrav")
    return n[:k].upper()


def timecard_html(s, kind="agents", size="portrait", demo=False):
    W, H = SIZES[size]
    if kind == "agents":
        daily = s.get("daily_agents") or {}
        cols = [a for a in s.get("agents", []) if a["hours"] > 0]
        keys = [a["id"] for a in cols][:5]
        names = {a["id"]: short_name(a["name"]) for a in cols}
        unit, fmt = "h", lambda v: ((f"{v:.0f}" if v >= 10 else f"{v:.1f}") if v >= .05 else "")
        title, who = "TIME CARD", "your agents"
    else:
        daily = s.get("daily_models") or {}
        tot = {}
        for m in daily.values():
            for k, v in m.items():
                tot[k] = tot.get(k, 0) + v
        keys = sorted(tot, key=tot.get, reverse=True)[:5]
        names = {k: short_name(pretty_model(k), 10) for k in keys}
        unit, fmt = "", lambda v: fmt_big(v) if v else ""
        title, who = "TIME CARD", "your models (responses)"
    days = days_range(s)
    max_rows = {"square": 14, "portrait": 22, "story": 34}[size]
    per = 7
    while math.ceil(len(days) / per) > max_rows:
        per += 7
    buckets = [days[i:i + per] for i in range(0, len(days), per)]
    grid = [[sum((daily.get(d.isoformat()) or {}).get(k, 0) for d in b) for k in keys] for b in buckets]
    if kind == "agents":  # wall-clock hours: agents running side by side count once
        dh = s.get("daily_hours") or {}
        rowtot = [sum(dh.get(d.isoformat(), 0) for d in b) for b in buckets]
    else:
        rowtot = [sum(r) for r in grid]
    busiest = max(range(len(grid)), key=lambda i: rowtot[i]) if grid else -1
    peak = max([v for r in grid for v in r] or [1]) or 1
    pw, ph = W - 120, H - 120
    fs = {"square": 18, "portrait": 21, "story": 23}[size]
    head = "".join(f"<th>{e(names[k])}</th>" for k in keys)
    rows = []
    for i, (b, r) in enumerate(zip(buckets, grid)):
        cells = "".join(
            f'<td style="opacity:{.35 + .65 * math.sqrt(v / peak):.2f}">{fmt(v)}</td>' if v else '<td class="nil">·</td>'
            for v in r)
        cls, ot = (' class="ot"', '<em>OVERTIME</em>') if i == busiest else ("", "")
        rows.append(f'<tr{cls}><th class="wk">{b[0].strftime("%b %d").upper()}{ot}</th>{cells}<td class="tot">{fmt(rowtot[i])}</td></tr>')
    totals = "".join(f"<td>{fmt(sum(r[j] for r in grid))}</td>" for j in range(len(keys)))
    per_label = "WEEK OF" if per == 7 else f"{per // 7} WKS FROM"
    body = f"""{'<div class="demo">DEMO DATA</div>' if demo else ''}
<div class="sheet" style="left:60px;top:60px;width:{pw}px;height:{ph}px;transform:rotate(.8deg)">
<div class="paper" style="background:{CARDSTOCK};border-radius:6px;padding:{fs * 2.2:.0f}px {fs * 2:.0f}px {fs * 1.4:.0f}px">
 <div class="hole"></div>
 <div class="tt">{title}</div>
 <div class="meta"><span>NAME <b>{e(who)}</b></span><span>PERIOD <b>{e(period(s))}</b></span></div>
 <div class="meta"><span>SUPERVISOR <b>you</b></span><span>PAID IN <b>{fmt_big(s['tokens']['total'])} tokens</b></span></div>
 <table><thead><tr><th class="wk">{per_label}</th>{head}<th class="tot">TOTAL</th></tr></thead>
 <tbody>{''.join(rows)}</tbody>
 <tfoot><tr><th class="wk">TOTAL</th>{totals}<td class="tot">{fmt(sum(rowtot))}{unit}</td></tr></tfoot></table>
 <div class="sig"><span>APPROVED BY</span><span class="line"></span><span style="color:{INK2}">your agent, probably</span></div>
 <div class="foot"><span>{e(SITE)}</span><span>DO NOT FOLD, SPINDLE OR MUTILATE</span></div>
</div></div>"""
    css = f""".paper{{font-size:{fs}px;line-height:1.3;display:flex;flex-direction:column}}
.hole{{position:absolute;left:50%;top:{fs * .7:.0f}px;width:{fs * 2.6:.0f}px;height:{fs * .9:.0f}px;margin-left:-{fs * 1.3:.0f}px;border-radius:{fs}px;background:{DESK}}}
.tt{{font-family:{SANS};font-weight:900;font-size:{fs * 3:.0f}px;letter-spacing:-1px;line-height:1;margin-top:{fs * .4:.0f}px}}
.meta{{display:flex;justify-content:space-between;color:{INK2};margin-top:{fs * .5:.0f}px;border-bottom:1.5px solid {INK};padding-bottom:{fs * .3:.0f}px}}
.meta b{{color:{INK};font-weight:600}}
table{{width:100%;border-collapse:collapse;margin-top:{fs:.0f}px;table-layout:fixed;flex:1}}
th,td{{border:1.5px solid {RULE};text-align:center;padding:0 4px;white-space:nowrap;overflow:hidden}}
thead th{{font-size:{fs * .8:.0f}px;color:{INK2};font-weight:600;padding:{fs * .35:.0f}px 4px;border-bottom:2px solid {INK}}}
th.wk{{text-align:left;color:{INK2};font-weight:500;width:24%;font-size:{fs * .85:.0f}px}}
td{{font-weight:700;color:{INK}}}
td.nil{{color:{RULE};font-weight:400}}
td.tot,th.tot{{border-left:2px solid {INK};width:17%}}
tr.ot td,tr.ot th.wk{{color:{STAMP};opacity:1 !important}}
tr.ot th.wk em{{display:inline-block;margin-left:8px;transform:rotate(-7deg);font:900 {fs * .55:.0f}px {SANS};font-style:normal;letter-spacing:1px;color:{STAMP};border:2px solid {STAMP};border-radius:4px;padding:1px 4px;vertical-align:middle}}
tfoot td,tfoot th{{border-top:2px solid {INK};padding:{fs * .35:.0f}px 4px;color:{INK};font-weight:800}}
.sig{{display:flex;align-items:flex-end;gap:14px;margin-top:{fs * 1.2:.0f}px;color:{INK2}}}
.sig .line{{flex:1;border-bottom:1.5px solid {INK};height:{fs:.0f}px}}
.foot{{display:flex;justify-content:space-between;margin-top:{fs * .9:.0f}px;font-size:{fs * .7:.0f}px;letter-spacing:2px;color:{INK2}}}
.foot span:first-child{{color:{INK};font-weight:700;letter-spacing:0;font-size:{fs * .85:.0f}px}}"""
    return page(W, H, body, css)


# ---------------------------------------------------------------------------- performance review

def roast_html(s, size="portrait", demo=False, redact=False):
    W, H = SIZES[size]
    n_you, n_agent = {"square": (2, 1), "portrait": (3, 2), "story": (5, 3)}[size]
    sf = roast.surfaces(s, redact)
    you, agent = sf["you"][:n_you], sf["agent"][:n_agent]
    ticked, verdict, blame = roast.verdict(s, redact)
    fs = {"square": 21, "portrait": 24, "story": 26}[size]
    pw, ph = W - 120, H - 120

    def findings(rows, start):
        if not rows:
            return '<div class="f"><div class="fi">--</div><div class="fb">0</div><div class="ft">findings. Suspiciously clean.</div></div>'
        return "".join(
            f'<div class="f"><div class="fi">{start + i:02d}</div><div class="fb"{fit(r["big"], 11)}>{e(r["big"])}</div><div class="ft">{e(r["line"])}</div></div>'
            for i, r in enumerate(rows))
    box = lambda label, on: f'<span class="cb"><i>{"✕" if on else ""}</i>{label}</span>'
    body = f"""{'<div class="demo">DEMO DATA</div>' if demo else ''}
<div class="sheet" style="left:60px;top:60px;width:{pw}px;height:{ph}px;transform:rotate(-.7deg)">
<div class="paper" style="padding:{fs * 2.2:.0f}px {fs * 2.2:.0f}px {fs * 1.6:.0f}px">
 <div class="hdr"><span>FORM CW-{s['sessions'] % 1000:03d}</span><span>CONFIDENTIAL-ISH</span></div>
 <div class="tt">Performance review</div>
 <div class="meta"><div><span>EMPLOYEE</span><b>you</b></div><div><span>REVIEWER</span><b>your agents</b></div><div><span>PERIOD</span><b>{e(period(s))}</b></div></div>
 <div class="sec">FINDINGS: YOU</div>{findings(you, 1)}
 <div class="sec">FINDINGS: YOUR AGENTS</div>{findings(agent, len(you) + 1)}
 <div class="rate"><span class="rl">OVERALL</span>{box("exceeds", ticked == 0)}{box("meets", ticked == 1)}{box("needs improvement", ticked == 2)}</div>
 <div class="foot"><span>{e(SITE)}</span><span>employee signature ____________</span></div>
 {stamp(verdict, pw - fs * (min(len(verdict), 17) * 1.0 + 2.8), ph - fs * 13, -8, fs * 1.3 * min(1, 17 / len(verdict)), blame)}
</div></div>"""
    css = f""".paper{{font-size:{fs}px;line-height:1.35;display:flex;flex-direction:column}}
.hdr{{display:flex;justify-content:space-between;font-size:{fs * .7:.0f}px;letter-spacing:2px;color:{INK2}}}
.tt{{font-family:{SANS};font-weight:900;font-size:{fs * 2.9:.0f}px;letter-spacing:-2px;line-height:1;margin-top:{fs * .7:.0f}px}}
.meta{{display:grid;grid-template-columns:.8fr 1fr 1.6fr;border-top:2px solid {INK};border-bottom:2px solid {INK};margin-top:{fs:.0f}px}}
.meta div{{padding:{fs * .4:.0f}px {fs * .5:.0f}px;border-left:1.5px solid {RULE};display:flex;flex-direction:column}}
.meta div:first-child{{border-left:0;padding-left:0}}
.meta span{{font-size:{fs * .62:.0f}px;letter-spacing:2px;color:{INK2}}}
.meta b{{font-weight:600;white-space:nowrap}}
.sec{{font-size:{fs * .7:.0f}px;letter-spacing:3px;color:{STAMP};font-weight:700;margin-top:{fs * 1.1:.0f}px;padding-bottom:{fs * .3:.0f}px;border-bottom:1.5px solid {INK}}}
.f{{display:grid;grid-template-columns:{fs * 1.6:.0f}px {fs * 8:.0f}px 1fr;gap:{fs * .6:.0f}px;align-items:baseline;padding:{fs * .55:.0f}px 0;border-bottom:1.5px dashed {RULE}}}
.fi{{color:{INK2};font-size:{fs * .75:.0f}px}}
.fb{{font-family:{SANS};font-weight:900;font-size:{fs * 1.6:.0f}px;letter-spacing:-1px;line-height:1;overflow-wrap:anywhere}}
.ft{{font-size:{fs * .9:.0f}px}}
.rate{{display:flex;gap:{fs * 1.1:.0f}px;align-items:center;margin-top:auto;padding-top:{fs:.0f}px;font-size:{fs * .85:.0f}px;flex-wrap:wrap}}
.rl{{letter-spacing:2px;color:{INK2};font-size:{fs * .7:.0f}px}}
.cb{{display:flex;align-items:center;gap:8px}}
.cb i{{width:{fs:.0f}px;height:{fs:.0f}px;border:2px solid {INK};display:inline-flex;align-items:center;justify-content:center;font-style:normal;color:{STAMP};font-weight:900;font-size:{fs * .9:.0f}px}}
.foot{{display:flex;justify-content:space-between;margin-top:{fs * .9:.0f}px;padding-top:{fs * .5:.0f}px;border-top:1.5px solid {INK};font-size:{fs * .75:.0f}px;color:{INK2}}}
.foot span:first-child{{color:{INK};font-weight:700}}"""
    return page(W, H, body, css)


def find_chrome():
    """a chromium-family browser for headless screenshots, on macOS, linux or windows (None if absent)"""
    env = os.environ.get("CHROME")
    if env and os.path.exists(env):
        return env
    for c in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome",
              "microsoft-edge", "msedge", "brave-browser", "brave"):
        if shutil.which(c):
            return shutil.which(c)
    home = os.path.expanduser("~")
    pf, pf86, local = (os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))
    fixed = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Chromium.app/Contents/MacOS/Chromium",
             "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
             "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
             "/opt/google/chrome/chrome", "/snap/bin/chromium",
             os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"),
             os.path.join(local, "Google", "Chrome", "Application", "chrome.exe"),
             os.path.join(pf86, "Microsoft", "Edge", "Application", "msedge.exe"),
             os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe")]
    for p in fixed:
        if os.path.isabs(p) and os.path.exists(p):
            return p
    # browsers that playwright / puppeteer downloaded (common on headless linux boxes); newest first
    found = glob.glob(os.path.join(home, ".cache", "ms-playwright", "chromium-*", "chrome-*", "chrome"))
    found += glob.glob(os.path.join(home, ".cache", "ms-playwright", "chromium-*", "chrome-*", "chrome.exe"))
    found += glob.glob(os.path.join(home, ".cache", "puppeteer", "chrome", "*", "chrome-*", "chrome"))
    found += glob.glob(os.path.join(local, "ms-playwright", "chromium-*", "chrome-*", "chrome.exe"))
    if found:
        return sorted(found, key=lambda f: [int(x) for x in re.findall(r"\d+", f)])[-1]
    return None


def chrome():
    return find_chrome() or sys.exit("need Chrome, Chromium, Edge or Brave to render the PNGs. set CHROME=/path/to/browser,\n"
                                     "or install one with: npx playwright install chromium")


def shoot(page_html, png, size, html_out=None, browser=None):
    W, H = SIZES[size] if isinstance(size, str) else size
    with tempfile.TemporaryDirectory() as td:
        hp = os.path.join(td, "card.html")
        open(hp, "w", encoding="utf-8").write(page_html)
        if html_out:
            open(html_out, "w", encoding="utf-8").write(page_html)
        subprocess.run([browser or chrome(), "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                        "--no-first-run", "--no-default-browser-check", f"--user-data-dir={os.path.join(td, 'profile')}",
                        f"--window-size={W},{H}", "--force-device-scale-factor=1", "--virtual-time-budget=300",
                        f"--screenshot={os.path.abspath(png)}", pathlib.Path(hp).as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return png
