#!/usr/bin/env python3
"""Regenerate the weekly simulated bettor-world status report.

Usage: python3 research/sandbox/sandbox_status.py [--root PATH] [--out PATH] [--stdout]
Read-only against source data. Opens no databases or credentials and starts no jobs.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
DEFAULT_ROOT = Path(__file__).resolve().parents[2]
KEYWORDS = re.compile(r"sandbox|society|pro_bettor|genetic|arena|swarm|spool|fbq-pro", re.I)


def run(cmd, timeout=5):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.stdout if p.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def redact(s):
    s = re.sub(r"sk-[A-Za-z0-9_-]{12,}", "[redacted]", str(s))
    return re.sub(r"(?i)((?:api[_-]?key|token|secret|password)\s*[=:]\s*)\S+", r"\1[redacted]", s)


def num(v):
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def pct(v, signed=False):
    f = num(v)
    return "n/a" if f is None else (f"{f * 100:+.1f}%" if signed else f"{f * 100:.1f}%")


def money(v):
    f = num(v)
    if f is None:
        return "n/a"
    return ("-" if f < 0 else "+" if f > 0 else "") + "$" + format(abs(f), ",.2f")


def count(v):
    f = num(v)
    return "n/a" if f is None else f"{int(f):,}"


def dt(v):
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return (d.replace(tzinfo=PT) if d.tzinfo is None else d).astimezone(PT)
    except ValueError:
        return None


def fmt(d):
    return d.astimezone(PT).strftime("%b %-d, %Y %-I:%M %p PT") if d else "never"


def table(headers, rows):
    def c(v):
        return redact("n/a" if v is None else v).replace("|", "/").replace("\n", " ")
    return "\n".join(["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
                     + ["| " + " | ".join(c(x) for x in r) + " |" for r in rows])


class Report:
    def __init__(self, root):
        self.root = Path(root)
        self.now = datetime.now(PT)
        self.procs = []
        for line in run(["ps", "-eo", "pid=,args="]).splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) == 2 and parts[0] not in (str(os.getpid()), str(os.getppid())):
                if "__cursor_command" not in parts[1] and "sandbox_status.py" not in parts[1]:
                    self.procs.append(parts[1])
        self.cron = run(["crontab", "-l"])

    def p(self, rel):
        return self.root / rel

    def text(self, rel):
        try:
            return self.p(rel).read_text(errors="replace")
        except OSError:
            return ""

    def dict(self, rel):
        try:
            d = json.loads(self.text(rel))
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}

    def jsonl(self, rel):
        out = []
        for line in self.text(rel).splitlines():
            try:
                v = json.loads(line)
                if isinstance(v, dict):
                    out.append(v)
            except ValueError:
                pass
        return out

    def rel(self, p):
        return str(Path(p).relative_to(self.root))

    def glob(self, pattern):
        return sorted(self.root.glob(pattern))

    def latest(self, rels, exclude=()):
        if isinstance(rels, str):
            rels = [rels]
        best = None
        for rel in rels:
            paths = self.glob(rel) if any(c in rel for c in "*?[") else [self.p(rel)]
            for path in paths:
                items = []
                if path.is_file():
                    items = [path]
                elif path.is_dir():
                    for d, dirs, fs in os.walk(path):
                        dirs[:] = [x for x in dirs if x not in {"__pycache__", ".git", "node_modules", *exclude}]
                        items.extend(Path(d) / f for f in fs
                                     if f not in exclude and not f.startswith(".") and not f.endswith(".lock"))
                for f in items:
                    try:
                        t = f.stat().st_mtime
                    except OSError:
                        continue
                    if best is None or t > best:
                        best = t
        return datetime.fromtimestamp(best, PT) if best is not None else None

    def matching(self, pattern):
        rx = re.compile(pattern, re.I)
        return [a for a in self.procs if rx.search(a)]

    def build(self):
        rows, issues = [], []

        def add(name, status, last, scale, health):
            rows.append([name, status, fmt(last), scale, health])

        league = "research/sandbox_league"
        q = "research/freebuff_runs/queue/"
        queued = self.glob(q + "*PRO_BETTOR_SANDBOX_LEAGUE*")
        league_running = self.matching(r"sandbox_league/(?:league_runner|arenas/)|--name\s+\S*PRO_BETTOR_SANDBOX_LEAG")
        league_rows = self.jsonl(league + "/leaderboard.jsonl")
        meta = self.dict(league + "/run_summary.json")
        has_runner = self.p(league + "/league_runner.py").exists()
        has_board = self.p(league + "/LEADERBOARD.md").exists()
        league_last = self.latest([league, q + "*PRO_BETTOR_SANDBOX_LEAGUE*",
                                   "research/freebuff_runs/logs/*PRO_BETTOR_SANDBOX_LEAG*.status.json"],
                                  exclude=("TOOL_SCOUT.md", "tool_scout_wiring_queue.json"))
        if league_running:
            ls, lh = "running", "League build or simulation process is active."
        elif has_board and has_runner:
            ls, lh = "idle", "Leaderboard exists; no league process is active."
        elif queued:
            ls, lh = "stopped", "Waiting in the Freebuff queue; the original Dec 27 run failed before starting."
        else:
            ls, lh = "stopped", "No completed league run and no rebuild queued."
        if not has_board:
            issues.append("The six-captain Pro Bettor League has no completed leaderboard." +
                          (" Its rebuild is queued on Freebuff." if queued else ""))
        scale = "6 planned captains; planned 6,000–10,000 strategy agents; 0 completed rounds"
        if league_rows or meta or has_runner:
            parts = []
            agents = meta.get("agents", meta.get("n_agents"))
            if agents is not None:
                parts.append(f"{count(agents)} agents")
            parts.append(f"{len(league_rows)} leaderboard entries")
            if meta.get("generations") is not None:
                parts.append(f"{meta['generations']} generations")
            scale = "; ".join(parts)
        add("Pro Bettor Paper-Trading League", ls, league_last, scale, lh)

        for name, code, output in [
            ("Genetic Mutation Lab", "arena_genetic_lab.py", "GENETIC_LINEAGE.md"),
            ("Sportsbook vs Sharp-Bettor Arena", "arena_book_vs_sharp.py", "BOOK_VS_SHARP_FINDINGS.md"),
            ("Betting Courtroom", "arena_courtroom.py", None),
            ("Time-Machine Replay Dojo", "arena_replay_dojo.py", None),
            ("Bug-Bounty & Edge-Case Hunter", "arena_bug_bounty.py", None),
        ]:
            cp = f"{league}/arenas/{code}"
            op = f"{league}/arenas/{output}" if output else None
            if not self.p(cp).exists():
                h = "Not built." + (" Included in the league rebuild." if queued or league_running else "")
                if code == "arena_genetic_lab.py":
                    h += " The separate GPU society does evolve agents through mutation."
                add(name, "stopped", None, "0 agents; 0 rounds", h)
            else:
                active = self.matching(re.escape(code)) or self.matching(r"sandbox_league/league_runner")
                done = self.p(op).exists() if op else has_board
                add(name, "running" if active else "idle", self.latest([x for x in (cp, op) if x]),
                    "See Pro Bettor League", "Output recorded." if done else "Code exists; no output recorded yet.")

        scout = self.text(league + "/TOOL_SCOUT.md")
        m = re.search(r"Crawl cycles:\**\s*(\d+)", scout)
        active = self.matching(r"run_hidden_sharp_loop|hidden_sharp_crawler")
        add("Sandbox Tool Scout (support role)", "running" if active else ("idle" if scout else "stopped"),
            self.latest(league + "/TOOL_SCOUT.md"), "1 crawler; " + (f"{m.group(1)} cycles" if m else "cycles unrecorded"),
            "Collecting tools and data sources; findings await audit." if active else "No crawler process detected.")

        bs = "research/bettor_society"
        r1, r2 = self.dict(bs + "/out/summary.json"), self.dict(bs + "/out_r2/summary_r2.json")
        completed = int(bool(r1)) + int(bool(r2))
        fresh = []
        later = sorted(int(p.name[5:]) for p in self.glob(bs + "/round*") if re.fullmatch(r"round\d+", p.name) and p.is_dir())
        for n in later:
            fr = self.dict(f"{bs}/round{n}/promotion_verdicts.json").get("fresh", [])
            if fr:
                completed += 1
                fresh.extend(fr)
        active = self.matching(r"bettor_society/\S*(?:evolve|run_|deploy)\S*\.py|\bevolve_society\w*\.py")
        add("GPU bettor society", "running" if active else ("idle" if completed else "stopped"),
            self.latest(bs, exclude=("data", "data_r2")),
            f"{2048 * len(r1):,} agents / {len(r1)} markets in round 1; {2048 * len(r2):,} plus tree guilds / {len(r2)} markets in round 2; {completed} completed rounds",
            "Evolution process active." if active else "Completed batch experiment; not a continuously running world.")
        senator_files = [bs + "/out_r2/llm_senate_results.json", bs + "/round3/llm_text_senate_results.json"]
        add("GPU society LLM advisory senators",
            "running" if self.matching(r"llm_(?:advisory|text)_senators") else
            ("idle" if any(self.p(f).exists() for f in senator_files) else "stopped"),
            self.latest(senator_files), "3 senators; 150 games in round 2, 104 in round 3",
            "Trials completed; blended LLM advice did not improve accuracy.")

        sp = "research/spool_shadow"
        forecasts, slates = [], []
        for f in self.glob(sp + "/forecasts/*.jsonl"):
            rr = self.jsonl(self.rel(f))
            forecasts.extend(rr)
            if rr:
                slates.append(f.stem)
        grade = self.dict(sp + "/reports/latest_grade.json")
        settlements = self.dict(sp + "/settlement_cache.json")
        settled = [f for f in forecasts if settlements.get(f.get("ticker"), {}).get("result") in ("yes", "no")]
        waiter = self.matching(r"spool_shadow/third_slate_wait\.py")
        forecast_cron = "spool_shadow/swarm_runner.py" in self.cron
        cost = sum(num(f.get("est_cost_usd")) or 0 for f in forecasts)
        if self.matching(r"spool_shadow/swarm_runner\.py"):
            st, h = "running", "Generating forward shadow forecasts."
        elif len(slates) < 3 and (waiter or forecast_cron):
            st, h = "idle", "Between slates; another forecast run is scheduled."
        elif len(slates) < 3:
            st, h = "stopped", "Fewer than 3 required forecast slates; no further forecast run is scheduled."
        else:
            st, h = "idle", "Required forecast slates recorded; grading is separate."
        if len(slates) < 3:
            if waiter:
                issues.append("The Jan 1 Spool forecast run depends on a background waiter, which would not survive a box restart.")
            elif not forecast_cron:
                issues.append("Spool needs at least 3 forecast slates; no further forecast run is scheduled.")
        if "spool_shadow/grade.py" not in self.cron:
            issues.append("Spool grading is not present in the user crontab.")
        if cost >= 15:
            issues.append("Spool has reached its $15 spending stop.")
        add("Ideas bot DeepSeek swarm = Spool shadow test", st, self.latest([sp + "/forecasts", sp + "/reports"]),
            f"5 specialists × {len(forecasts):,} markets; 2 rounds; {len(slates)} forecast slates", h)

        sh = self.dict("research/shadow_arena/strategy_hit_rates.json")
        buckets = sh.get("by_bucket", {})
        tickets = sum(int(b.get("tickets", 0)) for b in buckets.values())
        pending = sum(int(b.get("pending", 0)) for b in buckets.values())
        sh_active = self.matching(r"shadow_arena/(?:run|grade)_shadow_arena")
        add("50-ticket Shadow Arena", "running" if sh_active else "stopped",
            self.latest(["research/shadow_arena/strategy_hit_rates.json", "research/shadow_arena/slates"]),
            f"{len(buckets)} strategies; {tickets} paper tickets; {len(sh.get('slates', []))} slate(s)",
            f"{pending} tickets pending; " + ("active." if sh_active else "no recurring run detected."))
        if tickets and not sh_active:
            issues.append("The separate 50-ticket Shadow Arena is stopped; no recurring run is scheduled.")

        dream = self.matching(r"dreamer/nightly_dreamer_loop|dreamer/nightly_dreamer\.py")
        add("Nightly Dreamer (related idea generator)", "running" if dream else "idle",
            self.latest("research/dreamer/last_dream_run.json"), "Nightly hypothesis generator; not a betting competition",
            "Scheduler loop is present between nightly runs." if dream else "No Dreamer loop detected.")
        for name, rel, desc in [
            ("Older self-loop experiments", "research/self_loop", "2 rounds"),
            ("Optimist/Pessimist experiment", "research/psych_experiment", "2 persona agents"),
            ("Historical game simulator", "research/game_sim", "Game-simulation code and staged data"),
            ("Historical mass strategy search", "research/mass_search", "Bulk strategy backtests"),
        ]:
            if self.p(rel).exists():
                active = self.matching(re.escape(rel) + "/")
                add(name, "running" if active else "stopped", self.latest(rel, exclude=("data",)), desc,
                    "Active." if active else "Historical component; not currently running.")
        known = {"sandbox", "sandbox_league", "bettor_society", "spool_shadow", "shadow_arena"}
        research = self.root / "research"
        for d in sorted(research.iterdir()) if research.is_dir() else []:
            if d.is_dir() and d.name not in known and KEYWORDS.search(d.name):
                rel = self.rel(d)
                add(f"Other: {rel}", "running" if self.matching(re.escape(rel) + "/") else "idle",
                    self.latest(rel), "See component files", "Discovered by directory name; review its outputs.")

        lanes = []
        watch = self.dict("research/compute_lanes_gb175/watchdog_state.json")
        a37 = watch.get("agent37") or {}
        a_procs = [a for a in self.matching(r"agent37_runner\.py\s+run") if re.match(r"\S*python\S*\s", a)]
        a_daemon = self.matching(r"agent37_247_daemon\.py")
        bal = num(a37.get("balance"))
        lanes.append(["Agent37", "running" if a_procs or (a37.get("running") or 0) > 0 else ("idle" if a_daemon else "stopped"),
                      fmt(self.latest("research/compute_lanes_gb175/agent37_outputs")),
                      f"{len(a_procs)} local batch controller(s); daemon {'up' if a_daemon else 'down'}; "
                      f"watchdog: {a37.get('running', 'n/a')} running, {a37.get('queue', 'n/a')} queued; balance "
                      + ("n/a" if bal is None else "$" + format(bal, ".2f")) + f" ({fmt(dt(watch.get('updated_at')))})"])
        budget = self.dict("research/runpod_gpu/runpod_budget_state.json")
        rp = watch.get("runpod_status") or {}
        rb = num(budget.get("balance_usd"))
        if budget.get("exhausted"):
            lanes.append(["Runpod", "stopped", fmt(self.latest("research/compute_lanes_gb175/runpod_outputs")),
                          "Credits exhausted" + ("" if rb is None else " (estimated balance " + ("-$" if rb < 0 else "$") + format(abs(rb), ".2f") + ")")
                          + "; compute switched to Agent37."])
        else:
            lanes.append(["Runpod", rp.get("status", "unknown"), fmt(self.latest("research/compute_lanes_gb175/runpod_outputs")),
                          f"Watchdog reports {rp.get('running_procs', 'n/a')} remote processes."])
        fb = self.matching(r"(?:^|\s)\S*run_freebuff\.py\s")
        fb_daemon = self.matching(r"(?:^|\s)(?:\S*/)?nonstop_daemon\.py")
        pending_q = [f for f in self.glob(q + "*") if f.is_file() and f.suffix.lower() in (".txt", ".md", ".prompt")]
        lanes.append(["Freebuff", "running" if fb else ("idle" if fb_daemon else "stopped"),
                      fmt(self.latest("research/freebuff_runs/logs/nonstop_daemon.log")),
                      f"{len(fb)} active job(s); {len(pending_q)} queued brief(s); daemon {'up' if fb_daemon else 'down'}"])
        oc = self.matching(r"run_opencode\.py\s")
        lanes.append(["OpenCode", "running" if oc else ("idle" if self.matching(r"opencode_daemon\.py") else "stopped"),
                      "n/a", f"{len(oc)} active job(s)"])
        da = self.matching(r"daex_247_daemon\.py")
        lanes.append(["DAEX", "running" if da else "stopped", "n/a",
                      "Supervisor daemon present; remote job activity not inferred." if da else "Supervisor daemon absent."])

        hybrid_live = ("def blend_3pm_hybrid" in self.text("research/live_snipe/promoted_mainline_models.py")
                       and self.p("research/live_snipe/artifacts/nba_prop_3pm_hybrid_parl_v1.pkl").exists())
        policy = self.dict("research/live_snipe/leg_policy_v2.json")
        ranking_live = bool(policy.get("alt_legtype_ranking")) and "def alt_legtype_adjustment" in self.text("research/live_snipe/leg_policy_v2.py")

        board = []

        def entry(name, pnl, roi, hit, n, unit, validation):
            board.append([name, money(pnl), pct(roi, True), pct(hit), f"{count(n)} {unit}" if n is not None else "n/a", validation])

        ranked_league = sorted(league_rows, key=lambda x: num(x.get("roi")) if num(x.get("roi")) is not None else -999, reverse=True)
        for x in ranked_league[:3]:
            entry(f"League: {x.get('agent', 'unknown')} {x.get('sport', '')} {x.get('market', '')}".strip(),
                  num(x.get("paper_pnl_usd")), num(x.get("roi")), num(x.get("hit_rate")), num(x.get("n")), "bets",
                  str(x.get("validation", "not recorded")))
        for x in [x for x in fresh if x.get("verdict") == "PROMOTE"][-2:]:
            label = x.get("candidate", "")
            live = hybrid_live and label == "NBA_PROP_3PM_HYBRID"
            entry("NBA three-pointers hybrid parliament" if label == "NBA_PROP_3PM_HYBRID" else label,
                  None, None, num(x.get("parl_100")), num(x.get("n")), "predictions",
                  f"Fresh historical out-of-sample; baseline {pct(x.get('base_100'))}; market {pct(x.get('market_100'))}; "
                  + ("live capped blend" if live else "research promotion"))

        score_paths = self.glob(bs + "/round*/alt_legtype_scorecard.csv")
        alts = []
        if score_paths:
            try:
                with score_paths[-1].open(newline="") as fh:
                    alts = list(csv.DictReader(fh))
            except OSError:
                pass

        def find_alt(sport, market, side, cov):
            return next((a for a in alts if a.get("sport") == sport and a.get("market") == market
                         and a.get("leg_side") == side and a.get("coverage") == cov), None)

        pooled = [a for a in alts if a.get("selection") == "parliament_side_first" and a.get("leg_side") == "both"
                  and a.get("coverage") == "10%" and (num(a.get("n")) or 0) >= 50]
        pooled.sort(key=lambda a: num(a.get("flat_roi")) if num(a.get("flat_roi")) is not None else -999, reverse=True)
        for a in pooled[:3]:
            roi, n = num(a.get("flat_roi")), num(a.get("n"))
            live = ranking_live and a.get("sport") == "NBA" and a.get("market") == "SPREAD"
            entry(f"{a['sport']} {a['market'].lower()} alternate lines, top 10% confidence",
                  roi * n if roi is not None and n is not None else None, roi, num(a.get("hit_rate")), n, "legs",
                  "Historical out-of-sample; real sportsbook prices, before fees; selected subset"
                  + ("; basis for live ranking boost" if live else ""))
        for market in (("NCAAB_ML", "NCAAF_ML") if not ranked_league else ("NCAAB_ML",)):
            t = r1.get(market, {}).get("parliament", {}).get("tiers", {}).get("35%", {})
            if t:
                entry(f"{market.split('_')[0]} moneyline parliament, top 35% confidence", None, None,
                      num(t.get("acc")), num(t.get("n")), "games",
                      f"Historical out-of-sample; market on same games {pct(t.get('mkt_acc'))}")

        for label, arm in [("DeepSeek swarm, unmodeled markets", "A_unmodeled"), ("DeepSeek swarm, modeled markets", "B_modeled")]:
            hits = n = 0
            pnl = stake = 0.0
            for f in settled:
                if f.get("arm") != arm or num(f.get("swarm_p_yes")) is None:
                    continue
                p = float(f["swarm_p_yes"])
                yes = p >= .5
                hit = int(yes == (settlements[f["ticker"]]["result"] == "yes"))
                ask = num(f.get("yes_ask") if yes else f.get("no_ask"))
                if ask is not None and .85 <= ask <= .95 and (p if yes else 1 - p) >= .85:
                    fee = math.ceil(round(.07 * ask * (1 - ask) * 100, 10)) / 100
                    n += 1
                    hits += hit
                    stake += ask + fee
                    pnl += (1 - ask - fee) if hit else -(ask + fee)
            entry(label + ", 85–95% band", pnl if n else None, pnl / stake if stake else None,
                  hits / n if n else None, n, "contracts", "Forward shadow, after fees; too few slates to validate")
        if buckets:
            k, b = sorted(buckets.items(), key=lambda kv: (num(kv[1].get("ticket_hit_rate")) or 0,
                                                          num(kv[1].get("leg_hit_rate")) or 0), reverse=True)[0]
            entry("Shadow Arena: " + k.replace("_", " "), None, None, num(b.get("ticket_hit_rate")),
                  int(b.get("won", 0)) + int(b.get("lost", 0)), "tickets",
                  f"Forward paper tickets; leg hit rate {pct(b.get('leg_hit_rate'))}; {len(sh.get('slates', []))} slate(s), not validated")
        board = board[:10]

        metrics = grade.get("metrics", {})
        out = [f"# Sandbox bettor world status — {self.now:%Y-%m-%d}", "",
               f"Generated {fmt(self.now)}. All betting results are simulated or paper results.", "",
               "## 1. Status", "", table(["Component", "Status", "Last activity", "Scale", "Health"], rows), "",
               "### Compute lanes", "", table(["Lane", "Status", "Latest activity", "Details"], lanes), "",
               "## 2. Leaderboard", "",
               "These are separate experiments, not one unified league. Alternate-line P&L assumes $1 staked per historical leg, before fees. "
               "Swarm P&L assumes one contract per qualifying leg, after fees.", "",
               table(["#", "Agent / strategy", "Paper P&L", "ROI", "Hit rate", "Sample", "Validation"],
                     [[i] + b for i, b in enumerate(board, 1)]), "",
               "### Forward swarm detail", "",
               f"{len(forecasts)} forecasts (" + ", ".join(f"{s}: {sum(1 for f in forecasts if f.get('slate_date') == s)}" for s in slates)
               + f"); {len(settled)} settled; cost " + "$" + format(cost, ".2f") + f". Latest grading: {fmt(dt(grade.get('generated_utc')))}.", ""]
        sw = []
        for key, mtr in metrics.items():
            if mtr.get("n"):
                band = mtr.get("band_85_95", {})
                sw.append([mtr.get("label", key), count(mtr["n"]), mtr.get("brier"), mtr.get("brier_mid"),
                           f"{band.get('hits', 0)}/{band.get('n', 0)}", pct(band.get("fee_adj_roi"), True)])
        if sw:
            out += [table(["Arm", "Settled", "Brier (lower is better)", "Kalshi midpoint Brier", "85–95% hits", "85–95% ROI after fees"], sw), ""]
        if buckets:
            out += ["### Shadow Arena detail", "",
                    table(["Strategy", "Tickets won/lost/pending", "Leg hit rate", "Settled legs"],
                          [[k.replace("_", " "), f"{b.get('won', 0)}/{b.get('lost', 0)}/{b.get('pending', 0)}",
                            pct(b.get("leg_hit_rate")), count(int(b.get("legs_won", 0)) + int(b.get("legs_lost", 0)))]
                           for k, b in buckets.items()]), ""]

        out += ["## 3. Ideas from the top bettors", "",
                "Most GPU agents are numerical models; their ideas are inferred from learned feature weights. "
                "The DeepSeek swarm saves probabilities but not its written reasons.", ""]
        elections = Counter()
        for d in r1.values():
            for party, wins in (d.get("party_wins") or {}).items():
                if isinstance(wins, (int, float)):
                    elections[party] += wins
        meanings = {
            "MINUTES_ROLE_HAWK": "Minutes, starting roles, rest, absences and blowout risk.",
            "SHARP_MARKET_FOLLOWER": "Line movement, sharp-versus-soft book disagreement and liquidity.",
            "FORM_MOMENTUM_HUNTER": "Recent form and sudden changes in efficiency.",
            "CONTRARIAN_FADER": "Fade overheated form and expect regression.",
            "SIDE_FIRST_PURIST": "Choose the main-line direction, then an alternate line in that direction.",
            "MATCHUP_NERD": "Offensive, defensive and physical matchups.",
            "TAIL_ALT_HUNTER": "High-probability alternate lines farther from the main line.",
            "CALIBRATION_QUANT": "Align predicted probabilities with observed frequencies.",
        }
        total = sum(elections.values())
        if total:
            out += [table(["GPU strategy family", "Round 1 elections won", "Emphasis"],
                          [[k, f"{v} ({v / total:.0%})", meanings.get(k, "")] for k, v in elections.most_common()]), ""]

        ideas = []
        for x in ranked_league[:3]:
            if x.get("description"):
                ideas.append([f"League: {x['description']}",
                              f"ROI {pct(x.get('roi'), True)}, hit rate {pct(x.get('hit_rate'))}, n={count(x.get('n'))}.",
                              str(x.get("validation", "not recorded"))])
        three = next((x for x in reversed(fresh) if x.get("candidate") == "NBA_PROP_3PM_HYBRID"), None)
        if three:
            ideas.append(["Combine specialized NBA three-point agents using recent shooting volume, missing teammates and bookmaker disagreement.",
                          f"{pct(three.get('parl_100'))} vs baseline {pct(three.get('base_100'))} on {count(three.get('n'))} fresh historical props; market favorite {pct(three.get('market_100'))}.",
                          "Live: default-enabled blend, capped at a 2 percentage-point change. It still trails the market." if hybrid_live else "Research only; live wiring not detected."])
        n10, n100 = find_alt("NBA", "SPREAD", "both", "10%"), find_alt("NBA", "SPREAD", "both", "100%")
        if n10 and n100:
            ideas.append(["Favor NBA alternate spreads when the side-first model has a strong main-line lean.",
                          f"Top 10%: {pct(n10.get('hit_rate'))} on {count(n10.get('n'))} legs, ROI {pct(n10.get('flat_roi'), True)}. All: {pct(n100.get('hit_rate'))} on {count(n100.get('n'))}. Before fees.",
                          "Live ranking boost." if ranking_live else "Not detected in live ranking."])
        nc = find_alt("NCAAB", "TOTAL", "both", "100%")
        if nc:
            ideas.append(["Trust college basketball alternate totals less until pace modeling improves.",
                          f"{pct(nc.get('hit_rate'))} hit rate vs {pct(nc.get('avg_ask'))} average price on {count(nc.get('n'))} legs.",
                          (("Live ranking penalty and a veto on college total YES legs." if policy.get("veto_ncaab_total_yes") else "Live ranking penalty.")
                           if ranking_live else "Not detected in live ranking.")])
        away, over = find_alt("NBA", "SPREAD", "neg", "20%"), find_alt("NBA", "TOTAL", "pos", "10%")
        se = []
        if away:
            se.append(f"NBA away spreads, top 20%: {pct(away.get('hit_rate'))}, n={count(away.get('n'))}, ROI {pct(away.get('flat_roi'), True)}")
        if over:
            se.append(f"NBA overs, top 10%: {pct(over.get('hit_rate'))}, n={count(over.get('n'))}, ROI {pct(over.get('flat_roi'), True)}")
        if se:
            ideas.append(["Split NBA alternate lines by side: confident away-team spreads and overs when pace supports scoring.",
                          "; ".join(se) + ". Before fees.", "Test next in a preregistered forward shadow test; these splits were discovered by examining results."])
        reb = r1.get("NBA_PROP_REB", {}).get("parliament", {}).get("tiers", {}).get("100%", {})
        if reb:
            ideas.append(["Use player absences and recent minutes to predict rebounds.",
                          f"Round 1 rebound parliament hit {pct(reb.get('acc'))} on {count(reb.get('n'))} games; opponent absences were its largest rebound weight (+0.49).",
                          "Test next with confirmed pregame lineups and rebound tracking."])
        nhl = r1.get("NHL_ML", {})
        if nhl:
            t = nhl.get("parliament", {}).get("tiers", {}).get("100%", {})
            ideas.append(["Pick NHL winners with expected-goal share and back-to-back fatigue.",
                          f"Round 1: {pct(t.get('acc'))} vs recorded market baseline {pct(t.get('mkt_acc'))} on {count(t.get('n'))} games; roughly equal to the existing model.",
                          "Test next against verified pregame prices and confirmed goalies; check the unusually weak market baseline."])
        ideas.append(["Give spread and total models new sports information.",
                      "Round 1–2 spreads and totals stayed near 50–52% across all games; adding tree models earned no round 2 promotion.",
                      "Test next: lineups, defensive matchups, pace, referees and KenPom college pace."])
        diffs = [abs(float(f["swarm_p_yes"]) - float(f["mid_yes"])) for f in forecasts
                 if num(f.get("swarm_p_yes")) is not None and num(f.get("mid_yes")) is not None]
        if diffs:
            a, b = metrics.get("arm_a_all", {}), metrics.get("arm_b_swarm_only", {})
            ideas.append(["Use five cheap DeepSeek specialists, followed by peer revision, to forecast uncovered markets.",
                          f"Average distance from Kalshi midpoint: {sum(diffs) / len(diffs) * 100:.1f} percentage points. "
                          f"Unmodeled Brier {a.get('brier', 'n/a')} vs midpoint {a.get('brier_mid', 'n/a')}; "
                          f"modeled-market Brier {b.get('brier', 'n/a')} vs midpoint {b.get('brier_mid', 'n/a')}.",
                          "Shadow only; preregistration prohibits direct live promotion. Future tests should add sports context and save reasons."])
        ideas.append(["Do not blend LLM injury-text or persona votes into the GPU parliament.",
                      "Round 3, 104 NBA games: numeric parliament 56.7%, injury-text senate 43.3%.", "Rejected; not promoted."])
        best, rocket = buckets.get("prot_plus_tail_boosters"), buckets.get("right_tail_rockets")
        if best and rocket:
            ideas.append(["Pair protected player floors with independent extreme-tail legs rather than using only high-rung breakout bets.",
                          f"Shadow Arena: floor-plus-tail tickets won {best.get('won', 0)}/{best.get('tickets', 0)}; breakout tickets won {rocket.get('won', 0)}/{rocket.get('tickets', 0)}.",
                          "Repeat on new forward slates before drawing conclusions."])
        out += [table(["Idea", "Evidence", "Live status / next step"], ideas), "", "## 4. Stalled, broken, and repair history", ""]
        out += [f"- {i}" for i in issues] or ["- No stalled components detected."]
        repairs = self.jsonl("research/sandbox/repair_log.jsonl")
        if repairs:
            out += ["", "### Recorded repairs", ""]
            out += [f"- {fmt(dt(r.get('at')))}: {r.get('action', '')}" for r in repairs[-20:]]
        out += ["", "## Sources and regeneration", "",
                "- research/sandbox_league/, research/bettor_society/, research/spool_shadow/, research/shadow_arena/",
                "- Compute: research/compute_lanes_gb175/watchdog_state.json, research/runpod_gpu/runpod_budget_state.json, local processes and user crontab.",
                "- Live wiring: research/live_snipe/promoted_mainline_models.py and research/live_snipe/leg_policy_v2.json.",
                "- Regenerate weekly: python3 research/sandbox/sandbox_status.py (or --stdout to print without writing).",
                "- GPU historical results exclude the Dec 28–Feb 25 final holdout. Spool is a separate forward shadow test beginning Dec 30.", ""]
        return redact("\n".join(out))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--stdout", action="store_true")
    args = ap.parse_args()
    r = Report(args.root.resolve())
    text = r.build()
    if args.stdout:
        print(text, end="")
        return
    out = args.out or args.root.resolve() / "research" / "sandbox" / f"SANDBOX_STATUS_{r.now:%Y-%m-%d}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(text)
    tmp.replace(out)
    print(out)


if __name__ == "__main__":
    main()
