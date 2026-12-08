"""codewrapped: log readers, one per coding agent (stdlib only).

Each reader walks one agent's local history and reports to a Collector (see stats):
  c.activity(cli, session, project, t)   a moment the agent was working in a main session
  c.response(cli, model, t, ...tokens)   one model response (tokens are input/output/cache_write/cache_read)
  c.tool(cli, name, t, key)              one tool call
  c.prompt(cli, text, t)                 one prompt the human typed (only word counts survive)
Readers never fail the run: a missing or unreadable store is skipped.
"""
import datetime as dt, glob, json, os, pathlib, re, sqlite3, sys

HOME = os.path.expanduser("~")


def env_dir(var, default):
    return os.path.expanduser(os.environ.get(var) or default)


def app_support(name):
    """per-OS app data folder: ~/Library/Application Support, %APPDATA%, or ~/.config"""
    if sys.platform == "darwin":
        return os.path.join(HOME, "Library", "Application Support", name)
    if os.name == "nt":
        return os.path.join(os.environ.get("APPDATA") or os.path.join(HOME, "AppData", "Roaming"), name)
    return os.path.join(env_dir("XDG_CONFIG_HOME", "~/.config"), name)


def iso(t):
    if not t:
        return None
    try:
        d = dt.datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def epoch(x):
    """seconds or milliseconds since epoch -> aware datetime"""
    if x is None:
        return None
    x = float(x)
    if x > 1e11:
        x /= 1000
    return dt.datetime.fromtimestamp(x, dt.timezone.utc)


def project_name(cwd):
    if not cwd:
        return None
    cwd = str(cwd).rstrip("/\\")
    if cwd in (HOME.rstrip("/\\"), ""):
        return "~ (home)"
    return re.split(r"[\\/]", cwd)[-1] or cwd


def jsonl(path):
    try:
        with open(path, "rb") as fh:
            for raw in fh:
                try:
                    yield json.loads(raw)
                except ValueError:
                    continue
    except OSError:
        return


def sqlite_ro(path):
    uri = pathlib.Path(path).absolute().as_uri()
    try:
        con = sqlite3.connect(f"{uri}?mode=ro", uri=True)
        con.execute("select 1 from sqlite_master limit 1")
        return con
    except sqlite3.Error:
        try:
            return sqlite3.connect(f"{uri}?immutable=1", uri=True)
        except sqlite3.Error:
            return None


def tables(con):
    return {r[0] for r in con.execute("select name from sqlite_master where type='table'")}


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def typed(txt):
    """a prompt the human typed: drop empty ones and injected context blocks"""
    if not isinstance(txt, str) or not txt.strip():
        return None
    s = txt.lstrip()
    return None if s.startswith("<") else txt


# ---------------------------------------------------------------------------- claude code

def claude_roots():
    roots = [os.path.join(env_dir("CLAUDE_CONFIG_DIR", "~/.claude"), "projects")]
    # claude desktop's agent mode keeps claude-code-format transcripts per local session
    roots += glob.glob(os.path.join(app_support("Claude"), "local-agent-mode-sessions", "*", "*", "local_*", ".claude", "projects"))
    return [r for r in roots if os.path.isdir(r)]


def claude_units():
    for root in claude_roots():
        for dirpath, _, fnames in os.walk(root):
            rel = os.path.relpath(dirpath, root).split(os.sep)
            for fn in fnames:
                if fn.endswith(".jsonl") and fn != "audit.jsonl":
                    path = os.path.join(dirpath, fn)
                    yield path, [path], (path, rel[0], "subagents" in rel)


def claude(c):
    for _, _, args in claude_units():
        claude_file(c, *args)


