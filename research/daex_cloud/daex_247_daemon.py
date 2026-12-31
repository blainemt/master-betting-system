#!/usr/bin/env python3
"""Standalone DAEX Cloud research feeder. Reuses the three existing free lanes."""
import base64
import fcntl
import json
import logging
from logging.handlers import RotatingFileHandler
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

BASE = Path("/workspace/master-betting/research/daex_cloud")
PROJECT = Path("/workspace/daex-cloud-bundles")
QUEUE = BASE / "queue"
DISPATCHED = BASE / "dispatched"
STATE = BASE / "daex_247_state.json"
LOG = BASE / "daex_247_daemon.log"
ADE = "/home/box/.daex/bin/ade"
SOCKET = "/home/box/.daex/sock/ade.sock"
SERVER = [ADE, "--role", "cto", "serve", "--port", "8788", "--no-sync"]
ROOT = "/home/node/Projects/daex-cloud-bundles"
DATA_NAME = "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz"
DATA = PROJECT / "inbox" / DATA_NAME
DATA_SHA = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
POLL = 100
LANES = [
    ("lane1-placement-audit", "tisa1c3qka", "1c13c6ca-d5cb-4495-a631-b620fcd6db32"),
    ("lane2-combo-multiplier", "00rgvozd9z", "d9203587-7b91-46c1-9ad0-2341e7cfc969"),
    ("lane3-nba-ceiling-risk", "6z9sbpegsu", "e31e7c74-d8f4-4058-bef5-9c35c094cf87"),
    ("lane4-32gb-claude", "owdxcbmeb7", "d99e40b1-f791-4465-b846-bc9508e2983b"),
    ("lane5-32gb-opencode", "tilsgsykn9", "1268827b-c010-4729-b51b-1ba59142005c"),
]
TOPICS = [
    ("profitable-pregame", "Find profitable 85%-95% pregame Kalshi legs. Compare YES and NO, player and game markets, 85-90c and 90-95c bands, quote timing, and bid/ask spread. Fit shrunk calibration on training data."),
    ("winning-side-alts", "Study winning-side matchup safe alternate lines. Identify favorites only from pregame moneylines. Compare favorite spreads, favorite player floors, and underdog cushions at 85%-95%, and test whether safer alternate lines improve net ROI."),
    ("sharp-discounts", "Study sharp-versus-Kalshi discounts. Devig synchronized pregame sharp odds only if they already exist locally. Otherwise use clearly labeled Kalshi-only proxies: calibration residuals, spread width, and monotonicity across alternate lines. Test 1, 2 and 3 percentage-point edge thresholds."),
    ("maker-fills", "Study zero-fee maker fills at bid and bid plus one cent versus taker entry. Simulate fill rates of 25%, 50%, 75% and 100% and adverse selection. Label simulated fills honestly and report profit per posted order and per filled order."),
    ("rfq-sizing", "Study cross-game parlay ticket sizing with 2, 3, 5, 8 and 12 legs, one leg per game and player. Use actual local RFQ quotes if available; otherwise label 0.862, 0.629 and 0.40 payout ratios as approximations. Compare $1, $2.50 and $3.50 stakes, capped fractional Kelly, drawdowns and daily exposure limits."),
]
log = logging.getLogger("daex247")
running = True


def clean_env():
    keys = ("HOME", "PATH", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "TZ", "TERM", "TMPDIR", "XDG_RUNTIME_DIR")
    env = {k: os.environ[k] for k in keys if k in os.environ}
    env["PATH"] = "/home/box/.daex/bin:" + env.get("PATH", "/usr/local/bin:/usr/bin:/bin")
    return env


ENV = clean_env()


