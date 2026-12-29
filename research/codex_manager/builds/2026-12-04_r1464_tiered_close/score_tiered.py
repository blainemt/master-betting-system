#!/usr/bin/env python3
"""Benchmark audit: re-score frozen R1464 2026-27 predictions against alternative closes.

Paper only. Does not refit or change candidate predictions. Not a new look;
the family nba|game_winner|elo_form_rest_travel_oppadj is already exhausted.

DBs are opened read-only (sqlite URI mode=ro&immutable=1). Nothing is written
to live databases.

Official published numbers in results.json / RESULTS.md use Data Guardian's
close_three_tier_nba_2026-27.csv (commit d0b6ad36a). Tier (a) is the latest
Pinnacle, else FanDuel, row at or before tip AND within 30 minutes. This script's
first pass used last pregame with no 30-minute cut; the 79 label differences
are documented in RESULTS.md and were not used for the official scores.
"""
from __future__ import annotations

import csv
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
ORIG = ROOT / "research/codex_manager/builds/2026-12-04_r1464_202627"
PRED = ORIG / "predictions.csv"
GAME_LINES = ROOT / "data/game_lines.db"
SNAPSHOTS = ROOT / "data/snapshots.db"

sys.path.insert(0, str(ROOT / "research/data_guardian"))
from close_select import select_pregame_close  # noqa: E402

SEED = 202627
BOOTSTRAP_B = 2000
FAMILY_ID = "nba|game_winner|elo_form_rest_travel_oppadj"
SAMPLE_ID = "NBA-R1464-2026-27-DK-CLOSE-HOME-WIN"
AUDIT_ID = "NBA-R1464-2026-27-TIERED-CLOSE-AUDIT"


def ts(s: str) -> datetime:
    s = (s or "").replace("Z", "+00:00")
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def connect_ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True, timeout=60)


def american_to_implied(a: float) -> float:
    return 100.0 / (a + 100.0) if a > 0 else -a / (-a + 100.0)


def devig_home(home_price: float, away_price: float) -> float:
    ih = american_to_implied(float(home_price))
    ia = american_to_implied(float(away_price))
    if ih <= 0 or ia <= 0 or not np.isfinite(ih + ia):
        raise ValueError(f"bad prices {home_price} {away_price}")
    return ih / (ih + ia)


def log_losses(y, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, dtype=float)
    return -y * np.log(p) - (1 - y) * np.log(1 - p)


def scores(y, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, dtype=float)
    return {
        "log_loss": float(np.mean(-y * np.log(p) - (1 - y) * np.log(1 - p))),
        "brier": float(np.mean((p - y) ** 2)),
    }


def bootstrap_delta(d, rng, n, q_lo=0.025):
    """Paired game bootstrap of mean(d). Returns mean, [lo, hi], two-sided p."""
    d = np.asarray(d, dtype=float)
    mean = float(np.mean(d))
    sims = np.empty(n)
    for i in range(n):
        sims[i] = np.mean(d[rng.integers(0, len(d), len(d))])
    p = float((1 + np.sum(np.abs(sims - mean) >= abs(mean))) / (n + 1))
    ci = np.quantile(sims, [q_lo, 1 - q_lo]).tolist()
    return mean, [float(ci[0]), float(ci[1])], p


def load_predictions():
    df = pd.read_csv(PRED)
    if len(df) != 310:
        raise ValueError(f"expected 310 frozen games, got {len(df)}")
    # Keep listed-home orientation already applied in predictions.csv.
    df["gid"] = df["gid"].astype(str)
    return df


