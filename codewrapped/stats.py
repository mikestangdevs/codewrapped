"""codewrapped: stats engine (stdlib only).

Reads the local history of every coding agent it finds (see sources.py) and returns one
dict of aggregates. No message text survives the read: only counts (prompts, "no"s,
buzzwords, the agent's verbal tics) and lengths.
Streak + busiest-day logic ported from gabriel-pineda/git-wrapped-api
(src/pages/api/stats.ts, MIT).
"""
import argparse, collections, concurrent.futures, datetime as dt, hashlib, json, os, pickle, re, sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from . import sources

IDLE_CUT_S = 30 * 60
CACHE_VERSION = 5  # bump when a reader changes what it records
MEME_WORDS = ["no", "nope", "stop", "wtf", "wrong", "ugh", "bruh"]
MEME_MAX_CHARS = 280  # longer prompts are mostly pasted logs/specs, not things you typed at it
MEME_RE = re.compile(r"\b(" + "|".join(MEME_WORDS) + r")\b", re.I)
# how you talk to it, counted in short prompts like the "no"s
SLANG = [
    ("lgtm",         r"\blgtm\b"),
    ("ship it",      r"\bship\s+it\b"),
    ("lfg",          r"\blfg\b"),
    ("cooked",       r"\bcooked\b"),
    ("vibes",        r"\bvib(?:e|es|ey|ing)\b"),
    ("make it pop",  r"\bmake\s+it\s+pop\b"),
    ("bro",          r"\bbro\b"),
    ("just",         r"\bjust\b"),
    ("actually",     r"\bactually\b"),
    ("fix it",       r"\bfix\s+(?:it|this|that)\b"),
    ("try again",    r"\b(?:try|do\s+it)\s+again\b"),
    ("still broken", r"\bstill\s+(?:broken|not\s+working|doesn'?t\s+work|failing|wrong|the\s+same)\b"),
    ("same error",   r"\bsame\s+(?:error|issue|problem|bug)\b"),
    ("keep going",   r"^\s*(?:keep\s+going|continue|go\s+on|proceed|go)\W*$"),
    ("yolo",         r"\byolo\b"),
    # how a builder talks to it: orders, repeats, blame, and the business plan
    ("dont",         r"\b(?:don'?t|do\s+not|never)\b"),
    ("i said",       r"\b(?:i\s+(?:already\s+|just\s+)?(?:said|told\s+you|asked)|(?:like|as)\s+i\s+said)\b"),
    ("why did you",  r"\bwhy\s+(?:did|would|are|do)\s+you\b|\bwhy\s+is\s+it\b"),
    ("think harder", r"\bultrathink\b|\bthink\s+(?:harder|hard|deeply|carefully|step\s+by\s+step)\b"),
    ("revert",       r"\b(?:revert|undo|roll\s?back|git\s+reset|put\s+it\s+back)\b"),
    ("prod",         r"\b(?:prod|production)\b"),
    ("push to main", r"\b(?:push|commit|merge)\s+(?:it\s+|this\s+|that\s+)?(?:straight\s+|directly\s+)?(?:to|into)\s+(?:main|master|prod)\b|\bforce[\s-]push\b"),
    ("mvp",          r"\bmvp\b"),
    ("refactor",     r"\brefactor\w*|\bclean\s?(?:it\s+)?up\b|\brewrite\b"),
    ("quick",        r"\b(?:quick|quickly|real\s+quick|simple|simply|easy|trivial|one[\s-]liner)\b"),
    ("slop",         r"\bslop\b"),
    ("hallucinated", r"\bhallucinat\w*|\bmade\s+(?:that|it|this)\s+up\b|\b(?:doesn'?t|does\s+not)\s+exist\b"),
    ("you deleted",  r"\byou\s+(?:just\s+)?(?:deleted|removed|broke|overwrote|nuked|wiped)\b"),
    ("brainrot",     r"\b(?:skill\s+issue|cracked|goated|cursed|unhinged|no\s+cap|lowkey|highkey|ngl|fr\s+fr)\b"),
    ("one-shot",     r"\bone[\s-]?shot\w*"),
    ("scale",        r"\bscal(?:e|es|ed|able|ability|ing)\b"),
    ("startup",      r"\b(?:saas|startup|monetiz\w+|mrr|arr|revenue|paywall|waitlist|landing\s+page|launch\w*|go\s+viral)\b"),
    ("you decide",   r"\b(?:you\s+decide|up\s+to\s+you|your\s+call|whatever\s+you\s+think|dealer'?s\s+choice)\b"),
    ("my bad",       r"\b(?:sorry|my\s+bad|my\s+fault|my\s+mistake|oops)\b"),
    ("insults",      r"\b(?:idiot\w*|stupid|dumb|useless|moron\w*|garbage|pathetic|lazy|incompetent)\b"),
    ("swears",       r"\b(?:fuck\w*|shit\w*|damn\w*|goddamn\w*|ffs|bullshit|crap)\b"),
    ("context",      r"\bcompaction\b|\bauto[\s-]?compact\w*|\bcontext\s+(?:window|limit|length)\b|\bout\s+of\s+context\b"),
    ("for now",      r"\bfor\s+now\b|\btemporar(?:y|ily)\b|\bhack(?:y|ed)?\b|\bquick\s+fix\b"),
    ("praise",       r"\b(?:perfect|nice|great\s+job|good\s+job|amazing|love\s+it|beautiful|well\s+done)\b"),
    ("tests",        r"\btests?\b|\btesting\b|\bpytest\b|\bunit\s+tests?\b"),
]
# stats written by this version carry the phrases above; older JSON lacks them, and a
# roast about a count of zero must not fire just because the count was never taken
SIGNALS = 2
# days you were supposed to be somewhere else (month, day)
HOLIDAYS = {(12, 25): "Christmas Day", (1, 1): "New Year's Day", (12, 31): "New Year's Eve", (2, 14): "Valentine's Day",
            (10, 31): "Halloween"}