def claude_backfill(c, have=None):
    """sessions whose transcripts claude code already deleted (it prunes after ~30 days)
    still show up in ~/.claude/history.jsonl (your prompts) and, if you ran a usage
    tracker, ~/.claude/usage.db (per-response tokens). only those sessions are read here."""
    if have is None:
        have = {os.path.basename(u)[:-6] for u, _, a in claude_units() if not a[2]}
    root = env_dir("CLAUDE_CONFIG_DIR", "~/.claude")
    for d in jsonl(os.path.join(root, "history.jsonl")):
        sid, t = d.get("sessionId"), epoch(d.get("timestamp"))
        if not sid or sid in have or t is None:
            continue
        c.activity("claude", ("claude", sid), project_name(d.get("project")) or "claude", t)
        txt = d.get("display")
        c.prompt("claude", None if not isinstance(txt, str) or txt.startswith("/") else typed(txt), t)
    db = os.path.join(root, "usage.db")
    con = sqlite_ro(db) if os.path.exists(db) else None
    if not con:
        return
    try:
        rows = con.execute("select session_id, timestamp, model, input_tokens, output_tokens, cache_read_tokens,"
                           " cache_creation_tokens, tool_name, cwd, message_id, is_subagent from turns")
        for sid, ts, model, i, o, cr, cw, tool, cwd, mid, sub in rows:
            t = iso(ts)
            if not sid or sid in have or t is None:
                continue
            if not sub:
                c.activity("claude", ("claude", sid), project_name(cwd) or "claude", t)
            c.response("claude", model, t, input=i, output=o, cache_write=cw, cache_read=cr,
                       key=("claude-usage", mid) if mid else None)
            if tool:
                c.tool("claude", tool, t)
    except sqlite3.Error:
        pass


TS_RE = re.compile(rb'"timestamp":"([^"]+)"')


def claude_human(d):
    if d.get("isSidechain") or d.get("isMeta"):
        return None
    if "promptSource" in d and d.get("promptSource") != "typed":
        return None
    origin = d.get("origin")
    if isinstance(origin, dict) and origin.get("kind") not in (None, "human"):
        return None
    content = (d.get("message") or {}).get("content")
    if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return None
    return typed(text_of(content))


def claude_file(c, path, top, is_sub):
    sess = None if is_sub else ("claude", path)
    proj = None
    with open(path, "rb") as fh:
        for raw in fh:
            if b'"assistant"' not in raw and b'"user"' not in raw:
                continue
            if b'"tool_result"' in raw and b'"type":"assistant"' not in raw and (proj or not sess):
                # tool output is most of the bytes and all we need from it is the time
                m = TS_RE.search(raw) if sess else None
                if m:
                    c.activity("claude", sess, proj, iso(m.group(1).decode()))
                continue
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            typ = d.get("type")
            if typ not in ("user", "assistant"):
                continue
            t = iso(d.get("timestamp"))
            if t is None:
                continue
            if proj is None:
                proj = project_name(d.get("cwd")) or top.lstrip("-")
            if sess:
                c.activity("claude", sess, proj, t)
            if typ == "user":
                if sess:
                    c.prompt("claude", claude_human(d), t)
                continue
            m = d.get("message") or {}
            mid = (m.get("id"), d.get("requestId"))
            u = m.get("usage") or {}
            model = m.get("model")
            c.response("claude", None if not model or model.startswith("<") else model, t,
                       input=u.get("input_tokens"), output=u.get("output_tokens"),
                       cache_write=u.get("cache_creation_input_tokens"), cache_read=u.get("cache_read_input_tokens"),
                       key=("claude",) + mid)
            for b in m.get("content") or []:
                if isinstance(b, dict) and b.get("type") == "text" and sess:
                    c.said("claude", b.get("text"), t)
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    c.tool("claude", b.get("name", "?"), t, key=("claude", b.get("id") or (mid, b.get("name"))))


# ---------------------------------------------------------------------------- codex

CODEX_TOOL_TYPES = ("function_call", "custom_tool_call", "local_shell_call", "web_search_call", "tool_search_call")


def codex(c):
    root = env_dir("CODEX_HOME", "~/.codex")
    files = glob.glob(os.path.join(root, "sessions", "**", "*.jsonl"), recursive=True)
    files += glob.glob(os.path.join(root, "archived_sessions", "**", "*.jsonl"), recursive=True)
    seen = set()
    for f in files:
        base = os.path.basename(f)
        if base in seen:  # archived copies of the same rollout
            continue
        seen.add(base)
        codex_file(c, f)
    codex_sqlite(c, root, {m.group(0) for m in map(UUID_RE.search, seen) if m})


UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
CODEX_ITEM_TOOLS = {"commandExecution": "exec_command", "fileChange": "apply_patch", "webSearch": "web_search",
                    "imageGeneration": "image_generation", "imageView": "view_image"}


def _latest(pattern):
    files = sorted(glob.glob(pattern), key=lambda f: int(re.search(r"_(\d+)\.sqlite$", f).group(1)) if re.search(r"_(\d+)\.sqlite$", f) else 0)
    return files[-1] if files else None


def codex_sqlite(c, root, have):
    """newer codex keeps every thread in sqlite and prunes old rollout files"""
    st, hist = _latest(os.path.join(root, "state_*.sqlite")), _latest(os.path.join(root, "thread_history_*.sqlite"))
    if not st or not hist:
        return
    threads = {}
    con = sqlite_ro(st)
    try:
        for tid, cwd, model, tokens, upd, ts in con.execute(
                "select id, cwd, model, tokens_used, coalesce(updated_at_ms, updated_at * 1000), thread_source from threads"):
            if tid not in have:
                threads[tid] = dict(proj=project_name(cwd) or "codex", model=model, tokens=tokens or 0,
                                    last=epoch(upd), sub=ts not in (None, "", "user"), replies=0)
    except (sqlite3.Error, AttributeError):
        return
    con = sqlite_ro(hist)
    try:
        for tid, ms, typ, item in con.execute("select thread_id, created_at_ms, item_type, item_json from thread_items"):
            th, t = threads.get(tid), epoch(ms)
            if not th or t is None:
                continue
            if not th["sub"]:
                c.activity("codex", ("codex", tid), th["proj"], t)
            if typ in CODEX_ITEM_TOOLS or typ == "mcpToolCall" or typ in ("userMessage", "agentMessage"):
                try:
                    d = json.loads(item)
                except ValueError:
                    continue
                if typ == "mcpToolCall":
                    c.tool("codex", f"mcp__{d.get('server')}__{d.get('tool')}", t, key=("codex", d.get("id")))
                elif typ in CODEX_ITEM_TOOLS:
                    c.tool("codex", CODEX_ITEM_TOOLS[typ], t, key=("codex", d.get("id")))
                elif typ == "userMessage" and not th["sub"]:
                    c.prompt("codex", typed(text_of(d.get("content"))), t)
                elif typ == "agentMessage":
                    th["replies"] += 1
                    if not th["sub"]:
                        c.said("codex", d.get("text"), t)
    except sqlite3.Error:
        pass
    for tid, th in threads.items():  # only a lifetime total survives, with no input/output split
        if th["tokens"] and th["last"]:
            c.response("codex", th["model"], th["last"], input=th["tokens"], n=max(1, th["replies"]))


def codex_file(c, path):
    sess = ("codex", os.path.basename(path))
    proj, model, sub = None, None, False
    prev = {}
    typed_events, typed_items = [], []
    for d in jsonl(path):
        t = iso(d.get("timestamp"))
        typ, p = d.get("type"), d.get("payload") or {}
        if typ == "session_meta":
            proj = project_name(p.get("cwd"))
            src = p.get("source")
            sub = isinstance(src, dict) or p.get("thread_source") not in (None, "user")
            continue
        if t is None:
            continue
        if not sub:
            c.activity("codex", sess, proj or "codex", t)
        if typ == "turn_context":
            model = p.get("model") or model
            proj = proj or project_name(p.get("cwd"))
        elif typ == "event_msg" and p.get("type") == "token_count":
            tot = ((p.get("info") or {}).get("total_token_usage")) or {}
            if not tot:
                continue
            delta = {}
            for k in ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens"):
                v = tot.get(k) or 0
                delta[k] = v - prev.get(k, 0) if v >= prev.get(k, 0) else v
                prev[k] = v
            if delta["input_tokens"] or delta["output_tokens"]:
                # openai counts cached input inside input_tokens
                c.response("codex", model, t, input=delta["input_tokens"] - delta["cached_input_tokens"] - delta["cache_write_input_tokens"],
                           output=delta["output_tokens"], cache_write=delta["cache_write_input_tokens"],
                           cache_read=delta["cached_input_tokens"])
        elif typ == "event_msg" and p.get("type") == "user_message":
            typed_events.append((p.get("message"), t))
        elif typ == "response_item":
            it = p.get("type")
            if it in CODEX_TOOL_TYPES:
                name = p.get("name") or ("shell" if it == "local_shell_call" else it.replace("_call", ""))
                c.tool("codex", name, t, key=("codex", p.get("call_id") or p.get("id") or (path, t, name)))
            elif it == "message" and p.get("role") == "assistant" and not sub:
                c.said("codex", text_of([b for b in p.get("content") or [] if b.get("type") == "output_text"]), t)
            elif it == "message" and p.get("role") == "user":
                typed_items.append((text_of([b for b in p.get("content") or [] if b.get("type") == "input_text"]), t))
    if not sub:
        for txt, t in (typed_events or typed_items):
            c.prompt("codex", typed(txt), t)


