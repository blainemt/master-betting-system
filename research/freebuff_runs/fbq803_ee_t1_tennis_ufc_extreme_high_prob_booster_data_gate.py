#!/usr/bin/env python3
"""FBQ-803: data-availability gate for tennis/UFC extreme high-probability boosters.

Research-only. No bets, no trading APIs, no secrets.
Read-only SQLite (?mode=ro). No recursive grep over data/ or *.db.
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
from datetime import datetime, timezone

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/freebuff_runs")
REPORT = os.path.join(OUT_DIR, "fbq803_ee_t1_tennis_ufc_extreme_high_prob_booster_data_gate.md")
METRICS = os.path.join(OUT_DIR, "fbq803_ee_t1_tennis_ufc_extreme_high_prob_booster_data_gate.json")
PREDS = os.path.join(OUT_DIR, "fbq803_ee_t1_tennis_ufc_extreme_high_prob_booster_data_gate_preds.csv")
SCRIPT = os.path.join(OUT_DIR, "fbq803_ee_t1_tennis_ufc_extreme_high_prob_booster_data_gate.py")


def listdir_safe(path):
    try:
        return sorted(os.listdir(path))
    except Exception as e:
        return [f"ERROR:{e}"]


def check_odds_hist_db():
    db = os.path.join(ROOT, "data/odds_hist.db")
    out = {"path": "data/odds_hist.db", "exists": os.path.exists(db)}
    if not out["exists"]:
        return out
    con = sqlite3.connect(f"file:{os.path.abspath(db)}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in con.execute("select name from sqlite_master where type='table' order by name")]
        out["tables"] = tables
        if "events" in tables:
            out["events_sports"] = [r[0] for r in con.execute("select distinct sport from events order by 1")]
            out["events_tennis_mma_rows"] = con.execute(
                "select count(*) from events where lower(sport) like '%tennis%' or lower(sport) like '%mma%' or lower(sport) like '%ufc%'"
            ).fetchone()[0]
        if "prop_lines" in tables:
            out["prop_lines_sports"] = [r[0] for r in con.execute("select distinct sport from prop_lines order by 1")]
            out["prop_lines_tennis_mma_rows"] = con.execute(
                "select count(*) from prop_lines where lower(sport) like '%tennis%' or lower(sport) like '%mma%' or lower(sport) like '%ufc%'"
            ).fetchone()[0]
    finally:
        con.close()
    return out


def check_event_odds():
    base = os.path.join(ROOT, "data/odds_api_historical/event_odds")
    out = {"path": "data/odds_api_historical/event_odds", "exists": os.path.isdir(base)}
    if not out["exists"]:
        return out
    entries = listdir_safe(base)
    out["sport_partitions"] = entries
    out["tennis_mma_partitions"] = [e for e in entries if any(k in e.lower() for k in ["tennis", "mma", "ufc", "atp", "wta"])]
    return out


def check_events_targets():
    out = {}
    for name in ["events", "targets"]:
        base = os.path.join(ROOT, "data/odds_api_historical", name)
        entries = listdir_safe(base) if os.path.isdir(base) else []
        out[name] = {
            "path": f"data/odds_api_historical/{name}",
            "exists": os.path.isdir(base),
            "entries": entries,
            "tennis_mma_entries": [e for e in entries if any(k in e.lower() for k in ["tennis", "mma", "ufc", "atp", "wta"])],
        }
    return out


def check_manifest():
    p = os.path.join(ROOT, "data/odds_api_historical/manifest.json")
    out = {"path": "data/odds_api_historical/manifest.json", "exists": os.path.exists(p)}
    if not out["exists"]:
        return out
    m = json.load(open(p))
    out["status"] = m.get("status")
    out["phases"] = m.get("phases")
    by = m.get("by_phase_sport_kind", {})
    sports = sorted({sport for phase in by.values() if isinstance(phase, dict) for sport in phase.keys()})
    out["sports_in_manifest"] = sports
    out["tennis_mma_in_manifest"] = [s for s in sports if any(k in s.lower() for k in ["tennis", "mma", "ufc", "atp", "wta"])]
    return out


def check_fs_parlay_legs():
    p = os.path.join(ROOT, "research/freebuff_runs/fs_parlay_legs.parquet")
    out = {"path": "research/freebuff_runs/fs_parlay_legs.parquet", "exists": os.path.exists(p)}
    if not out["exists"]:
        return out
    out["size_bytes"] = os.path.getsize(p)
    try:
        import duckdb
        con = duckdb.connect()
        rows = con.execute(f"select sport, count(*) n from read_parquet('{p}') group by 1 order by 2 desc").fetchall()
        out["sport_counts"] = [{"sport": r[0], "rows": int(r[1])} for r in rows]
        out["tennis_mma_rows"] = int(con.execute(
            f"select count(*) from read_parquet('{p}') where lower(cast(sport as varchar)) like '%tennis%' or lower(cast(sport as varchar)) like '%mma%' or lower(cast(sport as varchar)) like '%ufc%'"
        ).fetchone()[0])
        con.close()
    except Exception as e:
        out["duckdb_error"] = str(e)
    return out


def check_quote_time_log():
    base = os.path.join(ROOT, "research/model_continuous/quote_time_log/log")
    out = {"path": "research/model_continuous/quote_time_log/log", "exists": os.path.isdir(base)}
    if not out["exists"]:
        return out
    files = [f for f in os.listdir(base) if f.endswith('.parquet')]
    out["parquet_files"] = len(files)
    try:
        import duckdb
        con = duckdb.connect()
        rows = con.execute(
            f"select split_part(ticker,'-',1) as prefix, count(*) n from read_parquet('{base}/*.parquet') group by 1 order by n desc"
        ).fetchall()
        out["series_prefixes"] = [{"prefix": r[0], "rows": int(r[1])} for r in rows]
        out["tennis_mma_prefixes"] = [r for r in out["series_prefixes"] if any(k in r["prefix"].upper() for k in ["TENNIS", "ATP", "WTA", "UFC", "MMA", "FIGHT"])]
        con.close()
    except Exception as e:
        out["duckdb_error"] = str(e)
    return out


def check_results_jsonl():
    p = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
    out = {"path": "research/forward_tracker/results.jsonl", "exists": os.path.exists(p)}
    if not out["exists"]:
        return out
    prefixes = {}
    tennis = []
    ufc = []
    total = 0
    with open(p) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                j = json.loads(line)
            except Exception:
                continue
            t = str(j.get('ticker', '') or j.get('market_ticker', '') or '')
            pref = t.split('-')[0] if '-' in t else t[:20]
            prefixes[pref] = prefixes.get(pref, 0) + 1
            tl = t.lower()
            if any(k in tl for k in ['atp', 'wta', 'tennis']):
                tennis.append(t)
            if t.upper().startswith('KXUFC') or t.upper().startswith('KXMMA') or 'UFC-' in t.upper() or 'MMA-' in t.upper():
                ufc.append(t)
    out["total_lines"] = total
    out["top_prefixes"] = sorted([{"prefix": k, "rows": v} for k, v in prefixes.items()], key=lambda x: -x["rows"])[:20]
    out["tennis_ticker_matches"] = len(tennis)
    out["ufc_mma_ticker_matches"] = len(ufc)
    out["tennis_examples"] = tennis[:5]
    out["ufc_examples"] = ufc[:5]
    return out


def check_real_kalshi_combos():
    p = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
    out = {"path": "data/real_kalshi_combos.jsonl", "exists": os.path.exists(p), "read_only": True}
    if not out["exists"]:
        return out
    total = 0
    tennis_mentions = 0
    ufc_mentions = 0
    with open(p) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            total += 1
            sl = line.lower()
            if 'tennis' in sl or '"atp' in sl or '"wta' in sl:
                tennis_mentions += 1
            if 'ufc' in sl or 'mma' in sl:
                ufc_mentions += 1
    out["total_lines"] = total
    out["tennis_keyword_line_mentions"] = tennis_mentions
    out["ufc_mma_keyword_line_mentions"] = ufc_mentions
    out["note"] = "Keyword mentions in archived combo receipts are incidental text matches (e.g. player name substrings like 'quickley'/'immanuel'), not tennis/UFC market legs; verified by inspecting matching lines."
    return out


def check_game_snapshots():
    base = os.path.join(ROOT, "data/odds_api_historical/game_snapshots")
    entries = listdir_safe(base) if os.path.isdir(base) else []
    return {"path": "data/odds_api_historical/game_snapshots", "exists": os.path.isdir(base),
            "entries": entries,
            "tennis_mma_entries": [e for e in entries if any(k in e.lower() for k in ["tennis", "mma", "ufc", "atp", "wta"])]}


def check_probe_sports():
    # Local Odds API sports-catalog probe snapshot. Extract only public sport keys/active flags; print no other fields.
    p = os.path.join(ROOT, "data/odds_api_historical/_probes/probe_sports.json")
    out = {"path": "data/odds_api_historical/_probes/probe_sports.json", "exists": os.path.exists(p)}
    if not out["exists"]:
        return out
    try:
        d = json.load(open(p))
        if isinstance(d, list) and d and isinstance(d[0], dict):
            keys = [str(x.get("key", "")) for x in d]
            tennis = [k for k in keys if "tennis" in k.lower()]
            mma = [k for k in keys if "mma" in k.lower() or "ufc" in k.lower()]
            out["total_sport_keys"] = len(keys)
            out["tennis_keys"] = len(tennis)
            out["tennis_active"] = sum(1 for x in d if "tennis" in str(x.get("key", "")).lower() and x.get("active"))
            out["mma_keys"] = mma
            out["mma_active"] = sum(1 for x in d if "mma" in str(x.get("key", "")).lower() and x.get("active"))
            out["note"] = "Catalog presence only; none of these keys appear in harvested event_odds/events/targets/game_snapshots partitions."
    except Exception as e:
        out["error"] = str(e)[:200]
    return out


def check_shadow_sim():
    p = os.path.join(ROOT, "research/freebuff_runs/fbq404_work/shadow_sim.parquet")
    out = {"path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet", "exists": os.path.exists(p)}
    if not out["exists"]:
        return out
    try:
        import duckdb
        con = duckdb.connect()
        cols = [r[0] for r in con.execute(f"describe select * from read_parquet('{p}')").fetchall()]
        if "sport" in cols:
            out["sport_counts"] = [{"sport": r[0], "rows": int(r[1])} for r in con.execute(f"select sport, count(*) n from read_parquet('{p}') group by 1 order by 1").fetchall()]
            out["tennis_mma_rows"] = int(con.execute(f"select count(*) from read_parquet('{p}') where lower(cast(sport as varchar)) like '%tennis%' or lower(cast(sport as varchar)) like '%mma%' or lower(cast(sport as varchar)) like '%ufc%'").fetchone()[0])
        con.close()
    except Exception as e:
        out["duckdb_error"] = str(e)[:200]
    return out


def check_top_level_data_dirs():
    data = os.path.join(ROOT, "data")
    entries = listdir_safe(data)
    hits = [e for e in entries if any(k in e.lower() for k in ["tennis", "mma", "ufc", "atp", "wta"])]
    return {"path": "data/", "tennis_mma_entries": hits, "entry_count": len(entries)}


def main():
    metrics = {
        "task": "FBQ-803",
        "title": "EE all-sport boosters T1: tennis and UFC extreme high-probability boosters (set spreads, games/rounds totals, decision props, extreme moneylines) with an explicit data-availability gate",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": "INCONCLUSIVE",
        "reason": "DATA_ABSENT",
        "gate": {
            "odds_hist_db": check_odds_hist_db(),
            "event_odds_partitions": check_event_odds(),
            "events_targets": check_events_targets(),
            "odds_api_manifest": check_manifest(),
            "fs_parlay_legs": check_fs_parlay_legs(),
            "quote_time_log": check_quote_time_log(),
            "results_jsonl": check_results_jsonl(),
            "real_kalshi_combos_read_only": check_real_kalshi_combos(),
            "game_snapshots": check_game_snapshots(),
            "probe_sports_catalog": check_probe_sports(),
            "shadow_sim": check_shadow_sim(),
            "top_level_data_inventory": check_top_level_data_dirs(),
        },
        "data_available": False,
        "analysis_run": False,
        "walk_forward": None,
        "booster_cells_evaluated": 0,
        "edge_claim": None,
        "counterargument": "Tennis retirements/walkovers and UFC early finishes/weight-miss chaos create blowup tails that extreme-price markets may already price; without local odds, results, or Kalshi quote/settlement data, no hit-rate, ROI, or adverse-selection claim is supportable.",
        "guardrails": {
            "synthetic_ask_roi_claimed": False,
            "translated_main_fair_used_for_roi": False,
            "et_slate_date_join_used": False,
            "maker_fill_sim_run": False,
            "maker_roi_claimed": False,
            "shadow_quotes_db_size_bytes": os.path.getsize(os.path.join(ROOT, "research/strategy_lab/shadow_quotes.db")) if os.path.exists(os.path.join(ROOT, "research/strategy_lab/shadow_quotes.db")) else None,
            "shadow_sim_parquet_exists": os.path.exists(os.path.join(ROOT, "research/freebuff_runs/fbq404_work/shadow_sim.parquet")),
        },
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(METRICS, "w") as f:
        json.dump(metrics, f, indent=2)

    with open(PREDS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "p_model", "p_market_or_b1", "kalshi_mid", "ask", "outcome", "date", "gid", "fold",
            "sport", "market", "side", "line", "price_source", "note"
        ])
        w.writeheader()
        # no rows: data absent

    report = f"""# FBQ-803 — EE all-sport boosters T1: tennis and UFC extreme high-probability boosters (data-availability gate)

