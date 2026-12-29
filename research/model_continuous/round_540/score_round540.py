#!/usr/bin/env python3
"""Round 540: served NFL alt-rung model_p line-responsiveness audit + exposed
scoring of the fresh settled 2026-12-24 PT real-Kalshi slice (NFL HOU@PHI).

Read-only inputs. Writes result.json + legs_dec24.csv under round_540 and
registers 2 looks in LOOK_LEDGER.jsonl. No real bets/orders.
"""
from __future__ import annotations

import collections
import glob
import json
import pathlib
import sys
from typing import Any, Dict, List

import numpy as np
import pandas as pd

ROOT = pathlib.Path("/workspace/master-betting")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import shadow_fixes as sf  # noqa: E402
sys.path.insert(0, str(ROOT / "research" / "model_continuous"))
import look_ledger  # noqa: E402

OUT_DIR = ROOT / "research/model_continuous/round_540"
OUT_PATH = OUT_DIR / "result.json"
LEGS_PATH = OUT_DIR / "legs_dec24.csv"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
SETTLED_PATH = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
R534_A = ROOT / "research/model_continuous/round_534/events_testA.csv"
R534_B = ROOT / "research/model_continuous/round_534/legs_testB.csv"
R539_LEGS = ROOT / "research/model_continuous/round_539/legs.csv"

SAMPLE_ID = "nfl_dec24_flat_alt_model_exposed_2026"
DATE_CODE = "26DEC24"
DATE_STR = "2026-12-24"
BOOT_DRAWS = 2000
SEED = 20261226


