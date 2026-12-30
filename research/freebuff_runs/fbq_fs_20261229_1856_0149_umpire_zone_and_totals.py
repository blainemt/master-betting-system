#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0149: MLB umpire strike-zone/total tendencies vs pregame totals.

Research only.  Derived parquet inputs only (no SQLite, no network, no live model
code).  Fit/evaluation data are all seasons <= 2026-09-27 (<= 2026-12-26).

New angle vs prior related studies:
  - 0005/0029 tested six raw scalar zone/outcome rates.
  - 0077 tested four replay-geometry features (difficulty-adjusted close residual,
    top/bottom and left/right edge bias, missed true-strike rate).
This run tests FIVE new prior-only features:
  1. ump_total_resid_market     shrunk prior average of (total_runs - consensus_total)
                                over an umpire's previous market-covered games.
  2. ump_total_resid_recent_diff recent (last 30 market games) shrunk residual mean
                                minus career shrunk residual mean (umpire momentum).
  3. ump_total_resid_causal     shrunk prior average of (total_runs - causal expected
                                total) over all previous games (available in 2026).
  4. ump_platoon_cs_bias        prior close-call difficulty-adjusted called-strike
                                residual for LHB minus RHB.
  5. ump_edge_gradient          prior close-call residual on deep-close takes
                                (1.0 < |d_in| <= 2.0 in) minus near-edge takes
                                (|d_in| <= 1.0 in): zone boundary steepness.
All features for a game use strictly earlier ET slate dates only; state updates
only AFTER each date.

Pregame market baseline: real multi-book SBR consensus closing total and real-vig
consensus_p_over (games_panel.parquet, 2023-2025; 2025 through 2025-08-16).
2026 has no local MLB total market -> outcome-only baseline fold (F3).

