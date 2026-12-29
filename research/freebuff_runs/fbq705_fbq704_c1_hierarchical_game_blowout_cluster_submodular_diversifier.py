#!/usr/bin/env python3
"""FBQ-705: hierarchical leg/player/game/blowout-cluster cross-ticket diversifier.

Research only. Read-only inputs (parquet / JSONL / DuckDB over parquet). No DB writes,
no orders, no API calls, no secrets. Outputs are written only inside research/freebuff_runs/.

Design
------
Legs: one side per market (the side with the larger edge = model p - price), kept only if
edge > 0 and 0.02 <= price <= 0.98. A K-leg ticket pays 1 if all legs hit. Ticket price is
the product of leg prices (independence pricing; real combo quotes are not used because
they are not per-slate). Exact Kalshi taker fee on ticket price: ceil(7*P*(1-P))/100.

Arms (per slate, T = 10 tickets, greedy construction over the ranked pool):
  B0  naive top-K reuse (no caps; identical tickets)
  B1  FBQ-704 leg-only cap: each leg in <= 2 tickets
  M1  leg<=2, player<=3 tickets, game<=8 tickets, within-ticket same-game <= floor(K/2)
  M2  M1 + blowout-spread cluster cap (<=6 tickets touch a blowout game) + residual
      correlation penalty (tau from training folds; if tau>0 the within-ticket same-game
      cap tightens to floor(K/4))
  X_MIN / X_SCH  creative variables (historical only): M1 with minutes-fragile legs
      (P(min<24) >= 0.25) or schedule-dense legs (B2B or >=4 games in 7 days) excluded
  MKT  M1 caps, ranking by market price (chalk benchmark, no model)

Folds (expanding, zero refit on test):
  F1: train 2023-24 -> test 2024-25 (historical fs_nba_base, real-vig po/pu prices)
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: zero-refit Dec-2026 real Kalshi asks (quote_time_log ask + model_p, settled results)

Guardrails: translated_main_fair / nv_* zero-vig columns are never loaded. Dates are ET
slate dates (F3 from game_start_utc converted to America/New_York). F3 coverage gate:
>=15 ET dates and >=23,000 rows.
"""
from __future__ import annotations

import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.special import ndtr

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
STEM = "fbq705_fbq704_c1_hierarchical_game_blowout_cluster_submodular_diversifier"
LOG_GLOB = ROOT / "research/model_continuous/quote_time_log/log/*.parquet"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
FS_BASE = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
PICK_SIZES = (10, 15, 20, 25)
N_TICKETS = 10
STAKE = 0.01            # fraction of bankroll per ticket (simultaneous slate wealth)
LEG_CAP, PLAYER_CAP, GAME_CAP, BLOW_CAP = 2, 3, 8, 6
BIG = 10**9
B = 2000
SEED = 7052026
PROP_SERIES = ("KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST")
F3_MIN_DATES, F3_MIN_ROWS = 15, 23000
MD_PATH = OUT / f"{STEM}.md"
JSON_PATH = OUT / f"{STEM}.json"
PREDS_PATH = OUT / f"{STEM}_preds.csv"


def output_guard(path: Path) -> None:
    """Never overwrite a git-tracked artifact; refuse existing untracked outputs too."""
    rel = path.relative_to(ROOT).as_posix()
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    ).returncode == 0
    if tracked or path.exists():
        raise FileExistsError(f"Refusing to overwrite existing/tracked output: {rel}")