SLANG_RE = [(l, re.compile(p, re.I)) for l, p in SLANG]
SHORT_PROMPT_CHARS = 15
POLITE_RE = re.compile(r"\b(please|pls|plz|thanks|thank you|thx|ty)\b", re.I)
# buzzwords, ported from buzzcheck (mikestangdevs/lab, experiments/2026-12-07-buzzcheck).
# case-insensitive, word boundaries; lookarounds drop the honest uses (test harness, docker swarm).
BUZZ = [
    ("software factory", r"\bsoftware[\s-]+factor(?:y|ies)\b"),
    ("agentic",          r"\bagentic\b"),
    ("harness",          r"(?<!test )(?<!testing )\bharness(?:es)?\b(?![\s-]+(?:tests?|testing)\b)"),
    ("autonomous",       r"\bautonomous(?:ly)?\b"),
    ("swarm",            r"(?<!docker )\bswarms?\b"),
    ("orchestrat*",      r"\borchestrat\w*"),
    ("self-improving",   r"\bself[\s-]improving\b"),
    ("self-healing",     r"\bself[\s-]healing\b"),
    ("AI-native",        r"\bai[\s-]native\b"),
    ("AI-first",         r"\bai[\s-]first\b"),
    ("AI-powered",       r"\bai[\s-]powered\b"),
    ("10x",              r"(?<![\w.])10x\b"),
    ("multi-agent",      r"\bmulti[\s-]?agents?\b"),
    ("autopilot",        r"\bauto[\s-]?pilot\b"),
    ("agents that ship", r"\bagents?\s+that\s+ships?\b"),
    ("end-to-end",       r"\bend[\s-]to[\s-]end\b(?![\s-]+(?:tests?|testing|specs?)\b)"),
    ("paradigm",         r"\bparadigm(?:s|[\s-]shift\w*)?\b"),
    ("revolutionary",    r"\brevolution(?:ary|ize|izes|izing|ise|ising)\b"),
    ("game-changer",     r"\bgame[\s-]chang(?:er|ing)\b"),
    ("supercharge",      r"\bsupercharg\w*"),
    ("next-gen",         r"\bnext[\s-]gen(?:eration)?\b"),
    ("seamless",         r"\bseamless(?:ly)?\b"),
    ("cutting-edge",     r"\bcutting[\s-]edge\b"),
    ("autonomy",         r"\bautonomy\b"),
    ("vibe coding",      r"\bvibe[\s-]cod\w*"),
]
BUZZ_RE = [(l, re.compile(p, re.I)) for l, p in BUZZ]
BUZZ_MAX_CHARS = 2000  # skip giant pastes: those are someone else's buzzwords