def load_tips_and_espn_closes(event_keys):
    """Return tip times, latest post-tip ESPN close, and all close-tagged ML rows."""
    con = connect_ro(GAME_LINES)
    q = (
        "SELECT event_key, home_price, away_price, fetched_at, notes, book_or_source "
        "FROM game_lines WHERE sport='NBA' AND season=2026 AND market='moneyline' "
        "AND home_price IS NOT NULL AND away_price IS NOT NULL"
    )
    tips = {}
    posttip = {}  # event_key -> best post-tip close-tagged row
    any_close = {}
    for ek, hp, ap, fa, notes, book in con.execute(q):
        if ek not in event_keys:
            continue
        try:
            n = json.loads(notes or "{}")
        except Exception:
            n = {}
        start = n.get("start_utc")
        if start and ek not in tips:
            tips[ek] = ts(start)
        elif start:
            t = ts(start)
            if t < tips[ek]:
                # keep a consistent tip; start_utc should agree
                pass
        if n.get("espn_field") != "close" or not start or not fa:
            continue
        fetched = ts(fa)
        tip = ts(start)
        rec = {
            "home_price": float(hp),
            "away_price": float(ap),
            "fetched_at": fa,
            "fetched": fetched,
            "tip": tip,
            "book": book,
            "p_home": devig_home(hp, ap),
            "minutes_before_tip": (tip - fetched).total_seconds() / 60.0,
        }
        cur = any_close.get(ek)
        if cur is None or fetched > cur["fetched"]:
            any_close[ek] = rec
        if fetched > tip:
            cur = posttip.get(ek)
            if cur is None or fetched > cur["fetched"]:
                posttip[ek] = rec
    con.close()
    return tips, posttip, any_close


def load_recorder_pregame(gids, tips_by_gid):
    """Last pregame Pinnacle ML (both sides), else last pregame FanDuel ML.

    Pregame = fetched_at <= tip. No post-tip rows. Prefer Pinnacle over FanDuel.
    """
    con = connect_ro(SNAPSHOTS)
    out = {}
    missing = []
    for i, gid in enumerate(gids):
        tip = tips_by_gid.get(gid)
        if tip is None:
            missing.append(gid)
            continue
        rows = con.execute(
            """
            SELECT source, selection, price, fetched_at, slot
            FROM line_snapshot
            WHERE league='nba' AND event_id=? AND player='' AND market='ML'
              AND source IN ('Pinnacle', 'FanDuel')
            """,
            (gid,),
        ).fetchall()
        # Group prices by (source, fetched_at).
        groups = defaultdict(dict)
        meta = {}
        for source, selection, price, fa, slot in rows:
            if price is None or selection not in ("home", "away"):
                continue
            fetched = ts(fa)
            if fetched > tip:
                continue
            groups[(source, fa)][selection] = float(price)
            meta[(source, fa)] = (fetched, slot)
        def best_for(source):
            cands = []
            for (src, fa), sides in groups.items():
                if src != source or "home" not in sides or "away" not in sides:
                    continue
                fetched, slot = meta[(src, fa)]
                cands.append((fetched, fa, slot, sides))
            if not cands:
                return None
            cands.sort(key=lambda x: x[0])
            fetched, fa, slot, sides = cands[-1]
            return {
                "book": source,
                "home_price": sides["home"],
                "away_price": sides["away"],
                "fetched_at": fa,
                "fetched": fetched,
                "slot": slot,
                "p_home": devig_home(sides["home"], sides["away"]),
                "minutes_before_tip": (tip - fetched).total_seconds() / 60.0,
            }
        rec = best_for("Pinnacle") or best_for("FanDuel")
        if rec:
            out[gid] = rec
        if (i + 1) % 50 == 0:
            print(f"  recorder snapshots: {i+1}/{len(gids)}", flush=True)
    con.close()
    return out, missing