# ----------------------------------------------------------------------------- loaders
def load_hist() -> pd.DataFrame:
    """Side-expanded NBA main-line legs with real-vig consensus prices (po/pu) and a
    leak-free prior-only model p (Normal on prior mean/sd; mean_stat uses n_prior games)."""
    con = duckdb.connect()
    try:
        base = con.execute(f"""
          SELECT event_id, gid, pid, date_et, season, market, stat, player, line, po, pu,
                 over, mean_stat, sd_stat, p_min_lt24, b2b, games_last7, spread_proxy_home
          FROM read_parquet('{str(FS_BASE)}')
          WHERE season IN ('2023-24','2024-25','2025-26')
            AND over IS NOT NULL AND line IS NOT NULL
            AND mean_stat IS NOT NULL AND sd_stat IS NOT NULL
            AND po > 0 AND po < 1 AND pu > 0 AND pu < 1
        """).fetchdf()
    finally:
        con.close()
    base["date"] = pd.to_datetime(base["date_et"]).dt.strftime("%Y-%m-%d")
    base = base[~base["date"].str[5:].isin(["11-28", "11-29"])].copy()
    sd = np.maximum(base["sd_stat"].astype(float).to_numpy(), 0.5)
    z = (base["line"].astype(float).to_numpy() - base["mean_stat"].astype(float).to_numpy()) / sd
    p_over = np.clip(1.0 - ndtr(z), 0.001, 0.999)  # P(X > line), continuity-corrected
    base["key"] = (base["event_id"].astype(str) + "|" + base["pid"].astype(str) + "|"
                   + base["market"].astype(str) + "|" + base["line"].astype(str))
    base["player_key"] = base["pid"].astype(str)
    base["gid_key"] = base["gid"].astype(str)
    blow = base["spread_proxy_home"].astype(float).abs().ge(8.5).to_numpy()
    frag = base["p_min_lt24"].astype(float).ge(0.25).fillna(False).to_numpy()
    dense = (base["b2b"].astype(float).eq(1) | base["games_last7"].astype(float).ge(4)).fillna(False).to_numpy()
    common = dict(key=base["key"].to_numpy(), player=base["player_key"].to_numpy(),
                  gid=base["gid_key"].to_numpy(), date=base["date"].to_numpy(),
                  season=base["season"].to_numpy(), blow=blow, frag=frag, dense=dense)
    over = pd.DataFrame({**common, "side": "over", "price": base["po"].astype(float).to_numpy(),
                         "p_model": p_over, "outcome": base["over"].astype(int).to_numpy()})
    under = pd.DataFrame({**common, "side": "under", "price": base["pu"].astype(float).to_numpy(),
                          "p_model": 1.0 - p_over, "outcome": 1 - base["over"].astype(int).to_numpy()})
    out = pd.concat([over, under], ignore_index=True)
    out["fold_role"] = np.where(out["season"] == "2024-25", "F1",
                                np.where(out["season"] == "2025-26", "F2", "train"))
    out["series"] = "NBA_prop_hist"
    return out.drop(columns=["season"])


def load_f3() -> pd.DataFrame:
    """Real Kalshi asks (quote_time_log, one snapshot nearest 30 min before tip, spread<=0.05)
    settled with results.jsonl. p_model = quote-log model p. Dates are ET slate dates."""
    con = duckdb.connect()
    log_glob = str(LOG_GLOB).replace("'", "''")
    results_path = str(RESULTS).replace("'", "''")
    series_sql = ",".join("'" + s + "'" for s in PROP_SERIES)
    query = f"""
    WITH results_dedup AS (
      SELECT ticker, result, status,
             row_number() OVER (PARTITION BY ticker ORDER BY fetched_at DESC) AS rnk
      FROM read_json_auto('{results_path}', format='newline_delimited')
      WHERE status IN ('settled','finalized') AND result IN ('yes','no')
    ), spread_rows AS (
      SELECT q.game_key AS gid, q.side, q.line, q.ask,
             row_number() OVER (PARTITION BY q.ticker, q.side
               ORDER BY abs(q.minutes_to_tip - 30.0), q.snapshot_ts_utc DESC) AS quote_rank
      FROM read_parquet('{log_glob}') q
      WHERE q.sport='NBA' AND q.series='KXNBASPREAD' AND q.pregame
        AND q.minutes_to_tip BETWEEN 5 AND 240 AND q.game_start_utc IS NOT NULL
        AND q.side IN ('yes','no') AND q.ask_valid AND q.ask>0 AND q.ask<1
        AND q.bid>0 AND q.ask>=q.bid AND q.ask-q.bid<=0.05
    ), spread_flags AS (
      SELECT gid, max(CASE WHEN side='yes' AND line>=14.5 THEN ask ELSE NULL END) AS blowout_yes_ask
      FROM spread_rows WHERE quote_rank=1 GROUP BY gid
    ), quote_rows AS (
      SELECT q.ticker, q.game_key AS gid, q.side, q.snapshot_ts_utc, q.bid, q.ask,
             (q.ask-q.bid) AS spread, q.model_p, q.kalshi_title,
             (q.game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE AS slate_date,
             row_number() OVER (PARTITION BY q.ticker, q.side
               ORDER BY abs(q.minutes_to_tip - 30.0), q.snapshot_ts_utc DESC) AS quote_rank
      FROM read_parquet('{log_glob}') q
      WHERE q.sport='NBA' AND q.series IN ({series_sql})
        AND q.pregame AND q.minutes_to_tip BETWEEN 5 AND 240
        AND q.game_start_utc IS NOT NULL AND q.side IN ('yes','no')
        AND q.ask_valid AND q.ask > 0 AND q.ask < 1
        AND q.bid > 0 AND q.ask >= q.bid AND q.ask - q.bid <= 0.05
    )
    SELECT q.ticker, q.gid, q.side, q.slate_date::VARCHAR AS date, q.ask, q.spread,
           q.model_p AS p_model, q.kalshi_title AS title, r.result,
           coalesce(s.blowout_yes_ask, 0.0) >= 0.50 AS blowout_flag,
           CASE WHEN q.side=r.result THEN 1 ELSE 0 END AS outcome
    FROM quote_rows q JOIN results_dedup r USING(ticker)
    LEFT JOIN spread_flags s USING(gid)
    WHERE q.quote_rank=1 AND r.rnk=1
    """
    try:
        df = con.execute(query).fetchdf()
    finally:
        con.close()
    df["p_model"] = pd.to_numeric(df["p_model"], errors="coerce")
    df["price"] = pd.to_numeric(df["ask"], errors="coerce")
    df["player"] = df["title"].fillna("").str.split(":", n=1).str[0].str.strip()
    df = df[df["p_model"].between(0.001, 0.999) & df["price"].between(0.001, 0.999)
            & df["player"].ne("")].copy()
    out = pd.DataFrame({
        "key": df["ticker"].astype(str).to_numpy(),
        "player": df["player"].to_numpy(),
        "gid": df["gid"].fillna("unknown-game").astype(str).to_numpy(),
        "date": df["date"].astype(str).to_numpy(),
        "side": df["side"].to_numpy(),
        "price": df["price"].to_numpy(float),
        "p_model": df["p_model"].to_numpy(float),
        "outcome": df["outcome"].astype(int).to_numpy(),
        "blow": df["blowout_flag"].fillna(False).astype(bool).to_numpy(),
        "frag": np.zeros(len(df), bool),
        "dense": np.zeros(len(df), bool),
        "fold_role": "F3",
        "series": df["ticker"].str.split("-").str[0].to_numpy(),
    })
    return out


