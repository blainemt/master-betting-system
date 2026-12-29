#!/usr/bin/env python3
"""p_adj reliability table, NBA/NHL k_legs, date-held-out (paper only).

Split is frozen in SPLIT.md (commit before scoring). TRAIN: 2026-11-06..2026-11-22.
TEST: 2026-11-23..2026-12-02 (k_legs coverage ends 2026-11-29).

Game-clustered bootstrap, 2000 draws, seed 20261203. Cluster = game.
Do not touch live DBs, daemons, or placement code.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
KLEGS = ROOT / "research" / "mass_search" / "data" / "k_legs.parquet"
SHRINK_CSV = ROOT / "research" / "model_continuous" / "reliability_075_095_2026-12-02" / "shrink_factors.csv"
SHRINK_PY = ROOT / "research" / "live_snipe" / "dec03_hp"
R2_SIDES = ROOT / "research" / "model_continuous" / "overnight_2026-12-02" / "r2_forward_dec01_02" / "sides.parquet"

SEED = 20261203
B = 2000
SAT_LO, SAT_HI = 0.001, 0.999
TRAIN = ("2026-11-06", "2026-11-22")
TEST = ("2026-11-23", "2026-12-02")
LEAGUES = ("nba", "nhl")

BINS = [
    ("0.70-0.75", 0.70, 0.75, "right_open"),
    ("0.75-0.80", 0.75, 0.80, "right_open"),
    ("0.80-0.85", 0.80, 0.85, "right_open"),
    ("0.85-0.90", 0.85, 0.90, "right_open"),
    ("0.90-0.95", 0.90, 0.95, "right_open"),
    ("0.95+", 0.95, None, "lower"),
    (">=0.70", 0.70, None, "lower"),
    (">=0.80", 0.80, None, "lower"),
]
FINE_BINS = [b for b in BINS if b[0] not in (">=0.70", ">=0.80")]
FLOOR_TS = [0.70, 0.75, 0.80, 0.825, 0.85, 0.86, 0.87, 0.88, 0.89, 0.90]


def in_bin(p, lo, hi, kind):
    if kind == "lower":
        return p >= lo
    return (p >= lo) & (p < hi)


def load_shrink_lookup():
    D = pd.read_csv(SHRINK_CSV)
    d = D[D.kind.isin(["served", "served_summary"])].copy()
    rows = {}
    for r in d.itertuples(index=False):
        key = (str(r.league), str(r.family), str(r.side), str(r.bin))
        mp = float(r.mean_model_p)
        hit = float(r.hit)
        if mp > 0:
            rows[key] = hit / mp
    return rows


def model_bin(p):
    # shrink.py bins served model_p, not p_adj
    for lo, hi, b in (
        (0.75, 0.80, "0.75-0.80"),
        (0.80, 0.85, "0.80-0.85"),
        (0.85, 0.90, "0.85-0.90"),
        (0.90, 0.95, "0.90-0.95"),
    ):
        if lo <= p < hi:
            return b
    return None


def lookup_mult(table, lg, fam, side, p, train_table=None):
    """Mirror shrink.adj fallbacks. Prefer train_table when provided, else production."""

    def get(tab, key):
        if tab is None:
            return None
        return tab.get(key)

    b = model_bin(p)
    src = "prod"
    tab = train_table if train_table is not None else table
    if train_table is not None:
        src = "train"
    searches = [
        (lg, fam, side, b, "family_bin"),
        (lg, fam, side, ">=0.80", "family_ge080"),
        (lg, "*", side, b, "league_bin"),
        (lg, "*", side, ">=0.80", "league_ge080"),
        ("all", "*", side, b, "all_bin"),
        ("all", "*", side, ">=0.80", "all_ge080"),
    ]
    for lgk, famk, sdk, bk, lab in searches:
        m = get(tab, (lgk, famk, sdk, bk if bk is not None else ""))
        if m is None and src == "train":
            m = get(table, (lgk, famk, sdk, bk if bk is not None else ""))
            if m is not None:
                return min(1.0, m) if lab.startswith("family") or True else m, min(1.0, m), f"prod_fallback:{lab}:{lg}|{fam}|{side}|{b}"
        if m is not None:
            m = min(1.0, float(m))
            return m, m, f"{src}:{lab}:{lg}|{fam}|{side}|{b}"
    m = 0.9632 if side == "yes" else 0.9583
    return m, m, f"hard_fallback:{lg}|{fam}|{side}|{b}"


def apply_padj(df, prod_table, train_table=None, col="p_adj"):
    keys = list(zip(df.league.tolist(), df.family.tolist(), df.side.tolist(), df.model_p.tolist()))
    out_p, out_m, out_c = [], [], []
    for lg, fam, side, p in keys:
        m, m2, cell = lookup_mult(prod_table, lg, fam, side, float(p), train_table=train_table)
        out_p.append(min(1.0, m * float(p)))
        out_m.append(m)
        out_c.append(cell)
    df = df.copy()
    df[col] = out_p
    df[col + "_mult"] = out_m
    df[col + "_cell"] = out_c
    return df


def fit_train_mults(train: pd.DataFrame) -> dict:
    """Method-of-moments hit/mean_p multipliers on TRAIN only, same cells as shrink.py."""
    rows = {}
    # family x side x model_p bin, plus >=0.80, plus league/all summaries
    def add(key, sub):
        if len(sub) == 0:
            return
        mp = float(sub.model_p.mean())
        hit = float(sub.y.mean())
        if mp > 0:
            rows[key] = hit / mp

    for lg in LEAGUES:
        L = train[train.league == lg]
        for fam in sorted(L.family.unique()):
            for side in ("yes", "no"):
                S = L[(L.family == fam) & (L.side == side)]
                for lo, hi, b in (
                    (0.75, 0.80, "0.75-0.80"),
                    (0.80, 0.85, "0.80-0.85"),
                    (0.85, 0.90, "0.85-0.90"),
                    (0.90, 0.95, "0.90-0.95"),
                ):
                    add((lg, fam, side, b), S[(S.model_p >= lo) & (S.model_p < hi)])
                add((lg, fam, side, ">=0.80"), S[S.model_p >= 0.80])
        for side in ("yes", "no"):
            S = L[L.side == side]
            for lo, hi, b in (
                (0.75, 0.80, "0.75-0.80"),
                (0.80, 0.85, "0.80-0.85"),
                (0.85, 0.90, "0.85-0.90"),
                (0.90, 0.95, "0.90-0.95"),
            ):
                add((lg, "*", side, b), S[(S.model_p >= lo) & (S.model_p < hi)])
            add((lg, "*", side, ">=0.80"), S[S.model_p >= 0.80])
    for side in ("yes", "no"):
        S = train[train.side == side]
        for lo, hi, b in (
            (0.75, 0.80, "0.75-0.80"),
            (0.80, 0.85, "0.80-0.85"),
            (0.85, 0.90, "0.85-0.90"),
            (0.90, 0.95, "0.90-0.95"),
        ):
            add(("all", "*", side, b), S[(S.model_p >= lo) & (S.model_p < hi)])
        add(("all", "*", side, ">=0.80"), S[S.model_p >= 0.80])
    return rows


def load_universe():
    raw = pd.read_parquet(KLEGS)
    notes = {
        "k_legs_rows": int(len(raw)),
        "k_legs_days": sorted(map(str, raw.day.unique().tolist())),
        "k_legs_max_day": str(raw.day.max()),
        "ticker_side_dups": int(raw.duplicated(["ticker", "side"]).sum()),
        "y_values": {int(k): int(v) for k, v in raw.y.value_counts().to_dict().items()},
        "leagues_all": raw.league.value_counts().to_dict(),
        "ask_max": float(raw.ask.max()),
        "ask_eq_090": int((raw.ask == 0.90).sum()),
        "ask_gt_090": int((raw.ask > 0.90).sum()),
        "voids_in_file": int((~raw.y.isin([0, 1])).sum()) if "y" in raw else None,
    }
    # complementary-ask diagnostic (no drop)
    both = raw.pivot_table(index="ticker", columns="side", values="ask", aggfunc="first")
    if set(both.columns) >= {"yes", "no"}:
        s = both["yes"] + both["no"]
        notes["complementary_n"] = int(s.notna().sum())
        notes["complementary_mean"] = float(s.mean())
        notes["complementary_median"] = float(s.median())
        notes["complementary_gt_1_10"] = int((s > 1.10).sum())
        notes["complementary_gt_1_20"] = int((s > 1.20).sum())
        notes["ask_correction"] = (
            "none: k_legs.ask is already the side ask; YES+NO typically ~1.02. "
            "Not the ticket ask_at_place YES-quote bug. No 1-ask flip applied."
        )
    if notes["ticker_side_dups"]:
        raw = raw.drop_duplicates(["ticker", "side"], keep="first")
    sat = (raw.model_p_raw >= SAT_HI) | (raw.model_p_raw <= SAT_LO)
    u = raw.loc[~sat].copy()
    notes["after_raw_sat_exclude"] = int(len(u))
    u = u[np.isfinite(u.model_p.to_numpy(dtype=float))].copy()
    notes["after_served_finite"] = int(len(u))
    u = u[(u.ask > 0) & (u.ask < 1)].copy()
    notes["after_ask_open"] = int(len(u))
    u["league"] = u.league.str.lower()
    u["side"] = u.side.str.lower()
    u["family"] = u.family.astype(str)
    u = u[u.league.isin(LEAGUES)].copy()
    notes["after_nba_nhl"] = int(len(u))
    notes["nba_nhl_days"] = sorted(u.day.unique().tolist())
    # coverage of intended TEST window
    notes["train_days_present"] = sorted(u[(u.day >= TRAIN[0]) & (u.day <= TRAIN[1])].day.unique().tolist())
    notes["test_days_present"] = sorted(u[(u.day >= TEST[0]) & (u.day <= TEST[1])].day.unique().tolist())
    notes["missing_from_intended_test"] = [
        d for d in pd.date_range(TEST[0], TEST[1], freq="D").strftime("%Y-%m-%d")
        if d not in set(notes["k_legs_days"])
    ]
    if R2_SIDES.exists():
        r2 = pd.read_parquet(R2_SIDES)
        notes["r2_forward_dates"] = sorted(map(str, r2.pdate.unique().tolist())) if "pdate" in r2 else None
        notes["r2_n"] = int(len(r2))
        notes["r2_has_model_p"] = bool("model_p" in r2.columns or "p_adj" in r2.columns)
    return raw, u, notes


def _ci(arr, est):
    arr = np.asarray(arr, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 50:
        return None, False
    lo, hi = (float(x) for x in np.percentile(arr, [2.5, 97.5]))
    ok = bool(lo < est < hi)
    return [lo, hi], ok


def score_cell(S: pd.DataFrame, pcol: str, seed: int = SEED, B: int = B) -> dict:
    n = int(len(S))
    rec = {
        "n": n,
        "n_games": int(S.game.nunique()) if n else 0,
        "n_days": int(S.day.nunique()) if n else 0,
        "thin": True,
        "mean_padj": None,
        "mean_ask": None,
        "mean_model_p": None,
        "hit": None,
        "hit_minus_padj": None,
        "hit_minus_padj_pts": None,
        "hit_minus_ask": None,
        "hit_minus_ask_pts": None,
        "ci_hit": None,
        "ci_hit_ok": False,
        "ci_hit_minus_padj_pts": None,
        "ci_hit_minus_padj_ok": False,
        "ci_hit_minus_ask_pts": None,
        "ci_hit_minus_ask_ok": False,
        "closer_to": None,
        "brier_padj": None,
        "brier_ask": None,
        "d_brier_padj_minus_ask": None,
    }
    if n == 0:
        return rec
    y = S.y.to_numpy(dtype=float)
    p = S[pcol].to_numpy(dtype=float)
    a = S.ask.to_numpy(dtype=float)
    mp = S.model_p.to_numpy(dtype=float)
    hit = float(y.mean())
    mean_p = float(p.mean())
    mean_a = float(a.mean())
    rec.update(
        thin=rec["n_games"] < 30,
        mean_padj=mean_p,
        mean_ask=mean_a,
        mean_model_p=float(mp.mean()),
        hit=hit,
        hit_minus_padj=hit - mean_p,
        hit_minus_padj_pts=100.0 * (hit - mean_p),
        hit_minus_ask=hit - mean_a,
        hit_minus_ask_pts=100.0 * (hit - mean_a),
        brier_padj=float(np.mean((y - p) ** 2)),
        brier_ask=float(np.mean((y - a) ** 2)),
    )
    rec["d_brier_padj_minus_ask"] = rec["brier_padj"] - rec["brier_ask"]
    # closer to ask or p_adj (absolute points)
    dp, da = abs(rec["hit_minus_padj_pts"]), abs(rec["hit_minus_ask_pts"])
    if abs(dp - da) < 0.05:
        rec["closer_to"] = "tie"
    elif dp < da:
        rec["closer_to"] = "p_adj"
    else:
        rec["closer_to"] = "ask"

    if rec["n_games"] < 2:
        return rec

    g = S.groupby("game", sort=False).agg(
        n=("y", "size"),
        ysum=("y", "sum"),
        psum=(pcol, "sum"),
        asum=("ask", "sum"),
        brier_p=("y", "size"),  # placeholder, fill below
    )
    # per-game sums for brier
    brier_p_sum = S.groupby("game", sort=False, group_keys=False).apply(
        lambda x: float(np.sum((x.y.to_numpy(dtype=float) - x[pcol].to_numpy(dtype=float)) ** 2)),
        include_groups=False,
    )
    brier_a_sum = S.groupby("game", sort=False, group_keys=False).apply(
        lambda x: float(np.sum((x.y.to_numpy(dtype=float) - x.ask.to_numpy(dtype=float)) ** 2)),
        include_groups=False,
    )
    g = S.groupby("game", sort=False).agg(n=("y", "size"), ysum=("y", "sum"), psum=(pcol, "sum"), asum=("ask", "sum"))
    g["brier_p_sum"] = brier_p_sum.reindex(g.index).to_numpy()
    g["brier_a_sum"] = brier_a_sum.reindex(g.index).to_numpy()

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(B, len(g)))
    nn = g.n.values[idx].sum(1)
    hit_b = g.ysum.values[idx].sum(1) / nn
    mp_b = g.psum.values[idx].sum(1) / nn
    ak_b = g.asum.values[idx].sum(1) / nn
    d_p = 100.0 * (hit_b - mp_b)
    d_a = 100.0 * (hit_b - ak_b)
    brier_p_b = g.brier_p_sum.values[idx].sum(1) / nn
    brier_a_b = g.brier_a_sum.values[idx].sum(1) / nn
    d_br = brier_p_b - brier_a_b

    ci_hit, ok_hit = _ci(hit_b, hit)
    ci_p, ok_p = _ci(d_p, rec["hit_minus_padj_pts"])
    ci_a, ok_a = _ci(d_a, rec["hit_minus_ask_pts"])
    ci_br, ok_br = _ci(d_br, rec["d_brier_padj_minus_ask"])
    rec["ci_hit"] = ci_hit
    rec["ci_hit_ok"] = ok_hit
    rec["ci_hit_minus_padj_pts"] = ci_p
    rec["ci_hit_minus_padj_ok"] = ok_p
    rec["ci_hit_minus_ask_pts"] = ci_a
    rec["ci_hit_minus_ask_ok"] = ok_a
    rec["ci_d_brier"] = ci_br
    rec["ci_d_brier_ok"] = ok_br
    rec["p_hit_minus_padj"] = max(
        2 * min(float((d_p >= 0).mean()), float((d_p <= 0).mean())), 1.0 / B
    )
    rec["p_hit_minus_ask"] = max(
        2 * min(float((d_a >= 0).mean()), float((d_a <= 0).mean())), 1.0 / B
    )
    return rec


def fmt_ci(ci, digits=2):
    if not ci:
        return "n/a"
    return f"[{ci[0]:+.{digits}f}, {ci[1]:+.{digits}f}]" if ci[0] < 0 or ci[1] < 0 or digits == 1 else f"[{ci[0]:.{digits}f}, {ci[1]:.{digits}f}]"


def fmt_ci_hit(ci):
    if not ci:
        return "n/a"
    return f"[{ci[0]:.3f}, {ci[1]:.3f}]"


def fmt_ci_pts(ci):
    if not ci:
        return "n/a"
    return f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"


def cells_for(df, pcol, window_label):
    rows = []
    for lg in LEAGUES:
        L = df[df.league == lg]
        for side_label, mask in (("all", None), ("yes", "yes"), ("no", "no")):
            S0 = L if mask is None else L[L.side == mask]
            for name, lo, hi, kind in BINS:
                S = S0[in_bin(S0[pcol].to_numpy(dtype=float), lo, hi, kind)] if len(S0) else S0.iloc[0:0]
                rec = score_cell(S, pcol)
                rec.update(
                    window=window_label,
                    league=lg,
                    side=side_label,
                    bin=name,
                    pcol=pcol,
                    lo=lo,
                    hi=hi,
                )
                rows.append(rec)
    return pd.DataFrame(rows)


def floor_scan(df, pcol, window_label):
    rows = []
    rules = []
    for t in FLOOR_TS:
        rules.append((f"p_adj>={t:.3f}", df[pcol] >= t))
        rules.append((f"ask>={t:.3f}", df.ask >= t))
    # governing rule
    gov = (np.minimum(df[pcol], df.ask) >= 0.80) & (df.ask >= 0.825)
    rules.append(("min(p_adj,ask)>=0.80 AND ask>=0.825", gov))
    # also p_adj>=0.80 AND ask>=0.825 (almost same if p_adj ~ ask)
    rules.append(("p_adj>=0.80 AND ask>=0.825", (df[pcol] >= 0.80) & (df.ask >= 0.825)))
    for lg, L in [("nba", df[df.league == "nba"]), ("nhl", df[df.league == "nhl"]), ("both", df)]:
        for rule_name, mask_full in rules:
            # recompute mask on L
            if rule_name.startswith("p_adj>=") and "AND" not in rule_name:
                t = float(rule_name.split(">=")[1])
                m = L[pcol] >= t
            elif rule_name.startswith("ask>="):
                t = float(rule_name.split(">=")[1])
                m = L.ask >= t
            elif rule_name.startswith("min("):
                m = (np.minimum(L[pcol], L.ask) >= 0.80) & (L.ask >= 0.825)
            else:
                m = (L[pcol] >= 0.80) & (L.ask >= 0.825)
            S = L[m]
            rec = score_cell(S, pcol)
            rec.update(window=window_label, league=lg, rule=rule_name, pcol=pcol)
            # side splits for governing and 0.80 floors
            rows.append(rec)
            if rule_name in (
                "min(p_adj,ask)>=0.80 AND ask>=0.825",
                "p_adj>=0.80 AND ask>=0.825",
                "p_adj>=0.800",
                "ask>=0.800",
                "ask>=0.825",
                "p_adj>=0.825",
            ):
                for side in ("yes", "no"):
                    recs = score_cell(S[S.side == side], pcol)
                    recs.update(window=window_label, league=lg, rule=rule_name + f"|{side}", pcol=pcol)
                    rows.append(recs)
    return pd.DataFrame(rows)


def attach_map(test_tbl: pd.DataFrame, train_tbl: pd.DataFrame) -> pd.DataFrame:
    key = ["league", "side", "bin"]
    m = train_tbl[key + ["hit", "n", "n_games", "mean_padj", "mean_ask"]].rename(
        columns={
            "hit": "train_hit",
            "n": "train_n",
            "n_games": "train_n_games",
            "mean_padj": "train_mean_padj",
            "mean_ask": "train_mean_ask",
        }
    )
    out = test_tbl.merge(m, on=key, how="left")
    out["test_hit_minus_train_map_pts"] = 100.0 * (out["hit"] - out["train_hit"])
    return out


def main():
    raw, u, notes = load_universe()
    prod = load_shrink_lookup()
    # verify shrink.adj agreement on a sample
    sys.path.insert(0, str(SHRINK_PY))
    import shrink as shrink_mod

    u = apply_padj(u, prod, train_table=None, col="p_adj")
    # agreement check
    sample = u.sample(n=min(400, len(u)), random_state=SEED)
    diffs = []
    for r in sample.itertuples(index=False):
        p, m, cell = shrink_mod.adj(r.league, r.family, r.side, float(r.model_p))
        diffs.append(abs(p - r.p_adj))
    notes["shrink_adj_max_abs_diff_on_sample"] = float(max(diffs)) if diffs else None
    notes["shrink_adj_checked_n"] = int(len(diffs))

    train = u[(u.day >= TRAIN[0]) & (u.day <= TRAIN[1])].copy()
    test = u[(u.day >= TEST[0]) & (u.day <= TEST[1])].copy()
    notes["train_n"] = int(len(train))
    notes["test_n"] = int(len(test))
    notes["train_games"] = int(train.game.nunique())
    notes["test_games"] = int(test.game.nunique())
    notes["split"] = {"train": TRAIN, "test": TEST, "seed": SEED, "B": B}
    notes["production_shrink_window"] = "2026-11-06_2026-11-27 (overlaps TEST 2026-11-23..27)"

    train_mults = fit_train_mults(train)
    notes["train_only_mult_cells"] = len(train_mults)
    u_tr = apply_padj(u, prod, train_table=train_mults, col="p_adj_train")
    train_tr = u_tr[(u_tr.day >= TRAIN[0]) & (u_tr.day <= TRAIN[1])].copy()
    test_tr = u_tr[(u_tr.day >= TEST[0]) & (u_tr.day <= TEST[1])].copy()

    # PRIMARY: production p_adj
    train_tbl = cells_for(train, "p_adj", "TRAIN")
    test_tbl = cells_for(test, "p_adj", "TEST")
    test_tbl = attach_map(test_tbl, train_tbl)
    train_floor = floor_scan(train, "p_adj", "TRAIN")
    test_floor = floor_scan(test, "p_adj", "TEST")

    # robustness: train-only shrink
    train_tbl_tr = cells_for(train_tr, "p_adj_train", "TRAIN_trainshrink")
    test_tbl_tr = cells_for(test_tr, "p_adj_train", "TEST_trainshrink")
    test_tbl_tr = attach_map(test_tbl_tr, train_tbl_tr)
    test_floor_tr = floor_scan(test_tr, "p_adj_train", "TEST_trainshrink")

    # write csvs
    bin_csv = pd.concat([train_tbl, test_tbl, train_tbl_tr, test_tbl_tr], ignore_index=True)
    floor_csv = pd.concat([train_floor, test_floor, test_floor_tr], ignore_index=True)

    def flatten_ci(df):
        out = df.copy()
        for c in list(out.columns):
            if out[c].dtype == object:
                # lists -> json
                if out[c].map(lambda x: isinstance(x, (list, dict))).any():
                    out[c] = out[c].map(lambda x: json.dumps(x) if isinstance(x, (list, dict)) else x)
        return out

    bin_path = HERE / "reliability_bins.csv"
    floor_path = HERE / "floor_scan.csv"
    flatten_ci(bin_csv).to_csv(bin_path, index=False)
    flatten_ci(floor_csv).to_csv(floor_path, index=False)
    meta_path = HERE / "meta.json"
    meta_path.write_text(json.dumps(notes, indent=2, default=str) + "\n")

    # also a compact combined table for the report
    print(json.dumps({
        "train_n": notes["train_n"],
        "test_n": notes["test_n"],
        "train_days": notes["train_days_present"],
        "test_days": notes["test_days_present"],
        "missing_test": notes["missing_from_intended_test"],
        "shrink_agree": notes["shrink_adj_max_abs_diff_on_sample"],
        "wrote": [str(bin_path), str(floor_path), str(meta_path)],
    }, indent=2))


if __name__ == "__main__":
    main()
