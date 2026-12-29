#!/usr/bin/env python3
"""FBQ-203: locks restricted to the observed Dec-2026 Kalshi universe.

Research-only.  Inputs are existing derived files and are never modified.  The
historical NBA panel is the only supplied panel with alternate-rung outcomes;
the report records that schema limitation instead of imputing NHL/NFL rungs.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

HERE = Path("/workspace/master-betting/research/freebuff_runs")
NBA_PATH = HERE / "fs_nba_base.parquet"
FWD_PATH = HERE / "fs_parlay_forward_legs.parquet"
OUT_JSON = HERE / "fbq203_kalshi_tradable_lock_universe.json"
OUT_MD = HERE / "fbq203_kalshi_tradable_lock_universe.md"
SEED = 203203
B = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}


def ceil_fee(p, rate):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.ceil(rate * p * (1 - p) * 100 - 1e-12) / 100


def wilson(k, n):
    if not n:
        return None
    z = 1.959963984540054
    p = k / n
    den = 1 + z * z / n
    return (p + z * z / (2 * n) - z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / den


def p_low_va(train, test):
    """Inductive VA followed by a conservative 95% calibration residual bound."""
    train = train.sort_values("date")
    ncal = max(25, int(len(train) * 0.20))
    if len(train) - ncal < 10:
        return np.full(len(test), np.nan)
    fit, cal = train.iloc[:-ncal], train.iloc[-ncal:]
    if fit.hit.nunique() < 2:
        return np.full(len(test), np.nan)
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(fit.p_model, fit.hit)
    qcal = np.clip(iso.predict(cal.p_model), 1e-6, 1 - 1e-6)
    # One-sided empirical 95% lower bound; no test outcomes enter calibration.
    margin = float(np.quantile(np.abs(cal.hit.to_numpy() - qcal), 0.95, method="higher"))
    return np.clip(iso.predict(test.p_model) - margin, 1e-6, 1 - 1e-6)


def bootstrap_ci(df, value_col="roi", group_col="date", seed=SEED):
    groups = [g for _, g in df.groupby(group_col, sort=False)]
    if len(groups) < 2:
        return [None, None], None
    rng = np.random.default_rng(seed)
    vals = np.empty(B)
    for i in range(B):
        sample = [groups[j] for j in rng.integers(0, len(groups), len(groups))]
        vals[i] = pd.concat(sample)[value_col].mean()
    point = float(df[value_col].mean())
    # One-sided positive-edge bootstrap p-value, retained alongside the CI.
    p = float((np.sum(vals <= 0) + 1) / (B + 1))
    return [float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))], p


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    bh = np.empty(m)
    running = 1.0
    for rank, ix in reversed(list(enumerate(order, 1))):
        running = min(running, p[ix] * m / rank)
        bh[ix] = running
    holm = np.empty(m)
    running = 0.0
    for rank, ix in enumerate(order):
        running = max(running, (m - rank) * p[ix])
        holm[ix] = min(1.0, running)
    return bh, holm


def normalize_stat(market):
    return {"points": "pts", "rebounds": "reb", "assists": "ast", "three_pointers": "tpm", "threes": "tpm"}.get(str(market).lower())


def build_forward_mask(fwd):
    x = fwd.copy()
    x["date"] = x.date.astype(str).str[:10]
    x = x[(x.price_source == "kalshi_ask") & (x.date >= "2026-12-01") & (x.date <= "2026-12-21") & ~x.date.isin(BAD_DATES)].copy()
    x["stat"] = x.market.map(normalize_stat)
    x["side"] = x.side.astype(str).str.upper()
    x["line_bucket"] = pd.to_numeric(x.alt_dist, errors="coerce").round(2)
    x = x.dropna(subset=["sport", "stat", "side", "line_bucket", "ask", "hit"])
    x["sport"] = x.sport.astype(str).str.upper()
    mask = x[["sport", "stat", "side", "line_bucket"]].drop_duplicates().sort_values(list(["sport", "stat", "side", "line_bucket"]))
    return x, mask


def build_nba_panel():
    d = pd.read_parquet(NBA_PATH)
    parts = []
    for side in ("YES", "NO"):
        for k in range(1, 9):
            pref = "yes" if side == "YES" else "no"
            cols = [f"alt_line_{pref}_{k}", f"prior_hit_{pref}_{k}", f"hit_{pref}_{k}", f"p_implied_{pref}_{k}"]
            if not all(c in d.columns for c in cols):
                continue
            z = pd.DataFrame({"sport": "NBA", "season": d.season.astype(str), "date": d.date_et.astype(str).str[:10], "gid": d.gid.astype(str), "stat": d.stat.astype(str), "side": side, "rung": k, "line": d[cols[0]], "p_model": d[cols[1]], "hit": d[cols[2]], "p_market": d[cols[3]]})
            z["line_bucket"] = (z.line - d.line).abs().round(2)
            parts.append(z)
    x = pd.concat(parts, ignore_index=True)
    x = x.dropna(subset=["season", "date", "gid", "stat", "line_bucket", "p_model", "hit", "p_market"])
    x = x[(x.p_model > 0) & (x.p_model < 1) & (x.p_market > 0) & (x.p_market < 1) & x.hit.isin([0, 1])]
    x["hit"] = x.hit.astype(int)
    return x


def score(df, price_col, fee_rate, label):
    df = df.copy()
    price = np.clip(df[price_col].to_numpy(float), 1e-6, 1 - 1e-6)
    df["fee"] = ceil_fee(price, fee_rate)
    df["roi"] = df.hit.to_numpy(float) / price - 1.0 - df.fee
    dc, dp = bootstrap_ci(df, "roi", "date", SEED + len(df))
    gc, gp = bootstrap_ci(df, "roi", "gid", SEED + 2 * len(df))
    return {"variant": label, "n": int(len(df)), "hits": int(df.hit.sum()), "hit_rate": float(df.hit.mean()), "roi": float(df.roi.mean()), "date_ci95": dc, "game_ci95": gc, "date_p": dp, "game_p": gp, "p_value": max(dp if dp is not None else 1.0, gp if gp is not None else 1.0)}


def main():
    fwd, mask = build_forward_mask(pd.read_parquet(FWD_PATH))
    hist = build_nba_panel()
    mask_keys = set(map(tuple, mask.to_numpy()))
    hist = hist[hist[["sport", "stat", "side", "line_bucket"]].apply(tuple, axis=1).isin(mask_keys)].copy()
    cells = []
    test_rows = []
    for fold, train_seasons, test_season in [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]:
        for key, allcell in hist.groupby(["sport", "stat", "side", "line_bucket"], sort=True):
            train = allcell[allcell.season.isin(train_seasons)].sort_values("date")
            test = allcell[allcell.season == test_season].sort_values("date").copy()
            if len(train) < 50 or len(test) < 20:
                continue
            test["p_low"] = p_low_va(train, test)
            test = test.dropna(subset=["p_low"])
            if not len(test):
                continue
            for variant, price, rate in [("taker_proxy", "p_market", 0.07), ("maker_proxy", "maker_price", 0.0175)]:
                test["maker_price"] = np.maximum(0.01, test.p_market - 0.01)
                breakeven = test[price] * (1 + ceil_fee(test[price], rate))
                accepted = test.p_low > breakeven
                if accepted.any():
                    result = score(test.loc[accepted], price, rate, variant)
                else:
                    result = {"variant": variant, "n": 0, "hits": 0, "hit_rate": None, "roi": None, "date_ci95": [None, None], "game_ci95": [None, None], "date_p": None, "game_p": None, "p_value": 1.0}
                result.update({"fold": fold, "test_season": test_season, "sport": key[0], "stat": key[1], "side": key[2], "line_bucket": float(key[3]), "train_n": int(len(train)), "test_n": int(len(test)), "accepted_rate": float(accepted.mean()), "p_low_mean": float(test.p_low.mean())})
                cells.append(result)
            test["fold"] = fold
            test["cell"] = "|".join(map(str, key))
            test_rows.append(test)
    # Multiplicity is across every tested cell x fold x execution variant.
    valid = [r for r in cells if r["n"] > 0]
    if valid:
        bh, holm = bh_holm([r["p_value"] for r in valid])
        for r, q, h in zip(valid, bh, holm):
            r["bh_q"] = float(q); r["holm_p"] = float(h)
    for r in cells:
        r.setdefault("bh_q", None); r.setdefault("holm_p", None)
    forward = fwd[fwd[["sport", "stat", "side", "line_bucket"]].apply(tuple, axis=1).isin(mask_keys)].copy()
    # Zero-refit forward check: calibrate from all historical rows only, then
    # apply the frozen rule to real asks. Forward outcomes are evaluation only.
    forward_results = []
    for key, fcell in forward.groupby(["sport", "stat", "side", "line_bucket"], sort=True):
        hcell = hist[(hist.sport == key[0]) & (hist.stat == key[1]) & (hist.side == key[2]) & (hist.line_bucket == key[3])]
        if key[0] != "NBA" or len(hcell) < 50:
            continue
        fcell = fcell.copy()
        fcell["p_model"] = pd.to_numeric(fcell.get("f_p_model"), errors="coerce")
        fcell = fcell.dropna(subset=["p_model"])
        fcell["p_low"] = p_low_va(hcell, fcell)
        fcell = fcell.dropna(subset=["p_low", "ask", "hit"])
        for variant, price, rate in [("taker_proxy", "ask", 0.07), ("maker_proxy", "maker_price", 0.0175)]:
            fcell["maker_price"] = np.maximum(0.01, fcell.ask.astype(float) - 0.01)
            accepted = fcell.p_low > fcell[price] * (1 + ceil_fee(fcell[price], rate))
            if accepted.any():
                rr = score(fcell.loc[accepted], price, rate, variant)
            else:
                rr = {"variant": variant, "n": 0, "roi": None, "date_ci95": [None, None], "game_ci95": [None, None]}
            rr.update({"sport": key[0], "stat": key[1], "side": key[2], "line_bucket": float(key[3]), "accepted_rate": float(accepted.mean())})
            forward_results.append(rr)
    forward_summary = {"n": int(len(forward)), "hit_rate": float(forward.hit.mean()) if len(forward) else None, "ask_mean": float(forward.ask.mean()) if len(forward) else None, "sports": forward.sport.value_counts().to_dict(), "evaluated_cell_variants": forward_results}
    grouped = {}
    for r in valid:
        grouped.setdefault((r["variant"], r["sport"], r["stat"], r["side"], r["line_bucket"]), []).append(r)
    fwd_map = {(r["variant"], r["sport"], r["stat"], r["side"], r["line_bucket"]): r for r in forward_results}
    edge = False
    for key, rs in grouped.items():
        by_fold = {r["fold"]: r for r in rs}
        fr = fwd_map.get(key)
        if fr and all(f in by_fold for f in ("F1", "F2")) and fr.get("roi") is not None and fr["roi"] >= 0:
            edge = edge or all(r["roi"] is not None and r["roi"] > 0 and r["date_ci95"][0] is not None and r["date_ci95"][0] > 0 and r["game_ci95"][0] is not None and r["game_ci95"][0] > 0 and (r.get("bh_q") or 1) <= 0.05 for r in (by_fold["F1"], by_fold["F2"]))
    result = {"study": "FBQ-203", "verdict": "EDGE" if edge else "NO EDGE", "gate": {"edge": edge, "criteria": "positive post-fee ROI, date/game clustered 95% CI lower bounds > 0, BH q <= 0.05 in both F1 and F2, and non-negative Dec-2026 real asks"}, "inputs": {"forward": str(FWD_PATH), "nba": str(NBA_PATH), "excluded_dates": sorted(BAD_DATES), "sqlite_used": False}, "tradable_mask": {"rows": int(len(mask)), "rows_by_sport": mask.sport.value_counts().to_dict(), "keys": mask.to_dict("records")}, "historical_panel": {"rows_after_mask": int(len(hist)), "seasons": sorted(hist.season.unique()), "sports_evaluated": ["NBA"], "unsupported_panels": {"NHL": "fs_nhl_dataset.parquet has outcomes/features but no alternate line, side, or rung market fields", "NFL": "fs_nfl_dataset.parquet has outcomes/features but no alternate line, side, or rung market fields"}}, "fold_results": cells, "forward_check": forward_summary, "method": {"calibrator": "inductive Venn-Abers isotonic fit on chronological train, 20% chronological calibration residual margin at 95%", "taker_fee": "ceil(0.07*p*(1-p)*100)/100", "maker_fee": "ceil(0.0175*p*(1-p)*100)/100", "maker_price": "observed ask minus $0.01, floored at $0.01; execution is a stress-test proxy, not observed fills", "bootstrap_reps": B, "bootstrap_clusters": ["gid", "date"]}}
    OUT_JSON.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    ranked = sorted(valid, key=lambda r: (r["p_low_mean"], r["roi"] if r["roi"] is not None else -999), reverse=True)
    lines = ["# FBQ-203: Kalshi-tradable lock universe", "", "## Verdict", f"**{result['verdict']}**. No cell is treated as deployable unless it passes both chronological folds, both cluster bootstrap lower bounds, and BH q <= 0.05.", "", "## Data and mask", f"The Dec 1-21, 2026 zero-refit mask contains **{len(mask):,}** distinct `(sport, stat, side, line_bucket)` cells from `{FWD_PATH.name}`; available rows end on {fwd.date.max() if len(fwd) else 'none'}. Nov 28-29 were excluded by rule. Historical evaluation uses {len(hist):,} NBA alternate-rung rows from `{NBA_PATH.name}`. The NHL and NFL panels lack alternate-line side/rung columns, so no NHL/NFL historical cell scores are invented.", "", "## Method", "Each cell is evaluated only if it is in the observed Kalshi mask. F1 trains on 2023-24 and tests 2024-25; F2 trains on 2023-24 plus 2024-25 and tests 2025-26. Venn-Abers is fit chronologically, with a 20% chronological calibration slice used for a conservative 95% residual lower bound. Taker uses the exact requested fee formula. Maker uses the same formula at the observed ask minus one cent as a clearly labeled stress-test proxy. CIs are 1,000-replicate game- and date-clustered bootstrap intervals; BH and Holm corrections cover every non-empty cell/fold/variant test.", "", "## Highest-ranked tested cells"]
    lines.append("| Fold | Variant | Cell | n | hit rate | ROI | date CI | game CI | BH q |")
    lines.append("|---|---|---|---:|---:|---:|---|---|---:|")
    for r in ranked[:15]:
        cell = f"{r['sport']}/{r['stat']}/{r['side']}/{r['line_bucket']:g}"
        lines.append(f"| {r['fold']} | {r['variant']} | {cell} | {r['n']} | {r['hit_rate']:.3f} | {r['roi']:.4f} | {r['date_ci95']} | {r['game_ci95']} | {r['bh_q']:.4f} |" if r["n"] else f"| {r['fold']} | {r['variant']} | {cell} | 0 | - | - | - | - | - |")
    lines += ["", "## Forward check", f"The zero-refit mask intersection has {forward_summary['n']:,} rows, observed hit rate {forward_summary['hit_rate']}, and mean observed ask {forward_summary['ask_mean']}. This is a descriptive execution sanity check; it is not refit and is not used to select historical cells.", "", "## Limitations", "The supplied NHL and NFL datasets cannot support this exact rung-tier test. Historical book-implied probabilities are proxies, not executable Kalshi asks. The maker result assumes a one-cent price improvement and does not claim fill probability. No database was opened, and no live endpoint, recorder, model, or trading process was touched.", "", "## Conclusion", f"The registered pass/fail result is **{result['verdict']}**. The highest-ranked mask-restricted cells are reported above with calibrated OOS hit rates, but none is an EDGE unless the full gate in the JSON is satisfied."]
    OUT_MD.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