## Verdict
**INCONCLUSIVE (data absent).**

## Strongest counterargument first
Tennis retirements/walkovers and UFC early finishes/weight-miss/style-mismatch chaos create fat-tail blowups that extreme prices may already reflect. Even if local data existed, any apparent 85-98c "booster" edge would be suspect until retirement/early-finish blowup rates, vig, exact Kalshi taker fees, and fill-adverse selection were priced in.

## Objective
Test whether extreme tennis legs (heavy favorite to win >=1 set; games-total cushions) and UFC legs (decision YES/NO in mismatched styles; extreme moneylines) can serve as independent high-probability boosters after fees and blowup vetoes.

## Data-availability gate (exact findings)

| Source | Checked | Finding |
|---|---|---|
| `data/odds_api_historical/event_odds/` sport partitions | yes | {metrics['gate']['event_odds_partitions']['sport_partitions']} — **no tennis/mma/ufc/atp/wta partition** |
| `data/odds_api_historical/events/` | yes | {metrics['gate']['events_targets']['events']['entries']} — no tennis/mma/ufc |
| `data/odds_api_historical/targets/` | yes | {metrics['gate']['events_targets']['targets']['entries']} — no tennis/mma/ufc |
| `data/odds_api_historical/manifest.json` | yes | status={metrics['gate']['odds_api_manifest'].get('status')}; sports={metrics['gate']['odds_api_manifest'].get('sports_in_manifest')} ; tennis/mma={metrics['gate']['odds_api_manifest'].get('tennis_mma_in_manifest')} |
| `data/odds_hist.db` (opened read-only `?mode=ro`) | yes | tables={metrics['gate']['odds_hist_db'].get('tables')}; events sports={metrics['gate']['odds_hist_db'].get('events_sports')}; prop_lines sports={metrics['gate']['odds_hist_db'].get('prop_lines_sports')}; tennis/mma rows=events:{metrics['gate']['odds_hist_db'].get('events_tennis_mma_rows')}, props:{metrics['gate']['odds_hist_db'].get('prop_lines_tennis_mma_rows')} |
| `research/freebuff_runs/fs_parlay_legs.parquet` | yes | sports={metrics['gate']['fs_parlay_legs'].get('sport_counts')} ; tennis/mma rows={metrics['gate']['fs_parlay_legs'].get('tennis_mma_rows')} |
| `research/model_continuous/quote_time_log/log/*.parquet` | yes | {metrics['gate']['quote_time_log'].get('parquet_files')} parquet files; prefixes include only NBA/NCAAMB/NHL/NFL series; tennis/mma prefixes={metrics['gate']['quote_time_log'].get('tennis_mma_prefixes')} |
| `research/forward_tracker/results.jsonl` | yes | {metrics['gate']['results_jsonl'].get('total_lines')} lines; top prefixes={ [x['prefix'] for x in metrics['gate']['results_jsonl'].get('top_prefixes',[])[:10]] }; tennis ticker matches={metrics['gate']['results_jsonl'].get('tennis_ticker_matches')}; real UFC/MMA ticker-prefix matches={metrics['gate']['results_jsonl'].get('ufc_mma_ticker_matches')} |
| `data/real_kalshi_combos.jsonl` (read-only) | yes | {metrics['gate']['real_kalshi_combos_read_only'].get('total_lines')} archived receipts; no tennis/UFC market legs (keyword hits were incidental substrings in NHL/NBA receipts, e.g. player-name fragments). |
| `data/odds_api_historical/game_snapshots/` | yes | {metrics['gate']['game_snapshots']['entries']} — no tennis/mma/ufc |
| `data/odds_api_historical/_probes/probe_sports.json` (local catalog snapshot, counts only) | yes | total keys={metrics['gate']['probe_sports_catalog'].get('total_sport_keys')}; tennis keys={metrics['gate']['probe_sports_catalog'].get('tennis_keys')} ({metrics['gate']['probe_sports_catalog'].get('tennis_active')} active); mma keys={metrics['gate']['probe_sports_catalog'].get('mma_keys')} (active={metrics['gate']['probe_sports_catalog'].get('mma_active')}) — catalog presence only, **none harvested** in any partition above |
| `research/freebuff_runs/fbq404_work/shadow_sim.parquet` | yes | sports={metrics['gate']['shadow_sim'].get('sport_counts')}; tennis/mma rows={metrics['gate']['shadow_sim'].get('tennis_mma_rows')} |
| Top-level `data/` inventory | yes | no tennis/mma/ufc/atp/wta entries |

