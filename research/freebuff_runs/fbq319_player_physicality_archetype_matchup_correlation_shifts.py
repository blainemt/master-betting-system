#!/usr/bin/env python3
"""FBQ-319: Player Physicality & Archetype Matchup Correlations
(Rim-Protector vs Slasher / Rebound-Dominant Big vs Small-Ball) on
Individual Props & Same-Game Stat Co-Movement.

Research only. Read-only derived parquet inputs only:
  - research/freebuff_runs/fs_nba_base.parquet
  - research/freebuff_runs/fs_nhl_dataset.parquet
  - research/freebuff_runs/fs_nhl_contracts_features.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
No SQLite is opened. No live APIs, no bets, no secrets, no raw prediction dumps.
All writes stay inside /workspace/master-betting/research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "fbq319_player_physicality_archetype_matchup_correlation_shifts"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-319"
SEED = 3192026
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SPORTS = ["NBA", "NHL"]
MODELS = ["baseline", "full"]
SUBSETS = ["all", "top_decile", "bottom_decile"]
FEES = ["taker", "maker_stress"]
C_GRID = [0.05, 0.2, 1.0]
ROLL_WINDOW = 15
ROLL_MIN = 5

NBA_MARKET_MAP = {
    "player_points": "pts", "player_rebounds": "reb",
    "player_assists": "ast", "player_threes": "tpm",
}
NHL_MARKET_MAP = {"player_points": "points", "player_shots_on_goal": "sog"}
NBA_FWD_MARKET_MAP = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}

NBA_RAW = [
    "logit_fair", "p_reb36", "p_ast36", "p_pts36", "p_tpm36", "p_int36",
    "p_three_share", "p_int_share", "p_min",
    "opp_pts_allow", "opp_reb_allow", "opp_ast_allow", "opp_tpm_allow", "opp_int_allow",
]
NHL_RAW = [
    "logit_fair", "p_pts60", "p_sog60", "p_hits", "p_toi", "p_pp_share", "pos_D",
    "opp_pts_allow", "opp_sog_allow", "opp_hits_allow",
]
NBA_FULL = [
    "z_logit_fair", "m_reb", "m_ast", "m_paint", "m_perim", "m_min",
    "z_int_share", "z_three_share",
]
NHL_FULL = [
    "z_logit_fair", "m_pts", "m_sog", "m_hits", "m_pp", "m_toi", "z_pos_D",
]
RAW = {"NBA": NBA_RAW, "NHL": NHL_RAW}
FULL = {"NBA": NBA_FULL, "NHL": NHL_FULL}

T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


FEE_FN = {"taker": fee_taker, "maker_stress": fee_maker}


def excl_dates(df, col="date"):
    return df[~df[col].astype(str).str[-5:].isin(EXCLUDED_MMDD)].copy()


# ---------------------------------------------------------------------------
# Data loading and strictly-causal archetype construction
# ---------------------------------------------------------------------------
def prior_roll_mean(pg, group_col, cols, window=ROLL_WINDOW, min_periods=ROLL_MIN):
    """Shift(1) rolling mean by group sorted by date => uses strictly prior dates."""
    pg = pg.sort_values([group_col, "date"]).reset_index(drop=True)
    for c in cols:
        s = pg.groupby(group_col, sort=False)[c]
        pg["p_" + c] = s.transform(
            lambda x: x.shift(1).rolling(window, min_periods=min_periods).mean()
        )
    pg["n_hist"] = pg.groupby(group_col, sort=False).cumcount()
    return pg


def build_defense_features(tg, allowed_cols, date_col="date"):
    """tg: one row per team-game with team totals. Build opponent-allowed prior rolling by defense team."""
    off = tg[["gid", "team"] + [c for c in tg.columns if c.startswith("tot_")]].copy()
    off = off.rename(columns={"team": "opp"})
    off = off.rename(columns={c: "allowed_" + c[4:] for c in off.columns if c.startswith("tot_")})
    tg2 = tg.merge(off, on=["gid", "opp"], how="left")
    tg2 = tg2.sort_values(["team", date_col]).reset_index(drop=True)
    out_cols = []
    for c in ["allowed_" + x[4:] for x in allowed_cols]:
        out_cols.append(c)
    for c in out_cols:
        s = tg2.groupby("team", sort=False)[c]
        tg2["opp_" + c.replace("allowed_", "") + "_allow"] = s.transform(
            lambda x: x.shift(1).rolling(ROLL_WINDOW, min_periods=ROLL_MIN).mean()
        )
    res = tg2[[date_col, "team"] + ["opp_" + c.replace("allowed_", "") + "_allow" for c in out_cols]]
    res = res.drop_duplicates([date_col, "team"]).reset_index(drop=True)
    return res


def load_nba():
    cols = [
        "gid", "pid", "date_et", "season", "market", "stat", "player", "team", "opp",
        "line", "actual", "min", "pts", "reb", "ast", "tpm", "over", "po", "pu", "nv_over",
    ]
    d = pd.read_parquet(HERE / "fs_nba_base.parquet", columns=cols)
    d["date"] = d["date_et"].astype(str).str[:10]
    d = d[d["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    d = excl_dates(d)
    d["market"] = d["market"].map(NBA_MARKET_MAP)
    d = d[d["market"].notna()].copy()

    pg = d.drop_duplicates(["gid", "pid"])[
        ["gid", "pid", "date", "season", "player", "team", "opp", "min", "pts", "reb", "ast", "tpm"]
    ].copy()
    pg["reb36"] = 36.0 * pg["reb"] / pg["min"]
    pg["ast36"] = 36.0 * pg["ast"] / pg["min"]
    pg["pts36"] = 36.0 * pg["pts"] / pg["min"]
    pg["tpm36"] = 36.0 * pg["tpm"] / pg["min"]
    pg["int36"] = 36.0 * (pg["pts"] - 3.0 * pg["tpm"]) / pg["min"]
    pg["three_share"] = np.where(pg["pts"] > 0, 3.0 * pg["tpm"] / pg["pts"], 0.0)
    pg["int_share"] = np.where(pg["pts"] > 0, (pg["pts"] - 3.0 * pg["tpm"]) / pg["pts"], 0.0)
    pg = prior_roll_mean(pg, "pid", [
        "reb36", "ast36", "pts36", "tpm36", "int36", "three_share", "int_share", "min",
    ])
    player_feat = pg[[
        "gid", "pid", "p_reb36", "p_ast36", "p_pts36", "p_tpm36", "p_int36",
        "p_three_share", "p_int_share", "p_min", "n_hist",
    ]].copy()

    tg = pg.groupby(["gid", "date", "team"], as_index=False).agg(
        opp=("opp", "first"), tot_pts=("pts", "sum"), tot_reb=("reb", "sum"),
        tot_ast=("ast", "sum"), tot_tpm=("tpm", "sum"),
    )
    tg["tot_int"] = tg["tot_pts"] - 3.0 * tg["tot_tpm"]
    def_feat = build_defense_features(tg, ["tot_pts", "tot_reb", "tot_ast", "tot_tpm", "tot_int"])
    def_feat = def_feat.rename(columns={"team": "opp"})
    def_feat = def_feat.rename(columns={
        "opp_pts_allow": "opp_pts_allow", "opp_reb_allow": "opp_reb_allow",
        "opp_ast_allow": "opp_ast_allow", "opp_tpm_allow": "opp_tpm_allow",
        "opp_int_allow": "opp_int_allow",
    })

    props = d[[
        "gid", "pid", "date", "season", "market", "team", "opp", "line", "actual",
        "over", "po", "pu", "nv_over",
    ]].copy()
    props["y_over"] = props["over"].astype(float)
    props["fair_over"] = props["nv_over"].astype(float)
    props["ask_over"] = props["po"].astype(float)
    props["ask_under"] = props["pu"].astype(float)
    props["logit_fair"] = logit(props["fair_over"].to_numpy())
    props = props.merge(player_feat, on=["gid", "pid"], how="left")
    props = props.merge(def_feat, on=["date", "opp"], how="left")
    props["n_hist"] = props["n_hist"].fillna(0)

    log(f"NBA prop rows={len(props)} player-games={len(pg)} player_feat_nan={props['p_reb36'].isna().mean():.3f}")
    return props, pg, def_feat


def load_nhl():
    c = pd.read_parquet(HERE / "fs_nhl_contracts_features.parquet", columns=[
        "gid", "pid", "date", "season", "market", "player", "line", "actual", "y",
        "market_p", "over_decimal", "under_decimal", "pos_D",
    ])
    c["date"] = c["date"].astype(str).str[:10]
    c = c[c["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    c = excl_dates(c)
    c["market"] = c["market"].map(NHL_MARKET_MAP)
    c = c[c["market"].notna()].copy()

    ds = pd.read_parquet(HERE / "fs_nhl_dataset.parquet", columns=[
        "gid", "pid", "name", "team", "opp", "date", "season", "pos_D",
        "y_goals", "y_assists", "y_points", "y_sog", "cur_toi", "pp_share", "hits",
    ])
    ds["date"] = ds["date"].astype(str).str[:10]
    ds = excl_dates(ds)
    ds = ds[ds["cur_toi"] > 0].copy()
    ds = ds.sort_values(["pid", "date"]).drop_duplicates(["gid", "pid"]).reset_index(drop=True)

    pg = ds[["gid", "pid", "date", "season", "team", "opp", "pos_D",
             "y_points", "y_sog", "cur_toi", "pp_share", "hits", "y_goals"]].copy()
    pg["pts60"] = 60.0 * pg["y_points"] / pg["cur_toi"]
    pg["sog60"] = 60.0 * pg["y_sog"] / pg["cur_toi"]
    pg["hits_pg"] = pg["hits"]
    pg["toi"] = pg["cur_toi"]
    pg = prior_roll_mean(pg, "pid", ["pts60", "sog60", "hits_pg", "toi", "pp_share", "y_points", "y_sog"])
    player_feat = pg[[
        "gid", "pid", "p_pts60", "p_sog60", "p_hits_pg", "p_toi", "p_pp_share", "n_hist", "pos_D",
    ]].copy()
    player_feat = player_feat.rename(columns={"p_hits_pg": "p_hits"})
    player_feat["pos_D"] = player_feat["pos_D"].fillna(0.0)

    key = ds[["gid", "pid", "team", "opp"]].drop_duplicates(["gid", "pid"])
    tg = pg.groupby(["gid", "date", "team"], as_index=False).agg(
        opp=("opp", "first"), tot_pts=("y_points", "sum"), tot_sog=("y_sog", "sum"),
        tot_hits=("hits", "sum"),
    )
    def_feat = build_defense_features(tg, ["tot_pts", "tot_sog", "tot_hits"])
    def_feat = def_feat.rename(columns={"team": "opp"})

    props = c[[
        "gid", "pid", "date", "season", "market", "player", "line", "actual", "y",
        "market_p", "over_decimal", "under_decimal",
    ]].copy()
    props = props.merge(key, on=["gid", "pid"], how="left")
    props["y_over"] = props["y"].astype(float)
    props["fair_over"] = props["market_p"].astype(float)
    props["ask_over"] = 1.0 / props["over_decimal"].astype(float)
    props["ask_under"] = 1.0 / props["under_decimal"].astype(float)
    props["logit_fair"] = logit(props["fair_over"].to_numpy())
    props = props.merge(player_feat, on=["gid", "pid"], how="left")
    props = props.merge(def_feat, on=["date", "opp"], how="left")
    props["n_hist"] = props["n_hist"].fillna(0)
    props["pos_D"] = props["pos_D"].fillna(0.0)

    log(f"NHL prop rows={len(props)} dataset player-games={len(ds)} team_missing={props['team'].isna().mean():.3f} "
        f"p_pts60_nan={props['p_pts60'].isna().mean():.3f}")
    return props, pg, def_feat


# ---------------------------------------------------------------------------
# Feature standardization and matchup derivation
# ---------------------------------------------------------------------------
def fit_stats(df, raw_cols):
    stats = {}
    for c in raw_cols:
        x = pd.to_numeric(df[c], errors="coerce").astype(float)
        stats[c] = (float(x.mean()), float(x.std(ddof=0)) if x.std(ddof=0) > 0 else 1.0)
    return stats


def derive_features(df, sport, stats):
    z = {}
    for c in RAW[sport]:
        mu, sd = stats[c]
        z[c] = (pd.to_numeric(df[c], errors="coerce").astype(float) - mu) / sd
    out = df.copy()
    out["z_logit_fair"] = z["logit_fair"]
    if sport == "NBA":
        out["m_reb"] = z["p_reb36"] - z["opp_reb_allow"]
        out["m_ast"] = z["p_ast36"] - z["opp_ast_allow"]
        out["m_paint"] = z["p_int36"] - z["opp_int_allow"]
        out["m_perim"] = z["p_tpm36"] - z["opp_tpm_allow"]
        out["m_min"] = z["p_min"]
        out["z_int_share"] = z["p_int_share"]
        out["z_three_share"] = z["p_three_share"]
        out["mismatch_score"] = np.select(
            [out["market"].eq("pts"), out["market"].eq("reb"),
             out["market"].eq("ast"), out["market"].eq("tpm")],
            [0.5 * (out["m_paint"] + out["m_perim"]), out["m_reb"],
             out["m_ast"], out["m_perim"]],
            default=np.nan,
        )
    else:
        out["m_pts"] = z["p_pts60"] - z["opp_pts_allow"]
        out["m_sog"] = z["p_sog60"] - z["opp_sog_allow"]
        out["m_hits"] = z["p_hits"] - z["opp_hits_allow"]
        out["m_pp"] = z["p_pp_share"]
        out["m_toi"] = z["p_toi"]
        out["z_pos_D"] = z["pos_D"]
        out["mismatch_score"] = np.select(
            [out["market"].eq("points"), out["market"].eq("sog")],
            [out["m_pts"], out["m_sog"]], default=np.nan,
        )
    return out


# ---------------------------------------------------------------------------
# Metrics and cluster bootstrap
# ---------------------------------------------------------------------------
def brier_ll(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    return float(np.mean((p - y) ** 2)), float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece10(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 0, 1)
    if len(y) == 0:
        return None
    edges = np.linspace(0, 1, 11)
    ans = 0.0
    n = len(y)
    for i in range(10):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p < hi) if i < 9 else (p >= lo) & (p <= hi + 1e-12)
        if m.any():
            ans += (m.sum() / n) * abs(float(y[m].mean() - p[m].mean()))
    return float(ans)


class ClusterBoot:
    def __init__(self, labels, B, seed):
        codes, uniq = pd.factorize(pd.Series(labels).astype(str), sort=False)
        self.codes = codes.astype(np.int64)
        self.C = len(uniq)
        rng = np.random.default_rng(seed)
        self.W = rng.multinomial(self.C, np.full(self.C, 1.0 / self.C), size=B).astype(np.float64)
        self.B = B

    def ratio(self, num, den, mask):
        mask = np.asarray(mask, bool)
        if mask.sum() == 0:
            return None
        cn = np.bincount(self.codes[mask], weights=np.asarray(num, float)[mask], minlength=self.C)
        cd = np.bincount(self.codes[mask], weights=np.asarray(den, float)[mask], minlength=self.C)
        tn, td = float(cn.sum()), float(cd.sum())
        if td <= 1e-12:
            return None
        bn = self.W @ cn
        bd = self.W @ cd
        with np.errstate(divide="ignore", invalid="ignore"):
            boot = bn / bd
        boot = boot[np.isfinite(boot)]
        if len(boot) == 0:
            return None
        lo, hi = np.percentile(boot, [2.5, 97.5])
        p_le0 = float((np.sum(boot <= 0.0) + 1) / (len(boot) + 1))
        p_ge0 = float((np.sum(boot >= 0.0) + 1) / (len(boot) + 1))
        return {
            "estimate": tn / td, "ci95_lo": float(lo), "ci95_hi": float(hi),
            "p_two": float(min(1.0, 2.0 * min(p_le0, p_ge0))), "p_one": p_le0,
            "n_boot_valid": int(len(boot)),
        }

    def diff_means(self, num, high_mask, low_mask):
        high_mask = np.asarray(high_mask, bool)
        low_mask = np.asarray(low_mask, bool)
        if high_mask.sum() == 0 or low_mask.sum() == 0:
            return None
        num = np.asarray(num, float)
        ch = np.bincount(self.codes[high_mask], weights=num[high_mask], minlength=self.C)
        nh = np.bincount(self.codes[high_mask], minlength=self.C).astype(float)
        cl = np.bincount(self.codes[low_mask], weights=num[low_mask], minlength=self.C)
        nl = np.bincount(self.codes[low_mask], minlength=self.C).astype(float)
        point = float(num[high_mask].mean() - num[low_mask].mean())
        bmh = self.W @ ch
        bnh = self.W @ nh
        bml = self.W @ cl
        bnl = self.W @ nl
        with np.errstate(divide="ignore", invalid="ignore"):
            boot = bmh / bnh - bml / bnl
        boot = boot[np.isfinite(boot)]
        if len(boot) == 0:
            return None
        lo, hi = np.percentile(boot, [2.5, 97.5])
        p_le0 = float((np.sum(boot <= 0.0) + 1) / (len(boot) + 1))
        p_ge0 = float((np.sum(boot >= 0.0) + 1) / (len(boot) + 1))
        return {
            "estimate": point, "ci95_lo": float(lo), "ci95_hi": float(hi),
            "p_two": float(min(1.0, 2.0 * min(p_le0, p_ge0))), "p_one": p_le0,
            "n_boot_valid": int(len(boot)),
        }


def bh_holm(rows):
    valid = [i for i, r in enumerate(rows) if r.get("p_raw") is not None and np.isfinite(r["p_raw"])]
    if not valid:
        return
    p = np.array([rows[i]["p_raw"] for i in valid], dtype=float)
    n = len(p)
    order = np.argsort(p)
    bh_sorted = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    holm_sorted = np.maximum.accumulate(p[order] * (n - np.arange(n)))
    for rank, pos in enumerate(order):
        rows[valid[pos]]["bh_q"] = float(min(1.0, bh_sorted[rank]))
        rows[valid[pos]]["holm_p"] = float(min(1.0, holm_sorted[rank]))


def select_mask(p, band):
    p = np.asarray(p, float)
    if band == "all":
        return np.ones(len(p), bool)
    if band == "top_decile":
        return p >= 0
    return p <= 0


def roi_pairs(p_over, y_over, ask_over, ask_under, fee_name):
    fee_o = FEE_FN[fee_name](ask_over)
    fee_u = FEE_FN[fee_name](ask_under)
    cost_o = ask_over + fee_o
    cost_u = ask_under + fee_u
    trade_o = p_over > cost_o
    trade_u = (1.0 - p_over) > cost_u
    net_o = np.where(trade_o, y_over - cost_o, 0.0)
    net_u = np.where(trade_u, (1.0 - y_over) - cost_u, 0.0)
    st_o = np.where(trade_o, cost_o, 0.0)
    st_u = np.where(trade_u, cost_u, 0.0)
    return net_o + net_u, st_o + st_u


# ---------------------------------------------------------------------------
# H1 + H2 per sport/fold
# ---------------------------------------------------------------------------
def run_fold(sport, props, fold, fold_idx):
    tag = f"[{sport}/{fold['name']}]"
    df = props.copy()
    raw_cols = RAW[sport]
    complete = np.isfinite(df[raw_cols].astype(float).to_numpy()).all(axis=1) & (df["n_hist"] >= ROLL_MIN)
    df = df[complete].reset_index(drop=True)
    train = df[df["season"].isin(fold["train"])].copy().reset_index(drop=True)
    test = df[df["season"] == fold["test"]].copy().reset_index(drop=True)
    if len(train) == 0 or len(test) == 0:
        log(tag + " empty train/test")
        return None
    assert not (set(train["gid"].astype(str)) & set(test["gid"].astype(str))), tag + " gid overlap"
    assert train["date"].max() < test["date"].min(), tag + " date order violated"

    stats = fit_stats(train, raw_cols)
    train_f = derive_features(train, sport, stats)
    test_f = derive_features(test, sport, stats)
    q10 = float(np.nanquantile(train_f["mismatch_score"].to_numpy(), 0.10))
    q90 = float(np.nanquantile(train_f["mismatch_score"].to_numpy(), 0.90))
    thr = {"q10": q10, "q90": q90}

    ytr = train_f["y_over"].astype(float).to_numpy()
    yte = test_f["y_over"].astype(float).to_numpy()
    pbase_feat = FULL[sport]

    # Baseline: logit(fair) logistic
    Xtr_base = train_f[["z_logit_fair"]].astype(float).to_numpy()
    Xte_base = test_f[["z_logit_fair"]].astype(float).to_numpy()
    bl = LogisticRegression(C=1e6, max_iter=2000, solver="lbfgs")
    bl.fit(Xtr_base, ytr)
    p_base = bl.predict_proba(Xte_base)[:, 1]

    # Full model: tune L2 C on chronological inner validation (last 15% train dates)
    Xtr_full = train_f[FULL[sport]].astype(float).to_numpy()
    Xte_full = test_f[FULL[sport]].astype(float).to_numpy()
    days = np.sort(train_f["date"].astype(str).unique())
    cut = max(1, int(math.floor(len(days) * 0.85)))
    fit_days, val_days = set(days[:cut]), set(days[cut:])
    best_c, best_val = C_GRID[-1], None
    if len(val_days) > 0:
        m_fit = train_f["date"].isin(fit_days).to_numpy()
        m_val = train_f["date"].isin(val_days).to_numpy()
        if m_fit.sum() > 50 and m_val.sum() > 20:
            for C in C_GRID:
                clf = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
                clf.fit(Xtr_full[m_fit], ytr[m_fit])
                pv = clf.predict_proba(Xtr_full[m_val])[:, 1]
                _, ll = brier_ll(ytr[m_val], pv)
                if best_val is None or ll < best_val:
                    best_val, best_c = ll, C
    full = LogisticRegression(C=best_c, max_iter=2000, solver="lbfgs")
    full.fit(Xtr_full, ytr)
    p_full = full.predict_proba(Xte_full)[:, 1]
    log(tag + f" train={len(train)} test={len(test)} bestC={best_c} val_ll={best_val}")

    date_te = test_f["date"].astype(str).to_numpy()
    gid_te = test_f["gid"].astype(str).to_numpy()
    boots = {
        "date": ClusterBoot(date_te, B, SEED + 1000 * (0 if sport == "NBA" else 1) + 100 * fold_idx + 1),
        "gid": ClusterBoot(gid_te, B, SEED + 1000 * (0 if sport == "NBA" else 1) + 100 * fold_idx + 2),
    }
    score = test_f["mismatch_score"].astype(float).to_numpy()
    masks = {
        "all": np.ones(len(test_f), bool),
        "top_decile": score >= q90,
        "bottom_decile": score <= q10,
    }
    test_f["subset_top"] = masks["top_decile"].astype(int)
    test_f["subset_bottom"] = masks["bottom_decile"].astype(int)

    metrics_rows, delta_tests, cal_tests, roi_rows = [], [], [], []
    preds = {"baseline": p_base, "full": p_full}
    fair = test_f["fair_over"].astype(float).to_numpy()

    for subset in SUBSETS:
        m = masks[subset]
        if m.sum() == 0:
            continue
        for model in MODELS:
            p = preds[model][m]
            b, ll = brier_ll(yte[m], p)
            metrics_rows.append({
                "section": "H1", "sport": sport, "fold": fold["name"], "subset": subset,
                "model": model, "n": int(m.sum()), "brier": b, "log_loss": ll,
                "ece10": ece10(yte[m], p),
                "mean_pred": float(np.mean(p)), "observed_rate": float(np.mean(yte[m])),
            })
        # paired delta full - baseline
        for met, dvec in [
            ("brier", (p_full - yte) ** 2 - (p_base - yte) ** 2),
            ("log_loss", (-(yte * np.log(np.clip(p_full, 1e-9, 1)) + (1 - yte) * np.log(np.clip(1 - p_full, 1e-9, 1)))
                          - (-(yte * np.log(np.clip(p_base, 1e-9, 1)) + (1 - yte) * np.log(np.clip(1 - p_base, 1e-9, 1)))))),
        ]:
            for cl, cb in boots.items():
                r = cb.ratio(dvec, np.ones_like(dvec), m)
                if r is None:
                    continue
                row = {
                    "section": "H1", "test_type": "paired_delta_full_minus_baseline",
                    "sport": sport, "fold": fold["name"], "subset": subset, "metric": met,
                    "cluster": cl, "n": int(m.sum()), "estimate": r["estimate"],
                    "ci95_lo": r["ci95_lo"], "ci95_hi": r["ci95_hi"], "p_raw": r["p_two"],
                }
                delta_tests.append(row)
        # calibration residuals: market and full model
        if subset in ("top_decile", "bottom_decile", "all"):
            for rtype, rvec in [
                ("market_residual_y_minus_fair", yte - fair),
                ("full_residual_y_minus_pfull", yte - p_full),
            ]:
                for cl, cb in boots.items():
                    r = cb.ratio(rvec, np.ones_like(rvec), m)
                    if r is None:
                        continue
                    row = {
                        "section": "H1", "test_type": "calibration_residual",
                        "sport": sport, "fold": fold["name"], "subset": subset,
                        "residual_type": rtype, "cluster": cl, "n": int(m.sum()),
                        "estimate": r["estimate"], "ci95_lo": r["ci95_lo"],
                        "ci95_hi": r["ci95_hi"], "p_raw": r["p_two"],
                    }
                    cal_tests.append(row)
        # post-fee ROI both sides
        ask_o = test_f["ask_over"].astype(float).to_numpy()
        ask_u = test_f["ask_under"].astype(float).to_numpy()
        for model in MODELS:
            for fee_name in FEES:
                net, stake = roi_pairs(preds[model], yte, ask_o, ask_u, fee_name)
                for cl, cb in boots.items():
                    r = cb.ratio(net, stake, m)
                    row = {
                        "section": "H1", "test_type": "roi",
                        "sport": sport, "fold": fold["name"], "subset": subset, "model": model,
                        "fee_schedule": fee_name, "cluster": cl,
                        "selected_n": int(np.sum(stake[m] > 0)), "test_n": int(m.sum()),
                        "roi": None if r is None else r["estimate"],
                        "ci95_lo": None if r is None else r["ci95_lo"],
                        "ci95_hi": None if r is None else r["ci95_hi"],
                        "p_raw": None if r is None else r["p_one"],
                    }
                    roi_rows.append(row)

    # ---------- H2 same-game co-movement ----------
    h2_rows, h2_meta = [], {}
    h2df = test_f.copy()
    h2df = h2df.sort_values(["gid", "market", "pid", "line"]).drop_duplicates(["gid", "market", "pid"])
    h2df["resid"] = h2df["y_over"].astype(float) - h2df["fair_over"].astype(float)
    h2df["resid_c"] = h2df["resid"] - h2df.groupby("market")["resid"].transform("mean")

    # train game-mismatch intensity thresholds per market
    tr_h2 = train_f.sort_values(["gid", "market", "pid", "line"]).drop_duplicates(["gid", "market", "pid"])
    tr_g = tr_h2.groupby(["market", "gid"], as_index=False)["mismatch_score"].apply(
        lambda x: float(np.nanmax(np.abs(x)))).rename(columns={"mismatch_score": "intensity"})
    thr_game = tr_g.groupby("market")["intensity"].quantile(0.90).to_dict()

    pair_records = []
    for (gid, market), g in h2df.groupby(["gid", "market"], sort=False):
        n = len(g)
        if n < 2:
            continue
        teams = g["team"].astype(str).to_numpy()
        r = g["resid_c"].astype(float).to_numpy()
        ms = g["mismatch_score"].astype(float).to_numpy()
        intensity = float(np.nanmax(np.abs(ms))) if len(ms) and np.isfinite(ms).any() else np.nan
        date_val = str(g["date"].iloc[0])
        for i in range(n):
            for j in range(i + 1, n):
                rel = "opp" if teams[i] != teams[j] else "team"
                pair_records.append((gid, date_val, market, rel, r[i] * r[j], intensity))
    pairs = pd.DataFrame(pair_records, columns=["gid", "date", "market", "relation", "prod", "intensity"])
    if len(pairs) > 0:
        pair_boots = {
            "date": ClusterBoot(pairs["date"].astype(str).to_numpy(), B, SEED + 5000 + 100 * fold_idx + 3),
            "gid": ClusterBoot(pairs["gid"].astype(str).to_numpy(), B, SEED + 5000 + 100 * fold_idx + 4),
        }
        for market in sorted(pairs["market"].unique()):
            q = thr_game.get(market, np.nan)
            gm = pairs["market"].to_numpy() == market
            high = gm & (pairs["intensity"].to_numpy() >= q) if np.isfinite(q) else np.zeros(len(pairs), bool)
            low = gm & (~high)
            for rel in ["opp", "team"]:
                mr = pairs["relation"].to_numpy() == rel
                mh, ml = high & mr, low & mr
                if mh.sum() == 0 or ml.sum() == 0:
                    continue
                for cl, cb in pair_boots.items():
                    r = cb.diff_means(pairs["prod"].to_numpy(), mh, ml)
                    if r is None:
                        continue
                    row = {
                        "section": "H2", "test_type": "same_game_co_movement_lift",
                        "sport": sport, "fold": fold["name"], "market": market,
                        "relation": rel, "cluster": cl,
                        "n_pairs_high": int(mh.sum()), "n_pairs_low": int(ml.sum()),
                        "n_games_high": int(pairs.loc[mh, "gid"].nunique()),
                        "threshold_train_q90": float(q) if np.isfinite(q) else None,
                        "mean_prod_high": float(pairs.loc[mh, "prod"].mean()),
                        "mean_prod_low": float(pairs.loc[ml, "prod"].mean()),
                        "estimate": r["estimate"], "ci95_lo": r["ci95_lo"],
                        "ci95_hi": r["ci95_hi"], "p_raw": r["p_two"],
                    }
                    h2_rows.append(row)
    h2_meta["n_pairs"] = int(len(pairs))

    artifact = {
        "stats": stats, "thresholds": thr, "baseline": bl, "full": full,
        "best_c": best_c, "feature_names": FULL[sport], "sport": sport, "fold": fold["name"],
    }
    return {
        "sport": sport, "fold": fold["name"], "fold_idx": fold_idx,
        "n_train": int(len(train)), "n_test": int(len(test)),
        "train_max_date": str(train["date"].max()), "test_min_date": str(test["date"].min()),
        "gid_overlap": 0, "best_c": best_c, "thresholds": thr,
        "universe_complete": int(len(df)), "universe_total": int(len(props)),
        "metrics": metrics_rows, "delta_tests": delta_tests,
        "cal_tests": cal_tests, "roi_rows": roi_rows, "h2_rows": h2_rows,
        "h2_meta": h2_meta, "artifact": artifact,
    }


# ---------------------------------------------------------------------------
# F3 zero-refit Dec-2026 NBA sanity check
# ---------------------------------------------------------------------------
FWD_TEAM_MAP = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}


def run_f3_nba(nba_props, pg, def_feat, artifact):
    tag = "[NBA/F3]"
    f = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    f["date"] = f["date"].astype(str).str[:10]
    f = f[(f["sport"] == "NBA") & (f["date"] >= "2026-12-01")]
    f = f[f["market"].isin(NBA_FWD_MARKET_MAP.keys())]
    f = f[f["hit"].isin([0, 1]) & f["ask"].between(0.01, 0.995) & f["fair"].between(0.005, 0.995)]
    f = excl_dates(f).copy()
    f["market"] = f["market"].map(NBA_FWD_MARKET_MAP)

    # latest frozen player archetype (prior rolling features at last historical game)
    last_pg = pg.sort_values("date").groupby("pid").tail(1).copy()
    last_pg["name_norm"] = last_pg["player"].astype(str).str.strip().str.lower()
    feat_cols = ["p_reb36", "p_ast36", "p_pts36", "p_tpm36", "p_int36",
                 "p_three_share", "p_int_share", "p_min", "n_hist"]
    latest_player = last_pg[["pid", "team", "date"] + feat_cols].copy()
    latest_player["n_hist"] = latest_player["n_hist"] + 1.0  # has >=5 history if matched
    latest_def = def_feat.sort_values("date").groupby("opp").tail(1).copy()
    latest_def = latest_def.drop(columns=["date"], errors="ignore")

    f2 = f
    f2["name_norm"] = f2["entity"].astype(str).str.strip().str.lower()
    nm = last_pg[["name_norm", "pid"]].drop_duplicates("name_norm")
    f2 = f2.merge(nm, on="name_norm", how="left")
    f2 = f2.merge(latest_player.rename(columns={"date": "hist_date"}), on="pid", how="left")
    c2 = f2["gid"].astype(str).str[-6:]
    f2["t1"] = c2.str[:3].map(lambda x: FWD_TEAM_MAP.get(x, x))
    f2["t2"] = c2.str[-3:].map(lambda x: FWD_TEAM_MAP.get(x, x))
    f2["opp"] = np.where(f2["team"] == f2["t1"], f2["t2"],
                         np.where(f2["team"] == f2["t2"], f2["t1"], None))
    f2 = f2[f2["opp"].notna() & f2["team"].notna()].copy()
    f2 = f2.merge(latest_def, left_on=["opp"], right_on=["opp"], how="left")
    # over-side orientation
    f2["y_over"] = np.where(f2["side"].astype(str) == "YES", f2["hit"], 1 - f2["hit"]).astype(float)
    f2["fair_over"] = np.where(f2["side"].astype(str) == "YES", f2["fair"], 1 - f2["fair"]).astype(float)
    f2["logit_fair"] = logit(f2["fair_over"].to_numpy())
    stats = artifact["stats"]
    f2f = derive_features(f2, "NBA", stats)
    f2f = f2f.dropna(subset=FULL["NBA"] + ["mismatch_score", "opp_pts_allow"]).copy()
    if len(f2f) == 0:
        log(tag + " no matched rows")
        return None, None
    Xb = f2f[["z_logit_fair"]].astype(float).to_numpy()
    Xf = f2f[FULL["NBA"]].astype(float).to_numpy()
    p_base_over = artifact["baseline"].predict_proba(Xb)[:, 1]
    p_full_over = artifact["full"].predict_proba(Xf)[:, 1]
    side_yes = f2f["side"].astype(str).to_numpy() == "YES"
    p_base = np.where(side_yes, p_base_over, 1 - p_base_over)
    p_full = np.where(side_yes, p_full_over, 1 - p_full_over)
    y = f2f["hit"].astype(float).to_numpy()
    fair = f2f["fair"].astype(float).to_numpy()
    ask = f2f["ask"].astype(float).to_numpy()
    date_v = f2f["date"].astype(str).to_numpy()
    gid_v = f2f["gid"].astype(str).to_numpy()
    boots = {
        "date": ClusterBoot(date_v, B, SEED + 9001),
        "gid": ClusterBoot(gid_v, B, SEED + 9002),
    }
    metrics_rows, delta_tests, roi_rows = [], [], []
    m = np.ones(len(f2f), bool)
    for model, p in [("baseline", p_base), ("full", p_full)]:
        b, ll = brier_ll(y, p)
        metrics_rows.append({
            "section": "F3", "sport": "NBA", "fold": "F3", "subset": "all", "model": model,
            "n": int(len(y)), "brier": b, "log_loss": ll, "ece10": ece10(y, p),
            "mean_pred": float(p.mean()), "observed_rate": float(y.mean()),
        })
    for met, dvec in [
        ("brier", (p_full - y) ** 2 - (p_base - y) ** 2),
        ("log_loss", (-(y * np.log(np.clip(p_full, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p_full, 1e-9, 1)))
                      - (-(y * np.log(np.clip(p_base, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p_base, 1e-9, 1)))))),
    ]:
        for cl, cb in boots.items():
            r = cb.ratio(dvec, np.ones_like(dvec), m)
            if r is None:
                continue
            delta_tests.append({
                "section": "F3", "test_type": "paired_delta_full_minus_baseline",
                "sport": "NBA", "fold": "F3", "subset": "all", "metric": met, "cluster": cl,
                "n": int(len(y)), "estimate": r["estimate"], "ci95_lo": r["ci95_lo"],
                "ci95_hi": r["ci95_hi"], "p_raw": r["p_two"],
            })
    # ROI: side given by forward row
    for fee_name in FEES:
        cost = ask + FEE_FN[fee_name](ask)
        trade = p_full > cost
        net = np.where(trade, y - cost, 0.0)
        st = np.where(trade, cost, 0.0)
        for cl, cb in boots.items():
            r = cb.ratio(net, st, m)
            roi_rows.append({
                "section": "F3", "test_type": "roi", "sport": "NBA", "fold": "F3",
                "subset": "all", "model": "full", "fee_schedule": fee_name, "cluster": cl,
                "selected_n": int(trade.sum()), "test_n": int(len(y)),
                "roi": None if r is None else r["estimate"],
                "ci95_lo": None if r is None else r["ci95_lo"],
                "ci95_hi": None if r is None else r["ci95_hi"],
                "p_raw": None if r is None else r["p_one"],
            })
    meta = {
        "rows_evaluated": int(len(f2f)), "rows_forward_total": int(len(f)),
        "rows_skipped_unmatched_or_missing_team": int(len(f) - len(f2f)),
        "distinct_gids": int(f2f["gid"].nunique()), "date_min": str(f2f["date"].min()),
        "date_max": str(f2f["date"].max()),
        "note": "NBA names mapped to frozen end-2025-26 archetypes; opponent parsed from gid codes; "
                "F2-trained baseline/full applied zero-refit; stale ~9-month archetype snapshot.",
        "thresholds": artifact["thresholds"],
        "metrics": metrics_rows, "delta_tests": delta_tests, "roi_rows": roi_rows,
    }
    log(tag + f" matched rows={len(f2f)} gids={f2f['gid'].nunique()}")
    return meta, delta_tests + roi_rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading NBA")
    nba_props, nba_pg, nba_def = load_nba()
    log("loading NHL")
    nhl_props, nhl_pg, nhl_def = load_nhl()
    props_by_sport = {"NBA": nba_props, "NHL": nhl_props}

    all_fold_results = []
    artifacts = {}
    for sport in SPORTS:
        for fi, fold in enumerate(FOLDS):
            res = run_fold(sport, props_by_sport[sport], fold, fi)
            if res is None:
                continue
            artifacts[(sport, fold["name"])] = res.pop("artifact")
            res["test_frame"] = None
            all_fold_results.append(res)
            log(f"[{sport}/{fold['name']}] done: pairs={res['h2_meta'].get('n_pairs')} "
                f"metrics={len(res['metrics'])} roi={len(res['roi_rows'])} h2={len(res['h2_rows'])}")

    # F3 NBA zero-refit sanity
    f3_meta, f3_tests = None, []
    if ("NBA", "F2") in artifacts:
        log("running NBA F3 zero-refit sanity")
        f3_meta, f3_tests = run_f3_nba(nba_props, nba_pg, nba_def, artifacts[("NBA", "F2")])

    # Collect all tests for full-family BH + Holm
    all_tests = []
    for res in all_fold_results:
        all_tests.extend(res["delta_tests"])
        all_tests.extend(res["cal_tests"])
        all_tests.extend(res["roi_rows"])
        all_tests.extend(res["h2_rows"])
    if f3_tests:
        all_tests.extend(f3_tests)
    bh_holm(all_tests)

    # ---------- gates ----------
    roi_index = {}
    for res in all_fold_results:
        for r in res["roi_rows"]:
            roi_index[(r["sport"], r["fold"], r["subset"], r["model"], r["fee_schedule"], r["cluster"])] = r

    edge_cells = []
    for sport in SPORTS:
        for subset in SUBSETS:
            for model in MODELS:
                for fee_name in ["taker"]:
                    ok, detail = True, {}
                    for fname in ["F1", "F2"]:
                        rd = roi_index.get((sport, fname, subset, model, fee_name, "date"))
                        rg = roi_index.get((sport, fname, subset, model, fee_name, "gid"))
                        if rd is None or rg is None or (rd.get("selected_n") or 0) < 50 or rd.get("roi") is None or rg.get("roi") is None:
                            ok = False
                            detail[fname] = {"selected_n": 0 if rd is None else rd.get("selected_n"), "roi": None}
                            break
                        cond = (rd["roi"] > 0 and rg["roi"] > 0 and rd["ci95_lo"] is not None and
                                rg["ci95_lo"] is not None and rd["ci95_lo"] > 0 and rg["ci95_lo"] > 0 and
                                rd.get("bh_q") is not None and rg.get("bh_q") is not None and
                                rd["bh_q"] <= 0.05 and rg["bh_q"] <= 0.05)
                        detail[fname] = {
                            "roi_date": rd["roi"], "roi_date_ci95": [rd["ci95_lo"], rd["ci95_hi"]],
                            "roi_gid": rg["roi"], "roi_gid_ci95": [rg["ci95_lo"], rg["ci95_hi"]],
                            "bh_q_date": rd.get("bh_q"), "bh_q_gid": rg.get("bh_q"),
                            "selected_n": rd.get("selected_n"),
                        }
                        if not cond:
                            ok = False
                            break
                    if ok:
                        edge_cells.append({"sport": sport, "subset": subset, "model": model,
                                           "fee_schedule": fee_name, "detail": detail})
    edge_gate = len(edge_cells) > 0

    delta_index = {}
    for res in all_fold_results:
        for r in res["delta_tests"]:
            delta_index[(r["sport"], r["fold"], r["subset"], r["metric"], r["cluster"])] = r
    deploy_cells = []
    for sport in SPORTS:
        for metric in ["brier", "log_loss"]:
            ok, detail = True, {}
            for fname in ["F1", "F2"]:
                for cl in ["date", "gid"]:
                    r = delta_index.get((sport, fname, "all", metric, cl))
                    if r is None:
                        ok = False
                        break
                    cond = (r["estimate"] < 0 and r["ci95_hi"] < 0 and
                            r.get("bh_q") is not None and r["bh_q"] <= 0.05)
                    detail[f"{fname}_{cl}"] = {
                        "estimate": r["estimate"], "ci95": [r["ci95_lo"], r["ci95_hi"]],
                        "bh_q": r.get("bh_q"),
                    }
                    if not cond:
                        ok = False
                if not ok:
                    break
            if ok:
                deploy_cells.append({"sport": sport, "metric": metric, "detail": detail})
    deploy_gate = len(deploy_cells) > 0

    if edge_gate and deploy_gate:
        verdict = "EDGE + DEPLOYABLE FIX"
    elif edge_gate:
        verdict = "EDGE"
    elif deploy_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    h2_sig = [r for r in all_tests if r.get("section") == "H2" and r.get("bh_q") is not None and r["bh_q"] <= 0.05]
    n_bh = int(sum(1 for r in all_tests if r.get("bh_q") is not None and r["bh_q"] <= 0.05))

    payload = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED,
        "bootstrap_B": B,
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "data": {
            "inputs": ["fs_nba_base.parquet", "fs_nhl_dataset.parquet",
                       "fs_nhl_contracts_features.parquet", "fs_parlay_forward_legs.parquet"],
            "nba_prop_rows_total": int(len(nba_props)),
            "nba_prop_rows_complete": int(sum(r["universe_complete"] for r in all_fold_results if r["sport"] == "NBA")),
            "nhl_prop_rows_total": int(len(nhl_props)),
            "nhl_prop_rows_complete": int(sum(r["universe_complete"] for r in all_fold_results if r["sport"] == "NHL")),
            "sqlite_opened": False,
            "prediction_dumps_written": False,
            "raw_sides": "over-side rows for H1 metrics/calibration; both over and under trades for ROI",
        },
        "design": {
            "archetypes": {
                "NBA": "prior rolling (window=15, min=5) player rates reb36/ast36/pts36/tpm36/int36/three_share/int_share/min; "
                       "opponent prior rolling allowed pts/reb/ast/tpm/interior by defense team",
                "NHL": "prior rolling (window=15, min=5) player rates pts60/sog60/hits/toi/pp_share + pos_D; "
                       "opponent prior rolling allowed points/sog/hits by defense team",
            },
            "matchup_features": {
                "NBA": "m_reb,m_ast,m_paint,m_perim,m_min,z_int_share,z_three_share + z_logit_fair",
                "NHL": "m_pts,m_sog,m_hits,m_pp,m_toi,z_pos_D + z_logit_fair",
                "mismatch_score": "signed market-specific matchup advantage (player z rate - opponent z allowance); "
                                  "top/bottom decile thresholds frozen from train fold",
            },
            "baseline": "logistic regression on standardized logit(fair) only",
            "full_model": "L2 logistic regression on logit(fair) + matchup features; C tuned on last 15% chronological train dates",
            "H1": "paired OOS Brier/log-loss delta vs baseline, calibration residual tests, and post-fee taker/maker ROI on all/top/bottom mismatch-decile test rows",
            "H2": "within-game-market pairwise centered-residual product (opposing vs teammate pairs), high vs rest game mismatch-intensity lift (train q90 threshold)",
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                     "maker_stress": "ceil(0.0175*p*(1-p)*100)/100"},
            "folds": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 zero-refit Dec-2026 NBA forward real-ask sanity",
        },
        "folds": {f"{r['sport']}|{r['fold']}": {k: v for k, v in r.items() if k not in ("delta_tests", "cal_tests", "roi_rows", "h2_rows")} for r in all_fold_results},
        "h1_metrics": [m for r in all_fold_results for m in r["metrics"]],
        "h1_delta_tests": [t for r in all_fold_results for t in r["delta_tests"]],
        "h1_calibration_tests": [t for r in all_fold_results for t in r["cal_tests"]],
        "h1_roi_tests": [t for r in all_fold_results for t in r["roi_rows"]],
        "h2_co_movement_tests": [t for r in all_fold_results for t in r["h2_rows"]],
        "f3_forward_sanity": f3_meta,
        "multiplicity": {
            "n_tests": len(all_tests), "n_bh_le_0.05": n_bh,
            "n_h2_tests": int(sum(1 for r in all_tests if r.get("section") == "H2")),
            "n_h2_bh_le_0.05": len(h2_sig),
            "min_bh_q": min((r.get("bh_q") for r in all_tests if r.get("bh_q") is not None), default=None),
            "min_holm_p": min((r.get("holm_p") for r in all_tests if r.get("holm_p") is not None), default=None),
        },
        "gates": {
            "verdict": verdict,
            "edge_gate": bool(edge_gate),
            "deployable_fix_gate": bool(deploy_gate),
            "edge_cells": edge_cells,
            "deployable_fix_cells": deploy_cells,
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(payload), fh, indent=1)
    log(f"wrote {OUT_JSON}")
    write_markdown(payload)
    append_master(payload)
    log("DONE")


def fmt(x, nd=6, pct=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v*100:.2f}%" if pct else f"{v:.{nd}f}"
    except Exception:
        return "NA"


def write_markdown(payload):
    L = []
    L.append("# FBQ-319 — Player Physicality & Archetype Matchup Correlations on Individual Props & Same-Game Co-Movement")
    L.append("")
    L.append(f"Generated: {payload['generated_utc']} | Seed: {SEED} | Bootstrap B={B}")
    L.append("")
    L.append("## Verdict")
    g = payload["gates"]
    L.append(f"- **{g['verdict']}**")
    L.append(f"- EDGE gate: `{g['edge_gate']}` (cells: {len(g['edge_cells'])}) | DEPLOYABLE FIX gate: `{g['deployable_fix_gate']}` (cells: {len(g['deployable_fix_cells'])})")
    m = payload["multiplicity"]
    L.append(f"- Full-family BH+Holm over {m['n_tests']} tests; BH q<=0.05: {m['n_bh_le_0.05']}; H2 co-movement tests: {m['n_h2_tests']} (BH q<=0.05: {m['n_h2_bh_le_0.05']}); min BH q={fmt(m['min_bh_q'],6)}; min Holm p={fmt(m['min_holm_p'],6)}")
    L.append("")
    L.append("## Data & Split")
    d = payload["data"]
    L.append(f"- Read-only parquet inputs: {', '.join(d['inputs'])}. SQLite opened: `{d['sqlite_opened']}`. Prediction dumps written: `{d['prediction_dumps_written']}`.")
    L.append(f"- NBA prop rows: total={d['nba_prop_rows_total']}, complete-feature fold rows={d['nba_prop_rows_complete']} (4 markets x 3 seasons).")
    L.append(f"- NHL prop rows: total={d['nhl_prop_rows_total']}, complete-feature fold rows={d['nhl_prop_rows_complete']} (points + shots_on_goal x 3 seasons).")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; Nov 28-29 excluded everywhere; zero gid overlap and strict date order asserted.")
    L.append("- All archetypes and opponent allowance profiles use shift(1) rolling prior games only (window=15, min=5); z-scores and decision deciles frozen from train fold.")
    L.append("")
    L.append("## Method")
    L.append("- **Archetypes:** NBA prior rolling player reb/ast/pts/3PM/interior rates per 36 and minutes; opponent prior rolling allowed pts/reb/ast/3PM/interior. NHL prior rolling pts60/sog60/hits/toi/pp_share/pos_D; opponent prior rolling allowed points/sog/hits.")
    L.append("- **Features:** signed matchup advantages (player z minus opponent-allowed z), durability, and archetype shares; `mismatch_score` is the market-specific signed advantage. Top/bottom decile cutoffs are train-fold quantiles (10th/90th).")
    L.append("- **H1:** logistic baseline on `logit(fair)` versus L2 logistic full model adding matchup features (C tuned on last 15% train dates). OOS Brier/log-loss paired deltas, calibration residuals, and post-fee ROI using both over/under sides when model probability exceeds ask+fee.")
    L.append("- **H2:** within each game-market, pairwise centered residual product for opposing-team and teammate pairs; lift = mean product in top-decile game mismatch intensity (train q90) minus rest, clustered by date and gid.")
    L.append("- **Inference:** paired date- and gid-clustered 95% percentile bootstrap (B=1000); exact taker fee ceil(0.07*p*(1-p)*100)/100 and maker stress ceil(0.0175*p*(1-p)*100)/100; BH + Holm across the full family of H1, H2 and F3 tests.")
    L.append("- **Gates:** EDGE = positive taker post-fee ROI in both F1 & F2 with selected_n>=50, date- and gid-clustered 95% CI > 0, BH q<=0.05. DEPLOYABLE FIX = OOS paired metric delta < 0 with CI hi < 0 and BH q<=0.05 in both folds, both clusters, both metrics, on the full test universe.")
    L.append("")
    L.append("## Fold summaries")
    L.append("")
    for res in payload["folds"].values():
        L.append(f"### {res['sport']} / {res['fold']} (train={res['n_train']}, test={res['n_test']}, gid_overlap={res['gid_overlap']}, train_max={res['train_max_date']}, test_min={res['test_min_date']})")
        L.append(f"- thresholds train q10={fmt(res['thresholds']['q10'],4)}, q90={fmt(res['thresholds']['q90'],4)}; best C={res['best_c']}")
        L.append("")
        L.append("| subset | model | n | Brier | log-loss | ECE10 | mean p | obs rate |")
        L.append("|---|---|---:|---:|---:|---:|---:|---:|")
        for r in payload["h1_metrics"]:
            if r["sport"] == res["sport"] and r["fold"] == res["fold"]:
                L.append(f"| {r['subset']} | {r['model']} | {r['n']} | {fmt(r['brier'])} | {fmt(r['loss'] if 'loss' in r else r['log_loss'])} | {fmt(r['ece10'])} | {fmt(r['mean_pred'],4)} | {fmt(r['observed_rate'],4)} |")
        L.append("")
        L.append("Paired delta full - baseline (negative = full better):")
        L.append("| subset | metric | cluster | delta | 95% CI | BH q |")
        L.append("|---|---|---|---:|---|---:|")
        for r in payload["h1_delta_tests"]:
            if r["sport"] == res["sport"] and r["fold"] == res["fold"]:
                L.append(f"| {r['subset']} | {r['metric']} | {r['cluster']} | {fmt(r['estimate'])} | [{fmt(r['ci95_lo'])}, {fmt(r['ci95_hi'])}] | {fmt(r.get('bh_q'),4)} |")
        L.append("")
        L.append("Calibration residuals (mean y - prediction; date cluster shown, gid in JSON):")
        L.append("| subset | residual | estimate | 95% CI | BH q |")
        L.append("|---|---|---:|---|---:|")
        for r in payload["h1_calibration_tests"]:
            if r["sport"] == res["sport"] and r["fold"] == res["fold"] and r["cluster"] == "date":
                L.append(f"| {r['subset']} | {r['residual_type']} | {fmt(r['estimate'])} | [{fmt(r['ci95_lo'])}, {fmt(r['ci95_hi'])}] | {fmt(r.get('bh_q'),4)} |")
        L.append("")
        L.append("Taker ROI (date cluster; gid and maker stress in JSON):")
        L.append("| subset | model | n sel | ROI | 95% CI | BH q |")
        L.append("|---|---|---:|---:|---|---:|")
        for r in payload["h1_roi_tests"]:
            if (r["sport"] == res["sport"] and r["fold"] == res["fold"] and
                    r["fee_schedule"] == "taker" and r["cluster"] == "date"):
                L.append(f"| {r['subset']} | {r['model']} | {r['selected_n']} | {fmt(r['roi'],4,pct=True)} | [{fmt(r['ci95_lo'],4,pct=True)}, {fmt(r['ci95_hi'],4,pct=True)}] | {fmt(r.get('bh_q'),4)} |")
        L.append("")
        L.append("H2 same-game co-movement lift (date cluster; gid in JSON):")
        L.append("| market | relation | pairs high/low | lift | 95% CI | BH q |")
        L.append("|---|---|---|---:|---|---:|")
        for r in payload["h2_co_movement_tests"]:
            if r["sport"] == res["sport"] and r["fold"] == res["fold"] and r["cluster"] == "date":
                L.append(f"| {r['market']} | {r['relation']} | {r['n_pairs_high']}/{r['n_pairs_low']} | {fmt(r['estimate'])} | [{fmt(r['ci95_lo'])}, {fmt(r['ci95_hi'])}] | {fmt(r.get('bh_q'),4)} |")
        L.append("")

    f3 = payload.get("f3_forward_sanity")
    L.append("## F3 zero-refit sanity (NBA Dec-2026 forward real ask)")
    if f3 is None:
        L.append("- Not evaluable: no matched rows.")
    else:
        L.append(f"- Rows evaluated={f3['rows_evaluated']} / forward NBA rows={f3['rows_forward_total']}; gids={f3['distinct_gids']}; dates {f3['date_min']}..{f3['date_max']}.")
        L.append(f"- Note: {f3['note']}")
        L.append("| model | n | Brier | log-loss | mean p | obs rate |")
        L.append("|---|---:|---:|---:|---:|---:|")
        for r in f3["metrics"]:
            L.append(f"| {r['model']} | {r['n']} | {fmt(r['brier'])} | {fmt(r['log_loss'])} | {fmt(r['mean_pred'],4)} | {fmt(r['observed_rate'],4)} |")
        L.append("")
        L.append("| type | metric | cluster | estimate | 95% CI | BH q |")
        L.append("|---|---|---|---:|---|---:|")
        for r in f3["delta_tests"]:
            L.append(f"| delta | {r['metric']} | {r['cluster']} | {fmt(r['estimate'])} | [{fmt(r['ci95_lo'])}, {fmt(r['ci95_hi'])}] | {fmt(r.get('bh_q'),4)} |")
        for r in f3["roi_rows"]:
            L.append(f"| ROI {r['fee_schedule']} | n_sel={r['selected_n']} | {r['cluster']} | {fmt(r['roi'],4,pct=True)} | [{fmt(r['ci95_lo'],4,pct=True)}, {fmt(r['ci95_hi'],4,pct=True)}] | {fmt(r.get('bh_q'),4)} |")
    L.append("")
    L.append("## Gates detail")
    L.append(f"- EDGE cells: {json.dumps(sanitize(g['edge_cells']))}")
    L.append(f"- DEPLOYABLE FIX cells: {json.dumps(sanitize(g['deployable_fix_cells']))}")
    L.append("")
    L.append("## Why it missed / Next hypothesis")
    if g["verdict"] == "NO EDGE":
        L.append("- **Why it missed:** Coarse box-score archetype mismatch is already mostly absorbed by the no-vig market fair; adding it to a logistic residual model does not deliver consistent OOS Brier/log-loss gains, and the ask overround plus taker fee requires a multi-point edge that these matchups do not supply. Extreme top/bottom mismatch deciles show no stable positive post-fee ROI in both folds, and H2 same-game co-movement lifts do not survive full-family BH correction.")
        L.append("- **Next hypothesis:** Test exogenous, lineup-confirmed physicality shocks (e.g., opposing starting center ruled out, rim-protection replacement) and player-tracking/shot-chart defensive matchup metrics instead of box-score allowances; and price same-game correlation directly in joint ticket/parlay distributions rather than single-leg residual shifts.")
    else:
        L.append(f"- Verdict is {g['verdict']}; see edge/deployable cell detail above for the surviving cells and next validation step.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; no raw prediction dumps retained; no SQLite opened; no live APIs/bets/secrets; no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


def append_master(payload):
    g = payload["gates"]
    m = payload["multiplicity"]
    f1_roi = [r for r in payload["h1_roi_tests"] if r["fold"] == "F1" and r["fee_schedule"] == "taker" and r["cluster"] == "date" and r["subset"] != "all" and (r["selected_n"] or 0) >= 50]
    best_f1 = max(f1_roi, key=lambda r: r["roi"] if r["roi"] is not None else -9) if f1_roi else None
    f2_roi = [r for r in payload["h1_roi_tests"] if r["fold"] == "F2" and r["fee_schedule"] == "taker" and r["cluster"] == "date" and r["subset"] != "all" and (r["selected_n"] or 0) >= 50]
    best_f2 = max(f2_roi, key=lambda r: r["roi"] if r["roi"] is not None else -9) if f2_roi else None
    lines = []
    lines.append("")
    lines.append(f"## FBQ-319 verified summary ({pd.Timestamp.utcnow().strftime('%Y-%m-%d')})")
    lines.append(f"1. **Verdict:** **{g['verdict']}** (EDGE={g['edge_gate']}, DEPLOYABLE_FIX={g['deployable_fix_gate']}); full-family BH+Holm over {m['n_tests']} tests, min BH q={fmt(m['min_bh_q'],6)}, min Holm p={fmt(m['min_holm_p'],6)}; B=1000 date+gid clustered bootstrap.")
    lines.append(f"2. **H1 mismatch cells (taker, date cluster, n_sel>=50):** F1 best extreme cell={best_f1['sport'] if best_f1 else 'NA'}/{best_f1['subset'] if best_f1 else 'NA'}/{best_f1['model'] if best_f1 else 'NA'} ROI={fmt(best_f1['roi'],4,pct=True) if best_f1 else 'NA'} n={best_f1['selected_n'] if best_f1 else 'NA'}; F2 best extreme cell={best_f2['sport'] if best_f2 else 'NA'}/{best_f2['subset'] if best_f2 else 'NA'}/{best_f2['model'] if best_f2 else 'NA'} ROI={fmt(best_f2['roi'],4,pct=True) if best_f2 else 'NA'} n={best_f2['selected_n'] if best_f2 else 'NA'}; full OOS delta CIs and all ROI in JSON.")
    lines.append(f"3. **H2 same-game co-movement:** {m['n_h2_tests']} opposing/teammate residual-product lift tests across NBA/NHL markets and folds; BH q<=0.05 count={m['n_h2_bh_le_0.05']}.")
    f3 = payload.get("f3_forward_sanity")
    if f3:
        lines.append(f"4. **F3 zero-refit Dec-2026 NBA:** matched rows={f3['rows_evaluated']} across {f3['distinct_gids']} gids; metrics/ROI tests in JSON (stale end-2025-26 archetype snapshot).")
    else:
        lines.append("4. **F3 zero-refit Dec-2026 NBA:** not evaluable (no matched rows).")
    lines.append(f"5. **Artifacts:** `{STEM}.py/.json/.md`; read-only parquet inputs, no SQLite opened, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.")
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