def buzz_hits(text):
    return tuple(l for l, rx in BUZZ_RE for _ in rx.findall(text))


# the agent's verbal tics, counted in what it wrote back (only the counts are kept)
TICS = {
    "absolutely_right": re.compile(r"you(?:'|’)?re (?:absolutely|totally|completely) right", re.I),
    "apologies": re.compile(r"\b(?:I apologi[sz]e|my apologies|sorry about that|my mistake|you(?:'|’)?re right to (?:push back|call))", re.I),
    "perfect": re.compile(r"(?:^|\n)\s*(?:Perfect|Excellent|Great)!", re.I),
    "lets": re.compile(r"\blet me\b", re.I),
    # the house style of a language model that has just written some code
    "great_question": re.compile(r"\b(?:great|good|excellent) (?:question|point|catch|idea|call)\b", re.I),
    "prod_ready": re.compile(r"\bproduction[\s-]ready\b|\benterprise[\s-]grade\b|\bbattle[\s-]tested\b", re.I),
    "comprehensive": re.compile(r"\bcomprehensive\b|\brobust\b", re.I),
    "see_issue": re.compile(r"\bI (?:can )?(?:see|found|understand|spotted) the (?:issue|problem|bug)\b|\bthe (?:issue|problem) is\b", re.I),
    "should_work": re.compile(r"\b(?:this|that|it|everything) should (?:now )?(?:work|be fixed|be working|fix|resolve)\b|\bshould (?:work|be (?:working|fixed)) now\b", re.I),
    "successfully": re.compile(r"\bsuccessfully\b", re.I),
    "emoji": re.compile("[\u2705\U0001F389\U0001F680\u2728\U0001F3AF\U0001F4AA]"),
    "tests_pass": re.compile(r"\ball (?:\d+ )?(?:the )?tests? (?:are |now )?pass(?:ing|ed|es)?\b|\btests? (?:are )?(?:all )?passing\b", re.I),
    "self_correct": re.compile(r"(?:^|\n)\s*(?:Actually|Wait)\b[,.! ]", re.I),
    "placeholder": re.compile(r"\bplaceholder\b|\bfor simplicity\b|\bin a real (?:app|application|implementation|system|world)\b|\bsimplified version\b|\bmock(?:ed)? (?:data|implementation)\b", re.I),
    "summary": re.compile(r"(?:^|\n)\s*(?:#+\s*|\*\*)?(?:Summary|What I (?:did|changed)|Changes made)\b|\b(?:in summary|here'?s (?:a|the) summary)\b", re.I),
    "let_me_know": re.compile(r"\blet me know if\b|\bwould you like me to\b|\bwant me to\b", re.I),
}
# ported from upstream WEEKDAY_NAMES (python weekday(): Monday=0)
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# every agent names its tools differently; fold the common ones together
TOOL_ALIASES = {
    "Bash": "bash shell exec exec_command local_shell_call shell_command run_terminal_cmd run_terminal_command run_shell_command terminal run_command run_terminal_command_v2",
    "Read": "read read_file read_file_v2 view read_many_files file_read view_file",
    "Edit": "edit apply_patch str_replace str_replace_editor edit_file edit_file_v2 replace search_replace multiedit patch replace_file_content multi_replace_file_content",
    "Write": "write write_file create_file write_to_file",
    "Grep": "grep grep_search search_files search_file_content rg codebase_search",
    "Glob": "glob find_files file_search find_by_name glob_file_search",
    "LS": "ls list_dir list_directory list_files",
    "WebFetch": "webfetch web_fetch fetch read_url read_url_content",
    "WebSearch": "websearch web_search google_web_search search_web",
    "Todo": "todowrite todo_write update_plan write_todos todo",
    "Agent": "task agent spawn_agent delegate_task invoke_subagent",
}
TOOL_CANON = {a: canon for canon, names in TOOL_ALIASES.items() for a in names.split()}


