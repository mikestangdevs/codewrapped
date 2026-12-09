"""codewrapped: four more pieces of paperwork.

  badge      a "HELLO my name is" sticker with your developer personality (see archetype)
  schedule   a weekly shift roster: when you actually work, weekday x hour
  casefiles  manila case folders, one per top project
  incident   an incident report for your longest session
"""
import datetime as dt, math
from . import card, roast
from .roast import lvl, lin
from .card import DESK, PAPER, INK, INK2, RULE, STAMP, MONO, SANS, SITE, e, stamp, page

MARKER = '"Marker Felt","Chalkboard SE","Comic Sans MS","Bradley Hand",cursive'
MANILA, MANILA_EDGE = "#e9d3a0", "#cdb27a"
DAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
# your most-used phrase, as the last thing anyone heard you say (incident report)
LAST_WORDS = {"just": "just one more thing", "fix it": "fix it", "try again": "try again", "keep going": "keep going",
              "still broken": "it's still broken", "same error": "same error", "ship it": "ship it", "lfg": "lfg",
              "actually": "actually, one more thing"}


def _n(x):
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def _period(s):
    try:
        return card.period(s)
    except (KeyError, TypeError, ValueError):
        return str(s.get("label") or "this year")


def _days(s):
    try:
        return card.days_range(s)
    except (KeyError, TypeError, ValueError):
        return []


def _demo(demo):
    return '<div class="demo">DEMO DATA</div>' if demo else ""


def _sheet(W, H, pad, rot, inner, bg=PAPER, radius=6, extra=""):
    return (f'<div class="sheet" style="left:{pad}px;top:{pad}px;width:{W - 2 * pad}px;height:{H - 2 * pad}px;'
            f'transform:rotate({rot}deg)"><div class="paper" style="background:{bg};border-radius:{radius}px;{extra}">'
            f'{inner}</div></div>')


# ---------------------------------------------------------------------------- archetype

def archetype(s):
    """(name, tagline, [reasons]): the strongest-scoring developer personality"""
    return _personalities(s)[0]


