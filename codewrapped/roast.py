"""codewrapped: turn a stats JSON into roasts, of you and of your agents.

Every line is picked by a rule over the numbers; nothing reads message text. Each roast is
(spice, who, big, line), who being "you" or "agent": the card shows the spiciest ones that the data supports.
titles() hands out the -maxxing titles you earned, and post() writes the text for your post.
"""

WAR_AND_PEACE_TOKENS = 780_000  # ~587k words


def _n(x):
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if x >= div:
            v = x / div
            return (f"{v:.1f}" if v < 100 else f"{v:.0f}") + suf
    return f"{int(x):,}"


def _hour(h):
    return "12am" if h == 0 else "12pm" if h == 12 else f"{h % 12}{'am' if h < 12 else 'pm'}"


def roasts(s, redact=False):
    out = []
    add = lambda spice, who, big, line: out.append((spice, who, big, line))
    tics = s.get("agent_tics") or {}
    buzz = s.get("buzz") or {}
    you_buzz, agent_buzz = buzz.get("you") or [], buzz.get("agent") or []
    no = s["meme"]["total"]
    right = tics.get("absolutely_right", 0)
    sorry = tics.get("apologies", 0)

    if no and right >= 3:
        add(95, "agent", f"{no:,}", f"times you told it “no”. It said “You're absolutely right” {right:,} times. Nobody learned anything.")
    elif no:
        add(80, "you", f"{no:,}", "times you told it “no”. It nodded, then did it again.")
    tools = dict(s.get("top_tools") or [])
    if s["tool_calls"] and tools.get("Bash", 0) / s["tool_calls"] > 0.4:
        pct = round(tools["Bash"] / s["tool_calls"] * 100)
        add(85, "you", f"{pct}%", "of all tool calls were Bash. You hired a senior engineer and made it run ls.")
    bh = s.get("busiest_hour")
    if bh is not None and (bh <= 4 or bh >= 23):
        add(90, "you", _hour(bh), "is your peak hour. Your agent is worried about you.")
    elif bh is not None and 9 <= bh <= 17:
        add(40, "you", _hour(bh), "is your peak hour. Prompting on company time. Bold.")
    ls = s.get("longest_session") or {}
    if ls.get("hours", 0) >= 6:
        where = "" if redact or not ls.get("project") else f" on {ls['project']}"
        add(75, "you", f"{ls['hours']:g}h", f"in one sitting{where}. Blink twice if you need help.")
    if s.get("longest_streak_days", 0) >= 14:
        add(60, "you", f"{s['longest_streak_days']} days", "in a row. Your agent doesn't get weekends either, but it never had a choice.")
    tk = s["tokens"]["total"]
    if tk >= WAR_AND_PEACE_TOKENS * 10:
        reread = s["tokens"].get("cache_read", 0) / tk if tk else 0
        tail = f" {reread * 100:.0f}% of it was re-reading the same context." if reread > 0.5 else ""
        add(70, "agent", f"{_n(tk / WAR_AND_PEACE_TOKENS)}×", f"War and Peace, in tokens.{tail}")
    if you_buzz:
        w, n = you_buzz[0]
        if n >= 3:
            add(88, "you", f"“{w}”", f"You typed it {n:,} times. To a computer. Who are you trying to impress?")
    if agent_buzz:
        w, n = agent_buzz[0]
        if n >= 10:
            learned = any(x == w for x, _ in you_buzz)
            add(72, "agent", f"{n:,}", f"times your agent said “{w}”. " + ("It learned that from you." if learned else "It's been reading LinkedIn."))
    if sorry >= 5:
        add(55, "agent", f"{sorry:,}", "apologies from your agent. Groveling, at scale.")
    polite = s.get("polite", 0)
    if s.get("human_prompts", 0) >= 50:
        if polite == 0:
            add(78, "you", "0", "times you said please or thanks. The machines are taking notes.")
        elif polite / s["human_prompts"] >= 0.03:
            add(50, "you", f"{polite:,}", "pleases and thank-yous. You'll be spared in the uprising.")
    if s.get("caps_prompts", 0) >= 2:
        add(65, "you", f"{s['caps_prompts']:,}", "prompts in ALL CAPS. It heard you the first time.")
    agents = [a for a in s.get("agents", []) if a["hours"] >= 0.5 or a["sessions"] >= 3]
    if len(agents) >= 4:
        add(68, "you", f"{len(agents)}", "different coding agents. Commitment issues.")
    hours = s.get("active_hours") or 0
    prompts = s.get("human_prompts") or 0
    slang = dict(s.get("slang") or [])
    if hours >= 10 and tk / hours >= 20e6:
        add(86, "you", _n(tk / hours), "tokens an hour, every hour you were on. Tokenmaxxing is not a personality. It is now.")
    cr = s["tokens"].get("cache_read", 0)
    if tk >= 1e8 and cr / tk >= 0.9:
        add(58, "agent", f"{cr / tk * 100:.0f}%", "of your tokens were it re-reading context it already had. It has read your codebase more times than you have.")
    top = max(agents, key=lambda a: a["hours"], default=None)
    share = top["hours"] / (sum(a["hours"] for a in agents) or 1) if top else 0
    if top and len(agents) >= 2 and share >= 0.8 and hours >= 20:
        add(74, "you", f"{share * 100:.0f}%", f"of your hours were with {top['name']}. {maxxing(top['id'])}. At this point it's a relationship.")
    par = s.get("parallel") or {}
    if par.get("max", 0) >= 4:
        crowd = f" {par['hours_3plus']:,.0f} hours with three or more going." if par.get("hours_3plus", 0) >= 1 else ""
        add(82, "you", f"{par['max']}", f"sessions running at once.{crowd} You're not a developer anymore, you're middle management.")
    short = s.get("short_prompts", 0)
    if prompts >= 50 and short / prompts >= 0.2:
        add(76, "you", f"{short / prompts * 100:.0f}%", "of your prompts were under 15 characters. “fix it” is not a spec.")
    broken = slang.get("still broken", 0) + slang.get("same error", 0)
    if broken >= 5:
        perfect = tics.get("perfect", 0)
        tail = f" It opened with “Perfect!” {perfect:,} times anyway." if perfect >= 10 else " Each time, it was “fixed”."
        add(91, "agent", f"{broken:,}", f"times you said “still broken” or “same error”.{tail}")
    elif tics.get("perfect", 0) >= 25:
        add(62, "agent", f"{tics['perfect']:,}", "times it opened with “Perfect!”. Narrator: it was not perfect.")
    retry = slang.get("try again", 0) + slang.get("fix it", 0)
    if retry >= 10:
        add(70, "you", f"{retry:,}", "times you said “fix it” or “try again”. Prompt engineering, distilled.")
    if slang.get("keep going", 0) >= 10:
        add(52, "you", f"{slang['keep going']:,}", "prompts that were just “continue”. Next episode, but for code.")
    if slang.get("just", 0) >= 25:
        add(63, "you", f"{slang['just']:,}", "times you said “just”. Nothing was ever “just”.")
    if slang.get("actually", 0) >= 15:
        add(57, "you", f"{slang['actually']:,}", "times you said “actually”. Changing the requirements mid-flight. Classic.")
    if slang.get("lgtm", 0) >= 3:
        add(73, "you", f"{slang['lgtm']:,}", "times you typed “lgtm”. Did it, though? Did it look good?")
    send = slang.get("ship it", 0) + slang.get("lfg", 0) + slang.get("yolo", 0)
    if send >= 3:
        add(77, "you", f"{send:,}", "times you said “ship it”, “lfg” or “yolo”. QA has left the chat.")
    if slang.get("bro", 0) >= 3:
        add(81, "you", f"{slang['bro']:,}", "times you called your agent “bro”. It's not your bro. It's a probability distribution.")
    if slang.get("cooked", 0) >= 3:
        add(66, "you", f"{slang['cooked']:,}", "times you declared something “cooked”. Usually the code. Sometimes you.")
    if slang.get("make it pop", 0) >= 2:
        add(79, "you", f"{slang['make it pop']:,}", "times you asked it to “make it pop”. A designer felt that somewhere.")
    if slang.get("vibes", 0) >= 5:
        add(54, "you", f"{slang['vibes']:,}", "mentions of vibes. The vibes were not peer-reviewed.")
    week = s.get("week_hours")
    if week and len(week) == 7 and hours >= 20:
        wknd = sum(sum(week[d]) for d in (5, 6)) / hours
        if wknd >= 0.2:
            add(61, "you", f"{wknd * 100:.0f}%", "of your hours were on weekends. Grass is free, by the way.")
    bd = s.get("busiest_day") or {}
    if bd.get("hours", 0) >= 14:
        add(69, "you", f"{bd['hours']:g}h", "in a single day. That's not a workday, that's a hostage situation.")
    reads, edits = tools.get("Read", 0), tools.get("Edit", 0)
    if edits >= 50 and reads / edits >= 4:
        add(48, "agent", f"{reads / edits:.0f}×", "as many file reads as edits. Measure twice, cut once, read forty times.")
    if tics.get("lets", 0) >= 100:
        add(45, "agent", f"{tics['lets']:,}", "times it said “let me”. It never once waited for permission.")
    if s.get("prompt_chars_avg", 0) >= 800:
        add(42, "you", f"{s['prompt_chars_avg']:,}", "characters per prompt, on average. That's not a prompt, that's a PRD.")
    out.sort(key=lambda r: -r[0])
    return out


