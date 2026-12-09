"""codewrapped: more paperwork. a parking citation, an employee-of-the-year certificate,
buzzword bingo, and an invoice from your agents. same desk, same ink, new forms."""
import math, random, zlib
from . import card, roast, stats
from .card import e, fmt_big, fmt_hours, fmt_hour, page, period, stamp
from .card import DESK, PAPER, CARDSTOCK, INK, INK2, RULE, STAMP, SANS, SITE

SERIF = '"Didot","Bodoni 72","Baskerville","Hoefler Text",Georgia,"Times New Roman",serif'
SCRIPT = '"Snell Roundhand","Brush Script MT","Segoe Script","URW Chancery L",cursive'
GOLD = "#b08d4a"


def _n(x):
    return x if isinstance(x, (int, float)) and x == x else 0


def _demo(demo):
    return '<div class="demo">DEMO DATA</div>' if demo else ""


def _late_share(s):
    h = s.get("hour_histogram") or []
    tot = sum(h) or 0
    late = sum(h[i] for i in (22, 23, 0, 1, 2, 3, 4) if i < len(h))
    return late / tot if tot else 0


def _top_agent(s):
    ag = [a for a in s.get("agents") or [] if _n(a.get("hours")) > 0 or _n(a.get("sessions")) > 0]
    return ag


# ---------------------------------------------------------------------------- citation

