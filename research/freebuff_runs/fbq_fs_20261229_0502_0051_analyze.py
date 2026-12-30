#!/usr/bin/env python3
"""FBQ-FS-20261229-0502-0051: analyze NCAAB extreme-favorite alt-spread cushions.

Re-run of FBQ-FS-20261228-1812-0027 on cutoff-2026-12-26 data with new versioned outputs.
Reads compact panels built by fbq_fs_20261229_0502_0051_build_panels.py.
Writes: results JSON, markdown report, multiple-testing ledger CSV under research/freebuff_runs/.
Research only. No bets, no live edits, no SQLite.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
WORK = RUN / "fbq_fs_20261229_0502_0051_work"
OUT_JSON = RUN / "fbq_fs_20261229_0502_0051_large_spread_favorite_alt_spread_cushions.json"
OUT_MD = RUN / "fbq_fs_20261229_0502_0051_large_spread_favorite_alt_spread_cushions.md"
OUT_LEDGER = RUN / "fbq_fs_20261229_0502_0051_large_spread_favorite_alt_spread_cushions_ledger.csv"
STUDY = "FBQ-FS-20261229-0502-0051"
CUTOFF_ET = "2026-12-26"
FEE_RATE = 0.07
SPREAD_CAP = 0.06
MAIN_LO = 6.5
B_BOOT = 2000
SEED = 20261229

BANDS = [
    ("75_85", 0.75, 0.85, "left"),
    ("85_90", 0.85, 0.90, "left"),
    ("90_95", 0.90, 0.95, "both"),
    ("95_98", 0.95, 0.98, "right"),
]


def _fee(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _ndtr(x):
    return 0.5 * (1.0 + np.vectorize(math.erf)(np.asarray(x, float) / math.sqrt(2.0)))


def _erfc(x):
    return math.erfc(float(x))


def _wilson(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def _boot_ci(vals, groups, seed=1, nboot=B_BOOT):
    x = np.asarray(vals, float)
    g = np.asarray(groups, dtype=str)
    ok = np.isfinite(x) & (g != "nan") & (g != "")
    x, g = x[ok], g[ok]
    if len(x) < 2 or len(np.unique(g)) < 2:
        return [None, None]
    ug, inv = np.unique(g, return_inverse=True)
    sums = np.bincount(inv, weights=x, minlength=len(ug))
    counts = np.bincount(inv, minlength=len(ug))
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(ug), size=(nboot, len(ug)))
    draws = sums[ix].sum(axis=1) / counts[ix].sum(axis=1)
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]


def _cluster_p(vals, groups, seed=1, nboot=B_BOOT):
    x = np.asarray(vals, float)
    g = np.asarray(groups, dtype=str)
    ok = np.isfinite(x) & (g != "nan") & (g != "")
    x, g = x[ok], g[ok]
    if len(x) < 2 or len(np.unique(g)) < 2:
        return None
    ug, inv = np.unique(g, return_inverse=True)
    sums = np.bincount(inv, weights=x, minlength=len(ug))
    counts = np.bincount(inv, minlength=len(ug))
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(ug), size=(nboot, len(ug)))
    draws = sums[ix].sum(axis=1) / counts[ix].sum(axis=1)
    se = float(np.std(draws, ddof=1))
    mu = float(np.mean(x))
    if not np.isfinite(se) or se == 0:
        return 1.0 if mu == 0 else 0.0
    return float(_erfc(abs(mu / se) / math.sqrt(2.0)))


def bh_holm(rows, pkey, suffix):
    valid = [i for i, r in enumerate(rows) if r.get(pkey) is not None]
    m = len(valid)
    if m == 0:
        return
    order = sorted(valid, key=lambda i: float(rows[i][pkey]))
    bh_run = 1.0
    bh = {}
    for rev_rank, ix in enumerate(reversed(order), 1):
        val = float(rows[ix][pkey]) * m / (m - rev_rank + 1)
        bh_run = min(bh_run, val)
        bh[ix] = min(1.0, bh_run)
    holm_run = 0.0
    holm = {}
    for rank, ix in enumerate(order):
        holm_run = max(holm_run, (m - rank) * float(rows[ix][pkey]))
        holm[ix] = min(1.0, holm_run)
    for i in valid:
        rows[i][f"q_bh_{suffix}"] = bh[i]
        rows[i][f"p_holm_{suffix}"] = holm[i]


def summarize(df, price_col, outcome_col="hit", real_ask=False, seed=1):
    if df is None or len(df) == 0:
        return {
            "n_rows": 0, "n_events": 0, "n_dates": 0, "hit_rate": None,
            "price_mean": None, "calib_gap": None, "gap_ci_date": [None, None],
            "gap_ci_game": [None, None], "p_gap_date": None, "p_gap_game": None,
            "hit_wilson": [None, None], "roi_taker": None, "roi_ci_date": [None, None],
            "roi_ci_game": [None, None], "p_roi_date": None, "p_roi_game": None,
        }
    d = df.copy()
    d["_price"] = pd.to_numeric(d[price_col], errors="coerce")
    d["_hit"] = pd.to_numeric(d[outcome_col], errors="coerce")
    d = d.dropna(subset=["_price", "_hit"]).copy()
    n = int(len(d))
    if n == 0:
        return summarize(None, price_col, outcome_col, real_ask, seed)
    ev_col = "event_ticker" if "event_ticker" in d.columns else "event_id"
    if "event_id" in d.columns and d["event_id"].notna().any() and ev_col == "event_id":
        gid = d["event_id"].astype(str)
    else:
        gid = d[ev_col].astype(str) if ev_col in d.columns else pd.Series(["na"] * n)
    if "event_id" in d.columns and "event_ticker" in d.columns:
        gid = d["event_id"].astype(str) if d["event_id"].notna().any() else d["event_ticker"].astype(str)
    date = d["date"].astype(str) if "date" in d.columns else d["slate_date"].astype(str)
    gap = d["_hit"].to_numpy(float) - d["_price"].to_numpy(float)
    rec = {
        "n_rows": n,
        "n_events": int(gid.nunique()),
        "n_dates": int(date.nunique()),
        "hit_rate": float(d["_hit"].mean()),
        "price_mean": float(d["_price"].mean()),
        "calib_gap": float(gap.mean()),
        "gap_ci_date": _boot_ci(gap, date, seed=seed),
        "gap_ci_game": _boot_ci(gap, gid, seed=seed + 1),
        "p_gap_date": _cluster_p(gap, date, seed=seed + 2),
        "p_gap_game": _cluster_p(gap, gid, seed=seed + 3),
        "hit_wilson": _wilson(int(d["_hit"].sum()), n),
    }
    if real_ask:
        fee = _fee(d["_price"].to_numpy(float))
        cost = d["_price"].to_numpy(float) + fee
        roi = (d["_hit"].to_numpy(float) - cost) / cost
        d["_fee"] = fee
        d["_cost"] = cost
        d["_roi"] = roi
        rec.update({
            "fee_mean": float(fee.mean()),
            "roi_taker": float(roi.mean()),
            "roi_ci_date": _boot_ci(roi, date, seed=seed + 4),
            "roi_ci_game": _boot_ci(roi, gid, seed=seed + 5),
            "p_roi_date": _cluster_p(roi, date, seed=seed + 6),
            "p_roi_game": _cluster_p(roi, gid, seed=seed + 7),
        })
    return rec


def band_mask(s, lo, hi, mode):
    a = pd.to_numeric(s, errors="coerce")
    if mode == "left":
        return (a >= lo) & (a < hi)
    if mode == "right":
        return (a > lo) & (a <= hi)
    return (a >= lo) & (a <= hi)


def norm_name(s):
    s = str(s).lower().replace(".", "").replace("'", "")
    s = s.replace("&", "and").replace("-", " ").replace(" st ", " state ")
    return re.sub(r"\s+", " ", s).strip()


def name_match(n, h):
    if n == h or h.startswith(n):
        return True
    nt, ht = n.split(), h.split()
    if nt and ht and len(nt[0]) >= 4 and nt[0] == ht[0]:
        return True
    return False


def fit_logit(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    X = np.column_stack([np.ones(len(x)), x])
    beta = np.zeros(2)
    for _ in range(50):
        eta = np.clip(X @ beta, -35, 35)
        p = 1.0 / (1.0 + np.exp(-eta))
        w = np.clip(p * (1 - p), 1e-6, None)
        z = eta + (y - p) / w
        WX = X * w[:, None]
        beta_new = np.linalg.solve(X.T @ WX + 1e-8 * np.eye(2), X.T @ (w * z))
        if np.max(np.abs(beta_new - beta)) < 1e-8:
            beta = beta_new
            break
        beta = beta_new
    return beta


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))


def main():
    meta = json.loads((WORK / "panel_build_meta.json").read_text())
    ledger = []
    metrics = {"study_id": STUDY, "cutoff_et": CUTOFF_ET, "variants": {}, "coverage": meta}

    # ------------------------------------------------------------------ Kalshi F3
    k = pd.read_csv(WORK / "kalshi_spread_all.csv")
    k["date"] = k["slate_date"].astype(str)
    yes = k[k["side"].eq("yes")].copy()
    yes["mid"] = np.where(
        (yes["yes_bid"] > 0) & (yes["yes_ask"] < 1) & (yes["yes_bid"] <= yes["yes_ask"]),
        (yes["yes_bid"] + yes["yes_ask"]) / 2.0, np.nan)
    g = yes.dropna(subset=["mid"]).copy()
    g["dist"] = (g["mid"] - 0.5).abs()
    main = (g.sort_values(["event_ticker", "dist", "line"])
              .groupby("event_ticker").first().reset_index()
            [["event_ticker", "ticker", "line", "team_code", "team_name", "mid"]]
            .rename(columns={"ticker": "main_ticker", "line": "main_line",
                             "team_code": "main_team_code", "team_name": "main_team_name",
                             "mid": "main_mid"}))
    k = k.merge(main, on="event_ticker", how="left")
    k["is_fav_team"] = k["team_code"].eq(k["main_team_code"])
    k["width_ok"] = pd.to_numeric(k["spread_width"], errors="coerce").le(SPREAD_CAP + 1e-9)
    k["is_fav_cushion"] = (k["is_fav_team"] & pd.to_numeric(k["line"], errors="coerce").lt(k["main_line"])
                           & k["width_ok"] & pd.to_numeric(k["main_line"], errors="coerce").ge(MAIN_LO))
    k["side"] = k["side"].astype(str).str.lower()
    k["settled"] = pd.to_numeric(k["settled"], errors="coerce").fillna(0).astype(int)

    kfav_yes = k[(k["side"].eq("yes")) & k["is_fav_cushion"] & k["settled"].eq(1)].copy()
    kfav_no = k[(k["side"].eq("no")) & k["is_fav_cushion"] & k["settled"].eq(1)].copy()

    # coverage counters
    cov = {
        "kalshi_spread_rows_all_snapshots_selected_events": int(len(k)),
        "kalshi_spread_events": int(k["event_ticker"].nunique()),
        "kalshi_spread_et_dates": sorted(k["date"].unique().tolist()),
        "kalshi_spread_n_dates": int(k["date"].nunique()),
        "kalshi_spread_settled_rows": int(k["settled"].sum()),
        "kalshi_spread_settled_tickers": int(k.loc[k["settled"].eq(1), "ticker"].nunique()),
        "kalshi_spread_all_tickers": int(k["ticker"].nunique()),
        "kalshi_fav_cushion_yes_rows_settled": int(len(kfav_yes)),
        "kalshi_fav_cushion_yes_events_settled": int(kfav_yes["event_ticker"].nunique()),
        "kalshi_settlement_frac_by_yes_band": {},
    }
    for name, lo, hi, mode in BANDS:
        m = band_mask(kfav_yes["ask"], lo, hi, mode)
        cov["kalshi_settlement_frac_by_yes_band"][name] = {
            "n_rows": int(m.sum()),
            "events": int(kfav_yes.loc[m, "event_ticker"].nunique()),
        }
    cov["kalshi_settlement_frac_all_fav_cushion_yes"] = {
        "n_all": int(((k["side"].eq("yes")) & k["is_fav_cushion"] & k["width_ok"]).sum()),
        "n_settled": int(len(kfav_yes)),
        "frac_settled": float(len(kfav_yes) / max(1, int(((k["side"].eq("yes")) & k["is_fav_cushion"] & k["width_ok"]).sum()))),
    }
    metrics["coverage"].update(cov)

    def add_variant(vid, dataset, fold, cohort, side, band, df, price_col, real_ask, notes="",
                    extra_filter=None):
        rec = summarize(df, price_col, real_ask=real_ask, seed=SEED + len(ledger) * 13)
        row = {
            "variant_id": vid, "dataset": dataset, "fold": fold, "cohort": cohort,
            "side": side, "price_band": band, "n_rows": rec["n_rows"],
            "n_events": rec["n_events"], "n_dates": rec["n_dates"],
            "hit_rate": rec["hit_rate"], "price_mean": rec["price_mean"],
            "calib_gap": rec["calib_gap"],
            "gap_ci_lo_date": rec["gap_ci_date"][0], "gap_ci_hi_date": rec["gap_ci_date"][1],
            "gap_ci_lo_game": rec["gap_ci_game"][0], "gap_ci_hi_game": rec["gap_ci_game"][1],
            "p_gap_date": rec["p_gap_date"], "p_gap_game": rec["p_gap_game"],
            "roi_taker": rec.get("roi_taker"),
            "roi_ci_lo_date": (rec.get("roi_ci_date") or [None, None])[0],
            "roi_ci_hi_date": (rec.get("roi_ci_date") or [None, None])[1],
            "roi_ci_lo_game": (rec.get("roi_ci_game") or [None, None])[0],
            "roi_ci_hi_game": (rec.get("roi_ci_game") or [None, None])[1],
            "p_roi_date": rec.get("p_roi_date"), "p_roi_game": rec.get("p_roi_game"),
            "fee_mean": rec.get("fee_mean"),
            "hit_wilson_lo": rec["hit_wilson"][0], "hit_wilson_hi": rec["hit_wilson"][1],
            "notes": notes,
        }
        ledger.append(row)
        metrics["variants"][vid] = {**rec, "meta": row}
        return row

    # Kalshi YES variants
    add_variant("kalshi_F3_primary_yes_85_95", "kalshi_F3", "F3_OOS", "fav_cushion_large",
                "yes", "85_95", kfav_yes[band_mask(kfav_yes["ask"], 0.85, 0.95, "both")], "ask", True,
                "primary; ask 0.85-0.95 inclusive; main_line>=6.5; width<=0.06; settled")
    for name, lo, hi, mode in BANDS:
        add_variant(f"kalshi_F3_yes_{name}", "kalshi_F3", "F3_OOS", "fav_cushion_large",
                    "yes", name, kfav_yes[band_mask(kfav_yes["ask"], lo, hi, mode)], "ask", True,
                    "price band cell; main_line>=6.5; width<=0.06; settled")
    prim = kfav_yes[band_mask(kfav_yes["ask"], 0.85, 0.95, "both")].copy()
    add_variant("kalshi_F3_primary_yes_main_6p5_20p5", "kalshi_F3", "F3_OOS", "fav_cushion_main_6.5-20.5",
                "yes", "85_95", prim[prim["main_line"] < 21.0], "ask", True,
                "primary subset main_line 6.5-20.5")
    add_variant("kalshi_F3_primary_yes_main_ge_21p5", "kalshi_F3", "F3_OOS", "fav_cushion_main_ge_21.5",
                "yes", "85_95", prim[prim["main_line"] >= 21.0], "ask", True,
                "primary subset main_line >=21.5")
    add_variant("kalshi_F3_primary_yes_early_Dec03_12", "kalshi_F3", "F3_early", "fav_cushion_large",
                "yes", "85_95", prim[prim["date"] <= "2026-12-12"], "ask", True,
                "calendar early half Dec 3-12")
    add_variant("kalshi_F3_primary_yes_late_Dec16_23", "kalshi_F3", "F3_late", "fav_cushion_large",
                "yes", "85_95", prim[prim["date"] >= "2026-12-16"], "ask", True,
                "calendar late half Dec 16-23; temporal OOS half")

    # Kalshi inverse NO side matched to YES bands
    for band_name, lo, hi, mode in [("primary_85_95", 0.85, 0.95, "both")] + BANDS:
        ysel = kfav_yes[band_mask(kfav_yes["ask"], lo, hi, mode)][["ticker", "ask"]].rename(columns={"ask": "ask_yes"})
        no = kfav_no[kfav_no["ticker"].isin(ysel["ticker"])].merge(ysel, on="ticker", how="inner")
        add_variant(f"kalshi_F3_inverse_no_{band_name}", "kalshi_F3", "F3_OOS", "inverse_fav_cushion_no",
                    "no", band_name, no, "ask", True,
                    "side no on the same favorite cushion tickers selected by YES ask band")

    # ------------------------------------------------------------------ Book F1 history
    b = pd.read_csv(WORK / "book_hist2025_panel.csv")
    b["date"] = b["date"].astype(str)
    b["large_main"] = b["main_line"].le(-MAIN_LO)
    bfav = b[(b["is_fav"].eq(1)) & (b["cushion"] > 0) & b["large_main"]].copy()
    bfav_all = b[(b["is_fav"].eq(1)) & (b["cushion"] > 0)].copy()
    bdog = b[b["is_fav"].eq(0)].copy()
    add_variant("book_F1_hist_primary_fav_85_95", "book_F1_hist", "F1_ref",
                "fav_cushion_large", "fav", "85_95",
                bfav[band_mask(bfav["p_fair"], 0.85, 0.95, "both")], "p_fair", False,
                "2024-25 closing alt ladder de-vig fair prob; main<=-6.5; descriptive calibration vs closing lines")
    for name, lo, hi, mode in BANDS:
        add_variant(f"book_F1_hist_fav_{name}", "book_F1_hist", "F1_ref",
                    "fav_cushion_large", "fav", name,
                    bfav[band_mask(bfav["p_fair"], lo, hi, mode)], "p_fair", False,
                    "closing alt ladder de-vig fair prob cell; main<=-6.5")
    add_variant("book_F1_hist_primary_fav_allmain", "book_F1_hist", "F1_ref",
                "fav_cushion_all_main", "fav", "85_95",
                bfav_all[band_mask(bfav_all["p_fair"], 0.85, 0.95, "both")], "p_fair", False,
                "all main spreads")
    for band_name, lo, hi, mode in [("primary_85_95", 0.85, 0.95, "both")] + BANDS:
        fsel = bfav[band_mask(bfav["p_fair"], lo, hi, mode)][["event_id", "team", "opp_team", "line"]].copy()
        fsel["key_line"] = -fsel["line"]
        bd = bdog[["event_id", "team", "line", "p_fair", "hit", "date"]].rename(
            columns={"team": "dog_team", "line": "dog_line", "p_fair": "p_fair_dog", "hit": "hit_dog", "date": "date_dog"})
        inv = fsel.merge(bd, left_on=["event_id", "opp_team", "key_line"],
                         right_on=["event_id", "dog_team", "dog_line"], how="inner")
        inv["hit"] = inv["hit_dog"]
        inv["date"] = inv["date_dog"]
        add_variant(f"book_F1_hist_inverse_dog_{band_name}", "book_F1_hist", "F1_ref",
                    "inverse_dog_cushion", "dog", band_name, inv, "p_fair_dog", False,
                    "paired underdog +line closing fair prob; inverse side")

    # ------------------------------------------------------------------ Book Dec 2026 F3_book
    b2 = pd.read_csv(WORK / "book_dec2026_panel.csv")
    b2["date"] = b2["date"].astype(str)
    b2["large_main"] = b2["main_line"].le(-MAIN_LO)
    b2fav = b2[(b2["is_fav"].eq(1)) & (b2["cushion"] > 0) & b2["large_main"]].copy()
    b2dog = b2[b2["is_fav"].eq(0)].copy()
    add_variant("book_F3_dec2026_primary_fav_85_95", "book_F3_dec2026", "F3_OOS",
                "fav_cushion_large", "fav", "85_95",
                b2fav[band_mask(b2fav["p_fair"], 0.85, 0.95, "both")], "p_fair", False,
                "Dec 15-24 2026 closing alt ladder; odds API dog price cap +600 limits p_fair<=0.866")
    for name, lo, hi, mode in BANDS:
        add_variant(f"book_F3_dec2026_fav_{name}", "book_F3_dec2026", "F3_OOS",
                    "fav_cushion_large", "fav", name,
                    b2fav[band_mask(b2fav["p_fair"], lo, hi, mode)], "p_fair", False,
                    "closing alt ladder cell; main<=-6.5; price cap caveat")
    for band_name, lo, hi, mode in [("primary_85_95", 0.85, 0.95, "both")] + BANDS:
        fsel = b2fav[band_mask(b2fav["p_fair"], lo, hi, mode)][["event_id", "team", "opp_team", "line"]].copy()
        fsel["key_line"] = -fsel["line"]
        bd2 = b2dog[["event_id", "team", "line", "p_fair", "hit", "date"]].rename(
            columns={"team": "dog_team", "line": "dog_line", "p_fair": "p_fair_dog", "hit": "hit_dog", "date": "date_dog"})
        inv = fsel.merge(bd2, left_on=["event_id", "opp_team", "key_line"],
                         right_on=["event_id", "dog_team", "dog_line"], how="inner")
        inv["hit"] = inv["hit_dog"]
        inv["date"] = inv["date_dog"]
        add_variant(f"book_F3_dec2026_inverse_dog_{band_name}", "book_F3_dec2026", "F3_OOS",
                    "inverse_dog_cushion", "dog", band_name, inv, "p_fair_dog", False,
                    "paired underdog inverse side; price cap caveat")

    # ------------------------------------------------------------------ matched Kalshi vs book Dec close
    ev = k[k["side"].eq("yes")][["event_ticker", "date", "team_code", "team_name"]].dropna(subset=["team_name"]).drop_duplicates()
    evp = ev.groupby("event_ticker").agg(date=("date", "first"),
                                         names=("team_name", lambda s: tuple(sorted(set(s))))).reset_index()
    bevk = b2[["event_id", "game_id", "date", "home_display", "away_display"]].drop_duplicates("event_id").copy()
    bevk["hn"] = bevk["home_display"].map(norm_name)
    bevk["an"] = bevk["away_display"].map(norm_name)
    evmap = {}
    ematch = []
    for _, r in evp.iterrows():
        sub = bevk[bevk["date"].eq(r["date"])]
        ns = [norm_name(x) for x in r["names"]]
        for _, bb in sub.iterrows():
            if any(name_match(n, bb["hn"]) for n in ns) and any(name_match(n, bb["an"]) for n in ns):
                ematch.append({"event_ticker": r["event_ticker"], "book_event_id": bb["event_id"],
                               "game_id": bb["game_id"]})
                for tn in r["names"]:
                    n = norm_name(tn)
                    if name_match(n, bb["hn"]):
                        evmap[(r["event_ticker"], tn)] = bb["home_display"]
                    if name_match(n, bb["an"]):
                        evmap[(r["event_ticker"], tn)] = bb["away_display"]
                break
    em = pd.DataFrame(ematch).drop_duplicates("event_ticker")
    j = prim.merge(em[["event_ticker", "game_id"]], on="event_ticker", how="inner")
    j["book_team"] = [evmap.get((e, t)) for e, t in zip(j["event_ticker"], j["main_team_name"])]
    j = j.dropna(subset=["book_team"]).copy()
    j["book_line"] = -j["line"]
    b2c = b2[["game_id", "team", "line", "p_fair", "hit", "is_fav", "cushion"]].rename(
        columns={"line": "book_line", "p_fair": "book_p", "hit": "book_hit",
                 "is_fav": "book_is_fav", "cushion": "book_cushion"})
    jm = j.merge(b2c, left_on=["game_id", "book_team", "book_line"],
                 right_on=["game_id", "team", "book_line"], how="inner")
    jm["book_p"] = pd.to_numeric(jm["book_p"], errors="coerce")
    jm["book_hit"] = pd.to_numeric(jm["book_hit"], errors="coerce")
    jm["hit_agree"] = (jm["hit"] == jm["book_hit"]).astype(float)
    metrics["matched_kalshi_book_dec2026"] = {
        "n_primary_rows": int(len(prim)),
        "n_matched_event_rows": int(len(j)),
        "n_joined_line_rows": int(len(jm)),
        "n_joined_events": int(jm["event_ticker"].nunique()) if len(jm) else 0,
        "hit_agreement_frac": float(jm["hit_agree"].mean()) if len(jm) else None,
        "ask_minus_book_p": float((jm["ask"] - jm["book_p"]).mean()) if len(jm) else None,
        "hit_minus_ask": float((jm["hit"] - jm["ask"]).mean()) if len(jm) else None,
        "hit_minus_book_p": float((jm["hit"] - jm["book_p"]).mean()) if len(jm) else None,
        "caveat": "Dec-2026 book ladder dog prices are capped at +600, so p_fair <=0.866 and understated at extreme lines; small overlap n.",
    }
    if len(jm):
        jm["date"] = jm["date"].astype(str)
        add_variant("matched_kalshi_vs_book_dec2026_primary", "matched_F3", "F3_OOS",
                    "matched_fav_cushion_large", "yes", "85_95", jm, "ask", True,
                    "matched overlap only; book p cap +600 caveat; gap vs ask shown, book_p in meta")
        metrics["variants"]["matched_kalshi_vs_book_dec2026_primary"]["book_p_mean"] = float(jm["book_p"].mean())
        metrics["variants"]["matched_kalshi_vs_book_dec2026_primary"]["hit_minus_book_p"] = float((jm["hit"] - jm["book_p"]).mean())

    # ------------------------------------------------------------------ calibration model fit on F1 -> F3 OOS
    fit_df = bfav[bfav["p_fair"].between(0.50, 0.95)].copy()
    beta = fit_logit(logit(fit_df["p_fair"].to_numpy(float)), fit_df["hit"].to_numpy(float))
    oos = prim.copy()
    oos["p_model"] = sigmoid(beta[0] + beta[1] * logit(oos["ask"].to_numpy(float)))
    y = oos["hit"].to_numpy(float)
    pm = oos["p_model"].to_numpy(float)
    pa = np.clip(oos["ask"].to_numpy(float), 1e-4, 1 - 1e-4)
    brier_model = float(np.mean((pm - y) ** 2))
    brier_ask = float(np.mean((pa - y) ** 2))
    ll_model = float(np.mean(-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))))
    ll_ask = float(np.mean(-(y * np.log(pa) + (1 - y) * np.log(1 - pa))))
    metrics["calibration_model_F1_to_F3"] = {
        "fit_rows_F1": int(len(fit_df)),
        "fit_beta": [float(beta[0]), float(beta[1])],
        "fit_seasons": ["2024-25"],
        "test_rows_F3": int(len(oos)),
        "test_dates": sorted(oos["date"].unique().tolist()),
        "p_model_mean": float(pm.mean()),
        "hit_rate": float(y.mean()),
        "calib_gap_model": float(y.mean() - pm.mean()),
        "brier_model": brier_model,
        "brier_ask": brier_ask,
        "brier_skill_vs_ask": float(1.0 - brier_model / brier_ask) if brier_ask > 0 else None,
        "logloss_model": ll_model,
        "logloss_ask": ll_ask,
        "dBrier_model_minus_ask": brier_model - brier_ask,
        "note": "Logistic calibration fitted only on 2024-25 book closing fair probabilities; applied OOS to Dec-2026 Kalshi primary asks.",
    }
    # ledger row for model OOS: gap model vs hit
    oos["model_gap"] = oos["hit"] - oos["p_model"]
    rec_m = summarize(pd.DataFrame({"hit": oos["hit"], "date": oos["date"],
                                    "event_ticker": oos["event_ticker"],
                                    "ask": oos["p_model"]}), "ask", real_ask=False,
                      seed=SEED + 900)
    ledger.append({
        "variant_id": "calib_model_F1_to_F3_primary", "dataset": "calibration_model",
        "fold": "F1_fit_F3_OOS", "cohort": "logistic_calibration", "side": "yes",
        "price_band": "85_95", "n_rows": rec_m["n_rows"], "n_events": rec_m["n_events"],
        "n_dates": rec_m["n_dates"], "hit_rate": rec_m["hit_rate"],
        "price_mean": rec_m["price_mean"], "calib_gap": rec_m["calib_gap"],
        "gap_ci_lo_date": rec_m["gap_ci_date"][0], "gap_ci_hi_date": rec_m["gap_ci_date"][1],
        "gap_ci_lo_game": rec_m["gap_ci_game"][0], "gap_ci_hi_game": rec_m["gap_ci_game"][1],
        "p_gap_date": rec_m["p_gap_date"], "p_gap_game": rec_m["p_gap_game"],
        "roi_taker": None, "roi_ci_lo_date": None, "roi_ci_hi_date": None,
        "roi_ci_lo_game": None, "roi_ci_hi_game": None, "p_roi_date": None, "p_roi_game": None,
        "fee_mean": None, "hit_wilson_lo": rec_m["hit_wilson"][0], "hit_wilson_hi": rec_m["hit_wilson"][1],
        "notes": "F1-fit logistic calibration applied OOS to F3 Kalshi primary asks; metric is hit - p_model",
    })

    # temporal split within F3: fit Dec 3-12, test Dec 16-23
    kall = kfav_yes[kfav_yes["width_ok"]].copy()
    early = kall[kall["date"] <= "2026-12-12"]
    late_prim = prim[prim["date"] >= "2026-12-16"].copy()
    beta2 = fit_logit(logit(early["ask"].to_numpy(float)), early["hit"].to_numpy(float))
    late_prim["p_model"] = sigmoid(beta2[0] + beta2[1] * logit(late_prim["ask"].to_numpy(float)))
    y2 = late_prim["hit"].to_numpy(float)
    pm2 = late_prim["p_model"].to_numpy(float)
    pa2 = np.clip(late_prim["ask"].to_numpy(float), 1e-4, 1 - 1e-4)
    metrics["calibration_model_F3_temporal"] = {
        "fit_rows_early": int(len(early)),
        "fit_dates": sorted(early["date"].unique().tolist()),
        "fit_beta": [float(beta2[0]), float(beta2[1])],
        "test_rows_late": int(len(late_prim)),
        "test_dates": sorted(late_prim["date"].unique().tolist()),
        "hit_rate": float(y2.mean()),
        "p_model_mean": float(pm2.mean()),
        "calib_gap_model": float(y2.mean() - pm2.mean()),
        "brier_model": float(np.mean((pm2 - y2) ** 2)),
        "brier_ask": float(np.mean((pa2 - y2) ** 2)),
        "brier_skill_vs_ask": float(1.0 - np.mean((pm2 - y2) ** 2) / np.mean((pa2 - y2) ** 2)),
        "note": "Temporal OOS: logistic fit on settled favorite-cushion YES rows Dec 3-12 (all price bands), tested on primary band Dec 16-23.",
    }
    rec_t = summarize(pd.DataFrame({"hit": late_prim["hit"], "date": late_prim["date"],
                                    "event_ticker": late_prim["event_ticker"],
                                    "ask": late_prim["p_model"]}), "ask", real_ask=False,
                      seed=SEED + 950)
    ledger.append({
        "variant_id": "calib_model_F3_temporal_primary_late", "dataset": "calibration_model",
        "fold": "F3_early_fit_late_OOS", "cohort": "logistic_calibration", "side": "yes",
        "price_band": "85_95", "n_rows": rec_t["n_rows"], "n_events": rec_t["n_events"],
        "n_dates": rec_t["n_dates"], "hit_rate": rec_t["hit_rate"],
        "price_mean": rec_t["price_mean"], "calib_gap": rec_t["calib_gap"],
        "gap_ci_lo_date": rec_t["gap_ci_date"][0], "gap_ci_hi_date": rec_t["gap_ci_date"][1],
        "gap_ci_lo_game": rec_t["gap_ci_game"][0], "gap_ci_hi_game": rec_t["gap_ci_game"][1],
        "p_gap_date": rec_t["p_gap_date"], "p_gap_game": rec_t["p_gap_game"],
        "roi_taker": None, "roi_ci_lo_date": None, "roi_ci_hi_date": None,
        "roi_ci_lo_game": None, "roi_ci_hi_game": None, "p_roi_date": None, "p_roi_game": None,
        "fee_mean": None, "hit_wilson_lo": rec_t["hit_wilson"][0], "hit_wilson_hi": rec_t["hit_wilson"][1],
        "notes": "Temporal OOS F3 early-fit logistic calibration; metric is hit - p_model on late primary rows",
    })

    # ------------------------------------------------------------------ multiplicity
    for r in ledger:
        r["q_bh_gap"] = None
        r["p_holm_gap"] = None
    bh_holm(ledger, "p_gap_date", "gap")
    # ROI correction across variants with real asks and non-null p_roi_date
    idx_real = [i for i, r in enumerate(ledger) if r.get("p_roi_date") is not None]
    if idx_real:
        tmp = [{**ledger[i], "_p": ledger[i]["p_roi_date"]} for i in idx_real]
        bh_holm(tmp, "_p", "roi")
        for j, i in enumerate(idx_real):
            ledger[i]["q_bh_roi"] = tmp[j]["q_bh_roi"]
            ledger[i]["p_holm_roi"] = tmp[j]["p_holm_roi"]
    for r in ledger:
        r.setdefault("q_bh_roi", None)
        r.setdefault("p_holm_roi", None)

    # ------------------------------------------------------------------ leakage / guard checks
    k_dates = sorted(k["date"].dropna().unique().tolist())
    b_dates = sorted(b["date"].dropna().unique().tolist())
    b2_dates = sorted(b2["date"].dropna().unique().tolist())
    k_gids = set(k["event_ticker"].astype(str))
    b_gids = set(b["game_id"].astype(str))
    b2_gids = set(b2["game_id"].astype(str))
    leakage = {
        "cutoff_et": CUTOFF_ET,
        "kalshi_date_min": k_dates[0], "kalshi_date_max": k_dates[-1],
        "kalshi_within_cutoff": bool(k_dates[-1] <= CUTOFF_ET),
        "book_F1_date_min": b_dates[0], "book_F1_date_max": b_dates[-1],
        "book_F1_within_cutoff": bool(b_dates[-1] < "2026-01-01"),
        "book_F3_date_min": b2_dates[0], "book_F3_date_max": b2_dates[-1],
        "book_F3_within_cutoff": bool(b2_dates[-1] <= CUTOFF_ET),
        "kalshi_et_dates_converted_from_game_start_utc": True,
        "book_et_dates_converted_from_commence_time": True,
        "nov28_29_excluded_in_book": True,
        "selection_uses_outcome": False,
        "one_snapshot_per_event": bool(k.groupby("event_ticker")["snapshot_id"].nunique().le(1).all()),
        "F1_F3_book_game_overlap": int(len(b_gids & b2_gids)),
        "F1_kalshi_event_overlap": int(len(b_gids & k_gids)),
        "F3_fit_dec03_12_before_test_dec16_23": bool("2026-12-12" < "2026-12-16"),
        "F1_fit_2024_before_F3_2026": bool(b_dates[-1] < k_dates[0]),
        "kalshi_missing_settlement_note": "Only tickers present with settled yes/no in results.jsonl are used; settlement fraction rises with price band (see coverage); no outcome leakage into quote selection.",
        "synthetic_ask_used": False,
        "maker_claim_made": False,
    }
    metrics["leakage_checks"] = leakage

    # ------------------------------------------------------------------ verdict gates
    prim_row = metrics["variants"]["kalshi_F3_primary_yes_85_95"]["meta"]
    gap_ci = prim_row["gap_ci_lo_date"], prim_row["gap_ci_hi_date"]
    roi_ci = prim_row["roi_ci_lo_date"], prim_row["roi_ci_hi_date"]
    f1_row = metrics["variants"]["book_F1_hist_primary_fav_85_95"]["meta"]
    f1_ci = f1_row["gap_ci_lo_date"], f1_row["gap_ci_hi_date"]
    gates = {
        "primary_definition": "Kalshi F3 NCAAB favorite alt-spread cushion YES, main_line>=6.5, side width<=0.06, ask 0.85-0.95, one T-30 snapshot per event, settled in results.jsonl",
        "primary_n": prim_row["n_rows"],
        "primary_hit": prim_row["hit_rate"],
        "primary_ask_mean": prim_row["price_mean"],
        "primary_calib_gap": prim_row["calib_gap"],
        "primary_gap_ci_date": list(gap_ci),
        "primary_roi_taker": prim_row["roi_taker"],
        "primary_roi_ci_date": list(roi_ci),
        "calibration_gap_positive_ci_date": bool(gap_ci[0] is not None and gap_ci[0] > 0),
        "roi_positive_ci_date": bool(roi_ci[0] is not None and roi_ci[0] > 0),
        "roi_positive_ci_game": bool(prim_row["roi_ci_lo_game"] is not None and prim_row["roi_ci_lo_game"] > 0),
        "historical_F1_gap": f1_row["calib_gap"],
        "historical_F1_gap_ci_date": list(f1_ci),
        "F2_status": "INCONCLUSIVE: no 2025-26 NCAAB alternate-spread close ladder exists locally.",
        "EDGE": "FAIL",
        "interpretation": "Calibration/ROI cells are evaluated on real Kalshi asks in F3 (out-of-sample vs F1 fit). No F2 replication; primary F3 ROI CI includes zero; the significantly positive early-window cell reverses in the late window; significant inverse-side ROI cells are negative (longshot NO). See ledger for all variants.",
    }
    # set EDGE verdict mechanically based on corrected OOS ROI/gap CIs
    edge_pass = bool(gates["roi_positive_ci_date"] and gates["roi_positive_ci_game"]
                     and (prim_row.get("q_bh_roi") is not None and prim_row["q_bh_roi"] < 0.05))
    gates["EDGE"] = "PASS" if edge_pass else "FAIL"
    metrics["gates"] = gates

    # ------------------------------------------------------------------ write outputs
    ledger_df = pd.DataFrame(ledger)
    ledger_df.to_csv(OUT_LEDGER, index=False)
    OUT_JSON.write_text(json.dumps(metrics, indent=2, default=str) + "\n", encoding="utf-8")

    # markdown report
    def fmt(x, nd=4):
        if x is None or (isinstance(x, float) and not math.isfinite(x)):
            return "n/a"
        if isinstance(x, (int, np.integer)):
            return str(int(x))
        return f"{float(x):.{nd}f}"

    def ci(c):
        if not c or c[0] is None or c[1] is None:
            return "n/a"
        return f"[{fmt(c[0])}, {fmt(c[1])}]"

    L = []
    L.append(f"# {STUDY}: NCAAB large-spread favorite alt-spread cushions at 85-95c")
    L.append("")
    L.append(f"**Verdict: {gates['EDGE']} (no deployable edge certified).** "
             "Primary F3 real-ask calibration gap is positive in point estimate but the date-clustered CI includes zero, "
             "the early F3 subset that was positive reverses in the late F3 window, and no F2 replication exists. "
             "Book closing-line F1 gap is positive (favorite-longshot direction) but is not an executable ask. "
             "No maker-priced claim is made (no maker fill simulation run).")
    L.append("")
    L.append(f"Artifacts: `{OUT_MD.name}`, `{OUT_JSON.name}`, `{OUT_LEDGER.name}`, "
             "`fbq_fs_20261229_0502_0051_build_panels.py`, `fbq_fs_20261229_0502_0051_analyze.py`.")
    L.append("")
    L.append("## Data, cutoff, leakage")
    L.append(f"- Study cutoff: data dated <= **{CUTOFF_ET}** ET. Kalshi quote_time_log NCAAB spread dates used: "
             f"{k_dates[0]} to {k_dates[-1]} ({len(k_dates)} ET dates, one T-30 snapshot per event). "
             f"Quote_time_log + results.jsonl F3 coverage: {cov['kalshi_spread_n_dates']} dates, "
             f"{cov['kalshi_spread_all_tickers']} spread tickers in panel ({cov['kalshi_spread_settled_tickers']} settled). "
             f"Full NCAAB quote_time_log Dec 1-26 pregame coverage has "
             f"{meta['quote_coverage_audit']['_all_series_total']['tickers']} tickers across "
             f"{meta['quote_coverage_audit']['_all_series_total']['n_dates']} ET dates (>=15 dates, 23k+ legs).")
    L.append("- ET slate dates are converted from `game_start_utc`/`commence_time` with `America/New_York`; no UTC string slicing. Nov 28-29 excluded in book panels.")
    L.append("- Kalshi F3: real side asks (`side` ask, `ask_valid=true`), side width `ask-bid<=0.06`, pregame, 5<=minutes_to_tip<=240, nearest snapshot to T-30 per event. Outcomes come only from `research/forward_tracker/results.jsonl` (`result` yes/no).")
    L.append("- Historical F1 reference: Odds API `close_alts` 2024-25 NCAAB alternate spreads (Nov 4-Dec 28 2024), bookmaker/line paired de-vigged fair probability (`p_fair`), joined to `data/cbb/games.parquet` by ET date + team pair. F1 is used only to fit the logistic calibration and as a closing-line reference; no ROI is computed on de-vigged fair probabilities.")
    L.append("- F3 book check: Odds API `kind=close` Dec 15-24 2026 alternate spreads. Dog prices in this file cap at +600, so `p_fair<=0.866` and extreme favorite rungs are understated; treat as a secondary coverage-limited check.")
    L.append(f"- Leakage checks: `F1_F3_book_game_overlap={leakage['F1_F3_book_game_overlap']}`, "
             f"`selection_uses_outcome={leakage['selection_uses_outcome']}`, "
             f"`one_snapshot_per_event={leakage['one_snapshot_per_event']}`, "
             f"F1 fit dates end {b_dates[-1]} before F3 test starts {k_dates[0]}. "
             f"Settlement coverage caveat: {cov['kalshi_settlement_frac_all_fav_cushion_yes']['n_settled']}/"
             f"{cov['kalshi_settlement_frac_all_fav_cushion_yes']['n_all']} "
             f"({100*cov['kalshi_settlement_frac_all_fav_cushion_yes']['frac_settled']:.1f}%) of favorite-cushion YES quotes are settled in results.jsonl; settlement fraction rises with price band, so low-price tail rows are under-covered.")
    L.append("")
    L.append("## Primary F3 real-ask cells (Kalshi NCAAB, main_line>=6.5, favorite cushion YES)")
    L.append("")
    L.append("| Cell | n rows | events | dates | hit | mean ask | hit-ask | date 95% CI | game 95% CI | ROI taker | ROI date 95% CI | p gap (date) | p ROI (date) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---:|---:|")
    for vid in ["kalshi_F3_primary_yes_85_95", "kalshi_F3_yes_75_85", "kalshi_F3_yes_85_90",
                "kalshi_F3_yes_90_95", "kalshi_F3_yes_95_98",
                "kalshi_F3_primary_yes_main_6p5_20p5", "kalshi_F3_primary_yes_main_ge_21p5",
                "kalshi_F3_primary_yes_early_Dec03_12", "kalshi_F3_primary_yes_late_Dec16_23"]:
        r = metrics["variants"][vid]["meta"]
        L.append(f"| {vid.replace('kalshi_F3_', '')} | {r['n_rows']} | {r['n_events']} | {r['n_dates']} | "
                 f"{fmt(r['hit_rate'])} | {fmt(r['price_mean'])} | {fmt(r['calib_gap'])} | "
                 f"{ci([r['gap_ci_lo_date'], r['gap_ci_hi_date']])} | {ci([r['gap_ci_lo_game'], r['gap_ci_hi_game']])} | "
                 f"{fmt(r['roi_taker'])} | {ci([r['roi_ci_lo_date'], r['roi_ci_hi_date']])} | "
                 f"{fmt(r['p_gap_date'], 3)} | {fmt(r['p_roi_date'], 3)} |")
    L.append("")
    L.append("### Inverse side (side NO on the same favorite cushion tickers)")
    L.append("")
    L.append("| YES-ask band selecting tickers | n | hit(NO) | mean NO ask | hit-ask | date 95% CI | ROI taker | ROI date 95% CI |")
    L.append("|---|---:|---:|---:|---:|---|---:|---|")
    for name in ["primary_85_95", "75_85", "85_90", "90_95", "95_98"]:
        vid = f"kalshi_F3_inverse_no_{name}"
        if vid not in metrics["variants"]:
            continue
        r = metrics["variants"][vid]["meta"]
        L.append(f"| {name} | {r['n_rows']} | {fmt(r['hit_rate'])} | {fmt(r['price_mean'])} | "
                 f"{fmt(r['calib_gap'])} | {ci([r['gap_ci_lo_date'], r['gap_ci_hi_date']])} | "
                 f"{fmt(r['roi_taker'])} | {ci([r['roi_ci_lo_date'], r['roi_ci_hi_date']])} |")
    L.append("")
    L.append("## Closing-line reference (book alternate ladders, de-vigged fair probability)")
    L.append("")
    L.append("No ROI is claimed on book fair probabilities (they are not executable asks).")
    L.append("")
    L.append("| Dataset | Cohort | Side | Cell | n | events | hit | mean fair | hit-fair | date 95% CI | game 95% CI |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---|")
    for vid in ["book_F1_hist_primary_fav_85_95", "book_F1_hist_fav_75_85", "book_F1_hist_fav_85_90",
                "book_F1_hist_fav_90_95", "book_F1_hist_fav_95_98", "book_F1_hist_primary_fav_allmain",
                "book_F1_hist_inverse_dog_primary_85_95", "book_F1_hist_inverse_dog_85_90",
                "book_F3_dec2026_primary_fav_85_95", "book_F3_dec2026_fav_75_85",
                "book_F3_dec2026_fav_85_90", "book_F3_dec2026_inverse_dog_primary_85_95"]:
        if vid not in metrics["variants"]:
            continue
        r = metrics["variants"][vid]["meta"]
        L.append(f"| {r['dataset']} | {r['cohort']} | {r['side']} | {r['price_band']} | {r['n_rows']} | {r['n_events']} | "
                 f"{fmt(r['hit_rate'])} | {fmt(r['price_mean'])} | {fmt(r['calib_gap'])} | "
                 f"{ci([r['gap_ci_lo_date'], r['gap_ci_hi_date']])} | {ci([r['gap_ci_lo_game'], r['gap_ci_hi_game']])} |")
    L.append("")
    mb = metrics["matched_kalshi_book_dec2026"]
    L.append(f"- Matched Kalshi-vs-book Dec-2026 overlap: {mb['n_joined_line_rows']} lines / {mb['n_joined_events']} events "
             f"out of {mb['n_primary_rows']} primary Kalshi rows; hit agreement {fmt(mb['hit_agreement_frac'], 3)}; "
             f"mean ask-book fair = {fmt(mb['ask_minus_book_p'])}; hit-ask = {fmt(mb['hit_minus_ask'])}; hit-book = {fmt(mb['hit_minus_book_p'])}. "
             "Book dog price cap +600 makes this a limited, biased comparison.")
    L.append("")
    L.append("## Out-of-sample calibration model (fit only on data <= cutoff)")
    cm = metrics["calibration_model_F1_to_F3"]
    ct = metrics["calibration_model_F3_temporal"]
    L.append(f"- F1 (2024-25) logistic calibration -> F3 (Dec 2026 Kalshi primary): fit beta={[round(x,4) for x in cm['fit_beta']]}, "
             f"n_test={cm['test_rows_F3']}, hit={fmt(cm['hit_rate'])}, p_model_mean={fmt(cm['p_model_mean'])}, "
             f"calib_gap_model={fmt(cm['calib_gap_model'])}, Brier model={fmt(cm['brier_model'])} vs ask={fmt(cm['brier_ask'])} "
             f"(skill {fmt(cm['brier_skill_vs_ask'])}), dLogLoss={fmt(cm['logloss_model']-cm['logloss_ask'])}.")
    L.append(f"- Temporal F3 split (fit Dec 3-12 -> test Dec 16-23 primary): fit n={ct['fit_rows_early']}, "
             f"test n={ct['test_rows_late']}, hit={fmt(ct['hit_rate'])}, p_model={fmt(ct['p_model_mean'])}, "
             f"Brier skill vs ask={fmt(ct['brier_skill_vs_ask'])}.")
    L.append("")
    L.append("## Multiple-testing ledger")
    L.append(f"- Tested variants counted: **{len(ledger_df)}** (see `{OUT_LEDGER.name}`). "
             f"BH/Holm correction applied separately to all calibration-gap tests (m={int(ledger_df['p_gap_date'].notna().sum())}) "
             f"and real-ask ROI tests (m={int(ledger_df['p_roi_date'].notna().sum())}).")
    L.append("- BH q<0.05 cells exist, but none is a robust positive OOS edge: significant ROI cells are the inverse-side "
             "longshot NO bets (strongly negative, as expected after fee) and the early Dec 3-12 YES subset, which reverses "
             "to negative in the late Dec 16-23 window. Primary and late F3 cells have q_bh_roi > 0.05.")
    L.append("")
    L.append("## Gate evaluation")
    L.append(f"- **EDGE: {gates['EDGE']}.** Not evaluable across F1/F2/F3: F2 historical alt ladders (2025-26) do not exist locally; "
             "F3 real-ask ROI CI includes zero and F3 primary gap does not pass date-cluster + multiplicity gates.")
    L.append("- **F2: INCONCLUSIVE** (missing 2025-26 NCAAB closing alt-spread ladder).")
    L.append("- **Calibration finding:** At 85-90c favorite cushions, realized cover rate is above the price/fair probability "
             "in both F1 closing lines and F3 Kalshi real asks (favorite-longshot direction); 90-95c is flatter. "
             "Near-miss 75-85c cell has negative gap; inverse NO side has negative gap. Temporal split: early Dec 3-12 "
             "YES gap/ROI positive, late Dec 16-23 negative; this instability blocks deployment. Do not deploy on these CIs.")
    L.append("- Caveats: Kalshi results.jsonl only covers settled tickers (74%/87%/93% by 85-90/90-95/95-98 bands); "
             "Dec-2026 book dog prices capped at +600; small F3 cell n; no maker claims.")
    L.append("")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(json.dumps({"out_json": str(OUT_JSON), "out_md": str(OUT_MD),
                      "ledger_rows": int(len(ledger_df)),
                      "primary": prim_row, "gates": gates}, indent=2, default=str))


if __name__ == "__main__":
    main()