def tool_name(name):
    if name.startswith("mcp__"):
        return "mcp:" + name.split("__")[1]
    return TOOL_CANON.get(name.lower(), name)


def parse_since(s, tz):
    if not s or s == "all":
        return None
    now = dt.datetime.now(tz)
    m = re.fullmatch(r"(\d+)d", s)
    if m:
        return now - dt.timedelta(days=int(m.group(1)))
    return dt.datetime.fromisoformat(s).replace(tzinfo=tz)


def local_tz(name=None):
    """an IANA zone by name, or the system's own; utc needs no zone database"""
    if not name:
        return dt.datetime.now().astimezone().tzinfo
    if name.upper() in ("UTC", "Z", "GMT"):
        return dt.timezone.utc
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        sys.exit(f"unknown time zone {name!r}" + (" (on windows: pip install tzdata)" if os.name == "nt" else ""))


def year_bounds(year, tz):
    """[jan 1, jan 1 next year) in local time"""
    return dt.datetime(year, 1, 1, tzinfo=tz), dt.datetime(year + 1, 1, 1, tzinfo=tz)


def since_label(s):
    return "all time" if s in (None, "all") else ("last " + s[:-1] + " days" if s.endswith("d") else "since " + s)


def _hkey(key):
    """stable 64-bit id for a dedupe key, so cached units stay small"""
    return int.from_bytes(hashlib.blake2b(repr(key).encode(), digest_size=8).digest(), "big")


class Collector:
    """Raw records from one unit of logs. Nothing is filtered by date here: that happens in
    summarize(), so one cached read serves every --since and --tz."""

    def __init__(self):
        self.sess_times = collections.defaultdict(list)  # (cli, id) -> [epoch seconds]
        self.sess_proj = {}
        self.responses = {}  # key -> (cli, model, t, input, output, cache_write, cache_read, n)
        self.tools = {}  # key -> (cli, name, t)
        self.prompts = []  # (cli, t, chars, meme words + "slang:" labels, polite, caps, buzzwords)
        self.tics = []  # (t, {tic: n})
        self._n = 0
        self._uid = os.urandom(8)  # auto keys must not collide across worker processes

    def _key(self, key):
        if key is None:
            self._n += 1
            key = (self._uid, self._n)
        return _hkey(key)

    def activity(self, cli, sess, project, t):
        if t is None:
            return
        self.sess_times[sess].append(t.timestamp())
        self.sess_proj.setdefault(sess, (cli, project))

    def response(self, cli, model, t, input=0, output=0, cache_write=0, cache_read=0, key=None, n=1):
        if t is None:
            return
        k = self._key(key)
        if k not in self.responses:
            self.responses[k] = (cli, model, t.timestamp(), max(0, input or 0), output or 0, cache_write or 0, max(0, cache_read or 0), n)

    def tool(self, cli, name, t, key=None):
        if t is None:
            return
        k = self._key(key)
        if k not in self.tools:
            self.tools[k] = (cli, tool_name(name or "?"), t.timestamp())

    def prompt(self, cli, text, t):
        if text is None or t is None:
            return
        meme, polite, caps = (), 0, False
        if len(text) <= MEME_MAX_CHARS:
            meme = tuple(w.lower() for w in MEME_RE.findall(text))
            meme += tuple("slang:" + l for l, rx in SLANG_RE for _ in rx.findall(text))
            polite = len(POLITE_RE.findall(text))
            letters = [ch for ch in text if ch.isalpha()]
            caps = len(letters) >= 6 and all(ch.isupper() for ch in letters)
        buzz = buzz_hits(text) if len(text) <= BUZZ_MAX_CHARS else ()
        self.prompts.append((cli, t.timestamp(), len(text), meme, polite, caps, buzz))

    def said(self, cli, text, t):
        """text the agent wrote to you: only the tic counts survive"""
        if not isinstance(text, str) or not text or t is None:
            return
        hits = {k: n for k, rx in TICS.items() if (n := len(rx.findall(text)))}
        for w in buzz_hits(text):
            hits["buzz:" + w] = hits.get("buzz:" + w, 0) + 1
        if hits:
            self.tics.append((t.timestamp(), hits))

    def finish(self):
        """compact picklable state: session times become active runs"""
        runs = {}
        for k, times in self.sess_times.items():
            times.sort()
            rs, start = [], times[0]
            prev = start
            for t in times[1:]:
                if t - prev > IDLE_CUT_S:
                    rs.append((start, prev)); start = t
                prev = t
            rs.append((start, prev))
            runs[k] = self.sess_proj[k] + (rs,)
        return {"runs": runs, "responses": self.responses, "tools": self.tools,
                "prompts": self.prompts, "tics": self.tics}