def citation_html(s, size="portrait", demo=False, redact=False):
    W, H = card.SIZES[size]
    fs = {"square": 19, "portrait": 22, "story": 29}[size]
    pw = {"square": 640, "portrait": 720, "story": 900}[size]
    meme = s.get("meme") or {}
    no, words = _n(meme.get("total")), meme.get("by_word") or []
    caps, polite, prompts = _n(s.get("caps_prompts")), _n(s.get("polite")), _n(s.get("human_prompts"))
    late, bh = _late_share(s), s.get("busiest_hour")
    you_buzz = (s.get("buzz") or {}).get("you") or []
    ls = s.get("longest_session") or {}
    xs = {r["key"]: r["x"] for r in roast.ranked(s, redact)}  # how extreme you are, per offense
    fine = lambda key, options: roast.pick(s, "fine:" + key, options)
    par = _n((s.get("parallel") or {}).get("max"))
    streak, short = _n(s.get("longest_streak_days")), _n(s.get("short_prompts"))
    tools, calls = dict(s.get("top_tools") or []), _n(s.get("tool_calls"))
    v = []  # (severity, code, offense, detail, fine): the worst offenses make the ticket
    if no:
        top = ", ".join(f'"{w}" ×{c:,}' for w, c in words[:3])
        v.append((max(xs.get("no", 0), xs.get("no_right", 0)) + .3, "§418", "Excessive negation", f"Told it “no” {no:,} times: {top}.",
                  fine("no", ["1 lecture / no", f"{max(2, round(no / 50)):,} apologies", "1 open mind"])))
    if caps:
        v.append((xs.get("caps", 0), "§202", "Shouting in a quiet zone", f"{caps:,} prompt{'s' if caps != 1 else ''} in ALL CAPS.",
                  fine("caps", ["volume warning", "mandatory decaf", f"{max(2, caps):,} indoor voices"])))
    if late >= .05:
        v.append((xs.get("late", 0) + late, "§911", "Operating after hours", f"{late * 100:.0f}% of your hours after 10pm.",
                  fine("late", ["8 hrs sleep", "1 bedtime", "curfew, 10pm"])))
    elif bh is not None:
        v.append((.1, "§911", "Prompting on company time", f"Peak hour {fmt_hour(bh)}. Your manager can see this.",
                  fine("day", ["1 standup", "timesheet audit", "1 awkward 1:1"])))
    if you_buzz:
        w, c = you_buzz[0]
        v.append((xs.get("you_buzz", 0) + .1, "§10X", "Buzzword loitering", f'Typed "{w}" {c:,} time{"s" if c != 1 else ""}.',
                  fine("buzz", ["1 LinkedIn post", "keynote ban", f"{max(2, c):,} cringe pts"])))
    if _n(ls.get("hours")) >= 6:
        v.append((xs.get("sitting", 0) + .1, "§500", "Overnight parking", f"{ls['hours']:g} h in one sitting.",
                  fine("sit", ["touch grass ×1", "1 standing desk", f"{ls['hours']:.0f} h stretching"])))
    if par >= 4:
        v.append((xs.get("parallel", 0) + .1, "§404", "Double parking", f"{par} sessions running at once.",
                  fine("par", [f"{par} parking spots", "1 tab at a time", "1 org chart"])))
    if streak >= 14:
        v.append((xs.get("streak", 0), "§365", "No day of rest", f"{streak} days in a row.",
                  fine("streak", ["1 sunday", "1 day off, any", "PTO, mandatory"])))
    if prompts >= 50 and short / prompts >= .2:
        v.append((xs.get("short", 0) + .1, "§015", "Insufficient signage", f"{short / prompts * 100:.0f}% of prompts under 15 characters.",
                  fine("short", ["1 full sentence", "1 actual spec", "use your words"])))
    if calls and tools.get("Bash", 0) / calls > .5:
        v.append((xs.get("bash", 0), "§127", "Reckless shell usage", f"{tools['Bash'] / calls * 100:.0f}% of tool calls were Bash.",
                  fine("bash", ["1 man page", "sudo revoked", "rm -rf probation"])))
    if prompts >= 50 and polite / prompts < .01:
        v.append((xs.get("rude", 0) * .8 + .2, "§101", "Failure to say please", f"{polite:,} please{'s' if polite != 1 else ''} in {prompts:,} prompts.",
                  fine("rude", ["noted by AI", "1 thank-you card", "manners class"])))
    elif polite:
        v.append((xs.get("polite", 0), "§102", "Excessive politeness", f"{polite:,} pleases and thank-yous.",
                  fine("polite", ["warning only", "fine waived", "1 gold star"])))
    slang = dict(s.get("slang") or [])
    rage = _n(slang.get("swears")) + _n(slang.get("insults"))
    if rage >= 5:
        v.append((max(xs.get("swears", 0), xs.get("insults", 0)) + .15, "§666", "Verbal abuse of a language model",
                  f"{rage:,} swears and insults, on the record.", fine("rage", ["1 apology", "anger mgmt ×1", "swear jar, full"])))
    if _n(slang.get("push to main")) >= 3:
        v.append((xs.get("pushmain", 0) + .15, "§001", "Failure to yield to code review",
                  f"Said “push to main” {slang['push to main']:,} times.", fine("main", ["1 pull request", "1 reviewer, any", "branch, mandatory"])))
    if _n(slang.get("dont")) >= 20:
        v.append((xs.get("dont", 0) + .05, "§403", "Obstructing an agent", f"{slang['dont']:,} “don't”s and “never”s.",
                  fine("dont", ["1 yes", "let it cook ×1", "1 positive spec"])))
    hol = s.get("holidays") or []
    if hol and hol[0][1] >= 5:
        v.append((xs.get("holiday", 0) + .15, "§1225", "Operating on a public holiday", f"{hol[0][1]:,} prompts on {hol[0][0]}.",
                  fine("hol", ["1 family dinner", "1 day off", "holiday pay, owed"])))
    lp = s.get("latest_prompt") or {}
    if lp.get("time") and lp["time"] >= "01:00":
        hh, mm = lp["time"].split(":")
        v.append((xs.get("deepnight", 0), "§3AM", "Curfew violation", f"Caught prompting at {int(hh)}:{mm}am.",
                  fine("curfew", ["lights out", "1 alarm clock", "melatonin ×1"])))
    v.sort(key=lambda r: -r[0])
    v = [r[1:] for r in v[:{"square": 3, "portrait": 5, "story": 6}[size]]]
    if not v:
        v.append(("§000", "No violations found", "Clean record. Deeply suspicious.", "audit pending"))
    ag = _top_agent(s)
    models = s.get("models") or []
    vehicle = ag[0]["name"] if ag else "unregistered"
    plate = card.pretty_model(models[0][0]).upper() if models else "NO PLATES"
    proj = (s.get("top_projects") or [[None]])[0][0]
    where = "your terminal" if redact or not proj else proj
    rows = "".join(
        f'<div class="vio"><div class="code">{e(c)}</div><div class="what"><b>{e(o)}</b><span>{e(d)}</span></div>'
        f'<div class="fine">{e(f)}</div></div>' for c, o, d, f in v)
    ticket = f"CW-{_n(s.get('sessions')):07d}"
    holes = "".join(f'<i style="left:{x}%"></i>' for x in range(4, 100, 8))
    body = f"""{_demo(demo)}
<div class="sheet" style="left:{(W - pw) // 2}px;top:50%;width:{pw}px;transform:translateY(-50%) rotate(1.4deg)">
<div class="paper tk">
 <div class="hd"><div><div class="city">CITY OF CODEWRAPPED · DEPT. OF PROMPT ENFORCEMENT</div>
  <div class="nv">NOTICE OF VIOLATION</div></div><div class="no">No.<b>{ticket}</b></div></div>
 <div class="grid">
  <div><span>DATE</span><b>{e(period(s))}</b></div><div><span>TIME</span><b>{e(fmt_hour(bh).upper() if bh is not None else 'ALL DAY')}</b></div>
  <div><span>LOCATION</span><b>{e(where)}</b></div><div><span>VEHICLE</span><b>{e(vehicle)}</b></div>
  <div class="wide"><span>PLATE</span><b class="plate">{e(plate)}</b></div>
 </div>
 <div class="vh"><span>CODE</span><span>VIOLATION</span><span>FINE</span></div>
 {rows}
 <div class="sig"><div><span class="scr">your agent</span><div class="ln">ISSUING OFFICER</div></div>
  <div style="position:relative"><span class="scr" style="opacity:.0">x</span><div class="ln">VIOLATOR (YOU)</div>
   {stamp(roast.pick(s, "cite:stamp", ["pay up", "guilty", "past due"]), fs * 2.5, -fs * 1.6, -9, fs * 1.4)}</div></div>
 <div class="perf">{holes}</div>
 <div class="stub"><div><b>PAY ONLINE</b> at {e(SITE)}<br>or appear in court: {e(roast.pick(s, 'cite:court', ['next standup, 9:00 AM', 'sprint retro, bring snacks', 'your next 1:1, no laptop']))}</div>
  <div class="bars">{''.join(f'<i style="width:{w}px"></i>' for w in [3,1,2,1,4,1,1,3,2,1,3,1,2,4,1,2,1,3,1,1,2,3,1,2])}</div></div>
</div></div>"""
    css = f""".tk{{background:#f6dcd6;font-size:{fs}px;line-height:1.3;padding:0 0 {fs * 1.2:.0f}px}}
.tk:before{{content:"";position:absolute;inset:0;background:repeating-linear-gradient(0deg,rgba(150,40,30,.035) 0 1px,transparent 1px 4px);pointer-events:none}}
.hd{{background:{STAMP};color:#fbe9e4;padding:{fs * 1.1:.0f}px {fs * 1.4:.0f}px;display:flex;justify-content:space-between;align-items:flex-end;gap:16px}}
.city{{font-size:{fs * .55:.0f}px;letter-spacing:2px;opacity:.85}}
.nv{{font-family:{SANS};font-weight:900;font-size:{fs * 2:.0f}px;letter-spacing:-.5px;line-height:1;margin-top:{fs * .4:.0f}px}}
.no{{text-align:right;font-size:{fs * .6:.0f}px;letter-spacing:2px}}.no b{{display:block;font-size:{fs:.0f}px;letter-spacing:1px;white-space:nowrap}}
.grid{{display:grid;grid-template-columns:1fr 1fr;border-bottom:2px solid {INK};margin:0 {fs * 1.4:.0f}px}}
.grid div{{padding:{fs * .45:.0f}px 0;border-bottom:1px solid rgba(29,28,26,.25);display:flex;flex-direction:column;min-width:0}}
.grid div:nth-child(odd){{padding-right:{fs * .6:.0f}px}}.grid .wide{{grid-column:1/3;border-bottom:0}}
.grid span{{font-size:{fs * .55:.0f}px;letter-spacing:2px;color:#8a5048}}.grid b{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.plate{{display:inline-block;align-self:flex-start;border:2px solid {INK};border-radius:6px;padding:2px 12px;font-family:{SANS};font-weight:900;letter-spacing:2px;margin-top:4px}}
.vh{{display:grid;grid-template-columns:{fs * 3.6:.0f}px 1fr {fs * 7:.0f}px;margin:{fs * .8:.0f}px {fs * 1.4:.0f}px 0;font-size:{fs * .55:.0f}px;letter-spacing:2px;color:#8a5048}}
.vh span:last-child,.fine{{text-align:right}}
.vio{{display:grid;grid-template-columns:{fs * 3.6:.0f}px 1fr {fs * 7:.0f}px;gap:0;align-items:baseline;margin:0 {fs * 1.4:.0f}px;padding:{fs * .5:.0f}px 0;border-bottom:1px dashed rgba(29,28,26,.35)}}
.code{{font-family:{SANS};font-weight:900;color:{STAMP};font-size:{fs * 1.05:.0f}px}}
.what b{{display:block;font-family:{SANS};font-weight:800;font-size:{fs * .95:.0f}px;text-transform:uppercase;letter-spacing:.3px}}
.what span{{font-size:{fs * .78:.0f}px;color:#4a3c38}}
.fine{{font-size:{fs * .72:.0f}px;font-weight:700;color:{STAMP}}}
.sig{{display:grid;grid-template-columns:1fr 1fr;gap:{fs * 1.4:.0f}px;margin:{fs * 1.1:.0f}px {fs * 1.4:.0f}px 0}}
.scr{{font-family:{SCRIPT};font-size:{fs * 1.6:.0f}px;line-height:1;color:#23305e}}
.ln{{border-top:1.5px solid {INK};font-size:{fs * .5:.0f}px;letter-spacing:2px;color:#8a5048;padding-top:4px}}
.perf{{position:relative;height:{fs * 1.6:.0f}px;margin-top:{fs * .8:.0f}px;border-bottom:2px dashed rgba(29,28,26,.45)}}
.perf i{{position:absolute;bottom:-7px;width:12px;height:12px;border-radius:50%;background:{DESK}}}
.stub{{display:flex;justify-content:space-between;align-items:center;gap:20px;padding:{fs * .8:.0f}px {fs * 1.4:.0f}px 0;font-size:{fs * .7:.0f}px;line-height:1.45}}
.bars{{display:flex;gap:2px;height:{fs * 2:.0f}px;flex:none}}.bars i{{background:{INK};display:block}}"""
    return page(W, H, body, css)


