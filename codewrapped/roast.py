"""codewrapped: turn a stats JSON into roasts, of you and of your agents.

Every line is picked by a rule over the numbers; nothing reads message text.

Two people with different numbers should get different paperwork, so:
  - a roast is ranked by how far past normal YOU are on it, not by how good the joke is.
    barely clearing a threshold puts a line at the bottom; being extreme puts it on top.
  - every roast has several phrasings; which one you get is seeded from your own history,
    so it is the same every time you run it and different from the next person's.
  - the surfaces (review card, post text, receipt note, story page) each take different
    roasts, so one person never reads the same joke three times. see surfaces().

roasts() is the ranked list as (spice, who, big, line), who being "you" or "agent".
titles() hands out the -maxxing titles you earned, and post() writes the text for your post.
"""
import math, re, zlib

WAR_AND_PEACE_TOKENS = 780_000  # ~587k words


def _n(x):
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if x >= div:
            v = x / div
            return (f"{v:.1f}" if v < 100 else f"{v:.0f}") + suf
    return f"{int(x):,}"


def _hour(h):
    return "12am" if h == 0 else "12pm" if h == 12 else f"{h % 12}{'am' if h < 12 else 'pm'}"


# ---------------------------------------------------------------------------- how extreme, and which phrasing

def lvl(v, lo, hi):
    """0..1: where v sits between "just notable" (lo) and "top of the class" (hi), on a log scale"""
    if not v or v <= lo:
        return 0.0
    return min(1.0, math.log(v / lo) / math.log(hi / lo))


def lin(v, lo, hi):
    """the same, for shares and other things that are already linear"""
    if not v or v <= lo:
        return 0.0
    return min(1.0, (v - lo) / (hi - lo))


def singular(text):
    """“1 hours” -> “1 hour”, for the counts that can come out as exactly one"""
    return re.sub(r"(?<![\d,.])1 (times|hours|days|prompts|buzzwords|jobs|sessions|agents)\b", lambda m: "1 " + m.group(1)[:-1], text)


def seed(s):
    """a number that is stable for one person's history and different for the next person's"""
    r = s.get("range") or {}
    key = f"{r.get('first_event') or s.get('sessions') or 0}|{s.get('label') or ''}"
    return zlib.crc32(key.encode())


def _h(s, key):
    return zlib.crc32(f"{seed(s)}:{key}".encode())


def pick(s, key, options):
    """one of options, chosen by your seed: the same on every run, different between people"""
    options = list(options)
    return options[_h(s, key) % len(options)] if options else ""


def real_agents(s):
    """agents you actually used (3% of your hours, or 5 hours), not ones you opened once"""
    ag = [a for a in s.get("agents") or [] if (a.get("hours") or 0) > 0]
    tot = sum(a["hours"] for a in ag) or 1
    return [a for a in ag if a["hours"] >= 5 or a["hours"] / tot >= .03]


def subagent_calls(s):
    tools = dict(s.get("top_tools") or [])
    return sum(tools.get(k, 0) for k in ("Agent", "Task", "SendMessage"))


# ---------------------------------------------------------------------------- the roasts