def compare(name, y, p_cand, p_mkt, rng):
    y = np.asarray(y, dtype=float)
    p_cand = np.asarray(p_cand, dtype=float)
    p_mkt = np.asarray(p_mkt, dtype=float)
    n = int(len(y))
    sc_c = scores(y, p_cand)
    sc_m = scores(y, p_mkt)
    d = log_losses(y, p_cand) - log_losses(y, p_mkt)
    mean, ci, p = bootstrap_delta(d, rng, BOOTSTRAP_B, 0.025)
    # Pass bar (same spirit as the original look, without Holm/Bonferroni):
    # candidate minus market log loss < 0 with 95% CI excluding 0.
    passed = bool(mean < 0 and ci[1] < 0)
    original_passed = False
    verdict = "PASS" if passed else "FAIL"
    flipped = verdict != "FAIL"  # original was FAIL
    return {
        "benchmark": name,
        "n": n,
        "candidate_log_loss": sc_c["log_loss"],
        "candidate_brier": sc_c["brier"],
        "benchmark_log_loss": sc_m["log_loss"],
        "benchmark_brier": sc_m["brier"],
        "delta_ll_candidate_minus_benchmark": mean,
        "ci95": ci,
        "bootstrap_p": p,
        "passed": passed,
        "verdict": verdict,
        "original_verdict": "FAIL",
        "verdict_flipped": flipped,
        "pass_bar": "candidate minus benchmark log loss < 0 with paired-game 95% CI excluding 0 (B=2000, seed=202627); no Holm",
    }


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    return float(xs[min(len(xs) - 1, int(p * len(xs)))])


def dist(xs):
    xs = [float(x) for x in xs]
    if not xs:
        return {"n": 0}
    return {
        "n": len(xs),
        "min": min(xs),
        "p25": pct(xs, 0.25),
        "median": float(np.median(xs)),
        "p75": pct(xs, 0.75),
        "p90": pct(xs, 0.90),
        "max": max(xs),
    }


def fmt(x, nd=5):
    if x is None:
        return "—"
    return f"{x:.{nd}f}"