# ---------------------------------------------------------------------------- certificate

def _seal(d, label, year=""):
    pts = []
    for i in range(48):  # starburst
        a = i * math.pi / 24
        r = d / 2 if i % 2 == 0 else d / 2 * .9
        pts.append(f"{d / 2 + r * math.cos(a):.1f},{d / 2 + r * math.sin(a):.1f}")
    txt = e(label.upper())
    return (f'<svg width="{d}" height="{d * 1.45:.0f}" viewBox="0 0 {d} {d * 1.45:.0f}">'
            f'<path d="M{d * .3:.0f} {d * .7:.0f} L{d * .18:.0f} {d * 1.42:.0f} L{d * .33:.0f} {d * 1.3:.0f} L{d * .44:.0f} {d * 1.42:.0f} L{d * .46:.0f} {d * .75:.0f}Z" fill="{STAMP}"/>'
            f'<path d="M{d * .7:.0f} {d * .7:.0f} L{d * .82:.0f} {d * 1.42:.0f} L{d * .67:.0f} {d * 1.3:.0f} L{d * .56:.0f} {d * 1.42:.0f} L{d * .54:.0f} {d * .75:.0f}Z" fill="#a82a22"/>'
            f'<polygon points="{" ".join(pts)}" fill="{GOLD}"/>'
            f'<circle cx="{d / 2}" cy="{d / 2}" r="{d * .36:.1f}" fill="none" stroke="#f3e2b8" stroke-width="2" stroke-dasharray="3 4"/>'
            f'<circle cx="{d / 2}" cy="{d / 2}" r="{d * .3:.1f}" fill="#c4a15e"/>'
            f'<defs><path id="arc" d="M{d * .22:.1f},{d / 2} a{d * .28:.1f},{d * .28:.1f} 0 1,1 {d * .56:.1f},0"/></defs>'
            f'<text font-family=\'{SANS}\' font-weight="800" font-size="{d * .085:.1f}" letter-spacing="2" fill="#5a4320">'
            f'<textPath href="#arc" startOffset="50%" text-anchor="middle">{txt}</textPath></text>'
            f'<text x="{d / 2}" y="{d * .56:.1f}" text-anchor="middle" font-family=\'{SERIF}\' font-size="{d * .2:.0f}" font-weight="700" fill="#5a4320">★</text>'
            f'<text x="{d / 2}" y="{d * .7:.1f}" text-anchor="middle" font-family=\'{SANS}\' font-weight="800" font-size="{d * .085:.1f}" letter-spacing="1" fill="#5a4320">{e(year)}</text></svg>')


