"""codewrapped: terminal output. a red block-letter header, a progress bar while logs are
read, and a receipt that prints line by line. stdlib only; plain text when piped, when
NO_COLOR is set, or when the console can't draw block characters."""
import datetime as dt, math, os, sys, time

# 5-pixel-tall letters, drawn two pixel rows per text row with half blocks
GLYPHS = {
    "C": [".###", "#...", "#...", "#...", ".###"],
    "O": [".##.", "#..#", "#..#", "#..#", ".##."],
    "D": ["###.", "#..#", "#..#", "#..#", "###."],
    "E": ["####", "#...", "###.", "#...", "####"],
    "W": ["#...#", "#...#", "#.#.#", "#.#.#", ".#.#."],
    "R": ["###.", "#..#", "###.", "#.#.", "#..#"],
    "A": [".##.", "#..#", "####", "#..#", "#..#"],
    "P": ["###.", "#..#", "###.", "#...", "#..."],
}
# a receipt with a torn edge, three rows tall like the letters
ICON = ["┌───┐", "│ ≡ │", "└┴┴┴┘"]
ICON_ASCII = [".---.", "| = |", "'^^^'"]

RED, PAPER, DIM, BOLD, RESET = (217, 54, 43), (244, 240, 230), (111, 106, 96), "\033[1m", "\033[0m"