def _personalities(s):
    """every personality as (name, tagline, [reasons]), strongest first"""
    prompts = _n(s.get("human_prompts"))
    hours = _n(s.get("active_hours"))
    no = _n((s.get("meme") or {}).get("total"))
    hist = s.get("hour_histogram") or [0] * 24
    late = sum(_n(hist[h]) for h in (22, 23, 0, 1, 2, 3, 4)) if len(hist) == 24 else 0
    tot_h = sum(_n(v) for v in hist) or hours or 1
    week = s.get("week_hours")
    if week and len(week) == 7:
        nine5 = sum(_n(week[d][h]) for d in range(5) for h in range(9, 17))
    else:
        nine5 = sum(_n(hist[h]) for h in range(9, 17)) * 5 / 7 if len(hist) == 24 else 0
    buzz = sum(_n(c) for _, c in ((s.get("buzz") or {}).get("you") or []))
    tools = dict(s.get("top_tools") or [])
    calls = _n(s.get("tool_calls"))
    agent_calls = _n(tools.get("Agent")) + _n(tools.get("SendMessage"))
    ls = _n((s.get("longest_session") or {}).get("hours"))
    agents = [a for a in s.get("agents") or [] if _n(a.get("hours")) >= .5]
    top_share = _n(agents[0]["hours"]) / (sum(_n(a["hours"]) for a in agents) or 1) if agents else 0
    chars = _n(s.get("prompt_chars_avg"))
    polite = _n(s.get("polite"))
    p = max(prompts, 1)
    top_tool = (s.get("top_tools") or [["", 0]])[0][0]
    tok = s.get("tokens") or {}
    tph = _n(tok.get("total")) / hours if hours >= 10 else 0
    cache = _n(tok.get("cache_read")) / _n(tok.get("total")) if _n(tok.get("total")) >= 1e8 else 0
    short = _n(s.get("short_prompts"))
    crowded = _n((s.get("parallel") or {}).get("hours_3plus"))
    slang = dict(s.get("slang") or [])
    broken = sum(_n(slang.get(k)) for k in ("still broken", "same error", "try again", "fix it"))

    real = roast.real_agents(s)
    real_share = max((_n(a["hours"]) for a in real), default=0) / (sum(_n(a["hours"]) for a in real) or 1)
    agent_calls = max(agent_calls, roast.subagent_calls(s))
    wknd = sum(_n(v) for d in (5, 6) for v in week[d]) / tot_h if week and len(week) == 7 else 0
    streak = _n(s.get("longest_streak_days"))
    bash = _n(tools.get("Bash")) / calls if calls else 0
    caps = _n(s.get("caps_prompts"))
    yolo = sum(_n(slang.get(k)) for k in ("ship it", "lfg", "yolo", "vibes", "lgtm", "cooked"))
    tag = lambda name, *options: roast.pick(s, "tag:" + name, options)
    g = lambda *keys: sum(_n(slang.get(k)) for k in keys)
    founder = g("startup", "scale", "mvp")
    rage = g("swears", "insults") + _n(dict((s.get("meme") or {}).get("by_word") or []).get("wtf"))
    cowboy = g("push to main", "ship it", "yolo", "for now")
    backseat = g("dont", "i said", "why did you")

    # (name, tagline, score 0..1, why). every score is "how far past normal", so the winner is
    # the thing you overdo most. the commonest traits are capped so they don't win by default.
    cands = [
        ("The Night Shift", tag("night", "Does their best work when the office is empty and the light is blue.",
                                "Clocks in when everyone else clocks out. Nobody asked them to."),
         lin(late / tot_h, .2, .55), f"{late / tot_h * 100:.0f}% of your hours were after 10pm"),
        ("The Micromanager", tag("micro", "Reads every diff. Rejects most of them. Out loud.",
                                 "Trusts the agent completely, one “no” at a time."),
         lvl(no / p, .04, .15), f'told it "no" {int(no):,} times'),
        ("The Buzzword Champion", tag("buzz", "Speaks fluent deck. Prompts in bullet points.",
                                      "Could pitch a for-loop to investors."),
         lvl(buzz / p, .005, .05), f"{int(buzz):,} buzzwords typed, to a computer"),
        ("The Delegator", tag("deleg", "Why do it yourself when an agent can spawn an agent?",
                              "Has agents for their agents. Reads none of the minutes."),
         lvl(agent_calls / max(calls, 1), .003, .03), f"{int(agent_calls):,} jobs handed to subagents"),
        ("The Marathoner", tag("marathon", "Hydration is a suggestion. Sessions are a lifestyle.",
                               "Sat down once. Technically still sitting."),
         lvl(ls, 6, 20), f"one sitting lasted {ls:g} hours"),
        ("The Polyamorist", tag("poly", "Never met an agent they wouldn't try.",
                                "Loyal to no model. Benchmarks them all on feelings."),
         lin(len(real), 2.5, 6) * (1 if real_share < .75 else .5), f"{len(real)} different agents on staff"),
        ("The Loyalist", tag("loyal", "Found their agent. Stopped looking.",
                             "One agent. For better or worse. Mostly worse, some weeks."),
         .3 * lin(top_share, .9, 1) if agents else 0,
         f"{top_share * 100:.0f}% of hours with {agents[0]['name'] if agents else 'one agent'}"),
        ("The Novelist", tag("novel", "Every prompt is a chapter. Some are a trilogy.",
                             "Writes the spec, the context and the backstory. Every time."),
         lvl(chars, 500, 3000), f"{int(chars):,} characters per prompt, on average"),
        ("The Polite One", tag("polite", "Says please to the machine. Will be spared.",
                               "Thanks the model. Holds the door for the Roomba."),
         lvl(polite / p, .03, .15), f"{int(polite):,} pleases and thank-yous"),
        ("The Tokenmaxxer", tag("tokens", "Measures productivity in tokens. Has never once looked at the bill.",
                                "A one-person load test for the entire industry."),
         lvl(tph, 30e6, 150e6), f"{tph / 1e6:,.0f}M tokens an hour"),
        ("The Context Hoarder", tag("cache", "Pastes the whole repo. Every time. Just in case.",
                                    "Never met a context window they couldn't fill."),
         lin(cache, .93, .995), f"{cache * 100:.0f}% of tokens were re-reading context"),
        ("The One-Word Prompter", tag("short", "“fix”. “again”. “no”. A poet of few words.",
                                      "Communicates in grunts. Ships anyway."),
         lin(short / p, .2, .5), f"{short / p * 100:.0f}% of prompts under 15 characters"),
        ("The Middle Manager", tag("mgr", "Runs four agents at once and calls it a standup.",
                                   "Hasn't written code in weeks. Has opinions on all of it."),
         lin(crowded / max(hours, 1), .05, .3), f"{crowded:,.0f} hours with 3+ sessions going at once"),
        ("The Broken Record", tag("broken", "Same error. Same prompt. Different result, hopefully.",
                                  "“Try again” is a strategy if you say it enough."),
         lvl(broken / p, .015, .08), f'said "still broken" or "try again" {int(broken):,} times'),
        ("The 9-to-5er", tag("nine5", "Clocks in, ships, clocks out. Suspiciously healthy.",
                             "Has hobbies. Has seen the sun. Deeply out of place here."),
         lin(nine5 / tot_h, .5, .85), f"{nine5 / tot_h * 100:.0f}% of hours on weekdays, 9 to 5"),
        ("The Weekend Warrior", tag("wknd", "Has a day job. This isn't it.",
                                    "Saturday is for shipping. So is Sunday. So was the wedding."),
         lin(wknd, .25, .45), f"{wknd * 100:.0f}% of your hours were on weekends"),
        ("The Machine", tag("streak", "Hasn't missed a day. Hasn't seen the sun.",
                            "Days off are a rumor they once heard."),
         lvl(streak, 30, 200), f"{int(streak)} days in a row without a day off"),
        ("The Terminal Case", tag("bash", "Every problem is a Bash problem if you believe.",
                                  "Has an agent with fifty tools. Uses one."),
         lin(bash, .55, .9), f"{bash * 100:.0f}% of tool calls were Bash"),
        ("The Shouter", tag("caps", "ALL CAPS. ALL THE TIME. IT HELPS.",
                            "Believes the model can hear tone. Types accordingly."),
         lvl(caps / p, .002, .03), f"{int(caps):,} prompts in ALL CAPS"),
        ("The Founder", tag("founder", "Pre-revenue. Post-token. The deck is in the prompt history.",
                            "Building a unicorn. Current valuation: one invoice from a model provider."),
         lvl(founder / p, .004, .04), f'mentioned launch, scale or MRR {int(founder):,} times'),
        ("The Rage Prompter", tag("rage", "Debugs by volume. The model has heard things.",
                                  "Types like the keyboard owes them money."),
         lvl(rage / p, .004, .04), f"{int(rage):,} swears, insults and “wtf”s, typed at software"),
        ("The Cowboy", tag("cowboy", "Pushes to main. Reverts on main. Lives on main.",
                           "Code review is something that happens to other people."),
         lvl(cowboy / p, .002, .02), f'said "push to main", "ship it" or "for now" {int(cowboy):,} times'),
        ("The Backseat Driver", tag("backseat", "“Don't.” “I said don't.” “Why did you.”",
                                    "Lets the agent drive. Narrates every turn. Grabs the wheel."),
         lvl(backseat / p, .03, .2), f"{int(backseat):,} “don't”s, “I told you”s and “why did you”s"),
        ("The Vibe Coder", tag("vibe", "Ships first. Reads the diff never.",
                               "lgtm is a lifestyle. Tests are a vibe killer."),
         lvl(yolo / p, .002, .02), f'said "ship it", "lgtm" or "yolo" {int(yolo):,} times'),
    ]
    if hours <= 0 and prompts <= 0:
        return [("The Intern", "Just got here. Hasn't broken anything yet.", ["no hours logged", "no prompts typed", "a clean record"])]
    ranked = sorted(cands, key=lambda c: (-c[2], c[0]))
    out = []
    for i, (name, tag, score, why) in enumerate(ranked):
        reasons = [roast.singular(r) for r in [why] + [c[3] for c in ranked if c[0] != name and c[2] > .2][:4]]
        if top_tool and calls:
            reasons.append(f"favorite tool: {top_tool}")
        out.append((name, tag, reasons[:5]))
    return out


