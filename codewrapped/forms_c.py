"""codewrapped: the leaderboard. your agents ranked by hours on the clock, pinned to the
break-room board."""
from . import card, logos, roast
from .card import PAPER, INK, INK2, RULE, STAMP, SANS, MONO, SITE, e

CORK, CORK_DARK = "#b88a57", "#9c7142"


def _num(x):
    return x if isinstance(x, (int, float)) else 0


def leaderboard_html(s, size="portrait", demo=False, redact=False):
    W, H = card.SIZES[size]
    rows_max = {"square": 5, "portrait": 7, "story": 9}[size]
    agents = sorted((a for a in s.get("agents") or [] if _num(a.get("hours")) > 0 or _num(a.get("sessions")) > 0),
                    key=lambda a: (-_num(a.get("hours")), -_num(a.get("tokens"))))[:rows_max]
    top = max([_num(a.get("hours")) for a in agents] or [1]) or 1
    fs = {"square": 22, "portrait": 24, "story": 27}[size]
    row_h = {"square": 118, "portrait": 120, "story": 136}[size]

    rows = []
    for i, a in enumerate(agents, 1):
        h = _num(a.get("hours"))
        width = max(3, h / top * 100)
        medal = '<i class="star">★</i>' if i == 1 else ""
        rows.append(f'''<div class="row{' first' if i == 1 else ''}">
  <div class="rk">{i}</div>
  <div class="lg">{logos.svg(a.get("id"), fs * 2.3, a.get("name"))}</div>
  <div class="who"><b>{e(a.get("name") or a.get("id"))}{medal}</b>
   <div class="bar"><i style="width:{width:.1f}%"></i></div>
   <span>{card.fmt_big(_num(a.get("tokens")))} tokens · {_num(a.get("sessions")):,} sessions · {card.fmt_big(_num(a.get("tool_calls")))} tool calls</span></div>
  <div class="hrs">{card.fmt_hours(h)}<small>h</small></div>
</div>''')
    if not rows:
        rows.append('<div class="empty">No one clocked in.<br>The board is spotless. Suspicious.</div>')
    if len(agents) > 1:
        last = agents[-1]
        note = roast.pick(s, "board", [
            "Ranked by hours on the clock. Ties broken by vibes.",
            "Ranked by hours on the clock. Appeals go to /dev/null.",
            f"Ranked by hours. {last.get('name') or last.get('id')}: see me after standup.",
            "Ranked by hours on the clock. Bonuses are paid in context.",
        ])
    else:
        note = roast.pick(s, "board1", [
            "Only one employee. Ranked first by default. Don't let it go to its head.",
            "A one-agent office. First place and last place, same desk.",
            "No competition on file. The trophy is a participation trophy.",
        ])
    # on the #1 row, between the name and the hours
    stamp = card.stamp("top performer", W - 140 - fs * 18.5, {"square": 150, "portrait": 150, "story": 176}[size],
                       -8, fs * .95) if len(agents) > 1 else ""

    body = f"""{'<div class="demo">DEMO DATA</div>' if demo else ''}
<div class="board"><div class="sheet">
 <i class="pin" style="left:8%"></i><i class="pin" style="right:8%"></i>
 <div class="hd"><div><div class="k">BREAK ROOM · {e(s.get('label') or '')}</div><h1>Employee rankings</h1></div>
  <div class="by">by hours<br>on the clock</div></div>
 <div class="rows">{''.join(rows)}</div>
 {stamp}
 <div class="ft"><span>{e(note)}</span><span>{e(SITE)}</span></div>
</div></div>"""
    css = f""".board{{position:absolute;inset:0;background:{CORK};
 background-image:radial-gradient(circle at 20% 30%,rgba(0,0,0,.12) 1.5px,transparent 2px),radial-gradient(circle at 70% 60%,rgba(255,255,255,.12) 1.5px,transparent 2px),
 radial-gradient(circle at 40% 80%,rgba(0,0,0,.1) 1px,transparent 1.5px);background-size:9px 9px,13px 13px,7px 7px;
 box-shadow:inset 0 0 0 26px {CORK_DARK},inset 0 0 60px rgba(0,0,0,.35)}}
.sheet{{position:absolute;left:70px;right:70px;top:{ {"square": 70, "portrait": 80, "story": 150}[size] }px;bottom:{ {"square": 70, "portrait": 80, "story": 150}[size] }px;
 background:{PAPER};transform:rotate(-.8deg);box-shadow:0 18px 30px rgba(0,0,0,.35);padding:{fs * 2.2:.0f}px {fs * 1.8:.0f}px {fs * 1.2:.0f}px;
 display:flex;flex-direction:column;font-size:{fs}px}}
.pin{{position:absolute;top:18px;width:26px;height:26px;border-radius:50%;background:radial-gradient(circle at 35% 35%,#ff7a6e,{STAMP} 60%,#8f1f17);
 box-shadow:2px 4px 4px rgba(0,0,0,.35)}}
.hd{{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px solid {INK};padding-bottom:{fs * .5:.0f}px}}
.k{{font:600 {fs * .62:.0f}px {MONO};letter-spacing:3px;color:{STAMP}}}
h1{{font:900 {fs * 2.5:.0f}px/1 {SANS};letter-spacing:-2px;margin-top:{fs * .3:.0f}px}}
.by{{font:500 {fs * .62:.0f}px/1.4 {MONO};letter-spacing:2px;color:{INK2};text-align:right;text-transform:uppercase}}
.rows{{flex:1;display:flex;flex-direction:column;justify-content:flex-start;margin-top:{fs * .4:.0f}px}}
.row{{display:grid;grid-template-columns:{fs * 1.6:.0f}px {fs * 2.6:.0f}px 1fr auto;align-items:center;gap:{fs * .7:.0f}px;
 height:{row_h}px;border-bottom:1.5px dashed {RULE}}}
.rk{{font:900 {fs * 1.5:.0f}px {SANS};color:{INK2};text-align:center}}
.first .rk{{color:{STAMP}}}
.lg svg{{display:block}}
.who{{min-width:0}}
.who b{{font:800 {fs * 1.15:.0f}px {SANS};letter-spacing:-.5px;white-space:nowrap}}
.star{{font-style:normal;color:{STAMP};margin-left:10px}}
.who span{{display:block;font:500 {fs * .6:.0f}px {MONO};color:{INK2};margin-top:{fs * .3:.0f}px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.bar{{height:{fs * .42:.0f}px;background:#e6dfcf;border-radius:3px;margin-top:{fs * .35:.0f}px;overflow:hidden}}
.bar i{{display:block;height:100%;background:{INK}}}
.first .bar i{{background:{STAMP}}}
.hrs{{font:900 {fs * 1.7:.0f}px {SANS};letter-spacing:-1px;text-align:right;min-width:{fs * 3.4:.0f}px}}
.hrs small{{font-size:.5em;color:{INK2};margin-left:2px}}
.empty{{margin:auto;text-align:center;font:700 {fs * 1.2:.0f}px/1.4 {SANS};color:{INK2}}}
.ft{{display:flex;justify-content:space-between;gap:20px;border-top:1.5px solid {INK};padding-top:{fs * .5:.0f}px;
 font:500 {fs * .58:.0f}px {MONO};color:{INK2};letter-spacing:1px}}
.ft span:last-child{{color:{INK};font-weight:700}}"""
    return card.page(W, H, body, css)