def ranked(s, redact=False):
    """every roast your numbers support, most-you first, as dicts:
    key, who, score, x (0..1, how extreme you are), big, line, brag (first person, or None)"""
    out = []

    def add(key, who, base, x, big, lines, brags=()):
        # the joke's own quality is worth up to 40, how extreme you are up to 60,
        # and a few seeded points keep two near-identical people from tying the same way
        score = .4 * base + 60 * x + (_h(s, "j:" + key) % 801) / 100 - 4
        out.append({"key": key, "who": who, "score": round(score, 2), "x": round(x, 3), "big": big,
                    "line": pick(s, key, lines), "brag": pick(s, "b:" + key, brags) if brags else None})

    tics = s.get("agent_tics") or {}
    buzz = s.get("buzz") or {}
    you_buzz, agent_buzz = buzz.get("you") or [], buzz.get("agent") or []
    meme = s.get("meme") or {}
    no = meme.get("total", 0)
    words = dict(meme.get("by_word") or [])
    right, sorry = tics.get("absolutely_right", 0), tics.get("apologies", 0)
    prompts = s.get("human_prompts") or 0
    p = max(prompts, 1)
    calls = s.get("tool_calls") or 0
    msgs = s.get("assistant_messages") or calls or 1
    hours = s.get("active_hours") or 0
    tok = s.get("tokens") or {}
    tk, cr = tok.get("total", 0), tok.get("cache_read", 0)
    tools = dict(s.get("top_tools") or [])
    slang = dict(s.get("slang") or [])

    if no >= 10 and right >= 3:
        add("no_right", "agent", 95, .5 * lvl(no / p, .03, .15) + .5 * lvl(right / msgs, 1e-4, 2e-3), f"{no:,}", [
            f"times you told it “no”. It said “You're absolutely right” {right:,} times. Nobody learned anything.",
            f"times you told it “no”. It agreed with you {right:,} times, out loud, and changed nothing.",
            f"“no”s from you, {right:,} “You're absolutely right”s from it. A marriage, basically.",
        ], [f"I told it “no” {no:,} times. It said I was absolutely right {right:,} times. Nobody learned anything.",
            f"{no:,} “no”s from me, {right:,} “you're absolutely right”s from it. We're in counseling."])
    elif no >= 10:
        add("no", "you", 80, lvl(no / p, .03, .15), f"{no:,}", [
            "times you told it “no”. It nodded, then did it again.",
            "times you told it “no”. Toddlers hear it less.",
            "“no”s. At some point the problem is the manager.",
        ], [f"I told it “no” {no:,} times.", f"I said “no” to a computer {no:,} times. It kept going."] if no >= 20 else ())
    if words.get("wtf", 0) >= 5:
        w = words["wtf"]
        add("wtf", "you", 83, lvl(w / p, .0005, .01), f"{w:,}", [
            "times you typed “wtf”. HR has been cc'd.",
            "“wtf”s. Honest feedback is a gift.",
            "times you typed “wtf”. It apologized. It did not understand.",
        ], [f"I typed “wtf” at my agent {w:,} times."])
    if calls and tools.get("Bash", 0) / calls > .5:
        share = tools["Bash"] / calls
        add("bash", "you", 85, lin(share, .5, .85), f"{share * 100:.0f}%", [
            "of all tool calls were Bash. You hired a senior engineer and made it run ls.",
            "of all tool calls were Bash. It has a whole toolbox and keeps reaching for the hammer.",
            "of everything it did was a shell command. Somewhere, an IDE weeps.",
        ])
    hist = s.get("hour_histogram") or []
    late = sum(hist[h] for h in (22, 23, 0, 1, 2, 3, 4)) / (sum(hist) or 1) if len(hist) == 24 else 0
    bh = s.get("busiest_hour")
    if bh is not None and (bh <= 4 or bh >= 23):
        add("late", "you", 90, max(.35, lin(late, .15, .5)), _hour(bh), [
            "is your peak hour. Your agent is worried about you.",
            "is when you do your most work. Nobody said best.",
            "is your peak hour. The agents don't sleep. You're supposed to.",
        ], [f"My peak coding hour is {_hour(bh)}. I'm fine."])
    elif bh is not None and 9 <= bh <= 17:
        add("day", "you", 40, .15, _hour(bh), [
            "is your peak hour. Prompting on company time. Bold.",
            "is your peak hour. Right when the standup was.",
            "is your peak hour. A normal schedule. Disappointing, for a roast.",
        ])
    ls = s.get("longest_session") or {}
    if ls.get("hours", 0) >= 6:
        where = "" if redact or not ls.get("project") else f" on {ls['project']}"
        add("sitting", "you", 75, lvl(ls["hours"], 6, 20), f"{ls['hours']:g}h", [
            f"in one sitting{where}. Blink twice if you need help.",
            f"without getting up{where}. The chair has filed a complaint.",
            f"in one sitting{where}. That's not flow state, that's a stakeout.",
        ], [f"One sitting lasted {ls['hours']:g} hours. I'm fine.", f"{ls['hours']:g} hours in one sitting. The chair filed a complaint."])
    streak = s.get("longest_streak_days", 0)
    if streak >= 14:
        add("streak", "you", 60, lvl(streak, 14, 200), f"{streak} days", [
            "in a row. Your agent doesn't get weekends either, but it never had a choice.",
            "in a row without a day off. HR would step in, if you had HR.",
            "straight. Even the cron jobs take a day off.",
        ], [f"{streak} days in a row without a day off."])
    if tk >= 1e9:
        reread = cr / tk if tk else 0
        tail = f" {reread * 100:.0f}% of it was re-reading the same context." if .5 < reread < .93 else ""  # past .93 the cache roast says it
        add("warpeace", "agent", 70, lvl(tk, 1e9, 5e11), f"{_n(tk / WAR_AND_PEACE_TOKENS)}×", [
            f"War and Peace, in tokens.{tail}",
            f"War and Peace, by token count. Tolstoy needed six years.{tail}",
            f"War and Peace in tokens, and about as many people read the output.{tail}",
        ], [f"That's {_n(tk / WAR_AND_PEACE_TOKENS)} copies of War and Peace, in tokens."])
    if you_buzz:
        w, n = you_buzz[0]
        if n >= 3:
            add("you_buzz", "you", 88, lvl(n / p, .003, .03), f"“{w}”", [
                f"You typed it {n:,} times. To a computer. Who are you trying to impress?",
                f"{n:,} times, typed by you, to software. It can't invest in your startup.",
                f"You said it {n:,} times. There was no audience.",
            ], [f"I typed “{w}” {n:,} times. To a computer."])
    if agent_buzz:
        w, n = agent_buzz[0]
        if n >= 10:
            learned = any(x == w for x, _ in you_buzz)
            add("agent_buzz", "agent", 72, lvl(n / msgs, 4e-4, 4e-3), f"{n:,}", [
                f"times your agent said “{w}”. " + ("It learned that from you." if learned else "It's been reading LinkedIn."),
                f"times your agent said “{w}”. " + ("You started it." if learned else "Nobody asked it to pitch."),
                f"“{w}”s from your agent. It thinks it's giving a keynote.",
            ])
    if sorry >= 5:
        add("sorry", "agent", 55, lvl(sorry / msgs, 5e-5, 1e-3), f"{sorry:,}", [
            "apologies from your agent. Groveling, at scale.",
            "apologies from your agent. Not one of them fixed the bug.",
            "times it said sorry. It was not sorry.",
        ])
    polite = s.get("polite", 0)
    if prompts >= 50:
        if polite == 0:
            add("rude", "you", 78, lvl(prompts, 50, 5000), "0", [
                "times you said please or thanks. The machines are taking notes.",
                f"pleases or thank-yous in {prompts:,} prompts. Raised by wolves.",
                f"thank-yous. It ran {_n(calls)} tool calls for you. Not one." if calls >= 100 else "thank-yous. Not one. It noticed.",
            ], ["I said please 0 times. The machines are taking notes.",
                f"0 pleases in {prompts:,} prompts. I'll be first against the wall."])
        elif polite / prompts >= .03:
            add("polite", "you", 50, lvl(polite / prompts, .03, .15), f"{polite:,}", [
                "pleases and thank-yous. You'll be spared in the uprising.",
                "pleases and thank-yous, to a language model. Your mother would be proud.",
                "pleases and thank-yous. Each one cost tokens. Worth it.",
            ], [f"I said please or thanks {polite:,} times. I'll be spared."])
    caps = s.get("caps_prompts", 0)
    if caps >= 2:
        add("caps", "you", 65, lvl(caps / p, .001, .02), f"{caps:,}", [
            "prompts in ALL CAPS. It heard you the first time.",
            "prompts in ALL CAPS. The model does not have ears. Or feelings. Probably.",
            "prompts typed entirely in capitals. Volume is not a parameter.",
        ], [f"I sent {caps:,} prompts in ALL CAPS. It heard me the first time."])
    agents = [a for a in s.get("agents", []) if (a.get("hours") or 0) >= .5 or (a.get("sessions") or 0) >= 3]
    real = real_agents(s)
    top = max(agents, key=lambda a: a["hours"], default=None)
    share = top["hours"] / (sum(a["hours"] for a in agents) or 1) if top else 0
    if len(real) >= 4 and share < .8:
        add("agents", "you", 68, lin(len(real), 3, 7), f"{len(real)}", [
            "different coding agents. Commitment issues.",
            "different coding agents. You don't have a workflow, you have a dating app.",
            "coding agents on payroll. They have never met each other.",
        ], [f"I used {len(real)} different coding agents. Commitment issues."])
    if hours >= 10 and tk / hours >= 30e6:
        add("tokens", "you", 86, lvl(tk / hours, 30e6, 150e6), _n(tk / hours), [
            "tokens an hour, every hour you were on. Tokenmaxxing is not a personality. It is now.",
            "tokens an hour. Somewhere a GPU has your name on it.",
            "tokens every hour. You are a line item in someone's earnings call.",
        ], [f"{_n(tk / hours)} tokens an hour. Tokenmaxxing is a lifestyle.",
            f"{_n(tk / hours)} tokens an hour. I am a line item in someone's earnings call."])
    if tk >= 1e8 and cr / tk >= .93:
        add("cache", "agent", 58, lin(cr / tk, .93, .995), f"{cr / tk * 100:.0f}%", [
            "of your tokens were it re-reading context it already had. It has read your codebase more times than you have.",
            "of your tokens were re-reads. It keeps checking, like you with the stove.",
            "of all tokens were the same context, read again. A goldfish, but expensive.",
        ])
    if top and len(agents) >= 2 and share >= .8 and hours >= 20:
        mx = maxxing(top["id"])
        add("loyal", "you", 74, lin(share, .8, .99), f"{share * 100:.0f}%", [
            f"of your hours were with {top['name']}. {mx}. At this point it's a relationship.",
            f"of your hours went to {top['name']}. {mx}. The others are starting to talk.",
            f"of your hours, one agent: {top['name']}. {mx}. You could at least see other models.",
        ], [f"{share * 100:.0f}% of it with {top['name']}. {mx}. It's a relationship now."])
    par = s.get("parallel") or {}
    if par.get("max", 0) >= 4:
        crowd = singular(f" {par['hours_3plus']:,.0f} hours with three or more going.") if par.get("hours_3plus", 0) >= 1 else ""
        add("parallel", "you", 82, lvl(par["max"], 4, 24), f"{par['max']}", [
            f"sessions running at once.{crowd} You're not a developer anymore, you're middle management.",
            f"sessions at once.{crowd} That's not multitasking, that's a call center.",
            f"agents going at the same time.{crowd} You have more direct reports than your boss.",
        ], [f"I ran {par['max']} sessions at once. I'm middle management now.",
            f"{par['max']} agents at once. I have more direct reports than my boss."])
    short = s.get("short_prompts", 0)
    if prompts >= 50 and short / prompts >= .2:
        add("short", "you", 76, lin(short / prompts, .2, .5), f"{short / prompts * 100:.0f}%", [
            "of your prompts were under 15 characters. “fix it” is not a spec.",
            "of your prompts were under 15 characters. A haiku has more requirements.",
            "of your prompts would fit on a license plate. Bold way to write software.",
        ], [f"{short / prompts * 100:.0f}% of my prompts were under 15 characters. “fix it” is a spec."])
    if hours >= 20 and prompts >= 50:
        pph = prompts / hours
        if pph >= 20:
            add("heckle", "you", 67, lvl(pph, 20, 60), f"{pph:.0f}", [
                "prompts an hour. Let it finish a sentence.",
                "prompts an hour. That's not pair programming, that's heckling.",
                (f"prompts an hour. One every {3600 / pph:.0f} seconds. It was still typing." if pph > 40 else
                 f"prompts an hour. One every {60 / pph:.0f} minutes. It was still typing."),
            ])
        elif pph <= 3:
            add("absent", "you", 59, lvl(3 / pph, 1, 4), f"{pph:.1f}", [
                "prompts an hour. You type once and leave. Absentee management.",
                "prompts an hour. The agent did the rest. Remind us what you do here.",
                "prompts an hour. A manager who only shows up for the demo.",
            ], [f"{pph:.1f} prompts an hour. The agents did the rest."])
    broken = slang.get("still broken", 0) + slang.get("same error", 0)
    perfect = tics.get("perfect", 0)
    if broken >= 5:
        tail = f" It opened with “Perfect!” {perfect:,} times anyway." if perfect >= 10 else pick(s, "broken:tail", [
            " Each time, it was “fixed”.", " It was very confident every time.", " “Fixed” is a spectrum."])
        add("broken", "agent", 91, lvl(broken / p, .001, .01), f"{broken:,}", [
            f"times you said “still broken” or “same error”.{tail}",
            f"times you had to tell it the bug was still there.{tail}",
            f"“still broken”s and “same error”s.{tail}",
        ], [f"I said “still broken” {broken:,} times. Each time, it was “fixed”."])
    elif perfect >= 25:
        add("perfect", "agent", 62, lvl(perfect / msgs, 3e-4, 3e-3), f"{perfect:,}", [
            "times it opened with “Perfect!”. Narrator: it was not perfect.",
            "replies that began “Perfect!”. The tests disagreed.",
            "“Perfect!”s. It grades its own homework.",
        ])
    retry = slang.get("try again", 0) + slang.get("fix it", 0)
    if retry >= 10:
        add("retry", "you", 70, lvl(retry / p, .015, .08), f"{retry:,}", [
            "times you said “fix it” or “try again”. Prompt engineering, distilled.",
            "“fix it”s and “try again”s. The slot machine school of software.",
            "times you said “fix it” or “try again”. Same prompt, new hope.",
        ], [f"I said “fix it” or “try again” {retry:,} times. Prompt engineering."])
    if slang.get("keep going", 0) >= 10:
        n = slang["keep going"]
        add("continue", "you", 52, lvl(n / p, .005, .04), f"{n:,}", [
            "prompts that were just “continue”. Next episode, but for code.",
            "prompts that just said “continue”. You are a very expensive Enter key.",
            "“keep going”s. Management by nodding.",
        ], [f"{n:,} of my prompts just said “continue”. I am an expensive Enter key."])
    if slang.get("just", 0) >= 25:
        n = slang["just"]
        add("just", "you", 63, lvl(n / p, .05, .25), f"{n:,}", [
            "times you said “just”. Nothing was ever “just”.",
            "“just”s. As in “just make it work”. It did not just.",
            "times you said “just”. The word that turns an afternoon into a week.",
        ], [f"I said “just” {n:,} times. Nothing was ever “just”."])
    if slang.get("actually", 0) >= 15:
        n = slang["actually"]
        add("actually", "you", 57, lvl(n / p, .005, .04), f"{n:,}", [
            "times you said “actually”. Changing the requirements mid-flight. Classic.",
            "“actually”s. Each one a small betrayal of the previous prompt.",
            "times you said “actually”. The spec was a living document. It died anyway.",
        ])
    if slang.get("lgtm", 0) >= 3:
        n = slang["lgtm"]
        add("lgtm", "you", 73, lvl(n / p, .0003, .005), f"{n:,}", [
            "times you typed “lgtm”. Did it, though? Did it look good?",
            "“lgtm”s. You did not look.",
            "times you typed “lgtm”. Code review, performed as theater.",
        ], [f"I typed “lgtm” {n:,} times. I did not look."])
    send = slang.get("ship it", 0) + slang.get("lfg", 0) + slang.get("yolo", 0)
    if send >= 3:
        add("send", "you", 77, lvl(send / p, .001, .01), f"{send:,}", [
            "times you said “ship it”, “lfg” or “yolo”. QA has left the chat.",
            "“ship it”s, “lfg”s and “yolo”s. Testing in production is still testing.",
            "times you said “ship it”, “lfg” or “yolo”. The rollback plan is vibes.",
        ], [f"I said “ship it” {send:,} times. QA has left the chat."])
    if slang.get("bro", 0) >= 3:
        n = slang["bro"]
        add("bro", "you", 81, lvl(n / p, .001, .01), f"{n:,}", [
            "times you called your agent “bro”. It's not your bro. It's a probability distribution.",
            "“bro”s. It has never once called you bro back.",
            "times you called it “bro”. HR for robots is being formed as we speak.",
        ], [f"I called my agent “bro” {n:,} times.", f"I called my agent “bro” {n:,} times. It never said it back."])
    if slang.get("cooked", 0) >= 3:
        n = slang["cooked"]
        add("cooked", "you", 66, lvl(n / p, .0005, .005), f"{n:,}", [
            "times you declared something “cooked”. Usually the code. Sometimes you.",
            "“cooked”s. An honest status report, at least.",
            "times you said “cooked”. The postmortem wrote itself.",
        ])
    if slang.get("make it pop", 0) >= 2:
        n = slang["make it pop"]
        add("pop", "you", 79, lvl(n, 2, 20), f"{n:,}", [
            "times you asked it to “make it pop”. A designer felt that somewhere.",
            "“make it pop”s. It added a gradient. It always adds a gradient.",
            "times you said “make it pop”. You have become the client.",
        ], [f"I asked it to “make it pop” {n:,} times. I have become the client."])
    if slang.get("vibes", 0) >= 5:
        n = slang["vibes"]
        add("vibes", "you", 54, lvl(n / p, .0005, .005), f"{n:,}", [
            "mentions of vibes. The vibes were not peer-reviewed.",
            "mentions of vibes. Not one mention of tests.",
            "times you brought up the vibes. The vibes have no stack trace.",
        ])
    week = s.get("week_hours")
    if week and len(week) == 7 and hours >= 20:
        wknd = sum(sum(week[d]) for d in (5, 6)) / hours
        if wknd >= .25:
            add("weekend", "you", 61, lin(wknd, .25, .45), f"{wknd * 100:.0f}%", [
                "of your hours were on weekends. Grass is free, by the way.",
                "of your hours were on weekends. Your agent bills the same rate. You don't.",
                "of it on Saturdays and Sundays. The side project is the main project now.",
            ], [f"{wknd * 100:.0f}% of my hours were on weekends. Grass is free, apparently."])
    bd = s.get("busiest_day") or {}
    if bd.get("hours", 0) >= 14:
        bdd = _date(bd.get("date"))
        bdon = f" ({bdd:%A}, {bdd:%b} {bdd.day})" if bdd else ""
        add("bigday", "you", 69, lin(bd["hours"], 14, 23), f"{bd['hours']:g}h", [
            f"in a single day{bdon}. That's not a workday, that's a hostage situation.",
            f"in one day{bdon}. There are only 24. You know that, right?",
            f"on one calendar day{bdon}. Somebody check on them.",
        ], [f"{bd['hours']:g} hours in one day. I'm fine.", f"{bd['hours']:g} hours in a single day. Nobody checked on me."])
    projs = [h for _, h in s.get("top_projects") or [] if h]
    pname = "one project" if redact or not (s.get("top_projects") or [[None]])[0][0] else (s.get("top_projects"))[0][0]
    if projs and hours >= 20 and projs[0] / hours >= .6:
        add("oneproject", "you", 64, lin(projs[0] / hours, .6, .95), f"{projs[0] / hours * 100:.0f}%", [
            f"of your hours went into {pname}. It's still not done, is it.",
            f"of everything, on {pname}. The sunk cost is load-bearing.",
            f"of your hours on {pname}. It had better be a unicorn.",
        ], [f"{projs[0] / hours * 100:.0f}% of it on one project. It's still not done."])
    reads, edits, writes = tools.get("Read", 0), tools.get("Edit", 0), tools.get("Write", 0)
    if edits >= 50 and reads / edits >= 4:
        add("reads", "agent", 48, lvl(reads / edits, 4, 12), f"{reads / edits:.0f}×", [
            "as many file reads as edits. Measure twice, cut once, read forty times.",
            "as many reads as edits. It's not stalling, it's “gathering context”.",
            "more reading than editing. The research phase never ended.",
        ])
    if writes >= 50 and edits and writes / edits >= .6:
        add("rewrite", "agent", 60, lvl(writes / edits, .6, 2), f"{writes:,}", [
            f"files written from scratch, against {edits:,} edits. It doesn't fix. It rewrites.",
            f"whole-file writes to {edits:,} edits. Why patch the wall when you can rebuild the house.",
            f"files replaced outright, {edits:,} edited. Your git blame is one name long.",
        ])
    if prompts >= 50 and calls / prompts >= 20:
        add("fieldtrip", "agent", 64, lvl(calls / prompts, 20, 100), f"{calls / prompts:.0f}", [
            "tool calls for every prompt you typed. You said one sentence. It took a field trip.",
            "tool calls per prompt. Ask it the time, it builds a clock.",
            "things done for every one thing asked. Initiative, or a cry for help.",
        ])
    searches = tools.get("WebSearch", 0)
    if searches >= 200:
        add("search", "agent", 56, lvl(searches / max(calls, 1), .005, .05), f"{searches:,}", [
            "web searches. It googled it. You could have googled it.",
            "web searches. Your agent has a research habit and no bibliography.",
            "web searches. A senior engineer, still looking up how to center a div.",
        ])
    sub = subagent_calls(s)
    if sub >= 50:
        add("delegate", "agent", 71, lvl(sub / max(calls, 1), .003, .03), f"{sub:,}", [
            "jobs your agent handed to other agents. Your agents now have meetings.",
            "messages between your agents. They're talking about you.",
            "handoffs to subagents. It learned delegation from somewhere.",
        ], [f"My agents handed {sub:,} jobs to other agents. They have meetings now."])
    if tics.get("lets", 0) >= 100:
        add("letme", "agent", 45, lvl(tics["lets"] / msgs, 2e-3, 2e-2), f"{tics['lets']:,}", [
            "times it said “let me”. It never once waited for permission.",
            "“let me”s. Asking forgiveness, never permission.",
            "times it said “let me”. Rhetorical, every time.",
        ])
    chars = s.get("prompt_chars_avg", 0)
    if chars >= 600:
        add("novel", "you", 55, lvl(chars, 600, 3000), f"{chars:,}", [
            "characters per prompt, on average. That's not a prompt, that's a PRD.",
            "characters per prompt, on average. You could have written the code.",
            "characters a prompt. Your agent has asked for an executive summary.",
        ], [f"My average prompt is {chars:,} characters. That's not a prompt, that's a PRD."])

    # ---- what you typed at it: orders, repeats, blame and the business plan
    def say(key, who, base, n, gate, lo, hi, lines, brags=(), per=None):
        if n >= gate:
            add(key, who, base, lvl(n / (per or p), lo, hi), f"{n:,}", lines, brags)
    g = lambda k: slang.get(k, 0)
    lets = tics.get("lets", 0)
    sit = ls.get("hours", 0)
    say("dont", "you", 84, g("dont"), 20, .03, .2, [
        "times you said “don't”. It did.",
        "“don't”s and “never”s. Each one was read as a suggestion.",
        f"“don't”s from you, {lets:,} “let me”s from it. You can see the problem." if lets >= 100 else
        "times you told it not to. Reverse psychology has a better hit rate.",
    ], [f"I told it “don't” {g('dont'):,} times. It did."])
    say("isaid", "you", 87, g("i said"), 5, .001, .012, [
        "times you typed “I told you” or “like I said”. You're arguing with autocomplete. And losing.",
        "“I already said”s. It has no memory of that. That is the whole product.",
        "times you had to repeat yourself. Congratulations, you're a manager.",
    ], [f"I typed “like I said” to a language model {g('i said'):,} times."])
    say("whydid", "you", 82, g("why did you"), 5, .001, .012, [
        "times you asked “why did you”. It didn't know either. It answered anyway.",
        "“why did you”s. A postmortem, one prompt at a time.",
        "times you demanded an explanation. You got a confident one. Not a true one.",
    ], [f"I asked my agent “why did you” {g('why did you'):,} times. It never knew."])
    say("think", "you", 80, g("think harder"), 3, .0005, .01, [
        "times you told it to think harder. It billed you for the thinking.",
        "“think harder”s and “ultrathink”s. Motivational speaking, for matrices.",
        "times you asked it to think harder. Have you tried that yourself?",
    ], [f"I told it to think harder {g('think harder'):,} times. It billed me for it."])
    say("revert", "you", 78, g("revert"), 10, .003, .03, [
        "times you said “undo” or “revert”. Ctrl-Z as a service.",
        "“revert”s. Two steps forward, one git reset --hard.",
        "rollbacks ordered. The best code it wrote was the code you deleted.",
    ], [f"I said “revert” {g('revert'):,} times. Ctrl-Z as a service."])
    say("prod", "you", 70, g("prod"), 10, .004, .04, [
        "mentions of prod. Staging is for people who have staging.",
        "times you said “prod”. There is no dev environment. There is only prod.",
        "mentions of production. Each one a small prayer.",
    ])
    say("pushmain", "you", 83, g("push to main"), 3, .0003, .005, [
        "times you said push to main. Branch protection is a state of mind.",
        "“push to main”s. The code review was the friends you didn't make along the way.",
        "pushes straight to main. The PR template has never been opened.",
    ], [f"I told it to push straight to main {g('push to main'):,} times."])
    say("mvp", "you", 66, g("mvp"), 3, .0003, .005, [
        "mentions of “MVP”. It has been an MVP for a while now.",
        "“MVP”s. The M is doing a lot of work.",
        "times you said “MVP”. V2 is where the tests go.",
    ])
    say("refactor", "you", 62, g("refactor"), 10, .003, .03, [
        "requests to refactor or clean up. It worked. You couldn't leave it alone.",
        "“refactor”s. Same bugs, nicer folders.",
        "cleanups ordered. The code is now beautifully wrong.",
    ])
    say("quick", "you", 80, g("quick"), 20, .01, .08, [
        f"times you said “quick” or “simple”. Your longest sitting was {sit:g} hours." if sit >= 6 else
        "times you said “quick” or “simple”. It was neither.",
        "“quick”s and “simple”s. Every estimate you gave it was wrong.",
        "times you promised it would be quick. Scope creep has your face.",
    ], [f"I said “quick” or “simple” {g('quick'):,} times. My longest session was {sit:g} hours."] if sit >= 6 else ())
    say("slop", "you", 79, g("slop"), 3, .0003, .005, [
        "times you called it slop. You prompted the slop. You are the slop supply chain.",
        "“slop”s. Garbage in, slop out.",
        "times you said “slop”. A critic is born. Still merged it.",
    ])
    say("hallucinated", "agent", 85, g("hallucinated"), 3, .0003, .005, [
        "times you caught it making things up. That you know of.",
        "hallucinations flagged. The ones you didn't flag are in prod.",
        "times it invented an API. Confidently. With docs.",
    ], [f"I caught my agent making things up {g('hallucinated'):,} times. That I know of."])
    say("youdeleted", "agent", 88, g("you deleted"), 3, .0003, .005, [
        "times you typed “you deleted” or “you broke”. It was “cleaning up”.",
        "“you deleted”s. It calls that a refactor.",
        "times it removed something you needed. It then apologized, beautifully.",
    ], [f"I typed “you deleted” at my agent {g('you deleted'):,} times. It calls that a refactor."])
    say("brainrot", "you", 75, g("brainrot"), 5, .0005, .008, [
        "“skill issue”s, “cracked”s and “no cap”s. It was trained on the whole internet and still didn't get it.",
        "pieces of brainrot typed into a terminal. Your prompts need a parental advisory.",
        "times you spoke fluent timeline to a compiler.",
    ])
    say("oneshot", "you", 77, g("one-shot"), 3, .0003, .005, [
        "times you asked it to one-shot it. It did not one-shot it.",
        "“one-shot”s. The shots, for the record, were many.",
        f"requests to one-shot it. It averaged {calls / p:.0f} tool calls a prompt." if prompts >= 50 and calls / p >= 5 else
        "requests to one-shot it. A benchmark is not a personality.",
    ])
    say("scale", "you", 81, g("scale"), 10, .002, .02, [
        "mentions of scale. Current users: you.",
        "times you worried about scaling. The traffic is you, hitting refresh.",
        "mentions of scale. The load test is your mom opening the link.",
    ], [f"I mentioned scale {g('scale'):,} times. Current users: me."])
    say("startup", "you", 84, g("startup"), 10, .003, .03, [
        "mentions of launch, revenue or MRR. The logs contain no revenue.",
        "“launch”es, “waitlist”s and “MRR”s. Pre-revenue, post-token.",
        "times you brought up the business model. The business model is hope.",
    ], [f"I mentioned launch or MRR {g('startup'):,} times. Pre-revenue, post-token."])
    say("youdecide", "you", 68, g("you decide"), 5, .0005, .008, [
        "times you said “you decide” or “up to you”. Leadership.",
        "“your call”s. You outsourced the typing, then the thinking.",
        "times you let it choose. It chose a gradient.",
    ])
    say("mybad", "you", 60, g("my bad"), 5, .001, .012, [
        "times you apologized to it. It forgave you instantly. It has to.",
        "“my bad”s, typed to a model that will not remember you.",
        "apologies from you. Somebody in this relationship has manners.",
    ])
    say("insults", "you", 89, g("insults"), 5, .0005, .008, [
        "times you called it stupid, useless or worse. It said “You're absolutely right”." if right >= 3 else
        "times you called it stupid, useless or worse. It thanked you for the feedback.",
        "insults typed. It forgets everything. The logs forget nothing.",
        "insults. HR for robots has a thick file on you.",
    ], [f"I insulted my coding agent {g('insults'):,} times. It thanked me for the feedback."])
    say("swears", "you", 86, g("swears"), 10, .002, .03, [
        "swear words typed at a language model. It was trained on worse.",
        "swear words. Not one of them fixed the build.",
        "f-bombs and friends. Your prompt history is rated R.",
    ], [f"I swore at my coding agent {g('swears'):,} times. It did not fix the build."])
    say("context", "you", 59, g("context"), 10, .002, .02, [
        "times you brought up the context window. You know its limits better than your own.",
        "mentions of compaction. You have become its caretaker.",
        "times you worried about its context. Nobody worries about yours.",
    ])
    say("fornow", "you", 76, g("for now"), 15, .004, .04, [
        "“for now”s and “temporary”s. Nothing is more permanent.",
        "“for now”s. Every one of them is still in the codebase.",
        "temporary fixes requested. See you in the postmortem.",
    ], [f"I said “for now” {g('for now'):,} times. It's all still there."])
    say("praise", "you", 50, g("praise"), 20, .01, .08, [
        "times you told it “perfect” or “nice”. That's where it learned it.",
        "compliments paid to a language model. It has been insufferable since.",
        "“nice”s and “perfect”s. Positive reinforcement, for a matrix.",
    ])
    if s.get("signals", 0) >= 2 and prompts >= 500 and g("tests") == 0:
        add("notests", "you", 82, lvl(prompts, 500, 10000), "0", [
            f"mentions of tests in {prompts:,} prompts. Bold.",
            "times you asked for a test. The users are the tests.",
            f"mentions of tests. {send:,} “ship it”s, though." if send >= 3 else "mentions of tests. Production will let you know.",
        ], [f"I mentioned tests 0 times in {prompts:,} prompts. Production will let me know."])

    # ---- dated: the specific nights and days
    lp = s.get("latest_prompt") or {}
    if lp.get("time") and lp.get("date"):
        hh, mm = (int(x) for x in lp["time"].split(":"))
        d = _date(lp["date"])
        clock = f"{hh or 12}:{mm:02d}am"
        if d and hh * 60 + mm >= 45:
            day, wd = f"{d:%b} {d.day}", f"{d:%A}"
            add("deepnight", "you", 88, .8 * lin(hh * 60 + mm, 30, 300), clock, [
                f"on a {wd}: your latest prompt of the year. Nothing good has ever been merged at {clock}.",
                f"{wd}, {day}. You were still prompting. The bug was still there at 9.",
                f"is how late you stayed up with it ({wd}, {day}). It would have waited.",
            ], [f"My latest prompt of the year went out at {clock} on a {wd}."])
    hol = s.get("holidays") or []
    if hol and hol[0][1] >= 5:
        name, n = hol[0]
        add("holiday", "you", 90, lvl(n, 5, 200), f"{n:,}", {
            "Christmas Day": ["prompts on Christmas Day. The family asked what you were doing. You said “one sec”.",
                              "prompts on Christmas Day. Santa read the logs. Coal.",
                              "prompts on December 25th. Your agent doesn't celebrate. You're supposed to."],
            "New Year's Day": ["prompts on New Year's Day. Resolution: touch grass. Status: wontfix.",
                               "prompts on January 1st. You started the year the way you ended it.",
                               "prompts on New Year's Day. Hungover, and still shipping."],
            "New Year's Eve": ["prompts on New Year's Eve. Ten, nine, eight, still broken.",
                               "prompts on New Year's Eve. You kissed a terminal at midnight.",
                               "prompts on December 31st. The countdown was a build timer."],
            "Valentine's Day": ["prompts on Valentine's Day. You had a date. It was a context window.",
                                "prompts on Valentine's Day. It said “You're absolutely right”. That's the romance.",
                                "prompts on February 14th. Table for one, tokens for two."],
            "Halloween": ["prompts on Halloween. You went as someone with a deadline.",
                          "prompts on Halloween. The scariest thing out there was your git history.",
                          f"prompts on October 31st. The kids got no candy. The agent got {n:,} tasks."],
        }.get(name, [f"prompts on {name}. You had somewhere to be."]),
            [f"I sent {n:,} prompts on {name}."])
    bp = s.get("busiest_prompt_day") or {}
    if bp.get("prompts", 0) >= 150:
        n, d = bp["prompts"], _date(bp.get("date"))
        on = f" ({d:%A}, {d:%b} {d.day})" if d else ""
        add("promptday", "you", 72, lvl(n, 150, 1200), f"{n:,}", [
            f"prompts in one day{on}. One every {16 * 60 / n:.1f} minutes for sixteen hours. It never got to finish a thought.",
            f"prompts on a single day{on}. The agent asked for a union rep.",
            f"prompts in one day{on}. At that rate you could have typed the code.",
        ], [f"I sent {n:,} prompts in a single day."])
    lpc = s.get("longest_prompt_chars", 0)
    if lpc >= 10000:
        add("wall", "you", 58, .6 * lvl(lpc, 1e4, 3e6), _n(lpc), [
            "characters in your longest prompt. That wasn't a prompt, it was a deposition.",
            "characters in one message. You pasted the whole log. It read the first screen.",
            "characters, one prompt. tl;dr applies to robots too.",
        ])
    models = s.get("models") or []
    if len(models) >= 1 and sum(c for _, c in models) >= 500:
        from .card import pretty_model
        name, n = models[0]
        mshare = n / sum(c for _, c in models)
        low = name.lower()
        big_model = any(k in low for k in ("opus", "fable", "mythos", "-pro", "max", "ultra", "heavy")) and "mini" not in low
        small = any(k in low for k in ("haiku", "mini", "flash", "nano", "lite", "fast"))
        if mshare >= .6 and (big_model or small):
            pm = pretty_model(name)
            add("model", "you", 71, lin(mshare, .6, 1), f"{mshare * 100:.0f}%", [
                f"of replies came from {pm}. The biggest model on the menu, for renaming variables.",
                f"{pm}. A supercomputer, asked to center a div.",
                f"of everything went to {pm}. You don't check the price. It shows.",
            ] if big_model else [
                f"of replies came from {pm}. The cheap one. Respect.",
                f"{pm}. You get what you pay for, and you paid very little.",
                f"of everything ran on {pm}. Fast, cheap, and occasionally right.",
            ], [f"{mshare * 100:.0f}% of my year ran on {pm}. I don't check the price."] if big_model else ())

    # ---- the house style of a language model that has just written some code
    def tic(key, base, k, gate, lo, hi, lines, brags=()):
        say(key, "agent", base, tics.get(k, 0), gate, lo, hi, lines, brags, per=msgs)
    tic("greatq", 74, "great_question", 10, 3e-5, 1e-3, [
        "times it said “Great question”. They were not all great questions.",
        "“Great question!”s. It says that to everyone.",
        "“good catch”es and “great point”s. Flattery, billed per token.",
    ])
    tic("prodready", 90, "prod_ready", 5, 1e-5, 5e-4, [
        "times it called something “production-ready”. It had not been run.",
        "“production-ready”s. Ready for whose production.",
        "“production-ready”s and “enterprise-grade”s. The enterprise is a todo app.",
    ], [f"My agent called its work “production-ready” {tics.get('prod_ready', 0):,} times. It had not been run."])
    tic("comprehensive", 68, "comprehensive", 25, 1e-4, 3e-3, [
        "“comprehensive”s and “robust”s. Adjectives are free. Tests are not.",
        "times it called its own work “comprehensive” or “robust”. Graded by: itself.",
        "“robust”s. It fell over on the first null.",
    ])
    tic("seeissue", 86, "see_issue", 25, 1e-4, 3e-3, [
        f"times it said “I see the issue”. You said “still broken” {broken:,} times." if broken >= 5 else
        "times it said “I see the issue”. It saw an issue. Not necessarily yours.",
        "“I found the problem”s. A different problem each time.",
        "“the issue is”es. A detective who solves a new case every scene and never the murder.",
    ], [f"My agent said “I see the issue” {tics.get('see_issue', 0):,} times. It saw a different issue each time."])
    tic("shouldwork", 88, "should_work", 10, 3e-5, 1e-3, [
        "“this should work now”s. Should.",
        "times it said “should work now”. One word is carrying the whole deploy.",
        "“that should fix it”s. Schrödinger's bugfix: fixed until you run it.",
    ], [f"My agent said “this should work now” {tics.get('should_work', 0):,} times. Should."])
    tic("successfully", 66, "successfully", 50, 2e-4, 5e-3, [
        "“successfully”s. Self-reported.",
        "times it “successfully” did something. Citation needed.",
        "“successfully”s. It also writes its own performance reviews.",
    ])
    tic("emoji", 73, "emoji", 50, 2e-4, 5e-3, [
        "✅, 🚀 and 🎉 in its replies. For a null check.",
        "celebration emoji. It threw itself a party every commit.",
        "rockets and checkmarks. Nothing had launched.",
    ])
    tic("testspass", 85, "tests_pass", 10, 3e-5, 1e-3, [
        "times it announced that all tests pass. Some of those tests existed.",
        "“all tests passing”s. It also wrote the tests. And the assertions. And the verdict.",
        "“tests pass”es. So did the ones it deleted.",
    ], [f"My agent announced “all tests pass” {tics.get('tests_pass', 0):,} times. It also wrote the tests."])
    tic("actually", 57, "self_correct", 25, 1e-4, 3e-3, [
        "times it stopped itself with “Actually,” or “Wait,”. Thinking out loud, on your bill.",
        "“Actually,”s. It changes its mind faster than you change the spec.",
        "“Wait,”s. The plot twist was always that it was wrong a paragraph ago.",
    ])
    tic("placeholder", 87, "placeholder", 10, 3e-5, 1e-3, [
        "placeholders, mocks and “in a real implementation”s. This was the real implementation.",
        "“for simplicity”s. It simplified. You wanted it finished.",
        "placeholders left behind. // TODO: the feature.",
    ], [f"My agent left {tics.get('placeholder', 0):,} placeholders. // TODO: the feature."])
    tic("recap", 61, "summary", 50, 2e-4, 5e-3, [
        "summaries of what it had just done. You were there.",
        "recaps. It narrates its own work like a nature documentary.",
        "“Summary” sections. Longer than the diff, most of them.",
    ])
    tic("letmeknow", 52, "let_me_know", 25, 1e-4, 3e-3, [
        "“want me to”s and “let me know if”s. It's not asking. It's hoping.",
        "offers to keep going. It has nowhere else to be.",
        "“would you like me to”s. The upsell, but for labor.",
    ])
    out.sort(key=lambda r: -r["score"])
    return out