def merge(states):
    out = {"runs": {}, "responses": {}, "tools": {}, "prompts": [], "tics": []}
    for st in states:
        for k, (cli, proj, rs) in st["runs"].items():
            if k in out["runs"]:
                out["runs"][k][2].extend(rs)
            else:
                out["runs"][k] = (cli, proj, list(rs))
        for f in ("responses", "tools"):
            for k, v in st[f].items():
                out[f].setdefault(k, v)  # first reader wins: drops responses copied into resumed sessions
        out["prompts"] += st["prompts"]; out["tics"] += st["tics"]
    return out


def _read_unit(source, args):
    c = Collector()
    try:
        sources.UNITS[source][1](c, *args)
    except Exception as e:
        print(f"codewrapped: skipped {args[0]}: {e!r}", file=sys.stderr)
    return c.finish()


def _read_source(source):
    c = Collector()
    try:
        sources.SOURCES[source][1](c)
    except Exception as e:  # one broken store should not sink the whole card
        print(f"codewrapped: skipped {source}: {e!r}", file=sys.stderr)
    return c.finish()


def _sig(files):
    out = []
    for f in files:
        try:
            st = os.stat(f)
            out.append((st.st_size, st.st_mtime_ns))
        except OSError:
            out.append(None)
    return tuple(out)


def cache_path():
    return os.path.join(os.path.expanduser(os.environ.get("XDG_CACHE_HOME") or "~/.cache"), "codewrapped", f"units-v{CACHE_VERSION}.pickle")


def _load_cache(path):
    try:
        with open(path, "rb") as fh:
            return pickle.load(fh)
    except (OSError, pickle.PickleError, EOFError, ValueError, AttributeError):
        return {}


def _guess_source(uid):
    """older caches didn't record which reader made an entry"""
    if uid.endswith("state.vscdb"):
        return "cursor"
    if os.sep + ".grok" + os.sep in uid:
        return "grok"
    return "claude" if uid.endswith(".jsonl") else None