class Term:
    def __init__(self, stream=None, quiet=False):
        self.out = stream or sys.stdout
        self.quiet = quiet
        self.tty = self.out.isatty()
        self.color = self.tty and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb" and _enable_vt()
        self.truecolor = os.environ.get("COLORTERM") in ("truecolor", "24bit") or os.environ.get("WT_SESSION") or sys.platform == "darwin"
        try:
            "▀▄█▐═".encode(self.out.encoding or "ascii")
            self.blocks = True
        except (UnicodeEncodeError, LookupError):
            self.blocks = False

    def c(self, text, rgb=None, bold=False):
        if not self.color:
            return text
        code = ""
        if rgb:
            r, g, b = rgb
            code += f"\033[38;2;{r};{g};{b}m" if self.truecolor else f"\033[38;5;{_ansi256(r, g, b)}m"
        return code + (BOLD if bold else "") + text + RESET

    def say(self, line="", delay=0.0):
        print(line, file=self.out, flush=True)
        if delay and self.tty and not self.quiet:
            time.sleep(delay)

    # ------------------------------------------------------------------ header

    def header(self, version, sub):
        if self.quiet:
            return
        rows = _render("CODEWRAPPED", self.blocks)
        icon = ICON if self.blocks else ICON_ASCII
        self.say()
        for i, row in enumerate(rows):
            mark = self.c(icon[i][:2], PAPER) + self.c(icon[i][2], RED) + self.c(icon[i][3:], PAPER) if i == 1 else self.c(icon[i], PAPER)
            self.say("  " + mark + "  " + self.c(row, RED, bold=True))
        self.say("  " + " " * 7 + self.c(sub, DIM) + "  " + self.c(f"v{version}", DIM))
        self.say()

    # ------------------------------------------------------------------ progress

    def progress(self, done, total, label="reading logs"):
        if self.quiet or not self.tty or not total:
            return
        width = 28
        fill = round(width * done / total)
        full, empty = ("█", "░") if self.blocks else ("#", "-")
        bar = self.c(full * fill, RED) + self.c(empty * (width - fill), DIM)
        print(f"\r  {label} {bar} {done:,}/{total:,}", end="" if done < total else "\n", file=self.out, flush=True)

    def progress_clear(self):
        if not self.quiet and self.tty:
            print("\r" + " " * 70 + "\r", end="", file=self.out, flush=True)

    # ------------------------------------------------------------------ receipt

    def receipt(self, s, fmt_big, fmt_hours, roast_line=None, index=None, pngs=None, persona=None):
        W = 34
        d = 0.025  # seconds per printed line: a receipt printer, not a slideshow
        rule = self.c(("─" if self.blocks else "-") * W, DIM)
        dbl = self.c(("═" if self.blocks else "=") * W, DIM)

        def row(l, r, rgb=PAPER, bold=False):
            gap = max(1, W - len(l) - len(r))
            self.say("  " + self.c(l + " " * gap + r, rgb, bold), d)

        if not self.quiet:
            self.say()
        if self.quiet:
            self.say(f"{s.get('label')}: {s['active_hours']:,}h · {s['sessions']:,} sessions · {fmt_big(s['tokens']['total'])} tokens")
            if index:
                self.say(index)
            return
        self.say("  " + self.c(f"RECEIPT · {str(s.get('label', '')).upper()}", PAPER, bold=True), d)
        self.say("  " + rule, d)
        agents = [a for a in s.get("agents", []) if a["hours"] > 0]
        for a in agents[:4]:
            row(a["name"], f"{fmt_hours(a['hours'])} h")
        if len(agents) > 4:
            row(f"Other ({len(agents) - 4})", f"{fmt_hours(sum(a['hours'] for a in agents[4:]))} h")
        self.say("  " + rule, d)
        row("Tokens", fmt_big(s["tokens"]["total"]))
        row("Tool calls", fmt_big(s["tool_calls"]))
        row('Said "no"', f"{s['meme']['total']:,}")
        row("Streak", f"{s.get('longest_streak_days', 0)} days")
        self.say("  " + dbl, d)
        row("TOTAL", f"{fmt_hours(s['active_hours'])} HRS", RED, bold=True)
        spark = self.sparkline(s, W)
        if spark:
            self.say("  " + spark + "  " + self.c("← your days", DIM), d)
        if persona:
            self.say("  " + self.c("YOU ARE: ", DIM) + self.c(persona, RED, bold=True), d)
        if roast_line:
            for line in _wrap(f'"{roast_line}"', W + 12):
                self.say("  " + self.c(line, DIM), d)
        self.say()
        if pngs:
            n, folder = pngs
            self.say("  " + self.c(f"{n} PNG{'s' if n != 1 else ''}  ", DIM) + folder + os.sep)
        if index:
            self.say("  " + self.c("→ ", RED) + self.c("your wrap: ", PAPER) + index)

    def sparkline(self, s, width):
        hours = s.get("daily_hours") or {}
        r = s.get("range") or {}
        if not hours or not r.get("first_event"):
            return ""
        a = dt.date.fromisoformat((r.get("since") or r["first_event"])[:10])
        b = dt.date.fromisoformat(r["last_event"][:10])
        n = (b - a).days + 1
        if n <= 0:
            return ""
        streak = set()
        if s.get("longest_streak_end") and s.get("longest_streak_days", 0) > 1:
            end = dt.date.fromisoformat(s["longest_streak_end"])
            streak = {end - dt.timedelta(days=i) for i in range(s["longest_streak_days"])}
        per = max(1, math.ceil(n / width))
        levels = " ▁▂▃▄▅▆▇█" if self.blocks else " .:-=+*#%"
        buckets = []
        for i in range(0, n, per):
            days = [a + dt.timedelta(days=j) for j in range(i, min(n, i + per))]
            buckets.append((sum(hours.get(x.isoformat(), 0) for x in days), any(x in streak for x in days)))
        peak = max(v for v, _ in buckets) or 1
        out = ""
        for v, hot in buckets:
            ch = levels[0] if v <= 0 else levels[max(1, round(math.sqrt(v / peak) * (len(levels) - 1)))]
            out += self.c(ch, RED if hot else PAPER)
        return out


def _render(word, blocks):
    cols = []
    for ch in word:
        g = GLYPHS[ch]
        cols.append(g)
    pix = ["".join(g[r] + "." for g in cols) for r in range(5)] + ["." * (sum(len(g[0]) + 1 for g in cols))]
    rows = []
    for r in range(0, 6, 2):
        top, bot = pix[r], pix[r + 1]
        if blocks:
            rows.append("".join("█" if t == "#" and b == "#" else "▀" if t == "#" else "▄" if b == "#" else " "
                                for t, b in zip(top, bot)).rstrip())
        else:
            rows.append("".join("#" if t == "#" or b == "#" else " " for t, b in zip(top, bot)).rstrip())
    return rows


def _wrap(text, width):
    lines, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur); cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + ([cur] if cur else [])


def _ansi256(r, g, b):
    return 16 + 36 * round(r / 255 * 5) + 6 * round(g / 255 * 5) + round(b / 255 * 5)


def _enable_vt():
    """turn on ANSI escapes in the windows console (no-op elsewhere)"""
    if os.name != "nt":
        return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if not k.GetConsoleMode(h, ctypes.byref(mode)):
            return False
        return bool(k.SetConsoleMode(h, mode.value | 0x0004))
    except Exception:
        return False
