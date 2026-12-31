"""Infer historical attribution from git history and dispatch records.

Only derived telemetry tables and the credit export are changed. Original JSONL
events remain immutable. All new attributions are labeled inferred and therefore
do not become eligible for automatic incentive credit.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from .attribution import UNATTRIBUTED, LANE_AGENTS, normalize_agent
from .emit import REPO_ROOT
from .index import DEFAULT_DB_PATH, open_ro, open_rw
from .schema import deterministic_id, now_pt_iso

BOTS = {
    "Bet Placer": ["bet placer", "bet_placer", "bet-placer"],
    "Strategy Lab": ["strategy lab", "strategy_lab"],
    "Model Researcher": ["model researcher", "model_researcher"],
    "Slate Planner": ["slate planner", "slate_planner"],
    "Risk & Bankroll": ["risk & bankroll"],
    "Results & Grading": ["results & grading", "results_grading", "results-grading"],
    "Freebuff": ["freebuff"],
    "Chief of Staff": ["chief of staff"],
    "Blindspots": ["blindspots"],
    "Pessimist": ["pessimist"],
    "Live Parlay Sniper": ["live parlay sniper"],
    "Live Tracker": ["live tracker"],
    "Live-Game Model": ["live-game model"],
    "Dabble Picks": ["dabble picks"],
    "Kalshi Market Scout": ["kalshi market scout"],
    "NBA Specialist": ["nba specialist"],
    "NFL Specialist": ["nfl specialist"],
    "NHL Specialist": ["nhl specialist"],
    "NCAAB Specialist": ["ncaab specialist"],
    "NCAAF Specialist": ["ncaaf specialist"],
    "MLB Specialist": ["mlb specialist"],
    "Data Guardian": ["data guardian"],
    "Loss Autopsy": ["loss autopsy", "loss_autopsy"],
    "Forward Tracker": ["forward tracker"],
    "Memory Keeper": ["memory keeper"],
    "Memory Auditor": ["memory auditor"],
    "Edge Scout": ["edge scout"],
    "GitHub Code Scout": ["github code scout"],
    "Correlation Analyst": ["correlation analyst"],
    "Ideas": ["ideas bot", "ideas"],
    "Bugs": ["bugs"],
    "Backup": ["backup bot", "backup_bot"],
    "Issues": ["issues bot"],
    "Agent37 Fleet Lead": ["agent37 fleet lead"],
    "DAEX Cloud Lead": ["daex cloud lead"],
    "Runpod GPU Lead": ["runpod gpu lead"],
    "Claude Bridge": ["claude bridge"],
    "Codex": ["codex"],
    "Grok Bot": ["grok bot", "grok"],
}
ALIAS = {a: b for b, aa in BOTS.items() for a in aa}
NAMES = "|".join(re.escape(a) for a in sorted(ALIAS, key=len, reverse=True))
BP = r"BP[-_ ]?\d{1,3}(?:-\d{1,3})?"
PREFIX = re.compile(
    r"^\s*\[?(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:\s+20\d\d)?\s+)?"
    r"(?P<who>" + BP + "|" + NAMES + r")(?=$|[\s:\](,])",
    re.I,
)
LATER_RECORD = re.compile(
    r"\b(grad(?:e|es|ed|ing)|regrad\w*|settle\w*|reconcil\w*|correct\w*|audit\w*|"
    r"untracked|catch[- ]up|backup|mirror|manual|bug-\d+|restore\w*)\b", re.I)
PLACEMENT = re.compile(r"\b(plac\w*|fill\w*|tickets?|parlays?|combos?|receipts?|top[- ]?ups?|orders?)\b", re.I)


def known(v):
    return bool(v) and v != UNATTRIBUTED


def missing(v):
    return not known(v)


def load(path, default=None):
    try:
        return json.loads(Path(path).read_text(errors="replace"))
    except (OSError, ValueError):
        return default


def jsonl(path):
    try:
        with open(path, errors="replace") as f:
            for i, line in enumerate(f, 1):
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if isinstance(d, dict):
                    yield i, d
    except OSError:
        return


def who(token):
    if re.fullmatch(BP, token.strip(), re.I):
        return "Bet Placer"
    return ALIAS.get(token.strip().lower())


def signature(subject):
    """Read only a bot signature at the beginning of a commit subject."""
    m = PREFIX.match(subject or "")
    if not m:
        return None
    token = m.group("who")
    rest = subject[m.end():]
    # Require the name to delimit a signature, e.g. "Bet Placer: ...",
    # "Dec 4 Bet Placer: ...", "Bet Placer BP-86: ...", "Bet Placer Dec 9 ...".
    if re.fullmatch(BP, token, re.I):
        return "Bet Placer" if re.match(r"\s*(?::|\]|\))", rest) else None
    if re.match(r"\s*(?::|\]|BP[-_ ]?\d|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+\d)", rest, re.I):
        return who(token)
    # "Bet Placer DEC10B: ..." 
    if re.match(r"\s+[A-Z0-9_-]+\s*:", rest):
        return who(token)
    return None


def git_author(c):
    a = str(c.get("author") or "").strip().lower()
    # Nearly every bot commits through the shared Grok Bot git account.
    if a in ("codex", "codex research"):
        return "Codex"
    if a == "grok bot":
        return None
    return ALIAS.get(a)


def git_initial(root, scopes, wanted):
    """First commit adding each wanted file, retaining code and output files from that commit."""
    root = Path(root)
    if not (root / ".git").exists() or not wanted:
        return {}, {}
    cmd = ["git", "-C", str(root), "-c", "core.quotepath=false", "log", "--reverse", "--no-renames",
           "--format=@@GB226@@%H%x1f%an%x1f%cI%x1f%s", "--name-only", "--diff-filter=A", "--", *scopes]
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
    except OSError:
        return {}, {}
    first = {}
    commits = {}
    cur = None

    def finish(c):
        if not c:
            return
        hits = [f for f in c["files"] if f in wanted and f not in first]
        if hits:
            c["files"] = [f for f in c["files"] if f.endswith(".py") or f in wanted]
            commits[c["hash"]] = c
            for f in hits:
                first[f] = c["hash"]

    try:
        for line in p.stdout:
            line = line.rstrip("\n")
            if line.startswith("@@GB226@@"):
                finish(cur)
                parts = line[len("@@GB226@@"):].split("\x1f", 3)
                if len(parts) == 4:
                    cur = {"hash": parts[0], "author": parts[1], "date": parts[2], "subject": parts[3], "files": []}
                else:
                    cur = None
            elif line and cur is not None:
                if line in wanted or (line.endswith(".py") and line.startswith(("research/", "scripts/"))):
                    cur["files"].append(line)
        finish(cur)
    finally:
        p.stdout.close()
        p.wait()
    return first, commits


@lru_cache(maxsize=4096)
def script_header(path):
    try:
        with open(path, errors="replace") as f:
            text = f.read(1000)
    except OSError:
        return []
    m = re.match(r"\s*(?:#![^\n]*\n)?\s*(?:#[^\n]*\n)*?\s*(\"\"\"|''')(.*?)\1", text, re.S)
    if not m:
        return []
    # Only the opening sentence/line of the module docstring counts as a signature.
    head = m.group(2).strip().splitlines()[0] if m.group(2).strip() else ""
    head = re.split(r"(?<=[a-z0-9)])\.\s+", head)[0][:220]
    out = set()
    # "Dec 11 2026 Bet Placer build", "Dec 16 BP-47: ...", "Builder by Bet Placer"
    for mm in re.finditer(r"\bBP[-_]\d{1,3}\b", head, re.I):
        out.add("Bet Placer")
    for alias, bot in ALIAS.items():
        if bot in ("Grok Bot", "Ideas", "Bugs", "Backup", "Issues", "Codex") or alias in bot.lower().split():
            if alias not in ("grok bot",):
                continue
        pat = r"(?<!\w)" + re.escape(alias) + r"(?!\w)"
        for mm in re.finditer(pat, head, re.I):
            before = head[:mm.start()].lower()
            after = head[mm.end():].lower()
            if re.search(r"\b(for|per|audit of|review of|from|vs\.?|against|not)\s*$", before):
                continue
            if not before.strip() or re.fullmatch(r"[\w .,'-]{0,28}", before) and (
                re.search(r"(?:^|\s)(?:by|author:|owner:|am|pm|\d{4}|\d{1,2})\s*$", before)
            ):
                if bot == "Grok Bot":
                    continue
                out.add(bot)
            elif re.match(r"\s*(?:build|builder|placement|placer|ticket|ladder)", after) and bot != "Grok Bot":
                out.add(bot)
    return sorted(out)


def ev(agent, basis, evidence):
    return {"agent": agent, "basis": "inferred:" + basis, "evidence": evidence}


def resolve(items):
    items = [x for x in items if x and known(x.get("agent"))]
    agents = {x["agent"] for x in items}
    if len(agents) == 1:
        return items[0]
    return None


def relpath(root, value):
    if not isinstance(value, str) or not value:
        return None
    p = Path(value)
    if p.is_absolute():
        try:
            return str(p.relative_to(root))
        except ValueError:
            return None
    if ".." in p.parts:
        return None
    return str(p)


def task_id(value):
    m = re.search(r"(?<![a-z0-9])fbq[-_]?(\d{1,4})(?!\d)", str(value or ""), re.I)
    return "FBQ-" + str(int(m.group(1))) if m else None


class Dispatch:
    def __init__(self, root):
        self.root = Path(root)
        self.jobs = defaultdict(list)
        self.paths = defaultdict(list)

        for _, d in jsonl(self.root / "research/ops/llm_routine_dispatcher/dispatch_ledger.jsonl"):
            lane = str(d.get("lane") or "").lower()
            agent = {"claude": "Claude Bridge", "freebuff": "Freebuff", "failover_freebuff": "Freebuff",
                     "daex": "DAEX Cloud Lead", "agent37": "Agent37 Fleet Lead",
                     "runpod": "Runpod GPU Lead"}.get(lane)
            # A queued entry alone does not prove who executed a later reroute.
            if agent and d.get("job"):
                e = ev(agent, "dispatch_ledger", "research/ops/llm_routine_dispatcher/dispatch_ledger.jsonl#" + str(d["job"]))
                self.add_job(d["job"], e)

        logs = self.root / "research/freebuff_runs/logs"
        freebuff = set()
        if logs.is_dir():
            for name in os.listdir(logs):
                if name.endswith(".status.json"):
                    stem = re.sub(r"^\d+[_-]", "", name)
                    tid = task_id(stem)
                    if tid and re.match(r"fbq[-_]?\d+", stem, re.I):
                        freebuff.add(tid)

        q = load(self.root / "research/freebuff_runs/queue/queue.json", {}) or {}
        items = q.get("items", []) if isinstance(q, dict) else q
        for x in items if isinstance(items, list) else []:
            if not isinstance(x, dict) or not x.get("id"):
                continue
            jid = str(x["id"])
            found = []
            ref = "research/freebuff_runs/queue/queue.json#" + jid
            completed = x.get("completed_by")
            claimed = str(x.get("claimed_by") or "").lower()
            status = str(x.get("status") or "").lower()
            ca = None
            if isinstance(completed, str):
                ca = ALIAS.get(re.split(r"\s*\(", completed)[0].strip().lower())
            if ca:
                found.append(ev(ca, "dispatch_completed_by", ref))
            if claimed == "opencode" or status == "done_opencode":
                found.append(ev("OpenCode", "dispatch_claimed_by", ref))
            elif claimed in ALIAS:
                found.append(ev(ALIAS[claimed], "dispatch_claimed_by", ref))
            tid = task_id(jid) if re.fullmatch(r"FBQ[-_]?\d+", jid, re.I) else None
            if tid and tid in freebuff:
                found.append(ev("Freebuff", "dispatch_freebuff_run", ref + " + research/freebuff_runs/logs/" + tid))
            for e in found:
                self.add_job(jid, e)
                for k in ("output_json", "output_report", "result_file", "output_script"):
                    p = relpath(self.root, x.get(k))
                    if p:
                        self.paths[p].append(e)

        # DAEX keeps the original dispatched task names in its state and log.
        log = self.root / "research/daex_cloud/daex_247_daemon.log"
        for p in sorted(log.parent.glob("daex_247_daemon.log*")) if log.parent.is_dir() else []:
            try:
                with open(p, errors="replace") as f:
                    for line in f:
                        m = re.search(r"\bdispatched\s+(daex\w+)\s", line)
                        if m:
                            self.jobs[m.group(1)] = [ev("DAEX Cloud Lead", "dispatch_daex", str(p.relative_to(self.root)) + "#" + m.group(1))]
            except OSError:
                pass

        # The routine dispatcher may fail over. Conflicting lanes remain unresolved.
        for _, d in jsonl(self.root / "research/ops/redteam/lane_dispatch_log.jsonl"):
            lane = str(d.get("lane") or "").strip().lower()
            agent = {"freebuff": "Freebuff", "daex": "DAEX Cloud Lead", "agent37": "Agent37 Fleet Lead",
                     "runpod": "Runpod GPU Lead", "claude": "Claude Bridge"}.get(lane)
            if agent and d.get("job"):
                self.add_job(d["job"], ev(agent, "dispatch_redteam", "research/ops/redteam/lane_dispatch_log.jsonl#" + str(d["job"])))

    def add_job(self, job, e):
        key = str(job)
        self.jobs[key].append(e)
        tid = task_id(key) if re.fullmatch(r"FBQ[-_]?\d+", key, re.I) else None
        if tid and tid != key:
            self.jobs[tid].append(e)

    def job(self, job):
        if job is None:
            return None
        key = str(job)
        for k in (key, key[:-3] if key.endswith((".py", ".md")) else key):
            if k in self.jobs:
                return resolve(self.jobs[k])
        if re.fullmatch(r"FBQ[-_]?\d+", key, re.I):
            return resolve(self.jobs.get(task_id(key), []))
        return None

    def file(self, path):
        if path in self.paths:
            return resolve(self.paths[path])
        if not path:
            return None
        parts = Path(path).parts
        # Only files stored directly under a lane's job/output directory identify a task.
        if len(parts) >= 3 and parts[1] == "freebuff_runs":
            for part in parts[2:]:
                if re.match(r"fbq[-_]?\d+", part, re.I):
                    return self.job(task_id(part))
        if len(parts) >= 4 and parts[1] == "daex_cloud" and parts[2] == "outputs":
            return self.job(parts[3])
        return None


def commit_ticket(c):
    s = c["subject"]
    first = s.split(";")[0]
    if LATER_RECORD.search(first):
        return None
    a = signature(s)
    basis = "git_commit_signature"
    if not a:
        # A parenthesized Bet Placer task marker in the placement clause.
        marks = re.findall(r"\(\s*(BP[-_]\d+)\b", first, re.I)
        if marks:
            a = "Bet Placer"
    if not a:
        a = git_author(c)
        basis = "git_author"
    if not a:
        return None
    # A grader or auditor recording a receipt did not necessarily place the bet.
    if a in ("Results & Grading", "Blindspots", "Pessimist", "Backup", "Bugs", "Memory Auditor", "Data Guardian"):
        return None
    if not PLACEMENT.search(first):
        return None
    return ev(a, basis, "git:" + c["hash"][:12] + " " + s[:180])


def ticket_sources(root):
    from .canonical import COMBO_FILLS
    out = {}
    for p in sorted((root / "data/real_bets").glob("*.json")):
        d = load(p)
        if not isinstance(d, dict):
            continue
        rp = str(p.relative_to(root))
        out[deterministic_id("ticket", "real_bets", p.name)] = (rp, d)
        out[deterministic_id("fill", "real_bets", p.name, d.get("rfq_id") or d.get("order_id"))] = (rp, d)
    for i, d in jsonl(root / "data/real_kalshi_combos.jsonl"):
        e = str(d.get("event") or d.get("source") or d.get("mode") or "")
        if e not in COMBO_FILLS:
            continue
        tid = str(d.get("ticket_id") or d.get("ticket") or d.get("id") or d.get("tag") or f"row_{i}")
        rec = ("data/real_kalshi_combos.jsonl", d)
        out[deterministic_id("ticket", "combos", i, tid)] = rec
        out[deterministic_id("fill", "combos", i, d.get("rfq_id") or tid)] = rec
    return out


def infer(root=REPO_ROOT, db_path=DEFAULT_DB_PATH):
    root = Path(root)
    conn = open_ro(db_path)
    try:
        tickets = [dict(r) for r in conn.execute("SELECT * FROM canonical_tickets WHERE status='placed'")]
        legs = [dict(r) for r in conn.execute("SELECT ticker,side,decision,agent,agent_attribution,ticket_ids_json FROM canonical_legs")]
        research = [tuple(r) for r in conn.execute(
            "SELECT ledger_path,study_id,COUNT(*) FROM research_tests GROUP BY ledger_path,study_id")]
        other = [dict(r) for r in conn.execute(
            "SELECT event_id,event_type,source,payload_json FROM events "
            "WHERE event_type IN ('compute_usage','review_verdict','agent_action','model_run','cashout_shadow')")]
    finally:
        conn.close()

    sources = ticket_sources(root)
    dispatch = Dispatch(root)

    all_commits = {}
    commit_refs = {}
    for r in other:
        if r["event_type"] == "agent_action" and r["source"] == "backfill:git_log":
            p = json.loads(r["payload_json"])
            if p.get("ref_id"):
                commit_refs[str(p["ref_id"])] = p

    wanted = {p for p, _ in sources.values() if p.startswith("data/real_bets/")}
    wanted.update(p for p, _, _ in research if p)
    for r in other:
        p = json.loads(r["payload_json"])
        if isinstance(p.get("review_path"), str):
            wanted.add(p["review_path"])

    def script_paths(d):
        found = []
        ds = [d] + [d[k] for k in ("receipt", "placed") if isinstance(d.get(k), dict)]
        for dd in ds:
            for k in ("placer", "source", "script", "placement_script", "source_legs_file"):
                v = dd.get(k)
                rp = relpath(root, v)
                if rp and rp.startswith(("research/", "scripts/")):
                    found.append(rp)
        return found

    for _, d in sources.values():
        wanted.update(script_paths(d))

    scopes = ["data/real_bets", "research", "scripts"]
    first, commits = git_initial(root, scopes, wanted)

    records = {}
    conflicts = Counter()

    def script_evidence(paths):
        result = []
        for rp in sorted(set(paths)):
            hs = script_header(str(root / rp)) if rp.endswith(".py") else []
            for a in hs:
                result.append(ev(a, "git_placement_script", rp))
            # Some source files are the legs list saved next to a placement script.
            if not rp.endswith(".py"):
                parent = Path(rp).parent
                for name in ("place.py", "build.py"):
                    sib = str(parent / name)
                    for a in script_header(str(root / sib)):
                        result.append(ev(a, "git_placement_script", sib))
        return result

    ticket_agents = defaultdict(list)
    ticket_results = {}
    for t in tickets:
        agent, basis = t["agent"], t["agent_attribution"]
        evidence = None
        if missing(agent):
            direct = []
            scripts = []
            for eid in json.loads(t["event_ids_json"] or "[]"):
                if eid not in sources:
                    continue
                rp, d = sources[eid]
                c = commits.get(first.get(rp)) if rp.startswith("data/real_bets/") else None
                if c:
                    x = commit_ticket(c)
                    if x:
                        direct.append(x)
                    first_clause = c["subject"].split(";")[0]
                    if not LATER_RECORD.search(first_clause):
                        code = [f for f in c["files"] if f.endswith(".py") and
                                re.search(r"(^|/)(place[^/]*|build[^/]*|topup[^/]*|runlive[^/]*)\.py$", f, re.I)
                                and f.startswith(("research/live_snipe/", "scripts/"))]
                        for se in script_evidence(code):
                            scripts.append(ev(se["agent"], "git_same_commit_script",
                                              "git:" + c["hash"][:12] + " " + se["evidence"]))
                scripts.extend(script_evidence(script_paths(d)))
            items = direct + scripts
            chosen = resolve(items)
            if chosen:
                agent, basis, evidence = chosen["agent"], chosen["basis"], chosen["evidence"]
                records["ticket:" + t["canonical_id"]] = dict(chosen, kind="ticket")
            elif len({x["agent"] for x in items}) > 1:
                conflicts["ticket"] += 1
        ticket_results[t["canonical_id"]] = (agent or UNATTRIBUTED, basis)
        if not missing(agent):
            seen = set()
            for l in json.loads(t["legs_json"] or "[]"):
                if isinstance(l, dict) and l.get("ticker"):
                    k = (str(l["ticker"]), str(l.get("side") or "").lower())
                    if k not in seen:
                        seen.add(k)
                        ticket_agents[k].append((t["canonical_id"], agent or UNATTRIBUTED, basis))
        else:
            for l in json.loads(t["legs_json"] or "[]"):
                if isinstance(l, dict) and l.get("ticker"):
                    ticket_agents[(str(l["ticker"]), str(l.get("side") or "").lower())].append(
                        (t["canonical_id"], UNATTRIBUTED, "unattributed"))

    # Legs: require every placed ticket containing the leg to agree.
    ts = {(t["canonical_id"]): t for t in tickets}
    for l in legs:
        if not missing(l["agent"]) or l["agent_attribution"] == "multiple_agents" or l["decision"] != "taken":
            continue
        matches = ticket_agents.get((l["ticker"], l["side"]), [])
        agents = {a for _, a, _ in matches}
        ids = json.loads(l["ticket_ids_json"] or "[]")
        # If the recorded ticket is absent from the matching set, don't guess.
        recorded = {str(i) for i in ids}
        matched_names = {str(ts[cid]["ticket_id"]) for cid, _, _ in matches}
        if matches and len(agents) == 1 and UNATTRIBUTED not in agents and (
                not recorded or bool(recorded & matched_names)):
            cid, a, _ = matches[0]
            origin = records.get("ticket:" + cid, {}).get("evidence") or ("canonical_ticket:" + cid)
            records[f"leg:{l['ticker']}:{l['side']}"] = dict(
                ev(a, "ticket_attribution", "ticket:" + cid + "; " + str(origin)), kind="leg")

    # Research tests are attributed per ledger and study.
    for path, study, n in research:
        choices = []
        f = dispatch.file(path)
        j = dispatch.job(study) if study and re.fullmatch(r"(?:FBQ[-_]?\d+|daex\w+|LLMR-.+)", str(study), re.I) else None
        if f:
            choices.append(f)
        if j:
            choices.append(j)
        chosen = resolve(choices)
        if not chosen and not f and not j and path in first:
            c = commits[first[path]]
            a = signature(c["subject"]) or git_author(c)
            # Only a dedicated study/output file; shared ledgers can contain many makers.
            dedicated = "/" in path and not Path(path).name.startswith(("experiment_log", "multiple_testing_ledger"))
            if a and dedicated and not LATER_RECORD.search(c["subject"]):
                chosen = ev(a, "git_initial_commit", "git:" + c["hash"][:12] + " " + c["subject"][:180])
        if not chosen and path and not (f or j):
            lane = next((x for prefix, x in (
                ("research/compute_lanes_gb175/runpod_outputs/", "runpod"),
                ("research/compute_lanes_gb175/agent37_outputs/", "agent37"),
                ("research/runpod_gpu/", "runpod"),
            ) if path.startswith(prefix)), None)
            if lane:
                chosen = ev(LANE_AGENTS[lane], "dispatch_compute_output", path)
        if chosen:
            records["research:" + json.dumps([path, study], separators=(",", ":"))] = dict(chosen, kind="research")

    # Git commit metadata for recorded agent actions.
    git_commits = {}
    if commit_refs and (root / ".git").exists():
        try:
            out = subprocess.run(["git", "-C", str(root), "log", "-n", "3000",
                                  "--format=%H%x1f%an%x1f%s"], capture_output=True, text=True,
                                 errors="replace", timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        for line in out.splitlines():
            parts = line.split("\x1f", 2)
            if len(parts) == 3:
                cd = {"hash": parts[0], "author": parts[1], "subject": parts[2]}
                for n in (7, 8, 9, 10, 11, 12, 40):
                    if parts[0][:n] in commit_refs:
                        git_commits[parts[0][:n]] = cd

    # Ticket aliases for cashout decisions.
    alias = defaultdict(list)
    for t in tickets:
        for a in json.loads(t["aliases_json"] or "[]"):
            alias[str(a)].append(t["canonical_id"])

    for r in other:
        p = json.loads(r["payload_json"])
        old = p.get("agent")
        chosen = None
        typ = r["event_type"]
        if typ == "compute_usage":
            chosen = dispatch.job(p.get("job_id"))
            if known(old) and chosen and old != chosen["agent"]:
                # Existing attribution wins unless it came only from the generic lane.
                if not str(p.get("agent_attribution") or "").startswith("inferred"):
                    chosen = None
        elif typ == "agent_action":
            if r["source"] == "backfill:git_log" and (missing(old) or old == "Grok Bot"):
                c = git_commits.get(str(p.get("ref_id")))
                if c:
                    a = signature(c["subject"]) or git_author(c)
                    if a and a != old:
                        chosen = ev(a, "git_commit_signature" if signature(c["subject"]) else "git_author",
                                    "git:" + c["hash"][:12])
            elif missing(old):
                chosen = dispatch.job(p.get("ref_id"))
        elif missing(old):
            if typ == "review_verdict":
                target = str(p.get("target") or "")
                paths = re.findall(r"research/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+", target)
                choices = []
                for path in paths:
                    x = dispatch.file(path)
                    if x:
                        choices.append(x)
                # Never attribute a reviewed work item merely to the reviewer who committed the review.
                chosen = resolve(choices)
                if not chosen and len(paths) == 1 and paths[0] in first:
                    c = commits[first[paths[0]]]
                    a = signature(c["subject"]) or git_author(c)
                    if a:
                        chosen = ev(a, "git_initial_commit", "git:" + c["hash"][:12])
            elif typ == "cashout_shadow":
                cs = alias.get(str(p.get("ticket_id")), [])
                if len(cs) == 1:
                    a, _ = ticket_results[cs[0]]
                    if known(a):
                        chosen = ev(a, "ticket_attribution", "ticket:" + cs[0])
            elif typ == "model_run":
                arts = p.get("artifacts") if isinstance(p.get("artifacts"), dict) else {}
                chosen = dispatch.job(p.get("job_id") or arts.get("job_id"))
        if chosen and chosen["agent"] != old:
            if missing(old) or typ in ("agent_action", "compute_usage"):
                records["event:" + r["event_id"]] = dict(chosen, kind=typ)

    return records, {"conflicts": dict(conflicts), "research": research}


def pct(n, d):
    return round(100.0 * n / d, 2) if d else 0.0


def coverage(conn):
    out = {}
    for name, sql in (
        ("tickets", "SELECT agent,agent_attribution,COUNT(*) FROM canonical_tickets WHERE status='placed' GROUP BY 1,2"),
        ("legs", "SELECT agent,agent_attribution,COUNT(*) FROM canonical_legs GROUP BY 1,2"),
        ("taken_legs", "SELECT agent,agent_attribution,COUNT(*) FROM canonical_legs WHERE decision='taken' GROUP BY 1,2"),
        ("skipped_legs", "SELECT agent,agent_attribution,COUNT(*) FROM canonical_legs WHERE decision!='taken' GROUP BY 1,2"),
        ("graded_legs", "SELECT agent,agent_attribution,COUNT(*) FROM canonical_legs WHERE result IN ('hit','miss','void','scalar') GROUP BY 1,2"),
    ):
        total = attributed = explicit = 0
        for a, b, n in conn.execute(sql):
            total += n
            if known(a):
                attributed += n
                if str(b or "").startswith("explicit"):
                    explicit += n
        out[name] = {"total": total, "attributed": attributed, "explicit": explicit,
                     "unattributed": total - attributed, "coverage_pct": pct(attributed, total)}
    return out


def run(root=REPO_ROOT, db_path=DEFAULT_DB_PATH, out_dir=None):
    root = Path(root)
    records, detail = infer(root, db_path)
    from .attribution import path_agent
    conn = open_rw(db_path)
    try:
        before = coverage(conn)
        with conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS attribution_backfill (
                record_key TEXT PRIMARY KEY, kind TEXT, agent TEXT, agent_attribution TEXT, evidence TEXT)""")
            # Preserve a prior run's baseline only within this run; canonical rebuilds reset inferred values.
            # Preserve evidence if this runs again before canonical tables are rebuilt.
            previous = {
                k: {"kind": kind, "agent": a, "basis": b, "evidence": e}
                for k, kind, a, b, e in conn.execute(
                    "SELECT record_key,kind,agent,agent_attribution,evidence FROM attribution_backfill")
            }
            if previous:
                current = {}
                for cid, a, b in conn.execute("SELECT canonical_id,agent,agent_attribution FROM canonical_tickets"):
                    current["ticket:" + cid] = (a, b)
                for tk, side, a, b in conn.execute("SELECT ticker,side,agent,agent_attribution FROM canonical_legs"):
                    current[f"leg:{tk}:{side}"] = (a, b)
                for k, v in previous.items():
                    if k not in records and current.get(k) == (v["agent"], v["basis"]):
                        records[k] = v
            conn.execute("DELETE FROM attribution_backfill")
            conn.executemany("INSERT INTO attribution_backfill VALUES (?,?,?,?,?)", [
                (k, v["kind"], v["agent"], v["basis"], v["evidence"]) for k, v in records.items()])
            for k, v in records.items():
                if v["kind"] == "ticket":
                    conn.execute(
                        "UPDATE canonical_tickets SET agent=?,agent_attribution=? WHERE canonical_id=? "
                        "AND (agent IS NULL OR agent='' OR agent='unattributed')",
                        (v["agent"], v["basis"], k[len("ticket:"):]))
            # Update placed_by from the attributed tickets for all contained legs.
            placed = defaultdict(set)
            for t in conn.execute("SELECT legs_json,agent FROM canonical_tickets WHERE status='placed'"):
                if known(t[1]):
                    for l in json.loads(t[0] or "[]"):
                        if isinstance(l, dict) and l.get("ticker"):
                            placed[(str(l["ticker"]), str(l.get("side") or "").lower())].add(t[1])
            updates = []
            for tk, side, a, b, pb in conn.execute(
                    "SELECT ticker,side,agent,agent_attribution,placed_by FROM canonical_legs").fetchall():
                v = records.get(f"leg:{tk}:{side}")
                na, nb = (v["agent"], v["basis"]) if v and missing(a) else (a, b)
                extra = placed.get((tk, side), set())
                merged = (set((pb or "").split(", ")) - {""}) | extra
                npb = ", ".join(sorted(merged)) if merged else pb
                if (na, nb, npb) != (a, b, pb):
                    updates.append((na, nb, npb, tk, side))
            conn.executemany("UPDATE canonical_legs SET agent=?,agent_attribution=?,placed_by=? WHERE ticker=? AND side=?", updates)
            after = coverage(conn)

        rt = defaultdict(int)
        old = new = total = 0
        for path, study, n in detail["research"]:
            total += n
            prev, _ = path_agent(path)
            v = records.get("research:" + json.dumps([path, study], separators=(",", ":")))
            a = prev if known(prev) else (v["agent"] if v else UNATTRIBUTED)
            old += n if known(prev) else 0
            new += n if known(a) else 0
            rt[a] += n
        report = {
            "generated_pt": now_pt_iso(), "before": before, "after": after,
            "records_by_kind": dict(Counter(v["kind"] for v in records.values())),
            "records_by_basis": dict(Counter(v["basis"] for v in records.values())),
            "conflicts": detail["conflicts"],
            "research_tests": {"total": total, "before_attributed": old, "after_attributed": new,
                               "before_pct": pct(old, total), "after_pct": pct(new, total),
                               "by_agent": dict(Counter(rt).most_common())},
            "policy": "Inferred attributions are not eligible for automatic incentive credit. "
                      "The shared Grok Bot git account alone is not treated as evidence of a maker.",
        }
        with conn:
            conn.execute("INSERT OR REPLACE INTO canonical_meta VALUES ('attribution_backfill',?)", (json.dumps(report),))
    finally:
        conn.close()

    target = Path(out_dir) if out_dir else root / "research/telemetry"
    target.mkdir(parents=True, exist_ok=True)
    p = target / "attribution_backfill.jsonl"
    tmp = p.with_suffix(".jsonl.tmp")
    with open(tmp, "w") as f:
        for k, v in records.items():
            f.write(json.dumps({"record_key": k, **v}, separators=(",", ":")) + "\n")
    os.replace(tmp, p)
    return report


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
