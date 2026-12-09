"""smoke test: tiny fake histories for every agent in a temp home, then the real cli.

run with: python3 -m unittest discover -s tests
"""
import datetime as dt, json, os, sqlite3, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T0 = dt.datetime(2026, 3, 2, 10, 0, tzinfo=dt.timezone.utc)


def at(minutes):
    return T0 + dt.timedelta(minutes=minutes)


def iso(t):
    return t.isoformat().replace("+00:00", "Z")


def ms(t):
    return int(t.timestamp() * 1000)


def write_jsonl(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def varint(n):
    out = b""
    while True:
        b, n = n & 0x7F, n >> 7
        out += bytes([b | (0x80 if n else 0)])
        if not n:
            return out


def pb_field(f, payload):
    if isinstance(payload, int):
        return varint(f << 3) + varint(payload)
    return varint(f << 3 | 2) + varint(len(payload)) + payload


def build_home(home, proj):
    """one short session per agent, each with a prompt, a reply, tokens and a tool call"""
    # claude code
    write_jsonl(os.path.join(home, ".claude", "projects", "-x-demo", "s1.jsonl"), [
        {"type": "user", "timestamp": iso(at(0)), "cwd": proj, "promptSource": "typed",
         "message": {"content": "no bro, still broken. make it agentic please"}},
        {"type": "assistant", "timestamp": iso(at(5)), "requestId": "r1",
         "message": {"id": "m1", "model": "claude-opus-5-5", "usage": {"input_tokens": 10, "output_tokens": 20},
                     "content": [{"type": "text", "text": "You're absolutely right!"},
                                 {"type": "tool_use", "id": "t1", "name": "Bash"}]}}])
    # codex
    write_jsonl(os.path.join(home, ".codex", "sessions", "2026", "03", "02",
                             "rollout-2026-03-02T10-00-00-11111111-2222-3333-4444-555555555555.jsonl"), [
        {"timestamp": iso(at(0)), "type": "session_meta", "payload": {"cwd": proj, "thread_source": "user"}},
        {"timestamp": iso(at(1)), "type": "turn_context", "payload": {"model": "gpt-6.1"}},
        {"timestamp": iso(at(2)), "type": "event_msg", "payload": {"type": "user_message", "message": "stop"}},
        {"timestamp": iso(at(3)), "type": "response_item", "payload": {"type": "function_call", "name": "exec_command", "call_id": "c1"}},
        {"timestamp": iso(at(4)), "type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {
            "input_tokens": 100, "cached_input_tokens": 40, "output_tokens": 30}}}}])
    # gemini cli
    write_jsonl(os.path.join(home, ".gemini", "tmp", "demo", "chats", "session-1.jsonl"), [
        {"sessionId": "g1", "kind": "main"},
        {"id": "u1", "type": "user", "timestamp": iso(at(0)), "content": "wrong"},
        {"id": "a1", "type": "gemini", "timestamp": iso(at(4)), "model": "gemini-3-pro", "content": "ok",
         "tokens": {"input": 50, "output": 5, "cached": 10}, "toolCalls": [{"id": "tc1", "name": "run_shell_command"}]}])
    # antigravity cli: protobuf steps in sqlite
    db = os.path.join(home, ".gemini", "antigravity-cli", "conversations", "agy1.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    con = sqlite3.connect(db)
    con.execute("create table steps (idx integer, step_type integer, metadata blob, step_payload blob)")
    con.execute("create table gen_metadata (idx integer, data blob)")
    secs = int(at(0).timestamp())
    user = pb_field(1, pb_field(1, secs))
    reply = (pb_field(1, pb_field(1, secs + 300)) + pb_field(4, pb_field(1, b"call1") + pb_field(2, b"view_file"))
             + pb_field(9, pb_field(2, 70) + pb_field(3, 7)))
    con.execute("insert into steps values (0, 14, ?, ?)", (user, pb_field(19, pb_field(2, b"nope"))))
    con.execute("insert into steps values (1, 15, ?, ?)", (reply, b""))
    con.execute("insert into gen_metadata values (0, ?)", (pb_field(1, pb_field(19, b"gemini-pro-default")),))
    con.commit(); con.close()
    # opencode
    db = os.path.join(home, ".local", "share", "opencode", "opencode.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    con = sqlite3.connect(db)
    con.execute("create table session_v2 (id text, parent_id text, directory text)")
    con.execute("create table session_message (session_id text, type text, time_created integer, data text)")
    con.execute("insert into session_v2 values ('o1', null, ?)", (proj,))
    con.execute("insert into session_message values ('o1', 'user', ?, ?)", (ms(at(0)), json.dumps({"text": "ugh"})))
    con.execute("insert into session_message values ('o1', 'assistant', ?, ?)", (ms(at(6)), json.dumps({
        "model": {"id": "deepseek"}, "tokens": {"input": 9, "output": 3, "cache": {"read": 1}},
        "content": [{"type": "tool", "id": "ot1", "name": "read"}]})))
    con.commit(); con.close()
    # hermes
    db = os.path.join(home, ".hermes", "state.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    con = sqlite3.connect(db)
    con.execute("create table sessions (id text, source text, parent_session_id text, model text, cwd text, started_at real,"
                " input_tokens int, output_tokens int, cache_read_tokens int, cache_write_tokens int, reasoning_tokens int, api_call_count int)")
    con.execute("create table messages (session_id text, role text, content text, tool_calls text, timestamp real)")
    con.execute("insert into sessions values ('h1', 'tui', null, 'anthropic/claude-sonnet-5', ?, ?, 5, 5, 0, 0, 0, 1)", (proj, at(0).timestamp()))
    con.execute("insert into messages values ('h1', 'user', 'bruh', null, ?)", (at(0).timestamp(),))
    con.execute("insert into messages values ('h1', 'assistant', 'done', ?, ?)",
                (json.dumps([{"id": "hc1", "function": {"name": "terminal"}}]), at(7).timestamp()))
    con.commit(); con.close()
    # grok
    d = os.path.join(home, ".grok", "sessions", "%2Fx%2Fdemo", "01a0")
    os.makedirs(d, exist_ok=True)
    write_json(os.path.join(d, "summary.json"), {"info": {"cwd": proj}, "session_kind": None})
    write_jsonl(os.path.join(d, "events.jsonl"), [
        {"ts": iso(at(0)), "type": "turn_started", "model_id": "grok-4.7"},
        {"ts": iso(at(3)), "type": "tool_started", "tool_name": "read_file"},
        {"ts": iso(at(8)), "type": "turn_ended"}])
    write_jsonl(os.path.join(d, "chat_history.jsonl"), [
        {"type": "user", "content": [{"type": "text", "text": "<user_query>wtf</user_query>"}]},
        {"type": "assistant", "content": "Perfect!"}])
    write_json(os.path.join(d, "usage.json"), {"turns": [{"endedAt": iso(at(8)), "primaryModelId": "grok-4.7", "inputTokens": 80,
                                                          "cachedReadTokens": 20, "outputTokens": 8, "modelCalls": 1}]})
    # cursor ide
    if sys.platform == "darwin":
        base = os.path.join(home, "Library", "Application Support")
    elif os.name == "nt":
        base = os.path.join(home, "AppData", "Roaming")
    else:
        base = os.path.join(home, ".config")
    db = os.path.join(base, "Cursor", "User", "globalStorage", "state.vscdb")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    con = sqlite3.connect(db)
    con.execute("create table cursorDiskKV (key text, value text)")
    con.execute("create table composerHeaders (composerId text, createdAt int, isSubagent int, value text)")
    con.execute("insert into composerHeaders values ('cc1', ?, 0, ?)",
                (ms(at(0)), json.dumps({"workspaceIdentifier": {"uri": {"fsPath": proj}}})))
    con.execute("insert into cursorDiskKV values ('bubbleId:cc1:b1', ?)", (json.dumps({"type": 1, "createdAt": iso(at(0)), "text": "no"}),))
    con.execute("insert into cursorDiskKV values ('bubbleId:cc1:b2', ?)", (json.dumps({
        "type": 2, "createdAt": iso(at(9)), "text": "Let me fix that.", "tokenCount": {"inputTokens": 12, "outputTokens": 4},
        "modelInfo": {"modelName": "claude-4.5-sonnet"}, "toolFormerData": {"name": "edit_file", "toolCallId": "k1"}}),))
    con.commit(); con.close()


class Smoke(unittest.TestCase):
    def test_every_agent_end_to_end(self):
        with tempfile.TemporaryDirectory() as home:
            proj = os.path.join(home, "work", "demo-project")
            build_home(home, proj)
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith(("CLAUDE_", "CODEX_", "GEMINI_", "HERMES_", "GROK_", "XDG_"))}
            env.update(HOME=home, USERPROFILE=home, APPDATA=os.path.join(home, "AppData", "Roaming"),
                       XDG_CACHE_HOME=os.path.join(home, "cache"), NO_COLOR="1", PYTHONPATH=ROOT, PYTHONIOENCODING="utf-8")
            out, js = os.path.join(home, "wrap"), os.path.join(home, "stats.json")
            r = subprocess.run([sys.executable, "-m", "codewrapped", "--year", "2026", "--no-open", "--no-png",
                                "--out", out, "--json", js, "--tz", "UTC"], env=env, cwd=home,
                               capture_output=True, text=True, encoding="utf-8", timeout=300)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            s = json.loads(read(js))
            got = {a["id"]: a for a in s["agents"]}
            for agent in ("claude", "codex", "gemini", "antigravity", "opencode", "hermes", "grok", "cursor"):
                with self.subTest(agent=agent):
                    self.assertIn(agent, got, f"no data read for {agent}: {r.stderr}")
                    self.assertGreater(got[agent]["sessions"], 0)
                    self.assertGreater(got[agent]["tool_calls"], 0)
                    self.assertGreater(got[agent]["tokens"], 0)
            self.assertEqual(s["top_projects"][0][0], "demo-project")
            self.assertGreaterEqual(s["meme"]["total"], 5)
            self.assertEqual(dict(s["slang"]).get("bro"), 1)
            self.assertEqual(dict(s["slang"]).get("still broken"), 1)
            self.assertEqual(s["signals"], 2)
            self.assertEqual(s["busiest_prompt_day"]["date"], "2026-03-02")
            self.assertIn("Bash", dict(s["top_tools"]))
            # the wrap folder: page with stats inlined, every card at every size
            page = read(os.path.join(out, "index.html"))
            self.assertNotIn("/*__STATS__*/null", page)
            self.assertNotIn("/*__FILES__*/null", page)
            self.assertIn('"post":"', page)
            sys.path.insert(0, ROOT)
            from codewrapped import card, view
            cards = os.listdir(os.path.join(out, "cards"))
            self.assertEqual(len(cards), len(view.CARDS) * len(card.SIZES), cards)

            # a second run is served from the cache and agrees
            r2 = subprocess.run([sys.executable, "-m", "codewrapped", "--year", "2026", "--no-open", "--no-png",
                                 "--out", out, "--json", js, "--tz", "UTC", "--quiet"], env=env, cwd=home,
                                capture_output=True, text=True, encoding="utf-8", timeout=300)
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertEqual(json.loads(read(js))["active_hours"], s["active_hours"])

    def test_cards_render_on_empty_stats(self):
        sys.path.insert(0, ROOT)
        from codewrapped import card, stats, view
        # what the engine returns when no agent has any history
        empty = stats.summarize(stats.merge([]), None, dt.timezone.utc)
        empty.update(label="2026", year=2026)
        for name, make in view.CARDS.items():
            for size in card.SIZES:
                with self.subTest(card=name, size=size):
                    html = make(empty, size, False, False)
                    self.assertIn("</html>", html)
                    self.assertNotIn("None", html.replace("display:none", ""))


class Unique(unittest.TestCase):
    """two different people should not get the same paperwork"""

    def people(self):
        sys.path.insert(0, ROOT)
        a = json.loads(read(os.path.join(ROOT, "site", "fake.json")))
        # someone else: started on another day, runs a crowd of agents, says thanks, never says no
        b = json.loads(json.dumps(a))
        b["range"]["first_event"] = "2026-01-19T07:03:11-08:00"
        b.update(polite=900, caps_prompts=0, short_prompts=200, prompt_chars_avg=1900, longest_streak_days=160,
                 parallel={"max": 20, "hours_3plus": 400.0}, meme={"total": 40, "by_word": [["no", 40]]},
                 slang=[["just", 300], ["tests", 120]], agent_tics={"lets": 900, "apologies": 400})
        return a, b

    def test_different_people_different_review(self):
        from codewrapped import roast
        a, b = self.people()
        lines = lambda s: {r["line"] for k in ("you", "agent") for r in roast.surfaces(s)[k]}
        self.assertLessEqual(len(lines(a) & lines(b)), 1, lines(a) & lines(b))
        self.assertNotEqual(roast.titles(a)[0][0], roast.titles(b)[0][0])
        self.assertNotEqual(roast.verdict(a)[1:], roast.verdict(b)[1:])
        self.assertNotEqual(roast.post(a), roast.post(b))

    def test_same_person_same_paperwork(self):
        from codewrapped import roast, view
        a, _ = self.people()
        self.assertEqual(roast.ranked(a), roast.ranked(json.loads(json.dumps(a))))
        for name, make in view.CARDS.items():
            self.assertEqual(make(a, "portrait", False, False), make(a, "portrait", False, False), name)

    def test_surfaces_do_not_repeat_each_other(self):
        from codewrapped import roast
        for s in self.people():
            sf = roast.surfaces(s)
            keys = [r["key"] for k in ("you", "agent", "post", "notes", "complaint") for r in sf[k]] + [sf["note"]["key"]]
            self.assertLessEqual(len(sf["complaint"]), 9)
            self.assertEqual(len(keys), len(set(keys)), keys)
            self.assertLessEqual(len(roast.post(s, "The Intern")), 230)

    def test_every_roast_has_phrasings_and_fits(self):
        from codewrapped import roast
        a, b = self.people()
        seen = {}
        for base in (a, b):
            for i in range(40):  # other people, same numbers: only the seed moves
                s = dict(base, range=dict(base["range"], first_event=f"2026-02-{i % 28 + 1:02d}T10:{i:02d}:00Z"))
                for r in roast.ranked(s):
                    seen.setdefault(r["key"], set()).add(r["line"])
                    self.assertNotIn("None", r["line"])
        for key, lines in seen.items():
            self.assertGreaterEqual(len(lines), 3, f"{key} has one phrasing: {lines}")


class SiteInSync(unittest.TestCase):
    def test_site_carries_current_story_js(self):
        """site/index.html inlines assets/story.js at build time; rerun site/build_cards.py if this fails"""
        page = read(os.path.join(ROOT, "site", "index.html"))
        js = read(os.path.join(ROOT, "codewrapped", "assets", "story.js"))
        start, end = page.find("/*__STORY_JS__*/"), page.find("/*__END_STORY_JS__*/")
        self.assertTrue(0 <= start < end, "story.js markers missing from site/index.html")
        inlined = page[start + len("/*__STORY_JS__*/"):end]
        self.assertEqual(inlined.strip(), js.replace("</script", "<\\/script").strip())


if __name__ == "__main__":
    unittest.main()