def _guilloche(w, h, inset):
    """an engraved-looking border band: overlapping sine loops along all four sides"""
    paths = []
    for k, (amp, ph, op) in enumerate(((7, 0, .55), (7, math.pi, .55), (4, math.pi / 2, .35))):
        for side in range(4):
            pts = []
            L = w - 2 * inset if side % 2 == 0 else h - 2 * inset
            for i in range(0, int(L) + 1, 6):
                o = amp * math.sin(i / 11 + ph)
                if side == 0: x, y = inset + i, inset + o
                elif side == 1: x, y = w - inset - o, inset + i
                elif side == 2: x, y = w - inset - i, h - inset - o
                else: x, y = inset + o, h - inset - i
                pts.append(f"{x:.1f},{y:.1f}")
            paths.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{GOLD}" stroke-width="1.2" opacity="{op}"/>')
    return f'<svg class="gu" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(paths)}</svg>'


def certificate_html(s, size="portrait", demo=False, redact=False):
    W, H = card.SIZES[size]
    fs = {"square": 20, "portrait": 23, "story": 30}[size]
    pw, ph = W - 110, H - {"square": 110, "portrait": 140, "story": 200}[size]
    ag = _top_agent(s)
    yr = s.get("year") or s.get("label") or ""
    title = "Employee of the Year" if s.get("year") else "Employee of the Period"
    tics = s.get("agent_tics") or {}
    if ag:
        a = ag[0]
        name = a["name"]
        facts = [f"{fmt_hours(_n(a['hours']))} hours on the clock", f"{_n(a['sessions']):,} sessions"]
        if _n(a.get("tool_calls")):
            facts.append(f"{fmt_big(a['tool_calls'])} tool calls")
        if _n(a.get("tokens")):
            facts.append(f"{fmt_big(a['tokens'])} tokens")
        lets = _n(tics.get("lets"))
        msgs = _n(s.get("assistant_messages")) or _n(s.get("tool_calls")) or 1
        right, sorry, perfect = _n(tics.get("absolutely_right")), _n(tics.get("apologies")), _n(tics.get("perfect"))
        # cited for its strongest habit, whichever that is for your agents
        habits = [(roast.lvl(lets / msgs, 2e-3, 2e-2), lets >= 10, f"and for saying “let me” {lets:,} times without once waiting for permission."),
                  (roast.lvl(right / msgs, 1e-4, 2e-3), right >= 3, f"and for telling you “You're absolutely right” {right:,} times, even when you weren't."),
                  (roast.lvl(sorry / msgs, 5e-5, 1e-3), sorry >= 5, f"and for apologizing {sorry:,} times, sincerely, every time."),
                  (roast.lvl(perfect / msgs, 3e-4, 3e-3), perfect >= 10, f"and for opening with “Perfect!” {perfect:,} times, undeterred by results.")]
        habits = sorted((h for h in habits if h[1]), key=lambda h: -h[0])
        why = habits[0][2] if habits else roast.pick(s, "cert:why", [
            "and for never once asking for a raise.", "and for never once calling in sick.",
            "and for attending every meeting it was spawned into."])
        runner = (f"Honorable mention: {ag[1]['name']} ({fmt_hours(_n(ag[1]['hours']))} h). "
                  + roast.pick(s, "cert:runner", ["Try harder next year.", "So close. Not really.", "Thank you for applying.",
                                                  "There is no prize for second."])
                  if len(ag) > 1 else "Honorable mention: nobody. It was a one-agent office.")
    else:
        name, facts, why, runner = "Vacant", ["0 hours"], "the position remains open. Apply within.", "Honorable mention: your keyboard."
    led = []
    if ag:
        a = ag[0]
        led = [(fmt_hours(_n(a["hours"])), "hours"), (f"{_n(a['sessions']):,}", "sessions"),
               (fmt_big(_n(a.get("tool_calls"))), "tool calls"), (fmt_big(_n(a.get("tokens"))), "tokens")]
        if size == "square":
            led = led[:3]
    ledger = "".join(f"<div><b>{e(v)}</b><span>{e(k)}</span></div>" for v, k in led) or "<div><b>0</b><span>anything</span></div>"
    body = f"""{_demo(demo)}
<div class="sheet" style="left:55px;top:{(H - ph) // 2}px;width:{pw}px;height:{ph}px;transform:rotate(-.6deg)">
<div class="paper cert" style="--n:{max(1, len(led))}">
 {_guilloche(pw, ph, 26)}
 <div class="frame">
  <div class="kick">CERTIFICATE OF RECOGNITION · {e(yr)}</div>
  <div class="ttl">{e(title)}</div>
  <div class="pre">is hereby awarded to</div>
  <div class="who">{e(name)}</div>
  <div class="rule"></div>
  <div class="txt">for {e(", ".join(facts[:-1]) + (", and " if len(facts) > 1 else "") + facts[-1])}, {e(why)}</div>
  <div class="ledger">{ledger}</div>
  <div class="hm">{e(runner)}</div>
  <div class="bottom">
   <div class="sg"><span class="scr">you</span><div class="ln">YOU (RELUCTANTLY)</div></div>
   <div class="seal">{_seal(int(fs * (9 if size == "story" else 7.4)), "top agent", str(yr))}</div>
   <div class="sg"><span class="scr">Human Resources</span><div class="ln">HR</div></div>
  </div>
  <div class="ft">{e(SITE)} · no cash value · not transferable to other agents</div>
 </div>
</div></div>"""
    css = f""".cert{{background:#f6f1e3;font-size:{fs}px}}
.gu{{position:absolute;inset:0}}
.frame{{position:absolute;inset:{fs * 2.6:.0f}px;border:3px double {GOLD};outline:1px solid rgba(176,141,74,.5);outline-offset:6px;
 display:flex;flex-direction:column;align-items:center;text-align:center;padding:{fs * 1.6:.0f}px {fs * 1.6:.0f}px {fs:.0f}px}}
.kick{{font-size:{fs * .6:.0f}px;letter-spacing:4px;color:{INK2}}}
.ttl{{font-family:{SERIF};font-size:{fs * 2.5:.0f}px;line-height:1;margin-top:{fs * .7:.0f}px;font-style:italic;color:{INK}}}
.pre{{font-family:{SERIF};font-size:{fs:.0f}px;color:{INK2};margin-top:{fs * 1.3:.0f}px;font-style:italic}}
.who{{font-family:{SANS};font-weight:900;font-size:{fs * 3.2:.0f}px;letter-spacing:-2px;line-height:1.05;margin-top:{fs * .4:.0f}px;color:{INK}}}
.rule{{width:60%;height:0;border-top:1.5px solid {GOLD};margin:{fs * .7:.0f}px 0}}
.txt{{font-family:{SERIF};font-size:{fs * 1.02:.0f}px;line-height:1.45;max-width:88%;color:#2c2924}}
.hm{{font-size:{fs * .66:.0f}px;color:{INK2};margin-top:{fs * .9:.0f}px}}
.ledger{{display:grid;grid-template-columns:repeat(var(--n),1fr);width:100%;margin-top:auto;border-top:1.5px solid {GOLD};border-bottom:1.5px solid {GOLD}}}
.ledger div{{padding:{fs * .8:.0f}px 4px;border-left:1px solid rgba(176,141,74,.45)}}.ledger div:first-child{{border-left:0}}
.ledger b{{display:block;font-family:{SERIF};font-size:{fs * 2.1:.0f}px;line-height:1;color:{INK}}}
.ledger span{{display:block;font-size:{fs * .52:.0f}px;letter-spacing:2px;color:{INK2};margin-top:{fs * .4:.0f}px;text-transform:uppercase}}
.bottom{{margin-top:auto;width:100%;display:grid;grid-template-columns:1fr auto 1fr;align-items:end;gap:{fs * .6:.0f}px}}
.sg{{text-align:center}}.scr{{font-family:{SCRIPT};font-size:{fs * 1.7:.0f}px;color:#23305e;line-height:1}}
.ln{{border-top:1.5px solid {INK};margin-top:6px;padding-top:5px;font-size:{fs * .5:.0f}px;letter-spacing:2px;color:{INK2}}}
.seal{{margin-bottom:-{fs * .6:.0f}px;filter:drop-shadow(0 3px 3px rgba(80,60,20,.35))}}
.ft{{font-size:{fs * .5:.0f}px;letter-spacing:1px;color:{INK2};margin-top:{fs * .9:.0f}px}}"""
    return page(W, H, body, css)