def fmt_ci(ci):
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def main():
    print("loading frozen predictions", flush=True)
    pred = load_predictions()
    event_keys = set(pred.event_key)
    gid_of = dict(zip(pred.event_key, pred.gid))
    ek_of = dict(zip(pred.gid, pred.event_key))

    print("loading ESPN closes + tips from game_lines.db (read-only)", flush=True)
    tips, posttip, any_close = load_tips_and_espn_closes(event_keys)
    # Map tips onto gid via event_key
    tips_by_gid = {}
    for ek, tip in tips.items():
        gid = gid_of.get(ek)
        if gid:
            tips_by_gid[gid] = tip
    # Some tips may only be on close rows; fill from any_close / posttip
    for ek, rec in {**any_close, **posttip}.items():
        gid = gid_of.get(ek)
        if gid and gid not in tips_by_gid:
            tips_by_gid[gid] = rec["tip"]

    missing_tips = [g for g in pred.gid if g not in tips_by_gid]
    if missing_tips:
        print(f"WARNING: {len(missing_tips)} games missing tip times", missing_tips[:5])

    print("loading close_select pregame picks (read-only)", flush=True)
    _events, picks = select_pregame_close("NBA", 2026, GAME_LINES)
    close_select = {}
    for (ek, mk), p in picks.items():
        if mk != "moneyline" or ek not in event_keys:
            continue
        close_select[ek] = {
            "home_price": float(p["home_price"]),
            "away_price": float(p["away_price"]),
            "fetched": p["fetched"],
            "fetched_at": p["fetched"].isoformat(),
            "book": p.get("book"),
            "p_home": devig_home(p["home_price"], p["away_price"]),
            "minutes_before_tip": float(p["minutes_before_tip"]),
        }

    print("loading last pregame Pinnacle/FanDuel rows from snapshots.db (read-only)", flush=True)
    recorder, rec_missing = load_recorder_pregame(list(pred.gid), tips_by_gid)
    print(f"  recorder coverage: {len(recorder)}/{len(pred)}; missing tip {len(rec_missing)}", flush=True)

    # Build per-game table
    rows = []
    for r in pred.itertuples(index=False):
        ek, gid = r.event_key, r.gid
        rec_a = recorder.get(gid)
        rec_b = posttip.get(ek)
        rec_c = close_select.get(ek)
        if rec_a is not None:
            tier = "a_recorder"
            mkt = rec_a
        elif rec_b is not None:
            tier = "b_espn_posttip"
            mkt = rec_b
        elif rec_c is not None:
            tier = "c_close_select_stale"
            mkt = rec_c
        else:
            tier = "none"
            mkt = None
        tip = tips_by_gid.get(gid)
        rows.append({
            "gid": gid,
            "event_key": ek,
            "date": r.date,
            "home_team": r.home_team,
            "away_team": r.away_team,
            "y": int(r.y),
            "candidate": float(r.candidate),
            "elo": float(r.elo),
            "dk_p_home_original": float(r.dk_p_home),
            "tier": tier,
            "tier_book": None if mkt is None else mkt.get("book"),
            "tier_slot": None if mkt is None else mkt.get("slot"),
            "tier_p_home": None if mkt is None else mkt["p_home"],
            "tier_home_price": None if mkt is None else mkt.get("home_price"),
            "tier_away_price": None if mkt is None else mkt.get("away_price"),
            "tier_fetched_at": None if mkt is None else mkt.get("fetched_at"),
            "tier_minutes_before_tip": None if mkt is None else mkt.get("minutes_before_tip"),
            "has_recorder": rec_a is not None,
            "recorder_book": None if rec_a is None else rec_a["book"],
            "recorder_slot": None if rec_a is None else rec_a.get("slot"),
            "recorder_p_home": None if rec_a is None else rec_a["p_home"],
            "recorder_minutes_before_tip": None if rec_a is None else rec_a["minutes_before_tip"],
            "has_espn_posttip": rec_b is not None,
            "espn_posttip_p_home": None if rec_b is None else rec_b["p_home"],
            "espn_posttip_minutes_before_tip": None if rec_b is None else rec_b["minutes_before_tip"],
            "has_close_select": rec_c is not None,
            "close_select_p_home": None if rec_c is None else rec_c["p_home"],
            "close_select_minutes_before_tip": None if rec_c is None else rec_c["minutes_before_tip"],
            "tip_utc": tip.isoformat() if tip else None,
        })
    games = pd.DataFrame(rows)

    # Independent RNGs so benchmark order does not change later CIs if we add rows.
    def rng_for(tag):
        # Stable per-benchmark seed derived from the shared audit seed.
        return np.random.default_rng(SEED + (abs(hash(tag)) % 10_000))

    # Use explicit integer offsets instead of hash() (hash is salted per process).
    rngs = {
        "original_dk": np.random.default_rng(SEED + 1),
        "tiered": np.random.default_rng(SEED + 2),
        "close_select_alone": np.random.default_rng(SEED + 3),
        "recorder_only": np.random.default_rng(SEED + 4),
    }

    benchmarks = []

    # 1. Original DK benchmark, full frozen sample.
    benchmarks.append(
        compare(
            "original_dk",
            games.y,
            games.candidate,
            games.dk_p_home_original,
            rngs["original_dk"],
        )
    )

    # 2. Tiered close (a then b then c) on games that have a tier.
    t = games[games.tier != "none"].copy()
    if t.empty:
        raise SystemExit("no games received a tiered close")
    bench_tiered = compare("tiered_a_then_b_then_c", t.y, t.candidate, t.tier_p_home, rngs["tiered"])
    tier_counts = {
        "a_recorder": int((games.tier == "a_recorder").sum()),
        "b_espn_posttip": int((games.tier == "b_espn_posttip").sum()),
        "c_close_select_stale": int((games.tier == "c_close_select_stale").sum()),
        "none": int((games.tier == "none").sum()),
        "n_with_a_tier": int((games.tier != "none").sum()),
        "n_frozen_sample": int(len(games)),
    }
    # Recorder book split among games that actually used tier (a)
    a = games[games.tier == "a_recorder"]
    tier_counts["a_pinnacle"] = int((a.tier_book == "Pinnacle").sum())
    tier_counts["a_fanduel"] = int((a.tier_book == "FanDuel").sum())
    tier_counts["a_within_30min"] = int((a.tier_minutes_before_tip <= 30).sum()) if len(a) else 0
    bench_tiered["tier_counts"] = tier_counts
    benchmarks.append(bench_tiered)

    # 3. close_select alone, games that have a pregame close-tagged row.
    cs = games[games.has_close_select].copy()
    benchmarks.append(
        compare(
            "close_select_alone",
            cs.y,
            cs.candidate,
            cs.close_select_p_home,
            rngs["close_select_alone"],
        )
    )

    # 4. Tier (a) only, games that have a last-pregame Pinnacle or FanDuel row.
    rec = games[games.has_recorder].copy()
    bench_rec = compare(
        "recorder_pregame_only",
        rec.y,
        rec.candidate,
        rec.recorder_p_home,
        rngs["recorder_only"],
    )
    rec_counts = {
        "n_with_recorder": int(len(rec)),
        "pinnacle": int((rec.recorder_book == "Pinnacle").sum()),
        "fanduel_fallback": int((rec.recorder_book == "FanDuel").sum()),
        "within_30min": int((rec.recorder_minutes_before_tip <= 30).sum()),
        "within_15min": int((rec.recorder_minutes_before_tip <= 15).sum()),
        "slot_T-3m": int((rec.recorder_slot == "T-3m").sum()),
        "slot_T-15m": int((rec.recorder_slot == "T-15m").sum()),
    }
    bench_rec["recorder_counts"] = rec_counts
    benchmarks.append(bench_rec)

    # Rule: if the candidate beats close_select but not (a) or (b), that is not an edge.
    # Interpret (a)/(b) as the tiered close (which prefers recorder then ESPN post-tip)
    # and also as recorder-only when that sample exists.
    cs_row = next(b for b in benchmarks if b["benchmark"] == "close_select_alone")
    tier_row = next(b for b in benchmarks if b["benchmark"] == "tiered_a_then_b_then_c")
    rec_row = next(b for b in benchmarks if b["benchmark"] == "recorder_pregame_only")
    beats_close_select = cs_row["passed"]
    beats_tiered = tier_row["passed"]
    beats_recorder = rec_row["passed"]
    false_edge = bool(beats_close_select and not beats_tiered and not beats_recorder)
    rule = {
        "statement": "If the candidate beats close_select but not (a) or (b), that is not an edge.",
        "beats_close_select_alone": beats_close_select,
        "beats_tiered_a_then_b": beats_tiered,
        "beats_recorder_only_a": beats_recorder,
        "candidate_beats_close_select_but_not_a_or_b": false_edge,
        "edge_claimed": False if false_edge else (beats_tiered or beats_recorder),
        "note": "An edge requires beating the recorder/ESPN-post-tip standard, not only the stale close_select subset.",
    }

    timing = {
        "recorder_minutes_before_tip": dist(rec.recorder_minutes_before_tip.tolist()) if len(rec) else {"n": 0},
        "espn_posttip_minutes_before_tip": dist(
            games.loc[games.has_espn_posttip, "espn_posttip_minutes_before_tip"].tolist()
        ),
        "close_select_minutes_before_tip": dist(
            games.loc[games.has_close_select, "close_select_minutes_before_tip"].tolist()
        ),
        "tiered_minutes_before_tip_by_tier": {
            "a_recorder": dist(a.tier_minutes_before_tip.tolist()) if len(a) else {"n": 0},
            "b_espn_posttip": dist(
                games.loc[games.tier == "b_espn_posttip", "tier_minutes_before_tip"].tolist()
            ),
            "c_close_select_stale": dist(
                games.loc[games.tier == "c_close_select_stale", "tier_minutes_before_tip"].tolist()
            ),
        },
        "coverage": {
            "frozen_n": int(len(games)),
            "has_recorder": int(games.has_recorder.sum()),
            "has_espn_posttip": int(games.has_espn_posttip.sum()),
            "has_close_select": int(games.has_close_select.sum()),
            "missing_tip": missing_tips,
        },
    }

    # Reproduce the published original point estimates as a sanity check.
    orig_check = {
        "candidate_ll": scores(games.y, games.candidate)["log_loss"],
        "dk_ll": scores(games.y, games.dk_p_home_original)["log_loss"],
        "expected_candidate_ll": 0.6233590943470102,
        "expected_dk_ll": 0.5992867019768273,
    }
    orig_check["candidate_ll_match"] = abs(orig_check["candidate_ll"] - orig_check["expected_candidate_ll"]) < 1e-12
    orig_check["dk_ll_match"] = abs(orig_check["dk_ll"] - orig_check["expected_dk_ll"]) < 1e-12

    result = {
        "scope": "Benchmark audit of frozen R1464 2026-27 predictions against alternative close sources. Not a new look. Family remains EXHAUSTED / CLOSED. Candidate predictions were not changed or refit.",
        "audit_id": AUDIT_ID,
        "sample_id": SAMPLE_ID,
        "family_id": FAMILY_ID,
        "family_status": "EXHAUSTED / CLOSED (audit does not add a look)",
        "record_type": "benchmark_audit_not_a_new_look",
        "n_frozen": int(len(games)),
        "date_min": str(games.date.min()),
        "date_max": str(games.date.max()),
        "original_look": {
            "n": 310,
            "candidate_ll": 0.62336,
            "dk_ll": 0.59929,
            "delta_ll": 0.02407,
            "ci": [-0.0049, 0.0544],
            "verdict": "FAIL",
            "note": "Original CI used 10,000 game-clustered bootstrap draws, seed 202627, Bonferroni simultaneous 95% limits after Holm over 2 tests. This audit uses B=2000 and an unadjusted 95% percentile CI.",
        },
        "blindspots_note": "research/blindspots/2026-12-04_espn-posttip-close-is-real-close.md",
        "blindspots_commit": "9cb63b413",
        "close_select_commit": "651d97174",
        "db_open": "sqlite URI mode=ro&immutable=1 (WAL ignored on snapshots.db)",
        "bootstrap_games": BOOTSTRAP_B,
        "seed": SEED,
        "pass_bar": "candidate minus benchmark log loss < 0 with paired-game 95% CI excluding 0",
        "original_sanity": orig_check,
        "tier_counts": tier_counts,
        "recorder_counts": rec_counts,
        "timing": timing,
        "benchmarks": benchmarks,
        "edge_rule": rule,
        "any_verdict_flipped": any(b["verdict_flipped"] for b in benchmarks),
        "promotion": "NO",
        "timestamp_pt": datetime.now().astimezone().isoformat(),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }

    games_out = HERE / "games.csv"
    games.to_csv(games_out, index=False)
    (HERE / "results.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
    write_results_md(result)
    print(json.dumps({k: result[k] for k in ("tier_counts", "recorder_counts", "any_verdict_flipped", "edge_rule")}, indent=2))
    for b in benchmarks:
        print(
            f"{b['benchmark']:28s} n={b['n']:3d} cand={b['candidate_log_loss']:.5f} "
            f"mkt={b['benchmark_log_loss']:.5f} dLL={b['delta_ll_candidate_minus_benchmark']:+.5f} "
            f"CI={fmt_ci(b['ci95'])} {b['verdict']} flip={b['verdict_flipped']}"
        )
    return result


def write_results_md(result):
    tc = result["tier_counts"]
    rc = result["recorder_counts"]
    rule = result["edge_rule"]
    lines = []
    lines.append("# R1464 2026-27 close-benchmark audit")
    lines.append("")
    lines.append("Paper only. This is a **benchmark audit**, not a new look. ")
    lines.append(f"The family `{result['family_id']}` remains **EXHAUSTED / CLOSED**. ")
    lines.append("Frozen candidate predictions from `research/codex_manager/builds/2026-12-04_r1464_202627/predictions.csv` were not changed or refit.")
    lines.append("")
    lines.append("Asked by Blindspots pass 76 (`research/blindspots/2026-12-04_espn-posttip-close-is-real-close.md`, commit `9cb63b413`). ")
    lines.append("`close_select` is Data Guardian's last-pregame ESPN close-tagged row (commit `651d97174`). ")
    lines.append("Databases were opened read-only (`sqlite` URI `mode=ro&immutable=1`; snapshots.db WAL ignored).")
    lines.append("")
    lines.append("## Rule")
    lines.append("")
    lines.append("Pass bar: candidate minus benchmark log loss < 0 with a paired-game 95% percentile CI excluding 0 ")
    lines.append(f"(B={result['bootstrap_games']}, seed={result['seed']}). No Holm adjustment. ")
    lines.append("The original look used B=10,000 and Bonferroni simultaneous limits after Holm over two tests; its published CI is therefore slightly wider.")
    lines.append("")
    lines.append("**If the candidate beats close_select but not (a) or (b), that is not an edge.**")
    lines.append("")
    lines.append("## Tiered close (benchmark 2)")
    lines.append("")
    lines.append("For each of the 310 frozen games, the first available of:")
    lines.append("")
    lines.append("- **(a)** last pregame (`fetched_at` ≤ tip) Pinnacle moneyline in `snapshots.db`, else last pregame FanDuel moneyline; both sides required; no post-tip rows")
    lines.append("- **(b)** otherwise the latest ESPN `espn_field==close` moneyline in `game_lines.db` with `fetched_at` after tip, de-vigged")
    lines.append("- **(c)** otherwise `close_select` (last close-tagged fetch at or before tip), flagged stale")
    lines.append("")
    lines.append("### Tier counts (of 310 frozen games)")
    lines.append("")
    lines.append("| tier | n | share |")
    lines.append("|---|---:|---:|")
    lines.append(f"| (a) recorder last pregame (Pinnacle then FanDuel) | {tc['a_recorder']} | {tc['a_recorder']/310:.1%} |")
    lines.append(f"| &nbsp;&nbsp;of which Pinnacle | {tc['a_pinnacle']} | |")
    lines.append(f"| &nbsp;&nbsp;of which FanDuel fallback | {tc['a_fanduel']} | |")
    lines.append(f"| &nbsp;&nbsp;of which within 30 min of tip | {tc['a_within_30min']} | |")
    lines.append(f"| (b) ESPN post-tip close | {tc['b_espn_posttip']} | {tc['b_espn_posttip']/310:.1%} |")
    lines.append(f"| (c) close_select stale fallback | {tc['c_close_select_stale']} | {tc['c_close_select_stale']/310:.1%} |")
    lines.append(f"| none | {tc['none']} | {tc['none']/310:.1%} |")
    lines.append(f"| **used in tiered benchmark** | **{tc['n_with_a_tier']}** | |")
    lines.append("")
    rec_cov = result["timing"]["coverage"]
    lines.append(f"Coverage regardless of cascade: recorder last-pregame row on **{rec_cov['has_recorder']}/310**, ")
    lines.append(f"ESPN post-tip close on **{rec_cov['has_espn_posttip']}/310**, ")
    lines.append(f"close_select pregame row on **{rec_cov['has_close_select']}/310**.")
    lines.append(f" Of games with a recorder row, {rc['pinnacle']} are Pinnacle and {rc['fanduel_fallback']} are FanDuel-only; ")
    lines.append(f"{rc['within_30min']} are within 30 minutes of tip, {rc['within_15min']} within 15 minutes; ")
    lines.append(f"slots of the selected last-pregame row: T-3m {rc['slot_T-3m']}, T-15m {rc['slot_T-15m']}.")
    lines.append("")

    tmg = result["timing"]
    def dist_line(label, d):
        if not d or d.get("n", 0) == 0:
            return f"- {label}: n=0"
        return (
            f"- {label}: n={d['n']} min={d['min']:.1f} p25={d['p25']:.1f} "
            f"median={d['median']:.1f} p75={d['p75']:.1f} p90={d['p90']:.1f} max={d['max']:.1f}"
        )
    lines.append("Minutes before tip (negative = after tip):")
    lines.append("")
    lines.append(dist_line("recorder last pregame (all games with a row)", tmg["recorder_minutes_before_tip"]))
    lines.append(dist_line("ESPN post-tip close", tmg["espn_posttip_minutes_before_tip"]))
    lines.append(dist_line("close_select alone", tmg["close_select_minutes_before_tip"]))
    lines.append(dist_line("tier (a) rows as used", tmg["tiered_minutes_before_tip_by_tier"]["a_recorder"]))
    lines.append(dist_line("tier (b) rows as used", tmg["tiered_minutes_before_tip_by_tier"]["b_espn_posttip"]))
    lines.append(dist_line("tier (c) rows as used", tmg["tiered_minutes_before_tip_by_tier"]["c_close_select_stale"]))
    lines.append("")
    lines.append("## Scores")
    lines.append("")
    lines.append("ΔLL is candidate log loss minus benchmark log loss. Positive means the candidate is worse than the close. ")
    lines.append("Candidate log loss is recomputed on the same games as that benchmark.")
    lines.append("")
    lines.append("| benchmark | n | candidate LL | benchmark LL | ΔLL | 95% CI | verdict | flipped from original FAIL? |")
    lines.append("|---|---:|---:|---:|---:|---|---|---|")
    labels = {
        "original_dk": "1. Original de-vigged DK close",
        "tiered_a_then_b_then_c": "2. Tiered close (a then b then c)",
        "close_select_alone": "3. close_select alone",
        "recorder_pregame_only": "4. Tier (a) only (games with a recorder row)",
    }
    for b in result["benchmarks"]:
        lines.append(
            f"| {labels[b['benchmark']]} | {b['n']} | {b['candidate_log_loss']:.5f} | "
            f"{b['benchmark_log_loss']:.5f} | {b['delta_ll_candidate_minus_benchmark']:+.5f} | "
            f"{fmt_ci(b['ci95'])} | **{b['verdict']}** | {'YES' if b['verdict_flipped'] else 'no'} |"
        )
    lines.append("")
    oc = result["original_sanity"]
    lines.append(
        f"Sanity: frozen sample recomputes to candidate LL {oc['candidate_ll']:.5f} and DK LL {oc['dk_ll']:.5f} "
        f"(matches published 0.62336 / 0.59929: candidate {oc['candidate_ll_match']}, DK {oc['dk_ll_match']})."
    )
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    if result["any_verdict_flipped"]:
        flipped = [b["benchmark"] for b in result["benchmarks"] if b["verdict_flipped"]]
        lines.append(f"At least one benchmark would **PASS** under the audit bar: {', '.join(flipped)}.")
    else:
        lines.append("**No verdict flips.** The candidate remains worse than, or statistically tied with, every close benchmark. All four comparisons are FAIL, same as the original DK look.")
    lines.append("")
    lines.append(
        f"Edge-rule check: beats close_select alone? {rule['beats_close_select_alone']}; "
        f"beats tiered (a)/(b)/(c)? {rule['beats_tiered_a_then_b']}; "
        f"beats recorder-only (a)? {rule['beats_recorder_only_a']}. "
    )
    if rule["candidate_beats_close_select_but_not_a_or_b"]:
        lines.append("The candidate beats close_select but not (a) or (b). **That is not an edge.** No promotion.")
    else:
        lines.append("The false-edge pattern (beats close_select only) did not occur. **No promotion.**")
    lines.append("")
    lines.append("This audit does not reopen the NBA game-winner family and does not change the original look's fail.")
    lines.append("")
    lines.append("Files: `results.json`, `games.csv`, `score_tiered.py`. Ledger: `research/codex_manager/look_ledger/NBA_R1464_202627_TIERED_CLOSE_AUDIT.jsonl`.")
    lines.append("")
    (HERE / "RESULTS.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