# ---------------------------------------------------------------------------- badge

def badge_html(s, size="portrait", demo=False, redact=False):
    W, H = card.SIZES[size]
    ranked = _personalities(s)
    name, tag, reasons = ranked[0]
    reasons = reasons[:{"square": 2, "portrait": 3, "story": 5}[size]]
    from .roast import titles
    aka = ([t for t, _ in titles(s)[:2]] or [r[0] for r in ranked[1:3]]) if size != "square" else []
    bw = {"square": 800, "portrait": 860, "story": 900}[size]
    bh = {"square": 880, "portrait": 1000, "story": 1460}[size]
    left, top = (W - bw) // 2, (H - bh) // 2 + 40
    words = name.split()
    longest = max(len(w) for w in words)
    nfs = min(150 if size != "story" else 170, int(bw * 1.55 / max(longest, 6)))
    if size == "square":
        nfs = min(nfs, 104)
    rs = "".join(f'<li><span class="dot"></span>{e(r)}</li>' for r in reasons)
    label = s.get("label") or "this year"
    body = f"""{_demo(demo)}
<div class="lan"></div>
<div class="sheet" style="left:{left}px;top:{top}px;width:{bw}px;height:{bh}px;transform:rotate(-2.2deg)">
 <div class="clip"><div class="slot"></div></div>
 <div class="bdg">
  <div class="band"><div class="hello">HELLO</div><div class="mni">my name is</div></div>
  <div class="write">
   <div class="nm">{e(name)}</div>
   <div class="tag">{e(tag)}</div>
   {f'<div class="aka">ALSO ANSWERS TO: {e(", ".join(aka))}</div>' if aka else ''}
  </div>
  <div class="why"><div class="wl">BECAUSE</div><ul>{rs}</ul></div>
  <div class="bf"><span>{e(SITE)}</span><span>DEVELOPER PERSONALITY · {e(str(label).upper())}</span></div>
 </div>
</div>"""
    css = f""".lan{{position:absolute;left:50%;top:-40px;width:64px;margin-left:-32px;height:{top + 20}px;
 background:repeating-linear-gradient(90deg,#2b2a27 0 6px,#33312d 6px 12px);border-radius:0 0 8px 8px;
 box-shadow:0 0 0 2px rgba(0,0,0,.25)}}
.clip{{position:absolute;left:50%;top:-34px;width:120px;height:66px;margin-left:-60px;z-index:3;border-radius:12px;
 background:linear-gradient(180deg,#cfccc4,#8f8c86);box-shadow:0 6px 10px rgba(0,0,0,.4)}}
.slot{{position:absolute;left:24px;right:24px;top:22px;height:18px;border-radius:9px;background:{DESK}}}
.bdg{{position:absolute;inset:0;background:#fbfaf6;border-radius:34px;overflow:hidden;display:flex;flex-direction:column;
 box-shadow:inset 0 0 0 2px rgba(0,0,0,.06)}}
.band{{background:{STAMP};color:#fff;text-align:center;padding:{58 if size != 'square' else 46}px 20px 26px}}
.hello{{font:900 {150 if size == 'portrait' else 116 if size == 'square' else 176}px/0.9 {SANS};letter-spacing:6px}}
.mni{{font:700 {44 if size != 'square' else 38}px {SANS};letter-spacing:2px;margin-top:8px}}
.write{{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:20px 50px;text-align:center}}
.nm{{font:700 {nfs}px/1.0 {MARKER};color:#1f2a44;transform:rotate(-3deg);letter-spacing:-1px}}
.tag{{font:500 {27 if size == 'portrait' else 22 if size == 'square' else 31}px/1.4 {MONO};color:{INK2};margin-top:{34 if size != 'square' else 22}px;max-width:640px}}
.aka{{font:700 {18 if size != 'story' else 21}px {MONO};letter-spacing:2px;color:{STAMP};margin-top:24px}}
.why{{border-top:3px dashed {RULE};margin:0 46px;padding:{24 if size != 'square' else 16}px 0 {18 if size != 'square' else 10}px}}
.wl{{font:700 18px {MONO};letter-spacing:4px;color:{STAMP};margin-bottom:10px}}
.why ul{{list-style:none;font:500 {26 if size == 'portrait' else 22 if size == 'square' else 29}px/1.55 {MONO};color:{INK}}}
.why li{{display:flex;align-items:center;gap:14px}}
.dot{{width:10px;height:10px;border-radius:50%;background:{STAMP};flex:none}}
.bf{{display:flex;justify-content:space-between;background:{INK};color:{PAPER};font:600 17px {MONO};letter-spacing:2px;padding:16px 34px}}"""
    return page(W, H, body, css)


# ---------------------------------------------------------------------------- schedule