# agent id -> the word you earn for never leaving it
_MAXX = {"claude": "Claudemaxxing", "codex": "Codexmaxxing", "cursor": "Cursormaxxing", "gemini": "Geminimaxxing",
         "antigravity": "Antigravitymaxxing", "opencode": "OpenCodemaxxing", "hermes": "Hermesmaxxing", "grok": "Grokmaxxing"}


def maxxing(agent_id):
    return _MAXX.get(agent_id) or (str(agent_id or "agent").capitalize() + "maxxing")


def titles(s):
    """the -maxxing titles your numbers earned, strongest first, as (title, why)"""
    out = []
    # scores are capped so that among strong titles, the order below decides
    add = lambda score, title, why: score >= 1 and out.append((min(score, 2.5), title, why))
    hours = s.get("active_hours") or 0
    tk = (s.get("tokens") or {}).get("total", 0)
    cr = (s.get("tokens") or {}).get("cache_read", 0)
    prompts = s.get("human_prompts") or 0
    agents = [a for a in s.get("agents") or [] if a.get("hours", 0) >= 0.5]
    if hours >= 10:
        add(tk / hours / 20e6, "Tokenmaxxing", f"{_n(tk / hours)} tokens an hour")
    if agents and hours >= 20:
        top = max(agents, key=lambda a: a["hours"])
        share = top["hours"] / (sum(a["hours"] for a in agents) or 1)
        add((share - 0.5) / 0.15, maxxing(top["id"]), f"{share * 100:.0f}% of hours with {top['name']}")
    if tk >= 1e8:
        add((cr / tk - 0.8) / 0.1, "Cachemaxxing", f"{cr / tk * 100:.0f}% of tokens were cache reads")
    if len(agents) >= 4:
        add(len(agents) / 4, "Agentmaxxing", f"{len(agents)} agents on staff")
    par = s.get("parallel") or {}
    add(par.get("max", 0) / 4, "Parallelmaxxing", f"{par.get('max', 0)} sessions at once")
    hist = s.get("hour_histogram") or []
    if len(hist) == 24 and hours >= 10:
        late = sum(hist[h] for h in (22, 23, 0, 1, 2, 3, 4)) / (sum(hist) or 1)
        add(late / 0.25, "Nightmaxxing", f"{late * 100:.0f}% of hours after 10pm")
    week = s.get("week_hours")
    if week and len(week) == 7 and hours >= 20:
        wknd = sum(sum(week[d]) for d in (5, 6)) / hours
        add(wknd / 0.2, "Weekendmaxxing", f"{wknd * 100:.0f}% of hours on weekends")
    add((s.get("longest_streak_days") or 0) / 30, "Streakmaxxing", f"{s.get('longest_streak_days', 0)} days in a row")
    add((s.get("prompt_chars_avg") or 0) / 600, "Promptmaxxing", f"{s.get('prompt_chars_avg', 0):,} characters per prompt")
    if prompts >= 50:
        add(s.get("short_prompts", 0) / prompts / 0.2, "Lowballing", "prompts under 15 characters, often")
        add((s.get("meme") or {}).get("total", 0) / prompts / 0.04, "Rejectionmaxxing", f"told it “no” {(s.get('meme') or {}).get('total', 0):,} times")
    out.sort(key=lambda t: -t[0])
    return [(t, why) for _, t, why in out]