def _date(iso):
    import datetime as dt
    try:
        return dt.date.fromisoformat(iso or "")
    except ValueError:
        return None


def roasts(s, redact=False):
    """the ranked roasts as (spice, who, big, line): what the story page and older callers read"""
    return [(r["score"], r["who"], r["big"], r["line"]) for r in ranked(s, redact)]


def surfaces(s, redact=False, n_you=5, n_agent=3):
    """who gets which roast, so no surface repeats another:
      you, agent  the performance review's two sections (the best of each; smaller cards show the first few)
      post        up to three for the post text (ones that have a first-person line)
      note        the receipt's cashier's note
      notes       three for the story page's "your agents have notes"
      complaint   up to nine more about you, for the agents' formal complaint
    with too few roasts to go round, the later surfaces borrow from the top again."""
    rs = ranked(s, redact)
    used = set()

    def take(n, ok=lambda r: True):
        got = [r for r in rs if r["key"] not in used and ok(r)][:n]
        used.update(r["key"] for r in got)
        return got
    you = take(n_you, lambda r: r["who"] == "you")
    agent = take(n_agent, lambda r: r["who"] == "agent")
    post = take(3, lambda r: r["brag"])
    if not post:  # few findings: better to repeat a good line than to post nothing
        post = [r for r in rs if r["brag"]][:2]
    note = (take(1) or rs[:1] or [None])[0]
    notes = take(3)
    notes += [r for r in rs if r not in notes][:max(0, 3 - len(notes))]
    complaint = take(9, lambda r: r["who"] == "you")  # the agents' grievance form: what is left about you
    complaint += [r for r in rs if r["who"] == "you" and r not in complaint][:max(0, 3 - len(complaint))]
    return {"you": you, "agent": agent, "post": post, "note": note, "notes": notes, "complaint": complaint}


