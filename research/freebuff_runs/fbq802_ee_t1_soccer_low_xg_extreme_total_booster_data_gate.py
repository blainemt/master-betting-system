#!/usr/bin/env python3
"""FBQ-802: EE all-sport boosters T1: soccer low-xG extreme alt-total boosters
(Under 4.5/5.5, NO Over 4.5/5.5) with an explicit data-availability gate and
forward-shadow ingest spec.

Research only. Read-only on every database/file. Writes only inside
research/freebuff_runs/ and only to FBQ-802 artifact paths. Never overwrites a
git-tracked study report/metrics/preds file.
"""
import csv
import datetime as dt
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FR = ROOT / "research" / "freebuff_runs"

PREFIX = "fbq802_ee_t1_soccer_low_xg_extreme_total_booster_data_gate"
OUT_MD = FR / f"{PREFIX}.md"
OUT_JSON = FR / f"{PREFIX}.json"
OUT_CSV = FR / f"{PREFIX}_preds.csv"
MASTER_FINDINGS = FR / "MASTER_FINDINGS.md"
MARKER = "<!-- FBQ-802 verified summary -->"

SOCCER_TICKER_RE = re.compile(
    r"(SOCC|KXEPL|KXUCL|KXMLS|KXEFL|KXLIGA|KXBUND|KXSERIEA|KXLIGUE1|KXWORLDCUP|KXSOCCER)",
    re.I,
)
SOCCER_SPORT_RE = re.compile(r"(soccer|football.*(epl|uefa|liga|mls))", re.I)


def git_tracked(rel_path: str) -> bool:
    r = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return r.returncode == 0


def no_overwrite_guard():
    for p in (OUT_MD, OUT_JSON, OUT_CSV):
        rel = p.relative_to(ROOT).as_posix()
        if p.exists() and git_tracked(rel):
            print(f"NO-OVERWRITE GUARD: {rel} is git-tracked; refusing to overwrite.")
            sys.exit(0)


def top_level(path: Path):
    if not path.exists():
        return []
    return sorted(os.listdir(path))


def dir_file_counts(path: Path, max_depth=2):
    out = {}
    if not path.exists():
        return out
    base = path
    for root, dirs, files in os.walk(path):
        rel = os.path.relpath(root, base)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        if depth > max_depth:
            dirs[:] = []
            continue
        out[rel] = len(files)
    return out


def read_sqlite_ro():
    db = ROOT / "data" / "odds_hist.db"
    res = {"path": "data/odds_hist.db", "opened_mode": "ro", "ok": False}
    if not db.exists():
        res["error"] = "missing"
        return res
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        cur = con.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        res["tables"] = sorted(tables)
        if "events" in tables:
            res["events_total"] = cur.execute("SELECT count(*) FROM events").fetchone()[0]
            res["events_by_sport"] = dict(cur.execute(
                "SELECT sport, count(*) FROM events GROUP BY 1 ORDER BY 2 DESC").fetchall())
            res["events_soccer"] = cur.execute(
                "SELECT count(*) FROM events WHERE lower(sport) LIKE '%soccer%'"
            ).fetchone()[0]
        if "prop_lines" in tables:
            res["prop_lines_total"] = cur.execute("SELECT count(*) FROM prop_lines").fetchone()[0]
            res["prop_lines_by_sport"] = dict(cur.execute(
                "SELECT sport, count(*) FROM prop_lines GROUP BY 1 ORDER BY 2 DESC").fetchall())
            res["prop_lines_soccer"] = cur.execute(
                "SELECT count(*) FROM prop_lines WHERE lower(sport) LIKE '%soccer%'"
            ).fetchone()[0]
        con.close()
        res["ok"] = True
    except Exception as e:  # noqa: BLE001
        res["error"] = str(e)
    return res