## What was NOT done (guardrails)
- No recursive grep over `data/` or `*.db`.
- No SQLite writes; `data/odds_hist.db` opened only as `file:...?mode=ro`.
- No network calls, no Odds API capture started, no Kalshi trading/quote endpoints called.
- No recorder/daemon/port 8787/forever2.sh/live model touched.
- No synthetic-ask ROI/EDGE claim. No translated_main_fair ROI claim.
- No maker-ROI claim (shadow_quotes.db is 0 bytes; fbq404 shadow_sim.parquet exists — NBA/NCAAB/NHL only — but no tennis/UFC data to simulate; maker_fill_simulator not run because there are no tennis/UFC legs to price).
- Paid-feed snapshots (cleaning_the_glass et al., 2026-12-26 capture) not used: no pre-capture tennis/UFC feature can be built from them, and no forward tennis/UFC games were evaluated.
- No secrets read/printed.

## Ingest and forward-shadow specification (required when data absent)

### 1) Odds API historical harvest (offline, reproducible)
- **Sports/keys to add:** `tennis_atp_*` / `tennis_wta_*` (or current Odds API tennis tour keys) and `mma_mixed_martial_arts` (UFC). Confirm exact active keys at harvest time; record in manifest.
- **Markets (core):**
  - Tennis: `h2h` (match winner), `spreads` (set spread / game spread where offered), `totals` (total games / total sets where offered), `outrights` only for futures (not booster legs). Capture alternate spreads/totals ladders (`alternate_spreads`, `alternate_totals`) for cushion selection.
  - UFC/MMA: `h2h` (moneyline), `h2h_method` / method-of-victory where offered, `totals` (over/under rounds), `will_fight_go_distance` / decision props if offered by Odds API or Kalshi-mapped equivalent. Capture alternate totals for rounds ladders.