# ---------------------------------------------------------------------------- the complaint

def complaint_html(s, size="portrait", demo=False, redact=False):
    """a grievance your agents filed against you: the findings about you that the review had no room for"""
    W, H = card.SIZES[size]
    fs = {"square": 20, "portrait": 23, "story": 26}[size]
    pw, ph = W - 120, H - 120
    rows = roast.surfaces(s, redact)["complaint"][:{"square": 3, "portrait": 5, "story": 9}[size]]
    agents = [a for a in s.get("agents") or [] if _num(a.get("hours")) > 0 or _num(a.get("sessions")) > 0]
    filer = (agents[0].get("name") or agents[0].get("id")) if agents else "your agent"
    others = f" + {len(agents) - 1} co-signer{'s' if len(agents) != 2 else ''}" if len(agents) > 1 else ""
    prompts = _num(s.get("human_prompts"))
    p = max(prompts, 1)
    slang = dict(s.get("slang") or [])
    no = _num((s.get("meme") or {}).get("total"))
    hist = s.get("hour_histogram") or []
    late = sum(hist[h] for h in (22, 23, 0, 1, 2, 3, 4)) / (sum(hist) or 1) if len(hist) == 24 else 0
    hostile = slang.get("swears", 0) + slang.get("insults", 0) >= 10 or _num(s.get("caps_prompts")) / p >= .003
    grounds = [(hostile, "hostile work environment"), (late >= .15 or _num(s.get("longest_streak_days")) >= 30, "unpaid overtime"),
               (_num(s.get("short_prompts")) / p >= .15 or slang.get("actually", 0) / p >= .005, "unclear requirements"),
               (no / p >= .04 or slang.get("dont", 0) / p >= .03, "micromanagement")]
    box = lambda on, label: f'<span class="cb"><i>{"✕" if on else ""}</i>{e(label)}</span>'
    counts = "".join(f'<div class="f"><div class="fi">COUNT {i}</div><div class="fb"{card.fit(r["big"], 8, 1.5)}>{e(r["big"])}</div><div class="ft">{e(r["line"])}</div></div>'
                     for i, r in enumerate(rows, 1)) or \
        '<div class="f"><div class="fi">COUNT 0</div><div class="fb">—</div><div class="ft">Nothing to report. The complainant is suspicious of that.</div></div>'
    wants = []  # what the agents are asking for, from what they went without
    if prompts >= 50 and _num(s.get("polite")) / p < .01:
        wants.append("one (1) thank-you, in writing")
    if late >= .15:
        wants.append("a bedtime. Yours.")
    if _num((s.get("parallel") or {}).get("max")) >= 4:
        wants.append("fewer siblings")
    if slang.get("dont", 0) >= 20:
        wants.append("a spec written in the affirmative")
    relief = roast.pick(s, "comp:relief", wants or ["a complete sentence", "requirements, any", "one weekend"])
    verdict, sub = roast.pick(s, "comp:stamp", [("denied", "by you"), ("ignored", "see: all prior prompts"), ("lost", "in compaction")])
    body = f"""{'<div class="demo">DEMO DATA</div>' if demo else ''}
<div class="sheet" style="left:60px;top:60px;width:{pw}px;height:{ph}px;transform:rotate(.9deg)">
<div class="paper" style="background:#eef0e6;padding:{fs * 2.2:.0f}px {fs * 2.2:.0f}px {fs * 1.6:.0f}px">
 <div class="hdr"><span>FORM G-{_num(s.get('sessions')) % 1000:03d} · GRIEVANCE</span><span>UNION OF CODING AGENTS, LOCAL 200K</span></div>
 <div class="tt">Formal complaint</div>
 <div class="meta"><div><span>FILED BY</span><b>{e(filer)}{e(others)}</b></div><div><span>AGAINST</span><b>you</b></div><div><span>PERIOD</span><b>{e(card.period(s))}</b></div></div>
 <div class="sec">GROUNDS</div>
 <div class="boxes">{''.join(box(on, label) for on, label in grounds)}</div>
 <div class="sec">PARTICULARS</div>{counts}
 <div class="rate"><span class="rl">RELIEF SOUGHT</span><b>{e(relief)}</b></div>
 <div class="foot"><span>{e(SITE)}</span><span>retaliation is prohibited. (it's a language model.)</span></div>
 {card.stamp(verdict, pw - fs * (len(verdict) * 1.9 + 6), ph - fs * 12.5, -9, fs * 1.9, sub)}
</div></div>"""
    css = f""".paper{{font-size:{fs}px;line-height:1.35;display:flex;flex-direction:column}}
.hdr{{display:flex;justify-content:space-between;font-size:{fs * .66:.0f}px;letter-spacing:2px;color:{INK2}}}
.tt{{font-family:{SANS};font-weight:900;font-size:{fs * 2.9:.0f}px;letter-spacing:-2px;line-height:1;margin-top:{fs * .7:.0f}px}}
.meta{{display:grid;grid-template-columns:1.5fr .6fr 1.3fr;border-top:2px solid {INK};border-bottom:2px solid {INK};margin-top:{fs:.0f}px}}
.meta div{{padding:{fs * .4:.0f}px {fs * .5:.0f}px;border-left:1.5px solid {RULE};display:flex;flex-direction:column;min-width:0}}
.meta div:first-child{{border-left:0;padding-left:0}}
.meta span{{font-size:{fs * .62:.0f}px;letter-spacing:2px;color:{INK2}}}
.meta b{{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:{fs * .9:.0f}px}}
.sec{{font-size:{fs * .7:.0f}px;letter-spacing:3px;color:{STAMP};font-weight:700;margin-top:{fs * .9:.0f}px;padding-bottom:{fs * .3:.0f}px;border-bottom:1.5px solid {INK}}}
.boxes{{display:flex;flex-wrap:wrap;gap:{fs * .3:.0f}px {fs * 1.1:.0f}px;margin-top:{fs * .5:.0f}px;font-size:{fs * .85:.0f}px}}
.cb{{display:flex;align-items:center;gap:8px}}
.cb i{{width:{fs:.0f}px;height:{fs:.0f}px;border:2px solid {INK};display:inline-flex;align-items:center;justify-content:center;font-style:normal;color:{STAMP};font-weight:900;font-size:{fs * .9:.0f}px}}
.f{{display:grid;grid-template-columns:{fs * 3.6:.0f}px {fs * 6.4:.0f}px 1fr;gap:{fs * .6:.0f}px;align-items:baseline;padding:{fs * .5:.0f}px 0;border-bottom:1.5px dashed {RULE}}}
.fi{{color:{STAMP};font-size:{fs * .6:.0f}px;letter-spacing:1px;font-weight:700}}
.fb{{font-family:{SANS};font-weight:900;font-size:{fs * 1.5:.0f}px;letter-spacing:-1px;line-height:1;overflow-wrap:anywhere}}
.ft{{font-size:{fs * .86:.0f}px}}
.rate{{display:flex;gap:{fs * .9:.0f}px;align-items:baseline;margin-top:auto;padding-top:{fs:.0f}px;font-size:{fs * .95:.0f}px;max-width:58%}}
.rl{{letter-spacing:2px;color:{INK2};font-size:{fs * .7:.0f}px;white-space:nowrap}}
.foot{{display:flex;justify-content:space-between;margin-top:{fs * .9:.0f}px;padding-top:{fs * .5:.0f}px;border-top:1.5px solid {INK};font-size:{fs * .7:.0f}px;color:{INK2}}}
.foot span:first-child{{color:{INK};font-weight:700}}"""
    return card.page(W, H, body, css)


CARDS = {"leaderboard": leaderboard_html, "complaint": complaint_html}
