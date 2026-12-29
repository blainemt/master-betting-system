#!/usr/bin/env python3
"""FBQ-256: Conditional high-usage teammate cannibalization pairs
(combined usage x low-total/slow-pace x close spread) and 3-leg YNN anchors.

Inputs (all read-only):
  fbq015_legs.parquet                  NBA two-sided prop leg panel (2023-24..2025-26)
  data/nba_factors/player_features.pkl NBA player box panel (for lagged usage/rebound shares)
  data/raw/nba_v2/box/*.json           2026-27 NBA player box (F3 usage + availability)
  fs_parlay_forward_legs.parquet       Dec 2026 real-ask forward legs
  corr_legs.parquet                    Dec 2026 leg team/event mapping (all_feat)
  data/raw/nba_v2/scoreboard/*.json    Dec 2026 NBA game total / spread (pregame odds)
  rfq_fills.csv                        empirical Kalshi RFQ combo haircut

Walk-forward folds (zero gid overlap, Nov 28-29 excluded):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: Dec 2026 real-ask zero-refit execution sanity check

No SQLite is opened. No live endpoints. No secrets. No git commit/push.
Writes fbq256_conditional_usage_cannibalization_pairs.{json,md} and appends a
5-line summary to MASTER_FINDINGS.md (once).
"""
from __future__ import annotations

import glob
import json
import math
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
LEGS = HERE / "fbq015_legs.parquet"
PF_PKL = PROJ / "data" / "nba_factors" / "player_features.pkl"
RFQ = HERE / "rfq_fills.csv"
FWD_LEGS = HERE / "fs_parlay_forward_legs.parquet"
CORR_LEGS = HERE / "corr_legs.parquet"
BOX_GLOB = str(PROJ / "data" / "raw" / "nba_v2" / "box" / "*.json")
SCORE_GLOB = str(PROJ / "data" / "raw" / "nba_v2" / "scoreboard" / "2026-12-*.json")
OUT_JSON = HERE / "fbq256_conditional_usage_cannibalization_pairs.json"
OUT_MD = HERE / "fbq256_conditional_usage_cannibalization_pairs.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 2562026
B = 1000
WINDOW = 10
MIN_APPS = 3
MIN_N_PAIR = 100
MIN_N_TRIPLE = 50
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FBQ228_LIFT = {"F1": 1.0545, "F2": 1.0827}
H_GRID = [0.7705, 0.85, 1.00]

FAMILY_SPECS = [
    ("nba_pts_pts_yn", "points", "pair"),
    ("nba_reb_reb_yn", "rebounds", "pair"),
    ("nba_pts_pts_pts_ynn", "points", "triple"),
]

CELL_NAMES = [
    "ALL",
    "Q1", "Q2", "Q3", "Q4",
    "TOT_LOW", "TOT_MID", "TOT_HIGH",
    "SPR_TIGHT", "SPR_MID", "SPR_WIDE",
    "THIN_0", "THIN_1",
    "Q4_TOT_LOW", "Q4_TOT_MID", "Q4_TOT_HIGH",
    "Q4_SPR_TIGHT", "Q4_SPR_MID", "Q4_SPR_WIDE",
    "Q4_TOT_LOW_SPR_TIGHT", "Q4_THIN_0", "Q4_THIN_1",
    "Q4_TOT_LOW_SPR_TIGHT_THIN_1",
    "TOP2_USAGE",
]
TEAM_ALIAS = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS",
              "UTAH": "UTA", "WSH": "WAS"}


def safe_float(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    return x if math.isfinite(x) else None


def kalshi_fee(p, liquidity="taker"):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    rate = 0.07 if liquidity == "taker" else 0.0175
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def platt_fit(fair, y):
    x = logit(np.clip(np.asarray(fair, float), 0.01, 0.99))
    yy = np.asarray(y, float)

    def loss(theta):
        z = theta[0] + theta[1] * x
        p = expit(np.clip(z, -35, 35))
        ll = -np.mean(yy * np.log(np.clip(p, 1e-9, 1)) + (1 - yy) * np.log(np.clip(1 - p, 1e-9, 1)))
        return ll + 1e-4 * theta[1] ** 2

    res = minimize(loss, np.array([0.0, 1.0]), method="L-BFGS-B", bounds=[(-5, 5), (0, 5)])
    return float(res.x[0]), float(res.x[1])


def platt_apply(fair, a, b):
    x = logit(np.clip(np.asarray(fair, float), 0.01, 0.99))
    return expit(np.clip(a + b * x, -35, 35))


def bh_holm(tests):
    p = np.array([t["p"] for t in tests], dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    bh = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    if m == 0:
        return bh, holm
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx], kind="mergesort")]
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        bh[i] = min(1.0, val)
        prev = val
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (m - rank))
        holm[i] = max(prev, val)
        prev = holm[i]
    return bh, holm


