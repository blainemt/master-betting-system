#!/usr/bin/env python3
"""Sample inventory only: dates, counts, field coverage. NO hit rates, NO model scores."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = Path("/workspace/master-betting/research/quant_models_2026-11-30/SAMPLE_INVENTORY.md")
BARRED_DAYS = {"2026-11-28", "2026-11-29"}


def is_barred_day(s) -> bool:
    if s is None:
        return False
    t = str(s)
    return t[:10] in BARRED_DAYS


def section(lines, title):
    lines.append(f"\n## {title}\n")


def main():
    lines = [
        "# Sample inventory (no outcomes)",
        "",
        "Written 2026-11-30 before model scoring. Counts and field coverage only.",
        "No hit rates, no Brier, no log loss, no ROI, no miss ratios.",
        "Barred window for fitting/choosing: 2026-11-28 and 2026-11-29.",
        "",
    ]

    # ----- k_legs -----
    section(lines, "k_legs.parquet (research/mass_search/data/k_legs.parquet)")
    kl = pd.read_parquet(ROOT / "research/mass_search/data/k_legs.parquet")
    lines.append(f"- rows: {len(kl):,}")
    lines.append(f"- columns: {list(kl.columns)}")
    days = sorted(kl["day"].dropna().astype(str).unique())
    lines.append(f"- day min/max: {days[0] if days else None} .. {days[-1] if days else None}")
    lines.append(f"- n unique days: {len(days)}")
    lines.append(f"- days: {days}")
    barred = kl["day"].astype(str).isin(BARRED_DAYS)
    lines.append(f"- rows on barred Nov 28-29: {int(barred.sum()):,}")
    use = kl.loc[~barred].copy()
    lines.append(f"- rows excluding barred days: {len(use):,}")
    lines.append(f"- n unique games (col game, excl barred): {use['game'].nunique()}")
    lines.append(f"- n unique event_id (excl barred): {use['event_id'].nunique()}")
    lines.append(f"- n unique tickers (excl barred): {use['ticker'].nunique()}")
    lines.append(f"- league counts (excl barred): {use['league'].value_counts(dropna=False).to_dict()}")
    lines.append(f"- family counts (excl barred): {use['family'].value_counts(dropna=False).to_dict()}")
    lines.append(f"- mtype counts (excl barred): {use['mtype'].value_counts(dropna=False).to_dict()}")
    ask_ok = use["ask"].notna() & (use["ask"] > 0) & (use["ask"] < 1)
    model_ok = use["model_p"].notna()
    y_ok = use["y"].notna()
    tts = use["tts_h"]
    timed = tts.notna() & (tts > 0)
    lines.append(f"- n with ask in (0,1) excl barred: {int(ask_ok.sum()):,}")
    lines.append(f"- ask min/max where present excl barred: {use.loc[ask_ok,'ask'].min()} .. {use.loc[ask_ok,'ask'].max()}")
    lines.append(f"- n with model_p excl barred: {int(model_ok.sum()):,}")
    lines.append(f"- n with graded y (non-null only, no rate) excl barred: {int(y_ok.sum()):,}")
    lines.append(f"- n with tts_h > 0 (quote before start, excl barred): {int(timed.sum()):,}")
    lines.append(f"- tts_h min/median/max excl barred (non-null): "
                 f"{tts.dropna().min() if tts.notna().any() else None} / "
                 f"{float(tts.dropna().median()) if tts.notna().any() else None} / "
                 f"{tts.dropna().max() if tts.notna().any() else None}")
    complete = ask_ok & model_ok & y_ok & timed
    lines.append(f"- n complete (ask+model_p+y+tts_h>0) excl barred: {int(complete.sum()):,}")
    lines.append(f"- n complete games: {use.loc[complete,'game'].nunique()}")
    lines.append(f"- n complete days: {sorted(use.loc[complete,'day'].astype(str).unique())}")
    # high-ask coverage (IDEA-59 note)
    lines.append(f"- n ask > 0.90 excl barred: {int((use['ask'] > 0.90).sum()):,}")
    lines.append(f"- n ask >= 0.90 excl barred: {int((use['ask'] >= 0.90).sum()):,}")
    # features for minutes
    for c in ["proj_min", "blowout_high", "rest", "opp_rest", "injury"]:
        if c in use.columns:
            lines.append(f"- n non-null {c} excl barred: {int(use[c].notna().sum()):,}")

    # day counts
    lines.append("\nDay counts excl barred (n rows / n with complete fields):")
    for d, g in use.groupby(use["day"].astype(str)):
        c = int((g["ask"].notna() & (g["ask"] > 0) & (g["ask"] < 1) & g["model_p"].notna() & g["y"].notna() & (g["tts_h"] > 0)).sum())
        lines.append(f"- {d}: n={len(g):,} complete={c:,} games={g['game'].nunique()}")

    # ----- real_kalshi_combos -----
    section(lines, "data/real_kalshi_combos.jsonl")
    combos = []
    with (ROOT / "data/real_kalshi_combos.jsonl").open() as f:
        for line in f:
            if line.strip():
                combos.append(json.loads(line))
    lines.append(f"- n records: {len(combos)}")
    # dates from placed_at / ts_pt / date / fill_pt / ledgered_at
    date_fields = ["placed_at", "ts_pt", "date", "fill_pt", "ledgered_at", "fill_time_utc", "fill_ts_utc", "placed_pt", "executed_ts"]
    date_vals = []
    barred_combo = 0
    has_legs = 0
    has_legs_file = 0
    has_result_field = 0  # presence only
    has_joint_model = 0
    has_prod_ask = 0
    modes = Counter()
    sources = Counter()
    n_leg_counts = Counter()
    for rec in combos:
        modes[str(rec.get("mode"))] += 1
        sources[str(rec.get("source"))[:80]] += 1
        if rec.get("legs"):
            has_legs += 1
            n_leg_counts[len(rec["legs"])] += 1
        if rec.get("legs_file"):
            has_legs_file += 1
        if rec.get("n_legs") is not None:
            n_leg_counts[f"n_legs_field={rec['n_legs']}"] += 1
        if any(k in rec for k in ("result", "won", "leg_hits", "pnl")):
            has_result_field += 1
        if any(k in rec and rec[k] is not None for k in ("joint_model", "model_joint", "joint_honest", "joint_calibrated", "joint_blend", "joint_shrunk")):
            has_joint_model += 1
        if rec.get("prod_ask") is not None or rec.get("ask_joint") is not None:
            has_prod_ask += 1
        raw_dates = [rec.get(k) for k in date_fields if rec.get(k)]
        day = None
        for v in raw_dates:
            s = str(v)
            # normalize
            if "T" in s:
                day = s[:10]
            elif len(s) >= 10 and s[4] == "-":
                day = s[:10]
            if day:
                break
        if day:
            date_vals.append(day)
            if day in BARRED_DAYS:
                barred_combo += 1
    date_vals_sorted = sorted(date_vals)
    lines.append(f"- records with a parseable date: {len(date_vals)}")
    lines.append(f"- date min/max: {date_vals_sorted[0] if date_vals_sorted else None} .. {date_vals_sorted[-1] if date_vals_sorted else None}")
    lines.append(f"- date counts: {dict(Counter(date_vals))}")
    lines.append(f"- records dated Nov 28-29 (do not use settlements to fit/choose): {barred_combo}")
    lines.append(f"- records with embedded legs: {has_legs}")
    lines.append(f"- records with legs_file: {has_legs_file}")
    lines.append(f"- records with a result/won/leg_hits/pnl field present (not the value): {has_result_field}")
    lines.append(f"- records with a joint-model field present: {has_joint_model}")
    lines.append(f"- records with prod_ask or ask_joint: {has_prod_ask}")
    lines.append(f"- mode counts: {dict(modes)}")
    lines.append(f"- n_legs observations (mixed field types): {len(n_leg_counts)} buckets; sample {list(n_leg_counts.items())[:20]}")
    # legs_file existence
    missing_lf = 0
    existing_lf = 0
    lf_examples = []
    for rec in combos:
        lf = rec.get("legs_file")
        if not lf:
            continue
        p = Path(lf)
        if not p.is_absolute():
            p = ROOT / lf
        if p.exists():
            existing_lf += 1
            if len(lf_examples) < 5:
                lf_examples.append(str(p))
        else:
            missing_lf += 1
    lines.append(f"- legs_file exists on disk: {existing_lf}; missing: {missing_lf}")
    lines.append(f"- example legs_files: {lf_examples}")

    # ----- paper trial tickets (file list only; do not open Nov 28-29 grades) -----
    section(lines, "Paper-trial ticket files (names/counts only for barred days)")
    pt = ROOT / "data/paper_trial_2026-11-06_to_2026-12-05"
    day_dirs = sorted([p for p in (pt / "days").iterdir() if p.is_dir() and not p.name.startswith("_")])
    lines.append(f"- day dirs: {[p.name for p in day_dirs]}")
    for d in day_dirs:
        ticket = d / "tickets.json"
        grades = d / "grades.json"
        if d.name in BARRED_DAYS:
            lines.append(f"- {d.name}: BARRED; tickets.json exists={ticket.exists()}; grades.json exists={grades.exists()} (NOT OPENED)")
            continue
        n_t = n_g = None
        n_legs_total = 0
        n_tickets = 0
        n_games = set()
        if ticket.exists():
            try:
                obj = json.loads(ticket.read_text())
                # structure varies
                tickets = obj if isinstance(obj, list) else obj.get("tickets") or obj.get("slips") or obj
                if isinstance(tickets, dict):
                    # maybe dict of tickets
                    if "tickets" in tickets:
                        tickets = tickets["tickets"]
                    else:
                        tickets = list(tickets.values()) if all(isinstance(v, (dict, list)) for v in tickets.values()) else [tickets]
                if isinstance(tickets, list):
                    n_tickets = len(tickets)
                    for t in tickets:
                        if not isinstance(t, dict):
                            continue
                        legs = t.get("legs") or t.get("picks") or []
                        n_legs_total += len(legs)
                        for leg in legs:
                            if isinstance(leg, dict):
                                g = leg.get("game") or leg.get("event_id") or leg.get("event")
                                if g:
                                    n_games.add(str(g))
            except Exception as e:
                lines.append(f"- {d.name}: failed to parse tickets.json: {type(e).__name__}: {e}")
                continue
        lines.append(f"- {d.name}: tickets.json exists={ticket.exists()} n_tickets={n_tickets} n_leg_slots={n_legs_total} n_games_mentioned={len(n_games)} grades.json exists={grades.exists()} (grades not scored here)")

    rolling = pt / "rolling_50_100"
    if rolling.exists():
        r_tickets = sorted(rolling.glob("routine_tickets_*.json"))
        r_grades = sorted(rolling.glob("routine_grades_*.json"))
        lines.append(f"- rolling ticket files: {[p.name for p in r_tickets]}")
        lines.append(f"- rolling grade files: {[p.name for p in r_grades]} (Nov 28-29 grade files listed but not opened)")

    # ----- exp43 cache date span from filenames / a processed result if present without peeking barred outcomes -----
    section(lines, "Strategy Lab caches (read-only reuse allowed; date filter required)")
    exp43 = ROOT / "research/strategy_lab/exp43_cache"
    n_cb = len(list(exp43.glob("cb_*.json"))) if exp43.exists() else 0
    lines.append(f"- exp43_cache candle files: {n_cb}")
    # real_legs_graded.json — presence and date keys only
    rl = ROOT / "research/strategy_lab/real_legs_graded.json"
    if rl.exists():
        try:
            obj = json.loads(rl.read_text())
            if isinstance(obj, list):
                lines.append(f"- real_legs_graded.json: list n={len(obj)}")
                if obj and isinstance(obj[0], dict):
                    lines.append(f"  keys: {sorted(obj[0].keys())}")
            elif isinstance(obj, dict):
                lines.append(f"- real_legs_graded.json: dict keys={list(obj.keys())[:30]} n_keys={len(obj)}")
        except Exception as e:
            lines.append(f"- real_legs_graded.json: parse failed {e}")

    # look for already-built processed frames in strategy_lab
    for p in sorted((ROOT / "research/strategy_lab").glob("*.json")):
        if p.name.startswith("exp") and "result" in p.name.lower():
            lines.append(f"- results file present (not opened for scores): {p.name} size={p.stat().st_size}")

    # ----- minutes / box -----
    section(lines, "Minutes / box inputs")
    box = ROOT / "data/raw/nba_box"
    if box.exists():
        files = list(box.rglob("*"))
        files = [p for p in files if p.is_file()]
        lines.append(f"- data/raw/nba_box files: {len(files)}")
        # sample names
        lines.append(f"- sample paths: {[str(p.relative_to(box)) for p in files[:8]]}")
        # date-like names
        names = [p.name for p in files]
        lines.append(f"- unique suffixes: {Counter(p.suffix for p in files)}")
    else:
        lines.append("- data/raw/nba_box missing")

    # k_legs already has proj_min etc.

    # ----- LEDGER / real bets for Kelly -----
    section(lines, "Real-ticket sources for paper Kelly replay")
    ledger = ROOT / "research/bankroll_scaling/LEDGER.md"
    lines.append(f"- LEDGER.md exists: {ledger.exists()} size={ledger.stat().st_size if ledger.exists() else 0}")
    rb = ROOT / "data/real_bets"
    if rb.exists():
        rbf = list(rb.rglob("*"))
        lines.append(f"- data/real_bets files: {len(rbf)}")
        lines.append(f"- sample: {[str(p.relative_to(rb)) for p in rbf[:20]]}")

    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT} lines={len(lines)}")


if __name__ == "__main__":
    main()