def _brags(s):
    """first-person lines for the post, spiciest first, each only when the numbers back it"""
    out = []
    add = lambda spice, line: out.append((spice, line))
    tics, slang = s.get("agent_tics") or {}, dict(s.get("slang") or [])
    no, right = (s.get("meme") or {}).get("total", 0), tics.get("absolutely_right", 0)
    hours = s.get("active_hours") or 0
    tk = (s.get("tokens") or {}).get("total", 0)
    agents = [a for a in s.get("agents") or [] if a.get("hours", 0) >= 0.5]
    if no and right >= 3:
        add(95, f"I told it “no” {no:,} times. It said I was absolutely right {right:,} times. Nobody learned anything.")
    elif no >= 20:
        add(80, f"I told it “no” {no:,} times.")
    broken = slang.get("still broken", 0) + slang.get("same error", 0)
    if broken >= 5:
        add(90, f"I said “still broken” {broken:,} times. Each time, it was “fixed”.")
    par = (s.get("parallel") or {}).get("max", 0)
    if par >= 4:
        add(84, f"I ran {par} sessions at once. I'm middle management now.")
    if hours >= 10 and tk / hours >= 20e6:
        add(83, f"{_n(tk / hours)} tokens an hour. Tokenmaxxing is a lifestyle.")
    if slang.get("bro", 0) >= 3:
        add(82, f"I called my agent “bro” {slang['bro']:,} times.")
    send = slang.get("ship it", 0) + slang.get("lfg", 0) + slang.get("yolo", 0)
    if send >= 3:
        add(78, f"I said “ship it” {send:,} times. QA has left the chat.")
    if agents and hours >= 20:
        top = max(agents, key=lambda a: a["hours"])
        share = top["hours"] / (sum(a["hours"] for a in agents) or 1)
        if share >= 0.8 and len(agents) >= 2:
            add(74, f"{share * 100:.0f}% of it with {top['name']}. {maxxing(top['id'])}. It's a relationship now.")
    if slang.get("make it pop", 0) >= 2:
        add(76, f"I asked it to “make it pop” {slang['make it pop']:,} times.")
    bd = (s.get("busiest_day") or {}).get("hours", 0)
    if bd >= 14:
        add(70, f"{bd:g} hours in one day. I'm fine.")
    if slang.get("just", 0) >= 25:
        add(62, f"I said “just” {slang['just']:,} times. Nothing was ever “just”.")
    if tk >= WAR_AND_PEACE_TOKENS * 10:
        add(60, f"That's {_n(tk / WAR_AND_PEACE_TOKENS)} copies of War and Peace, in tokens.")
    if s.get("human_prompts", 0) >= 50 and not s.get("polite"):
        add(66, "I said please 0 times. The machines are taking notes.")
    out.sort(key=lambda r: -r[0])
    return [line for _, line in out]


def post(s, arch=None, limit=230):
    """the text of your post, without the link: a headline, your titles, the best lines that fit"""
    hours = s.get("active_hours") or 0
    year = s.get("label") or ""
    when = f" in {year}" if year and year != "all time" else ""
    parts = [f"I spent {hours:,.0f} hours with my coding agents{when}." if hours >= 1 else "My coding agents and I had a quiet year."]
    ts = [t.lower() for t, _ in titles(s)]
    if arch:
        parts.append(f"Officially {arch}." + (f" Currently {ts[0]}." if ts else ""))
    elif ts:
        parts.append(f"Currently {ts[0]}.")
    for line in _brags(s):
        if len(" ".join(parts + [line])) <= limit:
            parts.append(line)
            if len(parts) >= 4:
                break
    return " ".join(parts)
