"""codewrapped: turn a stats JSON into roasts, of you and of your agents.

Every line is picked by a rule over the numbers; nothing reads message text. Each roast is
(spice, who, big, line), who being "you" or "agent": the card shows the spiciest ones that the data supports.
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
    if tics.get("lets", 0) >= 100:
        add(45, "agent", f"{tics['lets']:,}", "times it said “let me”. It never once waited for permission.")
    if s.get("prompt_chars_avg", 0) >= 800:
        add(42, "you", f"{s['prompt_chars_avg']:,}", "characters per prompt, on average. That's not a prompt, that's a PRD.")
    out.sort(key=lambda r: -r[0])
    return out


if __name__ == "__main__":
    import json, sys
    for spice, who, big, line in roasts(json.load(open(sys.argv[1]))):
        print(f"{spice:3d}  {who:5}  {big:>10}  {line}")