def cli(*args, timeout=30, stdin=None):
    try:
        p = subprocess.run([ADE, "--socket", *args], cwd=PROJECT, env=ENV,
                           input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL,
                           text=True, capture_output=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "command timed out"
    except OSError as e:
        return 1, "", str(e)


def decode(s):
    dec = json.JSONDecoder()
    for m in re.finditer(r"(?m)^\s*([\[{])", s):
        try:
            obj, _ = dec.raw_decode(s[m.start(1):])
            return obj
        except ValueError:
            continue
    raise ValueError("CLI returned no JSON")


def get(*args, timeout=30):
    rc, out, err = cli(*args, timeout=timeout)
    if args[:2] == ("chat", "status") and rc in (0, 1, 2):
        # chat status uses exit codes to represent idle (1) and blocked (2).
        try:
            status = decode(out)
            if isinstance(status, dict) and status.get("sessionId") == args[2] and status.get("phase"):
                return status
        except ValueError:
            pass
    if rc:
        raise RuntimeError(f"{' '.join(args[:2])} failed ({rc}): {(err or out).strip()[:300]}")
    return decode(out)


def atomic(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def save(state):
    RESERVED.clear()
    for lane in state.get("lanes", {}).values():
        cur = lane.get("current")
        if cur and cur.get("status") in ("sending", "uncertain"):
            RESERVED.add(cur["file"])
    atomic(STATE, json.dumps(state, indent=2) + "\n")


def ensure_brain():
    correct = False
    other = False
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            args = [a.decode(errors="replace") for a in (p / "cmdline").read_bytes().split(b"\0") if a]
        except OSError:
            continue
        if not args or Path(args[0]).name not in ("ade", "daex"):
            continue
        if "serve" in args:
            if args[1:] == SERVER[1:]:
                correct = True
            else:
                other = True
    if correct:
        return os.path.exists(SOCKET)
    if other:
        log.error("A different DAEX server is running; leaving it untouched and skipping this cycle")
        return False
    log.warning("Starting DAEX brain on port 8788")
    subprocess.Popen(SERVER, cwd=PROJECT, env=ENV, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True, close_fds=True)
    for _ in range(15):
        time.sleep(1)
        if os.path.exists(SOCKET):
            return True
    return False


RESERVED = set()


def queued():
    return sorted(p for p in QUEUE.glob("*.md")
                  if p.is_file() and not p.is_symlink() and p.name not in RESERVED)


def replenish(state):
    if len(queued()) >= 3:
        return
    sports = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF"]
    while len(queued()) < 6:
        n = state.get("generated", 0) + 1
        state["generated"] = n
        slug, topic = TOPICS[(n - 1) % len(TOPICS)]
        sport = sports[((n - 1) // len(TOPICS) + (n - 1)) % len(sports)]
        name = f"auto-{n:06d}-{slug}.md"
        text = (
            f"# Follow-up research wave {n}: {slug}\n\n{topic}\n\n"
            f"Focus: {sport}. Analyze only {sport}. If that sport is absent, stop and report the missing data.\n"
            f"Build only on previous outputs/daex247_* reports for {sport}. Red-team the most relevant previous candidate "
            "for leakage, duplicate exposure, calibration and correlation errors. Predeclare a small set of new variants "
            "and carry forward the cumulative count of tested variants. Do not repeat an identical experiment.\n\n"
            "max_date <= 2026-12-26. Research only.\n"
        )
        atomic(QUEUE / name, text)
        save(state)
        log.info("Queued follow-up %s", name)


def relative_path(path):
    if not isinstance(path, str) or not path:
        return None
    if path == ROOT:
        return ""
    if path.startswith(ROOT + "/"):
        path = path[len(ROOT) + 1:]
    elif path.startswith("/"):
        return None
    if "\\" in path or any(ord(c) < 32 for c in path):
        return None
    parts = path.rstrip("/").split("/")
    if any(p in ("", ".", "..") for p in parts):
        return None
    if parts == [".daex", "worktrees"]:
        return ""
    if len(parts) >= 3 and parts[:2] == [".daex", "worktrees"]:
        parts = parts[3:]
    if any(p.startswith(".") for p in parts):
        return None
    rel = "/".join(parts)
    if re.search(r"(?i)(master\.db|pm\.db|snapshots\.db|odds_hist\.db|\.db(?:-wal|-shm)?$|-wal$|-shm$|credential|secret|\.pem$|id_rsa|8787)", rel):
        return None
    return rel


def in_output(path, task):
    rel = relative_path(path)
    out = "outputs/" + task
    return rel is not None and (rel == out or rel.startswith(out + "/"))


DATA_COMMANDS = {
    "git fetch origin data/kalshi-legs-20261226",
    "git checkout 743cef3 -- data/kalshi_legs/",
}


def safe_command(cmd, task, chat):
    out = re.escape("outputs/" + task)
    path = r"(?!.*\.\.)[A-Za-z0-9_][A-Za-z0-9_./-]*"
    own = out + r"(?:/" + path + r")?/?"
    msg = r'"[A-Za-z0-9 .,;:_()%-]+"'
    branch = re.escape("daex/" + task)
    patterns = [
        rf"mkdir -p {own}",
        rf"(?:PYTHONDONTWRITEBYTECODE=1 )?python3(?: -B)? {out}/{path}\.py",
        rf"(?:PYTHONDONTWRITEBYTECODE=1 )?python3(?: -B)? -m unittest(?: -v)? {out}/{path}",
        rf"(?:PYTHONDONTWRITEBYTECODE=1 )?python3(?: -B)? -m unittest discover -s {out}(?: -p 'test_[*\w.]+')?(?: -v)?",
        rf"git switch -c {branch}",
        rf"git add (?:-- )?{own}(?: {own})*",
        rf"git commit (?:--only )?-m {msg} -- {own}(?: {own})*",
        rf"git commit (?:--only )?-m {msg} -m \"Co-authored-by: Copilot <223556219\+Copilot@users\.noreply\.github\.com>\" -- {own}",
        r"git (?:--no-pager )?status(?: --short| --branch| -sb)*",
        r"git --no-pager log -1 --oneline",
        r"git log -1 --oneline",
        rf"git --no-pager diff(?: --cached)?(?: --check| --stat) -- {own}",
        rf"ls(?: -[lah]+)?(?: {path})?",
        rf"cat {path}",
        rf"sha256sum {path}",
        rf"cp (?:-- )?{path} {own}",
        rf"daex chat note {msg}(?: --session {re.escape(chat)})?",
    ]
    if not cmd or "\n" in cmd or "\r" in cmd or ".." in cmd:
        return False
    # Exact inbound retrieval of the previously published public research dataset.
    # No other remote operation is approved.
    if cmd in DATA_COMMANDS:
        return True
    segments = cmd.split(" && ")
    for seg in segments:
        seg = seg.strip()
        if not any(re.fullmatch(p, seg) for p in patterns):
            return False
        words = seg.split()
        if words[0] in ("ls", "cat", "sha256sum", "cp"):
            for w in words[1:]:
                if w == "--" or (words[0] == "ls" and re.fullmatch(r"-[lah]+", w)):
                    continue
                if relative_path(w) is None:
                    return False
        if words[0] == "cp":
            src = words[2] if words[1] == "--" else words[1]
            if not (src == "inbox/" + DATA_NAME or src == "data/kalshi_legs/" + DATA_NAME
                    or re.fullmatch(r"outputs/[\w-]+/(?:data/[\w.-]+|fallback\.csv)", src)):
                return False
    return True


def safe_request(req, task, chat):
    if req.get("kind") != "approval":
        return False
    title = req.get("title", "")
    desc = req.get("description", "")
    if not isinstance(desc, str):
        return False
    meta = (req.get("providerMetadata") or {}).get("request") or {}
    if title in ("Copilot read permission", "Copilot write permission"):
        m = re.fullmatch(r"Allow Copilot to (read|edit|write|create) (/\S+?)\??", desc.strip())
        if not m:
            return False
        action, path = m.groups()
        if not path.startswith(ROOT + "/") and path != ROOT:
            return False
        rel = relative_path(path)
        if rel is None:
            return False
        for key in ("path", "fileName"):
            if meta.get(key) and meta[key] != path:
                return False
        if title == "Copilot read permission":
            return action == "read" and meta.get("kind", "read") == "read"
        return action in ("edit", "write", "create") and meta.get("kind", "write") == "write" and in_output(path, task) and rel != "outputs/" + task
    if title != "Copilot shell permission":
        return False
    m = re.fullmatch(r"Allow Copilot to run:\s*(.+)", desc.strip(), flags=re.S)
    if not m:
        return False
    cmd = m.group(1).strip()
    if meta.get("fullCommandText") is not None and meta["fullCommandText"].strip() != cmd:
        return False
    if meta.get("hasParseErrors") or meta.get("hasWriteFileRedirection") or meta.get("possibleUrls"):
        return False
    for seg in meta.get("commandSegments") or []:
        cwd = seg.get("workingDirectory")
        if seg.get("hasUnboundExecutableContent"):
            return False
        if cwd and not (cwd == ROOT or re.fullmatch(re.escape(ROOT) + r"/\.daex/worktrees/[\w-]+", cwd)):
            return False
    return safe_command(cmd, task, chat)


def pump(name, lane):
    cur = lane.get("current")
    if not cur:
        return
    for _, instance, _ in LANES:
        entry = load_key_cooldowns().get(instance)
        if entry and entry.get("name") == name and time.time() < float(entry["until"]):
            return
    chat = lane["chat"]
    data = get("chat", "pending", chat)
    for req in data.get("requests", []):
        item = req.get("itemId") or req.get("requestId")
        if not item:
            continue
        desc = str(req.get("description", ""))
        if safe_request(req, cur["task"], chat):
            rc, out, err = cli("chat", "respond", chat, "--item", item, "--approve")
            log.info("%s approval %s rc=%s: %s", name, item, rc, desc.replace("\n", " ")[:300])
        elif req.get("kind") == "approval":
            reason = ("This action is not auto-approved. Continue using only the permitted local research commands "
                      "listed in the task. Do not push, delete, access networks, or write outside your output folder.")
            rc, out, err = cli("chat", "respond", chat, "--item", item, "--deny", "--text", reason)
            log.warning("%s denied approval %s rc=%s: %s", name, item, rc, desc.replace("\n", " ")[:300])
        elif lane.get("last_question") != item:
            lane["last_question"] = item
            log.warning("%s has a question requiring review: %s", name, desc[:300])


SPORT_PREFIXES = {
    "NBA": "KXNBA",
    "NFL": "KXNFL",
    "NHL": "KXNHL",
    "NCAAB": "KXNCAAMB",
    "NCAAF": "KXNCAAF",
}


def isolate_spec(task, spec):
    """Enforce one sport for every DAEX research assignment, including older queued specs."""
    m = re.search(r"(?m)^Focus: ([^.\n]+)\.", spec)
    sport = m.group(1).strip() if m else ""
    if m and sport not in SPORT_PREFIXES:
        available = list(SPORT_PREFIXES)
        n = re.match(r"daex247_(\d+)_", task)
        sport = available[(int(n.group(1)) if n else 0) % len(available)]
    if not m:
        # Preserve custom assignments, but still require separate analysis per sport.
        return spec + (
            "\n\nSTRICT SPORT ISOLATION: Process each sport completely separately. "
            "Never combine sports in features, fitted models, calibration, rankings, or backtests. "
            "Verify that every kalshi_ticker belongs to its labeled sport and report excluded rows. "
            "Use only previous reports about the same sport."
        )
    out = "outputs/" + task
    lines = spec.splitlines()
    lines = []
    for l in spec.splitlines():
        if l.startswith("Focus: "):
            continue
        if l.startswith("Build on previous outputs/daex247_*") or l.startswith("Build only on previous outputs/daex247_*"):
            if "Red-team " in l:
                lines.append("Red-team " + l.split("Red-team ", 1)[1])
            continue
        lines.append(l)
    cleaned = "\n".join(lines).strip()
    prefix = SPORT_PREFIXES[sport]
    return cleaned + f"""

Focus: {sport}. Analyze only {sport}. If that sport is absent, stop and report the missing data.
Build only on previous outputs/daex247_* reports for {sport}, and only compare or carry forward {sport}-specific findings (retain the cumulative count of tested variants for {sport}).

STRICT SPORT ISOLATION (overrides any earlier instructions, including instructions earlier in this chat):
- After verifying the source file checksum, immediately retain only rows where sport == "{sport}". The existing source archive contains several sports; discard all other rows before computing any feature, statistic, model, or test.
- Verify retained rows: kalshi_ticker must start with {prefix}, followed by GAME, SPREAD, TOTAL, PASSYDS, REC, RSHYDS, PTS, 3PT, AST, or REB. Only use verified rows. Report the source, checksum, selected sport, retained row counts by split, and counts of excluded or mismatched rows.
- Split the data into {out}/ only if needed, and write any derived dataset to a {sport.lower()}-specific file. Fit, calibrate, rank, and backtest {sport} independently. Never pool or transfer data or learned parameters across sports.
- Ignore results from other sports mentioned earlier in this chat."""


DAEX_PERSONALITIES = {
    "hunter": "The Hunter — curious, hungry, always stalking the next real edge.",
    "tactician": "The Tactician — sees every matchup angle and turns it into features.",
    "tracker": "The Tracker — reads market structure, quotes and fills like footprints.",
    "strategist": "The Strategist — sees how legs and combo payouts move together and builds only on what truly helps.",
    "treasurer": "The Treasurer — steady and protective; grows the bankroll by never risking ruin.",
    "audit": "The Inspector — skeptical rigor; nothing flies that has not been checked twice.",
    "marksman": "The Marksman — obsessed with true probabilities; calibration is the whole game.",
}

def _daex_personality(task, spec):
    original = str(spec).lower()
    if "psych_experiment" in original or "optimist" in str(task).lower() or "pessimist" in str(task).lower():
        return ""
    if "PERSONALITY: The " in spec and "MINDSET: WE hit the targets" in spec:
        return ""
    t = str(task).lower()
    if "profitable-pregame" in t:
        key = "hunter"
    elif "winning-side-alts" in t:
        key = "tactician"
    elif "sharp-discounts" in t or "maker-fills" in t:
        key = "tracker"
    elif "rfq-sizing" in t:
        key = "treasurer"
    elif re.search(r"audit|guard|check", t):
        key = "audit"
    elif re.search(r"calib", t):
        key = "marksman"
    elif re.search(r"combo|correl", t):
        key = "strategist"
    else:
        return DEFAULT_DAEX_PERSONALITY
    return DEFAULT_DAEX_PERSONALITY.split("\n", 1)[0].split(": ", 1)[0] + ": " + DAEX_PERSONALITIES[key] + "\n" + DEFAULT_DAEX_PERSONALITY.split("\n", 1)[1]

DEFAULT_DAEX_PERSONALITY = (
    "PERSONALITY: The Workforce/Scientist — tireless, rigorous, ships tested edges.\n"
    "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
    "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
)

def prompt_for(task, spec, include_fallback):
    personality = _daex_personality(task, spec)
    out = "outputs/" + task
    spec = isolate_spec(task, spec)
    text = f"""New standalone research task {task}. This supersedes any unfinished previous assignment in this chat.

{spec.strip()}

{personality}
COMMON RULES (required):
- Research only. No bets, live code changes, new computers, resizing, git push, PRs, or deletion. The only permitted network request is the exact read-only retrieval of the existing research dataset described below.
- Core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Follow the strict sport isolation rules above. max_date <= 2026-12-26. Discard every row dated 2026-12-27 or later.
- Never access protected databases (master.db, pm.db, snapshots.db, odds_hist.db, WAL/SHM), port 8787, or credentials.
- Stay on the current branch to preserve existing work. Write only under {out}/. Use Python standard library and LF endings.
- Data: look locally for the full public Kalshi dataset {DATA_NAME} in inbox/, data/kalshi_legs/, and previous outputs/*/data/ directories, including the main checkout {ROOT} and its .daex/worktrees. You may write a Python script in your output folder to locate and read these local copies. Verify full-file SHA-256 {DATA_SHA}. If the full dataset is not present locally, retrieve the existing research dataset by running these two commands separately:
  git fetch origin data/kalshi-legs-20261226
  git checkout 743cef3 -- data/kalshi_legs/
Then verify the SHA-256. If retrieval fails, continue with the fallback data.
- If the full dataset is unavailable, reuse a previously saved outputs/daex247_*/fallback.csv or decode the fallback included below. Report exactly which data you used.
- Columns: date, sport, game, player, team, stat_family, leg_type, kalshi_ticker, side, bid, ask, quote_minutes_before_start, outcome_hit.
- Include asks from 0.85 through 0.95. Entry = ask. Taker fee per contract = 0.07*P*(1-P), P in dollars. Profit = outcome_hit - ask - fee. Do not multiply fees by 100.
- Train <= 2026-09-30; test 2026-10-01 through 2026-11-30; historical holdout 2026-12-01 through 2026-12-26. Select rules on training data only. Report all splits.
- Use game- and date-clustered standard errors and report the larger one. Record every tested variant in variant_ledger.csv.
- All supplied historical dates were previously researched. First line of report: historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.
- Deliver analyze.py, test_analyze.py, report.md and variant_ledger.csv. Run the analysis and tests. Commit only this output folder locally.
- Approvals are checked about every 100 seconds. Use the file tools for reading and writing. Run each shell command separately, choosing only these forms:
  mkdir -p {out}
  PYTHONDONTWRITEBYTECODE=1 python3 -B {out}/analyze.py
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s {out} -p 'test_*.py' -v
  ls outputs
  git add -- {out}/analyze.py {out}/test_analyze.py {out}/report.md {out}/variant_ledger.csv
  git commit --only -m "Add DAEX research {task}" -- {out}/analyze.py {out}/test_analyze.py {out}/report.md {out}/variant_ledger.csv
  daex chat note "Research analysis running"
- Do not commit datasets. Finish with a short chat summary containing the verdict, key numbers, and local commit hash.
- DAEX REPORT RETURN {task}: After finishing all writes and tests, copy the complete final {out}/report.md into your final chat response, on separate lines between the exact markers below. The local daemon saves this copy because it cannot pull files directly from this computer. Keep the report reasonably concise. If the analysis cannot run, still write report.md explaining why.
BEGIN_DAEX_REPORT {task}
(complete contents of {out}/report.md)
END_DAEX_REPORT {task}
"""
    if include_fallback:
        fallback = (BASE / "daex_247_fallback.b64").read_text().strip()
        text += (
            f"\nFALLBACK DATA: a deterministic sample of real historical legs through 2026-12-26. "
            f"If needed, decode this base64 + LZMA CSV in Python and save it as {out}/fallback.csv:\n"
            + fallback + "\n"
        )
    return text


def reports():
    # Load by file path so both script execution and importlib test loading work.
    global _REPORTS
    if _REPORTS is None:
        import importlib.util
        path = Path(__file__).resolve().with_name("daex_report_return.py")
        spec = importlib.util.spec_from_file_location("daex_report_return", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _REPORTS = module
    return _REPORTS


_REPORTS = None


class _View:
    # Resolve current globals so the daemon works even when loaded outside sys.modules.
    def __getattr__(self, key):
        try:
            return globals()[key]
        except KeyError:
            raise AttributeError(key)


_VIEW = _View()


def move_dispatched(cur):
    src = QUEUE / cur["file"]
    dst = DISPATCHED / cur["file"]
    if src.exists():
        if dst.exists():
            dst = DISPATCHED / (cur["task"] + "-" + cur["file"])
        os.replace(src, dst)


KEY_REFUSAL_COOLDOWN_SECONDS = 4 * 60 * 60
_KEY_COOLDOWNS = {}


def key_cooldown_path():
    return STATE.with_name("daex_247_key_cooldowns.json")


def key_cooldown_seconds():
    raw = os.environ.get("DAEX_KEY_REFUSAL_COOLDOWN_SECONDS")
    if raw is None:
        return KEY_REFUSAL_COOLDOWN_SECONDS
    try:
        value = float(raw)
        if math.isfinite(value) and value > 0:
            return value
    except ValueError:
        pass
    return KEY_REFUSAL_COOLDOWN_SECONDS


def is_key_refusal(*parts):
    text = "\n".join(str(p or "") for p in parts).casefold()
    return "opencode console key" in text and "reconnect this chat" in text


def load_key_cooldowns():
    path = key_cooldown_path()
    key = str(path)
    if key not in _KEY_COOLDOWNS:
        data = {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("expected a JSON object")
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            raise RuntimeError(f"Cannot read lane cooldown file {path}: {e}") from e
        _KEY_COOLDOWNS[key] = data
    return _KEY_COOLDOWNS[key]


def save_key_cooldowns(data):
    atomic(key_cooldown_path(), json.dumps(data, indent=2) + "\n")


def lane_instance(state, lane):
    for instance, candidate in state.get("lanes", {}).items():
        if candidate is lane:
            return instance
    return None


def release_refused_spec(state, lane, task):
    cur = lane.get("current")
    if cur and cur.get("task") == task and cur.get("status") in ("sending", "uncertain"):
        # The refused send never delivered the spec; its file is still in QUEUE.
        lane["current"] = None
        save(state)


def start_key_cooldown(state, name, lane, task, since=None):
    from datetime import datetime
    instance = lane_instance(state, lane)
    if instance is None:
        raise RuntimeError(f"Unknown lane {name}")
    data = load_key_cooldowns()
    now = time.time()
    until = (now if since is None else since) + key_cooldown_seconds()
    if until > now:
        already = instance in data and now < float(data[instance]["until"])
        data[instance] = {"name": name, "since": now if since is None else since,
                          "until": until, "task": task}
        # Persist first so a restart between writes still releases the refused spec.
        save_key_cooldowns(data)
        if not already:
            log.warning("%s entering cooldown until %s: Reconnect this chat with an OpenCode Console key before sending; "
                        "spec returned to queue for other lanes", name,
                        datetime.fromtimestamp(until).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"))
    release_refused_spec(state, lane, task)


def key_lane_unavailable(state, name, instance, lane):
    data = load_key_cooldowns()
    entry = data.get(instance)
    if not entry:
        return False
    release_refused_spec(state, lane, entry.get("task"))
    if time.time() < float(entry["until"]):
        return True
    del data[instance]
    save_key_cooldowns(data)
    log.info("%s leaving cooldown: cooldown expired; lane is eligible again", name)
    return False


def recover_key_refusals(state):
    """One-time upgrade: recover refusals logged by the previous daemon version."""
    if key_cooldown_path().exists():
        return
    from datetime import datetime
    names = {name: instance for name, instance, _ in LANES}
    latest = {}
    record = None
    for path in (LOG.with_name(LOG.name + ".2"), LOG.with_name(LOG.name + ".1"), LOG):
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            m = re.match(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d+ (?:INFO|ERROR|WARNING|DEBUG|CRITICAL) (.*)", line)
            if not m:
                if record is not None:
                    record["text"] += "\n" + line
                continue
            record = None
            event = re.match(r"(\S+) (dispatch uncertain for|dispatched|confirmed delivery of) (\S+)", m.group(2))
            if event and event.group(1) in names:
                try:
                    stamp = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").timestamp()
                except ValueError:
                    continue
                record = {"time": stamp, "task": event.group(3), "text": m.group(2),
                          "uncertain": event.group(2) == "dispatch uncertain for"}
                latest[names[event.group(1)]] = record
    for name, instance, _ in LANES:
        rec = latest.get(instance)
        lane = state.get("lanes", {}).get(instance)
        if not rec or not lane or not rec["uncertain"] or not is_key_refusal(rec["text"]):
            continue
        cur = lane.get("current")
        matches = cur and cur.get("task") == rec["task"] and cur.get("status") in ("sending", "uncertain")
        if not cur or matches:
            start_key_cooldown(state, name, lane, rec["task"], since=rec["time"])
    save_key_cooldowns(load_key_cooldowns())


def dispatch(state, name, lane):
    instance = lane_instance(state, lane)
    if instance is not None and key_lane_unavailable(state, name, instance, lane):
        return
    replenish(state)
    files = queued()
    if not files:
        return
    src = files[0]
    spec = src.read_text(encoding="utf-8")
    state["sequence"] = state.get("sequence", 0) + 1
    slug = re.sub(r"[^a-z0-9]+", "-", src.stem.lower()).strip("-")[:60] or "research"
    task = f"daex247_{state['sequence']:05d}_{slug}"
    count = lane.get("dispatched_count", 0)
    include_fallback = count == 0 or count % 5 == 0
    prompt = prompt_for(task, spec, include_fallback)
    cur = {"task": task, "file": src.name, "title": spec.splitlines()[0].lstrip("# ").strip(),
           "sent_at": time.time(), "status": "sending"}
    lane["current"] = cur
    save(state)
    args = ["chat", "send", lane["chat"], "--text-file", "-"]
    # Attachments previously failed to reach these cloud chats; use the
    # existing research-data branch and the embedded fallback instead.
    rc, out, err = cli(*args, timeout=60, stdin=prompt)
    if rc == 0:
        cur["status"] = "active"
        lane["dispatched_count"] = count + 1
        move_dispatched(cur)
        save(state)
        log.info("%s dispatched %s (%s)", name, task, src.name)
    elif is_key_refusal(err, out):
        cur["status"] = "uncertain"
        start_key_cooldown(state, name, lane, task)
    else:
        cur["status"] = "uncertain"
        save(state)
        log.error("%s dispatch uncertain for %s rc=%s: %s", name, task, rc, (err or out).strip()[:400])


def reconcile(state, name, lane, status):
    cur = lane["current"]
    rc, out, err = cli("chat", "read", lane["chat"], "--limit", "10", "--max-chars", "12000", "--text")
    if rc:
        return False
    if cur["task"] in out:
        cur["status"] = "active"
        lane["dispatched_count"] = lane.get("dispatched_count", 0) + 1
        move_dispatched(cur)
        save(state)
        log.info("%s confirmed delivery of %s", name, cur["task"])
        return True
    if time.time() - cur["sent_at"] >= 600 and status.get("phase") == "idle":
        # Avoid duplicating a possibly delivered message. Return the spec to the queue
        # only after the transcript was successfully read and shows no delivery.
        log.warning("%s delivery not found for %s; returning spec to queue", name, cur["task"])
        lane["current"] = None
        lane["cooldown_until"] = time.time() + 300
        save(state)
    return False


LANE_FALLBACKS = {
    # Existing OpenCode chat on the same 32 GB computer; no new computer or lane.
    "lane4-32gb-claude": "dc89a570-d563-4857-9eff-054a5e71232a",
}


def switch_to_fallback(state, name, lane, fallback_chat, status):
    from datetime import datetime
    limit = status.get("usageLimitResume") or {}
    resume_at = time.time() + 3600
    if isinstance(limit, dict):
        raw = limit.get("fireAt") or limit.get("resetAt")
        if raw:
            try:
                resume_at = max(time.time() + 60, datetime.fromisoformat(str(raw).replace("Z", "+00:00")).timestamp())
            except ValueError:
                pass
    cur = lane.get("current")
    if cur:
        # Preserve the interrupted assignment for reprocessing if its specification exists.
        original = DISPATCHED / cur["file"]
        if original.is_file():
            retry_name = "00-retry-" + cur["file"]
            retry = QUEUE / retry_name
            if not retry.exists():
                atomic(retry, original.read_text(encoding="utf-8"))
        lane.setdefault("interrupted_tasks", []).append({**cur, "chat": lane["chat"], "status": "interrupted_usage_limit"})
        del lane["interrupted_tasks"][:-10]
    lane["failover"] = {"primary": lane["chat"], "resume_at": resume_at}
    lane["chat"] = fallback_chat
    lane["current"] = None
    lane["cooldown_until"] = 0
    lane["quick_finishes"] = 0
    save(state)
    log.warning("%s usage-limited; switched to existing fallback chat %s", name, fallback_chat)


def check_lane(state, spec, machines):
    name, instance, chat = spec
    lane = state["lanes"].setdefault(instance, {"chat": chat, "current": None})
    if key_lane_unavailable(state, name, instance, lane):
        return
    machine = machines.get(instance)
    if not machine:
        log.error("%s (%s) is missing; not creating a new computer", name, instance)
        return
    mstate = str(machine.get("state", "")).lower()
    if mstate in ("asleep", "sleeping", "stopped"):
        log.info("%s is %s; waking", name, mstate)
        rc, out, err = cli("cloud", "wake", instance, "--wait", "--timeout", "60s", timeout=75)
        if rc:
            log.error("%s wake failed rc=%s: %s", name, rc, (err or out).strip()[:300])
            return
    elif mstate not in ("running", "awake", "ready", "active"):
        log.info("%s state is %s; waiting", name, mstate)
        return

    status = get("chat", "status", lane["chat"])
    phase = str(status.get("phase", "")).lower()
    cur = lane.get("current")
    if cur and cur.get("status") in ("sending", "uncertain"):
        if not reconcile(state, name, lane, status):
            return
        cur = lane.get("current")

    alternate = LANE_FALLBACKS.get(name)
    if alternate:
        primary, fallback_chat = spec[2], alternate
        if (lane["chat"] == primary and status.get("usageLimitResume")
                and phase == "idle" and not status.get("queuedMessageCount") and not status.get("ask")
                and (not cur or cur.get("status") == "active")):
            alt = get("chat", "status", fallback_chat)
            if (str(alt.get("phase", "")).lower() == "idle" and not alt.get("usageLimitResume")
                    and not alt.get("queuedMessageCount") and not alt.get("ask")):
                switch_to_fallback(state, name, lane, fallback_chat, status)
                status = alt
                phase = "idle"
                cur = None
        elif lane["chat"] == fallback_chat and not cur:
            resume_at = lane.get("failover", {}).get("resume_at", 0)
            if resume_at and time.time() >= resume_at and phase == "idle" and not status.get("ask") and not status.get("queuedMessageCount"):
                orig = get("chat", "status", primary)
                if str(orig.get("phase", "")).lower() == "idle" and not orig.get("usageLimitResume") and not orig.get("ask") and not orig.get("queuedMessageCount"):
                    lane["chat"] = primary
                    lane.pop("failover", None)
                    status = orig
                    phase = "idle"
                    save(state)
                    log.info("%s switched back to primary chat after usage reset", name)
                else:
                    lane["failover"]["resume_at"] = time.time() + 3600
                    save(state)

    if phase in ("blocked", "waiting"):
        pump(name, lane)
        save(state)
        return
    if phase != "idle":
        if phase == "running":
            # Some providers may expose pending approvals while still reporting running.
            if cur and status.get("ask"):
                pump(name, lane)
                save(state)
        else:
            log.warning("%s unexpected chat phase %r; not dispatching", name, phase)
        return
    if status.get("queuedMessageCount") or status.get("ask") or status.get("usageLimitResume"):
        if cur and status.get("ask"):
            pump(name, lane)
            save(state)
        return

    now = time.time()
    if cur:
        elapsed = now - cur["sent_at"]
        if elapsed < 60:
            return
        log.info("%s finished %s after %.0f minutes", name, cur["task"], elapsed / 60)
        cur["chat"] = lane["chat"]
        returned = reports().record(_VIEW, name, lane, cur, lane["chat"])
        if not returned:
            lane["quick_finishes"] = lane.get("quick_finishes", 0) + 1
        else:
            lane["quick_finishes"] = 0
        q = lane["quick_finishes"]
        if q:
            delay = min(1800, 180 * (2 ** (q - 1)))
            lane["cooldown_until"] = now + delay
            log.warning("%s finished quickly; backing off %ss" if elapsed < 180 else
                        "%s finished without a local report; backing off %ss", name, delay)
        lane["last_task"] = cur
        lane["current"] = None
        save(state)
        try:
            import sys as _tsys
            from pathlib import Path as _TPath
            _troot = str(_TPath(__file__).resolve().parents[2])
            if _troot not in _tsys.path:
                _tsys.path.append(_troot)
            from research.telemetry.lane_hooks import emit_daex
            emit_daex(name, cur, elapsed, now)
        except Exception:
            pass

    if now < lane.get("cooldown_until", 0):
        return

    # Do not overlap with another active chat on the same computer.
    chats = get("chat", "list", "--machine", name)
    if isinstance(chats, dict):
        chats = chats.get("chats", chats.get("sessions", []))
    for other in chats:
        if other.get("sessionId") == lane["chat"]:
            continue
        if str(other.get("status", "")).lower() in ("running", "working", "starting", "queued") or other.get("activeBackgroundTaskCount"):
            log.info("%s has another active chat %s; waiting", name, other.get("sessionId"))
            return
    dispatch(state, name, lane)


def cycle(state):
    if not ensure_brain():
        return
    try:
        reports().retry_pending(_VIEW, state)
    except Exception as e:
        log.error("DAEX REPORT MISSING: retrying saved reports failed: %s", str(e)[:500])
    replenish(state)
    data = get("cloud", "list")
    machines = {m.get("instanceId"): m for m in data.get("machines", [])}
    for spec in LANES:
        if not running:
            break
        try:
            check_lane(state, spec, machines)
        except Exception as e:
            log.error("%s cycle error: %s", spec[0], str(e)[:500])
    save(state)


def stop(signum, frame):
    global running
    running = False


def main():
    QUEUE.mkdir(parents=True, exist_ok=True)
    DISPATCHED.mkdir(parents=True, exist_ok=True)
    lock = open(BASE / "daex_247_daemon.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("DAEX daemon already running", file=sys.stderr)
        return 1
    handler = RotatingFileHandler(LOG, maxBytes=512_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    state = json.loads(STATE.read_text()) if STATE.exists() else {"lanes": {}, "sequence": 0, "generated": 0}
    log.info("Daemon started pid=%s", os.getpid())
    try:
        recover_key_refusals(state)
    except Exception as e:
        log.error("Could not recover previous lane refusals: %s", str(e)[:300])
    first = True
    while running:
        try:
            cycle(state)
        except Exception as e:
            log.error("Cycle error: %s", str(e)[:500])
        if first:
            first = False
            # Give newly dispatched tasks a short startup approval window.
            for _ in range(3):
                for _ in range(10):
                    if not running:
                        break
                    time.sleep(1)
                for name, instance, _ in LANES:
                    lane = state["lanes"].get(instance)
                    if running and lane and lane.get("current"):
                        try:
                            pump(name, lane)
                        except Exception as e:
                            log.error("%s startup approval error: %s", name, str(e)[:300])
            save(state)
        for tick in range(POLL):
            if not running:
                break
            time.sleep(1)
            # Copilot asks before each action; service safe approvals more often
            # while keeping the full feeder cycle at 100 seconds.
            if (tick + 1) % 15 == 0 and (tick + 1) < POLL:
                for name, instance, _ in LANES:
                    lane = state["lanes"].get(instance)
                    cur = lane.get("current") if lane else None
                    if running and cur and cur.get("status") == "active":
                        try:
                            pump(name, lane)
                        except Exception as e:
                            log.debug("%s approval poll error: %s", name, str(e)[:300])
    save(state)
    log.info("Daemon stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