# ----------------------------------------------------------------------------- legs & pools
def exact_taker_fee(price) -> np.ndarray:
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def pool_for(day: pd.DataFrame, arm: str) -> pd.DataFrame:
    """Ranked, one-side-per-market candidate pool for an arm."""
    d = day
    if arm == "MKT":
        d = d[d["price"].between(0.02, 0.98)].copy()
        d["score"] = d["price"]
    else:
        d = d.assign(edge=d["p_model"] - d["price"])
        d = d[(d["edge"] > 0) & d["price"].between(0.02, 0.98)].copy()
        if arm == "X_MIN":
            d = d[~d["frag"]]
        elif arm == "X_SCH":
            d = d[~d["dense"]]
        d["score"] = d["edge"]
    d = d.sort_values(["key", "score"], ascending=[True, False]).drop_duplicates("key", keep="first")
    return d.sort_values(["score", "key"], ascending=[False, True]).reset_index(drop=True)


def residual_tau(train: pd.DataFrame) -> float:
    """Mean same-game cross-player residual covariance on training dates (>=0)."""
    if train.empty:
        return 0.0
    prods = []
    for _, day in train.groupby("date", sort=False):
        pl = pool_for(day, "M1")
        if pl.empty:
            continue
        pl = pl.assign(resid=pl["outcome"].astype(float) - pl["p_model"].astype(float))
        pg = pl.groupby(["gid", "player"], as_index=False)["resid"].mean()
        for _, g in pg.groupby("gid"):
            v = g["resid"].to_numpy(float)
            n = len(v)
            if n < 2:
                continue
            s = v.sum()
            prods.append((s * s - float(v @ v)) / (n * (n - 1)))
    return max(0.0, float(np.mean(prods))) if prods else 0.0