def schedule_html(s, size="portrait", demo=False, redact=False):
    W, H = card.SIZES[size]
    week = s.get("week_hours")
    hist = s.get("hour_histogram") or []
    if week and len(week) == 7 and all(len(r) == 24 for r in week):
        rows, labels = [[_n(v) for v in r] for r in week], DAYS
    elif len(hist) == 24:
        rows, labels = [[_n(v) for v in hist]], ["ALL"]
    else:
        rows, labels = [[0.0] * 24], ["ALL"]
    peak = max(v for r in rows for v in r)
    pi = max(((i, j) for i in range(len(rows)) for j in range(24)), key=lambda ij: rows[ij[0]][ij[1]])
    total = sum(v for r in rows for v in r) or 0
    weekend = sum(sum(r) for r in rows[5:7]) if len(rows) == 7 else None
    midnight = sum(r[h] for r in rows for h in range(0, 5))
    cw = (W - 100 - 68 - 80 - 70) // 24  # board, paper and padding insets, day labels
    ch = {"square": 46, "portrait": 72, "story": 118 if len(rows) == 7 else 140}[size]
    if len(rows) == 1:  # old stats: one "all days" row, drawn tall
        ch = {"square": 190, "portrait": 430, "story": 620}[size]
    cells = []
    for i, r in enumerate(rows):
        tds = ""
        for j, v in enumerate(r):
            if (i, j) == pi and peak > 0:
                tds += '<td class="pk"><b>PEAK</b></td>'
            elif v > 0:
                a = .14 + .86 * math.sqrt(v / peak)
                tds += f'<td style="background:rgba(29,28,26,{a:.2f})"></td>'
            else:
                tds += '<td></td>'
        cells.append(f'<tr><th>{labels[i]}</th>{tds}</tr>')
    hours_lbl = "".join(f'<span style="left:{j * cw}px">{card.fmt_hour(j)}</span>' for j in range(0, 24, 3))
    pday = labels[pi[0]] if len(rows) == 7 else (s.get("busiest_weekday") or "")[:3].upper()
    phour = card.fmt_hour(pi[1])
    if peak <= 0:
        pday, phour = "none", ""
    note = lambda key, *options: roast.pick(s, "sched:" + key, options)
    if total <= 0:
        note = "No shifts on record. HR is concerned, or jealous."
    elif weekend is not None and weekend / total > .3:
        note = note("wknd", "Weekends are for rest. Noted for your file, not for you.",
                    f"{weekend / total * 100:.0f}% of shifts on weekends. Overtime was not approved. Or paid.",
                    f"{weekend:.0f} weekend hours. Your family has asked us to stop scheduling you.")
    elif midnight / total > .1:
        note = note("night", "Please stop clocking in after midnight. The agents need sleep. (They don't.)",
                    f"{midnight:.0f} hours clocked after midnight. Go to bed. This is a formal request.",
                    "The night shift is not a real shift. We made it up. You're the only one on it.")
    elif pi[1] < 12:
        note = note("early", "Early bird. The agents admire your enthusiasm. They also never sleep.",
                    f"Peak shift {pday} {phour}. Before coffee. We have concerns about the code.",
                    "Morning person. Please keep it to yourself in the break room.")
    else:
        note = note("ok", "Consistent hours. Suspiciously consistent. We're watching.",
                    f"Peak shift {pday} {phour}. Please take lunch like a person.",
                    "No notes. That's the note.",
                    f"{pday} {phour} again. Block it on the calendar and stop pretending it's a surprise.")
    nine5 = sum(rows[d][h] for d in range(min(5, len(rows))) for h in range(9, 17)) if len(rows) == 7 else None
    stats_rows = [("Peak shift", f"{pday} {phour}".strip()), ("Busiest day", (s.get("busiest_weekday") or "—")),
                  ("After midnight", f"{midnight:.0f} h"),
                  ("Weekends", f"{weekend / total * 100:.0f}% of time" if weekend is not None and total else "n/a")]
    if size != "square":
        stats_rows += [("Office hours", f"{nine5 / total * 100:.0f}% (9–5, M–F)" if nine5 is not None and total else "n/a"),
                       ("Total on shift", f"{card.fmt_hours(total)} h")]
    facts = "".join(f'<div class="f"><span>{e(k)}</span><b>{e(v)}</b></div>' for k, v in stats_rows)
    gw = 70 + 24 * cw
    tops = ""
    if size == "story" and len(rows) == 7 and total > 0:
        best = sorted(((rows[d][h], d, h) for d in range(7) for h in range(24)), reverse=True)[:5]
        tops = ('<div class="tops"><span>MOST-STAFFED SHIFTS</span>' + "".join(
            f'<div><b>{i + 1}</b>{DAYS[d]} {card.fmt_hour(h)}<em>{v:.0f} h</em></div>' for i, (v, d, h) in enumerate(best)) + '</div>')
    body = f"""{_demo(demo)}
<div class="board">
 <div class="clipb"><div class="bar"></div></div>
 <div class="pp">
  <div class="hd"><div><div class="tt">SHIFT SCHEDULE</div><div class="sub">EMPLOYEE <b>you</b> · PERIOD <b>{e(_period(s))}</b></div></div>
   <div class="pin"></div></div>
  <div class="grid" style="width:{gw}px">
   <div class="hrs" style="margin-left:70px">{hours_lbl}</div>
   <table>{"".join(cells)}</table>
  </div>
  <div class="facts">{facts}</div>
  {tops}
  <div class="note"><span>MANAGER'S NOTE</span>{e(note)}</div>
  <div class="ft"><span>{e(SITE)}</span><span>POST IN BREAK ROOM</span></div>
 </div>
</div>"""
    css = f""".board{{position:absolute;left:50px;right:50px;top:{70 if size != 'square' else 50}px;bottom:40px;border-radius:26px;
 background:linear-gradient(160deg,#9c6b3c,#7a4f2a);box-shadow:0 30px 50px rgba(0,0,0,.55),inset 0 0 0 3px rgba(255,255,255,.06)}}
.clipb{{position:absolute;left:50%;top:-34px;width:300px;margin-left:-150px;height:92px;z-index:3;border-radius:16px 16px 22px 22px;
 background:linear-gradient(180deg,#e4e1da,#9b978f);box-shadow:0 8px 14px rgba(0,0,0,.45)}}
.bar{{position:absolute;left:40px;right:40px;top:26px;height:20px;border-radius:10px;background:#6f6c66}}
.pp{{position:absolute;left:34px;right:34px;top:42px;bottom:34px;background:{PAPER};border-radius:4px;padding:{70 if size != 'square' else 56}px 40px 28px;
 display:flex;flex-direction:column;box-shadow:0 4px 10px rgba(0,0,0,.25)}}
.hd{{display:flex;justify-content:space-between;align-items:flex-start;border-bottom:3px solid {INK};padding-bottom:14px}}
.tt{{font:900 {64 if size != 'square' else 52}px/1 {SANS};letter-spacing:-1.5px}}
.sub{{font:500 19px {MONO};color:{INK2};margin-top:10px}} .sub b{{color:{INK};font-weight:700}}
.pin{{width:30px;height:30px;border-radius:50%;background:radial-gradient(circle at 35% 35%,#ff7a6e,{STAMP} 60%,#8f1f17);box-shadow:3px 4px 4px rgba(0,0,0,.35)}}
.grid{{margin:{30 if size != 'square' else 20}px auto 0}}
.hrs{{position:relative;height:26px;font:600 15px {MONO};color:{INK2}}} .hrs span{{position:absolute;top:0}}
table{{border-collapse:collapse;table-layout:fixed}}
th{{width:70px;font:700 17px {MONO};color:{INK2};text-align:left}}
td{{width:{cw}px;height:{ch}px;border:1px solid {RULE};padding:0}}
td.pk{{background:{STAMP};position:relative;overflow:visible}}
td.pk b{{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%) rotate(-14deg);font:900 15px {SANS};letter-spacing:1px;
 color:{STAMP};background:{PAPER};border:2px solid {STAMP};border-radius:4px;padding:2px 5px;z-index:2;white-space:nowrap}}
.facts{{display:grid;grid-template-columns:1fr 1fr;column-gap:34px;margin-top:{30 if size != 'square' else 18}px}}
.f{{display:flex;justify-content:space-between;font:500 {22 if size != 'square' else 19}px/1.9 {MONO};border-bottom:1.5px dashed {RULE}}}
.f span{{color:{INK2}}}
.tops{{margin-top:34px;font:500 24px/1.8 {MONO}}}
.tops span{{display:block;font:700 16px {MONO};letter-spacing:3px;color:{STAMP}}}
.tops div{{display:flex;gap:22px;border-bottom:1.5px dashed {RULE}}} .tops b{{color:{STAMP};width:20px}} .tops em{{margin-left:auto;font-style:normal;font-weight:700}}
.note{{margin-top:auto;font:700 {34 if size != 'square' else 27}px/1.25 {MARKER};color:#1f2a44;transform:rotate(-1.2deg);padding-top:20px}}
.note span{{display:block;font:700 16px {MONO};letter-spacing:3px;color:{STAMP};margin-bottom:8px;transform:none}}
.ft{{display:flex;justify-content:space-between;margin-top:22px;padding-top:12px;border-top:1.5px solid {INK};font:600 16px {MONO};letter-spacing:2px;color:{INK2}}}
.ft span:first-child{{color:{INK};letter-spacing:0;font-size:18px}}"""
    return page(W, H, body, css)