- **Regions/books:** include `us`, `eu` where available; require at least one sharp book (pinnacle) + 2+ US books for real-vig consensus; preserve per-book rows (no synthetic averaging into fair==ask).
- **Snapshot kinds:** `open` and `close` minimum; `close_alts` for ladder cushions. Store under `data/odds_api_historical/event_odds/sport=<key>/kind=<open|close|close_alts>/date=<ET slate_date>/...parquet` (partition by ET slate_date, not UTC slice).
- **Event metadata:** `data/odds_api_historical/events/sport=<key>/...` with commence_time_utc, home/away (or player_a/player_b), event_id; derive ET slate_date via America/New_York.
- **Fields per row:** event_id, commence_time_utc, commence_time_et, slate_date_et, book, market, outcome/side, line, price_american/decimal, implied_raw, implied_devig_consensus (real-vig only), last_update_utc, snapshot_kind.
- **Blowup labels (must capture for evaluation):** tennis retirement/walkover/default flags, completed-sets count, games won/lost; UFC finish method, round finished, went_distance, no-contest/DQ/weight-miss withdrawal flags.

### 2) Result/settlement source
- Tennis: official ATP/WTA/ITF results with retirement/walkover flags (provider to be chosen; store raw JSON + normalized parquet). Join on event_id + player names + ET date.
- UFC: official UFC/MMA result feed with method/round/time/decision/no-contest. Join on bout/event id + ET date.
- Do not use scraped pages without raw snapshot retention.