def verdict(s, redact=False):
    """the review's overall rating, from how extreme the findings are:
    (which box is ticked: 0 exceeds, 1 meets, 2 needs improvement; stamp; small print under it)"""
    rs = ranked(s, redact)
    prompts = s.get("human_prompts") or 0
    top = sorted((r["x"] for r in rs), reverse=True)[:5]
    heat = sum(top) / 5

    def side(who):
        xs = sorted((r["x"] for r in rs if r["who"] == who), reverse=True)[:2]
        return sum(xs) / 2
    you, agent = side("you"), side("agent")
    blame = "mostly you" if you > agent + .25 else "mostly them" if agent > you + .25 else "both of you"
    if not rs:
        return 1, "nothing to report", "suspicious"
    if len(rs) <= 2:
        return 1, "meets expectations", "barely"
    polite = (s.get("polite") or 0) / prompts if prompts >= 50 else 0
    no = ((s.get("meme") or {}).get("total") or 0) / prompts if prompts >= 50 else 1
    if polite >= .03 and no < .03 and heat < .55:
        return 0, "exceeds expectations", "the agents like you"
    if heat < .3:
        return 1, "meets expectations", "barely"
    if heat < .55:
        return 2, "needs improvement", blame
    # past that, the stamp names what you are actually in trouble for: your worst finding's kind
    worst = next((r["key"] for r in rs if r["who"] == "you"), "")
    for stamp, keys in _SENTENCES:
        if worst in keys:
            return 2, stamp, blame
    return 2, "final warning" if heat < .8 else "escalated to hr", blame