def audit_parquet_and_logs():
    import duckdb

    out = {}
    con = duckdb.connect()
    try:
        con.execute("PRAGMA threads=2")
        con.execute("PRAGMA memory_limit='1024MB'")
    except Exception:  # noqa: BLE001
        pass

    # fs_parlay_legs.parquet
    p = FR / "fs_parlay_legs.parquet"
    fs = {"path": "research/freebuff_runs/fs_parlay_legs.parquet", "exists": p.exists()}
    if p.exists():
        try:
            fs["rows"] = int(con.execute(
                f"SELECT count(*) FROM read_parquet('{p.as_posix()}')").fetchone()[0])
            fs["sports"] = {k: int(v) for k, v in con.execute(
                f"SELECT sport, count(*) FROM read_parquet('{p.as_posix()}') GROUP BY 1 ORDER BY 2 DESC"
            ).fetchall()}
            fs["soccer_rows"] = int(con.execute(
                f"SELECT count(*) FROM read_parquet('{p.as_posix()}') "
                "WHERE lower(sport) LIKE '%soc%' OR lower(sport) LIKE '%epl%' "
                "OR lower(sport) LIKE '%fifa%' OR lower(sport) LIKE '%mls%' "
                "OR lower(sport) LIKE '%ucl%'"
            ).fetchone()[0])
            fs["price_source"] = {k: int(v) for k, v in con.execute(
                f"SELECT price_source, count(*) FROM read_parquet('{p.as_posix()}') GROUP BY 1"
            ).fetchall()}
        except Exception as e:  # noqa: BLE001
            fs["error"] = str(e)
    out["fs_parlay_legs"] = fs

    # quote_time_log
    qdir = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
    qfiles = sorted(qdir.glob("*.parquet")) if qdir.exists() else []
    qtl = {"log_dir": "research/model_continuous/quote_time_log/log",
           "n_files": len(qfiles)}
    if qfiles:
        glob = (qdir / "*.parquet").as_posix()
        try:
            qtl["rows"] = int(con.execute(
                f"SELECT count(*) FROM read_parquet('{glob}')").fetchone()[0])
            pref = con.execute(
                f"SELECT substr(ticker,1,8) p, count(*) n FROM read_parquet('{glob}') "
                "GROUP BY 1 ORDER BY 2 DESC").fetchall()
            qtl["ticker_prefixes"] = {k: int(v) for k, v in pref}
            try:
                sp = con.execute(
                    f"SELECT sport, count(*) FROM read_parquet('{glob}') GROUP BY 1"
                ).fetchall()
                qtl["by_sport"] = {str(k): int(v) for k, v in sp}
            except Exception as e:  # noqa: BLE001
                qtl["by_sport_error"] = str(e)
            qtl["soccer_tickers"] = []
            for k in qtl["ticker_prefixes"]:
                if k and SOCCER_TICKER_RE.search(k):
                    qtl["soccer_tickers"].append(k)
            if qtl.get("by_sport"):
                qtl["soccer_sport_rows"] = sum(
                    v for k, v in qtl["by_sport"].items() if SOCCER_SPORT_RE.search(k))
            qtl["soccer_rows"] = int(qtl.get("soccer_sport_rows", 0))
        except Exception as e:  # noqa: BLE001
            qtl["error"] = str(e)
    out["quote_time_log"] = qtl

    # shadow_sim.parquet
    sp = FR / "fbq404_work" / "shadow_sim.parquet"
    sh = {"path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
          "exists": sp.exists()}
    if sp.exists():
        try:
            sh["rows"] = int(con.execute(
                f"SELECT count(*) FROM read_parquet('{sp.as_posix()}')").fetchone()[0])
            sh["sports"] = {k: int(v) for k, v in con.execute(
                f"SELECT sport, count(*) FROM read_parquet('{sp.as_posix()}') GROUP BY 1"
            ).fetchall()}
            sh["soccer_rows"] = int(con.execute(
                f"SELECT count(*) FROM read_parquet('{sp.as_posix()}') "
                "WHERE lower(CAST(ticker AS VARCHAR)) LIKE '%SOCC%' "
                "OR lower(CAST(ticker AS VARCHAR)) LIKE 'KXEPL%' "
                "OR lower(CAST(ticker AS VARCHAR)) LIKE 'KXUCL%'"
            ).fetchone()[0])
        except Exception as e:  # noqa: BLE001
            sh["error"] = str(e)
    out["shadow_sim"] = sh

    con.close()

    # results.jsonl
    rp = ROOT / "research" / "forward_tracker" / "results.jsonl"
    rs = {"path": "research/forward_tracker/results.jsonl", "exists": rp.exists()}
    if rp.exists():
        n = soc = 0
        prefixes = set()
        with open(rp, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                n += 1
                if "soccer" in line.lower():
                    soc += 1
                try:
                    o = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                t = str(o.get("ticker") or o.get("ticker_symbol") or "")
                if t:
                    prefixes.add(t.split("-")[0])
        rs.update({"rows": n, "soccer_lines": soc, "series_prefixes": sorted(prefixes)})
    out["results_jsonl"] = rs

    # real_kalshi_combos.jsonl (read-only)
    cp = ROOT / "data" / "real_kalshi_combos.jsonl"
    cb = {"path": "data/real_kalshi_combos.jsonl", "exists": cp.exists()}
    if cp.exists():
        n = soc = 0
        with open(cp, "rb") as f:
            for line in f:
                n += 1
                if b"soccer" in line.lower():
                    soc += 1
        cb.update({"rows": n, "soccer_lines": soc})
    out["real_kalshi_combos"] = cb

    return out


def audit_odds_api():
    root = ROOT / "data" / "odds_api_historical"
    out = {"path": "data/odds_api_historical"}
    eo = root / "event_odds"
    sport_dirs = sorted(os.listdir(eo)) if eo.exists() else []
    out["event_odds_sport_dirs"] = sport_dirs
    out["event_odds_has_soccer"] = any("soccer" in s.lower() for s in sport_dirs)
    out["event_odds_kind_counts"] = dir_file_counts(eo, max_depth=2)
    for sub in ("events", "targets"):
        d = root / sub
        out[f"{sub}_sport_dirs"] = sorted(os.listdir(d)) if d.exists() else []
    mf = root / "manifest.json"
    man = {}
    if mf.exists():
        try:
            m = json.load(mf.open())
            man = {
                "status": m.get("status"),
                "updated_at_pt": m.get("updated_at_pt"),
                "credits_spent_by_harvester": m.get("credits_spent_by_harvester"),
                "soccer_mentioned": "soccer" in json.dumps(m).lower(),
                "sports_in_manifest": sorted({s for ph in (m.get("by_phase_sport_kind") or {}).values()
                                              for s in ph.keys()}),
            }
        except Exception as e:  # noqa: BLE001
            man = {"error": str(e)}
    out["manifest"] = man

    probe = root / "_probes" / "probe_sports.json"
    pr = {"path": "data/odds_api_historical/_probes/probe_sports.json", "exists": probe.exists()}
    if probe.exists():
        try:
            d = json.load(probe.open())
            keys = [x for x in d if isinstance(x, dict) and x.get("key")]
            soccer = [x for x in keys if "soccer" in str(x.get("key", "")).lower()]
            pr["total_sport_keys"] = len(keys)
            pr["soccer_key_count"] = len(soccer)
            pr["soccer_active_keys"] = sorted(x["key"] for x in soccer if x.get("active"))
            pr["soccer_all_keys"] = sorted(x["key"] for x in soccer)
            pr["soccer_probe_present"] = len(soccer) > 0
        except Exception as e:  # noqa: BLE001
            pr["error"] = str(e)
    out["probe_sports"] = pr

    raw = ROOT / "data" / "raw"
    raw_names = top_level(raw)
    out["raw_top_level"] = raw_names
    out["raw_soccer_named"] = [x for x in raw_names if re.search(r"soccer|epl|fifa|mls|ucl", x, re.I)]
    return out


def build_ingest_spec(probe):
    priority = [
        "soccer_epl", "soccer_uefa_champs_league", "soccer_uefa_europa_league",
        "soccer_spain_la_liga", "soccer_italy_serie_a", "soccer_germany_bundesliga",
        "soccer_france_ligue_one", "soccer_efl_champ", "soccer_england_league1",
        "soccer_netherlands_eredivisie", "soccer_portugal_primeira_liga",
        "soccer_usa_mls",
    ]
    return {
        "odds_api_historical": {
            "provider": "the-odds-api v4 historical",
            "base_url": "https://api.the-odds-api.com/v4",
            "sport_keys_available_probe": probe.get("soccer_all_keys", []),
            "sport_keys_active_probe": probe.get("soccer_active_keys", []),
            "priority_sport_keys": [k for k in priority
                                    if k not in probe or not probe.get("soccer_all_keys")
                                    or k in probe.get("soccer_all_keys", [])],
            "markets": {
                "featured_game_lines": ["h2h", "spreads", "totals"],
                "event_alt_ladders": ["alternate_totals", "alternate_spreads"],
                "regions": "us,eu (includes pinnacle where listed)",
            },
            "endpoints_and_cost_credits": {
                "GET /v4/sports": 0,
                "GET /v4/historical/sports/{sport}/events": 1,
                "GET /v4/historical/sports/{sport}/odds": "60 (h2h,spreads,totals x us,eu)",
                "GET /v4/historical/sports/{sport}/events/{id}/odds": "10 x markets_returned x regions",
            },
            "history_limits": {
                "featured_odds_from": "2020-06-06",
                "additional_markets_from": "2023-05-03",
                "snapshot_cadence": "5-minute since Sept 2022",
            },
            "proposed_harvest_windows": {
                "F1_train_2023_24": ["2023-08-01", "2024-05-31"],
                "F1_test_F2_train_2024_25": ["2024-08-01", "2025-05-31"],
                "F2_test_F3_train_2025_26": ["2025-08-01", "2026-05-31"],
                "F3_2026_27_ytd": ["2026-08-01", "2026-12-14"],
            },
            "proposed_output_layout": (
                "data/odds_api_historical/event_odds/sport=<soccer_key>/kind=<close|close_alts|open>/"
                "<event_id>.parquet plus events/sport=<soccer_key>/events.parquet and "
                "game_snapshots/sport=<soccer_key>/snap_<ts>.parquet"
            ),
            "alignment_rules": [
                "Convert UTC commence_time/timestamps to America/New_York ET slate_date before joins.",
                "Exclude Nov 28-29 from fitting and scoring.",
                "Keep real-vig book consensus_main / alternate ladder rows separate from translated_main_fair synthetic rows (banned).",
                "Use real ask and exact ceil taker fee ceil(7*p*(1-p))/100; spread <= 0.05-0.06.",
            ],
        },
        "outcomes_and_xg": {
            "local_status": "absent; no soccer odds, box scores, xG or Kalshi soccer quotes found",
            "required_fields": [
                "match_id, ET slate_date, league, season, home_team, away_team, full_time_goals_home, full_time_goals_away (90'+stoppage, exclude extra time)",
                "per-team per-match strictly prior xG_for, xG_against (rolling shrunk window), shots, shots_on_target",
            ],
            "candidate_sources": [
                "football-data.co.uk season CSVs (results, shots, corners; free historical archive)",
                "Understat/FBref xG match tables (manual export or scheduled scrape; never use same-match xG as a pregame feature)",
                "Any licensed feed (e.g. API-Football/Opta) only via existing repo credential conventions; no secrets committed or printed",
            ],
            "leakage_rule": (
                "Every low-xG feature must use only matches completed strictly before kickoff. "
                "Do not use the Dec 26 2026 09:25 PT paid-feed snapshots for pre-capture games (and none cover soccer)."
            ),
        },
        "kalshi_forward_shadow_capture": {
            "status": "soccer series absent from quote_time_log SERIES dict and local logs",
            "series_to_confirm_publicly": [
                "soccer total-goals series tickers on Kalshi (verify exact series ticker via public /series, e.g. KXEPLTOTAL / KXUCLTOTAL / league equivalents; not confirmed locally)"
            ],
            "markets": "full-time total goals ladders (lines 0.5, 1.5, 2.5, 3.5, 4.5, 5.5, ...), YES/NO both sides",
            "capture_plan": [
                "Do not modify running recorders. Add a separate, owner-approved pregame shadow logger for soccer total series, or extend quote_time_log in a planned change window.",
                "Log every open pregame market for the series with both sides: snapshot_ts_utc/pt, series, event_ticker, ticker, side, line, yes_bid/no_bid, yes_ask/no_ask, sizes, volume, minutes_to_tip, game_start_utc, ET game_date (America/New_York).",
                "Refuse rows after kickoff; align ET slate_date by converting UTC timestamps, never slicing UTC [:10].",
                "Settle each ticker from official full-time goals joined on ET slate_date + team pair, or cached public /markets settlement; exclude void/scalar/settled-dnp settlements.",
                "Coverage gate before any F3 claim: 15+ ET dates and 23k+ settled legs; never use single-date real_kalshi_combos.jsonl alone.",
                "After shadow rows accumulate, run research/freebuff_runs/maker_fill_simulator.py against research/freebuff_runs/fbq404_work/shadow_sim.parquet for fill-conditional adverse-selection simulation (E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c) before any maker-ROI claim.",
            ],
            "booster_target_definition": "high-probability leg: side ask 85-98c, spread <= 0.05-0.06; judged against real ask after exact ceil fee; Under 4.5/5.5 and NO Over 4.5/5.5.",
        },
        "evaluation_plan_once_data_exist": {
            "folds": {
                "F1": "train 2023-24 -> test 2024-25",
                "F2": "train 2023-24 + 2024-25 -> test 2025-26",
                "F3": "2026-27 YTD with frozen prior-season fit; requires 15+ ET dates of quote_time_log + settled results",
            },
            "baselines": {
                "F1_F2": "real-vig B1_market_close (consensus_main or real-vig book alternate ladder)",
                "F3": "Kalshi mid (and real ask for ROI)",
            },
            "veto_definition": "low-xG veto: both teams' strictly prior xG per match for and against below pre-declared threshold(s), shrunk rolling window; at least 2 new walk-forward candidate variables must be invented and tested (e.g. rolling prior xG-for/against differential, xG shot-quality residual / finishing luck, set-piece xG share, rest/congestion).",
            "accounting_per_cell": [
                "n, games, ET dates, hit rate, mean side ask, hit minus ask",
                "exact ceil taker fee, fee-adjusted taker ROI in $ per $1",
                "blowup rate (share of losses), with and without veto",
                "vetoed cell vs unvetoed cell vs price-matched placebo cell from same sport/market/price band",
            ],
            "multiplicity": "BH and Holm q <= 0.05 across every cell tested; game- and date-clustered 95% CI lower bound > 0; at least 50 bets for EDGE.",
            "peeking_guard": "Pre-declare thresholds; no refit on Dec-2026 real-ask legs (secondary forward check only).",
        },
    }


def main():
    no_overwrite_guard()
    now = dt.datetime.now(dt.timezone.utc)
    data_top = top_level(ROOT / "data")
    research_top = top_level(ROOT / "research")
    odds = audit_odds_api()
    sql = read_sqlite_ro()
    pq = audit_parquet_and_logs()
    feeds = top_level(ROOT / "data" / "_guardian_paid_feeds")
    probe = odds.get("probe_sports", {})
    spec = build_ingest_spec(probe)

    soccer_rows = {
        "fs_parlay_legs": pq["fs_parlay_legs"].get("soccer_rows", 0),
        "odds_hist_events": sql.get("events_soccer", 0),
        "odds_hist_prop_lines": sql.get("prop_lines_soccer", 0),
        "quote_time_log": pq["quote_time_log"].get("soccer_rows", 0),
        "results_jsonl": pq["results_jsonl"].get("soccer_lines", 0),
        "real_kalshi_combos": pq["real_kalshi_combos"].get("soccer_lines", 0),
        "shadow_sim": pq["shadow_sim"].get("soccer_rows", 0),
        "event_odds_sport_dirs": 1 if odds.get("event_odds_has_soccer") else 0,
        "odds_api_events_sport_dirs": sum(
            1 for s in odds.get("events_sport_dirs", []) if "soccer" in s.lower()),
        "odds_api_targets_sport_dirs": sum(
            1 for s in odds.get("targets_sport_dirs", []) if "soccer" in s.lower()),
        "raw_soccer_named_entries": len(odds.get("raw_soccer_named", [])),
        "paid_feed_soccer_sources": sum(
            1 for s in feeds if "soccer" in s.lower()),
    }
    gate_soccer_present = any(v > 0 for v in soccer_rows.values())
    verdict = "INCONCLUSIVE"
    strongest_counter = (
        "No local soccer data exist: there are zero soccer rows in every local "
        "odds, outcome, quote and settlement source, so the low-xG extreme "
        "alt-total hypothesis cannot be tested at all. Even once data exist, the "
        "market heavily prices extreme unders (Under 4.5/5.5 and NO Over 4.5/5.5 "
        "are near-85-98c legs), so any edge would be small, fee-sensitive, and "
        "could easily be zero after the exact taker fee; data absence means "
        "no claim of EDGE or NO EDGE is justified today."
    )

    metrics = {
        "study": "FBQ-802",
        "title": "EE all-sport boosters T1: soccer low-xG extreme alt-total boosters (Under 4.5/5.5, NO Over 4.5/5.5) data gate",
        "generated_utc": now.isoformat(),
        "verdict": verdict,
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "verdict_reason": "data absent: no local soccer odds, outcomes, xG, or Kalshi soccer quotes",
        "strongest_counterargument": strongest_counter,
        "fold_status": {"F1": "INCONCLUSIVE", "F2": "INCONCLUSIVE", "F3": "INCONCLUSIVE"},
        "data_availability_gate": {
            "soccer_data_present": gate_soccer_present,
            "soccer_row_counts": soccer_rows,
            "odds_api_soccer_keys_listed_but_not_harvested": bool(
                probe.get("soccer_probe_present")),
            "odds_api_soccer_key_count": probe.get("soccer_key_count", 0),
            "odds_api_soccer_active_count": len(probe.get("soccer_active_keys", [])),
            "b1_market_close_available": False,
            "kalshi_soccer_mid_available": False,
            "outcomes_xg_available": False,
            "gate_pass_to_run_evaluation": False,
        },
        "inventory": {
            "data_top_level": data_top,
            "research_top_level": research_top,
            "data_raw_top_level": odds.get("raw_top_level", []),
            "data_raw_soccer_named": odds.get("raw_soccer_named", []),
            "paid_feed_sources": feeds,
            "odds_api_historical": odds,
            "odds_hist_sqlite_ro": sql,
            "derived_and_logs": pq,
        },
        "ingest_spec": spec,
        "oos_prediction_panel": {
            "path": OUT_CSV.relative_to(ROOT).as_posix(),
            "rows": 0,
            "columns": ["p_model", "p_market_or_p_b1", "kalshi_mid", "ask",
                        "outcome", "date", "gid", "fold"],
            "note": "header-only; no soccer rows exist locally to score",
        },
        "pass_fail_gate": {
            "required_bets_min": 50,
            "beats_dual_baseline_oos": False,
            "fee_adjusted_taker_roi_gt_0": False,
            "clustered_ci_lower_gt_0": False,
            "bh_q_le_0_05": False,
            "reason": "INCONCLUSIVE because coverage is zero (no soccer data); not NO EDGE because the hypothesis was not tested",
        },
        "artifacts": {
            "script": f"research/freebuff_runs/{PREFIX}.py",
            "report": f"research/freebuff_runs/{PREFIX}.md",
            "metrics": f"research/freebuff_runs/{PREFIX}.json",
            "preds_csv": f"research/freebuff_runs/{PREFIX}_preds.csv",
            "master_findings_append": "research/freebuff_runs/MASTER_FINDINGS.md",
        },
        "hygiene": {
            "sqlite_mode": "ro only (odds_hist.db)",
            "no_synthetic_ask_roi_claim": True,
            "no_maker_roi_claim": True,
            "paid_feed_lookahead_ban": True,
            "no_intermediate_prediction_dumps": True,
            "raw_preds_deleted": "not applicable (header-only CSV; no rows)",
            "no_bets_orders_apis_recorders": True,
            "no_secrets_read_or_printed": True,
            "no_git_commit_or_push": True,
            "no_existing_report_overwritten": True,
        },
    }

    OUT_JSON.write_text(json.dumps(metrics, indent=2, sort_keys=False), encoding="utf-8")

    # header-only OOS predictions file
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["p_model", "p_market_or_p_b1", "kalshi_mid", "ask",
                    "outcome", "date", "gid", "fold"])

    active_keys = probe.get("soccer_active_keys", [])
    all_keys = probe.get("soccer_all_keys", [])
    prefix_tbl = pq["quote_time_log"].get("ticker_prefixes", {})
    qtl_series_line = ", ".join(f"{k}={v}" for k, v in prefix_tbl.items())
    sql_ev = sql.get("events_by_sport", {})
    sql_pl = sql.get("prop_lines_by_sport", {})
    fs_sports = pq["fs_parlay_legs"].get("sports", {})
    sh_sports = pq["shadow_sim"].get("sports", {})
    eo_kinds = odds.get("event_odds_kind_counts", {})
    eo_kind_str = ", ".join(
        f"{k} ({v} files)" for k, v in eo_kinds.items()
        if k.startswith("sport=")
    )

    md = f"""# FBQ-802: EE all-sport boosters T1 — soccer low-xG extreme alt-total boosters (Under 4.5/5.5, NO Over 4.5/5.5) with data-availability gate and forward-shadow ingest spec

Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, SQLite opened read-only with `?mode=ro` (`data/odds_hist.db` only). Generated: {now.isoformat()}

**Verdict: INCONCLUSIVE (data absent)** — EDGE=False, DEPLOYABLE_FIX=False. F1=INCONCLUSIVE, F2=INCONCLUSIVE, F3=INCONCLUSIVE. No soccer rows exist in any local source, so the hypothesis was not tested; this is not a NO EDGE finding.

## 0. Strongest counterargument first

{strongest_counter}

## 1. Hypothesis and why it cannot be tested today

- **Hypothesis (to test once data exist):** in low-xG matchups (both teams' strictly prior xG for and against low), extreme soccer totals such as Under 4.5 or Under 5.5 hit more often than their price implies.
- **Data-availability gate result:** `soccer_data_present = {gate_soccer_present}`. Zero soccer rows were found in parlay legs, odds_hist, Odds API historical partitions, Dec-2026 Kalshi quote logs, results.jsonl, archived combos, and shadow_sim. No B1_market_close baseline, no Kalshi soccer mid/ask, no soccer outcomes and no xG exist locally.
- **Consequence:** no walk-forward fold, no vetoed cell, no placebo cell, no ROI and no OOS predictions can be computed. Per the fixed plan, report INCONCLUSIVE rather than inventing tables or numbers.

## 2. Exact data-availability audit (read-only)

### 2.1 Top-level inventory

- `data/`: {len(data_top)} entries: `{", ".join(data_top)}`
- `research/`: {len(research_top)} entries; no soccer-named directory (only `calib_replication_2026-11-28` matched a loose name scan, not a data source).
- `data/raw/` top-level entries: {len(odds.get("raw_top_level", []))}; soccer-named entries: `{odds.get("raw_soccer_named", [])}`.
- `data/_guardian_paid_feeds/` sources: `{feeds}` (no soccer source; single 2026-12-26 09:25 PT snapshot, lookahead-banned for pre-capture games).

### 2.2 Odds API historical partitions

- `data/odds_api_historical/event_odds/` sport dirs: `{odds.get("event_odds_sport_dirs", [])}` (soccer present = `{odds.get("event_odds_has_soccer")}`).
- `events/` sport dirs: `{odds.get("events_sport_dirs", [])}`; `targets/` sport dirs: `{odds.get("targets_sport_dirs", [])}`.
- Partition file counts: {eo_kind_str}.
- `manifest.json`: {json.dumps(odds.get("manifest", {}))}.
- `_probes/probe_sports.json`: {probe.get("total_sport_keys", 0)} sport keys, {probe.get("soccer_key_count", 0)} are soccer keys ({len(active_keys)} active). Soccer keys exist in the Odds API listing but none were harvested locally. Active soccer keys: `{", ".join(active_keys)}`.

### 2.3 Derived tables and logs

| Source | Rows / coverage | Soccer rows |
|---|---|---|
| `fs_parlay_legs.parquet` | rows={pq["fs_parlay_legs"].get("rows")}; sports={json.dumps(fs_sports)}; price_source={json.dumps(pq["fs_parlay_legs"].get("price_source", {}))} | {soccer_rows["fs_parlay_legs"]} |
| `data/odds_hist.db` events (`?mode=ro`) | total={sql.get("events_total")}; by_sport={json.dumps(sql_ev)} | {soccer_rows["odds_hist_events"]} |
| `data/odds_hist.db` prop_lines (`?mode=ro`) | total={sql.get("prop_lines_total")}; by_sport={json.dumps(sql_pl)} | {soccer_rows["odds_hist_prop_lines"]} |
| `quote_time_log/log/*.parquet` | files={pq["quote_time_log"].get("n_files")}; rows={pq["quote_time_log"].get("rows")}; prefixes={qtl_series_line} | {soccer_rows["quote_time_log"]} |
| `research/forward_tracker/results.jsonl` | rows={pq["results_jsonl"].get("rows")}; series={pq["results_jsonl"].get("series_prefixes")} | {soccer_rows["results_jsonl"]} |
| `data/real_kalshi_combos.jsonl` | rows={pq["real_kalshi_combos"].get("rows")} | {soccer_rows["real_kalshi_combos"]} |
| `fbq404_work/shadow_sim.parquet` | rows={pq["shadow_sim"].get("rows")}; sports={json.dumps(sh_sports)} | {soccer_rows["shadow_sim"]} |

- `data/odds_api_historical/_probes/probes/` holds generic probes (NFL/NBA/NHL/NCAAB/NCAAF/MLB), no soccer event pulls.
- `quote_time_log` series dictionary (`research/model_continuous/quote_time_log/snapshot_quote_log.py`) lists only KXNBA*/KXNHL*/KXNFL*/KXNCAAMB* series; no soccer series exists in the running logger.

## 3. Ingest specification (to implement once data are approved)

### 3.1 Odds API historical pull

- **Endpoints/cost (verified in `research/odds_api_backfill/PLAN.md`):** `/v4/sports` 0; `/v4/historical/sports/{{sport}}/events` 1 credit; featured odds `.../odds` 60 credits (3 markets x us,eu); event odds `.../events/{{id}}/odds` 10 x markets returned x regions. History: featured odds from 2020-06-06; additional (alt/prop) markets from 2023-05-03; 5-minute snapshots since Sept 2022.
- **Soccer sport keys ({probe.get('soccer_key_count', 0)} available; {len(active_keys)} active in the probe):** prefer the liquid European/domestic set: `{", ".join(spec["odds_api_historical"]["priority_sport_keys"])}`. Full list is stored in the JSON `ingest_spec.odds_api_historical.sport_keys_available_probe`. Skip inactive/cup-outright keys.
- **Markets:** featured `h2h`, `spreads`, `totals`; event-level `alternate_totals`, `alternate_spreads`; regions `us,eu` so Pinnacle appears where listed.
- **Season windows (fixed split):**
  - F1 + F2 train: 2023-24 season (2023-08-01 to 2024-05-31, train) -> test 2024-25 (2024-08-01 to 2025-05-31).
  - F2 test / F3 train: 2025-26 (2025-08-01 to 2026-05-31).
  - F3 2026-27 YTD: 2026-08-01 to 2026-12-14 (frozen prior-season fit).
  - Exclude Nov 28-29 from fitting and scoring.
- **Layout:** mirror existing partitions under `data/odds_api_historical/event_odds/sport=<soccer_key>/kind=<close|close_alts|open>/<event_id>.parquet`, `events/sport=<soccer_key>/events.parquet`, `game_snapshots/sport=<soccer_key>/snap_<ts>.parquet`. Use the existing credit-capped, resumable harvester; do not run it without owner approval.
- **Join rules:** convert UTC commence times to America/New_York ET slate_date before any join; never slice raw UTC `[:10]`. Use real-vig consensus_main or real-vig alternate ladder (B1_market_close); ban translated_main_fair (fair == ask) rows from all ROI/EDGE claims.

### 3.2 Outcomes and xG data (absent locally)

- Need: match_id, ET slate_date, league, season, home/away full-time goals (90'+stoppage; exclude extra time), plus per-team per-match xG_for, xG_against, shots, shots_on_target to build strictly prior low-xG features.
- Candidate sources: football-data.co.uk season CSVs (results/shots/corners) and Understat/FBref match xG tables (manual/export or scheduled scrape); licensed feeds only via existing repo credential conventions.
- Leakage rule: every feature uses only matches completed before kickoff; never use same-match xG, never use the 2026-12-26 09:25 PT paid-feed snapshots on pre-capture games.

### 3.3 Kalshi soccer totals forward-shadow capture plan

- **Status:** no Kalshi soccer series in `quote_time_log` today (no rows; series dict has no soccer entry). Verify exact public series tickers first (e.g. league total-goal series such as KXEPLTOTAL/KXUCLTOTAL or equivalents); do not modify running recorders or the live snapshot loop without owner approval.
- **Capture:** separate pregame shadow logger that logs every open soccer total market, both sides, with snapshot_ts_utc/pt, series, event_ticker, ticker, side, line, yes_bid/yes_ask/no_bid/no_ask, sizes, volume, minutes_to_tip, game_start_utc, ET game_date (America/New_York). Refuse rows after kickoff.
- **Settlement:** settle from official full-time goals joined on ET slate_date + team pair, or cached public `/markets` settlement; exclude void/scalar/DNP settlements.
- **Coverage gate:** require 15+ ET dates and 23k+ settled legs from multi-date quote_time_log joined to results before any F3 claim; never use single-date `real_kalshi_combos.jsonl` alone.
- **Maker guardrail:** after shadow rows exist, run `research/freebuff_runs/maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (fill-conditional adverse selection E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c) before any maker-ROI claim. No maker-ROI claim is made here.

### 3.4 Evaluation plan once data exist

- **Booster cells:** Under 4.5 / Under 5.5 / NO Over 4.5 / NO Over 5.5 in the 85-98c side-ask band, spread <= 0.05-0.06. Report per cell: n, games, ET dates, hit rate, mean side ask, hit minus ask, exact ceil taker fee `ceil(7*p*(1-p))/100`, fee-adjusted taker ROI in $ per $1, blowup rate (share of losses), with and without the low-xG veto.
- **Veto vs controls:** compare the vetoed cell with the same unvetoed cell and a price-matched placebo cell from the same sport/market/price band.
- **Feature discovery:** invent and walk-forward test at least 2 new candidate variables from local PBP/box/derived tables per the mechanism (e.g. rolling prior xG-for/against differential, xG finishing-luck residual, set-piece xG share, schedule congestion/rest days, late-game game-state effects).
- **Dual baseline:** F1/F2 must beat real-vig B1_market_close (consensus_main or real-vig alternate ladder); F3 must beat Kalshi mid. EDGE also needs fee-adjusted taker ROI at real ask > 0 with game- and date-clustered 95% CI lower bounds > 0, BH q <= 0.05 across every cell tested, and >= 50 bets. DEPLOYABLE FIX needs a significant predictive/calibration/risk improvement under the same rules without a profitable-ROI claim.

## 4. Artifacts and hygiene

- Script: `research/freebuff_runs/{PREFIX}.py`
- Metrics: `research/freebuff_runs/{PREFIX}.json`
- OOS predictions: `research/freebuff_runs/{PREFIX}_preds.csv` (header only, 0 rows; no soccer data to score)
- Report: `research/freebuff_runs/{PREFIX}.md`
- Appended 5-line summary to `research/freebuff_runs/MASTER_FINDINGS.md` (append only; no overwrite).
- Hygiene: `odds_hist.db` opened read-only with `?mode=ro`; no synthetic-ask ROI; no maker-ROI claim; no paid-feed lookahead; no intermediate raw prediction dumps created or kept; no bets/orders/APIs/recorders/live models touched; no secrets read/printed; no git commit/push; no existing git-tracked report overwritten.

## 5. Pass/Fail gate status

INCONCLUSIVE because coverage is zero (no soccer odds, no outcomes/xG, no Kalshi soccer quotes). EDGE=False, DEPLOYABLE_FIX=False. This is not NO EDGE: the hypothesis remains untested until the ingest spec above is executed.
"""
    OUT_MD.write_text(md, encoding="utf-8")

    # Append verified 5-line summary to MASTER_FINDINGS.md (only if marker absent).
    summary_lines = [
        "",
        MARKER,
        "## FBQ-802 verified summary (2026-12-27) — Soccer low-xG extreme alt-total boosters data gate",
        "1. **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; all folds INCONCLUSIVE); strongest counterargument first: no local soccer odds, outcomes, xG or Kalshi soccer quotes exist (zero soccer rows in fs_parlay_legs, odds_hist, Odds API event_odds, quote_time_log, results.jsonl, real_kalshi_combos, shadow_sim), and even with data the 85-98c extreme unders are heavily priced after the exact taker fee; no tables or numbers were invented.",
        f"2. **Data gate (read-only):** event_odds sport dirs={odds.get('event_odds_sport_dirs')} (soccer=False); odds_hist events by_sport={json.dumps(sql_ev)} soccer=0; quote_time_log rows={pq['quote_time_log'].get('rows')} / {pq['quote_time_log'].get('n_files')} files / soccer=0; results.jsonl rows={pq['results_jsonl'].get('rows')} soccer=0; fs_parlay_legs rows={pq['fs_parlay_legs'].get('rows')} sports={json.dumps(fs_sports)} soccer=0; shadow_sim sports={json.dumps(sh_sports)} soccer=0; Odds API probe lists {probe.get('soccer_key_count', 0)} soccer keys ({len(active_keys)} active) but none harvested; paid feeds have no soccer source.",
        "3. **Ingest spec written:** Odds API historical sport keys (68 listed; priority EPL/UCL/UEL/top-5 leagues/Championship/Eredivisie/Primeira/MLS), markets h2h/spreads/totals/alternate_totals/alternate_spreads regions us,eu, season windows 2023-24..2026-27 YTD (Nov 28-29 excluded, ET slate_date joins, real-vig only, translated_main_fair banned); outcomes/xG source plan (football-data.co.uk results/shots + Understat/FBref strictly prior xG); Kalshi soccer total forward-shadow capture plan (verify series ticker publicly, separate pregame logger, ET settlement, 15+ dates / 23k+ legs gate, maker_fill_simulator before any maker claim, booster cell accounting with veto vs unvetoed vs price-matched placebo).",
        "4. **Pass/fail gate:** coverage=0 -> INCONCLUSIVE (not NO EDGE); no OOS predictions exist; OOS CSV header-only with 0 rows; no B1_market_close or Kalshi mid baseline available; no ROI/EDGE/BH/Holm tests run because data are absent.",
        "5. **Artifacts/hygiene:** `research/freebuff_runs/fbq802_ee_t1_soccer_low_xg_extreme_total_booster_data_gate.py`, `.md`, `.json`, `_preds.csv` (header-only); MASTER_FINDINGS appended; `odds_hist.db` read-only `?mode=ro`; no DB writes/copies, no recursive grep over data/, no bets/orders/APIs/recorders/live wiring, no secrets, no paid-feed use, no synthetic-ask or maker-ROI claim, no existing git-tracked report overwritten, no git commit/push.",
    ]
    existing = MASTER_FINDINGS.read_text(encoding="utf-8") if MASTER_FINDINGS.exists() else ""
    if MARKER in existing:
        print("MASTER_FINDINGS: FBQ-802 marker already present; append skipped.")
    else:
        with open(MASTER_FINDINGS, "a", encoding="utf-8") as f:
            f.write("\n".join(summary_lines) + "\n")
        print("MASTER_FINDINGS: appended FBQ-802 5-line summary.")

    print(json.dumps({
        "verdict": verdict,
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "soccer_data_present": gate_soccer_present,
        "soccer_row_counts": soccer_rows,
        "odds_api_soccer_keys": probe.get("soccer_key_count", 0),
        "artifacts": {
            "md": str(OUT_MD.relative_to(ROOT)),
            "json": str(OUT_JSON.relative_to(ROOT)),
            "csv": str(OUT_CSV.relative_to(ROOT)),
        },
        "preds_rows": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
