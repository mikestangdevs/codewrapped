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
import math, zlib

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

    if no and right >= 3:
        add("no_right", "agent", 95, .5 * lvl(no / p, .03, .15) + .5 * lvl(right / msgs, 1e-4, 2e-3), f"{no:,}", [
            f"times you told it “no”. It said “You're absolutely right” {right:,} times. Nobody learned anything.",
            f"times you told it “no”. It agreed with you {right:,} times, out loud, and changed nothing.",
            f"“no”s from you, {right:,} “You're absolutely right”s from it. A marriage, basically.",
        ], [f"I told it “no” {no:,} times. It said I was absolutely right {right:,} times. Nobody learned anything.",
            f"{no:,} “no”s from me, {right:,} “you're absolutely right”s from it. We're in counseling."])
    elif no:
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
    if tk >= WAR_AND_PEACE_TOKENS * 10:
        reread = cr / tk if tk else 0
        tail = f" {reread * 100:.0f}% of it was re-reading the same context." if reread > .5 else ""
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
                f"thank-yous. It ran {_n(calls)} tool calls for you. Not one.",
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
    agents = [a for a in s.get("agents", []) if a["hours"] >= .5 or a["sessions"] >= 3]
    if len(agents) >= 4:
        add("agents", "you", 68, lin(len(real_agents(s)), 2, 7), f"{len(agents)}", [
            "different coding agents. Commitment issues.",
            "different coding agents. You don't have a workflow, you have a dating app.",
            "coding agents on payroll. They have never met each other.",
        ], [f"I used {len(agents)} different coding agents. Commitment issues."])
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
    top = max(agents, key=lambda a: a["hours"], default=None)
    share = top["hours"] / (sum(a["hours"] for a in agents) or 1) if top else 0
    if top and len(agents) >= 2 and share >= .8 and hours >= 20:
        mx = maxxing(top["id"])
        add("loyal", "you", 74, lin(share, .8, .99), f"{share * 100:.0f}%", [
            f"of your hours were with {top['name']}. {mx}. At this point it's a relationship.",
            f"of your hours went to {top['name']}. {mx}. The others are starting to talk.",
            f"{top['name']}, {top['name']}, {top['name']}. {mx}. You could at least see other models.",
        ], [f"{share * 100:.0f}% of it with {top['name']}. {mx}. It's a relationship now."])
    par = s.get("parallel") or {}
    if par.get("max", 0) >= 4:
        crowd = f" {par['hours_3plus']:,.0f} hours with three or more going." if par.get("hours_3plus", 0) >= 1 else ""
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
                f"prompts an hour. One every {60 / pph:.0f} minutes. It was still typing.",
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
        add("bigday", "you", 69, lin(bd["hours"], 14, 23), f"{bd['hours']:g}h", [
            "in a single day. That's not a workday, that's a hostage situation.",
            "in one day. There are only 24. You know that, right?",
            "on one calendar day. Somebody check on them.",
        ], [f"{bd['hours']:g} hours in one day. I'm fine.", f"{bd['hours']:g} hours in a single day. Nobody checked on me."])
    projs = [h for _, h in s.get("top_projects") or [] if h]
    if projs and hours >= 20 and projs[0] / hours >= .6:
        add("oneproject", "you", 64, lin(projs[0] / hours, .6, .95), f"{projs[0] / hours * 100:.0f}%", [
            "of your hours went into one project. It's still not done, is it.",
            "of everything, on a single project. The sunk cost is load-bearing.",
            "of your hours on one repo. It had better be a unicorn.",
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
    out.sort(key=lambda r: -r["score"])
    return out


def roasts(s, redact=False):
    """the ranked roasts as (spice, who, big, line): what the story page and older callers read"""
    return [(r["score"], r["who"], r["big"], r["line"]) for r in ranked(s, redact)]


def surfaces(s, redact=False, n_you=3, n_agent=2):
    """who gets which roast, so no surface repeats another:
      you, agent  the performance review's two sections (the best of each)
      post        up to three for the post text (ones that have a first-person line)
      note        the receipt's cashier's note
      notes       three for the story page's "your agents have notes"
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
    notes += [r for r in rs if r not in notes][:3 - len(notes)]
    return {"you": you, "agent": agent, "post": post, "note": note, "notes": notes}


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
    if len(rs) <= 2:
        return 1, "nothing to report", "suspicious"
    polite = (s.get("polite") or 0) / prompts if prompts >= 50 else 0
    no = ((s.get("meme") or {}).get("total") or 0) / prompts if prompts >= 50 else 1
    if polite >= .03 and no < .03 and heat < .55:
        return 0, "exceeds expectations", "the agents like you"
    if heat < .3:
        return 1, "meets expectations", "barely"
    if heat < .55:
        return 2, "needs improvement", blame
    if heat < .8:
        return 2, "final warning", blame
    return 2, "escalated to hr", blame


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
        add(.7 * lin(share, .8, 1), maxxing(top["id"]), f"{share * 100:.0f}% of hours with {top['name']}")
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
    out.sort(key=lambda t: (-t[0], t[1]))
    return [(t, why) for _, t, why in out]


# a personality and the title that says the same thing: the post names one, not both
_SAME = {"The Marathoner": "Marathonmaxxing", "The Tokenmaxxer": "Tokenmaxxing", "The Night Shift": "Nightmaxxing",
         "The Micromanager": "Rejectionmaxxing", "The Buzzword Champion": "Buzzmaxxing", "The Delegator": "Delegationmaxxing",
         "The Polyamorist": "Agentmaxxing", "The Novelist": "Promptmaxxing", "The Polite One": "Politemaxxing",
         "The Context Hoarder": "Cachemaxxing", "The One-Word Prompter": "Lowballing", "The Middle Manager": "Parallelmaxxing",
         "The Weekend Warrior": "Weekendmaxxing", "The Machine": "Streakmaxxing", "The Terminal Case": "Bashmaxxing"}


# a title and the roast that makes the same point (an agent's own -maxxing title pairs with "loyal")
_TITLE_ROAST = {"Marathonmaxxing": "sitting", "Tokenmaxxing": "tokens", "Parallelmaxxing": "parallel", "Streakmaxxing": "streak",
                "Weekendmaxxing": "weekend", "Promptmaxxing": "novel", "Politemaxxing": "polite", "Buzzmaxxing": "you_buzz",
                "Rejectionmaxxing": "no", "Lowballing": "short", "Delegationmaxxing": "delegate", "Nightmaxxing": "late",
                "Agentmaxxing": "agents", "Bashmaxxing": "bash", "Cachemaxxing": "cache"}


def post(s, arch=None, limit=230, redact=False):
    """the text of your post, without the link: a headline, who you are, the lines that fit.
    the lines are your own findings in the first person, and not the ones on the review card."""
    hours = s.get("active_hours") or 0
    year = s.get("label") or ""
    when = f" in {year}" if year and year != "all time" else ""
    parts = [pick(s, "post:head", [
        f"I spent {hours:,.0f} hours with my coding agents{when}.",
        f"{hours:,.0f} hours with my coding agents{when}.",
        f"My coding agents and I logged {hours:,.0f} hours{when}.",
    ]) if hours >= 1 else "My coding agents and I had a quiet year."]
    ts = [t.lower() for t, _ in titles(s) if t != _SAME.get(arch)]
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
    taken = {r["key"] for k in ("you", "agent", "post") for r in sf[k]}
    for r in sf["post"] + [r for r in ranked(s, redact) if r["brag"] and r["key"] not in taken]:
        if r["key"] not in said and len(" ".join(parts + [r["brag"]])) <= limit:
            parts.append(r["brag"])
            if len(parts) >= 4:
                break
    return " ".join(parts)