# ---------------------------------------------------------------------------- case files

def casefiles_html(s, size="portrait", demo=False, redact=False):
    W, H = card.SIZES[size]
    projs = [(p, _n(h)) for p, h in (s.get("top_projects") or []) if _n(h) > 0][:3 if size == "square" else 5]
    total = _n(s.get("active_hours")) or sum(h for _, h in projs) or 1
    n = len(projs)
    n_all = len([1 for _, h in (s.get("top_projects") or []) if _n(h) > 0])

    def nm(i, p):
        if redact or not p:
            return f'<span class="rd">{"█" * min(12, max(6, len(p or "xxxxxxxx")))}</span>'
        return e(p)

    def status(i, h):
        return "CLASSIFIED" if i == 0 else "ONGOING" if h >= 50 else "CLOSED"
    tab_h, step = 74, {"square": 62, "portrait": 78, "story": 96}[size]
    back = []
    for i in range(n - 1, 0, -1):  # behind the open folder, deepest first
        p, h = projs[i]
        x = 40 + (i % 3) * 230
        back.append(f'<div class="fd" style="top:{(n - 1 - i) * step}px;z-index:{10 - i}">'
                    f'<div class="tab" style="left:{x}px"><b>#{i + 1:03d}</b> {nm(i, p)}</div>'
                    f'<div class="fs"><span>{card.fmt_hours(h)} h</span><em>{status(i, h)}</em></div></div>')
    open_top = (n - 1) * step if n else 0
    if projs:
        p, h = projs[0]
        share = h / total * 100
        nt = (f"Subject was observed for {card.fmt_hours(h)} hours, {share:.0f}% of the year. "
              + (roast.pick(s, "case:open", ["No resolution in sight.", "The investigation continues. So does the scope.",
                                         "Witnesses say it was “almost done” the whole time."]) if h >= 100 else
                 roast.pick(s, "case:shut", ["Case closed, allegedly.", "Filed under: we'll come back to it.", "No further leads."])))
        ls = s.get("longest_session") or {}
        ex = []
        if size == "story":
            if ls.get("project") == p and _n(ls.get("hours")):
                try:
                    when = dt.date.fromisoformat(ls.get("date") or "").strftime("%b %d")
                except ValueError:
                    when = "an unknown date"
                ex.append(f"Exhibit A: a {_n(ls['hours']):g}-hour sitting on {when}")
            ex.append(f"Exhibit {'B' if ex else 'A'}: {card.fmt_hours(h / max(1, len(_days(s)) or 1) * 7)} h a week, on average")
            if s.get("busiest_weekday"):
                ex.append(f"Exhibit {'ABC'[len(ex)]}: most active on {s['busiest_weekday']}s")
        exhibits = ('<div class="nt"><span>EVIDENCE</span>' + "<br>".join(e(x) for x in ex) + "</div>") if ex else ""
        others = "".join(f'<tr><td>#{i + 1:03d}</td><td>{nm(i, q)}</td><td>{card.fmt_hours(g)} h</td><td>{status(i, g)}</td></tr>'
                         for i, (q, g) in enumerate(projs[1:3 if size == "square" else 5], 1)) or '<tr><td colspan="4">No related cases. A one-project wonder.</td></tr>'
        front = f"""<div class="tab tf" style="left:40px"><b>#001</b> {nm(0, p)}</div>
  <div class="sheetc">
   <div class="ch"><span>CASE FILE · #001</span><span>DEPT. OF CODING AGENTS</span></div>
   <div class="subj">{nm(0, p)}</div>
   <div class="kv"><div><span>HOURS BILLED</span><b>{card.fmt_hours(h)}</b></div><div><span>SHARE OF YEAR</span><b>{share:.0f}%</b></div>
    <div><span>STATUS</span><em class="cls">CLASSIFIED</em></div></div>
   <div class="nt"><span>CASE SUMMARY</span>{e(nt)}</div>
   {exhibits}
   <table class="rel"><thead><tr><th>CASE</th><th>SUBJECT</th><th>HOURS</th><th>STATUS</th></tr></thead><tbody>{others}</tbody></table>
  </div>"""
    else:
        front = f"""<div class="tab tf" style="left:40px"><b>#000</b> no cases</div>
  <div class="sheetc"><div class="ch"><span>CASE FILE · #000</span><span>DEPT. OF CODING AGENTS</span></div>
   <div class="subj">Nothing to see here.</div><div class="nt"><span>CASE SUMMARY</span>No projects on file. Either very clean or very sneaky.</div>
   {stamp("case closed", 40, 300, -8, 40)}</div>"""
    body = f"""{_demo(demo)}
<div class="hdr"><div class="ht">CASE FILES</div><div class="hs">{e(_period(s))} · {n_all} open investigation{'s' if n_all != 1 else ''}</div></div>
<div class="stack" style="top:{ {"square": 236, "portrait": 266, "story": 420}[size] }px">
 {''.join(back)}
 <div class="fd fo" style="top:{open_top}px;z-index:20">{front}</div>
</div>
<div class="foot"><span>{e(SITE)}</span><span>{e(roast.pick(s, "case:foot", ["PROPERTY OF YOU. DO NOT REMOVE.", "EVIDENCE. DO NOT REFACTOR.", "SEALED BY ORDER OF NOBODY."]))}</span></div>"""
    # story: start below the top ~140px, where story players put their own chrome
    css = f""".hdr{{position:absolute;left:70px;right:70px;top:{ {"square": 44, "portrait": 60, "story": 150}[size] }px;color:{PAPER}}}
.ht{{font:900 {92 if size != 'square' else 74}px/1 {SANS};letter-spacing:-2px}}
.hs{{font:500 20px {MONO};color:#a8a296;margin-top:12px;letter-spacing:1px}}
.stack{{position:absolute;left:60px;right:60px;bottom:110px}}
.fd{{position:absolute;left:0;right:0;height:{tab_h + 120}px;background:{MANILA};border-radius:0 10px 10px 10px;
 box-shadow:0 -6px 14px rgba(0,0,0,.35),inset 0 2px 0 rgba(255,255,255,.35);border-top:2px solid {MANILA_EDGE}}}
.fo{{bottom:0;height:auto}}
.tab{{position:absolute;top:-46px;height:48px;padding:0 22px;display:flex;align-items:center;gap:12px;background:{MANILA};
 border-radius:10px 10px 0 0;border:2px solid {MANILA_EDGE};border-bottom:0;font:600 20px {MONO};color:{INK};white-space:nowrap;max-width:420px;overflow:hidden}}
.tab b{{color:{STAMP}}}
.fs{{display:flex;justify-content:flex-end;align-items:center;gap:22px;padding:14px 30px;font:700 22px {MONO};color:#6b5a35}}
.fs em{{font:900 18px {SANS};font-style:normal;letter-spacing:2px;color:{STAMP};border:2.5px solid {STAMP};border-radius:5px;padding:3px 10px;transform:rotate(-4deg)}}
.sheetc{{position:absolute;left:34px;right:34px;top:30px;bottom:30px;background:{PAPER};padding:34px 38px;box-shadow:0 3px 8px rgba(0,0,0,.2);overflow:hidden}}
.ch{{display:flex;justify-content:space-between;font:600 15px {MONO};letter-spacing:2px;color:{INK2};border-bottom:2px solid {INK};padding-bottom:10px}}
.subj{{font:900 {56 if size == 'portrait' else 44 if size == 'square' else 72}px/1.05 {SANS};letter-spacing:-1.5px;margin-top:22px;overflow-wrap:anywhere}}
.kv{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:22px}}
.kv div{{border-top:1.5px solid {RULE};padding-top:8px;display:flex;flex-direction:column}}
.kv span{{font:600 {13 if size != 'story' else 16}px {MONO};letter-spacing:2px;color:{INK2}}}
.cls{{align-self:flex-start;margin-top:8px;font:900 {28 if size != 'square' else 24}px {SANS};font-style:normal;letter-spacing:3px;color:{STAMP};
 border:4px solid {STAMP};border-radius:6px;padding:4px 12px;transform:rotate(-6deg);box-shadow:inset 0 0 0 2px {PAPER},inset 0 0 0 4px {STAMP}}} .kv b{{font:900 {44 if size == 'portrait' else 36 if size == 'square' else 60}px {SANS};letter-spacing:-1px}}
.nt{{font:500 {21 if size == 'portrait' else 18 if size == 'square' else 26}px/1.5 {MONO};margin-top:22px}}
.nt span{{display:block;font:700 14px {MONO};letter-spacing:3px;color:{STAMP};margin-bottom:6px}}
.rel{{width:100%;border-collapse:collapse;margin-top:22px;font:500 {18 if size == 'portrait' else 16 if size == 'square' else 23}px {MONO}}}
.rel th{{text-align:left;font:600 13px {MONO};letter-spacing:2px;color:{INK2};border-bottom:1.5px solid {INK};padding:6px 4px}}
.rel td{{padding:{9 if size == 'portrait' else 5 if size == 'square' else 16}px 4px;border-bottom:1.5px dashed {RULE};white-space:nowrap;overflow:hidden;max-width:300px;text-overflow:ellipsis}}
.rel td:first-child{{color:{STAMP};font-weight:700}}
.rd{{background:{INK};color:{INK};border-radius:2px;letter-spacing:-2px}}
.foot{{position:absolute;left:70px;right:70px;bottom:44px;display:flex;justify-content:space-between;font:600 17px {MONO};letter-spacing:2px;color:#8c8679}}
.foot span:first-child{{color:{PAPER};letter-spacing:0;font-size:19px}}"""
    return page(W, H, body, css)