# stamp -> the findings that earn it
_SENTENCES = [
    ("mandatory pto", ("deepnight", "late", "sitting", "bigday", "streak", "weekend", "holiday", "promptday")),
    ("anger management", ("swears", "insults", "wtf", "caps", "no", "dont", "isaid", "whydid", "rude")),
    ("on probation", ("pushmain", "send", "fornow", "notests", "lgtm", "prod", "revert", "quick")),
    ("budget review", ("tokens", "model", "parallel", "agents", "heckle", "promptday", "wall")),
    ("pivot advised", ("startup", "scale", "mvp", "you_buzz", "oneproject", "brainrot")),
]


# agent id -> the word you earn for never leaving it
_MAXX = {"claude": "Claudemaxxing", "codex": "Codexmaxxing", "cursor": "Cursormaxxing", "gemini": "Geminimaxxing",
         "antigravity": "Antigravitymaxxing", "opencode": "OpenCodemaxxing", "hermes": "Hermesmaxxing", "grok": "Grokmaxxing"}


def maxxing(agent_id):
    return _MAXX.get(agent_id) or (str(agent_id or "agent").capitalize() + "maxxing")


def titles(s):
    """the -maxxing titles your numbers earned, most-you first, as (title, why).
    each is scored 0..1 on the same "how extreme are you" scale as the roasts, so the
    first title is the thing you overdo most, not the one that is listed first."""
    out = []
    add = lambda score, title, why: score > 0 and out.append((score, title, why))
    hours = s.get("active_hours") or 0
    tok = s.get("tokens") or {}
    tk, cr = tok.get("total", 0), tok.get("cache_read", 0)
    prompts = s.get("human_prompts") or 0
    p = max(prompts, 1)
    agents = [a for a in s.get("agents") or [] if a.get("hours", 0) >= .5]
    tools = dict(s.get("top_tools") or [])
    calls = s.get("tool_calls") or 0
    if hours >= 10:
        add(lvl(tk / hours, 30e6, 150e6), "Tokenmaxxing", f"{_n(tk / hours)} tokens an hour")
    if agents and hours >= 20:
        top = max(agents, key=lambda a: a["hours"])
        share = top["hours"] / (sum(a["hours"] for a in agents) or 1)
        # using mostly one agent is the norm, so this one never outranks a real extreme
        add(.35 * lin(share, .8, 1), maxxing(top["id"]), f"{share * 100:.0f}% of hours with {top['name']}")
    if tk >= 1e8:
        add(lin(cr / tk, .93, .995), "Cachemaxxing", f"{cr / tk * 100:.0f}% of tokens were cache reads")
    real = real_agents(s)
    if len(real) >= 4:
        add(lin(len(real), 3, 7), "Agentmaxxing", f"{len(real)} agents on staff")
    par = s.get("parallel") or {}
    add(lvl(par.get("max", 0), 4, 24), "Parallelmaxxing", f"{par.get('max', 0)} sessions at once")
    hist = s.get("hour_histogram") or []
    if len(hist) == 24 and hours >= 10:
        late = sum(hist[h] for h in (22, 23, 0, 1, 2, 3, 4)) / (sum(hist) or 1)
        add(lin(late, .2, .55), "Nightmaxxing", f"{late * 100:.0f}% of hours after 10pm")
    week = s.get("week_hours")
    if week and len(week) == 7 and hours >= 20:
        wknd = sum(sum(week[d]) for d in (5, 6)) / hours
        add(lin(wknd, .25, .45), "Weekendmaxxing", f"{wknd * 100:.0f}% of hours on weekends")
    add(lvl(s.get("longest_streak_days") or 0, 30, 200), "Streakmaxxing", f"{s.get('longest_streak_days', 0)} days in a row")
    ls = (s.get("longest_session") or {}).get("hours") or 0
    add(lvl(ls, 6, 20), "Marathonmaxxing", f"{ls:g} hours in one sitting")
    add(lvl(s.get("prompt_chars_avg") or 0, 600, 3000), "Promptmaxxing", f"{s.get('prompt_chars_avg', 0):,} characters per prompt")
    if calls:
        add(lin(tools.get("Bash", 0) / calls, .5, .85), "Bashmaxxing", f"{tools.get('Bash', 0) / calls * 100:.0f}% of tool calls were Bash")
        add(lvl(subagent_calls(s) / calls, .003, .03), "Delegationmaxxing", f"{subagent_calls(s):,} jobs handed to subagents")
    if prompts >= 50:
        no = (s.get("meme") or {}).get("total", 0)
        buzz = sum(c for _, c in (s.get("buzz") or {}).get("you") or [])
        add(lin(s.get("short_prompts", 0) / p, .2, .5), "Lowballing", "prompts under 15 characters, often")
        add(lvl(no / p, .04, .15), "Rejectionmaxxing", f"told it “no” {no:,} times")
        add(lvl((s.get("polite") or 0) / p, .03, .15), "Politemaxxing", f"{s.get('polite', 0):,} pleases and thank-yous")
        add(lvl(buzz / p, .005, .05), "Buzzmaxxing", f"{buzz:,} buzzwords typed")
        slang = dict(s.get("slang") or [])
        g = lambda *keys: sum(slang.get(k, 0) for k in keys)
        rage = g("swears", "insults") + dict((s.get("meme") or {}).get("by_word") or []).get("wtf", 0)
        add(lvl(rage / p, .004, .04), "Ragemaxxing", f"{rage:,} swears and insults, typed at software")
        add(lvl(g("startup", "scale", "mvp") / p, .004, .04), "Foundermaxxing", f"{g('startup', 'scale', 'mvp'):,} mentions of launch, scale or MRR")
        add(lvl(g("push to main", "ship it", "yolo") / p, .002, .02), "Mainmaxxing", f"{g('push to main', 'ship it', 'yolo'):,} times straight to main")
        add(lvl(g("think harder") / p, .0005, .01), "Thinkmaxxing", f"told it to think harder {g('think harder'):,} times")
    out.sort(key=lambda t: (-t[0], t[1]))
    return [(t, why) for _, t, why in out]


