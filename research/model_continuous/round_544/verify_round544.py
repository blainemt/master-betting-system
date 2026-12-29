#!/usr/bin/env python3
"""Round 544 independent verification.

Recomputes cohort membership, settlements, near-tip canonical row selection,
all registered looks + descriptive metrics + Holm from legs_residual.csv, the
look-ledger rows, and re-scans the recorded quote_time_log snapshot files to
recompute the served-model audit (model-source summary, ladder slopes, net-lock).
Writes verification.json and prints a summary.
"""
from __future__ import annotations

import collections
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from engine import shadow_fixes as sf  # noqa: E402

SAMPLE_ID = "qtl_residual_post_dec18_exposed_2026"
SEED = 2026544
N_BOOT = 2000

RES_PATH = ROOT / "research/forward_tracker/results.jsonl"
CHAL_PATH = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
LOG_PATH = ROOT / "research/forward_tracker/log.jsonl"
QTL_DIR = ROOT / "research/model_continuous/quote_time_log/log"
R534_EVENTS = ROOT / "research/model_continuous/round_534/events_testA.csv"
R534_LEGS = ROOT / "research/model_continuous/round_534/legs_testB.csv"
R539_LEGS = ROOT / "research/model_continuous/round_539/legs.csv"
R540_LEGS = ROOT / "research/model_continuous/round_540/legs_dec24.csv"


CHECKS = []


def chk(name, cond, detail=""):
    CHECKS.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    if not cond:
        print("FAIL", name, detail)


def brier(y, p):
    return (y - p) ** 2


def logloss(y, p):
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))


def boot_mean(values, clusters):
    values = np.asarray(values, dtype=float)
    cl = collections.defaultdict(list)
    for i, c in enumerate(clusters):
        cl[str(c)].append(i)
    keys = list(cl.keys())
    k = len(keys)
    n = len(values)
    c_sum = np.array([float(np.sum(values[cl[g]])) for g in keys])
    c_n = np.array([float(len(cl[g])) for g in keys])
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, k, size=(N_BOOT, k))
    boot = c_sum[idx].sum(axis=1) / c_n[idx].sum(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    eff = float(np.mean(values))
    sd = float(np.std(boot, ddof=1))
    p = float(math.erfc(abs(eff) / sd / math.sqrt(2.0))) if sd > 0 else 1.0
    return eff, [float(lo), float(hi)], p, k


def holm(ps, alpha=0.05):
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adj = [1.0] * m
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * ps[i]))
        adj[i] = run
    return adj, [a <= alpha for a in adj]


def load_maps():
    res = {}
    for line in open(RES_PATH):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("status") == "finalized" and d.get("result") in ("yes", "no") and d.get("ticker"):
            res[d["ticker"]] = d["result"]
    chal = {}
    for line in open(CHAL_PATH):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("status") == "finalized" and d.get("result") in ("yes", "no") and d.get("ticker"):
            chal[d["ticker"]] = d["result"]
    return res, chal