# ---------------------------------------------------------------------------- opencode

def opencode(c):
    root = os.path.join(env_dir("XDG_DATA_HOME", "~/.local/share"), "opencode")
    db = os.path.join(root, "opencode.db")
    if os.path.exists(db):
        con = sqlite_ro(db)
        if con:
            tb = tables(con)
            try:
                if {"session_v2", "session_message"} <= tb:
                    sessions = {r[0]: (r[1], r[2]) for r in con.execute("select id, parent_id, directory from session_v2")}
                    rows = con.execute("select session_id, type, time_created, data from session_message")
                    for sid, typ, tc, data in rows:
                        opencode_msg(c, sid, sessions.get(sid, (None, None)), typ, tc, data)
                if {"session", "message"} <= tb:
                    sessions = {r[0]: (r[1], r[2]) for r in con.execute("select id, parent_id, directory from session")}
                    for sid, tc, data in con.execute("select session_id, time_created, data from message"):
                        opencode_msg(c, sid, sessions.get(sid, (None, None)), None, tc, data)
                    if "part" in tb:
                        for sid, tc, data in con.execute("select session_id, time_created, data from part"):
                            opencode_part(c, sid, tc, data)
            except sqlite3.Error:
                pass
    # older releases kept one json file per session / message / part
    st = os.path.join(root, "storage")
    if os.path.isdir(os.path.join(st, "message")):
        sessions = {}
        for f in glob.glob(os.path.join(st, "session", "**", "*.json"), recursive=True):
            try:
                s = json.load(open(f, encoding="utf-8"))
                sessions[s["id"]] = (s.get("parentID"), s.get("directory"))
            except (OSError, ValueError, KeyError):
                pass
        for f in glob.glob(os.path.join(st, "message", "*", "*.json")):
            sid = os.path.basename(os.path.dirname(f))
            try:
                opencode_msg(c, sid, sessions.get(sid, (None, None)), None, None, open(f, encoding="utf-8").read())
            except OSError:
                pass
        for f in glob.glob(os.path.join(st, "part", "*", "*.json")):
            try:
                opencode_part(c, None, None, open(f, encoding="utf-8").read())
            except OSError:
                pass


def opencode_msg(c, sid, sess, typ, tc, data):
    try:
        d = json.loads(data)
    except (ValueError, TypeError):
        return
    parent, directory = sess
    role = typ or d.get("role")
    t = epoch(((d.get("time") or {}).get("created")) or tc)
    if t is None or role not in ("user", "assistant"):
        return
    main = not parent
    if main:
        c.activity("opencode", ("opencode", sid), project_name(directory) or "opencode", t)
    if role == "user":
        if main:
            c.prompt("opencode", typed(d.get("text") if isinstance(d.get("text"), str) else text_of(d.get("content"))), t)
        return
    tok = d.get("tokens") or {}
    cache = tok.get("cache") or {}
    mdl = d.get("model")
    model = mdl.get("id") if isinstance(mdl, dict) else (d.get("modelID") or mdl)
    c.response("opencode", model, t, input=tok.get("input"), output=(tok.get("output") or 0) + (tok.get("reasoning") or 0),
               cache_write=cache.get("write"), cache_read=cache.get("read"))
    for b in d.get("content") or []:
        if isinstance(b, dict) and b.get("type") == "text" and main:
            c.said("opencode", b.get("text"), t)
        if isinstance(b, dict) and b.get("type") == "tool":
            c.tool("opencode", b.get("name") or b.get("tool") or "?", t, key=("opencode", b.get("id") or (sid, t, b.get("name"))))


