# codewrapped

![codewrapped](site/og.png)

**spotify wrapped for your coding agents.**

one command reads the local history of every coding agent on your machine and hands you the paperwork: a receipt for your year, a parking ticket for telling it "no" too many times, buzzword bingo, a developer-personality name badge, a formal complaint your agents filed against you, and a performance review that roasts you (and them). the roasts are ranked by what is most extreme about you, so your paperwork is not the next person's. it opens as a story in your browser, with PNGs ready to post.

reads **claude code, codex, cursor, gemini cli, antigravity, opencode, hermes and grok**. runs on macOS, Linux and Windows. nothing leaves your machine unless you post it.

[codewrapped.ai](https://codewrapped.ai)

## run it

```bash
uvx codewrapped-cli          # or: pipx run codewrapped-cli
```

no uv or pipx? the install script uses whichever you have, or falls back to your own python. it installs nothing permanent ([read it first](site/install.sh)):

```bash
curl -fsSL https://codewrapped.ai/install.sh | sh          # macOS, Linux
irm https://codewrapped.ai/install.ps1 | iex               # Windows PowerShell
```

or from source (python 3.9+, standard library only):

```bash
git clone https://github.com/mikestangdevs/codewrapped.git
cd codewrapped
python3 -m codewrapped
```

it reads this year's history, prints a receipt in your terminal, writes `./codewrapped-2026/` and opens your wrap in the browser.

```bash
codewrapped --year 2025              # another year (default: this one)
codewrapped --all                    # all time; or --since 7d / 365d / 2026-06-01
codewrapped --size story             # PNG size: portrait 1080×1350 (default), square 1080×1080, story 1080×1920
codewrapped --cards receipt,badge     # PNGs for only some cards (default: all)
codewrapped --only claude,codex      # read only some agents
codewrapped --redact-projects        # keep project names off every card and out of --json
codewrapped --serve                  # no screen (ssh, a server)? serve the page on :8765
codewrapped --json stats.json        # also save the numbers; --from-json re-renders them
codewrapped --no-open --no-png       # just write the folder
```

PNGs need a chromium-family browser (chrome, chromium, edge or brave, or one installed by `npx playwright install chromium`). without one the page still works and the PNGs are skipped. `CHROME=/path/to/browser` picks one explicitly.

## the paperwork

fourteen forms, each in all three sizes:

| card | what it is |
| --- | --- |
| `receipt` | your year itemized: hours per agent, tokens, tool calls, a barcode of your days |
| `badge` | "HELLO my name is": your developer personality (the night shift, the micromanager, the cowboy, the founder, the backseat driver, the middle manager, ...) |
| `leaderboard` | employee rankings on the break-room board: your agents ranked by hours |
| `timecard` | punch time card: hours per agent per week, overtime circled |
| `schedule` | weekly shift schedule: when you actually work, weekday × hour |
| `certificate` | employee of the year: your top agent, signed "you (reluctantly)" |
| `models` | the time card again, by model |
| `bingo` | buzzword bingo: what you typed vs what your agents said |
| `citation` | parking ticket: excessive negation, shouting in caps, operating after hours |
| `invoice` | from agents & associates llp. total due: your dignity |
| `casefiles` | your top projects as manila case folders |
| `incident` | incident report for your longest session. root cause: you |
| `complaint` | the grievance your agents filed against you. status: denied, by you |
| `review` | performance review: findings about you, then about your agents |

## how it counts

- **hours**: time an agent was active. inside a session, events up to 30 minutes apart count as one stretch. stretches from parallel sessions and parallel agents are merged, so nothing is counted twice. it's agent time, not keyboard time.
- **sessions**: one per top-level session. subagents add tokens and tool calls, not sessions or hours.
- **tokens**: input + output + cache write + cache read, once per response. agents that count cached input inside input (codex, gemini, grok) are split so nothing is counted twice. cache reads are usually most of it.
- **tool calls**: by name, with the common ones folded together across agents (`exec_command`, `run_terminal_cmd`, `shell` → Bash).
- **streak**: most consecutive days with any activity.
- **the "no" counter**: whole-word `no`, `nope`, `stop`, `wtf`, `wrong`, `ugh`, `bruh` in prompts you typed (not tool output, slash commands or injected context), in prompts up to 280 characters. longer ones are usually pasted logs.
- **buzzwords**: about 25 terms from [buzzcheck](https://github.com/mikestangdevs/lab/tree/main/experiments/2026-12-07-buzzcheck) (agentic, harness, 10x, seamless, ...), in your prompts and in what the agents wrote back.
- **slang**: "lgtm", "ship it", "bro", "just", "still broken", "same error", "try again", prompts that are only "continue", and a few more, counted the same way as the "no"s. prompts under 15 characters are counted too.
- **how you talk to it**: counts of about 25 more phrases in the same short prompts: "don't", "I told you", "why did you", "think harder", "revert", "prod", "push to main", "MVP", "quick", "for now", "scale", launch/MRR words, swearing and insults (as two totals, never the words), and whether you ever mention tests. the list is `SLANG` in `codewrapped/stats.py`.
- **how it talks to you**: counts of the agent's house phrases in its replies: "I see the issue", "this should work now", "production-ready", "comprehensive", "successfully", "all tests pass", "Great question", placeholders, summaries, celebration emoji. the list is `TICS` in `codewrapped/stats.py`.
- **dated facts**: your latest prompt of the night (before 5am), the day you sent the most prompts, prompts sent on a few holidays, and the length of your longest prompt. times and counts only.
- **parallel sessions**: the most sessions you had going at once, and the hours with three or more.
- **titles**: the -maxxing titles your numbers earn (tokenmaxxing, parallelmaxxing, marathonmaxxing, ragemaxxing, foundermaxxing, nightmaxxing, ...), from `titles()` in `codewrapped/roast.py`.
- **personality**: whichever of two dozen traits you overdo most, each scored by how far past normal you are (`codewrapped/forms_b.py`).
- **the roast**: rule-picked lines over the same numbers (`codewrapped/roast.py`), ranked by how extreme you are on each, in a phrasing seeded from your own history, so two people rarely get the same paperwork. plus the agent's verbal tics ("you're absolutely right", apologies, "let me").

## where it looks

paths are the same on every OS, under your home folder. the environment variables in parentheses point codewrapped somewhere else.

| agent | reads | notes |
| --- | --- | --- |
| claude code | `~/.claude/projects` (`$CLAUDE_CONFIG_DIR`), claude desktop's agent-mode sessions | sessions whose transcripts were pruned are backfilled from `~/.claude/history.jsonl` |
| codex | `~/.codex/sessions`, `archived_sessions`, `state_*.sqlite`, `thread_history_*.sqlite` (`$CODEX_HOME`) | threads that only exist in sqlite have one token total, no input/output split |
| cursor | `Cursor/User/globalStorage/state.vscdb` in your app-data folder | ide chats |
| gemini cli | `~/.gemini/tmp/*/chats` (`$GEMINI_HOME`) | automated `headless-*` runs are skipped |
| antigravity | `~/.gemini/antigravity-cli`, `~/.gemini/antigravity` | ide conversations are stored encrypted; for those, time is estimated from when their artifacts were written, with no tokens or tools |
| opencode | `~/.local/share/opencode` (`$XDG_DATA_HOME`) | |
| hermes | `~/.hermes/state.db` (`$HERMES_HOME`) | cron sessions add tokens and tools, not hours |
| grok | `~/.grok/sessions` (`$GROK_HOME`) | |

an agent that isn't installed is skipped. a store that fails to parse is skipped with a warning, not a crash.

## speed and the cache

logs are read in parallel, and each file's summary is cached in `~/.cache/codewrapped`. the first run on a heavy year (about 20 GB of logs) takes around 30 seconds; after that only new or changed files are read and a rerun takes a few seconds.

the cache is also an archive. agents prune their own history (claude code deletes transcripts after about 30 days by default), so once codewrapped has read a file, it keeps counting after the file is gone. run it now and then and your wrap only grows. the cache holds counts and timestamps, never message text. delete the folder to forget it.

when a release starts counting something new (0.2.7 did), the first run after upgrading re-reads every log still on disk. files that are already gone keep their old counts, without the new ones.

## privacy

- reads local files only, read-only. the cli makes no network calls and has no telemetry.
- no message text survives the read: prompts and replies are reduced to counts on the spot.
- posting from your wrap page copies the card to your clipboard (or opens the system share sheet on phones and safari); you paste it into the post. nothing is uploaded.
- project folder names appear on the case files, incident report and parking ticket, and can appear in a roast line on the review, the complaint or the receipt. `--redact-projects` keeps them off.
- swearing and insults are kept as two totals. which words, and what they were about, are not kept.

## development

```bash
python3 -m unittest discover -s tests     # fake histories for every agent, through the real cli
python3 site/build_cards.py [--png]       # rebuild the landing page's sample cards (and og.png)
```

ci runs the tests on macOS, Linux and Windows with python 3.9 and 3.13.

| path | what |
| --- | --- |
| `codewrapped/sources.py` | one reader per agent |
| `codewrapped/stats.py` | collect, cache and summarize (`python3 -m codewrapped.stats` prints the json) |
| `codewrapped/card.py`, `forms_a.py`, `forms_b.py`, `forms_c.py` | the cards, as html |
| `codewrapped/view.py` | the card registry, the output folder, png rendering |
| `codewrapped/roast.py`, `term.py`, `cli.py` | roasts, terminal output, the command |
| `codewrapped/assets/` | the story page and the player it shares with the site |
| `codewrapped/logos.py` | a small mark per agent, used on the cards and in the story |
| `site/` | codewrapped.ai, a static page built from `site/fake.json` (made-up data) |

**adding an agent**: write a reader in `sources.py` that calls `c.activity`, `c.response`, `c.tool`, `c.prompt` and `c.said` (see the existing ones), register it in `SOURCES` (or `UNITS` if its history is many files worth caching one by one), and add a fake history for it to `tests/test_smoke.py`.

**adding a roast**: one `add(...)` (or `say(...)` for a phrase count) in `ranked()` in `roast.py`: a key, who it is about, how good the joke is (0 to 100), how extreme the person is (0 to 1, from `lvl` or `lin`), the headline number, and three phrasings. if it needs a new count, add the phrase to `SLANG` or `TICS` in `stats.py` and bump `CACHE_VERSION`.

**adding a card**: a function `(stats, size, demo, redact) -> html` in a forms module, listed in that module's `CARDS` and in `view.CARD_META`.

changes per release are in [CHANGELOG.md](CHANGELOG.md).

## credits

streak and busiest-day logic is ported from [git-wrapped](https://github.com/gabriel-pineda/git-wrapped-api) (MIT, see `LICENSE-upstream-git-wrapped`), which was the inspiration. agent marks for cursor, gemini and opencode are from [simple icons](https://simpleicons.org) (CC0); the trademarks belong to their owners. not affiliated with spotify or any agent vendor.

## license

MIT