def main():
    result = json.load(open(ROUND / "result.json"))
    legs = pd.read_csv(ROUND / "legs_residual.csv")

    # ---------- A. leg-level checks ----------
    chk("legs_rows_1370", len(legs) == 1370, len(legs))
    chk("legs_unique_tickers", legs["ticker"].nunique() == 1370, legs["ticker"].nunique())
    chk("legs_games_91", legs["game_key"].nunique() == 91, legs["game_key"].nunique())
    chk("legs_dates", sorted(legs["game_date_pt"].unique().tolist()) ==
        ["2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"], sorted(legs["game_date_pt"].unique().tolist()))
    chk("all_dates_ge_dec18", bool((legs["game_date_pt"] >= "2026-12-18").all()))

    sm = legs.groupby(["sport", "market_type"]).size().to_dict()
    expect_sm = {
        ("NBA", "prop_assists"): 330, ("NBA", "prop_points"): 175,
        ("NBA", "prop_rebounds"): 237, ("NBA", "prop_threes"): 388,
        ("NCAAB", "moneyline"): 28, ("NCAAB", "spread"): 43, ("NCAAB", "total"): 82,
        ("NHL", "prop_points"): 71, ("NFL", "spread"): 9, ("NFL", "total"): 7,
    }
    chk("sport_market_counts", sm == expect_sm, sm)

    src = legs["model_source"].value_counts().to_dict()
    chk("model_source_counts", src == {
        "nba-p0-cv-selected|v3_glm": 718,
        "nba-p0-cv-selected|v3_glm_empirical": 412,
        "ncaab_shadow:cbb_track_travel_v1_2026-11-30": 153,
        "nhl-p0-cv-selected|v3_glm": 71,
        "game_model:v2-games-frozen:nfl:spreads:elo": 9,
        "game_model:v2-games-frozen:nfl:totals:elo": 7,
    }, src)

    res_map, chal_map = load_maps()
    chk("settlement_counts", (len(res_map), len(chal_map)) == (31141, 57023), (len(res_map), len(chal_map)))
    chk("all_settle_in_chalk", legs["ticker"].isin(chal_map).all())
    chk("zero_in_forward_results", not legs["ticker"].isin(res_map).any())

    y_expect = legs["ticker"].map(lambda t: 1.0 if chal_map[t] == "yes" else 0.0).to_numpy()
    chk("y_matches_settlement", bool(np.array_equal(y_expect, legs["y"].to_numpy())))
    chk("y_binary", set(legs["y"].unique().tolist()) <= {0.0, 1.0}, sorted(legs["y"].unique().tolist()))

    # prior scored universe overlap
    logtk = set()
    for line in open(LOG_PATH):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        t = d.get("ticker") or d.get("market_ticker")
        if t:
            logtk.add(t)
    scored = set(logtk)
    for p in (R534_EVENTS, R534_LEGS, R539_LEGS, R540_LEGS):
        df = pd.read_csv(p, usecols=lambda c: c == "ticker")
        scored |= set(df["ticker"].astype(str))
    chk("overlap_forward_tracker_log_zero", not legs["ticker"].isin(logtk).any(), int(legs["ticker"].isin(logtk).sum()))
    chk("overlap_prior_rounds_zero", not legs["ticker"].isin(scored).any(), int(legs["ticker"].isin(scored).sum()))

    # ---------- B. metric recomputation from legs (ticker order = scoring order) ----------
    L = legs.sort_values("ticker").reset_index(drop=True)
    y = L["y"].to_numpy()
    mp = L["model_p"].to_numpy()
    ask = L["ask"].to_numpy()
    db = brier(y, mp) - brier(y, ask)
    dl = logloss(y, mp) - logloss(y, ask)
    chk("legs_dbrier_matches", bool(np.allclose(db, L["dbrier"].to_numpy(), atol=1e-12)))
    chk("legs_dll_matches", bool(np.allclose(dl, L["dll"].to_numpy(), atol=1e-12)))

    look_specs = [
        ("residual_all_model_minus_ask_brier", np.ones(len(L), dtype=bool), db, "dbrier"),
        ("residual_all_model_minus_ask_logloss", np.ones(len(L), dtype=bool), dl, "dll"),
        ("residual_nba_props_model_minus_ask_brier",
         ((L["sport"] == "NBA") & L["market_type"].str.startswith("prop_")).to_numpy(), db, "dbrier"),
    ]
    calc = []
    for name, mask, vec, metric in look_specs:
        eff, ci, p, k = boot_mean(vec[mask], L.loc[mask, "game_key"].to_numpy())
        calc.append({"variant": name, "effect": eff, "ci": ci, "raw_p": p, "n": int(mask.sum()), "games": k})
    adj, rej = holm([c["raw_p"] for c in calc])
    for c, a, j in zip(calc, adj, rej):
        c["holm_p"] = a
        c["holm_reject_0.05"] = j

    reg = result["registered_looks"]
    chk("registered_3", len(reg) == 3, len(reg))
    for c in calc:
        r = [x for x in reg if x["variant"] == c["variant"]][0]
        chk(f"effect_{c['variant']}", abs(r["effect"] - c["effect"]) < 1e-12, (r["effect"], c["effect"]))
        chk(f"ci_{c['variant']}", all(abs(a - b) < 1e-12 for a, b in zip(r["ci"], c["ci"])), (r["ci"], c["ci"]))
        chk(f"n_{c['variant']}", r["n"] == c["n"], (r["n"], c["n"]))
        chk(f"rawp_{c['variant']}", abs(r["raw_p"] - c["raw_p"]) < 1e-12, (r["raw_p"], c["raw_p"]))
        chk(f"holmp_{c['variant']}", abs(r["holm_p"] - c["holm_p"]) < 1e-12, (r["holm_p"], c["holm_p"]))

    # point estimates match published numbers
    chk("pooled_dbrier_matches_out", abs(calc[0]["effect"] - 0.004031) < 1e-6, calc[0]["effect"])
    chk("pooled_dll_matches_out", abs(calc[1]["effect"] - 0.001233) < 1e-6, calc[1]["effect"])
    chk("nba_dbrier_matches_out", abs(calc[2]["effect"] + 0.004025) < 1e-6, calc[2]["effect"])

    # descriptive subsets from legs
    by_sport = result["cohort"]["by_sport"]
    for sp in ["NBA", "NCAAB", "NHL", "NFL"]:
        g = L[L["sport"] == sp]
        d = by_sport[sp]
        fee = sf.kalshi_taker_fee_ceil(g["ask"].to_numpy())
        roi = float(np.sum(g["y"].to_numpy() - g["ask"].to_numpy() - fee) /
                    np.sum(g["ask"].to_numpy() + fee))
        chk(f"subset_n_{sp}", d["n"] == len(g), (d["n"], len(g)))
        chk(f"subset_games_{sp}", d["games"] == g["game_key"].nunique(), (d["games"], g["game_key"].nunique()))
        chk(f"subset_hit_{sp}", abs(d["hit"] - g["y"].mean()) < 1e-12)
        chk(f"subset_dbrier_{sp}", abs(d["dbrier"] - np.mean(g["dbrier"])) < 1e-12)
        chk(f"subset_dll_{sp}", abs(d["dll"] - np.mean(g["dll"])) < 1e-12)
        chk(f"subset_roi_{sp}", abs(d["roi_ceil"] - roi) < 1e-12, (d["roi_ceil"], roi))

    nfl = result["descriptive_ci"]["nfl_brier"]
    chk("nfl_ci_none_small_cluster", nfl.get("ci") is None and nfl.get("raw_p") is None, nfl)
    chk("nfl_one_game", L[L["sport"] == "NFL"]["game_key"].nunique() == 1)
    chk("ncaab_dbrier_descriptive", abs(result["descriptive_ci"]["ncaab_brier"]["effect"] - 0.04177) < 1e-4)

    # ---------- C. look ledger ----------
    ledger = [json.loads(l) for l in open(ROOT / "research/model_continuous/LOOK_LEDGER.jsonl") if l.strip()]
    rows = [r for r in ledger if r.get("sample_id") == SAMPLE_ID]
    chk("ledger_3_rows", len(rows) == 3, len(rows))
    chk("ledger_round_544", all(str(r.get("round")) == "544" for r in rows))
    chk("ledger_variants", sorted(r["variant"] for r in rows) == sorted(c["variant"] for c in calc))
    for r in rows:
        c = [x for x in calc if x["variant"] == r["variant"]][0]
        chk(f"ledger_match_{r['variant']}",
            abs(r["effect"] - c["effect"]) < 1e-12 and all(abs(a - b) < 1e-12 for a, b in zip(r["ci"], c["ci"]))
            and r["n"] == c["n"])

    # ---------- D. raw snapshot audit recompute ----------
    snap_names = result["audit"]["snapshot_files"]
    chk("snapshot_file_count", len(snap_names) == result["audit"]["snapshots"] == 536, len(snap_names))
    chk("snapshot_files_exist", all((QTL_DIR / s).exists() for s in snap_names))
    chk("snapshot_first_last", snap_names[0] == "snap_20261203T0610Z.parquet" and
        snap_names[-1].startswith("snap_20261227T"), (snap_names[0], snap_names[-1]))
    legs_by_ticker = {t: i for i, t in enumerate(L["ticker"])}
    residual_set = set(L["ticker"])
    best_cand = {}   # ticker -> (dist, -ts, snapshot_id, mtt, ask, model_p, bid)
    src_agg = collections.Counter()
    src_info = {}    # (sp,mt,src) -> [n, n_p, pmin, pmax, n_ask, off_ask, tsmin, tsmax]
    lock_total = lock_raw = lock_fee = 0
    slope_acc = collections.defaultdict(list)  # (sport,mt,era) -> arrays
    raw_leg_match = {t: 0 for t in residual_set}

    def era_of(ms):
        ms = str(ms)
        if "v2-games-frozen" in ms:
            return "old_v2-games-frozen"
        if "alt_dist-v1" in ms:
            return "new_alt_dist-v1"
        if "ncaab_shadow" in ms:
            return "ncaab_shadow"
        return "other"

    cols = ["snapshot_id", "snapshot_ts_utc", "sport", "market_type", "event_ticker", "ticker",
            "game_date_pt", "game_key", "line", "side", "ask", "bid", "ask_valid", "pregame",
            "minutes_to_tip", "model_p", "model_source", "yes_ask", "no_ask", "yes_bid", "no_bid"]

    for fn in snap_names:
        d = pq.read_table(QTL_DIR / fn, columns=cols).to_pandas()
        yrows = d[d["side"] == "yes"]
        # source summary
        for (sp, mt, s), g in yrows.groupby(["sport", "market_type", "model_source"], dropna=False):
            s = None if (not isinstance(s, str) and pd.isna(s)) else s
            key = (sp, mt, s)
            n = len(g)
            np_ = int(g["model_p"].notna().sum())
            pmin = g["model_p"].min()
            pmax = g["model_p"].max()
            has_ask = g["ask"].notna() & np.isfinite(g["ask"])
            n_ask = int(has_ask.sum())
            off = int(np.sum(np.abs(g["model_p"] - g["ask"]) > 0.20)) if n_ask else 0
            tmin = g["snapshot_ts_utc"].min()
            tmax = g["snapshot_ts_utc"].max()
            if key not in src_info:
                src_info[key] = [n, np_, pmin, pmax, n_ask, off, tmin, tmax]
            else:
                a = src_info[key]
                a[0] += n
                a[1] += np_
                a[2] = min(a[2], pmin) if pd.notna(pmin) else a[2]
                a[3] = max(a[3], pmax) if pd.notna(pmax) else a[3]
                a[4] += n_ask
                a[5] += off
                a[6] = min(a[6], tmin)
                a[7] = max(a[7], tmax)
        # net-lock
        yy = yrows[yrows["yes_ask"].notna() & yrows["no_ask"].notna() &
                   yrows["yes_bid"].notna() & yrows["no_bid"].notna()]
        if len(yy):
            s1 = yy["yes_ask"].to_numpy(dtype=float)
            s2 = yy["no_ask"].to_numpy(dtype=float)
            fee = np.ceil(0.07 * s1 * (1 - s1) * 100) / 100.0 + np.ceil(0.07 * s2 * (1 - s2) * 100) / 100.0
            lock_total += len(yy)
            lock_raw += int(np.sum(s1 + s2 < 1.0))
            lock_fee += int(np.sum(s1 + s2 + fee < 1.0))
        # ladders
        ls = yrows[yrows["sport"].isin(["NCAAB", "NFL"]) & yrows["market_type"].isin(["spread", "total"])
                   & yrows["model_p"].notna() & yrows["ask"].notna()].copy()
        if len(ls):
            ls["teamkey"] = np.where(ls["market_type"] == "spread",
                                     ls["ticker"].map(lambda t: re.sub(r"\d+$", "", str(t).split("-")[-1])),
                                     "TOT")
            for (sid, ev, tk, sp, mt), grp in ls.groupby(["snapshot_id", "event_ticker", "teamkey", "sport", "market_type"], sort=False):
                if len(grp) < 3 or grp["line"].nunique() < 3 or grp["line"].std() == 0:
                    continue
                line = grp["line"].to_numpy(dtype=float)
                mpv = grp["model_p"].to_numpy(dtype=float)
                askv = grp["ask"].to_numpy(dtype=float)
                ms = float(np.polyfit(line, mpv, 1)[0])
                a_sl = float(np.polyfit(line, askv, 1)[0])
                slope_acc[(sp, mt, era_of(grp["model_source"].iloc[0]))].append(
                    (ms, a_sl, len(grp), float(line.max() - line.min()), float(mpv.max() - mpv.min())))
        # residual leg raw match + canonical selection
        rr = yrows[yrows["ticker"].isin(residual_set)]
        if len(rr):
            for _, row in rr.iterrows():
                t = row["ticker"]
                if (row["pregame"] == True and row["ask_valid"] == True and pd.notna(row["ask"])
                        and pd.notna(row["model_p"]) and 5 <= row["minutes_to_tip"] <= 240):
                    dist = abs(row["minutes_to_tip"] - 30.0)
                    ts = str(row["snapshot_ts_utc"])
                    cur = best_cand.get(t)
                    if cur is None or dist < cur[0] - 1e-12 or (abs(dist - cur[0]) < 1e-12 and ts > cur[1]):
                        best_cand[t] = (dist, ts, row["snapshot_id"], row["minutes_to_tip"], row["ask"],
                                        row["model_p"], row["bid"], row["model_source"], row["sport"],
                                        row["market_type"], row["game_date_pt"], row["game_key"],
                                        row["line"])
                # exact match to selected leg row
                i = legs_by_ticker[t]
                lr = L.iloc[i]
                if (row["snapshot_id"] == lr["snapshot_id"] and abs(row["model_p"] - lr["model_p"]) < 1e-12
                        and abs(row["ask"] - lr["ask"]) < 1e-12):
                    raw_leg_match[t] = raw_leg_match.get(t, 0) + 1

    chk("all_legs_have_raw_row_match", all(v >= 1 for v in raw_leg_match.values()), sum(1 for v in raw_leg_match.values() if v >= 1))
    chk("canonical_covers_all_residual", len(best_cand) == 1370, len(best_cand))
    canon_ok = True
    for t in residual_set:
        i = legs_by_ticker[t]
        lr = L.iloc[i]
        bc = best_cand.get(t)
        if bc is None or bc[2] != lr["snapshot_id"] or abs(bc[4] - lr["ask"]) > 1e-12 or abs(bc[5] - lr["model_p"]) > 1e-12:
            canon_ok = False
            break
    chk("canonical_near_tip_selection", canon_ok)

    # audit totals vs result.json
    aud = result["audit"]
    chk("net_lock_total", lock_total == aud["net_lock"]["snapshot_tickers_checked"], (lock_total, aud["net_lock"]["snapshot_tickers_checked"]))
    chk("net_lock_raw_zero", lock_raw == 0 and aud["net_lock"]["raw_sum_lt_1"] == 0, lock_raw)
    chk("net_lock_fee_zero", lock_fee == 0 and aud["net_lock"]["fee_adjusted_lt_1"] == 0, lock_fee)

    # source summary match for key rows
    published = {(r["sport"], r["market_type"], (None if r["model_source"] is None else r["model_source"])): r
                 for r in aud["model_sources"]}
    for key, info in src_info.items():
        if key not in published:
            chk(f"source_present_{key}", False)
            continue
        p = published[key]
        cond = (p["n"] == info[0] and p["n_p"] == info[1] and p["n_ask"] == info[4]
                and p["off_ask"] == info[5])
        chk(f"source_match_{key[0]}_{key[1]}_{str(key[2])[:24]}", cond, (p["n"], info[0]))
    chk("source_summary_all_match", len(src_info) == len(published), (len(src_info), len(published)))

    # ladder audit match
    lad = aud["ladders"]
    for key, vals in slope_acc.items():
        k2 = f"{key[0]}|{key[1]}|{key[2]}"
        chk(f"ladder_key_{k2}", k2 in lad, k2)
        if k2 not in lad:
            continue
        arr = np.array(vals, dtype=float)
        pl = lad[k2]
        chk(f"ladder_groups_{k2}", pl["groups"] == len(arr), (pl["groups"], len(arr)))
        chk(f"ladder_rows_{k2}", pl["rows"] == int(arr[:, 2].sum()), (pl["rows"], int(arr[:, 2].sum())))
        chk(f"ladder_med_mslope_{k2}", abs(pl["median_model_slope"] - float(np.median(arr[:, 0]))) < 1e-12)
        chk(f"ladder_med_aslope_{k2}", abs(pl["median_ask_slope"] - float(np.median(arr[:, 1]))) < 1e-12)
    chk("ladder_keys_all_recomputed", len(slope_acc) == len(lad), (len(slope_acc), len(lad)))

    # specific audit facts in report
    old_s = lad.get("NFL|spread|old_v2-games-frozen", {})
    old_t = lad.get("NFL|total|old_v2-games-frozen", {})
    new_s = lad.get("NFL|spread|new_alt_dist-v1", {})
    new_t = lad.get("NFL|total|new_alt_dist-v1", {})
    chk("old_nfl_spread_rows", old_s.get("rows") == 35255, old_s.get("rows"))
    chk("old_nfl_total_rows", old_t.get("rows") == 26049, old_t.get("rows"))
    chk("new_nfl_spread_rows", new_s.get("rows") == 513, new_s.get("rows"))
    chk("new_nfl_total_rows", new_t.get("rows") == 2584, new_t.get("rows"))
    chk("old_nfl_flat_slopes", old_s.get("median_model_slope", 0) > -0.006 and old_t.get("median_model_slope", 0) > -0.003)
    chk("new_nfl_responsive", abs(new_s.get("median_model_slope", 0) - new_s.get("median_ask_slope", 0)) < 0.01
        and abs(new_t.get("median_model_slope", 0) - new_t.get("median_ask_slope", 0)) < 0.01)
    nc_s = lad.get("NCAAB|spread|ncaab_shadow", {})
    nc_t = lad.get("NCAAB|total|ncaab_shadow", {})
    chk("ncaab_spread_rows", nc_s.get("rows", 0) > 0 and nc_s.get("median_model_slope", 0) < -0.01)
    chk("ncaab_total_rows", nc_t.get("rows", 0) > 0 and nc_t.get("median_model_slope", 0) < -0.01)
    chk("ncaab_responsive_share", (nc_s.get("wide_share_span_lt_0.05") or 0) < 0.05 and (nc_t.get("wide_share_span_lt_0.05") or 0) < 0.05)

    n_pass = sum(1 for c in CHECKS if c["pass"])
    out = {
        "round": "544",
        "sample_id": SAMPLE_ID,
        "checks_total": len(CHECKS),
        "checks_passed": n_pass,
        "all_pass": n_pass == len(CHECKS),
        "checks": CHECKS,
    }
    with open(ROUND / "verification.json", "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(f"verification: {n_pass}/{len(CHECKS)} PASS")
    if n_pass != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