def brier(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    return float(np.mean((y - p) ** 2))


def log_loss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def contract_boot(diff, n_draws=BOOT_DRAWS, seed=SEED):
    d = np.asarray(diff, float)
    n = len(d)
    if n < 5:
        return {"effect": float(np.mean(d)) if n else None, "ci": None, "boot_sd": None, "p_norm": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_draws, n))
    boot = d[idx].mean(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    est = float(d.mean())
    sd = float(np.std(boot, ddof=1))
    try:
        from scipy.stats import norm
        p_norm = float(2 * norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    except Exception:
        p_norm = None
    return {"effect": est, "ci": [round(float(lo), 6), round(float(hi), 6)],
            "boot_sd": sd, "p_norm": p_norm}


def holm(ps: List[float]) -> List[float]:
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adj = [0.0] * m
    run = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * ps[i])
        run = max(run, val)
        adj[i] = run
    return adj


def scan_nfl_alt_audit():
    files = sorted(glob.glob(QUOTE_GLOB))
    rows_summary: List[Dict[str, Any]] = []
    ladder_flat: Dict[str, List[int]] = collections.defaultdict(lambda: [0, 0])  # [flat, total]
    gap_counts: Dict[str, List[int]] = collections.defaultdict(lambda: [0, 0])   # [|m-a|>0.2, total]
    for f in files:
        df = pd.read_parquet(f, columns=["snapshot_ts_utc", "sport", "market_type", "side",
                                         "ticker", "line", "model_p", "model_source",
                                         "ask", "game_date_pt"])
        n = df[(df.sport == "NFL") & (df.side == "yes")
               & (df.market_type.isin(["spread", "total"])) & (df.model_p.notna())]
        if not len(n):
            continue
        ts = str(n.snapshot_ts_utc.iloc[0])
        fn = pathlib.Path(f).name
        for mt in ["spread", "total"]:
            d = n[n.market_type == mt]
            if len(d) < 3:
                continue
            src = str(d.model_source.iloc[0])
            grp_key = fn + "|" + mt + "|" + src
            m_slopes, a_slopes = [], []
            for gk, g in d.groupby(d.ticker.str.split("-").str[1]):
                if g.line.nunique() >= 3 and len(g) >= 3:
                    m_slopes.append(float(np.polyfit(g.line.astype(float), g.model_p.astype(float), 1)[0]))
                    ga = g[g.ask.notna() & (g.ask > 0) & (g.ask < 1)]
                    if ga.line.nunique() >= 3:
                        a_slopes.append(float(np.polyfit(ga.line.astype(float), ga.ask.astype(float), 1)[0]))
                    span = float(g.line.max() - g.line.min())
                    if span >= 10.0:
                        ladder_flat[src][1] += 1
                        pspan = float(g.model_p.max() - g.model_p.min())
                        if pspan < 0.05:
                            ladder_flat[src][0] += 1
            both = d[d.ask.notna() & (d.ask > 0) & (d.ask < 1)]
            gap_counts[src][1] += int(len(both))
            gap_counts[src][0] += int((np.abs(both.model_p - both.ask) > 0.20).sum())
            rows_summary.append({
                "file": fn, "ts": ts, "date_pt": str(d.game_date_pt.iloc[0]), "mt": mt,
                "src": src, "n_rows": int(len(d)), "n_games_slope": len(m_slopes),
                "model_slope_mean": float(np.mean(m_slopes)) if m_slopes else None,
                "ask_slope_mean": float(np.mean(a_slopes)) if a_slopes else None,
                "model_p_min": float(d.model_p.min()), "model_p_max": float(d.model_p.max()),
                "ask_min": float(d.ask.min()) if d.ask.notna().any() else None,
                "ask_max": float(d.ask.max()) if d.ask.notna().any() else None,
            })
    a = pd.DataFrame(rows_summary)
    # Summary by source category
    def cat(row):
        s, mt = row["src"], row["mt"]
        if "v2-games-frozen" in s:
            return "old_" + mt
        if "alt_dist" in s:
            return "new_" + mt
        return "other_" + mt
    a["cat"] = a.apply(cat, axis=1)
    summary = {}
    for c, g in a.groupby("cat"):
        ms = g.model_slope_mean.dropna()
        asl = g.ask_slope_mean.dropna()
        srcs = g.src.unique().tolist()
        flat = sum(v[0] for src, v in ladder_flat.items() if any(src == s for s in srcs))
        tot = sum(v[1] for src, v in ladder_flat.items() if any(src == s for s in srcs))
        gap = sum(v[0] for src, v in gap_counts.items() if any(src == s for s in srcs))
        gapn = sum(v[1] for src, v in gap_counts.items() if any(src == s for s in srcs))
        summary[c] = {
            "sources": srcs,
            "snapshots": int(g.file.nunique()),
            "first_ts": str(g.ts.min()),
            "last_ts": str(g.ts.max()),
            "dates_pt": sorted(g.date_pt.unique().tolist()),
            "rows_across_snapshots": int(g.n_rows.sum()),
            "snapshot_game_series_slope_fits": int(g.n_games_slope.sum()),
            "model_slope_median_per_pt": round(float(ms.median()), 6) if len(ms) else None,
            "model_slope_mean_per_pt": round(float(ms.mean()), 6) if len(ms) else None,
            "model_slope_abs_median_per_pt": round(float(ms.abs().median()), 6) if len(ms) else None,
            "ask_slope_median_per_pt": round(float(asl.median()), 6) if len(asl) else None,
            "model_p_min": round(float(g.model_p_min.min()), 6),
            "model_p_max": round(float(g.model_p_max.max()), 6),
            "wide_ladders_ge10pt": int(tot),
            "wide_ladders_flat_span_lt005": int(flat),
            "rows_with_ask": int(gapn),
            "rows_abs_model_minus_ask_gt020": int(gap),
        }
    return summary, a


def load_dec24_cohort():
    files = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_2026122[2-5]*.parquet")))
    parts = []
    for f in files:
        df = pd.read_parquet(f, columns=["snapshot_id", "snapshot_ts_utc", "sport", "market_type",
                                         "series", "ticker", "game_key", "game_id", "game_date_pt",
                                         "minutes_to_tip", "pregame", "ask_valid", "side", "ask",
                                         "model_p", "model_source", "line"])
        d = df[df["game_date_pt"] == DATE_STR]
        if len(d):
            parts.append(d)
    a = pd.concat(parts)
    pre = a[(a.pregame == True) & (a.ask_valid == True) & (a.minutes_to_tip > 0)
            & a.ask.notna() & a.model_p.notna() & (a.ask > 0) & (a.ask < 1)
            & (a.model_p > 0) & (a.model_p < 1)]
    pre = pre.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    settled = {}
    for line in open(SETTLED_PATH):
        r = json.loads(line)
        t = r.get("ticker", "")
        if DATE_CODE in t and r.get("status") == "finalized" and r.get("result") in ("yes", "no"):
            settled[t] = r["result"]
    # canonical YES side only
    hay = pre[(pre.side == "yes") & pre.ticker.isin(settled)].copy()
    hay["y"] = hay.ticker.map(lambda t: 1 if settled[t] == "yes" else 0)
    hay = hay.sort_values(["series", "line", "ticker"]).reset_index(drop=True)
    # prior-exposure ticker sets
    excluded = set()
    for line in open(FT_RESULTS):
        try:
            r = json.loads(line)
        except Exception:
            continue
        t = r.get("ticker", "")
        if DATE_CODE in t:
            excluded.add(t)
    for p in [R534_A, R534_B]:
        try:
            d = pd.read_csv(p)
            if "ticker" in d.columns:
                excluded |= set(d["ticker"].dropna().astype(str))
        except Exception:
            pass
    try:
        d = pd.read_csv(R539_LEGS)
        if "ticker" in d.columns:
            excluded |= set(d["ticker"].dropna().astype(str))
    except Exception:
        pass
    overlap = sorted(set(hay.ticker) & excluded)
    return hay, settled, overlap


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # capacity check (new sample id)
    cap = look_ledger.check_planned_looks({SAMPLE_ID: 2})

    audit_summary, _ = scan_nfl_alt_audit()
    hay, settled, overlap = load_dec24_cohort()

    n_expected = 32
    assert len(settled) == 32, len(settled)
    assert len(hay) == n_expected, len(hay)
    assert len(overlap) == 0, overlap
    assert set(hay.series) == {"KXNFLSPREAD", "KXNFLTOTAL"}
    assert hay.series.value_counts().to_dict() == {"KXNFLSPREAD": 16, "KXNFLTOTAL": 16}
    assert hay.ticker.nunique() == 32
    assert hay.game_key.nunique() == 1

    y = hay["y"].to_numpy(float)
    m = hay["model_p"].to_numpy(float)
    ask = hay["ask"].to_numpy(float)
    dB = (m - y) ** 2 - (ask - y) ** 2
    pc_m = np.clip(m, 1e-6, 1 - 1e-6)
    pc_a = np.clip(ask, 1e-6, 1 - 1e-6)
    dLL = (-(y * np.log(pc_m) + (1 - y) * np.log(1 - pc_m))
           + (y * np.log(pc_a) + (1 - y) * np.log(1 - pc_a)))
    bB = contract_boot(dB)
    bL = contract_boot(dLL)
    ps = []
    for r in (bB, bL):
        ps.append(r["p_norm"] if r["p_norm"] is not None else 1.0)
    adj = holm(ps)

    fee_ceil = sf.kalshi_taker_fee_ceil(ask)
    fee_cont = sf.kalshi_taker_fee_continuous(ask)
    pnl_ceil = y - ask - fee_ceil
    cost_ceil = ask + fee_ceil
    pnl_cont = y - ask - fee_cont
    cost_cont = ask + fee_cont

    # line slopes on the Dec 24 cohort (metadata/ask only)
    slope_by_series = {}
    for ser, g in hay.groupby("series"):
        g = g.sort_values("line")
        slope_by_series[ser] = {
            "n": int(len(g)),
            "line_min": float(g.line.min()), "line_max": float(g.line.max()),
            "model_p_min": round(float(g.model_p.min()), 6),
            "model_p_max": round(float(g.model_p.max()), 6),
            "model_p_span": round(float(g.model_p.max() - g.model_p.min()), 6),
            "ask_min": round(float(g.ask.min()), 6), "ask_max": round(float(g.ask.max()), 6),
            "model_slope_per_pt": round(float(np.polyfit(g.line.astype(float), g.model_p.astype(float), 1)[0]), 6),
            "ask_slope_per_pt": round(float(np.polyfit(g.line.astype(float), g.ask.astype(float), 1)[0]), 6),
            "hit_rate": round(float(g.y.mean()), 6),
            "brier_model": round(brier(g.y, g.model_p), 6),
            "brier_ask": round(brier(g.y, g.ask), 6),
            "mean_model": round(float(g.model_p.mean()), 6),
            "mean_ask": round(float(g.ask.mean()), 6),
        }

    looks = {
        "model_minus_ask_brier_dec24": {
            "n": int(len(dB)), "effect": round(bB["effect"], 6), "ci": bB["ci"],
            "raw_p": round(float(bB["p_norm"]), 6) if bB["p_norm"] is not None else None,
            "holm_p": round(float(adj[0]), 6),
            "brier_model": round(brier(y, m), 6), "brier_ask": round(brier(y, ask), 6),
        },
        "model_minus_ask_logloss_dec24": {
            "n": int(len(dLL)), "effect": round(bL["effect"], 6), "ci": bL["ci"],
            "raw_p": round(float(bL["p_norm"]), 6) if bL["p_norm"] is not None else None,
            "holm_p": round(float(adj[1]), 6),
            "ll_model": round(log_loss(y, m), 6), "ll_ask": round(log_loss(y, ask), 6),
        },
    }

    # prior-round exposure note (outcome-free, from r539 legs file)
    prior_note = {}
    try:
        d539 = pd.read_csv(R539_LEGS)
        nfl539 = d539[d539["series"].isin(["KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME"])]
        prior_note = {
            "round_539_nfl_game_line_legs": int(len(nfl539)),
            "round_539_nfl_model_p_min": round(float(nfl539.model_p.min()), 6),
            "round_539_nfl_model_p_max": round(float(nfl539.model_p.max()), 6),
        }
    except Exception as e:
        prior_note = {"error": str(e)}

    result = {
        "round": "540",
        "sample_id": SAMPLE_ID,
        "date_pt": DATE_STR,
        "capacity_check": cap,
        "cohort": {
            "n_canonical_yes_legs": int(len(hay)),
            "n_contracts": int(hay.ticker.nunique()),
            "n_games": int(hay.game_key.nunique()),
            "n_dates": 1,
            "series_counts": hay.series.value_counts().to_dict(),
            "minutes_to_tip_min_median_max": [round(float(hay.minutes_to_tip.min()), 2),
                                              round(float(hay.minutes_to_tip.median()), 2),
                                              round(float(hay.minutes_to_tip.max()), 2)],
            "ask_min_max": [round(float(ask.min()), 6), round(float(ask.max()), 6)],
            "model_p_min_max": [round(float(m.min()), 6), round(float(m.max()), 6)],
            "overlap_with_scored_tickers": overlap,
            "model_sources": hay.model_source.value_counts().to_dict(),
            "shadow_fix_applicable_rows": {
                "fbq188_band_080_099": int(((m >= 0.80) & (m <= 0.99)).sum()),
                "gh008_nba_ast_reb": 0, "fbq029_nba": 0, "gh010_ncaab": 0,
            },
        },
        "descriptive": {
            "hit": round(float(y.mean()), 6),
            "mean_model": round(float(m.mean()), 6),
            "mean_ask": round(float(ask.mean()), 6),
            "brier_const05": round(brier(y, np.full_like(y, 0.5)), 6),
            "brier_model": round(brier(y, m), 6),
            "brier_ask": round(brier(y, ask), 6),
            "ll_model": round(log_loss(y, m), 6),
            "ll_ask": round(log_loss(y, ask), 6),
            "roi_kalshi_ceil_at_ask": round(float(pnl_ceil.sum() / cost_ceil.sum()), 6),
            "roi_continuous_at_ask": round(float(pnl_cont.sum() / cost_cont.sum()), 6),
            "mean_pnl_ceil": round(float(pnl_ceil.mean()), 6),
            "by_series": slope_by_series,
        },
        "registered_looks": looks,
        "audit_nfl_alt_rung_model": audit_summary,
        "audit_prior_round_note": prior_note,
        "bootstrap": {"draws": BOOT_DRAWS, "seed": SEED, "cluster": "contract (leg); nested within 1 game"},
        "counts": {"exposed_n": 32, "prospective_n": 0, "held_out_oos": 0,
                   "clock_snapshots": 0, "promotions": 0},
    }
    with open(OUT_PATH, "w") as f:
        json.dump(result, f, indent=1, sort_keys=True)
    hay[["ticker", "series", "line", "y", "ask", "model_p", "model_source", "minutes_to_tip", "snapshot_ts_utc"]].to_csv(LEGS_PATH, index=False)

    # register looks
    rows = []
    for variant in ["model_minus_ask_brier_dec24", "model_minus_ask_logloss_dec24"]:
        lk = looks[variant]
        rows.append(look_ledger.register_look(SAMPLE_ID, "540", variant, lk["effect"], lk["ci"], lk["n"]))
    print(json.dumps({
        "cohort_n": int(len(hay)),
        "brier_model": result["descriptive"]["brier_model"],
        "brier_ask": result["descriptive"]["brier_ask"],
        "hit": result["descriptive"]["hit"],
        "mean_model": result["descriptive"]["mean_model"],
        "mean_ask": result["descriptive"]["mean_ask"],
        "brier_look": looks["model_minus_ask_brier_dec24"],
        "ll_look": looks["model_minus_ask_logloss_dec24"],
        "audit": audit_summary,
        "prior_note": prior_note,
    }, indent=1))


if __name__ == "__main__":
    main()