def opencode_part(c, sid, tc, data):
    try:
        d = json.loads(data)
    except (ValueError, TypeError):
        return
    if d.get("type") != "tool":
        return
    st = (d.get("state") or {}).get("time") or {}
    t = epoch(st.get("start") or tc)
    if t:
        c.tool("opencode", d.get("tool") or "?", t, key=("opencode", d.get("callID") or d.get("id")))


# ---------------------------------------------------------------------------- gemini cli

def gemini(c):
    root = env_dir("GEMINI_HOME", "~/.gemini")
    names = {}
    try:  # projects.json maps a project path to its folder name under tmp/
        for path, short in (json.load(open(os.path.join(root, "projects.json"), encoding="utf-8")).get("projects") or {}).items():
            names[short] = project_name(path)
    except (OSError, ValueError, AttributeError):
        pass
    for f in glob.glob(os.path.join(root, "tmp", "*", "chats", "*.json*")):
        folder = f.split(os.sep)[-3]
        if folder.startswith("headless-"):  # automated runs, not you
            continue
        proj = names.get(folder) or ("gemini" if re.fullmatch(r"[0-9a-f]{64}", folder) else folder)
        gemini_file(c, f, proj)


def gemini_file(c, path, proj):
    msgs, meta = {}, {}
    if path.endswith(".jsonl"):
        for d in jsonl(path):
            if "$set" in d:
                for m in (d["$set"] or {}).get("messages") or []:
                    msgs[m.get("id") or len(msgs)] = m
            elif d.get("type") and d.get("id"):
                msgs[d["id"]] = d
            elif "sessionId" in d:
                meta = d
    else:
        try:
            meta = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            return
        for m in meta.get("messages") or []:
            msgs[m.get("id") or len(msgs)] = m
    main = meta.get("kind", "main") == "main"
    sess = ("gemini", meta.get("sessionId") or path)
    for m in msgs.values():
        t = iso(m.get("timestamp"))
        if t is None:
            continue
        if main:
            c.activity("gemini", sess, proj, t)
        if m.get("type") == "user":
            if main:
                c.prompt("gemini", typed(text_of(m.get("content"))), t)
        elif m.get("type") == "gemini":
            if main:
                c.said("gemini", text_of(m.get("content")), t)
            tok = m.get("tokens") or {}
            cached = tok.get("cached") or 0
            c.response("gemini", m.get("model"), t, input=(tok.get("input") or 0) - cached,
                       output=(tok.get("output") or 0) + (tok.get("thoughts") or 0), cache_read=cached,
                       key=("gemini", sess[1], m.get("id")))
            for tc in m.get("toolCalls") or []:
                c.tool("gemini", tc.get("name") or "?", t, key=("gemini", tc.get("id") or (m.get("id"), tc.get("name"))))


# ---------------------------------------------------------------------------- antigravity

def _varint(b, i):
    r = s = 0
    while True:
        x = b[i]; i += 1
        r |= (x & 0x7F) << s; s += 7
        if x < 0x80:
            return r, i


def pb(b):
    """minimal protobuf decode: {field: [values]}, ints for varints, bytes for everything else"""
    out, i = {}, 0
    try:
        while i < len(b):
            k, i = _varint(b, i)
            f, w = k >> 3, k & 7
            if w == 0:
                v, i = _varint(b, i)
            elif w == 2:
                n, i = _varint(b, i)
                v, i = b[i:i + n], i + n
            elif w == 1:
                v, i = b[i:i + 8], i + 8
            elif w == 5:
                v, i = b[i:i + 4], i + 4
            else:
                break
            out.setdefault(f, []).append(v)
    except IndexError:
        pass
    return out