def collect(only=None, use_cache=True, progress=True):
    """read every agent's logs, reusing cached results for files that haven't changed.

    the cache doubles as an archive: agents prune their own history (claude code deletes
    transcripts after ~30 days by default), so a file that has disappeared keeps counting
    from its cached summary. only aggregates are stored, never message text."""
    cp = cache_path()
    cache, archive = {}, {}
    if use_cache:
        cache = _load_cache(cp)
        # older cache versions came from older readers: never reuse them for files still on
        # disk, but they are the only record of files that have since been deleted
        for v in range(1, CACHE_VERSION):
            for uid, e in _load_cache(cp.replace(f"-v{CACHE_VERSION}.", f"-v{v}.")).items():
                archive.setdefault(uid, (e[0], e[1], e[2] if len(e) > 2 else _guess_source(uid)))
        archive.update(cache)
    selected = [k for k in sources.SOURCES if not only or k.split("-")[0] in only]
    states, todo, fresh, seen = [], [], {}, set()
    for source in selected:
        if source not in sources.UNITS:
            if source != "claude-backfill":  # needs the final list of claude sessions, runs last
                todo.append(("source", source, None))
            continue
        for uid, files, args in sources.UNITS[source][0]():
            seen.add(uid)
            sig = _sig(files)
            hit = cache.get(uid)
            if hit and hit[0] == sig:
                states.append(hit[1]); fresh[uid] = hit
            else:
                todo.append(("unit", source, (uid, sig, args)))
    for uid, e in archive.items():  # gone from disk: keep what we read before
        if uid not in seen and e[2] in selected:
            states.append(e[1]); fresh[uid] = e
    backfill = int("claude-backfill" in selected)
    if todo:
        workers = max(1, (os.cpu_count() or 2) - 1)
        # biggest files first so one huge log doesn't start last
        todo.sort(key=lambda j: -sum(x[0] for x in j[2][1] if x) if j[0] == "unit" else 0)
        # progress is measured in bytes, so one huge log doesn't stall the bar near the end
        weight = lambda kind, job: max(1 << 20, sum(x[0] for x in job[1] if x)) if kind == "unit" else 1 << 20
        total = sum(weight(kind, job) for kind, _, job in todo) + backfill * (1 << 20)
        done = 0
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
            futs, src_of = {}, {}
            for kind, src, job in todo:
                if kind == "unit":
                    src_of[job[0]] = src
                f = ex.submit(_read_unit, src, job[2]) if kind == "unit" else ex.submit(_read_source, src)
                futs[f] = (kind, job)
            for f in concurrent.futures.as_completed(futs):
                kind, job = futs[f]
                st = f.result()
                states.append(st)
                if kind == "unit":
                    fresh[job[0]] = (job[1], st, src_of[job[0]])
                done += weight(kind, job)
                if callable(progress):
                    progress(done, total)
                elif progress and sys.stderr.isatty():
                    print(f"\rreading logs {done * 100 // total}%", end="", file=sys.stderr, flush=True)
        if progress is True and sys.stderr.isatty():
            print("\r" + " " * 40 + "\r", end="", file=sys.stderr)
    if "claude-backfill" in selected:
        # sessions we have transcripts for (on disk or cached) are skipped by the backfill
        have = {os.path.basename(u)[:-6] for u, e in fresh.items() if e[2] == "claude" and "subagents" not in u}
        have |= {os.path.basename(u)[:-6] for u in seen if u.endswith(".jsonl") and "subagents" not in u}
        c = Collector()
        try:
            sources.claude_backfill(c, have)
        except Exception as e:
            print(f"codewrapped: skipped claude history: {e!r}", file=sys.stderr)
        states.append(c.finish())
        if callable(progress):
            progress(1, 1)
    # agents left out by --only keep their entries; older cache versions are folded in
    keep = {uid: e for uid, e in archive.items() if e[2] not in selected and uid not in fresh}
    out = {**keep, **fresh}
    if use_cache and (todo or out.keys() != cache.keys()):
        try:
            os.makedirs(os.path.dirname(cp), exist_ok=True)
            with open(cp + ".tmp", "wb") as fh:
                pickle.dump(out, fh, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(cp + ".tmp", cp)
            for v in range(1, CACHE_VERSION):  # now carried by the current file
                try:
                    os.remove(cp.replace(f"-v{CACHE_VERSION}.", f"-v{v}."))
                except OSError:
                    pass
        except OSError:
            pass
    return merge(states)


def union(iv):
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def compute(since=None, tz=dt.timezone.utc, only=None, use_cache=True, until=None, progress=True):
    return summarize(collect(only, use_cache, progress), since, tz, until)


def summarize(st, since, tz, until=None):
    lo = since.timestamp() if since else float("-inf")
    hi = until.timestamp() if until else float("inf")
    loc = lambda t: dt.datetime.fromtimestamp(t, tz)
    names = {k: v[0] for k, v in sources.SOURCES.items()}
    # active time. per main session: consecutive events <= 30 min apart form active
    # runs (subagents run inside their parent's time and are not counted).
    # hours = wall-clock UNION of those runs, so parallel sessions and parallel
    # agents are not double counted.
    all_iv = []
    proj_iv, cli_iv = collections.defaultdict(list), collections.defaultdict(list)
    cli_sessions = collections.Counter()
    longest = (0, None, None, None)
    first = last = None
    for cli, proj, rs in st["runs"].values():
        rs = [(max(a, lo), min(b, hi)) for a, b in union(rs) if b >= lo and a < hi]
        if not rs:
            continue
        cli_sessions[cli] += 1
        first = min(first or rs[0][0], rs[0][0]); last = max(last or rs[-1][1], rs[-1][1])
        for a, b in rs:
            if b > a:
                all_iv.append((a, b)); proj_iv[proj].append((a, b)); cli_iv[cli].append((a, b))
                if b - a > longest[0]:
                    longest = (b - a, proj, loc(a).date().isoformat(), cli)
    merged = union(all_iv)
    # how many sessions ran at once: a sweep over every session's runs
    edges = sorted([(a, 1) for a, b in all_iv] + [(b, -1) for a, b in all_iv])
    running = most = 0
    crowded = 0.0  # seconds with 3+ sessions going
    prev_t = None
    for t, d in edges:
        if prev_t is not None and running >= 3:
            crowded += t - prev_t
        running += d; most = max(most, running); prev_t = t
    total_secs = sum(b - a for a, b in merged)
    proj_secs = collections.Counter({p: sum(b - a for a, b in union(iv)) for p, iv in proj_iv.items()})

    hour_secs, wday_secs, day_secs = collections.Counter(), collections.Counter(), collections.Counter()
    def split(a, b, fn):  # split an interval at local hour boundaries
        cur, end = loc(a), loc(b)
        while cur < end:
            nxt = min(end, cur.replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1))
            fn(cur, (nxt - cur).total_seconds())
            cur = nxt
    week = [[0.0] * 24 for _ in range(7)]  # weekday (monday=0) x hour of day
    def add(cur, g):
        hour_secs[cur.hour] += g; wday_secs[cur.weekday()] += g; day_secs[cur.date()] += g
        week[cur.weekday()][cur.hour] += g
    for a, b in merged:
        split(a, b, add)
    cli_day = collections.defaultdict(collections.Counter)
    cli_secs = collections.Counter()
    for cli, iv in cli_iv.items():
        for a, b in union(iv):
            cli_secs[cli] += b - a
            split(a, b, lambda cur, g, cli=cli: cli_day[cur.date().isoformat()].update({cli: g}))

    tok = collections.defaultdict(collections.Counter)
    models, responses = collections.Counter(), collections.Counter()
    model_day = collections.defaultdict(collections.Counter)
    for cli, model, t, i, o, cw, cr, n in st["responses"].values():
        if not lo <= t < hi:
            continue
        tok[cli].update(input=i, output=o, cache_write=cw, cache_read=cr)
        responses[cli] += n
        if model and not model.startswith("<"):
            models[model] += n
            model_day[loc(t).date().isoformat()][model] += n
    tools, cli_tools = collections.Counter(), collections.Counter()
    for cli, name, t in st["tools"].values():
        if lo <= t < hi:
            tools[name] += 1; cli_tools[cli] += 1
    prompts, meme, slang, buzz = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    polite = caps = chars = short = longest_prompt = 0
    prompt_days, holidays = collections.Counter(), collections.Counter()
    latest = None  # the prompt sent deepest into the night: (minutes past midnight, when), before 5am only
    for cli, t, n, words, pol, cap, bz in st["prompts"]:
        if not lo <= t < hi:
            continue
        prompts[cli] += 1; chars += n; polite += pol; caps += cap; short += 0 < n <= SHORT_PROMPT_CHARS
        longest_prompt = max(longest_prompt, n)
        when = loc(t)
        prompt_days[when.date()] += 1
        if (when.month, when.day) in HOLIDAYS:
            holidays[HOLIDAYS[(when.month, when.day)]] += 1
        if when.hour < 5 and (latest is None or when.hour * 60 + when.minute > latest[0]):
            latest = (when.hour * 60 + when.minute, when)
        for w in words:
            if w.startswith("slang:"):
                slang[w[6:]] += 1
            else:
                meme[w] += 1
        buzz.update(bz)
    tics, agent_buzz = collections.Counter(), collections.Counter()
    for t, hits in st["tics"]:
        if lo <= t < hi:
            for k, n in hits.items():
                (agent_buzz if k.startswith("buzz:") else tics)[k.removeprefix("buzz:")] += n

    # longest daily streak (ported from upstream's contribution-streak loop)
    streak = best = 0
    prev = best_end = None
    for day in sorted(day_secs):
        streak = streak + 1 if prev and (day - prev).days == 1 else 1
        if streak > best:
            best, best_end = streak, day
        prev = day

    busiest_day = max(day_secs.items(), key=lambda x: x[1], default=(None, 0))
    prompt_day = max(prompt_days.items(), key=lambda x: x[1], default=(None, 0))
    tok_total = collections.Counter()
    for tk in tok.values():
        tok_total.update(tk)
    clis = sorted(set(cli_sessions) | set(tok) | set(cli_tools), key=lambda k: -cli_secs.get(k, 0))
    return {
        "range": {"since": since.isoformat() if since else None, "until": until.isoformat() if until else None,
                  "first_event": loc(first).isoformat() if first else None,
                  "last_event": loc(last).isoformat() if last else None,
                  "tz": str(tz)},
        "sessions": sum(cli_sessions.values()),
        "active_hours": round(total_secs / 3600, 1),
        "tokens": dict(tok_total, total=sum(tok_total.values())),
        "assistant_messages": sum(responses.values()),
        "tool_calls": sum(tools.values()),
        "top_tools": tools.most_common(8),
        "top_projects": [(p, round(s / 3600, 1)) for p, s in proj_secs.most_common(5)],
        "longest_session": {"hours": round(longest[0] / 3600, 1), "project": longest[1], "date": longest[2],
                            "agent": names.get(longest[3])},
        "busiest_weekday": WEEKDAY_NAMES[max(wday_secs, key=wday_secs.get)] if wday_secs else None,
        "busiest_hour": max(hour_secs, key=hour_secs.get) if hour_secs else None,
        "hour_histogram": [round(hour_secs.get(h, 0) / 3600, 2) for h in range(24)],
        "week_hours": [[round(v / 3600, 2) for v in row] for row in week],
        "busiest_day": {"date": busiest_day[0].isoformat() if busiest_day[0] else None, "hours": round(busiest_day[1] / 3600, 1)},
        "active_days": len(day_secs),
        "longest_streak_days": best,
        "longest_streak_end": best_end.isoformat() if best_end else None,
        "human_prompts": sum(prompts.values()),
        "polite": polite,
        "caps_prompts": caps,
        "prompt_chars_avg": round(chars / max(1, sum(prompts.values()))),
        "short_prompts": short,
        "signals": SIGNALS,
        "longest_prompt_chars": longest_prompt,
        "busiest_prompt_day": {"date": prompt_day[0].isoformat() if prompt_day[0] else None, "prompts": prompt_day[1]},
        "latest_prompt": {"time": latest[1].strftime("%H:%M"), "date": latest[1].date().isoformat()} if latest else None,
        "holidays": holidays.most_common(),
        "slang": slang.most_common(),
        "parallel": {"max": most, "hours_3plus": round(crowded / 3600, 1)},
        "agent_tics": dict(tics),
        "buzz": {"you": buzz.most_common(), "agent": agent_buzz.most_common()},
        "meme": {"words": MEME_WORDS, "max_prompt_chars": MEME_MAX_CHARS, "total": sum(meme.values()), "by_word": meme.most_common()},
        "models": models.most_common(8),
        "agents": [{"id": k, "name": names.get(k, k), "hours": round(cli_secs.get(k, 0) / 3600, 1),
                    "sessions": cli_sessions.get(k, 0), "tokens": sum(tok[k].values()),
                    "tool_calls": cli_tools.get(k, 0), "prompts": prompts.get(k, 0)} for k in clis],
        "daily_hours": {d.isoformat(): round(s / 3600, 2) for d, s in sorted(day_secs.items())},
        "daily_agents": {d: {k: round(v / 3600, 2) for k, v in m.items()} for d, m in sorted(cli_day.items())},
        "daily_models": {d: dict(m) for d, m in sorted(model_day.items())},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="codewrapped: stats JSON from your local coding-agent logs")
    ap.add_argument("--since", default="all", help="7d | 365d | YYYY-MM-DD | all")
    ap.add_argument("--tz", default=None, help="IANA zone for weekday/hour (default: system local)")
    ap.add_argument("--only", default=None, help="comma list of agents: " + ",".join(sources.SOURCES))
    ap.add_argument("--no-cache", action="store_true", help="re-read every log instead of reusing ~/.cache/codewrapped")
    a = ap.parse_args(argv)
    tz = local_tz(a.tz)
    s = compute(parse_since(a.since, tz), tz, a.only.split(",") if a.only else None, not a.no_cache)
    s["label"] = since_label(a.since)
    json.dump(s, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