# ---------------------------------------------------------------------------- incident report

def incident_html(s, size="portrait", demo=False, redact=False):
    W, H = card.SIZES[size]
    ls = s.get("longest_session") or {}
    hrs = _n(ls.get("hours"))
    proj = None if redact else ls.get("project")
    where = proj or ("case #1" if redact else "undisclosed location")
    agent = ls.get("agent") or "your agent"
    try:
        day = dt.date.fromisoformat(ls.get("date") or "")
        when = day.strftime("%b %d %Y").upper()
        wday, weekend = day.strftime("%A"), day.weekday() >= 5
    except ValueError:
        when, wday, weekend = "—", "a weekday", False
    fs = {"square": 20, "portrait": 23, "story": 30}[size]
    box = lambda on, label: f'<span class="cb"><i>{"✕" if on else ""}</i>{e(label)}</span>'
    if hrs > 0:
        mins = int(round(hrs * 60))
        said = [w for w, c in s.get("slang") or [] if c and w in LAST_WORDS]
        last = LAST_WORDS[said[0]] if said else "one more thing"  # the thing you say most
        meal = "No meals were observed. " if hrs >= 6 else ""
        story = roast.pick(s, "inc:story", [
            f"On {wday}, the employee sat down at {e(where)} and did not get up for {hrs:g} hours "
            f"({mins:,} minutes). {e(agent)} was present throughout and has agreed to testify. {meal}"
            f"The employee was last heard saying “{last}.”",
            f"At an unknown hour on {wday}, the employee opened {e(where)} “for a minute.” "
            f"{mins:,} minutes later ({hrs:g} hours) they were still there. {meal}"
            f"{e(agent)} did nothing to stop it. Last words on record: “{last}.”",
            f"The employee entered {e(where)} on {wday} and was not seen for {hrs:g} hours ({mins:,} minutes). {meal}"
            f"{e(agent)}, the only witness, reports hearing “{last}” at regular intervals.",
        ])
        sev = "CRITICAL" if hrs >= 10 else "MAJOR" if hrs >= 5 else "MINOR"
    else:
        story = "No incidents on file. Either a model employee or very good at deleting logs."
        sev = "NONE"
    caps = _n(s.get("caps_prompts"))
    no = _n((s.get("meme") or {}).get("total"))
    right = _n((s.get("agent_tics") or {}).get("absolutely_right"))
    tics = s.get("agent_tics") or {}
    sorry, lets = _n(tics.get("apologies")), _n(tics.get("lets"))
    said_it = []  # things the witness can honestly say, from its own record
    if right >= 3:
        said_it.append(f"I said ‘You’re absolutely right’ {int(right):,} times this year. I stand by most of them.")
    if sorry >= 5:
        said_it.append(f"I apologized {int(sorry):,} times this year. I would like that on the record.")
    if lets >= 100:
        said_it.append(f"I said ‘let me’ {int(lets):,} times. Nobody stopped me. That feels relevant.")
    statement = "“" + roast.pick(s, "inc:witness", said_it or [
        "I was just following instructions.", "I asked if they wanted to continue. They always wanted to continue.",
        "I don’t have a sense of time. Apparently neither do they."]) + f"” — {e(agent)}"
    slang = dict(s.get("slang") or [])
    par = _n((s.get("parallel") or {}).get("max"))
    root = roast.pick(s, "inc:root", (["the word “just”"] if _n(slang.get("just")) >= 25 else [])
                      + ([f"{int(par)} tabs"] if par >= 4 else []) + ["you", "you, again", "optimism"])
    action = roast.pick(s, "inc:action", ["none planned", "a walk (declined)", "hydration, pending", "more agents"])
    form_no = f"IR-{(int(hrs * 10) * 37 + 1013) % 10000:04d}"
    show_extra = size != "square"
    extra = f"""<div class="row2"><div class="fld"><span>PRIOR OFFENSES</span><b>{int(no):,} "no"s, {int(caps):,} in ALL CAPS</b></div>
   <div class="fld"><span>CORRECTIVE ACTION</span><b>{e(action)}</b></div></div>""" if show_extra else ""
    body = f"""{_demo(demo)}
{_sheet(W, H, 60, .6, f'''
 <div class="top"><span>FORM {form_no}</span><span>WORKPLACE SAFETY · CODING AGENTS DIV.</span></div>
 <div class="tt">Incident<br>report</div>
 <div class="grid">
  <div class="fld"><span>DATE OF INCIDENT</span><b>{e(when)}</b></div>
  <div class="fld"><span>DURATION</span><b>{hrs:g} hours</b></div>
  <div class="fld"><span>LOCATION</span><b class="{'rdx' if redact else ''}">{e(where)}</b></div>
  <div class="fld"><span>WITNESS</span><b>{e(agent)}</b></div>
 </div>
 <div class="sec">SEVERITY</div>
 <div class="boxes">{box(sev == "MINOR", "minor")}{box(sev == "MAJOR", "major")}{box(sev == "CRITICAL", "critical")}</div>
 <div class="sec">INJURIES</div>
 <div class="boxes">{box(False, "none")}{box(hrs > 0, "posture")}{box(hrs >= 6, "wrists")}{box(hrs >= 10, "sense of time")}</div>
 <div class="sec">CONTRIBUTING FACTORS</div>
 <div class="boxes">{box(hrs > 0, "coffee consumed")}{box(False, "grass touched")}{box(hrs >= 3, "“just one more”")}{box(weekend, "it was a weekend")}{box(par >= 4, "too many tabs")}</div>
 <div class="sec">DESCRIPTION OF INCIDENT</div>
 <div class="story">{story}</div>
 {extra}
 <div class="sec">WITNESS STATEMENT</div>
 <div class="ws">{statement}</div>
 <div class="rc"><span>ROOT CAUSE</span><b>{e(root)}</b></div>
 <div class="sig"><div><div class="scr">~ R. Agent</div><span>WITNESS SIGNATURE</span></div><div><div class="scr"></div><span>EMPLOYEE SIGNATURE</span></div></div>
 <div class="ft"><span>{e(SITE)}</span><span>FILE WITHIN 24H. WE KNOW YOU WON'T.</span></div>
 {stamp("filed", W - 2 * 60 - fs * 12, fs * 4.2, -10, fs * 1.9)}''', PAPER, 4, f"padding:{fs * 2.2:.0f}px {fs * 2.2:.0f}px {fs * 1.4:.0f}px;display:flex;flex-direction:column;font-size:{fs}px")}"""
    css = f""".top{{display:flex;justify-content:space-between;font:600 {fs * .62:.0f}px {MONO};letter-spacing:2px;color:{INK2}}}
.tt{{font:900 {fs * 3.3:.0f}px/.95 {SANS};letter-spacing:-2px;margin-top:{fs * .6:.0f}px}}
.grid{{display:grid;grid-template-columns:1fr 1fr;column-gap:{fs:.0f}px;border-top:2px solid {INK};margin-top:{fs:.0f}px}}
.fld{{display:flex;flex-direction:column;padding:{fs * .45:.0f}px 0;border-bottom:1.5px solid {RULE};min-width:0}}
.fld span{{font:600 {fs * .55:.0f}px {MONO};letter-spacing:2px;color:{INK2}}}
.fld b{{font:600 {fs:.0f}px {MONO};white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.rdx{{background:{INK};color:{INK} !important}}
.sec{{font:700 {fs * .58:.0f}px {MONO};letter-spacing:3px;color:{STAMP};margin-top:{fs * .8:.0f}px}}
.boxes{{display:flex;flex-wrap:wrap;gap:{fs * .4:.0f}px {fs * 1.1:.0f}px;margin-top:{fs * .3:.0f}px;font:500 {fs * .9:.0f}px {MONO}}}
.cb{{display:flex;align-items:center;gap:8px}}
.cb i{{width:{fs:.0f}px;height:{fs:.0f}px;border:2px solid {INK};display:inline-flex;align-items:center;justify-content:center;
 font-style:normal;color:{STAMP};font-weight:900;font-size:{fs * .85:.0f}px}}
.story{{font:500 {fs * .86:.0f}px/1.55 {MONO};margin-top:{fs * .3:.0f}px;padding:{fs * .5:.0f}px {fs * .7:.0f}px;
 background:repeating-linear-gradient(180deg,transparent 0 {fs * 1.33 - 1.5:.1f}px,{RULE} {fs * 1.33 - 1.5:.1f}px {fs * 1.33:.1f}px);border-left:3px solid {STAMP}}}
.ws{{font:italic 500 {fs * .9:.0f}px/1.5 {MONO};margin-top:{fs * .3:.0f}px;color:{INK}}}
.row2{{display:grid;grid-template-columns:1.4fr 1fr;column-gap:{fs:.0f}px;margin-top:{fs * .5:.0f}px}}
.rc{{display:flex;align-items:baseline;gap:{fs * .8:.0f}px;margin-top:auto;padding-top:{fs * .6:.0f}px}}
.rc span{{font:600 {fs * .62:.0f}px {MONO};letter-spacing:2px;color:{INK2}}}
.rc b{{font:900 {fs * 2.2:.0f}px {SANS};letter-spacing:-1px;color:{STAMP};border-bottom:4px solid {STAMP};line-height:1}}
.sig{{display:grid;grid-template-columns:1fr 1fr;gap:{fs * 1.5:.0f}px;margin-top:{fs * .9:.0f}px}}
.sig div{{display:flex;flex-direction:column}}
.scr{{height:{fs * 1.7:.0f}px;border-bottom:1.5px solid {INK};font:700 {fs * 1.3:.0f}px {MARKER};color:#1f2a44}}
.sig span{{font:600 {fs * .55:.0f}px {MONO};letter-spacing:2px;color:{INK2};margin-top:6px}}
.ft{{display:flex;justify-content:space-between;margin-top:{fs * .8:.0f}px;padding-top:{fs * .4:.0f}px;border-top:1.5px solid {INK};
 font:600 {fs * .62:.0f}px {MONO};letter-spacing:2px;color:{INK2}}}
.ft span:first-child{{color:{INK};letter-spacing:0;font-size:{fs * .75:.0f}px}}"""
    return page(W, H, body, css)


CARDS = {"badge": badge_html, "schedule": schedule_html, "casefiles": casefiles_html, "incident": incident_html}