def pb_get(b, *path):
    """follow nested fields, e.g. pb_get(meta, 4, 2) -> bytes of field 4.2"""
    for f in path:
        if not isinstance(b, (bytes, bytearray)):
            return None
        vals = pb(b).get(f)
        if not vals:
            return None
        b = vals[0]
    return b


def pb_str(b, *path):
    v = pb_get(b, *path)
    try:
        return v.decode() if isinstance(v, (bytes, bytearray)) else None
    except UnicodeDecodeError:
        return None


# antigravity step metadata: 1 created {1: secs}, 4 tool call {1: id, 2: name},
# 9 usage {2: input, 3: output, 5: cache read, 7: message id}; step type 14 is your input,
# with its text at payload 19.2; the model id sits in gen_metadata at 1.19
AGY_USER_STEP = 14


def agy_conversation(c, path, cid, proj):
    con = sqlite_ro(path)
    if not con:
        return False
    sess = ("antigravity", cid)
    try:
        model = None
        for (data,) in con.execute("select data from gen_metadata"):
            model = pb_str(data or b"", 1, 19) or model
        for st, md, payload in con.execute("select step_type, metadata, step_payload from steps"):
            md = md or b""
            secs = pb_get(md, 1, 1)
            if not isinstance(secs, int):
                continue
            t = dt.datetime.fromtimestamp(secs, dt.timezone.utc)
            c.activity("antigravity", sess, proj, t)
            tool = pb_str(md, 4, 2)
            if tool:
                c.tool("antigravity", tool, t, key=("antigravity", cid, pb_str(md, 4, 1) or secs))
            usage = pb_get(md, 9)
            if isinstance(usage, (bytes, bytearray)):
                u = pb(usage)
                num = lambda f: u.get(f, [0])[0] if isinstance(u.get(f, [0])[0], int) else 0
                inp, cr = num(2), num(5)
                if inp >= cr > 0:  # gemini-style: cached input counted inside input
                    inp -= cr
                c.response("antigravity", model, t, input=inp, output=num(3), cache_read=cr,
                           key=("antigravity", cid, pb_str(usage, 7) or pb_str(usage, 11) or secs))
            if st == AGY_USER_STEP:
                c.prompt("antigravity", typed(pb_str(payload or b"", 19, 2)), t)
        return True
    except sqlite3.Error:
        return False


def antigravity(c):
    root = env_dir("GEMINI_HOME", "~/.gemini")
    cli, ide = os.path.join(root, "antigravity-cli"), os.path.join(root, "antigravity")
    # conversation_summaries.db (shared by cli and ide) maps conversations to workspaces
    workspaces = {}
    for f in (os.path.join(cli, "conversation_summaries.db"), os.path.join(ide, "conversation_summaries.db")):
        con = sqlite_ro(f) if os.path.exists(f) else None
        try:
            for cid, uris in (con.execute("select conversation_id, workspace_uris from conversation_summaries") if con else []):
                try:
                    first = (json.loads(uris) or [None])[0]
                except (ValueError, TypeError):
                    first = None
                if first:
                    from urllib.parse import unquote, urlparse
                    workspaces[cid] = unquote(urlparse(first).path)
        except sqlite3.Error:
            pass
    done = set()
    # one sqlite file per conversation (always for the cli, sometimes for the ide)
    for f in glob.glob(os.path.join(cli, "conversations", "*.db")) + glob.glob(os.path.join(ide, "conversations", "*.db")):
        cid = os.path.basename(f)[:-3]
        if cid not in done and agy_conversation(c, f, cid, project_name(workspaces.get(cid)) or "antigravity"):
            done.add(cid)
    # the ide's .pb conversations are encrypted: activity comes from the times its
    # per-conversation artifact files were written (approximate, no tokens or tools)
    for f in glob.glob(os.path.join(ide, "conversations", "*.pb")):
        cid = os.path.basename(f)[:-3]
        if cid in done:
            continue
        stamps = [os.path.getmtime(f)]
        for p in glob.glob(os.path.join(ide, "brain", cid, "**", "*"), recursive=True):
            try:
                stamps.append(os.path.getmtime(p))
            except OSError:
                pass
        proj = project_name(workspaces.get(cid)) or "antigravity"
        for st in stamps:
            c.activity("antigravity", ("antigravity", cid), proj, epoch(st))