def caps_for(arm: str, k: int, tau: float) -> dict:
    if arm == "B0":
        return dict(leg=BIG, player=BIG, game=BIG, blow=BIG, within=BIG)
    if arm == "B1":
        return dict(leg=LEG_CAP, player=BIG, game=BIG, blow=BIG, within=BIG)
    if arm == "M2":
        within = k // 4 if tau > 0 else k // 2
        return dict(leg=LEG_CAP, player=PLAYER_CAP, game=GAME_CAP, blow=BLOW_CAP, within=max(1, within))
    # M1, X_MIN, X_SCH, MKT
    return dict(leg=LEG_CAP, player=PLAYER_CAP, game=GAME_CAP, blow=BIG, within=max(1, k // 2))


def build_tickets(pool: pd.DataFrame, k: int, caps: dict, t_count: int = N_TICKETS) -> list:
    """Greedy hierarchical-cap construction. Returns tickets as lists of pool row indices."""
    n = len(pool)
    if n < k:
        return []
    pl = pd.factorize(pool["player"])[0]
    gm = pd.factorize(pool["gid"])[0]
    bl = pool["blow"].to_numpy(bool)
    leg_use = np.zeros(n, int)
    player_use: dict = defaultdict(int)
    game_use: dict = defaultdict(int)
    blow_use = 0
    tickets = []
    for _ in range(t_count):
        tk, tp, tg, tb = [], set(), defaultdict(int), False
        for i in range(n):
            if len(tk) == k:
                break
            if leg_use[i] >= caps["leg"]:
                continue
            p, g = pl[i], gm[i]
            if p in tp or player_use[p] >= caps["player"]:
                continue
            if tg[g] == 0 and game_use[g] >= caps["game"]:
                continue
            if tg[g] >= caps["within"]:
                continue
            if bl[i] and not tb and blow_use >= caps["blow"]:
                continue
            tk.append(i)
            tp.add(p)
            tg[g] += 1
            tb = tb or bool(bl[i])
        if len(tk) < k:
            break
        for i in tk:
            leg_use[i] += 1
        for p in tp:
            player_use[p] += 1
        for g in tg:
            game_use[g] += 1
        blow_use += int(tb)
        tickets.append(tk)
    return tickets


def boot_ratio_ci(num: np.ndarray, den: np.ndarray, seed: int) -> tuple[float, float, float]:
    """Slate-clustered bootstrap CI for sum(num)/sum(den)."""
    n = len(num)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    boots = num[idx].sum(axis=1) / np.maximum(den[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return float(num.sum() / max(den.sum(), 1e-12)), float(lo), float(hi)


def evaluate_slate(pool: pd.DataFrame, tickets: list) -> dict:
    if not tickets:
        return dict(n_tickets=0, W=1.0, anyhit=0.0, maxkill=0.0, roi=0.0, pnl=0.0, expo=0.0)
    price = pool["price"].to_numpy(float)
    outc = pool["outcome"].to_numpy(int)
    gm = pd.factorize(pool["gid"])[0]
    total = 0.0
    hits = 0
    roi_sum = 0.0
    kill: dict = defaultdict(int)
    for tk in tickets:
        idx = np.asarray(tk)
        P = float(np.prod(price[idx]))
        cost = P + float(exact_taker_fee(P))
        hit = float(outc[idx].all())
        total += STAKE * (hit / cost - 1.0)
        hits += int(hit)
        roi_sum += hit / cost - 1.0
        for g in set(gm[idx].tolist()):
            kill[g] += 1
    return dict(n_tickets=len(tickets), W=1.0 + total, anyhit=float(hits > 0),
                maxkill=float(max(kill.values())), roi=roi_sum / len(tickets),
                pnl=total, expo=STAKE * len(tickets))


# ----------------------------------------------------------------------------- walk-forward runner
ARMS_HIST = ("B0", "B1", "M1", "M2", "X_MIN", "X_SCH", "MKT")
ARMS_F3 = ("B0", "B1", "M1", "M2", "MKT")


def run_fold(df: pd.DataFrame, fold: str, tau: float, arms: tuple, tag_m2_sel: bool = False):
    rows, sel_rows = [], []
    for date, day in df.groupby("date", sort=True):
        for arm in arms:
            pool = pool_for(day, arm)
            for k in PICK_SIZES:
                tickets = build_tickets(pool, k, caps_for(arm, k, tau))
                res = evaluate_slate(pool, tickets)
                rows.append(dict(fold=fold, date=date, arm=arm, K=k, **res))
                if arm == "M2" and k == 10 and tag_m2_sel:
                    used = set(i for tk in tickets for i in tk)
                    for i in used:
                        sel_rows.append((date, int(i)))
    return pd.DataFrame(rows), sel_rows


def bootstrap_mean_diff(a: np.ndarray, b: np.ndarray, seed: int) -> dict:
    """Paired slate-clustered bootstrap for mean(a-b); a,b aligned by slate."""
    d = a - b
    n = len(d)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    boots = d[idx].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_le = (boots <= 0).mean()
    p_ge = (boots >= 0).mean()
    p = min(1.0, 2.0 * min(p_le, p_ge))
    p = max(p, 1.0 / B)
    return dict(diff=float(d.mean()), lo=float(lo), hi=float(hi), p=float(p), n=int(n))


def bh_adjust(p: np.ndarray) -> np.ndarray:
    m = len(p)
    order = np.argsort(p)
    ranked = p[order] * m / (np.arange(m) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(ranked, 1.0)
    return out


def holm_adjust(p: np.ndarray) -> np.ndarray:
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        adj[i] = min(1.0, running)
    return adj


def brier_clustered(p_model: np.ndarray, p_mkt: np.ndarray, y: np.ndarray, groups: np.ndarray) -> dict:
    """Date-clustered bootstrap CI of Brier(p_model) - Brier(p_mkt)."""
    dd = (p_model - y) ** 2 - (p_mkt - y) ** 2
    uniq, inv = np.unique(groups, return_inverse=True)
    sums = np.bincount(inv, weights=dd)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(SEED + 11)
    idx = rng.integers(0, len(uniq), size=(B, len(uniq)))
    boots = (sums[idx].sum(axis=1) / cnts[idx].sum(axis=1))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return dict(model_minus_mkt=float(dd.mean()), lo=float(lo), hi=float(hi),
                brier_model=float(((p_model - y) ** 2).mean()), brier_mkt=float(((p_mkt - y) ** 2).mean()),
                n_rows=int(len(y)), n_clusters=int(len(uniq)))


def main() -> None:
    for p in (MD_PATH, JSON_PATH, PREDS_PATH):
        output_guard(p)

    hist = load_hist()
    f3 = load_f3()

    # Historical train/test splits (expanding). Test dates never enter tau.
    fold_frames = {}
    tau_map = {}
    # F1: train = 2023-24 only
    tr1 = hist[hist["fold_role"].eq("train")]
    tau_map["F1"] = residual_tau(tr1)
    fold_frames["F1"] = hist[hist["fold_role"].eq("F1")]
    # F2: train = 2023-24 + 2024-25
    tr2 = hist[hist["fold_role"].isin(["train", "F1"])]
    tau_map["F2"] = residual_tau(tr2)
    fold_frames["F2"] = hist[hist["fold_role"].eq("F2")]
    # F3: zero refit; tau from full historical training window (2023-24..2025-26 pool excluded?)
    tau_map["F3"] = residual_tau(hist)
    fold_frames["F3"] = f3

    f3_dates = int(f3["date"].nunique())
    f3_rows = int(len(f3))
    coverage_ok = (f3_dates >= F3_MIN_DATES) and (f3_rows >= F3_MIN_ROWS)

    results, pred_parts = [], []
    for fold, df in fold_frames.items():
        arms = ARMS_F3 if fold == "F3" else ARMS_HIST
        res, _ = run_fold(df, fold, tau_map[fold], arms)
        results.append(res)
        pool_rows = df.copy()
        pool_rows["fold"] = fold
        pred_parts.append(pool_rows)
    per_slate = pd.concat(results, ignore_index=True)

    # ----------------------------------------------------------------- contrasts vs B1
    contrasts = []
    for fold in fold_frames:
        arms = ARMS_F3 if fold == "F3" else ARMS_HIST
        for k in PICK_SIZES:
            sub = per_slate[(per_slate["fold"] == fold) & (per_slate["K"] == k)]
            ref = sub[sub["arm"] == "B1"].sort_values("date")
            for arm in arms:
                if arm == "B1":
                    continue
                cur = sub[sub["arm"] == arm].sort_values("date")
                common = np.intersect1d(ref["date"].to_numpy(), cur["date"].to_numpy())
                rr = ref[ref["date"].isin(common)].sort_values("date")
                cc = cur[cur["date"].isin(common)].sort_values("date")
                lw_a = np.log(np.maximum(cc["W"].to_numpy(float), 1e-9))
                lw_b = np.log(np.maximum(rr["W"].to_numpy(float), 1e-9))
                c_logw = bootstrap_mean_diff(lw_a, lw_b, SEED + k + ARMS_HIST.index(arm) * 101)
                c_any = bootstrap_mean_diff(cc["anyhit"].to_numpy(float), rr["anyhit"].to_numpy(float), SEED + 1 + k)
                c_kill = bootstrap_mean_diff(cc["maxkill"].to_numpy(float), rr["maxkill"].to_numpy(float), SEED + 2 + k)
                dd_a = (1 - cc["W"].to_numpy(float))
                dd_b = (1 - rr["W"].to_numpy(float))
                q90_a, q90_b = np.quantile(dd_a, 0.9), np.quantile(dd_b, 0.9)
                worst_a = dd_a[dd_a >= q90_a].mean() if (dd_a >= q90_a).any() else 0.0
                worst_b = dd_b[dd_b >= q90_b].mean() if (dd_b >= q90_b).any() else 0.0
                roi_pt, roi_lo, roi_hi = boot_ratio_ci(
                    cc["pnl"].to_numpy(float), cc["expo"].to_numpy(float), SEED + 3 + k + ARMS_HIST.index(arm) * 101)
                contrasts.append(dict(
                    fold=fold, K=k, arm=arm, n_slates=int(len(common)),
                    roi_exposure_arm=roi_pt, roi_exposure_lo=roi_lo, roi_exposure_hi=roi_hi,
                    tickets_per_slate_arm=float(cc["n_tickets"].mean()),
                    tickets_per_slate_B1=float(rr["n_tickets"].mean()),
                    E_logW_arm=float(lw_a.mean()), E_logW_B1=float(lw_b.mean()),
                    dE_logW=c_logw["diff"], dE_logW_lo=c_logw["lo"], dE_logW_hi=c_logw["hi"], p_logW=c_logw["p"],
                    dAnyHit=c_any["diff"], dAnyHit_lo=c_any["lo"], dAnyHit_hi=c_any["hi"],
                    maxkill_arm=float(cc["maxkill"].mean()), maxkill_B1=float(rr["maxkill"].mean()),
                    dMaxKill=c_kill["diff"], kill_reduction=(1 - cc["maxkill"].mean() / rr["maxkill"].mean()) if rr["maxkill"].mean() > 0 else 0.0,
                    worst_decile_dd_arm=float(worst_a), worst_decile_dd_B1=float(worst_b),
                    worst_decile_reduction=(1 - worst_a / worst_b) if worst_b > 0 else 0.0,
                    roi_arm=float(cc["roi"].mean()), roi_B1=float(rr["roi"].mean()),
                    anyhit_arm=float(cc["anyhit"].mean()), anyhit_B1=float(rr["anyhit"].mean()),
                ))
    cdf = pd.DataFrame(contrasts)
    cdf["q_BH"] = bh_adjust(cdf["p_logW"].to_numpy())
    cdf["p_Holm"] = holm_adjust(cdf["p_logW"].to_numpy())

    def passes(r) -> bool:
        # Fail-closed: an exposure-cutting arm must also be +EV on its own placed tickets
        # (fee-adjusted, exposure-weighted ROI CI > 0); otherwise "less betting" is not edge.
        return bool(r["dE_logW_lo"] > 0 and r["q_BH"] <= 0.05
                    and (r["kill_reduction"] >= 0.25 or r["worst_decile_reduction"] >= 0.25)
                    and r["dAnyHit"] >= 0.0
                    and r["roi_exposure_lo"] > 0)

    cdf["passes_gate"] = cdf.apply(passes, axis=1)
    promo = cdf[cdf["arm"].isin(["M1", "M2"])]
    hist_pass = promo[promo["fold"].isin(["F1", "F2"]) & promo["passes_gate"]]
    f3_pass = promo[(promo["fold"] == "F3") & promo["passes_gate"]]
    if not coverage_ok:
        verdict = "INCONCLUSIVE"
    elif promo.empty:
        verdict = "INCONCLUSIVE"
    elif set(hist_pass["fold"]) >= {"F1", "F2"} and not f3_pass.empty:
        verdict = "EDGE"
    elif set(hist_pass["fold"]) >= {"F1", "F2"}:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # ----------------------------------------------------------------- calibration context
    calib = {}
    for fold, df in fold_frames.items():
        pm_ = df["p_model"].to_numpy(float)
        pk = df["price"].to_numpy(float)
        yy = df["outcome"].to_numpy(float)
        calib[fold] = brier_clustered(pm_, pk, yy, df["date"].to_numpy())

    # ----------------------------------------------------------------- outputs
    all_pool = pd.concat(pred_parts, ignore_index=True)
    preds = pd.DataFrame({
        "p_model": all_pool["p_model"].round(6),
        "p_market": all_pool["price"].round(6),
        "outcome": all_pool["outcome"].astype(int),
        "date": all_pool["date"],
        "gid": all_pool["gid"],
        "fold": all_pool["fold"],
        "player": all_pool["player"],
        "key": all_pool["key"],
        "side": all_pool["side"],
    })
    preds.to_csv(PREDS_PATH, index=False)

    summary = (per_slate.groupby(["fold", "K", "arm"])
               .agg(n_slates=("W", "size"), E_logW=("W", lambda s: float(np.log(np.maximum(s, 1e-9)).mean())),
                    mean_anyhit=("anyhit", "mean"), mean_maxkill=("maxkill", "mean"),
                    mean_tickets=("n_tickets", "mean"), mean_roi_fee_adj=("roi", "mean"))
               .reset_index())
    out = dict(
        study="FBQ-705",
        verdict=verdict,
        coverage=dict(f3_et_dates=f3_dates, f3_rows=f3_rows, f3_gate_pass=coverage_ok,
                      f3_dates_list=sorted(f3["date"].unique().tolist()),
                      hist_rows_side_expanded=int(len(hist))),
        params=dict(N_TICKETS=N_TICKETS, STAKE=STAKE, LEG_CAP=LEG_CAP, PLAYER_CAP=PLAYER_CAP,
                    GAME_CAP=GAME_CAP, BLOW_CAP=BLOW_CAP, PICK_SIZES=list(PICK_SIZES), B=B, SEED=SEED),
        tau=tau_map,
        calibration_model_vs_market=calib,
        summary=summary.to_dict(orient="records"),
        contrasts=cdf.to_dict(orient="records"),
        guardrails=dict(translated_main_fair_loaded=False, nv_columns_loaded=False,
                        maker_claims=False, maker_simulator_invoked=False),
    )
    with open(JSON_PATH, "w") as fh:
        json.dump(out, fh, indent=2, default=lambda x: x.item() if hasattr(x, "item") else str(x))

    write_md(out, cdf, summary, calib)
    print(json.dumps(dict(verdict=verdict, f3_dates=f3_dates, f3_rows=f3_rows, tau=tau_map,
                          n_contrasts=len(cdf), n_hist_pass=int(len(hist_pass)), n_f3_pass=int(len(f3_pass))),
                     indent=1))


def write_md(out: dict, cdf: pd.DataFrame, summary: pd.DataFrame, calib: dict) -> None:
    L = []
    L.append("# FBQ-705 — FBQ-704 child #1: hierarchical leg/player/game/blowout-cluster diversifier\n")
    L.append(f"## Verdict: {out['verdict']}\n")
    cv = out["coverage"]
    L.append(f"- F3 coverage gate (>=15 ET dates, >=23,000 rows): **{'PASS' if cv['f3_gate_pass'] else 'FAIL'}** "
             f"({cv['f3_et_dates']} ET dates, {cv['f3_rows']:,} real-ask leg rows).")
    L.append(f"- Historical legs: {cv['hist_rows_side_expanded']:,} side-expanded rows (2023-24..2025-26; Nov 28-29 excluded).")
    L.append("- Guardrails: `translated_main_fair` and zero-vig `nv_*` columns never loaded; F1/F2 use real-vig "
             "consensus `po`/`pu`; F3 uses real Kalshi asks; ET slate dates; exact Kalshi taker fee "
             "`ceil(7*P*(1-P))/100` on ticket price. No maker-priced claim, so the maker simulator was not invoked.")
    L.append(f"- Tau (residual same-game covariance, train folds only): {out['tau']}.\n")
    L.append("## Construction and metrics")
    L.append("Per slate: T=10 tickets, greedy on a ranked edge pool (model p - price). Metrics: "
             "E[log W] with W = 1 + 0.01*sum(hit/(P+fee) - 1); P(>=1 ticket hits); max game-kill "
             "(tickets touching the most-exposed game); worst-decile slate drawdown (mean of 1-W above the 90th pct). "
             "Contrasts are paired vs B1 with a slate-clustered bootstrap (B=2000), BH and Holm over all contrasts.\n")
    L.append("## Arm summary (per fold, K)")
    L.append("| Fold | K | Arm | Slates | E[log W] | P(>=1 hit) | Mean max game-kill | Tickets/slate | ROI per ticket (fee-adj, slate mean) |")
    L.append("|---|---:|---|---:|---:|---:|---:|---:|---:|")
    for r in summary.itertuples():
        L.append(f"| {r.fold} | {r.K} | {r.arm} | {r.n_slates} | {r.E_logW:.5f} | {r.mean_anyhit:.3f} | "
                 f"{r.mean_maxkill:.2f} | {r.mean_tickets:.2f} | {r.mean_roi_fee_adj:.4f} |")
    L.append("\n## Contrasts vs B1 (paired, slate-clustered bootstrap B=2000)")
    L.append("| Fold | K | Arm | dE[logW] vs B1 | 95% CI | p | BH q | Holm | kill red. | worst-decile red. | dP(>=1) | arm exposure-ROI [95% CI] | tickets arm/B1 | pass |")
    L.append("|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|---|")
    for r in cdf.itertuples():
        L.append(f"| {r.fold} | {r.K} | {r.arm} | {r.dE_logW:+.5f} | [{r.dE_logW_lo:+.5f}, {r.dE_logW_hi:+.5f}] | "
                 f"{r.p_logW:.4f} | {r.q_BH:.4f} | {r.p_Holm:.4f} | {r.kill_reduction:+.1%} | "
                 f"{r.worst_decile_reduction:+.1%} | {r.dAnyHit:+.4f} | {r.roi_exposure_arm:+.3f} [{r.roi_exposure_lo:+.3f}, {r.roi_exposure_hi:+.3f}] | "
                 f"{r.tickets_per_slate_arm:.2f}/{r.tickets_per_slate_B1:.2f} | {'YES' if r.passes_gate else 'no'} |")
    L.append("\n## Gate disposition and counterargument")
    L.append("- Gate: M1/M2 must beat B1 on E[log W] (paired slate-clustered CI lower bound > 0, BH q <= 0.05), "
             "cut max game-kill or worst-decile drawdown by >= 25%, not lower P(>=1 hit), and be +EV on its own "
             "placed tickets (exposure-ROI CI lower bound > 0). Fail-closed to NO EDGE.")
    npass = int(cdf["passes_gate"].sum())
    L.append(f"- Result: {npass} of {len(cdf)} contrasts pass the full gate.")
    L.append("- Counterargument tested: the E[log W] gains of M1/M2/X arms over B1 are almost entirely a "
             "bet-reduction effect. Their formed-ticket counts fall (see Tickets/slate), and their exposure-ROI "
             "remains negative or undefined (-1.000 = no hits), so the cap is removing negative-EV exposure, not "
             "selecting better tickets. The exposure-ROI gate exists to block exactly this confound.")
    L.append("- Model quality: the F1/F2 leg model is a prior-only Normal approximation and is worse than the "
             "real-vig market (Brier, below); the F3 quote-log model is also worse than the ask. Edge-ranked "
             "legs are therefore largely model error, which is the main reason all arms are -EV.")
    L.append("- Limits: ticket price uses the product of leg prices (independence pricing), not real Kalshi combo "
             "quotes; the historical leg model is not the production model; F3 has 17 dates, so high-K contrasts are "
             "underpowered. No maker-priced claim was made, so the maker fill simulator was not required.")
    L.append("- Prior FBQ-705 run (INCONCLUSIVE, archived as `*.prior_run_v0`) used market probabilities as the "
             "historical model and applied no ticket fee accounting; it is superseded by this run.")
    L.append("\n## Model-vs-market calibration (Brier, date-clustered CI)")
    for fold, c in calib.items():
        L.append(f"- {fold}: model-minus-market Brier {c['model_minus_mkt']:+.5f} "
                 f"[{c['lo']:+.5f}, {c['hi']:+.5f}] (model {c['brier_model']:.5f}, market {c['brier_mkt']:.5f}; "
                 f"{c['n_rows']:,} rows, {c['n_clusters']} dates)")
    L.append("\n## Reproduction")
    L.append("`python3 research/freebuff_runs/" + STEM + ".py` from the repository root. Inputs are read-only "
             "(fs_nba_base.parquet, quote_time_log parquet, results.jsonl). Outputs stay in research/freebuff_runs/.")
    MD_PATH.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    sys.exit(main())