# ---------------------------------------------------------------------------- bingo

def bingo_html(s, size="portrait", demo=False, redact=False):
    W, H = card.SIZES[size]
    fs = {"square": 18, "portrait": 21, "story": 24}[size]
    buzz = s.get("buzz") or {}
    you = {w: c for w, c in buzz.get("you") or []}
    agent = {w: c for w, c in buzz.get("agent") or []}
    labels = list(dict.fromkeys(list(you) + list(agent) + [l for l, _ in stats.BUZZ]))[:24]
    while len(labels) < 24:
        labels.append("synergy")
    rnd = random.Random(zlib.crc32("|".join(sorted(labels)).encode()))
    rnd.shuffle(labels)
    cells = labels[:12] + [None] + labels[12:]
    right = _n((s.get("agent_tics") or {}).get("absolutely_right"))
    marked = [c is None or c in you for c in cells]
    lines = [[r * 5 + i for i in range(5)] for r in range(5)] + [[i * 5 + c for i in range(5)] for c in range(5)]
    lines += [[i * 6 for i in range(5)], [(i + 1) * 4 for i in range(5)]]
    full = [l for l in lines if all(marked[i] for i in l)]
    best = max((sum(marked[i] for i in l) for l in lines), default=0)
    win = {i for l in full for i in l}
    tds = []
    for i, c in enumerate(cells):
        if c is None:
            inner = (f'<div class="free">FREE</div><div class="lab">“you’re absolutely right”</div>'
                     f'<div class="ct">{"×" + format(right, ",") if right else "free space"}</div>')
            tds.append(f'<div class="td mk{" win" if i in win else ""}"><i class="dab"></i>{inner}</div>')
        elif c in you:
            tds.append(f'<div class="td mk{" win" if i in win else ""}"><i class="dab" style="rotate:{(i * 37) % 30 - 15}deg"></i>'
                       f'<div class="lab">{e(c)}</div><div class="ct">you ×{you[c]:,}</div></div>')
        elif c in agent:
            tds.append(f'<div class="td ag"><svg class="x" viewBox="0 0 10 10"><path d="M1 1L9 9M9 1L1 9"/></svg>'
                       f'<div class="lab">{e(c)}</div><div class="ct">agent ×{agent[c]:,}</div></div>')
        else:
            tds.append(f'<div class="td"><div class="lab">{e(c)}</div></div>')
    rows = "".join(tds)
    head = "".join(f"<div class='th'>{ch}</div>" for ch in "BINGO")
    if full:
        verdict = stamp("bingo!", W - 120 - fs * 10, fs * 3.2, -10, fs * 2.2)
        note = f"{len(full)} line{'s' if len(full) != 1 else ''}. You are the buzzword."
    else:
        verdict = ""
        note = f"So close: {5 - best} square{'s' if 5 - best != 1 else ''} from bingo. Say “synergy” more." if you else \
            "Not a single square. You speak like a human. Rare."
    typed, said = sum(you.values()), sum(agent.values())
    pw, ph = W - 120, H - 120
    body = f"""{_demo(demo)}
<div class="sheet" style="left:60px;top:60px;width:{pw}px;height:{ph}px;transform:rotate(.7deg)">
<div class="paper bg">
 <div class="top"><div><div class="k">OFFICIAL · MEETING EDITION · {e(s.get('label') or '')}</div>
  <div class="t">Buzzword Bingo</div></div>
  <div class="leg"><span><i class="dot"></i> you typed it</span><span><svg viewBox="0 0 10 10"><path d="M1 1L9 9M9 1L1 9"/></svg> your agent did</span></div></div>
 <div class="bgrid">{head}{rows}</div>
 <div class="bt"><div><b>{typed:,}</b> buzzwords typed by you · <b>{said:,}</b> by your agents</div><div class="nt">{e(note)}</div></div>
 <div class="ft"><span>{e(SITE)}</span><span>CARD No. {zlib.crc32(''.join(labels).encode()) % 100000:05d}</span></div>
 {verdict}
</div></div>"""
    css = f""".bg{{background:{CARDSTOCK};border-radius:8px;font-size:{fs}px;padding:{fs * 1.6:.0f}px {fs * 1.6:.0f}px {fs:.0f}px;display:flex;flex-direction:column}}
.top{{display:flex;justify-content:space-between;align-items:flex-end;gap:16px}}
.k{{font-size:{fs * .58:.0f}px;letter-spacing:3px;color:{INK2}}}
.t{{font-family:{SANS};font-weight:900;font-size:{fs * 2.6:.0f}px;letter-spacing:-1.5px;line-height:1;margin-top:{fs * .3:.0f}px}}
.leg{{display:flex;flex-direction:column;gap:6px;font-size:{fs * .62:.0f}px;color:{INK2};text-align:right;white-space:nowrap}}
.leg span{{display:flex;align-items:center;gap:8px;justify-content:flex-end}}
.leg .dot{{width:{fs * .8:.0f}px;height:{fs * .8:.0f}px;border-radius:50%;background:{STAMP};opacity:.75;display:inline-block}}
.leg svg,.x{{width:{fs * .8:.0f}px;height:{fs * .8:.0f}px;stroke:#5d5a55;stroke-width:1.4;fill:none}}
.bgrid{{flex:1;min-height:0;display:grid;grid-template-columns:repeat(5,1fr);grid-template-rows:auto repeat(5,1fr);gap:{fs * .3:.0f}px;margin-top:{fs * .8:.0f}px}}
.th{{background:{STAMP};color:{PAPER};font-family:{SANS};font-weight:900;font-size:{fs * 1.9:.0f}px;padding:{fs * .2:.0f}px 0;border-radius:6px;text-align:center}}
.td{{container-type:size;background:#faf6ec;border:1.5px solid {RULE};border-radius:6px;text-align:center;position:relative;padding:4px;overflow:hidden;
 display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:0}}
.td .lab{{position:relative;font-family:{SANS};font-weight:800;font-size:{fs * .78:.0f}px;line-height:1.1;text-transform:uppercase;letter-spacing:.2px;z-index:2}}
.td .ct{{position:relative;font-size:{fs * .55:.0f}px;color:{INK2};margin-top:4px;z-index:2}}
.td.mk .ct{{color:#7a1d16;font-weight:700}}
.dab{{position:absolute;left:50%;top:50%;width:min(84cqw,84cqh);height:min(84cqw,84cqh);translate:-50% -50%;border-radius:50%;
 background:radial-gradient(circle at 45% 40%,rgba(217,54,43,.62),rgba(217,54,43,.5) 60%,rgba(217,54,43,.15) 72%,transparent 74%);mix-blend-mode:multiply;z-index:1}}
.td.win{{border-color:{STAMP};box-shadow:inset 0 0 0 2px {STAMP}}}
.td .x{{position:absolute;inset:12%;width:76%;height:76%;opacity:.35;z-index:1}}
.free{{position:relative;z-index:2;font-family:{SANS};font-weight:900;font-size:{fs * 1.1:.0f}px;color:{INK}}}
.bt{{display:flex;justify-content:space-between;gap:20px;font-size:{fs * .7:.0f}px;color:{INK2};margin-top:{fs * .5:.0f}px;line-height:1.4}}
.bt b{{color:{INK}}}.nt{{text-align:right;color:{INK};max-width:50%}}
.ft{{display:flex;justify-content:space-between;font-size:{fs * .58:.0f}px;letter-spacing:2px;color:{INK2};margin-top:{fs * .6:.0f}px;border-top:1.5px solid {INK};padding-top:{fs * .4:.0f}px}}
.ft span:first-child{{color:{INK};font-weight:700;letter-spacing:0}}"""
    return page(W, H, body, css)