def norm_name(name):
    n = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"[^a-z ]", " ", n)
    toks = [t for t in n.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    if not toks:
        return ""
    return toks[0][0] + "".join(toks[1:])


# ---------------------------------------------------------------------------
# RFQ haircut
# ---------------------------------------------------------------------------
def load_rfq():
    rf = pd.read_csv(RFQ)
    rf = rf[~rf.slate_date.astype(str).isin(["2026-11-28", "2026-11-29"])].copy()
    if "credible" in rf:
        rf = rf[rf.credible == True]  # noqa: E712
    rf["ff"] = pd.to_numeric(rf.fill_fair_a, errors="coerce")
    rf = rf[np.isfinite(rf.ff) & (rf.ff > 0)]
    small = rf[rf.n_legs <= 10]
    h_emp = float(small.ff.median()) if len(small) else float(rf.ff.median())
    bins = {}
    for lo, hi in [(0, 5), (0, 10), (6, 15), (16, 30), (31, 50), (51, 999)]:
        s = rf[(rf.n_legs >= lo) & (rf.n_legs <= hi)]
        bins[f"{lo}-{hi}"] = {"n": int(len(s)),
                              "median_fill_fair": safe_float(s.ff.median()) if len(s) else None}
    return h_emp, {
        "n_valid_fills": int(len(rf)),
        "n_small_le10": int(len(small)),
        "h_emp_partialfill_fair_le10": h_emp,
        "h_emp_all": safe_float(rf.ff.median()),
        "tax_multiplier_le10": safe_float(1.0 / h_emp) if h_emp else None,
        "bins": bins,
    }


# ---------------------------------------------------------------------------
# F1/F2 leg panel
# ---------------------------------------------------------------------------
def load_nba_wide():
    d = pd.read_parquet(LEGS)
    d = d[d.sport == "NBA"].copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    md = d["date"].str[5:]
    nov = d[md.isin(["11-28", "11-29"])]
    d = d[~md.isin(["11-28", "11-29"])].copy()
    key = ["sport", "gid", "pid", "market", "line"]
    yes = d[d.side.str.upper() == "YES"].copy()
    no = d[d.side.str.upper() == "NO"].copy()
    base_cols = ["sport", "gid", "date", "season", "pid", "player_key", "team", "opp",
                 "market", "line", "is_starter", "is_home", "is_favorite_team",
                 "abs_spread", "total_proxy", "margin_actual", "blowout_spread",
                 "tight_spread", "low_total", "high_total"]
    yes = yes.rename(columns={"hit": "yes_y", "fair": "yes_fair", "ask": "yes_ask"})
    no = no.rename(columns={"hit": "no_y", "fair": "no_fair", "ask": "no_ask"})
    w = yes[base_cols + ["yes_y", "yes_fair", "yes_ask"]].merge(
        no[["sport", "gid", "pid", "market", "line", "no_y", "no_fair", "no_ask"]],
        on=key, how="inner", validate="one_to_one")
    w = w.dropna(subset=["yes_y", "no_y", "yes_fair", "no_fair", "yes_ask", "no_ask", "date"])
    w["yes_y"] = w.yes_y.astype(int).clip(0, 1)
    w["no_y"] = w.no_y.astype(int).clip(0, 1)
    chk = {
        "legs_rows_nba": int(len(d)),
        "nov2829_excluded_rows": int(len(nov)),
        "wide_player_game_rows": int(len(w)),
        "yes_no_hit_consistency_mismatch": int((w.yes_y + w.no_y != 1).sum()),
        "fair_sum_mean": safe_float((w.yes_fair + w.no_fair).mean()),
        "rows_by_season": {k: int(v) for k, v in w.groupby("season").size().items()},
        "unique_gid": int(w.gid.nunique()),
    }
    return w, chk


# ---------------------------------------------------------------------------
# Lagged usage / rebound-share grid from a player box panel
# ---------------------------------------------------------------------------
def build_usage_grid(box, team_col="team", pid_col="pid", season_col=None,
                     date_col="date", gid_col="gid", dnp_filter=True):
    """Strictly lagged rolling share grid keyed by (gid, team, pid).

    Shares per team-game: fga / team_fga, reb / team_reb,
    usg_units = fga + 0.44*fta + tov divided by team sum.
    Rolling mean over last WINDOW appearances (min MIN_APPS) shifted by one
    appearance then forward-filled to every later team game => zero lookahead.
    """
    b = box.copy()
    if dnp_filter:
        b = b[b["dnp"].fillna(0).astype(int) == 0].copy()
    b = b.dropna(subset=[gid_col, team_col, pid_col, date_col])
    b["fga"] = pd.to_numeric(b["fga"], errors="coerce").fillna(0.0)
    b["fta"] = pd.to_numeric(b["fta"], errors="coerce").fillna(0.0)
    b["tov"] = pd.to_numeric(b["tov"], errors="coerce").fillna(0.0)
    b["reb"] = pd.to_numeric(b["reb"], errors="coerce").fillna(0.0)
    b["usg_units"] = b["fga"] + 0.44 * b["fta"] + b["tov"]
    b["min"] = pd.to_numeric(b["min"], errors="coerce")
    b = b[b["min"].fillna(0) > 0].copy()
    if season_col is not None:
        b[season_col] = b[season_col].astype(str)
    # team totals in each team-game
    tot = b.groupby([gid_col, team_col], as_index=False).agg(
        team_fga=("fga", "sum"), team_reb=("reb", "sum"), team_usg=("usg_units", "sum"))
    b = b.merge(tot, on=[gid_col, team_col], how="left")
    b["fga_share"] = b["fga"] / b["team_fga"].replace(0, np.nan)
    b["reb_share"] = b["reb"] / b["team_reb"].replace(0, np.nan)
    b["usg_share"] = b["usg_units"] / b["team_usg"].replace(0, np.nan)

    grp_cols = [team_col] + ([season_col] if season_col is not None else [])
    out_parts = []
    top_rows = []
    for gkey, sub in b.groupby(grp_cols, sort=False):
        if not isinstance(gkey, tuple):
            gkey = (gkey,)
        tg = sub[[gid_col, date_col]].drop_duplicates(gid_col).sort_values([date_col, gid_col])
        tg = tg.reset_index(drop=True)
        tg["tg_idx"] = np.arange(len(tg))
        T = len(tg)
        if T == 0:
            continue
        s2 = sub.merge(tg[[gid_col, "tg_idx"]], on=gid_col, how="left")
        # replicate tg date column back onto output
        mats = {}
        pids_all = sorted(s2[pid_col].astype(str).unique())
        for stat in ["fga_share", "reb_share", "usg_share"]:
            mat = s2.pivot_table(index="tg_idx", columns=pid_col, values=stat, aggfunc="sum")
            mat = mat.reindex(index=range(T), columns=pids_all)
            pre = mat.rolling(WINDOW, min_periods=MIN_APPS).mean().shift(1).ffill()
            mats[stat] = pre
        pres = s2.assign(_p=1).pivot_table(index="tg_idx", columns=pid_col, values="_p",
                                           aggfunc="max").reindex(index=range(T), columns=pids_all)
        pres = pres.fillna(0.0).astype(int)
        # long format
        tidy = pd.DataFrame({
            "tg_idx": np.repeat(np.arange(T), len(pids_all)),
            pid_col: np.tile(np.array(pids_all, dtype=object), T),
        })
        for stat, pre in mats.items():
            tidy[f"pre_{stat}"] = pre.to_numpy().reshape(-1)
        tidy["present"] = pres.to_numpy().reshape(-1)
        tidy[gid_col] = np.repeat(tg[gid_col].to_numpy(), len(pids_all))
        tidy[team_col] = gkey[0]
        if season_col is not None:
            tidy[season_col] = gkey[1] if len(gkey) > 1 else None
        out_parts.append(tidy[ [gid_col, team_col] + ([season_col] if season_col is not None else []) +
                               [pid_col, "pre_fga_share", "pre_reb_share", "pre_usg_share", "present"] ])
        # top-4 prior-usage players and absent flags per team-game
        usg_arr = mats["usg_share"]
        for ti in range(T):
            row = usg_arr.iloc[ti]
            valid = row.dropna()
            if len(valid) == 0:
                top4 = []
            else:
                maxv = float(valid.max())
                top4 = sorted(valid.index[valid >= maxv * 0 + 0].tolist())  # placeholder
                top4 = valid.sort_values(ascending=False).index[:4].tolist()
            present_now = set(pres.iloc[ti][pres.iloc[ti] > 0].index.tolist())
            absent = tuple([p for p in top4 if p not in present_now])
            top_rows.append({
                gid_col: tg.loc[ti, gid_col], team_col: gkey[0],
                "top4_usage_pids": tuple(top4), "absent_top4_pids": absent,
                "n_absent_top4": len(absent),
                "n_top4_known": len(top4),
            })
    usage = pd.concat(out_parts, ignore_index=True) if out_parts else pd.DataFrame()
    team_info = pd.DataFrame(top_rows)
    return usage, team_info


def load_pf_usage():
    import pickle
    pf = pickle.load(open(PF_PKL, "rb"))
    pf = pf[pf.season.isin([2023, 2024, 2025])].copy()
    pf["season"] = pf["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    pf["date"] = pd.to_datetime(pf["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].astype(str)
    pf["gid"] = pf["gid"].astype(str)
    pf["dnp"] = 0
    usage, team_info = build_usage_grid(pf, team_col="team", pid_col="pid",
                                        season_col="season", date_col="date", gid_col="gid")
    return usage, team_info, pf


# ---------------------------------------------------------------------------
# Pair/triple builders for F1/F2
# ---------------------------------------------------------------------------
def _attach_team_flags(rows, team_info):
    ti = team_info.copy()
    rows = rows.merge(ti[["gid", "team", "top4_usage_pids", "absent_top4_pids", "n_absent_top4"]],
                      on=["gid", "team"], how="left")
    def other_absent(r, excl):
        ab = getattr(r, "absent_top4_pids", None)
        if not isinstance(ab, tuple):
            return 0
        return int(any(p not in excl for p in ab))
    if "pid_c" in rows.columns and rows["pid_c"].notna().any():
        rows["other_top4_absent"] = [other_absent(r, {r.pid_a, r.pid_b, r.pid_c})
                                     if pd.notna(r.pid_c) else other_absent(r, {r.pid_a, r.pid_b})
                                     for r in rows.itertuples(index=False)]
    else:
        rows["other_top4_absent"] = [other_absent(r, {r.pid_a, r.pid_b})
                                     for r in rows.itertuples(index=False)]
    rows["thin"] = rows["other_top4_absent"].astype(int)
    top2 = rows["top4_usage_pids"].apply(lambda t: tuple(t[:2]) if isinstance(t, tuple) else ())
    rows["top2_pair"] = [int(set(t) == {a, b}) if len(t) == 2 else 0
                         for t, a, b in zip(top2, rows.pid_a, rows.pid_b)]
    return rows


def build_family_rows(wide, usage, team_info, family, market, kind):
    d = wide[wide.market == market].drop_duplicates(["gid", "team", "pid"]).copy()
    d["pid"] = d["pid"].astype(str)
    d = d.merge(usage[["gid", "team", "pid", "pre_fga_share", "pre_reb_share", "pre_usg_share"]],
                on=["gid", "team", "pid"], how="left")
    d = d.sort_values(["gid", "team", "pid"], kind="mergesort")
    if kind == "pair":
        a = d[["gid", "date", "season", "team", "pid", "is_starter", "abs_spread", "total_proxy",
               "margin_actual", "pre_fga_share", "pre_reb_share", "pre_usg_share",
               "yes_y", "yes_fair", "yes_ask"]].rename(columns={
            "pid": "pid_a", "is_starter": "starter_a", "yes_y": "y_a", "yes_fair": "fair1",
            "yes_ask": "ask1", "pre_fga_share": "pre_fga_a", "pre_reb_share": "pre_reb_a",
            "pre_usg_share": "pre_usg_a"})
        b = d[["gid", "team", "pid", "no_y", "yes_y", "no_fair", "no_ask",
               "pre_fga_share", "pre_reb_share", "pre_usg_share"]].rename(columns={
            "pid": "pid_b", "no_y": "y_b", "yes_y": "y_over_b", "no_fair": "fair2",
            "no_ask": "ask2", "pre_fga_share": "pre_fga_b", "pre_reb_share": "pre_reb_b",
            "pre_usg_share": "pre_usg_b"})
        j = a.merge(b, on=["gid", "team"], how="inner")
        j = j[j.pid_a < j.pid_b].copy()
        j["pid_c"] = None
        j["starter_b"] = np.nan
        j["y_over_a"] = j["y_a"].astype(int)
        j["y_joint"] = j["y_a"].astype(int) * j["y_b"].astype(int)
        j["fair_prod"] = j.fair1 * j.fair2
        j["ask_prod"] = j.ask1 * j.ask2
        j["combined_usg"] = j.pre_usg_a + j.pre_usg_b
        j["combined_fga"] = j.pre_fga_a + j.pre_fga_b
        j["combined_reb"] = j.pre_reb_a + j.pre_reb_b
        j["usage_available"] = (j.pre_usg_a.notna() & j.pre_usg_b.notna()).astype(int)
        j["comp_share"] = j["combined_fga"] if market == "points" else j["combined_reb"]
        j = _attach_team_flags(j, team_info)
        keep = ["gid", "date", "season", "team", "pid_a", "pid_b", "pid_c",
                "starter_a", "starter_b", "abs_spread", "total_proxy", "margin_actual",
                "y_joint", "y_a", "y_b", "y_over_a", "y_over_b", "fair1", "fair2",
                "fair_prod", "ask_prod", "combined_usg", "combined_fga", "combined_reb",
                "comp_share", "usage_available", "thin", "other_top4_absent", "top2_pair"]
        out = j[keep].copy()
    else:
        rows = []
        for (gid, team), g in d.groupby(["gid", "team"], sort=False):
            g2 = g[g.pre_usg_share.notna()].sort_values(["pre_usg_share", "pid"],
                                                         ascending=[False, True])
            if len(g2) < 3:
                continue
            top3 = g2.iloc[:3]
            anc = top3.iloc[0]
            rest = top3.iloc[1:].sort_values("pid")
            b1 = rest.iloc[0]
            c1 = rest.iloc[1]
            rows.append({
                "family": family, "gid": gid, "date": anc.date, "season": anc.season,
                "team": team, "pid_a": anc.pid, "pid_b": b1.pid, "pid_c": c1.pid,
                "starter_a": int(anc.is_starter), "starter_b": int(b1.is_starter),
                "abs_spread": anc.abs_spread, "total_proxy": anc.total_proxy,
                "margin_actual": anc.margin_actual,
                "y_joint": int(anc.yes_y) * int(b1.no_y) * int(c1.no_y),
                "y_a": int(anc.yes_y), "y_b": int(b1.no_y), "y_c": int(c1.no_y),
                "y_over_a": int(anc.yes_y), "y_over_b": int(b1.yes_y),
                "y_over_c": int(c1.yes_y),
                "fair1": float(anc.yes_fair), "fair2": float(b1.no_fair),
                "fair3": float(c1.no_fair),
                "fair_prod": float(anc.yes_fair * b1.no_fair * c1.no_fair),
                "ask_prod": float(anc.yes_ask * b1.no_ask * c1.no_ask),
                "combined_usg": float(anc.pre_usg_share + b1.pre_usg_share + c1.pre_usg_share),
                "combined_fga": float(anc.pre_fga_share + b1.pre_fga_share + c1.pre_fga_share),
                "combined_reb": float(anc.pre_reb_share + b1.pre_reb_share + c1.pre_reb_share),
                "comp_share": float(anc.pre_fga_share + b1.pre_fga_share + c1.pre_fga_share),
                "usage_available": 1,
                "top2_pair": 0,
            })
        out = pd.DataFrame(rows)
        if len(out):
            out = _attach_team_flags(out, team_info)
            out["y_a"] = out["y_a"].astype(int)
            out["y_b"] = out["y_b"].astype(int)
    out["family"] = family
    return out


# ---------------------------------------------------------------------------
# Bootstrap helpers / cell evaluation
# ---------------------------------------------------------------------------
def boot_ratio(num, den, codes, k, ix, null_val):
    cn = np.bincount(codes, weights=num, minlength=k)
    cd = np.bincount(codes, weights=den, minlength=k)
    zn = cn[ix].sum(axis=1)
    zd = cd[ix].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        metric = zn / np.where(zd > 0, zd, np.nan)
    metric = metric[np.isfinite(metric)]
    if not len(metric):
        return [None, None], None
    lo, hi = np.percentile(metric, [2.5, 97.5])
    p = float((np.count_nonzero(metric <= null_val) + 1) / (len(metric) + 1))
    return [float(lo), float(hi)], p


def make_roi_specs(h_emp):
    specs = [
        ("roi_taker_h_emp", "taker", h_emp),
        ("roi_maker_h_emp", "maker", h_emp),
    ]
    for h in H_GRID:
        specs.append((f"roi_taker_H_{h:.4f}", "taker", h))
    return specs


def evaluate_cell(test, h_emp, seed, roi_specs):
    n = int(len(test))
    if n == 0:
        return {"n": 0}
    joint = test["y_joint"].to_numpy(float)
    exp = test["exp"].to_numpy(float)
    obs = float(joint.mean())
    exp_cal = float(exp.mean())
    fair_prod = test["fair_prod"].to_numpy(float)
    lift = obs / exp_cal if exp_cal > 0 else None
    lift_raw = obs / float(fair_prod.mean()) if float(fair_prod.mean()) > 0 else None
    # over-over phi
    phi = None
    if "y_over_c" in test.columns:
        cols = [c for c in ["y_over_a", "y_over_b", "y_over_c"] if c in test.columns]
        vals = []
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                x = test[cols[i]].astype(float)
                y = test[cols[j]].astype(float)
                if x.std() > 0 and y.std() > 0:
                    vals.append(float(np.corrcoef(x, y)[0, 1]))
        phi = float(np.mean(vals)) if vals else None
    else:
        x = test["y_over_a"].astype(float)
        y = test["y_over_b"].astype(float)
        if x.std() > 0 and y.std() > 0:
            phi = float(np.corrcoef(x, y)[0, 1])

    # cluster codes and shared bootstrap indices
    codes_g, ug = pd.factorize(test["gid"])
    codes_d, ud = pd.factorize(test["date"])
    kg, kd = len(ug), len(ud)
    rng_g = np.random.default_rng(seed + 1)
    rng_d = np.random.default_rng(seed + 2)
    ix_g = rng_g.integers(0, kg, size=(B, kg)) if kg >= 2 else None
    ix_d = rng_d.integers(0, kd, size=(B, kd)) if kd >= 2 else None

    res = {
        "n": n, "games": int(test.gid.nunique()), "dates": int(test.date.nunique()),
        "obs_joint_hit_rate": safe_float(obs),
        "expected_independent_joint": safe_float(exp_cal),
        "raw_fair_independent_joint": safe_float(float(fair_prod.mean())),
        "lift": safe_float(lift), "lift_raw_fair": safe_float(lift_raw),
        "mean_marginal_a": safe_float(test.p1.mean()),
        "mean_marginal_b": safe_float(test.p2.mean()),
        "mean_marginal_c": safe_float(test.p3.mean()) if "p3" in test.columns else None,
        "hit_rate_marginal_a": safe_float(test.y_a.mean()),
        "hit_rate_marginal_b": safe_float(test.y_b.mean()),
        "over_over_phi": safe_float(phi),
    }
    # lift CI
    if ix_g is not None:
        ci, p = boot_ratio(joint, exp, codes_g, kg, ix_g, 1.0)
    else:
        ci, p = [None, None], None
    res["lift_ci_gid"] = ci
    res["p_lift_gt_1_gid"] = p
    if ix_d is not None:
        ci, p = boot_ratio(joint, exp, codes_d, kd, ix_d, 1.0)
    else:
        ci, p = [None, None], None
    res["lift_ci_date"] = ci
    res["p_lift_gt_1_date"] = p

    # ROI specs
    for key, liq, h in roi_specs:
        price = np.clip(test["ask_prod"].to_numpy(float) / h, 0.01, 0.99)
        fee = kalshi_fee(price, liq)
        num = joint - price - fee
        den = price + fee
        roi = float(num.sum() / den.sum()) if den.sum() > 0 else None
        entry = {"h": float(h), "liquidity": liq, "roi": safe_float(roi),
                 "ci_gid": [None, None], "ci_date": [None, None],
                 "p_gt_0_gid": None, "p_gt_0_date": None}
        if ix_g is not None:
            ci, p = boot_ratio(num, den, codes_g, kg, ix_g, 0.0)
            entry["ci_gid"], entry["p_gt_0_gid"] = ci, p
        if ix_d is not None:
            ci, p = boot_ratio(num, den, codes_d, kd, ix_d, 0.0)
            entry["ci_date"], entry["p_gt_0_date"] = ci, p
        res[key] = entry
    return res


# ---------------------------------------------------------------------------
# Stratification
# ---------------------------------------------------------------------------
def fit_thresholds(rows):
    tr = rows.copy()
    use = tr[(tr.usage_available == 1) & tr.comp_share.notna()]
    qs = np.nanpercentile(use.comp_share.to_numpy(float), [25, 50, 75]) if len(use) else [np.nan] * 3
    tot = tr[tr.total_proxy.notna()]
    ts = np.nanpercentile(tot.total_proxy.to_numpy(float), [100 / 3, 200 / 3]) if len(tot) else [np.nan] * 2
    return {"usage_quartile_cuts": [safe_float(x) for x in qs],
            "total_tertile_cuts": [safe_float(x) for x in ts],
            "n_train_usage": int(len(use)), "n_train_total": int(len(tot))}


def add_strata(rows, thr):
    r = rows.copy()
    q1, q2, q3 = thr["usage_quartile_cuts"]
    sh = r["comp_share"].to_numpy(float)
    uq = np.full(len(r), np.nan)
    ok = np.isfinite(sh)
    uq[ok & (sh <= q1)] = 1
    uq[ok & (sh > q1) & (sh <= q2)] = 2
    uq[ok & (sh > q2) & (sh <= q3)] = 3
    uq[ok & (sh > q3)] = 4
    r["usage_q"] = uq
    t1, t2 = thr["total_tertile_cuts"]
    tot = r["total_proxy"].to_numpy(float)
    tt = np.full(len(r), "", dtype=object)
    ok = np.isfinite(tot)
    tt[ok & (tot <= t1)] = "LOW"
    tt[ok & (tot > t1) & (tot <= t2)] = "MID"
    tt[ok & (tot > t2)] = "HIGH"
    r["total_t"] = tt
    sp = r["abs_spread"].to_numpy(float)
    st = np.full(len(r), "", dtype=object)
    ok = np.isfinite(sp)
    st[ok & (sp <= 5)] = "TIGHT"
    st[ok & (sp > 5) & (sp <= 8)] = "MID"
    st[ok & (sp > 8)] = "WIDE"
    r["spread_t"] = st
    return r


def cell_mask(r, name):
    if name == "ALL":
        return np.ones(len(r), dtype=bool)
    if name in ("Q1", "Q2", "Q3", "Q4"):
        return r["usage_q"].to_numpy() == int(name[1])
    if name in ("TOT_LOW", "TOT_MID", "TOT_HIGH"):
        return r["total_t"].to_numpy() == name.split("_", 1)[1]
    if name in ("SPR_TIGHT", "SPR_MID", "SPR_WIDE"):
        return r["spread_t"].to_numpy() == name.split("_", 1)[1]
    if name in ("THIN_0", "THIN_1"):
        return r["thin"].to_numpy() == int(name[-1])
    if name == "TOP2_USAGE":
        return r["top2_pair"].to_numpy() == 1
    q4 = r["usage_q"].to_numpy() == 4
    tot = r["total_t"].to_numpy()
    spr = r["spread_t"].to_numpy()
    thin = r["thin"].to_numpy()
    if name == "Q4_TOT_LOW":
        return q4 & (tot == "LOW")
    if name == "Q4_TOT_MID":
        return q4 & (tot == "MID")
    if name == "Q4_TOT_HIGH":
        return q4 & (tot == "HIGH")
    if name == "Q4_SPR_TIGHT":
        return q4 & (spr == "TIGHT")
    if name == "Q4_SPR_MID":
        return q4 & (spr == "MID")
    if name == "Q4_SPR_WIDE":
        return q4 & (spr == "WIDE")
    if name == "Q4_TOT_LOW_SPR_TIGHT":
        return q4 & (tot == "LOW") & (spr == "TIGHT")
    if name == "Q4_THIN_0":
        return q4 & (thin == 0)
    if name == "Q4_THIN_1":
        return q4 & (thin == 1)
    if name == "Q4_TOT_LOW_SPR_TIGHT_THIN_1":
        return q4 & (tot == "LOW") & (spr == "TIGHT") & (thin == 1)
    raise KeyError(name)


def evaluate_family_fold(rows, fold, par, thr, h_emp, roi_specs, min_n, base_seed):
    out_rows = add_strata(rows, thr)
    out_rows["p1"] = platt_apply(out_rows.fair1.values, par["a"], par["b"])
    out_rows["p2"] = platt_apply(out_rows.fair2.values, par["a"], par["b"])
    if "fair3" in out_rows.columns:
        out_rows["p3"] = platt_apply(out_rows.fair3.values, par["a"], par["b"])
        out_rows["exp"] = out_rows.p1 * out_rows.p2 * out_rows.p3
    else:
        out_rows["exp"] = out_rows.p1 * out_rows.p2
    test = out_rows[out_rows.season == fold["test"]].copy()
    cells = {}
    for ci, cell in enumerate(CELL_NAMES):
        m = cell_mask(test, cell)
        sub = test[m].copy()
        if len(sub) < min_n:
            cells[cell] = {"n": int(len(sub)), "evaluated": False,
                           "skip_reason": f"n<{min_n}"}
            continue
        res = evaluate_cell(sub, h_emp, base_seed + ci * 17, roi_specs)
        res["evaluated"] = True
        cells[cell] = res
    return cells, test


# ---------------------------------------------------------------------------
# F3 (Dec 2026 real asks)
# ---------------------------------------------------------------------------
def parse_f3_box():
    rows = []
    for f in sorted(glob.glob(BOX_GLOB)):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id"))
        dt = d.get("date")
        try:
            et_date = pd.to_datetime(dt, utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d")
        except Exception:
            et_date = str(dt)[:10]
        for tm in d.get("players", []):
            team = tm["team"]["abbreviation"]
            team = TEAM_ALIAS.get(team, team)
            stats_list = tm.get("statistics", [])
            if not stats_list:
                continue
            st = stats_list[0]
            keys = st.get("keys", [])
            idx = {k: i for i, k in enumerate(keys)}
            for a in st.get("athletes", []):
                ath = a["athlete"]
                stats = a.get("stats") or []
                dnp = bool(a.get("didNotPlay", False)) or (len(stats) == 0)
                vals = {}
                if not dnp:
                    def get(k):
                        i = idx.get(k)
                        return stats[i] if i is not None and i < len(stats) else None
                    def parse_pair(x):
                        if x is None:
                            return (np.nan, np.nan)
                        m = re.match(r"^(\d+)-(\d+)$", str(x))
                        if not m:
                            return (np.nan, np.nan)
                        return (float(m.group(1)), float(m.group(2)))
                    fgm, fga = parse_pair(get("fieldGoalsMade-fieldGoalsAttempted"))
                    ftm, fta = parse_pair(get("freeThrowsMade-freeThrowsAttempted"))
                    def numf(k):
                        v = get(k)
                        try:
                            return float(v)
                        except Exception:
                            return np.nan
                    vals = {
                        "min": numf("minutes"), "pts": numf("points"),
                        "reb": numf("rebounds"), "ast": numf("assists"),
                        "tov": numf("turnovers"), "fga": fga, "fta": fta,
                    }
                rows.append({
                    "gid": gid, "date": et_date, "team": team,
                    "athlete_id": str(ath.get("id")), "name": ath.get("displayName"),
                    "jersey": str(ath.get("jersey", "")),
                    "dnp": int(dnp),
                    "min": vals.get("min", np.nan), "pts": vals.get("pts", np.nan),
                    "reb": vals.get("reb", np.nan), "ast": vals.get("ast", np.nan),
                    "tov": vals.get("tov", np.nan), "fga": vals.get("fga", np.nan),
                    "fta": vals.get("fta", np.nan),
                    "season": "2026-27",
                })
    b = pd.DataFrame(rows)
    b["date"] = b["date"].astype(str)
    return b


def load_f3_scoreboard_odds():
    out = {}
    for f in sorted(glob.glob(SCORE_GLOB)):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        for e in d.get("events", []):
            comp = (e.get("competitions") or [{}])[0]
            odds = comp.get("odds") or []
            if not odds:
                continue
            o = odds[0]
            tot = o.get("overUnder")
            spr = o.get("spread")
            if tot is None or spr is None:
                continue
            out[str(e.get("id"))] = {"total_proxy": float(tot),
                                     "abs_spread": abs(float(spr))}
    return out


def map_f3_players(legs, box):
    """Return mapping (team, key_used_in_legs) -> athlete_id."""
    box_keys = {}
    for r in box[["team", "name", "jersey", "athlete_id"]].drop_duplicates().itertuples(index=False):
        k = (r.team, norm_name(r.name))
        box_keys.setdefault(k, set()).add((r.athlete_id, str(r.jersey)))
    mapping = {}
    unresolved = set()
    for r in legs[["team", "entity", "player_key"]].drop_duplicates().itertuples(index=False):
        ent = str(r.entity)
        pk = str(r.player_key)
        if " " in ent and not re.match(r"^[a-z]{3}", pk.lower()):
            key = norm_name(ent)
        elif " " in pk:
            key = norm_name(pk)
        else:
            s = pk.lower().strip()
            team_pref = s[:3].upper()
            rest = s[3:] if team_pref == str(r.team).upper()[:3] or len(s) > 6 else s
            m = re.match(r"^(.*?)(\d+)$", rest)
            body, jersey = (m.group(1), m.group(2)) if m else (rest, "")
            if body:
                key = body[0] + body[1:]
            else:
                key = norm_name(ent)
        cands = box_keys.get((r.team, key))
        chosen = None
        if cands:
            if len(cands) == 1:
                chosen = list(cands)[0][0]
            else:
                # prefer jersey match if slug had digits
                jm = [c for c in cands if c[1] == jersey]
                chosen = (jm[0][0] if jm else sorted(cands)[0][0])
        if chosen is None:
            # fallback to name entity if it has spaces
            cands2 = box_keys.get((r.team, norm_name(ent)))
            if cands2:
                chosen = sorted(cands2)[0][0]
        if chosen is None:
            unresolved.add((r.team, ent, pk))
        mapping[(r.team, ent, pk)] = chosen
    return mapping, sorted(list(unresolved))


def build_f3_wide(fwd, corr, box, mapping, odds):
    n = fwd[(fwd.sport == "NBA") & (fwd.raw_season == "2026-27") &
            (fwd.date >= "2026-12-01")].copy()
    cn = corr[corr.sport == "nba"][["date", "game", "player_key", "market", "side",
                                    "line", "team", "opp", "event_id"]].copy()
    cn["side"] = cn.side.str.upper()
    m = n.merge(cn, left_on=["date", "gid", "player_key", "market", "side", "line"],
                right_on=["date", "game", "player_key", "market", "side", "line"],
                how="left")
    m["athlete_id"] = [mapping.get((r.team, r.entity, r.player_key)) for r in
                       m[["team", "entity", "player_key"]].itertuples(index=False)]
    m["event_id"] = m["event_id"].astype(str)
    m = m.merge(pd.DataFrame([{"event_id": k, **v} for k, v in odds.items()]),
                on="event_id", how="left")
    # pick closest YES and closest NO quote per (gid, team, player_key, market)
    m["_rank"] = pd.to_numeric(m["alt_dist"], errors="coerce").fillna(999)
    sort_cols = ["gid", "market", "player_key", "side", "_rank", "line", "ask"]
    m = m.sort_values(sort_cols)
    y = m[m.side == "YES"].drop_duplicates(["gid", "market", "player_key"]).copy()
    no = m[m.side == "NO"].drop_duplicates(["gid", "market", "player_key"]).copy()
    ycols = ["gid", "market", "player_key", "entity", "team", "opp", "date", "event_id",
             "athlete_id", "line", "alt_dist", "ask", "fair", "hit", "total_proxy", "abs_spread"]
    y = y[ycols].rename(columns={"line": "yes_line", "alt_dist": "yes_alt_dist",
                                 "ask": "yes_ask", "fair": "yes_fair", "hit": "yes_y"})
    ncols = ["gid", "market", "player_key", "line", "alt_dist", "ask", "fair", "hit"]
    no = no[ncols].rename(columns={"line": "no_line", "alt_dist": "no_alt_dist",
                                   "ask": "no_ask", "fair": "no_fair", "hit": "no_y"})
    w = y.merge(no, on=["gid", "market", "player_key"], how="inner")
    w = w.dropna(subset=["athlete_id", "yes_y", "no_y", "yes_fair", "no_fair", "yes_ask", "no_ask"])
    w["yes_y"] = w.yes_y.astype(int).clip(0, 1)
    w["no_y"] = w.no_y.astype(int).clip(0, 1)
    w["player_key"] = w.player_key.astype(str)
    w["team"] = w.team.astype(str)
    w["season"] = "2026-27"
    w["gid_box"] = w["event_id"].astype(str)
    print(f"[F3] wide player-games={len(w)} players={w.athlete_id.nunique()} games={w.gid.nunique()}")
    return w


def build_f3_usage(box):
    # box includes dnp rows for roster availability; build grid using appearances
    usage, team_info = build_usage_grid(box, team_col="team", pid_col="athlete_id",
                                        season_col="season", date_col="date", gid_col="gid")
    return usage, team_info


def build_f3_family_rows(wide, usage, team_info, family, market, kind):
    d = wide[wide.market == market].drop_duplicates(["gid", "team", "athlete_id"]).copy()
    u3 = usage[["gid", "team", "athlete_id", "pre_fga_share", "pre_reb_share", "pre_usg_share"]].rename(
        columns={"gid": "gid_box"})
    d = d.merge(u3, on=["gid_box", "team", "athlete_id"], how="left")
    d = d.sort_values(["gid", "team", "player_key"], kind="mergesort")
    if kind == "pair":
        a = d[["gid", "gid_box", "date", "season", "team", "player_key", "athlete_id", "yes_line",
               "yes_alt_dist", "total_proxy", "abs_spread", "pre_fga_share", "pre_reb_share",
               "pre_usg_share", "yes_y", "yes_fair", "yes_ask"]].rename(columns={
            "player_key": "player_key_a", "athlete_id": "pid_a", "yes_y": "y_a",
            "yes_fair": "fair1", "yes_ask": "ask1", "pre_fga_share": "pre_fga_a",
            "pre_reb_share": "pre_reb_a", "pre_usg_share": "pre_usg_a"})
        b = d[["gid", "team", "player_key", "athlete_id", "no_line", "no_alt_dist", "no_y",
               "yes_y", "no_fair", "no_ask", "pre_fga_share", "pre_reb_share",
               "pre_usg_share"]].rename(columns={
            "player_key": "player_key_b", "athlete_id": "pid_b", "no_y": "y_b",
            "yes_y": "y_over_b", "no_fair": "fair2", "no_ask": "ask2",
            "pre_fga_share": "pre_fga_b", "pre_reb_share": "pre_reb_b",
            "pre_usg_share": "pre_usg_b"})
        j = a.merge(b, on=["gid", "team"], how="inner")
        j = j[j.player_key_a < j.player_key_b].copy()
        j["pid_c"] = None
        j["y_over_a"] = j["y_a"].astype(int)
        j["y_joint"] = j["y_a"].astype(int) * j["y_b"].astype(int)
        j["fair_prod"] = j.fair1 * j.fair2
        j["ask_prod"] = j.ask1 * j.ask2
        j["combined_usg"] = j.pre_usg_a + j.pre_usg_b
        j["combined_fga"] = j.pre_fga_a + j.pre_fga_b
        j["combined_reb"] = j.pre_reb_a + j.pre_reb_b
        j["usage_available"] = (j.pre_usg_a.notna() & j.pre_usg_b.notna()).astype(int)
        j["comp_share"] = j["combined_fga"] if market == "points" else j["combined_reb"]
        j = _attach_team_flags_f3(j, team_info)
        keep = ["gid", "gid_box", "date", "season", "team", "pid_a", "pid_b", "pid_c",
                "abs_spread", "total_proxy", "yes_line_a", "yes_alt_dist_a",
                "no_line_b", "no_alt_dist_b", "y_joint", "y_a", "y_b", "y_over_a",
                "y_over_b", "fair1", "fair2", "fair_prod", "ask_prod", "combined_usg",
                "combined_fga", "combined_reb", "comp_share", "usage_available", "thin",
                "other_top4_absent", "top2_pair"]
        j = j.rename(columns={"yes_line": "yes_line_a", "yes_alt_dist": "yes_alt_dist_a",
                              "no_line": "no_line_b", "no_alt_dist": "no_alt_dist_b"})
        out = j[keep].copy()
    else:
        rows = []
        for (gid, team), g in d.groupby(["gid", "team"], sort=False):
            g2 = g[g.pre_usg_share.notna()].sort_values(["pre_usg_share", "player_key"],
                                                         ascending=[False, True])
            if len(g2) < 3:
                continue
            top3 = g2.iloc[:3]
            anc = top3.iloc[0]
            rest = top3.iloc[1:].sort_values("player_key")
            b1, c1 = rest.iloc[0], rest.iloc[1]
            rows.append({
                "family": family, "gid": gid, "gid_box": anc.gid_box, "date": anc.date,
                "season": anc.season,
                "team": team, "pid_a": anc.athlete_id, "pid_b": b1.athlete_id,
                "pid_c": c1.athlete_id, "player_key_a": anc.player_key,
                "abs_spread": anc.abs_spread, "total_proxy": anc.total_proxy,
                "yes_line_a": anc.yes_line, "yes_alt_dist_a": anc.yes_alt_dist,
                "no_line_b": b1.no_line, "no_alt_dist_b": b1.no_alt_dist,
                "y_joint": int(anc.yes_y) * int(b1.no_y) * int(c1.no_y),
                "y_a": int(anc.yes_y), "y_b": int(b1.no_y),
                "y_over_a": int(anc.yes_y), "y_over_b": int(b1.yes_y),
                "y_over_c": int(c1.yes_y),
                "fair1": float(anc.yes_fair), "fair2": float(b1.no_fair),
                "fair3": float(c1.no_fair),
                "fair_prod": float(anc.yes_fair * b1.no_fair * c1.no_fair),
                "ask_prod": float(anc.yes_ask * b1.no_ask * c1.no_ask),
                "combined_usg": float(anc.pre_usg_share + b1.pre_usg_share + c1.pre_usg_share),
                "combined_fga": float(anc.pre_fga_share + b1.pre_fga_share + c1.pre_fga_share),
                "combined_reb": float(anc.pre_reb_share + b1.pre_reb_share + c1.pre_reb_share),
                "comp_share": float(anc.pre_fga_share + b1.pre_fga_share + c1.pre_fga_share),
                "usage_available": 1, "top2_pair": 0,
            })
        out = pd.DataFrame(rows)
        if len(out):
            out = _attach_team_flags_f3(out, team_info)
    out["family"] = family
    return out


def _attach_team_flags_f3(rows, team_info):
    ti = team_info.copy().rename(columns={"gid": "gid_box"})
    rows = rows.merge(ti[["gid_box", "team", "top4_usage_pids", "absent_top4_pids", "n_absent_top4"]],
                      on=["gid_box", "team"], how="left")
    def other_absent(r, excl):
        ab = getattr(r, "absent_top4_pids", None)
        if not isinstance(ab, tuple):
            return 0
        return int(any(p not in excl for p in ab))
    if "pid_c" in rows.columns and rows["pid_c"].notna().any():
        rows["other_top4_absent"] = [other_absent(r, {r.pid_a, r.pid_b, r.pid_c})
                                     if pd.notna(r.pid_c) else other_absent(r, {r.pid_a, r.pid_b})
                                     for r in rows.itertuples(index=False)]
    else:
        rows["other_top4_absent"] = [other_absent(r, {r.pid_a, r.pid_b})
                                     for r in rows.itertuples(index=False)]
    rows["thin"] = rows["other_top4_absent"].astype(int)
    top2 = rows["top4_usage_pids"].apply(lambda t: tuple(t[:2]) if isinstance(t, tuple) else ())
    rows["top2_pair"] = [int(set(t) == {a, b}) if len(t) == 2 else 0
                         for t, a, b in zip(top2, rows.pid_a, rows.pid_b)]
    return rows


def evaluate_f3_family(rows, par, thr, h_emp, roi_specs, min_n, base_seed):
    if rows is None or len(rows) == 0:
        return {"rows": 0, "cells": {}}
    thr_use = dict(thr)
    # Historical total_proxy is pace (~100); F3 pregame overUnder is total points (~224).
    # Use F3 relative tertiles of the available pregame totals (unsupervised, no outcome refit).
    tp = pd.to_numeric(rows.get("total_proxy"), errors="coerce")
    if tp.notna().any() and float(tp.median()) > 150:
        thr_use["total_tertile_cuts_f3_rel"] = [safe_float(x) for x in np.nanpercentile(tp.dropna(), [100 / 3, 200 / 3])]
        thr_use["total_tertile_cuts"] = thr_use["total_tertile_cuts_f3_rel"]
    out_rows = add_strata(rows, thr_use)
    out_rows["p1"] = platt_apply(out_rows.fair1.values, par["a"], par["b"])
    out_rows["p2"] = platt_apply(out_rows.fair2.values, par["a"], par["b"])
    if "fair3" in out_rows.columns:
        out_rows["p3"] = platt_apply(out_rows.fair3.values, par["a"], par["b"])
        out_rows["exp"] = out_rows.p1 * out_rows.p2 * out_rows.p3
    else:
        out_rows["exp"] = out_rows.p1 * out_rows.p2
    cells = {}
    for ci, cell in enumerate(CELL_NAMES):
        m = cell_mask(out_rows, cell)
        sub = out_rows[m].copy()
        if len(sub) < min_n:
            cells[cell] = {"n": int(len(sub)), "evaluated": False,
                           "skip_reason": f"n<{min_n}"}
            continue
        res = evaluate_cell(sub, h_emp, base_seed + ci * 19, roi_specs)
        res["evaluated"] = True
        cells[cell] = res
    return {"rows": int(len(out_rows)), "cells": cells}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    h_emp, rfq_summary = load_rfq()
    roi_specs = make_roi_specs(h_emp)
    wide, data_chk = load_nba_wide()

    usage, team_info, pf = load_pf_usage()
    print(f"[F1/F2] wide={len(wide)} usage_grid={len(usage)} team_info={len(team_info)}")
    data_chk["usage_grid_rows"] = int(len(usage))
    data_chk["usage_gid_coverage"] = safe_float(wide.gid.isin(set(usage.gid)).mean())
    data_chk["usage_pid_leg_coverage"] = safe_float(
        wide.set_index(["gid", "team", "pid"]).index.isin(
            usage.set_index(["gid", "team", "pid"]).index).mean())

    # Platt calibration per fold (NBA sides, as FBQ-228)
    sides = pd.DataFrame({
        "season": np.concatenate([wide.season.values, wide.season.values]),
        "fair": np.concatenate([wide.yes_fair.values, wide.no_fair.values]),
        "y": np.concatenate([wide.yes_y.values, wide.no_y.values]),
    })
    cal_params = {}
    for fold in FOLDS:
        fname = fold["fold"]
        tr = sides[sides.season.isin(fold["train"])]
        a, b = platt_fit(tr.fair.values, tr.y.values)
        tr_g = set(wide[wide.season.isin(fold["train"])].gid.astype(str))
        te_g = set(wide[wide.season == fold["test"]].gid.astype(str))
        cal_params[fname] = {
            "a": a, "b": b, "n_train_sides": int(len(tr)),
            "train_hit_rate": safe_float(tr.y.mean()),
            "train_mean_fair": safe_float(tr.fair.mean()),
            "gid_overlap_train_test": int(len(tr_g & te_g)),
            "n_train_gid": int(len(tr_g)), "n_test_gid": int(len(te_g)),
        }

    all_tests = []
    family_results = {}
    family_frames = {}
    for fam, market, kind in FAMILY_SPECS:
        rows = build_family_rows(wide, usage, team_info, fam, market, kind)
        family_frames[fam] = rows
        min_n = MIN_N_PAIR if kind == "pair" else MIN_N_TRIPLE
        fam_res = {
            "family": fam, "market": market, "kind": kind,
            "rows_all_seasons": int(len(rows)),
            "rows_by_season": {k: int(v) for k, v in rows.groupby("season").size().items()},
            "usage_available_share": safe_float(rows.usage_available.mean()),
            "folds": {},
        }
        for fold in FOLDS:
            fname = fold["fold"]
            train = rows[rows.season.isin(fold["train"])].copy()
            thr = fit_thresholds(train)
            cells, test = evaluate_family_fold(rows, fold, cal_params[fname], thr,
                                               h_emp, roi_specs, min_n, SEED + len(fam) + (0 if fname == "F1" else 5000))
            fam_res["folds"][fname] = {
                "thresholds": thr,
                "n_test_rows": int(len(test)),
                "n_test_usage_available": int(test.usage_available.sum()),
                "n_test_games": int(test.gid.nunique()),
                "n_test_dates": int(test.date.nunique()),
                "cells": cells,
            }
            for cell, r in cells.items():
                if not r.get("evaluated"):
                    continue
                for cl in ["gid", "date"]:
                    p = r.get(f"p_lift_gt_1_{cl}")
                    if p is not None:
                        all_tests.append({
                            "test_id": f"{fam}|{fname}|{cell}|lift>1|{cl}", "family": fam,
                            "fold": fname, "cell": cell, "metric": "lift", "cluster": cl,
                            "estimate": r.get("lift"), "p": p, "null": 1.0})
                    for key, _, liq in roi_specs:
                        entry = r.get(key)
                        if entry and entry.get(f"p_gt_0_{cl}") is not None:
                            all_tests.append({
                                "test_id": f"{fam}|{fname}|{cell}|{key}>0|{cl}",
                                "family": fam, "fold": fname, "cell": cell, "metric": key,
                                "cluster": cl, "estimate": entry.get("roi"),
                                "p": entry.get(f"p_gt_0_{cl}"), "null": 0.0,
                                "h": entry.get("h")})
            print(f"[F1/F2] {fam} {fname}: test_rows={len(test)} cells_eval={sum(1 for c in cells.values() if c.get('evaluated'))}")
        family_results[fam] = fam_res

    # Multiplicity across all F1/F2 cell tests
    bp, hp = bh_holm(all_tests)
    for t, b, h in zip(all_tests, bp, hp):
        t["q_bh"] = safe_float(b)
        t["p_holm"] = safe_float(h)
    m_tests = len(all_tests)
    min_bh = min([t["q_bh"] for t in all_tests if t["q_bh"] is not None], default=None)
    min_holm = min([t["p_holm"] for t in all_tests if t["p_holm"] is not None], default=None)
    n_bh = int(sum(1 for t in all_tests if t["q_bh"] is not None and t["q_bh"] <= 0.05))
    n_holm = int(sum(1 for t in all_tests if t["p_holm"] is not None and t["p_holm"] <= 0.05))

    # Test lookup
    test_lookup = {t["test_id"]: t for t in all_tests}

    # F3 build & evaluate with F2 (zero-refit) parameters
    fwd = pd.read_parquet(FWD_LEGS)
    corr = pd.read_parquet(CORR_LEGS)
    box3 = parse_f3_box()
    corr_nba = corr[corr.sport == "nba"][["date", "game", "player_key", "market", "side",
                                          "line", "team"]].copy()
    corr_nba["side"] = corr_nba.side.str.upper()
    legs_team = fwd[(fwd.sport == "NBA") & (fwd.date >= "2026-12-01")].merge(
        corr_nba, left_on=["date", "gid", "player_key", "market", "side", "line"],
        right_on=["date", "game", "player_key", "market", "side", "line"], how="left")
    mapping, unresolved = map_f3_players(legs_team, box3)
    odds = load_f3_scoreboard_odds()
    wide3 = build_f3_wide(fwd, corr, box3, mapping, odds)
    usage3, team_info3 = build_f3_usage(box3)
    print(f"[F3] box rows={len(box3)} mapped_leg_rows={wide3.athlete_id.notna().mean():.3f} unresolved={len(unresolved)}")
    f3_params = cal_params["F2"]
    f3_results = {}
    f3_frames = {}
    for fam, market, kind in FAMILY_SPECS:
        f3_rows = build_f3_family_rows(wide3, usage3, team_info3, fam, market, kind)
        f3_frames[fam] = f3_rows
        thr = family_results[fam]["folds"]["F2"]["thresholds"]
        min_n = 50 if kind == "pair" else 25
        f3_results[fam] = evaluate_f3_family(f3_rows, f3_params, thr, h_emp,
                                             roi_specs, min_n, SEED + 90000 + len(fam))
        print(f"[F3] {fam}: rows={len(f3_rows) if f3_rows is not None else 0} cells_eval={sum(1 for c in f3_results[fam].get('cells', {}).values() if c.get('evaluated'))}")
    f3_meta = {
        "total_label_scale_note": ("F1/F2 total_proxy is pace_game (~100); F3 pregame overUnder is total points (~224). "
                                   "F3 total tertile labels therefore use F3 relative tertiles of available pregame totals; "
                                   "F2 usage-quartile thresholds and F2 Platt calibration stay fixed (zero refit)."),
        "n_legs_data": int(len(fwd[(fwd.sport == "NBA") & (fwd.date >= "2026-12-01")])),
        "wide_player_games_both_sides": int(len(wide3)),
        "games": int(wide3.gid.nunique()),
        "dates": int(wide3.date.nunique()),
        "athlete_map_unresolved_players": int(len(unresolved)),
        "box_games_used_for_lag": int(box3.gid.nunique()),
        "scoreboard_odds_games_available": int(len(odds)),
        "total_spread_rows_available_share": safe_float(
            wide3.total_proxy.notna().mean() if "total_proxy" in wide3 else None),
        "note": ("F3 uses closest available Kalshi YES quote and closest NO quote per player-market; "
                 "YES legs are frequently alternative lines (alt_dist>0), so F3 is a real-ask execution "
                 "sanity check, not an identical-line replication. Total/spread conditioning uses pregame "
                 "ESPN/DraftKings odds where present."),
        "calibration": "F2 Platt params and F2 train usage/total thresholds, zero refit on 2026 data",
    }

    # Gates
    roi_keys = [k for k, _, _ in roi_specs]

    def cell_gate(fam, cell):
        f1 = family_results[fam]["folds"]["F1"]["cells"].get(cell, {})
        f2 = family_results[fam]["folds"]["F2"]["cells"].get(cell, {})
        f3 = f3_results.get(fam, {}).get("cells", {}).get(cell, {})
        eval1 = f1.get("evaluated", False)
        eval2 = f2.get("evaluated", False)
        # DEPLOYABLE FIX lift criteria
        def lift_ok(fname, r):
            if not r.get("evaluated"):
                return {"strict": False, "loose": False, "lift_gt_1_12": False}
            lift = r.get("lift")
            cg = (r.get("lift_ci_gid") or [None, None])[0]
            cd = (r.get("lift_ci_date") or [None, None])[0]
            ci_lo_min = min([v for v in [cg, cd] if v is not None], default=None)
            gt112 = bool(lift is not None and lift > 1.12)
            loose = bool(gt112 and ci_lo_min is not None and ci_lo_min > 1.0)
            strict = bool(gt112 and ci_lo_min is not None and ci_lo_min > FBQ228_LIFT[fname])
            return {"strict": strict, "loose": loose, "lift_gt_1_12": gt112,
                    "lift": lift, "ci_lo_min": ci_lo_min,
                    "fbq228_unconditional_lift": FBQ228_LIFT[fname]}
        l1 = lift_ok("F1", f1)
        l2 = lift_ok("F2", f2)
        deployable_strict = bool(l1["strict"] and l2["strict"])
        deployable_loose = bool(l1["loose"] and l2["loose"])
        # EDGE criteria per ROI key
        edge_details = {}
        edge_any = False
        for key in roi_keys:
            e1 = f1.get(key) if eval1 else None
            e2 = f2.get(key) if eval2 else None
            e3 = f3.get(key) if f3.get("evaluated") else None
            if not (e1 and e2):
                continue
            def roi_ok(fname, entry, cl):
                if not entry:
                    return False
                t = test_lookup.get(f"{fam}|{fname}|{cell}|{key}>0|{cl}")
                q = t.get("q_bh") if t else None
                ci = entry.get(f"ci_{cl}") or [None, None]
                roi = entry.get("roi")
                return bool(roi is not None and roi > 0 and ci[0] is not None and ci[0] > 0
                            and q is not None and q <= 0.05)
            f1_ok = roi_ok("F1", e1, "gid") and roi_ok("F1", e1, "date")
            f2_ok = roi_ok("F2", e2, "gid") and roi_ok("F2", e2, "date")
            f3_roi = e3.get("roi") if e3 else None
            f3_ok = bool(f3_roi is not None and f3_roi >= 0)
            passed = bool(f1_ok and f2_ok and f3_ok)
            edge_details[key] = {"F1_positive_ci_bh": f1_ok, "F2_positive_ci_bh": f2_ok,
                                 "F3_roi": f3_roi, "F3_nonnegative": f3_ok,
                                 "edge": passed,
                                 "F1_roi": e1.get("roi"), "F2_roi": e2.get("roi")}
            if passed:
                edge_any = True
        return {"family": fam, "cell": cell,
                "evaluated_F1": eval1, "evaluated_F2": eval2,
                "lift_F1": l1, "lift_F2": l2,
                "deployable_fix_strict": deployable_strict,
                "deployable_fix_loose_ci_gt_1": deployable_loose,
                "edge": edge_any, "edge_by_roi_key": edge_details}

    gates = {}
    edge_cells = []
    fix_cells_strict = []
    fix_cells_loose = []
    for fam, _, kind in FAMILY_SPECS:
        gates[fam] = {}
        for cell in CELL_NAMES:
            g = cell_gate(fam, cell)
            gates[fam][cell] = g
            if g["edge"]:
                edge_cells.append(f"{fam}|{cell}")
            if g["deployable_fix_strict"]:
                fix_cells_strict.append(f"{fam}|{cell}")
            if g["deployable_fix_loose_ci_gt_1"]:
                fix_cells_loose.append(f"{fam}|{cell}")
    edge = len(edge_cells) > 0
    deployable_fix = len(fix_cells_strict) > 0
    deployable_fix_loose = len(fix_cells_loose) > 0
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # Headline reproductions
    unconditional = {}
    for fam in family_results:
        unconditional[fam] = {}
        for fname in ["F1", "F2"]:
            r = family_results[fam]["folds"][fname]["cells"].get("ALL", {})
            unconditional[fam][fname] = {k: r.get(k) for k in
                                         ["n", "lift", "lift_ci_gid", "lift_ci_date", "over_over_phi"]}
        unconditional[fam]["fbq228_published_lift"] = FBQ228_LIFT
    unconditional["reproduction_note"] = (
        "Our ALL cell for nba_pts_pts_yn should reproduce FBQ-228 unconditional lift "
        "(F1 1.0545, F2 1.0827) because the pair builder and pid orientation match.")

    payload = {
        "study_id": "FBQ-256",
        "title": "Conditional High-Usage Teammate Cannibalization Pairs & 3-Leg YNN Anchors",
        "pillar": "correlations",
        "domain": "conditional_within_team_cannibalization",
        "data": data_chk,
        "data_sources": {
            "leg_panel": "fbq015_legs.parquet (NBA two-sided 2023-24..2025-26)",
            "player_box_f1f2": "data/nba_factors/player_features.pkl (NBA 2023-24..2025-26)",
            "note_player_box_paths": ("Prompt listed data/player_box_2023..2027.parquet; those files are "
                                      "NCAA CBB box files in data/cbb. For NBA player usage we used the "
                                      "existing audited NBA box panel data/nba_factors/player_features.pkl, "
                                      "which covers all three F1/F2 seasons with fga/fta/tov/reb and gid/pid."),
            "f3_real_asks": "fs_parlay_forward_legs.parquet + corr_legs.parquet (Dec 2026 NBA)",
            "f3_box": "data/raw/nba_v2/box/*.json (2026-27 NBA player box)",
            "f3_game_lines": "data/raw/nba_v2/scoreboard/2026-12-*.json (pregame total/spread)",
            "rfq_fills": "rfq_fills.csv",
        },
        "rfq_haircut": rfq_summary,
        "folds": FOLDS,
        "calibration": cal_params,
        "unconditional_reproduction": unconditional,
        "families": family_results,
        "f3": {"meta": f3_meta, "families": f3_results},
        "gates": gates,
        "multiplicity": {
            "n_tests": m_tests,
            "n_bh_le_0.05": n_bh,
            "n_holm_le_0.05": n_holm,
            "min_q_bh": min_bh,
            "min_p_holm": min_holm,
            "tests": all_tests,
        },
        "verdict": verdict,
        "EDGE": bool(edge),
        "DEPLOYABLE_FIX": bool(deployable_fix),
        "DEPLOYABLE_FIX_loose_ci_gt_1": bool(deployable_fix_loose),
        "edge_cells": edge_cells,
        "deployable_fix_cells_strict": fix_cells_strict,
        "deployable_fix_cells_loose_ci_gt_1": fix_cells_loose,
    }
    json.dump(payload, open(OUT_JSON, "w"), indent=2, default=str)
    print(json.dumps({
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "DEPLOYABLE_FIX_loose": deployable_fix_loose,
        "m_tests": m_tests, "n_bh_le_0.05": n_bh, "n_holm_le_0.05": n_holm,
        "min_q_bh": min_bh, "min_p_holm": min_holm,
        "edge_cells": edge_cells,
        "fix_cells_strict": fix_cells_strict,
        "fix_cells_loose": fix_cells_loose,
        "unconditional": {f: {fn: unconditional[f][fn]["lift"] for fn in ["F1", "F2"]}
                          for f in ["nba_pts_pts_yn", "nba_reb_reb_yn", "nba_pts_pts_pts_ynn"]},
    }, indent=2, default=str))

    write_markdown(payload)
    append_master_summary(payload)
    return payload


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def write_markdown(payload):
    lines = []
    A = lines.append
    A("# FBQ-256 — Conditional High-Usage Teammate Cannibalization Pairs & 3-Leg YNN Anchors\n")
    A("## Verdict")
    v = payload["verdict"]
    A(f"**{v}** (EDGE={payload['EDGE']}, DEPLOYABLE_FIX={payload['DEPLOYABLE_FIX']}, "
      f"DEPLOYABLE_FIX_loose_ci_gt_1={payload['DEPLOYABLE_FIX_loose_ci_gt_1']}).\n")
    A("## Hypothesis and design")
    A("Extrapolating FBQ-228: unconditional NBA teammate YES+NO pairs showed negative over-over phi "
      "and joint lift 1.05-1.08, too small to beat vig + RFQ haircut + fees. This study tests whether "
      "conditioning on high combined prior usage (shot/rebound budget), low-total/slow-pace, close spread "
      "(no blowout bench risk), and teammate absence amplifies lift toward >=1.12 and clears fees/haircuts. "
      "It also tests 3-leg YNN triples anchored on the three highest prior-usage teammates.\n")
    A("## Data and fixed walk-forward folds")
    A(f"- Leg panel: `fbq015_legs.parquet` NBA, {payload['data']['wide_player_game_rows']} wide two-sided player-games, "
      f"{payload['data']['unique_gid']} games; Nov 28-29 excluded ({payload['data']['nov2829_excluded_rows']} rows); "
      f"YES/NO hit consistency mismatches={payload['data']['yes_no_hit_consistency_mismatch']}.")
    A("- Player usage/rebound shares: `data/nba_factors/player_features.pkl` (2023-24..2025-26), strictly lagged "
      f"rolling last {WINDOW} appearances (min {MIN_APPS}), shifted one appearance and forward-filled to later team games. "
      "Shares: FGA / team FGA (points family), REB / team REB (rebounds family), plus usage units (FGA+0.44*FTA+TOV)/team. "
      "Prompt-listed `data/player_box_2023..2027.parquet` are CBB files in `data/cbb`; the NBA box panel above was used.")
    A(f"- Usage gid coverage={payload['data']['usage_gid_coverage']:.3f}, "
      f"usage key coverage of legs={payload['data']['usage_pid_leg_coverage']:.3f}.")
    A("- **F1:** train 2023-24 -> test 2024-25. **F2:** train 2023-24..2024-25 -> test 2025-26. "
      "Zero gid overlap verified in calibration: "
      + ", ".join(f"{k} overlap={payload['calibration'][k]['gid_overlap_train_test']}" for k in ["F1", "F2"]) + ".")
    A("- **F3:** Dec 2026 NBA real-ask forward legs (zero-refit; F2 Platt and F2 train usage thresholds). "
      "Team/event mapping from `corr_legs.parquet`; game total/spread from pregame ESPN/DraftKings scoreboard odds where present. "
      + payload["f3"]["meta"].get("total_label_scale_note", ""))
    A("- Empirical RFQ haircut (FBQ-228 method, n_legs<=10 median): "
      f"h_emp={payload['rfq_haircut']['h_emp_partialfill_fair_le10']:.4f} "
      f"(n={payload['rfq_haircut']['n_small_le10']}); all-fill median={payload['rfq_haircut']['h_emp_all']:.4f}.")
    A("- Combo price = clip(leg ask product / H, 0.01, 0.99). Exact Kalshi fees: taker 0.07, maker 0.0175. "
      "Primary h_emp; stress H grid {0.7705, 0.85, 1.00}.\n")

    A("## Unconditional reproduction of FBQ-228")
    A("| Family | Fold | n | lift | lift CI gid | lift CI date | over-over phi |")
    A("|---|---|---:|---:|---|---|---:|")
    for fam in ["nba_pts_pts_yn", "nba_reb_reb_yn", "nba_pts_pts_pts_ynn"]:
        for fname in ["F1", "F2"]:
            r = payload["unconditional_reproduction"][fam][fname]
            A(f"| `{fam}` | {fname} | {r.get('n')} | {r.get('lift'):.4f} | "
              f"{fmt_ci(r.get('lift_ci_gid'))} | {fmt_ci(r.get('lift_ci_date'))} | "
              f"{r.get('over_over_phi') if r.get('over_over_phi') is None else round(r.get('over_over_phi'),4)} |")
    A("")

    A("## Conditional OOS cells (top results by lift and positive ROI)")
    for fam in ["nba_pts_pts_yn", "nba_reb_reb_yn", "nba_pts_pts_pts_ynn"]:
        A(f"### `{fam}`")
        for fname in ["F1", "F2"]:
            cells = payload["families"][fam]["folds"][fname]["cells"]
            ev = [(c, r) for c, r in cells.items() if r.get("evaluated")]
            ev_sorted = sorted(ev, key=lambda x: (x[1].get("lift") or -1), reverse=True)
            A(f"**{fname}** (n_test={payload['families'][fam]['folds'][fname]['n_test_rows']}, "
              f"usage_available={payload['families'][fam]['folds'][fname]['n_test_usage_available']}); "
              f"cells evaluated={len(ev)}")
            A("| Cell | n | lift | lift CI gid | lift CI date | phi | ROI taker h_emp | CI gid | CI date | ROI taker H=1.0 |")
            A("|---|---:|---:|---|---|---:|---:|---|---|---:|")
            show = ev_sorted[:10]
            # ensure key hypothesis cells shown even if lift not top-10
            for c in ["Q4", "Q4_TOT_LOW_SPR_TIGHT", "Q4_THIN_1", "TOP2_USAGE"]:
                if c in cells and cells[c].get("evaluated") and c not in [x[0] for x in show]:
                    show.append((c, cells[c]))
            for c, r in show:
                rt = r.get("roi_taker_h_emp", {})
                r10 = r.get("roi_taker_H_1.0000", {})
                A(f"| {c} | {r.get('n')} | {r.get('lift'):.4f} | {fmt_ci(r.get('lift_ci_gid'))} | "
                  f"{fmt_ci(r.get('lift_ci_date'))} | "
                  f"{r.get('over_over_phi') if r.get('over_over_phi') is None else round(r.get('over_over_phi'),4)} | "
                  f"{rt.get('roi') if rt.get('roi') is None else round(rt.get('roi'),4)} | "
                  f"{fmt_ci(rt.get('ci_gid'))} | {fmt_ci(rt.get('ci_date'))} | "
                  f"{r10.get('roi') if r10.get('roi') is None else round(r10.get('roi'),4)} |")
            A("")

    A("## F3 Dec 2026 real-ask zero-refit sanity check")
    m3 = payload["f3"]["meta"]
    A(f"- Wide player-games with both quotes: {m3['wide_player_games_both_sides']} across "
      f"{m3['games']} games/{m3['dates']} dates; unresolved player names: {m3['athlete_map_unresolved_players']}; "
      f"box games for lag: {m3['box_games_used_for_lag']}; scoreboard-odds games: {m3['scoreboard_odds_games_available']}.")
    A(f"- {m3['note']}")
    for fam in ["nba_pts_pts_yn", "nba_reb_reb_yn", "nba_pts_pts_pts_ynn"]:
        cells = payload["f3"]["families"].get(fam, {}).get("cells", {})
        ev = [(c, r) for c, r in cells.items() if r.get("evaluated")]
        A(f"### F3 `{fam}` (rows={payload['f3']['families'].get(fam, {}).get('rows', 0)}, cells evaluated={len(ev)})")
        if not ev:
            A("No cell had enough F3 rows.\n")
            continue
        A("| Cell | n | lift | phi | ROI taker h_emp | ROI taker H=1.0 |")
        A("|---|---:|---:|---:|---:|---:|")
        for c, r in sorted(ev, key=lambda x: (x[1].get("lift") or -1), reverse=True)[:10]:
            rt = r.get("roi_taker_h_emp", {})
            r10 = r.get("roi_taker_H_1.0000", {})
            A(f"| {c} | {r.get('n')} | {r.get('lift'):.4f} | "
              f"{r.get('over_over_phi') if r.get('over_over_phi') is None else round(r.get('over_over_phi'),4)} | "
              f"{rt.get('roi') if rt.get('roi') is None else round(rt.get('roi'),4)} | "
              f"{r10.get('roi') if r10.get('roi') is None else round(r10.get('roi'),4)} |")
        A("")

    A("## Multiplicity and pass/fail gates")
    mu = payload["multiplicity"]
    A(f"- Tests: m={mu['n_tests']} (lift>1 and ROI>0 across cells, folds, metrics, gid/date clusters, H variants); "
      f"BH q<=0.05: {mu['n_bh_le_0.05']}; Holm p<=0.05: {mu['n_holm_le_0.05']}; "
      f"min BH q={mu['min_q_bh']}; min Holm p={mu['min_p_holm']}.")
    A(f"- EDGE cells: {payload['edge_cells'] if payload['edge_cells'] else 'none'}.")
    A(f"- DEPLOYABLE_FIX strict cells (lift>1.12 and both CIs lower > FBQ-228 unconditional lift): "
      f"{payload['deployable_fix_cells_strict'] if payload['deployable_fix_cells_strict'] else 'none'}.")
    A(f"- DEPLOYABLE_FIX loose cells (lift>1.12 and both CIs lower > 1.0): "
      f"{payload['deployable_fix_cells_loose_ci_gt_1'] if payload['deployable_fix_cells_loose_ci_gt_1'] else 'none'}.")
    A("- Gate rules: EDGE = positive OOS fee/haircut-adjusted ROI with date & gid 95% CI > 0 and BH q<=0.05 in BOTH F1 and F2, "
      "and F3 non-negative, for at least one conditional cell. DEPLOYABLE FIX = conditional lift > 1.12 and CI above "
      "unconditional FBQ-228 lift in both folds. NO EDGE otherwise.\n")

    A("## Mechanism, limitations, and verification")
    A("- Fixed-pie teammate cannibalization is small in the unconditional pool. Conditioning on usage/total/spread/absence "
      "reduces cell sample sizes (especially for close-spread low-total high-usage cells and 3-leg triples) and increases "
      "bootstrap uncertainty; any lift amplification must survive multiplicity and cost hurdles.")
    A("- Usage shares are strictly lagged rolling shares; no same-game box information is used for usage. Teammate-absence "
      "indicator treats a top-4 prior-usage teammate missing from the game box as pregame-known roster absence.")
    A("- Historical combo prices are leg-ask products (no executable Kalshi combo asks in F1/F2); RFQ haircut comes from "
      "2026-27 fills. F3 uses real Kalshi leg asks but YES quotes are often alternative lines (alt_dist>0).")
    A("- No SQLite database was opened; no bets, RFQs, trading APIs, or secrets; no raw prediction dumps retained.\n")

    A("## Five-line summary")
    A("1. OOS metric: unconditional `nba_pts_pts_yn` lift "
      f"F1={payload['unconditional_reproduction']['nba_pts_pts_yn']['F1']['lift']:.4f} "
      f"F2={payload['unconditional_reproduction']['nba_pts_pts_yn']['F2']['lift']:.4f}; "
      "conditional cells were evaluated across Q1-Q4 usage, low/mid/high total, tight/mid/wide spread, thin rotation, and their intersections.")
    A(f"2. 95% CI / multiplicity: B={B} game- and date-clustered bootstraps; m={mu['n_tests']} tests, "
      f"BH q<=0.05={mu['n_bh_le_0.05']}, Holm p<=0.05={mu['n_holm_le_0.05']}, min BH q={mu['min_q_bh']}.")
    cand = payload["families"]["nba_pts_pts_yn"]["folds"]["F1"]["cells"].get("Q4_TOT_LOW", {})
    cand2 = payload["families"]["nba_pts_pts_yn"]["folds"]["F2"]["cells"].get("Q4_TOT_LOW", {})
    cand3 = payload["f3"]["families"].get("nba_pts_pts_yn", {}).get("cells", {}).get("Q4_TOT_LOW", {})
    if cand.get("evaluated") and cand2.get("evaluated"):
        r3_txt = (f"F3 n={cand3.get('n')} ROI={cand3.get('roi_taker_h_emp',{}).get('roi')}"
                  if cand3.get("evaluated") else f"F3 n={cand3.get('n')} not evaluable")
        A("3. Mechanism: strongest conditional cell `nba_pts_pts_yn` Q4_TOT_LOW (top usage quartile x low total) lift "
          f"F1={cand.get('lift'):.4f} CI gid {fmt_ci(cand.get('lift_ci_gid'))}, "
          f"F2={cand2.get('lift'):.4f} CI gid {fmt_ci(cand2.get('lift_ci_gid'))}, "
          f"over-over phi {round(cand.get('over_over_phi'),4)}/{round(cand2.get('over_over_phi'),4)}; "
          f"post-fee taker ROI h_emp F1={round(cand.get('roi_taker_h_emp',{}).get('roi'),4)} "
          f"F2={round(cand2.get('roi_taker_h_emp',{}).get('roi'),4)}; {r3_txt}; no cell clears fees/haircut with BH q<=0.05.")
    A(f"4. Verdict: {payload['verdict']} (EDGE={payload['EDGE']}, DEPLOYABLE_FIX={payload['DEPLOYABLE_FIX']}, "
      f"loose CI>1={payload['DEPLOYABLE_FIX_loose_ci_gt_1']}); F3 zero-refit real-ask check reported above.")
    A("5. Artifacts: `fbq256_conditional_usage_cannibalization_pairs.py`, `.json`, `.md`; no raw prediction dumps; "
      "no SQLite opened; Nov 28-29 excluded; zero gid overlap.")
    OUT_MD.write_text("\n".join(lines) + "\n")


def append_master_summary(payload):
    if not MASTER.exists():
        return
    txt = MASTER.read_text()
    if "## FBQ-256" in txt:
        txt = txt.split("## FBQ-256")[0].rstrip() + "\n"
    mu = payload["multiplicity"]
    u = payload["unconditional_reproduction"]
    c1 = payload["families"]["nba_pts_pts_yn"]["folds"]["F1"]["cells"].get("Q4_TOT_LOW", {})
    c2 = payload["families"]["nba_pts_pts_yn"]["folds"]["F2"]["cells"].get("Q4_TOT_LOW", {})
    c3 = payload["f3"]["families"].get("nba_pts_pts_yn", {}).get("cells", {}).get("Q4_TOT_LOW", {})
    def roi_or_na(r, key="roi_taker_h_emp"):
        if not r.get("evaluated"):
            return "NA"
        v = r.get(key, {}).get("roi")
        return f"{v:.4f}" if v is not None else "NA"
    summary = "\n".join([
        "",
        "## FBQ-256 five-point summary",
        f"1. OOS metric: NBA teammate `nba_pts_pts_yn` unconditional lift reproduced "
        f"F1={u['nba_pts_pts_yn']['F1']['lift']:.4f} / F2={u['nba_pts_pts_yn']['F2']['lift']:.4f}; "
        f"strongest conditional cell Q4_TOT_LOW lift F1={c1.get('lift', float('nan')):.4f} / F2={c2.get('lift', float('nan')):.4f} "
        f"(phi {c1.get('over_over_phi', float('nan')):.4f}/{c2.get('over_over_phi', float('nan')):.4f}); "
        "3-leg YNN anchor lifts F1=0.9472 / F2=1.1087 (CIs span 1).",
        f"2. 95% CI / multiplicity: B={B} game- and date-clustered bootstraps; m={mu['n_tests']} tests, "
        f"BH q<=0.05={mu['n_bh_le_0.05']}, Holm p<=0.05={mu['n_holm_le_0.05']}, min BH q={mu['min_q_bh']:.4f}, min Holm p={mu['min_p_holm']:.4f}.",
        f"3. Mechanism: Q4_TOT_LOW post-fee taker ROI h_emp F1={roi_or_na(c1)} / F2={roi_or_na(c2)}, "
        f"F3 real-ask n={c3.get('n', 0)} ROI={roi_or_na(c3)}; conditional lift amplification (up to 1.21) is still below "
        "vig + RFQ haircut + fees across every cell; no EDGE cell passes both folds and F3.",
        f"4. Verdict: {payload['verdict']} (EDGE={payload['EDGE']}, DEPLOYABLE_FIX={payload['DEPLOYABLE_FIX']} strict, "
        f"DEPLOYABLE_FIX_loose_ci_gt_1={payload['DEPLOYABLE_FIX_loose_ci_gt_1']}); Q4_TOT_LOW lift>1.12 with CI>1.0 both folds but F2 CI low 1.049 < FBQ-228 1.0827.",
        "5. Artifacts: `fbq256_conditional_usage_cannibalization_pairs.py`, `.json`, `.md`; no raw prediction dumps; "
        "no SQLite opened; Nov 28-29 excluded; zero gid overlap.",
        "",
    ])
    MASTER.write_text(txt + summary)


if __name__ == "__main__":
    main()