# ---------------------------------------------------------------------------- hermes

def hermes(c):
    db = os.path.join(env_dir("HERMES_HOME", "~/.hermes"), "state.db")
    if not os.path.exists(db):
        return
    con = sqlite_ro(db)
    if not con:
        return
    try:
        sessions = {}
        for sid, source, parent, model, cwd, started, inp, out, cr, cw, rsn, calls in con.execute(
                "select id, source, parent_session_id, model, cwd, started_at, input_tokens, output_tokens,"
                " cache_read_tokens, cache_write_tokens, reasoning_tokens, api_call_count from sessions"):
            main = not parent and source not in ("cron", "subagent")
            sessions[sid] = dict(main=main, proj=project_name(cwd) or "hermes", last=epoch(started), model=model,
                                 tok=(inp or 0, (out or 0) + (rsn or 0), cw or 0, cr or 0), calls=calls or 1)
        for sid, role, content, tool_calls, ts in con.execute(
                "select session_id, role, content, tool_calls, timestamp from messages order by timestamp"):
            s, t = sessions.get(sid), epoch(ts)
            if not s or t is None:
                continue
            s["last"] = t
            if s["main"]:
                c.activity("hermes", ("hermes", sid), s["proj"], t)
                if role == "user":
                    c.prompt("hermes", typed(content), t)
                elif role == "assistant":
                    c.said("hermes", content, t)
            if role == "assistant" and tool_calls:
                try:
                    for tc in json.loads(tool_calls):
                        name = (tc.get("function") or {}).get("name") or tc.get("name") or "?"
                        c.tool("hermes", name, t, key=("hermes", tc.get("id") or (sid, t, name)))
                except (ValueError, AttributeError, TypeError):
                    pass
        for s in sessions.values():  # token totals live on the session row
            if s["last"] and any(s["tok"]):
                i, o, cw, cr = s["tok"]
                c.response("hermes", (s["model"] or "").split("/")[-1] or None, s["last"],
                           input=i, output=o, cache_write=cw, cache_read=cr, n=s["calls"])
    except sqlite3.Error:
        pass


# ---------------------------------------------------------------------------- grok

QUERY_RE = re.compile(r"<user_query>\s*(.*?)\s*</user_query>", re.S)


def grok_units():
    root = os.path.join(env_dir("GROK_HOME", "~/.grok"), "sessions")
    for d in glob.glob(os.path.join(root, "*", "*", "")):
        d = d.rstrip(os.sep)
        files = [os.path.join(d, f) for f in ("events.jsonl", "chat_history.jsonl", "usage.json", "summary.json")]
        yield d, files, (d,)


def grok(c):
    for _, _, args in grok_units():
        grok_session(c, *args)