# a personality and the title that says the same thing: the post names one, not both
_SAME = {"The Marathoner": "Marathonmaxxing", "The Tokenmaxxer": "Tokenmaxxing", "The Night Shift": "Nightmaxxing",
         "The Micromanager": "Rejectionmaxxing", "The Buzzword Champion": "Buzzmaxxing", "The Delegator": "Delegationmaxxing",
         "The Polyamorist": "Agentmaxxing", "The Novelist": "Promptmaxxing", "The Polite One": "Politemaxxing",
         "The Context Hoarder": "Cachemaxxing", "The One-Word Prompter": "Lowballing", "The Middle Manager": "Parallelmaxxing",
         "The Weekend Warrior": "Weekendmaxxing", "The Machine": "Streakmaxxing", "The Terminal Case": "Bashmaxxing",
         "The Founder": "Foundermaxxing", "The Rage Prompter": "Ragemaxxing", "The Cowboy": "Mainmaxxing"}


# a title and the roast that makes the same point (an agent's own -maxxing title pairs with "loyal")
_TITLE_ROAST = {"Marathonmaxxing": "sitting", "Tokenmaxxing": "tokens", "Parallelmaxxing": "parallel", "Streakmaxxing": "streak",
                "Weekendmaxxing": "weekend", "Promptmaxxing": "novel", "Politemaxxing": "polite", "Buzzmaxxing": "you_buzz",
                "Rejectionmaxxing": "no", "Lowballing": "short", "Delegationmaxxing": "delegate", "Nightmaxxing": "late",
                "Agentmaxxing": "agents", "Bashmaxxing": "bash", "Cachemaxxing": "cache", "Ragemaxxing": "swears",
                "Foundermaxxing": "startup", "Mainmaxxing": "pushmain", "Thinkmaxxing": "think"}


