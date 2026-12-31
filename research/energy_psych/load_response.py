"""Hierarchical Empirical-Bayes per-player load-response curves & B2B forensics.

Fits strictly walk-forward (prior games only) partial-pooling curves:
    beta_i_hat = w_i * beta_i_ols + (1 - w_i) * beta_pop
where w_i = (n_i / sigma2_within) / (n_i / sigma2_within + 1 / tau2_between),
so low-sample players borrow strength from the league/position prior while
high-sample players reveal their true fatigue sensitivity vs ironman resilience.

Also investigates the B2B paradox (93.5% vs 90.4% on Kalshi alt legs) across
both Kalshi graded legs and master.db main-line forecasts.
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HOLDOUT_START = "2026-12-28"


def wilson_ci(hits: int, n: int, z: float = 1.959963984540054) -> Tuple[float, float, float]:
    if n <= 0:
        return (0.0, 0.0, 1.0)
    p = hits / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (p, max(0.0, center - half), min(1.0, center + half))


def cluster_bootstrap_diff(
    y_a: np.ndarray,
    cl_a: np.ndarray,
    y_b: np.ndarray,
    cl_b: np.ndarray,
    n_boot: int = 800,
    seed: int = 42,
) -> Tuple[float, float, float, float]:
    """Game-cluster bootstrap CI for mean(y_a) - mean(y_b). Returns (diff, lo, hi, p_two_sided)."""
    if len(y_a) == 0 or len(y_b) == 0:
        return (0.0, 0.0, 0.0, 1.0)
    obs = float(np.mean(y_a) - np.mean(y_b))
    rng = np.random.default_rng(seed)

    # Pre-group sums & counts by cluster for fast vectorized resampling
    def group_stats(y, cl):
        df = pd.DataFrame({"y": y, "c": cl})
        g = df.groupby("c", sort=False)["y"].agg(["sum", "count"])
        return g["sum"].to_numpy(dtype=np.float64), g["count"].to_numpy(dtype=np.float64)

    sa, ca = group_stats(y_a, cl_a)
    sb, cb = group_stats(y_b, cl_b)
    ka, kb = len(sa), len(sb)
    if ka < 2 or kb < 2:
        return (obs, obs, obs, 1.0)

    idx_a = rng.integers(0, ka, size=(n_boot, ka))
    idx_b = rng.integers(0, kb, size=(n_boot, kb))
    ma = sa[idx_a].sum(axis=1) / ca[idx_a].sum(axis=1)
    mb = sb[idx_b].sum(axis=1) / cb[idx_b].sum(axis=1)
    diffs = ma - mb
    lo, hi = float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))
    # Two-sided bootstrap p-value under H0: diff=0
    centered = diffs - np.mean(diffs)
    p_val = float((np.abs(centered) >= abs(obs)).mean())
    p_val = max(p_val, 1.0 / (n_boot + 1))
    return (obs, lo, hi, p_val)


def fit_hierarchical_load_curves(
    df: pd.DataFrame,
    player_col: str,
    stat_col: str,
    load_feature: str = "is_b2b",
    date_col: str = "game_date",
    pre_holdout_only: bool = True,
) -> Tuple[pd.DataFrame, Dict]:
    """Fit Empirical-Bayes partial-pooling per-player response to a load factor.

    For each player i:
      delta_i_raw = mean(residual | feature=1) - mean(residual | feature=0)
    where residual = actual_stat - prior_stat_mean (strictly pregame baseline!).
    Then Empirical Bayes shrinks delta_i_raw toward population mean delta_pop
    using DerSimonian-Laird between-player variance tau^2.
    """
    sub = df.copy()
    if pre_holdout_only:
        sub = sub[sub[date_col] < HOLDOUT_START]
    sub = sub.dropna(subset=[stat_col, "prior_stat_mean", load_feature])
    sub["resid"] = sub[stat_col] - sub["prior_stat_mean"]

    # Binary split (for continuous features like acwr_7_28, split at > 1.20)
    if sub[load_feature].nunique() > 2:
        hi_mask = sub[load_feature] > sub[load_feature].quantile(0.75)
    else:
        hi_mask = sub[load_feature] == 1
    sub["_hi"] = hi_mask.astype(int)

    g1 = sub[sub["_hi"] == 1].groupby(player_col)["resid"].agg(["count", "mean", "var"])
    g0 = sub[sub["_hi"] == 0].groupby(player_col)["resid"].agg(["count", "mean", "var"])
    joined = g1.join(g0, lsuffix="_hi", rsuffix="_lo", how="inner")
    joined = joined[(joined["count_hi"] >= 3) & (joined["count_lo"] >= 10)].copy()

    if len(joined) < 5:
        return (pd.DataFrame(), {"n_players": 0, "pop_mean": 0.0, "tau2": 0.0})

    # Overall within-player variance fallback
    s2_global = float(sub["resid"].var()) if len(sub) > 1 else 1.0
    v_hi = joined["var_hi"].fillna(s2_global).clip(lower=1e-3)
    v_lo = joined["var_lo"].fillna(s2_global).clip(lower=1e-3)
    joined["se2"] = v_hi / joined["count_hi"] + v_lo / joined["count_lo"]
    joined["raw_beta"] = joined["mean_hi"] - joined["mean_lo"]

    # DerSimonian-Laird random-effects estimator for population mean & tau^2
    w_fe = 1.0 / joined["se2"]
    pop_fe = float((w_fe * joined["raw_beta"]).sum() / w_fe.sum())
    q_stat = float((w_fe * (joined["raw_beta"] - pop_fe) ** 2).sum())
    df_q = len(joined) - 1
    c_denom = float(w_fe.sum() - (w_fe ** 2).sum() / w_fe.sum())
    tau2 = max(0.0, (q_stat - df_q) / max(c_denom, 1e-9))

    # Empirical-Bayes posterior mean and shrinkage weight per player
    w_re = 1.0 / (joined["se2"] + tau2)
    pop_re = float((w_re * joined["raw_beta"]).sum() / w_re.sum())
    pop_se = math.sqrt(1.0 / float(w_re.sum()))
    shrink_w = tau2 / (tau2 + joined["se2"]) if tau2 > 0 else pd.Series(0.0, index=joined.index)
    joined["eb_weight"] = shrink_w
    joined["eb_beta"] = shrink_w * joined["raw_beta"] + (1.0 - shrink_w) * pop_re
    joined["eb_se"] = np.sqrt(1.0 / (1.0 / joined["se2"] + (1.0 / tau2 if tau2 > 1e-9 else 1e9)))

    # Attach player names if present
    name_col = next((c for c in ("athlete_display_name", "player_name", "player_norm") if c in df.columns), None)
    if name_col:
        nmap = df.drop_duplicates(player_col).set_index(player_col)[name_col]
        joined["player_name"] = joined.index.map(nmap)
    else:
        joined["player_name"] = joined.index.astype(str)

    i2 = max(0.0, (q_stat - df_q) / max(q_stat, 1e-9)) if q_stat > 0 else 0.0
    summary = {
        "load_feature": load_feature,
        "stat": stat_col,
        "n_players": int(len(joined)),
        "total_hi_games": int(joined["count_hi"].sum()),
        "total_lo_games": int(joined["count_lo"].sum()),
        "pop_mean": round(pop_re, 4),
        "pop_se": round(pop_se, 4),
        "pop_ci_lo": round(pop_re - 1.96 * pop_se, 4),
        "pop_ci_hi": round(pop_re + 1.96 * pop_se, 4),
        "tau": round(math.sqrt(tau2), 4),
        "tau2": round(tau2, 4),
        "i2_heterogeneity": round(i2, 4),
        "top_fatigue_sensitive": joined.nsmallest(5, "eb_beta")[["player_name", "count_hi", "raw_beta", "eb_beta"]].to_dict("records"),
        "top_ironmen": joined.nlargest(5, "eb_beta")[["player_name", "count_hi", "raw_beta", "eb_beta"]].to_dict("records"),
    }
    return (joined.reset_index(), summary)


def add_walkforward_player_b2b_beta(
    df: pd.DataFrame,
    player_col: str,
    stat_col: str,
    prior_tau2: float = 4.0,
) -> pd.Series:
    """Strictly walk-forward per-player EB B2B load-response feature (prior games only!)."""
    df = df.sort_values([player_col, "game_date"])
    resid = (df[stat_col] - df["prior_stat_mean"]).fillna(0.0).to_numpy(dtype=np.float64)
    b2b = df["is_b2b"].fillna(0).to_numpy(dtype=np.int8)
    pids = df[player_col].to_numpy()
    n = len(df)
    out = np.zeros(n, dtype=np.float64)
    s2 = float(np.nanvar(resid)) if n > 10 else 25.0
    s2 = max(s2, 1.0)

    boundaries = np.flatnonzero(np.concatenate(([True], pids[1:] != pids[:-1], [True])))
    for b_idx in range(len(boundaries) - 1):
        s, e = boundaries[b_idx], boundaries[b_idx + 1]
        sum1 = cnt1 = sum0 = cnt0 = 0.0
        for j in range(e - s):
            idx = s + j
            if cnt1 >= 2 and cnt0 >= 5:
                raw_b = (sum1 / cnt1) - (sum0 / cnt0)
                se2 = s2 / cnt1 + s2 / cnt0
                w = prior_tau2 / (prior_tau2 + se2)
                out[idx] = w * raw_b
            else:
                out[idx] = 0.0
            if b2b[idx] == 1:
                sum1 += resid[idx]
                cnt1 += 1.0
            else:
                sum0 += resid[idx]
                cnt0 += 1.0
    return pd.Series(out, index=df.index)


# ---------------------------------------------------------------------------
# B2B Forensics: why did B2B legs hit 93.5% vs 90.4%?
# ---------------------------------------------------------------------------
MONTHS = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
    "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}
DATE_RE = re.compile(r"-(2[567])(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")
GAME_RE = re.compile(r"-(?:2[567])(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\d{2}([A-Z0-9]+)")


def load_preholdout_kalshi_legs() -> pd.DataFrame:
    """Load deduped (ticker, side) graded model legs from real_kalshi_combos.jsonl strictly pre-holdout."""
    path = ROOT / "data" / "real_kalshi_combos.jsonl"
    dedup = {}
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                c = json.loads(line)
            except Exception:
                continue
            legs = c.get("legs")
            if not isinstance(legs, list):
                continue
            placed_at = c.get("placed_at") or c.get("ts") or ""
            for lg in legs:
                if not isinstance(lg, dict):
                    continue
                tk = lg.get("market_ticker") or lg.get("ticker")
                sd = (lg.get("side") or "").lower()
                out = lg.get("outcome") or lg.get("result")
                if not tk or sd not in ("yes", "no") or out not in ("hit", "miss"):
                    continue
                mp = lg.get("model_p")
                ms = str(lg.get("model_source") or "").lower()
                # Exclude market-price / sharp-price legs per Manager Checklist #1
                if mp is None or "market" in ms or "sharp" in ms or "kalshi" in ms:
                    continue
                ask = lg.get("side_ask")
                if ask is None:
                    ask = lg.get("ask") or lg.get("live_ask")
                if ask is None:
                    continue
                mp_f, ask_f = float(mp), float(ask)
                if abs(mp_f - ask_f) < 1e-6:
                    continue
                m = DATE_RE.search(tk)
                gdate = f"20{m.group(1)}-{MONTHS[m.group(2)]}-{m.group(3)}" if m else placed_at[:10]
                if not gdate or gdate >= HOLDOUT_START:
                    continue
                gc_m = GAME_RE.search(tk)
                gc = gc_m.group(1) if gc_m else tk
                sp = (lg.get("sport") or lg.get("sport_from_series") or "").upper()
                if not sp:
                    p0 = tk.split("-")[0].upper()
                    for cand in ("NCAAMB", "NCAAFB", "NBA", "NHL", "NFL", "MLB"):
                        if cand in p0:
                            sp = "NCAAB" if cand == "NCAAMB" else ("NCAAF" if cand == "NCAAFB" else cand)
                            break
                key = (tk, sd)
                if key not in dedup:
                    dedup[key] = {
                        "ticker": tk,
                        "side": sd,
                        "hit": 1 if out == "hit" else 0,
                        "model_p": mp_f,
                        "ask": ask_f,
                        "sport": sp or "OTHER",
                        "series": (lg.get("series") or tk.split("-")[0]).upper(),
                        "player": lg.get("player") or lg.get("player_name") or "",
                        "team": (lg.get("team") or "").upper(),
                        "game_date": gdate,
                        "game_code": f"{gdate}_{gc}",
                        "line": lg.get("line"),
                    }
    return pd.DataFrame(list(dedup.values()))


def run_b2b_forensics(nba_df: pd.DataFrame, nhl_df: pd.DataFrame) -> Dict:
    """Decompose why B2B legs outperformed (93.5% vs 90.4%) into sports & market mechanisms."""
    legs = load_preholdout_kalshi_legs()
    if legs.empty:
        return {"error": "no pre-holdout kalshi legs"}

    # Build team-date B2B lookup from NBA & NHL team schedules
    team_b2b = {}
    for sp_name, df_sp, tcol in [("NBA", nba_df, "team_abbreviation"), ("NHL", nhl_df, "team_abbrev")]:
        if df_sp.empty:
            continue
        sub = df_sp[df_sp["game_date"] < HOLDOUT_START][[tcol, "game_date", "is_b2b", "is_3in4", "travel_miles", "is_altitude_away"]].drop_duplicates([tcol, "game_date"])
        for row in sub.itertuples(index=False):
            team_b2b[(sp_name, str(row[0]).upper(), str(row[1]))] = (int(row[2]), int(row[3]), float(row[4]), int(row[5]))

    # Match each Kalshi leg to team(s) in game_code (e.g. "2026-12-10_BOSMIL" -> BOS, MIL)
    def match_b2b(row):
        sp = row["sport"]
        if sp not in ("NBA", "NHL"):
            return (-1, -1, 0.0, 0)
        gd = row["game_date"]
        tm = row["team"]
        if tm and (sp, tm, gd) in team_b2b:
            return team_b2b[(sp, tm, gd)]
        # Parse 3-char team codes from game_code suffix
        gc = row["game_code"].split("_", 1)[-1]
        matched = []
        for i in range(0, len(gc), 3):
            code = gc[i:i+3]
            if (sp, code, gd) in team_b2b:
                matched.append(team_b2b[(sp, code, gd)])
        if not matched:
            return (-1, -1, 0.0, 0)
        # Either team on B2B
        return (
            max(x[0] for x in matched),
            max(x[1] for x in matched),
            max(x[2] for x in matched),
            max(x[3] for x in matched),
        )

    matched = legs.apply(match_b2b, axis=1)
    legs["is_b2b"] = [m[0] for m in matched]
    legs["is_3in4"] = [m[1] for m in matched]
    legs["travel_miles"] = [m[2] for m in matched]
    legs["is_alt_away"] = [m[3] for m in matched]

    nba_nhl = legs[(legs["sport"].isin(["NBA", "NHL"])) & (legs["is_b2b"] >= 0)].copy()
    hi85 = nba_nhl[(nba_nhl["model_p"] >= 0.85) & (nba_nhl["ask"] >= 0.85)].copy()

    def bucket_stats(sub: pd.DataFrame) -> Dict:
        n = len(sub)
        hits = int(sub["hit"].sum())
        p, lo, hi = wilson_ci(hits, n)
        return {
            "n": n,
            "n_games": int(sub["game_code"].nunique()),
            "hits": hits,
            "hit_rate": round(p, 4),
            "wilson_ci": [round(lo, 4), round(hi, 4)],
            "mean_ask": round(float(sub["ask"].mean()), 4) if n else 0.0,
            "mean_model_p": round(float(sub["model_p"].mean()), 4) if n else 0.0,
            "edge_vs_ask": round(p - float(sub["ask"].mean()), 4) if n else 0.0,
            "no_share": round(float((sub["side"] == "no").mean()), 4) if n else 0.0,
        }

    b2b_1 = hi85[hi85["is_b2b"] == 1]
    b2b_0 = hi85[hi85["is_b2b"] == 0]
    diff, d_lo, d_hi, d_p = cluster_bootstrap_diff(
        b2b_1["hit"].to_numpy(), b2b_1["game_code"].to_numpy(),
        b2b_0["hit"].to_numpy(), b2b_0["game_code"].to_numpy(),
    )

    # Check side breakdown (YES vs NO on B2B vs non-B2B) -> tests whether market over-prices fatigue!
    side_breakdown = {}
    for sd in ("yes", "no"):
        s1 = b2b_1[b2b_1["side"] == sd]
        s0 = b2b_0[b2b_0["side"] == sd]
        side_breakdown[sd] = {"b2b": bucket_stats(s1), "non_b2b": bucket_stats(s0)}

    # Also check NBA player-box actual efficiency & minutes on B2B vs non-B2B (sports cause!)
    nba_pre = nba_df[nba_df["game_date"] < HOLDOUT_START].dropna(subset=["prior_stat_mean", "l15_load"])
    nba_b1 = nba_pre[nba_pre["is_b2b"] == 1]
    nba_b0 = nba_pre[nba_pre["is_b2b"] == 0]
    sports_mechanism = {
        "nba_b2b_pts_vs_prior_mean": round(float((nba_b1["points"] - nba_b1["prior_stat_mean"]).mean()), 3),
        "nba_nonb2b_pts_vs_prior_mean": round(float((nba_b0["points"] - nba_b0["prior_stat_mean"]).mean()), 3),
        "nba_b2b_min_vs_l15": round(float((nba_b1["minutes"] - nba_b1["l15_load"]).mean()), 3),
        "nba_nonb2b_min_vs_l15": round(float((nba_b0["minutes"] - nba_b0["l15_load"]).mean()), 3),
        "nba_b2b_efg_mean": round(float(nba_b1["efg_pct"].mean()), 4),
        "nba_nonb2b_efg_mean": round(float(nba_b0["efg_pct"].mean()), 4),
        "nba_b2b_n_player_games": int(len(nba_b1)),
        "nba_nonb2b_n_player_games": int(len(nba_b0)),
    }

    return {
        "source": "data/real_kalshi_combos.jsonl (deduped (ticker,side), model_p!=ask, pre-2026-12-28)",
        "kalshi_85p_b2b": bucket_stats(b2b_1),
        "kalshi_85p_non_b2b": bucket_stats(b2b_0),
        "cluster_bootstrap_diff": {
            "diff": round(diff, 4),
            "ci_95": [round(d_lo, 4), round(d_hi, 4)],
            "p_value": round(d_p, 4),
        },
        "by_side": side_breakdown,
        "nba_sports_mechanism": sports_mechanism,
    }