def grok_session(c, d):
    sid = os.path.basename(d)
    sess = ("grok", sid)
    cwd, kind = None, None
    try:
        summary = json.load(open(os.path.join(d, "summary.json"), encoding="utf-8"))
        cwd, kind = (summary.get("info") or {}).get("cwd"), summary.get("session_kind")
    except (OSError, ValueError, AttributeError):
        pass
    main = not (kind or "").startswith("subagent")
    if not cwd:
        from urllib.parse import unquote
        cwd = unquote(os.path.basename(os.path.dirname(d)))
    proj = project_name(cwd) or "grok"
    last, first_turn = None, None
    for e in jsonl(os.path.join(d, "events.jsonl")):
        t = iso(e.get("ts"))
        if t is None:
            continue
        last = t
        if main:
            c.activity("grok", sess, proj, t)
        if e.get("type") == "tool_started":
            c.tool("grok", e.get("tool_name") or "?", t)
        elif e.get("type") in ("turn_started",):
            first_turn = first_turn or t
    # prompts have no timestamps of their own; place them at the session's first turn
    for m in jsonl(os.path.join(d, "chat_history.jsonl")):
        if not main:
            break
        if m.get("type") == "assistant":
            c.said("grok", text_of(m.get("content")), first_turn or last)
        elif m.get("type") == "user":
            q = QUERY_RE.search(text_of(m.get("content")))
            if q:
                c.prompt("grok", typed(q.group(1)), first_turn or last)
    try:
        usage = json.load(open(os.path.join(d, "usage.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return
    turns = [u for u in usage.get("turns") or [] if iso(u.get("endedAt"))]
    if not turns and last:  # older files: one session total, placed at the last event
        turns = [dict(usage.get("session") or {}, endedAt=last.isoformat())]
    for u in turns:
        t = iso(u.get("endedAt"))
        for model, m in (u.get("modelUsage") or {u.get("primaryModelId") or "": u}).items():
            cached = m.get("cachedReadTokens") or 0
            c.response("grok", model or None, t, input=(m.get("inputTokens") or 0) - cached, output=m.get("outputTokens") or 0,
                       cache_write=m.get("cacheCreationTokens") or 0, cache_read=cached, n=m.get("modelCalls") or 1)


# ---------------------------------------------------------------------------- cursor

def cursor_db():
    return os.path.join(app_support("Cursor"), "User", "globalStorage", "state.vscdb")


def cursor_units():
    db = cursor_db()
    if os.path.exists(db):
        yield db, [db, db + "-wal"], (db,)


def cursor(c, db):
    """cursor ide chats: composer threads + one 'bubble' per message in cursorDiskKV.
    the file can be gigabytes, so only the needed fields come out, via sqlite's json functions."""
    con = sqlite_ro(db)
    if not con:
        return
    try:
        tb = tables(con)
        heads = {}
        if "composerHeaders" in tb:
            for cid, created, sub, v in con.execute("select composerId, createdAt, isSubagent, value from composerHeaders"):
                try:
                    uri = ((json.loads(v).get("workspaceIdentifier") or {}).get("uri") or {})
                except (ValueError, TypeError, AttributeError):
                    uri = {}
                heads[cid] = (bool(sub), project_name(uri.get("fsPath")) or "cursor")
        rows = con.execute(
            "select key, json_extract(value,'$.type'), json_extract(value,'$.createdAt'),"
            " json_extract(value,'$.tokenCount.inputTokens'), json_extract(value,'$.tokenCount.outputTokens'),"
            " json_extract(value,'$.modelInfo.modelName'), json_extract(value,'$.toolFormerData.name'),"
            " json_extract(value,'$.toolFormerData.toolCallId'), json_extract(value,'$.text')"
            " from cursorDiskKV where key like 'bubbleId:%' and json_valid(value)")
        for key, typ, created, inp, out, model, tool, call_id, text in rows:
            t = iso(created) if isinstance(created, str) else epoch(created)
            if t is None:
                continue
            _, cid, bid = (key.split(":") + ["", ""])[:3]
            sub, proj = heads.get(cid, (False, "cursor"))
            if not sub:
                c.activity("cursor", ("cursor", cid), proj, t)
            if typ == 1:
                if not sub:
                    c.prompt("cursor", typed(text), t)
                continue
            if not sub:
                c.said("cursor", text, t)
            if inp or out:
                c.response("cursor", None if model in (None, "default") else model, t, input=inp, output=out,
                           key=("cursor", bid))
            if tool:
                c.tool("cursor", tool, t, key=("cursor", call_id or bid))
    except sqlite3.Error as e:
        print(f"codewrapped: cursor: {e}", file=sys.stderr)


# big stores are read one unit (file or session folder) at a time, in parallel, and cached:
# key -> (units generator yielding (unit id, files whose size+mtime decide freshness, args), reader)
UNITS = {
    "claude": (claude_units, claude_file),
    "grok": (grok_units, grok_session),
    "cursor": (cursor_units, cursor),
}

SOURCES = {
    "claude": ("Claude Code", claude),
    "codex": ("Codex", codex),
    "gemini": ("Gemini CLI", gemini),
    "antigravity": ("Antigravity", antigravity),
    "opencode": ("OpenCode", opencode),
    "hermes": ("Hermes", hermes),
    "grok": ("Grok", grok),
    "cursor": ("Cursor", lambda c: [cursor(c, *a) for _, _, a in cursor_units()]),
    "claude-backfill": ("Claude Code", claude_backfill),
}