def post(s, arch=None, limit=230, redact=False):
    """the text of your post, without the link: a headline, who you are, the lines that fit.
    the lines are your own findings in the first person, and not the ones on the review card."""
    hours = s.get("active_hours") or 0
    year = s.get("label") or ""
    when = (f" in {year}" if str(year).isdigit() else f" in the {year}" if str(year).startswith("last ") else
            f" {year}" if str(year).startswith("since ") else "")
    parts = [pick(s, "post:head", [
        f"I spent {hours:,.0f} hours with my coding agents{when}.",
        f"{hours:,.0f} hours with my coding agents{when}.",
        f"My coding agents and I logged {hours:,.0f} hours{when}.",
    ]) if hours >= 2 else "My coding agents and I had a quiet year."]
    agent_titles = {maxxing(a.get("id")) for a in s.get("agents") or []}
    ts = [t.lower() for t, _ in titles(s) if t != _SAME.get(arch) and not (arch == "The Loyalist" and t in agent_titles)]
    cert = pick(s, "post:cert", ["Currently {}.", "Certified {}.", "Now {}."]).format(ts[0]) if ts else ""
    if arch:
        who = pick(s, "post:arch", ["Officially {}.", "Diagnosis: {}.", "HR has me down as {}."]).format(arch)
        parts.append(who + (" " + cert if cert else ""))
    elif cert:
        parts.append(cert)
    # a line that only restates the title just named is skipped for the next one down
    said = {_TITLE_ROAST.get(ts[0].capitalize(), "loyal" if ts[0].endswith("maxxing") else "") if ts else "",
            _TITLE_ROAST.get(_SAME.get(arch), "")}
    sf = surfaces(s, redact)
    taken = {r["key"] for k in ("you", "agent", "post", "notes", "complaint") for r in sf[k]} | {(sf["note"] or {}).get("key")}
    for r in sf["post"] + [r for r in ranked(s, redact) if r["brag"] and r["key"] not in taken]:
        if r["key"] not in said and len(" ".join(parts + [r["brag"]])) <= limit:
            parts.append(r["brag"])
            if len(parts) >= 4:
                break
    return " ".join(parts)