Near-miss and inverse-side checks: signed near-miss (just-over=+1, just-under=-1)
hi-minus-lo train-tercile difference, near-miss frequency difference, line-strata
(low<=8.0 vs high>8.0) signed near-miss, and signal/inverse ROI at real matched-
line mean book odds and best book odds.
"""
import json
import os
import warnings
from collections import deque

import numpy as np
import pandas as pd
from scipy.stats import norm

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
FR = ROOT + "/research/freebuff_runs"
STUDY = "FBQ-FS-20261229-1856-0149"
IN_ENV = os.environ.get("AGENT37_INPUT_DIR")
OUT_ENV = os.environ.get("AGENT37_OUTPUT_DIR")
WORK = FR + "/fbq_fs_20261229_1856_0149_work"
OUT = OUT_ENV or WORK
os.makedirs(OUT, exist_ok=True)


def input_path(rel):
    """Resolve an input under AGENT37_INPUT_DIR (flat or nested) or local FR tree."""
    if IN_ENV:
        direct = os.path.join(IN_ENV, rel)
        if os.path.exists(direct):
            return direct
        base = os.path.basename(rel)
        for root, _, files in os.walk(IN_ENV):
            if base in files:
                return os.path.join(root, base)
        raise FileNotFoundError(f"missing input {rel} under {IN_ENV}")
    return os.path.join(FR, rel)


SEASONS = [2023, 2024, 2025, 2026]
MAX_DATE = "2026-12-26"
SEED = 20261229
B_BOOT = 1000

FEATURES = [
    "ump_total_resid_market",
    "ump_total_resid_recent_diff",
    "ump_total_resid_causal",
    "ump_platoon_cs_bias",
    "ump_edge_gradient",
]
CONTEXT_FEATURES = ["ctx_close_cs_rate"]

# Pre-specified constants (domain priors; no test-season tuning).
M_TOTAL = 40.0       # shrinkage for career market/causal total residual
M_RECENT = 15.0      # shrinkage for recent-vs-career residual difference
RECENT_WINDOW = 30   # recent market games
M_BIN = 200.0        # league d_in-bin calibration shrinkage toward 0.50
M_SIDE = 75.0        # per-side (L/R) residual shrinkage toward 0
M_GRAD = 150.0       # per-region (near/deep) residual shrinkage toward 0
M_CTX = 150.0        # context close CS rate shrinkage
M0_CLOSE = 2000.0
P_CTX_CLOSE0 = 0.50

rng_global = np.random.default_rng(SEED)


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    qs = np.minimum.accumulate(ranked[::-1])[::-1]
    qq = np.clip(qs, 0.0, 1.0)
    out = np.empty(m)
    out[order] = qq
    q[ok] = out
    return q


def holm_adj(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    adj = np.empty(m)
    running = 0.0
    for i, idx in enumerate(order):
        running = max(running, min(1.0, (m - i) * pv[idx]))
        adj[idx] = running
    q[ok] = adj
    return q


def boot_stat(per_date, idx, stat="mean"):
    """per_date: (n_dates, k) sufficient stats; idx: (B, n_dates) resample indices."""
    arr = np.asarray(per_date, dtype=float)
    samp = arr[idx].sum(axis=1)
    if stat == "mean":
        n = samp[:, 1]
        out = np.where(n > 0, samp[:, 0] / np.where(n > 0, n, 1.0), np.nan)
    elif stat == "slope":
        sz, sy, szy, sz2, n = samp[:, 0], samp[:, 1], samp[:, 2], samp[:, 3], samp[:, 4]
        with np.errstate(divide="ignore", invalid="ignore"):
            den = sz2 - sz * sz / np.where(n > 0, n, np.nan)
            num = szy - sz * sy / np.where(n > 0, n, np.nan)
            out = np.where((n > 2) & (den > 1e-12), num / den, np.nan)
    elif stat == "diff":
        shi, nhi, slo, nlo = samp[:, 0], samp[:, 1], samp[:, 2], samp[:, 3]
        with np.errstate(divide="ignore", invalid="ignore"):
            mhi = np.where(nhi > 0, shi / np.where(nhi > 0, nhi, 1.0), np.nan)
            mlo = np.where(nlo > 0, slo / np.where(nlo > 0, nlo, 1.0), np.nan)
            out = mhi - mlo
    else:
        raise ValueError(stat)
    return out


def boot_summary(obs, bs):
    bs = np.asarray(bs, dtype=float)
    bs = bs[np.isfinite(bs)]
    if len(bs) < 10 or obs is None or not np.isfinite(obs):
        return {"ci_low": None, "ci_high": None, "p": None, "boot_sd": None}
    lo, hi = np.percentile(bs, [2.5, 97.5])
    B = len(bs)
    p = 2.0 * min((np.sum(bs <= 0.0) + 1.0) / (B + 1.0),
                  (np.sum(bs >= 0.0) + 1.0) / (B + 1.0))
    p = min(1.0, float(p))
    return {"ci_low": float(lo), "ci_high": float(hi), "p": p, "boot_sd": float(np.std(bs))}


def make_date_sums(df, date_col, cols):
    g = df.groupby(date_col, sort=True)[cols].sum()
    return list(g.index), g.to_numpy(dtype=float)


# ---------------------------------------------------------------------------
# 1) Games (all 4 seasons) + panel scores
# ---------------------------------------------------------------------------
games_list = []
for s in SEASONS:
    g = pd.read_parquet(
        input_path(f"games_{s}.parquet"),
        columns=[
            "game_pk", "official_date", "venue_id", "away_id", "home_id",
            "away_score", "home_score", "hp_ump_id", "hp_ump",
        ],
    )
    g["season"] = s
    games_list.append(g)
games = pd.concat(games_list, ignore_index=True)
games["slate_date"] = games["official_date"].astype(str)
_panel_scores = pd.read_parquet(
    input_path("games_panel.parquet"),
    columns=["game_pk", "home_score", "away_score", "settled"],
).rename(columns={"home_score": "home_score_panel", "away_score": "away_score_panel",
                  "settled": "settled_panel"})
games = games.merge(_panel_scores, on="game_pk", how="left")
games["home_score"] = games["home_score"].fillna(games["home_score_panel"])
games["away_score"] = games["away_score"].fillna(games["away_score_panel"])
games = games.drop(columns=["home_score_panel", "away_score_panel"])
games["total_runs"] = games["away_score"] + games["home_score"]
games = games.sort_values(["slate_date", "game_pk"]).reset_index(drop=True)
games = games[games["slate_date"] <= MAX_DATE].copy()
assert games["game_pk"].is_unique

# ---------------------------------------------------------------------------
# 2) Causal expected-total baseline (team off/def + park, prior dates only)
# ---------------------------------------------------------------------------
L0_TEAM_RPG = 4.4
M0_LEAGUE = 500.0
M_TEAM = 40.0
M_PARK = 100.0
bank = {
    "league_runs": 0.0, "league_games": 0.0,
    "team_scored": {}, "team_allowed": {}, "team_games": {},
    "venue_runs": {}, "venue_games": {},
}
exp_rows = []
for date, grp in games.groupby("slate_date", sort=True):
    lg_games = bank["league_games"]
    lg_runs = bank["league_runs"]
    league_avg = (lg_runs + M0_LEAGUE * 2 * L0_TEAM_RPG) / (2 * (lg_games + M0_LEAGUE))
    for _, r in grp.iterrows():
        th, ta, v = r["home_id"], r["away_id"], r["venue_id"]
        ng_h = bank["team_games"].get(th, 0.0)
        ng_a = bank["team_games"].get(ta, 0.0)
        off_h = ((bank["team_scored"].get(th, 0.0) + M_TEAM * league_avg) / (ng_h + M_TEAM)) - league_avg
        off_a = ((bank["team_scored"].get(ta, 0.0) + M_TEAM * league_avg) / (ng_a + M_TEAM)) - league_avg
        def_h = ((bank["team_allowed"].get(th, 0.0) + M_TEAM * league_avg) / (ng_h + M_TEAM)) - league_avg
        def_a = ((bank["team_allowed"].get(ta, 0.0) + M_TEAM * league_avg) / (ng_a + M_TEAM)) - league_avg
        nv = bank["venue_games"].get(v, 0.0)
        park_adj = ((bank["venue_runs"].get(v, 0.0) + M_PARK * 2 * league_avg) / (nv + M_PARK)) - 2 * league_avg
        exp_total = 2 * league_avg + off_h + off_a + def_h + def_a + park_adj
        exp_rows.append((r["game_pk"], exp_total))
    for _, r in grp.iterrows():
        th, ta, v = r["home_id"], r["away_id"], r["venue_id"]
        if pd.notna(r["home_score"]) and pd.notna(r["away_score"]):
            hs, as_ = float(r["home_score"]), float(r["away_score"])
            bank["league_runs"] += hs + as_
            bank["league_games"] += 1.0
            for tm, sc, al in ((th, hs, as_), (ta, as_, hs)):
                bank["team_scored"][tm] = bank["team_scored"].get(tm, 0.0) + sc
                bank["team_allowed"][tm] = bank["team_allowed"].get(tm, 0.0) + al
                bank["team_games"][tm] = bank["team_games"].get(tm, 0.0) + 1.0
            bank["venue_runs"][v] = bank["venue_runs"].get(v, 0.0) + hs + as_
            bank["venue_games"][v] = bank["venue_games"].get(v, 0.0) + 1.0

exp_df = pd.DataFrame(exp_rows, columns=["game_pk", "exp_total_base"])
games = games.merge(exp_df, on="game_pk", how="left")
games["resid_outcome"] = games["total_runs"] - games["exp_total_base"]

# ---------------------------------------------------------------------------
# 3) Market panel (SBR real multi-book consensus totals) + real book odds
# ---------------------------------------------------------------------------
panel = pd.read_parquet(input_path("games_panel.parquet"))
books = ["betmgm", "fanduel", "caesars", "bet365", "draftkings", "bet_rivers_ny"]
over_cols = [b + "_over" for b in books]
under_cols = [b + "_under" for b in books]
for c in over_cols + under_cols:
    if c not in panel.columns:
        panel[c] = np.nan
for b in books:
    eq = panel[b + "_total"].sub(panel["consensus_total"]).abs() <= 1e-9
    panel[b + "_over"] = panel[b + "_over"].where(eq)
    panel[b + "_under"] = panel[b + "_under"].where(eq)
panel["over_odds_mean"] = panel[over_cols].mean(axis=1, skipna=True)
panel["under_odds_mean"] = panel[under_cols].mean(axis=1, skipna=True)
panel["over_odds_best"] = panel[over_cols].max(axis=1, skipna=True)
panel["under_odds_best"] = panel[under_cols].max(axis=1, skipna=True)
panel["n_books_matched"] = panel[over_cols].notna().sum(axis=1)
market = panel[[
    "game_pk", "season", "slate_date", "consensus_total", "consensus_p_over",
    "n_books", "total_runs", "over_odds_mean", "under_odds_mean",
    "over_odds_best", "under_odds_best", "n_books_matched",
]].copy()
market = market[market["slate_date"] <= MAX_DATE].copy()
assert market["game_pk"].is_unique

games = games.merge(
    market[[
        "game_pk", "consensus_total", "consensus_p_over", "n_books", "n_books_matched",
        "over_odds_mean", "under_odds_mean", "over_odds_best", "under_odds_best",
    ]],
    on="game_pk", how="left",
)
games["resid_market"] = games["total_runs"] - games["consensus_total"]

# ---------------------------------------------------------------------------
# 4) New causal prior-only umpire total-residual features (3)
# ---------------------------------------------------------------------------
tot_rows = []
ump_tot = {}
first_date_prior_max_mkt = 0.0
first_date_prior_max_causal = 0.0
first_date_seen = None
for date, grp in games.groupby("slate_date", sort=True):
    if first_date_seen is None:
        first_date_seen = date
    for _, r in grp.iterrows():
        uid = r["hp_ump_id"]
        if pd.isna(uid) or uid not in ump_tot:
            n_mkt = 0
            n_causal = 0
            f_mkt = 0.0
            f_recent = 0.0
            f_causal = 0.0
        else:
            st = ump_tot[uid]
            n_mkt = int(st["n_mkt"])
            n_causal = int(st["n_causal"])
            f_mkt = st["sum_mkt"] / (n_mkt + M_TOTAL)
            f_causal = st["sum_causal"] / (n_causal + M_TOTAL)
            career = f_mkt
            k = len(st["recent"])
            if n_mkt > 0 and k > 0:
                recent_sum = float(sum(st["recent"]))
                f_recent = (recent_sum - k * career) / (k + M_RECENT)
            else:
                f_recent = 0.0
        tot_rows.append((r["game_pk"], f_mkt, f_recent, f_causal, n_mkt, n_causal))
        if date == first_date_seen:
            first_date_prior_max_mkt = max(first_date_prior_max_mkt, float(n_mkt))
            first_date_prior_max_causal = max(first_date_prior_max_causal, float(n_causal))
    # update after all games of the date
    for _, r in grp.iterrows():
        uid = r["hp_ump_id"]
        if pd.isna(uid):
            continue
        st = ump_tot.setdefault(uid, {
            "sum_mkt": 0.0, "n_mkt": 0.0, "n_mkt_older": 0.0,
            "sum_causal": 0.0, "n_causal": 0.0,
            "recent": deque(maxlen=RECENT_WINDOW),
        })
        if pd.notna(r["resid_market"]):
            st["sum_mkt"] += float(r["resid_market"])
            st["n_mkt"] += 1.0
            if len(st["recent"]) == RECENT_WINDOW:
                st["n_mkt_older"] += 1.0
            st["recent"].append(float(r["resid_market"]))
        if pd.notna(r["resid_outcome"]):
            st["sum_causal"] += float(r["resid_outcome"])
            st["n_causal"] += 1.0

tot_df = pd.DataFrame(
    tot_rows,
    columns=[
        "game_pk", "ump_total_resid_market", "ump_total_resid_recent_diff",
        "ump_total_resid_causal", "ump_prior_games_mkt", "ump_prior_games_causal",
    ],
)
assert tot_df["game_pk"].is_unique
assert first_date_prior_max_mkt == 0.0, f"first-date prior mkt {first_date_prior_max_mkt}"
assert first_date_prior_max_causal == 0.0, f"first-date prior causal {first_date_prior_max_causal}"

# ---------------------------------------------------------------------------
# 5) New causal prior-only zone-geometry features (2) from pitch-level takes
# ---------------------------------------------------------------------------
AGG_COLS = [
    "lhb_sum", "lhb_n", "rhb_sum", "rhb_n",
    "near_sum", "near_n", "deep_sum", "deep_n",
    "close_cs", "close_n",
]


def new_state():
    return {k: 0.0 for k in AGG_COLS}


ump_geom = {}
league_bin_cs = np.zeros(8)
league_bin_n = np.zeros(8)
league_close_cs = 0.0
league_close_n = 0.0
date_align_checks = {}
geom_rows = []
first_date_geom_prior_max = 0.0

g_all = games[["game_pk", "slate_date", "season", "hp_ump_id"]].copy()

for s in SEASONS:
    gs = g_all[g_all["season"] == s].sort_values(["slate_date", "game_pk"]).reset_index(drop=True)
    tk = pd.read_parquet(
        input_path(f"takes_{s}.parquet"),
        columns=["game_pk", "game_date", "stand", "description", "d_in", "nearest_edge",
                 "true_strike"],
    )
    tk["game_date"] = tk["game_date"].astype(str)
    gm = g_all[["game_pk", "slate_date"]].drop_duplicates()
    td = tk[["game_pk", "game_date"]].drop_duplicates().merge(gm, on="game_pk", how="left")
    date_align_checks[str(s)] = int((td["game_date"] != td["slate_date"]).sum() +
                                    int(td["slate_date"].isna().sum()))
    tk = tk[tk["description"].astype(str).isin(["ball", "called_strike"])].copy()
    tk = tk.merge(gm, on="game_pk", how="left")
    assert tk["slate_date"].isna().sum() == 0
    tk["slate_date"] = tk["slate_date"].astype(str)
    tk = tk.sort_values(["slate_date", "game_pk"]).reset_index(drop=True)
    tk_dates = tk["slate_date"].values
    dates = sorted(gs["slate_date"].astype(str).unique())
    starts = np.searchsorted(tk_dates, dates, side="left")
    ends = np.searchsorted(tk_dates, dates, side="right")
    gs_idx = {d: g for d, g in gs.groupby("slate_date", sort=False)}

    for di, date in enumerate(dates):
        sl = slice(int(starts[di]), int(ends[di]))
        tgrp = tk.iloc[sl]
        if len(tgrp) > 0:
            is_cs = (tgrp["description"].values == "called_strike")
            d = tgrp["d_in"].values.astype(float)
            close = np.abs(d) <= 2.0
            near = np.abs(d) <= 1.0
            deep = close & (~near)
            b = np.clip(np.floor((d + 2.0) / 0.5), 0, 7).astype(int)
            exp_bin = (league_bin_cs + M_BIN * 0.5) / (league_bin_n + M_BIN)
            exp_p = np.where(close, exp_bin[b], 0.0)
            resid = np.where(close, is_cs.astype(float) - exp_p, 0.0)
            stand = tgrp["stand"].astype(str).values
            is_l = stand == "L"
            is_r = stand == "R"
            lhb = close & is_l
            rhb = close & is_r
            tmp = pd.DataFrame({
                "game_pk": tgrp["game_pk"].values,
                "lhb_sum": np.where(lhb, resid, 0.0),
                "lhb_n": lhb.astype(float),
                "rhb_sum": np.where(rhb, resid, 0.0),
                "rhb_n": rhb.astype(float),
                "near_sum": np.where(close & near, resid, 0.0),
                "near_n": (close & near).astype(float),
                "deep_sum": np.where(deep, resid, 0.0),
                "deep_n": deep.astype(float),
                "close_cs": np.where(close, is_cs, 0).astype(float),
                "close_n": close.astype(float),
            })
            gagg = tmp.groupby("game_pk", sort=False).sum()
        else:
            gagg = pd.DataFrame(columns=AGG_COLS)

        # ---- features use strictly prior-date state ----
        gd = gs_idx[date]
        if len(gagg) > 0:
            gd = gd.merge(gagg.reset_index(), on="game_pk", how="left")
        else:
            gd = gd.copy()
            for c in AGG_COLS:
                gd[c] = 0.0
        for c in AGG_COLS:
            if c not in gd.columns:
                gd[c] = 0.0
            gd[c] = gd[c].fillna(0.0)
        lr_close = (league_close_cs + M0_CLOSE * P_CTX_CLOSE0) / (league_close_n + M0_CLOSE)
        for _, r in gd.iterrows():
            uid = r["hp_ump_id"]
            if pd.isna(uid) or uid not in ump_geom:
                c = new_state()
                pri_games = 0.0
            else:
                c = ump_geom[uid]
                pri_games = c["close_n"]
            f_platoon = (c["lhb_sum"] / (c["lhb_n"] + M_SIDE) -
                         c["rhb_sum"] / (c["rhb_n"] + M_SIDE))
            f_grad = (c["deep_sum"] / (c["deep_n"] + M_GRAD) -
                      c["near_sum"] / (c["near_n"] + M_GRAD))
            ctx_close = (c["close_cs"] + M_CTX * lr_close) / (c["close_n"] + M_CTX)
            geom_rows.append((r["game_pk"], f_platoon, f_grad, ctx_close, pri_games))
            if date == first_date_seen:
                first_date_geom_prior_max = max(first_date_geom_prior_max, pri_games)

        # ---- update umpire state AFTER all games of the date ----
        for _, r in gd.iterrows():
            uid = r["hp_ump_id"]
            if pd.isna(uid):
                continue
            c = ump_geom.setdefault(uid, new_state())
            for k in AGG_COLS:
                c[k] += float(r[k])

        # ---- update league state AFTER all games of the date ----
        if len(tgrp) > 0:
            bc = b[close]
            np.add.at(league_bin_n, bc, 1.0)
            np.add.at(league_bin_cs, bc, is_cs[close].astype(float))
            league_close_n += float(close.sum())
            league_close_cs += float(is_cs[close].sum())
    del tk

geom_df = pd.DataFrame(
    geom_rows,
    columns=[
        "game_pk", "ump_platoon_cs_bias", "ump_edge_gradient",
        "ctx_close_cs_rate", "ump_geom_prior_close_n",
    ],
)
assert geom_df["game_pk"].is_unique
assert first_date_geom_prior_max == 0.0, f"first-date geom prior {first_date_geom_prior_max}"

feat = tot_df.merge(geom_df, on="game_pk", how="left")
assert len(feat) == len(games)
assert (feat["game_pk"].values == games["game_pk"].values).all()

model = games.merge(feat, on="game_pk", how="left")
model = model[model["total_runs"].notna()].copy()
model["push"] = model["resid_market"].eq(0) & model["consensus_total"].notna()
model["dist"] = model["resid_market"]
model["near_sign"] = np.where((model["dist"] > 0) & (model["dist"] <= 1.0), 1.0,
                       np.where((model["dist"] < 0) & (model["dist"] >= -1.0), -1.0, 0.0))
model.loc[model["consensus_total"].isna(), "near_sign"] = np.nan
model["near_any"] = np.where(model["consensus_total"].notna(),
                            ((model["dist"].abs() > 0) & (model["dist"].abs() <= 1.0)).astype(float),
                            np.nan)
model["over_won"] = np.where(model["consensus_total"].notna(),
                             (model["total_runs"] > model["consensus_total"]).astype(float), np.nan)

# ---------------------------------------------------------------------------
# 6) Folds & evaluation
# ---------------------------------------------------------------------------
FOLDS = [
    {"name": "F1_2024", "train": [2023], "test": 2024},
    {"name": "F2_2025", "train": [2023, 2024], "test": 2025},
    {"name": "F3_2026", "train": [2023, 2024, 2025], "test": 2026},
]

ledger = []
results = {
    "study": STUDY,
    "spec": "MLB umpire total-residual + platoon/edge zone tendencies vs pregame totals (prior-only causal features)",
    "max_date_used": MAX_DATE,
    "actual_data_max_date": str(model["slate_date"].max()),
    "seasons": SEASONS,
    "n_games_all": int(len(games)),
    "n_games_features": int(feat["game_pk"].nunique()),
    "market_rows_total": int(model["consensus_total"].notna().sum()),
    "market_rows_by_season": {
        str(int(k)): int(v) for k, v in
        model.loc[model["consensus_total"].notna()].groupby("season").size().items()
    },
    "push_rows_market": int(model["push"].sum()),
    "date_alignment_mismatch_takes_vs_games": date_align_checks,
    "leakage_checks": {},
    "coverage": {
        "sbr_panel_market_rows_by_season": {
            str(int(k)): int(v) for k, v in
            market.loc[market["consensus_total"].notna()].groupby("season").size().items()
        },
        "sbr_panel_market_date_max_by_season": {
            str(int(k)): str(v) for k, v in
            market.loc[market["consensus_total"].notna()].groupby("season")["slate_date"].max().items()
        },
        "shadow_sim_mlb_rows": 0,
        "shadow_sim_note": "fbq404_work/shadow_sim.parquet sports NBA/NCAAB/NHL only; MLB rows=0; no maker ROI/EDGE claim",
        "fs_parlay_legs_present": False,
        "f3_market_coverage": False,
        "f3_market_note": "No 2026 MLB total market quotes locally (MLB offseason); games_panel consensus totals end 2025-08-16",
    },
    "fold_meta": {},
    "calibration": {},
    "near_miss": {},
    "strategy_baseline": {},
    "feature_summary": {},
    "feature_correlations": {},
}

for v in FEATURES + CONTEXT_FEATURES:
    results["feature_summary"][v] = {
        "n": int(model[v].notna().sum()),
        "mean": float(model[v].mean()),
        "sd": float(model[v].std()),
        "min": float(model[v].min()),
        "max": float(model[v].max()),
    }
corr_cols = FEATURES + CONTEXT_FEATURES
cm = model[corr_cols].corr()
results["feature_correlations"] = {
    a: {b: (None if not np.isfinite(cm.loc[a, b]) else float(cm.loc[a, b])) for b in corr_cols}
    for a in corr_cols
}


def add_ledger(family, fold, variant, metric, n, effect, boot, notes=""):
    ledger.append({
        "family": family,
        "fold": fold,
        "variant": variant,
        "metric": metric,
        "n": int(n),
        "effect": None if effect is None or not np.isfinite(effect) else float(effect),
        "ci_low": boot.get("ci_low"),
        "ci_high": boot.get("ci_high"),
        "p": boot.get("p"),
        "notes": notes,
    })


def standardized_fit(train_df, test_df, ycol, v):
    tr = train_df[[v, ycol]].dropna()
    te = test_df.copy()
    mu, sd = float(tr[v].mean()), float(tr[v].std())
    if not np.isfinite(sd) or sd <= 0:
        return None
    z_tr = (tr[v].values - mu) / sd
    y_tr = tr[ycol].values
    X = np.column_stack([np.ones(len(z_tr)), z_tr])
    beta = np.linalg.lstsq(X, y_tr, rcond=None)[0]
    resid_tr = y_tr - X @ beta
    sigma = float(np.std(resid_tr, ddof=2))
    a, b = float(beta[0]), float(beta[1])
    a_base = float(np.mean(y_tr))
    sigma_base = float(np.std(y_tr - a_base, ddof=1))
    te["z"] = (te[v].values - mu) / sd
    te["pred"] = a + b * te["z"]
    te["pred_base"] = a_base
    return {"mu": mu, "sd": sd, "a": a, "b": b, "sigma": sigma,
            "a_base": a_base, "sigma_base": sigma_base, "test": te}


empty_boot = {"ci_low": None, "ci_high": None, "p": None, "boot_sd": None}

# ---- Market folds F1, F2 ----
for fold in FOLDS[:2]:
    fname, train_seasons, test_season = fold["name"], fold["train"], fold["test"]
    mdf = model[model["consensus_total"].notna()].copy()
    train = mdf[mdf["season"].isin(train_seasons)].copy()
    test = mdf[mdf["season"] == test_season].copy()
    train_max = str(train["slate_date"].max())
    test_min = str(test["slate_date"].min())
    results["leakage_checks"][fname] = {
        "train_max_date": train_max,
        "test_min_date": test_min,
        "train_before_test": bool(train_max < test_min),
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "n_test_nonpush": int((~test["push"]).sum()),
        "n_test_dates": int(test["slate_date"].nunique()),
        "feature_prior_games_mkt_min_test": float(test["ump_prior_games_mkt"].min()),
        "feature_prior_games_mkt_zero_test": int((test["ump_prior_games_mkt"] == 0).sum()),
        "feature_prior_games_causal_zero_test": int((test["ump_prior_games_causal"] == 0).sum()),
        "n_test_prior_games_zero": int((test["ump_prior_games_causal"] == 0).sum()),
        "all_seasons_data_max_date": str(model["slate_date"].max()),
        "data_max_date": MAX_DATE,
    }
    results["fold_meta"][fname] = {
        "train_seasons": train_seasons,
        "test_season": test_season,
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "n_test_nonpush": int((~test["push"]).sum()),
        "n_test_dates": int(test["slate_date"].nunique()),
        "test_max_date": str(test["slate_date"].max()),
        "market_mean_line": float(test["consensus_total"].mean()),
        "market_mean_total_runs": float(test["total_runs"].mean()),
        "test_over_rate": float(test.loc[~test["push"], "over_won"].mean()),
    }

    date_list = sorted(test["slate_date"].unique())
    n_dates = len(date_list)
    idx = rng_global.integers(0, n_dates, size=(B_BOOT, n_dates))
    date_pos = {d: i for i, d in enumerate(date_list)}

    test_np = test[~test["push"]].copy()
    y_all = test_np["over_won"].values
    p_mkt = test_np["consensus_p_over"].values
    results["fold_meta"][fname]["market_brier"] = float(np.mean((p_mkt - y_all) ** 2))
    results["fold_meta"][fname]["market_logloss"] = float(np.mean(
        -(y_all * np.log(np.clip(p_mkt, 1e-6, 1 - 1e-6)) +
          (1 - y_all) * np.log(np.clip(1 - p_mkt, 1e-6, 1 - 1e-6)))
    ))
    results["fold_meta"][fname]["brier_p05"] = float(np.mean((0.5 - y_all) ** 2))
    bins_m = [0.0, 0.45, 0.49, 0.51, 0.55, 1.0]
    cal_m = []
    for lo_i, hi_i in zip(bins_m[:-1], bins_m[1:]):
        mask = (p_mkt >= lo_i) & (p_mkt < hi_i) if hi_i < 1.0 else (p_mkt >= lo_i)
        cal_m.append({"bin": f"[{lo_i:.2f},{hi_i:.2f})", "n": int(mask.sum()),
                      "pred_mean": float(p_mkt[mask].mean()) if mask.sum() else None,
                      "obs_over": float(y_all[mask].mean()) if mask.sum() else None})
    ece_m = float(np.sum([abs((c["pred_mean"] - c["obs_over"]) * c["n"])
                          for c in cal_m if c["n"] > 0 and c["pred_mean"] is not None]) / len(test_np))
    results["fold_meta"][fname]["market_ece"] = ece_m
    results["fold_meta"][fname]["market_calibration_bins"] = cal_m

    dists = test_np["total_runs"].values - test_np["consensus_total"].values
    just_over = int(((dists > 0) & (dists <= 1.0)).sum())
    just_under = int(((dists < 0) & (dists >= -1.0)).sum())
    near_any = ((np.abs(dists) > 0) & (np.abs(dists) <= 1.0))
    results["near_miss"][f"{fname}_overall"] = {
        "n_nonpush": int(len(test_np)),
        "just_over_le_1run": just_over,
        "just_under_le_1run": just_under,
        "near_any_rate": float(near_any.mean()),
        "near_miss_sign_balance": float((just_over - just_under) / len(test_np)),
        "push_rows": int(test["push"].sum()),
    }

    for side in ["over", "under"]:
        for oddf in ["mean", "best"]:
            dec = test_np[f"{side}_odds_{oddf}"].values
            won = test_np["over_won"].values if side == "over" else 1 - test_np["over_won"].values
            ok = np.isfinite(dec) & (dec > 1.01)
            prof = np.where(won[ok] == 1, dec[ok] - 1.0, -1.0)
            results["strategy_baseline"][f"{fname}_all_{side}_{oddf}"] = {
                "n": int(ok.sum()), "hit": float(won[ok].mean()) if ok.sum() else None,
                "roi": float(prof.mean()) if len(prof) else None,
            }

    for v in FEATURES:
        fit = standardized_fit(train, test, "resid_market", v)
        if fit is None:
            for fam, met in [
                ("residual_slope_market", "oos_slope_runs_per_train_sd"),
                ("score_gain_market", "brier_gain_vs_market"),
                ("score_gain_market", "logloss_gain_vs_market"),
                ("score_gain_vs_basemodel", "brier_gain_vs_basemodel"),
                ("score_gain_vs_basemodel", "logloss_gain_vs_basemodel"),
            ]:
                add_ledger(fam, fname, v, met, 0, None, empty_boot, "SKIPPED degenerate feature")
            continue
        te = fit["test"]
        te = te[te["resid_market"].notna()].copy()
        te_np = te[~te["push"]].copy()

        # --- A) OOS residual slope (market) ---
        z = te["z"].values
        y = te["resid_market"].values
        d = te["slate_date"].values
        df_sl = pd.DataFrame({"d": d, "z": z, "y": y, "zy": z * y, "z2": z * z, "n": 1.0})
        dates, mat = make_date_sums(df_sl, "d", ["z", "y", "zy", "z2", "n"])
        per_date = np.zeros((n_dates, 5))
        for i, dt in enumerate(dates):
            per_date[date_pos[dt]] = mat[i]
        N = mat[:, 4].sum()
        den = mat[:, 3].sum() - mat[:, 0].sum() ** 2 / N
        obs_slope = (mat[:, 2].sum() - mat[:, 0].sum() * mat[:, 1].sum() / N) / den if den > 1e-12 else np.nan
        bs = boot_stat(per_date, idx, "slope")
        add_ledger("residual_slope_market", fname, v, "oos_slope_runs_per_train_sd",
                   len(te), obs_slope, boot_summary(obs_slope, bs),
                   f"train_slope={fit['b']:.4f}")

        if len(te_np) > 30:
            line_t = te_np["consensus_total"].values
            pred_total = line_t + te_np["pred"].values
            thr = np.floor(line_t) + 0.5
            sig = fit["sigma"]
            p_over = 1.0 - norm.cdf((thr - pred_total) / sig)
            is_int = np.abs(line_t - np.round(line_t)) < 1e-9
            p_under = norm.cdf((thr - pred_total) / sig)
            push_p = np.where(is_int, np.maximum(0.0, 1.0 - p_over - p_under), 0.0)
            p_model = np.where(is_int & ((1.0 - push_p) > 1e-9), p_over / np.maximum(1.0 - push_p, 1e-9), p_over)
            p_model = np.clip(p_model, 1e-6, 1 - 1e-6)
            yv = te_np["over_won"].values
            pm = te_np["consensus_p_over"].values
            brier_model = (p_model - yv) ** 2
            brier_mkt = (pm - yv) ** 2
            gain_b = brier_mkt - brier_model
            ll_model = -(yv * np.log(np.clip(p_model, 1e-6, 1 - 1e-6)) +
                         (1 - yv) * np.log(np.clip(1 - p_model, 1e-6, 1 - 1e-6)))
            ll_mkt = -(yv * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) +
                       (1 - yv) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))
            gain_ll = ll_mkt - ll_model
            pb_total = line_t + te_np["pred_base"].values
            pb_over = 1.0 - norm.cdf((thr - pb_total) / fit["sigma_base"])
            pb_under = norm.cdf((thr - pb_total) / fit["sigma_base"])
            pb_push = np.where(is_int, np.maximum(0.0, 1.0 - pb_over - pb_under), 0.0)
            p_base = np.where(is_int & ((1.0 - pb_push) > 1e-9), pb_over / np.maximum(1.0 - pb_push, 1e-9), pb_over)
            p_base = np.clip(p_base, 1e-6, 1 - 1e-6)
            brier_base = (p_base - yv) ** 2
            ll_base = -(yv * np.log(p_base) + (1 - yv) * np.log(1 - p_base))
            gain_b_base = brier_base - brier_model
            gain_ll_base = ll_base - ll_model

            for metric_name, g in [("brier_gain_vs_market", gain_b), ("logloss_gain_vs_market", gain_ll)]:
                dfg = pd.DataFrame({"d": te_np["slate_date"].values, "g": g, "n": 1.0})
                dates, mat = make_date_sums(dfg, "d", ["g", "n"])
                per_date = np.zeros((n_dates, 2))
                for i, dt in enumerate(dates):
                    per_date[date_pos[dt]] = mat[i]
                obs = mat[:, 0].sum() / mat[:, 1].sum()
                bs = boot_stat(per_date, idx, "mean")
                add_ledger("score_gain_market", fname, v, metric_name,
                           len(te_np), obs, boot_summary(obs, bs),
                           f"brier_model={brier_model.mean():.5f};brier_mkt={brier_mkt.mean():.5f};"
                           f"ll_model={ll_model.mean():.5f};ll_mkt={ll_mkt.mean():.5f}")
            for metric_name, g in [("brier_gain_vs_basemodel", gain_b_base), ("logloss_gain_vs_basemodel", gain_ll_base)]:
                dfg = pd.DataFrame({"d": te_np["slate_date"].values, "g": g, "n": 1.0})
                dates, mat = make_date_sums(dfg, "d", ["g", "n"])
                per_date = np.zeros((n_dates, 2))
                for i, dt in enumerate(dates):
                    per_date[date_pos[dt]] = mat[i]
                obs = mat[:, 0].sum() / mat[:, 1].sum()
                bs = boot_stat(per_date, idx, "mean")
                add_ledger("score_gain_vs_basemodel", fname, v, metric_name,
                           len(te_np), obs, boot_summary(obs, bs),
                           f"brier_model={brier_model.mean():.5f};brier_base={brier_base.mean():.5f};"
                           f"ll_model={ll_model.mean():.5f};ll_base={ll_base.mean():.5f}")

            bins = [0.0, 0.45, 0.49, 0.51, 0.55, 1.0]
            cal = []
            for lo_i, hi_i in zip(bins[:-1], bins[1:]):
                mask = (p_model >= lo_i) & (p_model < hi_i) if hi_i < 1.0 else (p_model >= lo_i)
                cal.append({
                    "bin": f"[{lo_i:.2f},{hi_i:.2f})",
                    "n": int(mask.sum()),
                    "pred_mean": float(p_model[mask].mean()) if mask.sum() else None,
                    "obs_over": float(yv[mask].mean()) if mask.sum() else None,
                })
            ece = float(np.sum([abs((c["pred_mean"] - c["obs_over"]) * c["n"])
                                for c in cal if c["n"] > 0 and c["pred_mean"] is not None]) / len(te_np))
            results["calibration"][f"{fname}_{v}"] = {
                "n": int(len(te_np)), "ece_model": ece,
                "mean_p_model": float(p_model.mean()), "mean_p_market": float(pm.mean()),
                "obs_over_rate": float(yv.mean()), "bins": cal,
                "sigma_train": fit["sigma"],
                "brier_market": float(brier_mkt.mean()),
                "brier_model": float(brier_model.mean()),
                "brier_basemodel": float(brier_base.mean()),
                "logloss_market": float(ll_mkt.mean()),
                "logloss_model": float(ll_model.mean()),
                "logloss_basemodel": float(ll_base.mean()),
            }

            # --- Strategy ROI (signal & inverse), real mean and best odds ---
            for strat in ["signal", "inverse"]:
                want_over = (p_model > pm)
                if strat == "inverse":
                    want_over = ~want_over
                for oddf in ["mean", "best"]:
                    fam = ("strategy_roi_real_vig" if oddf == "mean"
                           else "strategy_roi_real_vig_best")
                    dec = np.where(want_over, te_np[f"over_odds_{oddf}"].values,
                                   te_np[f"under_odds_{oddf}"].values)
                    won = np.where(want_over, te_np["over_won"].values, 1 - te_np["over_won"].values)
                    ok = np.isfinite(dec) & (dec > 1.01)
                    if ok.sum() < 30:
                        add_ledger(fam, fname, v, f"{strat}_roi_{oddf}", int(ok.sum()), None, empty_boot,
                                   "SKIPPED n<30")
                        continue
                    prof = np.where(won[ok] == 1, dec[ok] - 1.0, -1.0)
                    obs_roi = float(prof.mean())
                    dfr = pd.DataFrame({"d": te_np["slate_date"].values[ok], "p": prof, "n": 1.0})
                    dates, mat = make_date_sums(dfr, "d", ["p", "n"])
                    per_date = np.zeros((n_dates, 2))
                    for i, dt in enumerate(dates):
                        per_date[date_pos[dt]] = mat[i]
                    bs = boot_stat(per_date, idx, "mean")
                    add_ledger(fam, fname, v, f"{strat}_roi_{oddf}",
                               int(ok.sum()), obs_roi, boot_summary(obs_roi, bs),
                               f"hit={won[ok].mean():.4f};mean_odds={dec[ok].mean():.4f}")

        # --- Near-miss signed / frequency / line-strata high vs low tercile ---
        tr_flat = train[v].dropna()
        if len(tr_flat) > 100 and len(te_np) > 50:
            q_lo, q_hi = np.quantile(tr_flat, [1.0 / 3.0, 2.0 / 3.0])
            z_lo = (q_lo - fit["mu"]) / fit["sd"]
            z_hi = (q_hi - fit["mu"]) / fit["sd"]
            zz = te_np["z"].values
            s = te_np["near_sign"].values
            na = te_np["near_any"].values
            hi_mask = zz > z_hi
            lo_mask = zz < z_lo
            nhi = int(hi_mask.sum())
            nlo = int(lo_mask.sum())
            if nhi >= 20 and nlo >= 20:
                dfnm = pd.DataFrame({
                    "d": te_np["slate_date"].values,
                    "s_hi": np.where(hi_mask, s, 0.0), "n_hi": hi_mask.astype(float),
                    "s_lo": np.where(lo_mask, s, 0.0), "n_lo": lo_mask.astype(float),
                })
                dates, mat = make_date_sums(dfnm, "d", ["s_hi", "n_hi", "s_lo", "n_lo"])
                per_date = np.zeros((n_dates, 4))
                for i, dt in enumerate(dates):
                    per_date[date_pos[dt]] = mat[i]
                obs_diff = mat[:, 0].sum() / nhi - mat[:, 2].sum() / nlo
                bs = boot_stat(per_date, idx, "diff")
                add_ledger("near_miss_zone", fname, v, "nearmiss_signed_hi_minus_lo",
                           nhi + nlo, obs_diff, boot_summary(obs_diff, bs),
                           f"n_hi={nhi};n_lo={nlo}")
                results["near_miss"][f"{fname}_{v}"] = {
                    "n_hi": nhi, "n_lo": nlo,
                    "signed_nearmiss_hi": float(mat[:, 0].sum() / nhi),
                    "signed_nearmiss_lo": float(mat[:, 2].sum() / nlo),
                    "diff": float(obs_diff),
                    "just_over_share_hi": float((s[hi_mask] == 1).mean()) if hi_mask.sum() else None,
                    "just_under_share_hi": float((s[hi_mask] == -1).mean()) if hi_mask.sum() else None,
                    "just_over_share_lo": float((s[lo_mask] == 1).mean()) if lo_mask.sum() else None,
                    "just_under_share_lo": float((s[lo_mask] == -1).mean()) if lo_mask.sum() else None,
                }
                dfnr = pd.DataFrame({
                    "d": te_np["slate_date"].values,
                    "r_hi": np.where(hi_mask, na, 0.0), "n_hi": hi_mask.astype(float),
                    "r_lo": np.where(lo_mask, na, 0.0), "n_lo": lo_mask.astype(float),
                })
                dates, mat2 = make_date_sums(dfnr, "d", ["r_hi", "n_hi", "r_lo", "n_lo"])
                per_date = np.zeros((n_dates, 4))
                for i, dt in enumerate(dates):
                    per_date[date_pos[dt]] = mat2[i]
                obs_r = mat2[:, 0].sum() / nhi - mat2[:, 2].sum() / nlo
                bs = boot_stat(per_date, idx, "diff")
                add_ledger("near_miss_rate", fname, v, "nearmiss_rate_hi_minus_lo",
                           nhi + nlo, obs_r, boot_summary(obs_r, bs),
                           f"n_hi={nhi};n_lo={nlo}")
                results["near_miss"][f"{fname}_{v}_rate"] = {
                    "n_hi": nhi, "n_lo": nlo,
                    "rate_hi": float(mat2[:, 0].sum() / nhi),
                    "rate_lo": float(mat2[:, 2].sum() / nlo),
                    "diff": float(obs_r),
                }
                line_vals = te_np["consensus_total"].values
                for strat_label, strat_mask in [
                    ("lowline", line_vals <= 8.0),
                    ("highline", line_vals > 8.0),
                ]:
                    hm = hi_mask & strat_mask
                    lm = lo_mask & strat_mask
                    nhs, nls = int(hm.sum()), int(lm.sum())
                    if nhs >= 15 and nls >= 15:
                        dfst = pd.DataFrame({
                            "d": te_np["slate_date"].values,
                            "s_hi": np.where(hm, s, 0.0), "n_hi": hm.astype(float),
                            "s_lo": np.where(lm, s, 0.0), "n_lo": lm.astype(float),
                        })
                        dates, mat3 = make_date_sums(dfst, "d", ["s_hi", "n_hi", "s_lo", "n_lo"])
                        per_date = np.zeros((n_dates, 4))
                        for i, dt in enumerate(dates):
                            per_date[date_pos[dt]] = mat3[i]
                        obs_st = mat3[:, 0].sum() / nhs - mat3[:, 2].sum() / nls
                        bs = boot_stat(per_date, idx, "diff")
                        add_ledger("near_miss_zone_strata", fname,
                                   f"{v}__{strat_label}", "nearmiss_signed_hi_minus_lo",
                                   nhs + nls, obs_st, boot_summary(obs_st, bs),
                                   f"n_hi={nhs};n_lo={nls}")
                        results["near_miss"][f"{fname}_{v}_{strat_label}"] = {
                            "n_hi": nhs, "n_lo": nls,
                            "signed_hi": float(mat3[:, 0].sum() / nhs),
                            "signed_lo": float(mat3[:, 2].sum() / nls),
                            "diff": float(obs_st),
                        }
                    else:
                        add_ledger("near_miss_zone_strata", fname,
                                   f"{v}__{strat_label}", "nearmiss_signed_hi_minus_lo",
                                   nhs + nls, None, empty_boot,
                                   f"SKIPPED n_hi={nhs};n_lo={nls}")
            else:
                add_ledger("near_miss_zone", fname, v, "nearmiss_signed_hi_minus_lo",
                           nhi + nlo, None, empty_boot, f"SKIPPED n_hi={nhi};n_lo={nlo}")
                add_ledger("near_miss_rate", fname, v, "nearmiss_rate_hi_minus_lo",
                           nhi + nlo, None, empty_boot, f"SKIPPED n_hi={nhi};n_lo={nlo}")
                for strat_label in ["lowline", "highline"]:
                    add_ledger("near_miss_zone_strata", fname,
                               f"{v}__{strat_label}", "nearmiss_signed_hi_minus_lo",
                               0, None, empty_boot, "SKIPPED small terciles")
        else:
            add_ledger("near_miss_zone", fname, v, "nearmiss_signed_hi_minus_lo",
                       0, None, empty_boot, "SKIPPED small train/test")
            add_ledger("near_miss_rate", fname, v, "nearmiss_rate_hi_minus_lo",
                       0, None, empty_boot, "SKIPPED small train/test")
            for strat_label in ["lowline", "highline"]:
                add_ledger("near_miss_zone_strata", fname,
                           f"{v}__{strat_label}", "nearmiss_signed_hi_minus_lo",
                           0, None, empty_boot, "SKIPPED small train/test")

# ---- Outcome-only folds F1, F2, F3 (all settled games) ----
for fold in FOLDS:
    fname, train_seasons, test_season = fold["name"], fold["train"], fold["test"]
    odf = model[model["resid_outcome"].notna()].copy()
    train = odf[odf["season"].isin(train_seasons)].copy()
    test = odf[odf["season"] == test_season].copy()
    results["leakage_checks"][fname + "_outcome"] = {
        "train_max_date": str(train["slate_date"].max()),
        "test_min_date": str(test["slate_date"].min()),
        "train_before_test": bool(str(train["slate_date"].max()) < str(test["slate_date"].min())),
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "n_test_dates": int(test["slate_date"].nunique()),
        "feature_prior_games_causal_min_test": float(test["ump_prior_games_causal"].min()),
        "feature_prior_games_causal_zero_test": int((test["ump_prior_games_causal"] == 0).sum()),
        "n_test_prior_games_zero": int((test["ump_prior_games_causal"] == 0).sum()),
    }
    date_list = sorted(test["slate_date"].unique())
    n_dates = len(date_list)
    idx = rng_global.integers(0, n_dates, size=(B_BOOT, n_dates))
    date_pos = {d: i for i, d in enumerate(date_list)}
    base_rmse = float(np.sqrt(np.mean(test["resid_outcome"].values ** 2)))
    results["fold_meta"][fname + "_outcome"] = {
        "n_train": int(len(train)), "n_test": int(len(test)),
        "n_test_dates": int(n_dates),
        "base_rmse": base_rmse,
        "base_mae": float(np.mean(np.abs(test["resid_outcome"].values))),
        "mean_resid_outcome": float(test["resid_outcome"].mean()),
    }
    for v in FEATURES:
        fit = standardized_fit(train, test, "resid_outcome", v)
        if fit is None:
            add_ledger("outcome_baseline_slope", fname, v, "oos_slope_runs_per_train_sd",
                       0, None, empty_boot, "SKIPPED degenerate feature")
            continue
        te = fit["test"]
        z = te["z"].values
        y = te["resid_outcome"].values
        df_sl = pd.DataFrame({
            "d": te["slate_date"].values, "z": z, "y": y, "zy": z * y,
            "z2": z * z, "n": 1.0,
        })
        dates, mat = make_date_sums(df_sl, "d", ["z", "y", "zy", "z2", "n"])
        per_date = np.zeros((n_dates, 5))
        for i, dt in enumerate(dates):
            per_date[date_pos[dt]] = mat[i]
        N = mat[:, 4].sum()
        den = mat[:, 3].sum() - mat[:, 0].sum() ** 2 / N
        obs_slope = (mat[:, 2].sum() - mat[:, 0].sum() * mat[:, 1].sum() / N) / den if den > 1e-12 else np.nan
        bs = boot_stat(per_date, idx, "slope")
        add_ledger("outcome_baseline_slope", fname, v, "oos_slope_runs_per_train_sd",
                   len(te), obs_slope, boot_summary(obs_slope, bs),
                   f"train_slope={fit['b']:.4f}")
        pred = te["pred"].values
        rmse_model = float(np.sqrt(np.mean((y - pred) ** 2)))
        mae_model = float(np.mean(np.abs(y - pred)))
        results["fold_meta"][fname + "_outcome"][v] = {
            "rmse_model": rmse_model, "mae_model": mae_model,
            "rmse_gain_vs_base": base_rmse - rmse_model,
            "train_slope": fit["b"], "oos_slope": float(obs_slope),
        }

# ---------------------------------------------------------------------------
# 7) Multiple-testing ledger with BH/Holm per family and global
# ---------------------------------------------------------------------------
led = pd.DataFrame(ledger)
led["q_bh_family"] = np.nan
led["q_holm_family"] = np.nan
for fam, idxs in led.groupby("family").groups.items():
    led.loc[idxs, "q_bh_family"] = bh_q(led.loc[idxs, "p"].values)
    led.loc[idxs, "q_holm_family"] = holm_adj(led.loc[idxs, "p"].values)
led["q_bh_global"] = bh_q(led["p"].values)
led["holm_global"] = holm_adj(led["p"].values)
led["sig_bh_family_0_05"] = led["q_bh_family"] <= 0.05
led["sig_holm_family_0_05"] = led["q_holm_family"] <= 0.05
led.to_csv(os.path.join(OUT, "multiple_testing_ledger.csv"), index=False, float_format="%.6g")

results["multiplicity"] = {
    "n_tests": int(len(led)),
    "by_family": {k: int(v) for k, v in led["family"].value_counts().items()},
    "n_present": int(led["p"].notna().sum()),
    "n_skipped": int(led["p"].isna().sum()),
    "n_bh_family_0_05": int((led["q_bh_family"] <= 0.05).sum()),
    "n_holm_family_0_05": int((led["q_holm_family"] <= 0.05).sum()),
    "n_bh_global_0_05": int((led["q_bh_global"] <= 0.05).sum()),
    "n_holm_global_0_05": int((led["holm_global"] <= 0.05).sum()),
    "method": "date-cluster bootstrap (ET slate_date, B=1000), two-sided p; BH+Holm per family and global",
    "prior_related_studies_tests": {
        "FBQ-FS-20261228-0809-0005": 114,
        "FBQ-FS-20261228-1841-0029": 114,
        "FBQ-FS-20261229-1353-0077": 116,
        "note": "prior runs tested raw scalar/geometry zone features; this run tests 5 new total-residual/platoon/gradient features; all new variant tests counted here",
    },
}
results["significance_rows"] = led[led["q_bh_family"] <= 0.05].to_dict("records")
results["ledger_pairs"] = [{
    "family": r["family"], "fold": r["fold"], "variant": r["variant"],
    "metric": r["metric"], "effect": r["effect"], "p": r["p"],
    "q_bh_family": r["q_bh_family"],
} for _, r in led.sort_values("p").head(25).iterrows()]

market_slope_sig = led[(led["family"] == "residual_slope_market") & (led["q_bh_family"] <= 0.05)]
results["gates"] = {
    "EDGE": False,
    "DEPLOYABLE_FIX": False,
    "f3_market_coverage": False,
    "note": (
        "No 2026 SBR/Kalshi MLB total market quotes exist locally (MLB offseason; "
        "games_panel consensus totals end 2025-08-16, shadow_sim MLB=0). F1/F2 use real "
        "multi-book SBR consensus totals/p_over; F3 (2026) is outcome-only vs a "
        "causal team/park expected-total baseline. EDGE requires stable multi-fold "
        "market improvement + real-vig positive ROI; no maker claim is made."
    ),
    "n_market_slope_sig_family_bh": int(len(market_slope_sig)),
}

results["artifacts"] = {
    "script": "fbq_fs_20261229_1856_0149_umpire_zone_and_totals.py",
    "work_dir": "fbq_fs_20261229_1856_0149_work",
    "results_json": "fbq_fs_20261229_1856_0149_work/results.json",
    "ledger_csv": "fbq_fs_20261229_1856_0149_work/multiple_testing_ledger.csv",
}


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, list):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    return o


with open(os.path.join(OUT, "results.json"), "w") as f:
    json.dump(jsonable(results), f, indent=1, allow_nan=False)

print(json.dumps(jsonable({
    "n_tests": results["multiplicity"]["n_tests"],
    "by_family": results["multiplicity"]["by_family"],
    "n_present": results["multiplicity"]["n_present"],
    "n_skipped": results["multiplicity"]["n_skipped"],
    "n_bh_family_0_05": results["multiplicity"]["n_bh_family_0_05"],
    "n_holm_family_0_05": results["multiplicity"]["n_holm_family_0_05"],
    "n_bh_global_0_05": results["multiplicity"]["n_bh_global_0_05"],
    "market_rows_by_season": results["market_rows_by_season"],
    "date_alignment_mismatch": results["date_alignment_mismatch_takes_vs_games"],
    "feature_summary": results["feature_summary"],
    "top_pairs": results["ledger_pairs"][:12],
}), indent=1))