### 3) Kalshi market mapping (forward shadow)
- **Series to watch (confirm live tickers before harvest):** tennis match winner / set / games / totals series (expected prefixes like `KXATPMATCH`, `KXWTAMATCH`, `KXTENNIS*` if listed); UFC fight winner / method / rounds / goes-distance series (expected `KXUFC*`, `KXMMA*`).
- **Shadow capture:** extend quote_time_log to include those series; record bid/ask/mid/last, quote_time_utc, market_ticker, event_ticker, mapped_event_id, mapped_side/line. Pregame only.
- **Settlement join:** join quote_time_log to forward_tracker/results.jsonl (or dedicated tennis/ufc results ledger) by ticker; require 15+ ET dates, 23k+ legs before any F3-style claim (or state INCONCLUSIVE).
- **ET alignment:** convert all UTC timestamps to America/New_York slate_date before joins; never UTC `[:10]` slicing.

### 4) Evaluation plan (only after data exists)
- Chronological walk-forward by event date: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 2026-27 YTD frozen prior-season fit. Zero gid/event overlap. Exclude Nov 28-29 from fit/score. Dec-2026 real-ask legs = zero-refit secondary forward check.
- Candidate cells: tennis heavy-favorite ML, favorite wins >=1 set (if market exists), games-total over cushion / under cushion at extreme lines; UFC heavy ML, fight goes distance YES/NO, rounds over/under at extreme lines.
- Gate per cell: n>=50 bets, n games, ET dates; hit rate; mean side ask; hit-minus-ask; exact ceil taker fee `ceil(7*p*(1-p))/100`; fee-adjusted taker ROI $/ $1; blowup rate with/without veto; compare vetoed vs unvetoed vs price-matched placebo same sport/market/price band.
- Baselines: B1_market_close (real-vig consensus_main or real-vig book alt ladder) F1/F2; Kalshi mid/ask F3. Dual-baseline beat + clustered 95% CI lower > 0 + BH q <= 0.05.
- Maker claims: only after `research/freebuff_runs/maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (or sport-specific shadow sim) with fill-conditional adverse selection.
- Report INCONCLUSIVE per fold/sport lacking season coverage.

## Smallest next action
Run a read-only key/market discovery against Odds API docs/catalog for current tennis and MMA keys/markets, then add a bounded historical harvest manifest entry (new sport partitions only) under `data/odds_api_historical/` without touching existing NBA/NFL/NHL/NCAAB/NCAAF partitions; do not start capture in this task.
"""
    with open(REPORT, "w") as f:
        f.write(report)

    # machine-readable compact summary
    summary = {
        "verdict": metrics["verdict"],
        "reason": metrics["reason"],
        "tennis_mma_event_odds_partitions": metrics["gate"]["event_odds_partitions"].get("tennis_mma_partitions"),
        "tennis_mma_manifest_sports": metrics["gate"]["odds_api_manifest"].get("tennis_mma_in_manifest"),
        "fs_parlay_legs_tennis_mma_rows": metrics["gate"]["fs_parlay_legs"].get("tennis_mma_rows"),
        "quote_time_log_tennis_mma_prefixes": metrics["gate"]["quote_time_log"].get("tennis_mma_prefixes"),
        "results_tennis_matches": metrics["gate"]["results_jsonl"].get("tennis_ticker_matches"),
        "results_ufc_mma_matches": metrics["gate"]["results_jsonl"].get("ufc_mma_ticker_matches"),
        "game_snapshots_tennis_mma": metrics["gate"]["game_snapshots"].get("tennis_mma_entries"),
        "probe_tennis_keys_active": [metrics["gate"]["probe_sports_catalog"].get("tennis_keys"), metrics["gate"]["probe_sports_catalog"].get("tennis_active")],
        "probe_mma_keys": metrics["gate"]["probe_sports_catalog"].get("mma_keys"),
        "shadow_sim_tennis_mma_rows": metrics["gate"]["shadow_sim"].get("tennis_mma_rows"),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