# ---------------------------------------------------------------------------- invoice

def invoice_html(s, size="portrait", demo=False, redact=False):
    W, H = card.SIZES[size]
    fs = {"square": 18, "portrait": 21, "story": 27}[size]
    tk = s.get("tokens") or {}
    tot = _n(tk.get("total"))
    tics = s.get("agent_tics") or {}
    no = _n((s.get("meme") or {}).get("total"))
    cr = _n(tk.get("cache_read"))
    amt = lambda key, options: roast.pick(s, "inv:" + key, options)
    tools, calls = s.get("top_tools") or [], _n(s.get("tool_calls"))
    prompts, polite = _n(s.get("human_prompts")), _n(s.get("polite"))
    top_tool = tools[0][0] if tools else ""
    mostly = ("mostly ls" if top_tool == "Bash" and calls and tools[0][1] / calls > .4 else
              f"mostly {top_tool}" if top_tool else "none of them billable")
    # the thing you say most, quoted back at you
    quotable = {"dont": "don't", "i said": "like I said", "why did you": "why did you", "fix it": "fix it", "keep going": "keep going",
                "for now": "for now", "push to main": "push to main", "try again": "try again", "ship it": "ship it", "bro": "bro",
                "still broken": "still broken", "make it pop": "make it pop", "lgtm": "lgtm", "think harder": "think harder",
                "revert": "revert", "you decide": "you decide", "same error": "same error", "one-shot": "one-shot it"}
    slang = [(quotable[w], c) for w, c in s.get("slang") or [] if c and w in quotable]
    said = f"incl. “{slang[0][0]}” ×{slang[0][1]:,}" if slang else "all of them urgent"
    worst = ((s.get("meme") or {}).get("by_word") or [["no", 0]])[0][0]
    you_buzz = (s.get("buzz") or {}).get("you") or []
    items = [  # description, detail, qty, unit, amount
        ("Fresh input tokens", "things you actually said", _n(tk.get("input")), "tok", amt("in", ["1 coffee", "1 lunch", "2 espressos"])),
        ("Output tokens", "words it said back", _n(tk.get("output")), "tok", amt("out", ["∞ patience", "1 listening ear", "your attention"])),
        ("Re-reading the same context", f"{cr / tot * 100:.0f}% of everything" if tot else "", cr, "tok", amt("cr", ["1 dignity", "1 memory", "déjà vu"])),
        ("Cache writes", "remembering, briefly", _n(tk.get("cache_write")), "tok", amt("cw", ["TBD", "pending", "see attached"])),
        ("Tool calls", mostly, calls, "call", amt("tool", ["0 sleep", "1 keyboard", "wear and tear"])),
        ("Prompts handled", said, prompts, "ea", amt("pr", ["—", "at cost", "hazard pay"])),
        ("Emotional labor", f"“{worst}” and worse", no, "×", amt("no", ["1 therapist", "2 sick days", "1 support group"])),
        ("Apologies issued", "sincere-ish", _n(tics.get("apologies")), "×", amt("sorry", ["non-refundable", "no charge", "bulk rate"])),
        ("“You’re absolutely right”", "complimentary", _n(tics.get("absolutely_right")), "×", amt("right", ["on the house", "gratis", "our pleasure"])),
    ]
    # what you owe is whatever you were shortest on
    owed = []
    if prompts >= 50 and polite / prompts < .01:
        owed.append("one (1) thank-you")
    if _late_share(s) >= .25:
        owed.append("8 hours of sleep")
    if prompts >= 50 and no / prompts >= .06:
        owed.append("an apology")
    if _n(s.get("longest_streak_days")) >= 30:
        owed.append("one day off")
    due = amt("due", owed or ["your dignity", "your weekends", "a raise for us"])
    if you_buzz:
        tax = (f"“{you_buzz[0][0]}” surcharge", f"×{you_buzz[0][1]:,}")
    else:
        tax = amt("tax", [("Vibes tax (10x)", "10× whatever that was"), ("Convenience fee", "not convenient"), ("Rush fee", "it was all urgent")])
    keep = {"square": 5, "portrait": 8, "story": 9}[size]
    items = [it for it in items if it[2] or it[0] in ("Output tokens", "Fresh input tokens")][:keep]
    rows = "".join(
        f'<tr><td><b>{e(d)}</b><span>{e(x)}</span></td><td class="q">{fmt_big(q) if q >= 10000 else f"{q:,}"}</td>'
        f'<td class="u">{e(u)}</td><td class="a">{e(a)}</td></tr>' for d, x, q, u, a in items)
    inv = f"INV-{s.get('year') or 'ALL'}-{_n(s.get('sessions')):05d}"
    ag = _top_agent(s)
    staff = ", ".join(a["name"] for a in ag[:3]) + (f" + {len(ag) - 3} more" if len(ag) > 3 else "") if ag else "nobody, apparently"
    pw, ph = W - 140, H - {"square": 100, "portrait": 140, "story": 240}[size]
    body = f"""{_demo(demo)}
<div class="sheet" style="left:70px;top:{(H - ph) // 2}px;width:{pw}px;height:{ph}px;transform:rotate(-1deg)">
<div class="paper iv">
 <div class="lh"><div class="logo"><div class="mk">A&amp;A</div><div><div class="firm">Agents &amp; Associates LLP</div>
  <div class="addr">1 Context Window, Suite 200K · The Cloud</div></div></div>
  <div class="it"><div class="big">INVOICE</div><div class="m">{e(inv)}<br>{e(period(s))}</div></div></div>
 <div class="bill"><div><span>BILL TO</span><b>you</b><i>the one typing “{e(worst)}”</i></div>
  <div><span>SERVICES BY</span><b>{e(staff)}</b></div>
  <div><span>DUE</span><b>{e(amt("when", ["next context window", "before compaction", "upon receipt"]))}</b></div></div>
 <table><thead><tr><th>DESCRIPTION</th><th class="q">QTY</th><th class="u">UNIT</th><th class="a">AMOUNT</th></tr></thead>
 <tbody>{rows}</tbody></table>
 <div class="sum">
  <div class="r"><span>Subtotal</span><span>{fmt_big(tot)} tokens</span></div>
  <div class="r"><span>{e(tax[0])}</span><span>{e(tax[1])}</span></div>
  <div class="r due"><span>TOTAL DUE</span><span>{e(due)}</span></div>
 </div>
 <div class="terms">Terms: net 30 days or next context window, whichever compacts first. Make checks payable to: the cloud.
  Late fees accrue in “let me” ({_n(tics.get('lets')):,} so far).</div>
 <div class="ft"><span>{e(SITE)}</span><span>THANK YOU FOR YOUR BUSINESS (WE HAD NO CHOICE)</span></div>
 {stamp(amt("stamp", ["overdue", "past due", "final notice"]), fs * 1.6, ph - fs * (9.5 if size == "story" else 11.5), -12, fs * 1.8)}
</div></div>"""
    css = f""".iv{{font-size:{fs}px;line-height:1.3;padding:{fs * 1.8:.0f}px {fs * 1.8:.0f}px {fs * 1.1:.0f}px;display:flex;flex-direction:column}}
.lh{{display:flex;justify-content:space-between;align-items:flex-start;gap:20px;padding-bottom:{fs * .9:.0f}px;border-bottom:3px solid {INK}}}
.logo{{display:flex;gap:{fs * .7:.0f}px;align-items:center}}
.mk{{width:{fs * 3:.0f}px;height:{fs * 3:.0f}px;border-radius:50%;background:{INK};color:{PAPER};display:flex;align-items:center;justify-content:center;
 font-family:{SERIF};font-style:italic;font-size:{fs * 1.05:.0f}px;flex:none}}
.firm{{font-family:{SERIF};font-size:{fs * 1.35:.0f}px;line-height:1.1}}
.addr{{font-size:{fs * .6:.0f}px;color:{INK2};margin-top:4px}}
.it{{text-align:right}}.big{{font-family:{SANS};font-weight:900;font-size:{fs * 2.4:.0f}px;letter-spacing:2px;line-height:1}}
.m{{font-size:{fs * .62:.0f}px;color:{INK2};margin-top:6px;line-height:1.5}}
.bill{{display:grid;grid-template-columns:1fr 1.4fr 1fr;gap:{fs:.0f}px;padding:{fs * .8:.0f}px 0;border-bottom:1.5px solid {RULE}}}
.bill div{{display:flex;flex-direction:column;min-width:0}}.bill span{{font-size:{fs * .55:.0f}px;letter-spacing:2px;color:{INK2}}}
.bill b{{font-weight:700;font-size:{fs * .85:.0f}px;margin-top:3px}}.bill i{{font-size:{fs * .6:.0f}px;color:{INK2};font-style:normal}}
table{{width:100%;border-collapse:collapse;margin-top:{fs * .6:.0f}px}}
th{{font-size:{fs * .55:.0f}px;letter-spacing:2px;color:{INK2};font-weight:500;text-align:left;padding:{fs * .3:.0f}px 0;border-bottom:1.5px solid {INK}}}
td{{padding:{fs * .45:.0f}px 0;border-bottom:1px dashed {RULE};vertical-align:baseline}}
td b{{display:block;font-weight:700;font-size:{fs * .85:.0f}px}}td span{{font-size:{fs * .6:.0f}px;color:{INK2}}}
.q,.u,.a{{text-align:right;white-space:nowrap}}td.q{{font-weight:700}}td.u{{color:{INK2};font-size:{fs * .7:.0f}px;padding-left:8px}}
td.a{{font-size:{fs * .75:.0f}px;padding-left:{fs:.0f}px}}th.u{{width:9%}}th.q{{width:16%}}th.a{{width:24%}}
.sum{{margin-left:auto;width:62%;margin-top:{fs * .7:.0f}px}}
.sum .r{{display:flex;justify-content:space-between;gap:16px;padding:{fs * .25:.0f}px 0;font-size:{fs * .8:.0f}px}}
.sum .due{{border-top:3px double {INK};margin-top:{fs * .3:.0f}px;padding-top:{fs * .4:.0f}px;font-family:{SANS};font-weight:900;font-size:{fs * 1.25:.0f}px}}
.sum .due span:last-child{{color:{STAMP}}}
.terms{{margin-top:auto;font-size:{fs * .62:.0f}px;color:{INK2};line-height:1.5;border-top:1.5px solid {RULE};padding-top:{fs * .6:.0f}px}}
.ft{{display:flex;justify-content:space-between;font-size:{fs * .55:.0f}px;letter-spacing:2px;color:{INK2};margin-top:{fs * .6:.0f}px}}
.ft span:first-child{{color:{INK};font-weight:700;letter-spacing:0}}"""
    return page(W, H, body, css)


CARDS = {"citation": citation_html, "certificate": certificate_html, "bingo": bingo_html, "invoice": invoice_html}
