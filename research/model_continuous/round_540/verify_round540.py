#!/usr/bin/env python3
"""Round 540 independent verification: re-derives the Dec 24 cohort, the two
registered look effects/CIs, ROI, audit summary and look-ledger rows from the
read-only inputs and compares with result.json. Writes verification.json."""
from __future__ import annotations

import glob
import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path("/workspace/master-betting")
sys.path.insert(0, str(ROOT))
from engine import shadow_fixes as sf  # noqa: E402

OUT_DIR = ROOT / "research/model_continuous/round_540"
RES = json.loads((OUT_DIR / "result.json").read_text())
LEGS = pd.read_csv(OUT_DIR / "legs_dec24.csv")
SETTLED_PATH = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
LEDGER = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"

checks = []


def chk(name, cond, detail=None):
    checks.append({"name": name, "pass": bool(cond), "detail": detail})
    if not cond:
        print("FAIL:", name, detail)


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def ll(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


# --- 1. independent re-derivation of the settled Dec 24 ticker set
settled = {}
for line in open(SETTLED_PATH):
    r = json.loads(line)
    t = r.get("ticker", "")
    if "26DEC24" in t and r.get("status") == "finalized" and r.get("result") in ("yes", "no"):
        settled[t] = r["result"]
chk("settled_26DEC24_count_32", len(settled) == 32, len(settled))

# --- 2. independent quote scan for 2026-12-24
files = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_2026122[2-5]*.parquet")))
frames = []
for f in files:
    d = pd.read_parquet(f)
    d = d[d["game_date_pt"] == "2026-12-24"]
    if len(d):
        frames.append(d)
q = pd.concat(frames)
valid = q[(q.pregame == True) & (q.ask_valid == True) & (q.minutes_to_tip > 0)
          & q.ask.notna() & q.model_p.notna() & (q.ask > 0) & (q.ask < 1)
          & (q.model_p > 0) & (q.model_p < 1)]
valid = valid.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
yes = valid[(valid.side == "yes") & valid.ticker.isin(settled)].copy()
chk("canonical_yes_legs_32", len(yes) == 32, len(yes))
chk("contracts_32", yes.ticker.nunique() == 32, yes.ticker.nunique())
chk("one_game", yes.game_key.nunique() == 1, yes.game_key.nunique())
chk("series_16_16", yes.series.value_counts().to_dict() == {"KXNFLSPREAD": 16, "KXNFLTOTAL": 16},
    yes.series.value_counts().to_dict())
yes["y"] = yes.ticker.map(lambda t: 1 if settled[t] == "yes" else 0)
yes = yes.sort_values(["series", "line", "ticker"]).reset_index(drop=True)

# --- 3. match legs_dec24.csv and recompute metrics
merged = yes.merge(LEGS[["ticker", "y", "ask", "model_p", "model_source", "line"]], on="ticker",
                   suffixes=("_v", "_l"))
chk("legs_csv_covers_32", len(merged) == 32 and set(LEGS.ticker) == set(yes.ticker), len(merged))
chk("legs_csv_y_match", bool((merged.y_v == merged.y_l).all()))
chk("legs_csv_ask_match", bool(np.allclose(merged.ask_v, merged.ask_l, atol=1e-12)))
chk("legs_csv_model_p_match", bool(np.allclose(merged.model_p_v, merged.model_p_l, atol=1e-12)))
chk("legs_csv_line_match", bool(np.allclose(merged.line_v, merged.line_l, atol=1e-12)))
chk("model_source_old_flat_serve",
    set(yes.model_source.unique()) == {"game_model:v2-games-frozen:nfl:spreads:elo",
                                       "game_model:v2-games-frozen:nfl:totals:elo"},
    sorted(yes.model_source.unique().tolist()))

y = yes.y.to_numpy(float); m = yes.model_p.to_numpy(float); a = yes.ask.to_numpy(float)
bm, ba = brier(y, m), brier(y, a)
chk("brier_model_match", abs(bm - RES["descriptive"]["brier_model"]) < 1e-6, (bm, RES["descriptive"]["brier_model"]))
chk("brier_ask_match", abs(ba - RES["descriptive"]["brier_ask"]) < 1e-6, (ba, RES["descriptive"]["brier_ask"]))
chk("hit_match", abs(float(y.mean()) - RES["descriptive"]["hit"]) < 1e-6)
chk("mean_model_match", abs(float(m.mean()) - RES["descriptive"]["mean_model"]) < 1e-6)
chk("mean_ask_match", abs(float(a.mean()) - RES["descriptive"]["mean_ask"]) < 1e-6)
chk("brier_const05", abs(0.25 - RES["descriptive"]["brier_const05"]) < 1e-12)
chk("ll_model_match", abs(ll(y, m) - RES["descriptive"]["ll_model"]) < 1e-6)
chk("ll_ask_match", abs(ll(y, a) - RES["descriptive"]["ll_ask"]) < 1e-6)

dB = (m - y) ** 2 - (a - y) ** 2
pc_m = np.clip(m, 1e-6, 1 - 1e-6); pc_a = np.clip(a, 1e-6, 1 - 1e-6)
dLL = (-(y * np.log(pc_m) + (1 - y) * np.log(1 - pc_m))
       + (y * np.log(pc_a) + (1 - y) * np.log(1 - pc_a)))
look_b = RES["registered_looks"]["model_minus_ask_brier_dec24"]
look_l = RES["registered_looks"]["model_minus_ask_logloss_dec24"]
chk("look_brier_effect_match", abs(float(dB.mean()) - look_b["effect"]) < 1e-6, (float(dB.mean()), look_b["effect"]))
chk("look_ll_effect_match", abs(float(dLL.mean()) - look_l["effect"]) < 1e-6, (float(dLL.mean()), look_l["effect"]))
chk("look_brier_effect_eq_bm_minus_ba", abs((bm - ba) - look_b["effect"]) < 1e-6, (bm - ba, look_b["effect"]))
chk("look_brier_ci_contains_effect", look_b["ci"][0] < look_b["effect"] < look_b["ci"][1], look_b["ci"])
chk("look_ll_ci_contains_effect", look_l["ci"][0] < look_l["effect"] < look_l["ci"][1], look_l["ci"])

# reproduce bootstrap exactly with same seed/draws
rng = np.random.default_rng(20261226)
idx = rng.integers(0, len(dB), size=(2000, len(dB)))
boot_b = dB[idx].mean(axis=1)
lo, hi = np.quantile(boot_b, [0.025, 0.975])
chk("brier_boot_ci_reproduces", abs(round(float(lo), 6) - look_b["ci"][0]) < 1e-9
    and abs(round(float(hi), 6) - look_b["ci"][1]) < 1e-9, ([round(float(lo), 6), round(float(hi), 6)], look_b["ci"]))
rng = np.random.default_rng(20261226)
idx = rng.integers(0, len(dLL), size=(2000, len(dLL)))
boot_l = dLL[idx].mean(axis=1)
lo, hi = np.quantile(boot_l, [0.025, 0.975])
chk("ll_boot_ci_reproduces", abs(round(float(lo), 6) - look_l["ci"][0]) < 1e-9
    and abs(round(float(hi), 6) - look_l["ci"][1]) < 1e-9, ([round(float(lo), 6), round(float(hi), 6)], look_l["ci"]))

# ROI
fc = sf.kalshi_taker_fee_ceil(a); fk = sf.kalshi_taker_fee_continuous(a)
roi_c = float(np.sum(y - a - fc) / np.sum(a + fc))
roi_k = float(np.sum(y - a - fk) / np.sum(a + fk))
chk("roi_ceil_match", abs(roi_c - RES["descriptive"]["roi_kalshi_ceil_at_ask"]) < 1e-6, (roi_c, RES["descriptive"]["roi_kalshi_ceil_at_ask"]))
chk("roi_cont_match", abs(roi_k - RES["descriptive"]["roi_continuous_at_ask"]) < 1e-6, (roi_k, RES["descriptive"]["roi_continuous_at_ask"]))

# applies rows / band
chk("fbq188_band_zero", int(((m >= 0.80) & (m <= 0.99)).sum()) == 0)
chk("model_p_range_match", abs(float(m.min()) - RES["cohort"]["model_p_min_max"][0]) < 1e-6
    and abs(float(m.max()) - RES["cohort"]["model_p_min_max"][1]) < 1e-6)
chk("ask_range_match", abs(float(a.min()) - RES["cohort"]["ask_min_max"][0]) < 1e-6
    and abs(float(a.max()) - RES["cohort"]["ask_min_max"][1]) < 1e-6)
chk("minutes_to_tip_9_39", bool((yes.minutes_to_tip.round(2) == 9.39).all()), sorted(yes.minutes_to_tip.round(2).unique().tolist()))

# --- 4. overlap with previously scored tickers
overlap = set()
for line in open(ROOT / "research/forward_tracker/results.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if "26DEC24" in r.get("ticker", ""):
        overlap.add(r["ticker"])
for p in [ROOT / "research/model_continuous/round_534/events_testA.csv",
          ROOT / "research/model_continuous/round_534/legs_testB.csv",
          ROOT / "research/model_continuous/round_539/legs.csv"]:
    d = pd.read_csv(p)
    overlap |= set(d["ticker"].dropna().astype(str))
chk("zero_overlap_scored_tickers", len(set(yes.ticker) & overlap) == 0, sorted(set(yes.ticker) & overlap))
chk("no_26DEC24_in_forward_tracker", sum("26DEC24" in t for t in overlap) == 0)

# --- 5. audit summary independent recompute
src_rows = {}
src_meta = {}
for f in sorted(glob.glob(QUOTE_GLOB)):
    df = pd.read_parquet(f, columns=["snapshot_ts_utc", "sport", "market_type", "side",
                                     "ticker", "line", "model_p", "model_source", "ask"])
    n = df[(df.sport == "NFL") & (df.side == "yes")
           & df.market_type.isin(["spread", "total"]) & df.model_p.notna()]
    if not len(n):
        continue
    for mt in ["spread", "total"]:
        d = n[n.market_type == mt]
        if len(d) < 3:
            continue
        src = str(d.model_source.iloc[0])
        if "alt_dist" in src:
            c = "new_" + mt
        elif "v2-games-frozen" in src:
            c = "old_" + mt
        else:
            c = "other_" + mt
        meta = src_meta.setdefault(c, {"srcs": set(), "files": set(), "first": None, "last": None})
        meta["srcs"].add(src); meta["files"].add(pathlib.Path(f).name)
        ts = str(d.snapshot_ts_utc.iloc[0])
        if meta["first"] is None or ts < meta["first"]:
            meta["first"] = ts
        if meta["last"] is None or ts > meta["last"]:
            meta["last"] = ts
        rec = src_rows.setdefault(c, {"rows": 0, "slopes_m": [], "slopes_a": [], "pmin": 9, "pmax": 0, "gaps": 0, "askn": 0})
        rec["rows"] += len(d)
        rec["pmin"] = min(rec["pmin"], float(d.model_p.min()))
        rec["pmax"] = max(rec["pmax"], float(d.model_p.max()))
        both = d[d.ask.notna() & (d.ask > 0) & (d.ask < 1)]
        rec["askn"] += len(both)
        rec["gaps"] += int((np.abs(both.model_p - both.ask) > 0.20).sum())
        snap_m, snap_a = [], []
        for gk, g in d.groupby(d.ticker.str.split("-").str[1]):
            if g.line.nunique() >= 3 and len(g) >= 3:
                snap_m.append(float(np.polyfit(g.line.astype(float), g.model_p.astype(float), 1)[0]))
                ga = g[g.ask.notna() & (g.ask > 0) & (g.ask < 1)]
                if ga.line.nunique() >= 3:
                    snap_a.append(float(np.polyfit(ga.line.astype(float), ga.ask.astype(float), 1)[0]))
        if snap_m:
            rec["slopes_m"].append(float(np.mean(snap_m)))
        if snap_a:
            rec["slopes_a"].append(float(np.mean(snap_a)))
        rec["snap_games"] = rec.get("snap_games", 0) + len(snap_m)

aud = RES["audit_nfl_alt_rung_model"]
for c in ["old_spread", "old_total", "new_spread", "new_total"]:
    if c not in aud:
        chk(f"audit_{c}_present", False)
        continue
    rec = src_rows[c]; meta = src_meta[c]; j = aud[c]
    chk(f"audit_{c}_rows", rec["rows"] == j["rows_across_snapshots"], (rec["rows"], j["rows_across_snapshots"]))
    chk(f"audit_{c}_snapshots", len(meta["files"]) == j["snapshots"], (len(meta["files"]), j["snapshots"]))
    chk(f"audit_{c}_slope_fits", rec.get("snap_games", 0) == j["snapshot_game_series_slope_fits"],
        (rec.get("snap_games", 0), j["snapshot_game_series_slope_fits"]))
    chk(f"audit_{c}_model_slope_median", abs(round(float(np.median(rec["slopes_m"])), 6) - j["model_slope_median_per_pt"]) < 1e-6,
        (round(float(np.median(rec["slopes_m"])), 6), j["model_slope_median_per_pt"]))
    chk(f"audit_{c}_ask_slope_median", abs(round(float(np.median(rec["slopes_a"])), 6) - j["ask_slope_median_per_pt"]) < 1e-6,
        (round(float(np.median(rec["slopes_a"])), 6), j["ask_slope_median_per_pt"]))
    chk(f"audit_{c}_p_min", abs(rec["pmin"] - j["model_p_min"]) < 1e-6, (rec["pmin"], j["model_p_min"]))
    chk(f"audit_{c}_p_max", abs(rec["pmax"] - j["model_p_max"]) < 1e-6, (rec["pmax"], j["model_p_max"]))
    chk(f"audit_{c}_gap_count", rec["gaps"] == j["rows_abs_model_minus_ask_gt020"],
        (rec["gaps"], j["rows_abs_model_minus_ask_gt020"]))
    chk(f"audit_{c}_first_ts", meta["first"] == j["first_ts"], (meta["first"], j["first_ts"]))
    chk(f"audit_{c}_last_ts", meta["last"] == j["last_ts"], (meta["last"], j["last_ts"]))
    chk(f"audit_{c}_sources", meta["srcs"] == set(j["sources"]), (sorted(meta["srcs"]), j["sources"]))

# key direction assertions
chk("old_spread_slope_lt_one_quarter_of_ask",
    abs(aud["old_spread"]["model_slope_median_per_pt"]) < 0.25 * abs(aud["old_spread"]["ask_slope_median_per_pt"]))
chk("old_total_slope_lt_one_tenth_of_ask",
    abs(aud["old_total"]["model_slope_median_per_pt"]) < 0.10 * abs(aud["old_total"]["ask_slope_median_per_pt"]))
chk("new_total_slope_close_to_ask",
    abs(abs(aud["new_total"]["model_slope_median_per_pt"]) / abs(aud["new_total"]["ask_slope_median_per_pt"]) - 1) < 0.1)
chk("old_gt_new_boundary_17_05_to_18_38",
    aud["old_spread"]["last_ts"] < "2026-12-26T18:00:00+00:00" and aud["new_total"]["first_ts"] > "2026-12-26T18:30:00+00:00",
    (aud["old_spread"]["last_ts"], aud["new_total"]["first_ts"]))

# --- 6. look ledger rows
rows = [json.loads(l) for l in open(LEDGER)]
srows = [r for r in rows if r.get("sample_id") == RES["sample_id"]]
chk("ledger_two_rows", len(srows) == 2, len(srows))
variants = {r["variant"]: r for r in srows}
chk("ledger_brier_row", "model_minus_ask_brier_dec24" in variants
    and abs(variants["model_minus_ask_brier_dec24"]["effect"] - look_b["effect"]) < 1e-9
    and variants["model_minus_ask_brier_dec24"]["n"] == 32
    and variants["model_minus_ask_brier_dec24"]["round"] == "540")
chk("ledger_ll_row", "model_minus_ask_logloss_dec24" in variants
    and abs(variants["model_minus_ask_logloss_dec24"]["effect"] - look_l["effect"]) < 1e-9
    and variants["model_minus_ask_logloss_dec24"]["n"] == 32
    and variants["model_minus_ask_logloss_dec24"]["round"] == "540")
chk("ledger_capacity_within_3", len(srows) <= 3)

# --- 7. counts and deliverable files
chk("counts_block", RES["counts"] == {"exposed_n": 32, "prospective_n": 0, "held_out_oos": 0,
                                      "clock_snapshots": 0, "promotions": 0}, RES["counts"])
chk("prereg_exists", (OUT_DIR / "PREREG.md").exists())
chk("report_exists", (OUT_DIR / "REPORT.md").exists())
chk("prereg_written_before_score_mtime",
    (OUT_DIR / "PREREG.md").stat().st_mtime <= (OUT_DIR / "result.json").stat().st_mtime)
chk("prior_note_r539_85_legs", RES["audit_prior_round_note"]["round_539_nfl_game_line_legs"] == 85)

n_pass = sum(c["pass"] for c in checks)
ver = {"checks_total": len(checks), "checks_pass": n_pass, "checks_fail": len(checks) - n_pass,
       "all_pass": n_pass == len(checks), "checks": checks}
(OUT_DIR / "verification.json").write_text(json.dumps(ver, indent=1, sort_keys=True))
print(f"{n_pass}/{len(checks)} checks PASS")
print("exit_ok" if ver["all_pass"] else "FAILURES")
sys.exit(0 if ver["all_pass"] else 1)
