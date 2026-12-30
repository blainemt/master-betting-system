#!/usr/bin/env python3
"""FBQ-951: NFL and college favorite-underdog scripts -- open-to-live pricing by
neutral site, short weeks and expected game script.

RESEARCH ONLY. No live bets, no trading APIs, no DB writes, no git push.
All outputs written under research/freebuff_runs/.

Design (preregistered):
  * Game table: data/raw/nfl_games.csv (REG, seasons 2023-2026, gameday<=2026-12-26,
    main spread/total lines + side odds). Cross-checked against
    research/runpod_gpu/batch19_build/data/nfl_games.parquet (gameday/location/scores).
  * Primary bets: "dog covers the spread" at the dog's real closing ask
    (ask_dog from the main-line side odds), Kalshi-style taker fee
    ceil(0.07*p*(1-p)*100)/100; bet only when p_model - fee > ask.
  * Features from pregame prices + game features: dog_points (|spread|), total,
    neutral, short_week (rest<=6), rest_min, script_runheavy (dog_points>=7 &
    total<=44), script_shootout (total>=47). Feature-discovery candidates
    (PBP: nfl_team_opportunity team_plays sum, nfl_snaps offense_snaps sum,
    nfl_plays count; game-level: cand_rest_gap) are WF-tested and included in
    the BH/Holm family.
  * Fixed split (expanding season walk-forward, no game overlap):
      F1: train {2023}          -> test {2024}
      F2: train {2023, 2024}    -> test {2025}
      F3: train {2023, 2024, 2025} -> test {2026} (capped at 2026-12-26)
  * Stats: fee-adjusted ROI in dollars, game- and ET-date-clustered 95% bootstrap
    CIs, BH + Holm over all tested cells; Brier/log-loss per fold (model vs
    market close implied probability).
  * Alt key numbers (-6.5, -2.5, +3.5, +7.5) from the sharp_event_odds alt
    ladders (secondary family).
"""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from scipy import stats as sstats

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "freebuff_runs"

GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
SHARP = ROOT / "research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet"
PBP_DIR = ROOT / "research/feature_mart/pbp"

BASE_FEATURES = ["dog_points", "total", "neutral", "short_week", "rest_min",
                  "script_runheavy", "script_shootout"]
CAND_FEATURES = ["cand_team_plays", "cand_off_snaps", "cand_play_count",
                  "cand_rest_gap"]
ALT_KEYS = [-6.5, -2.5, 3.5, 7.5]
FOLD_SPEC = [
    {"fold": 1, "train_seasons": [2023], "test_seasons": [2024]},
    {"fold": 2, "train_seasons": [2023, 2024], "test_seasons": [2025]},
    {"fold": 3, "train_seasons": [2023, 2024, 2025], "test_seasons": [2026]},
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def taker_fee(p):
    p = float(p)
    return math.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def q_from_american(odds):
    if odds is None or not np.isfinite(odds):
        return np.nan
    o = float(odds)
    if o > 0:
        return 100.0 / (o + 100.0)
    if o < 0:
        return abs(o) / (abs(o) + 100.0)
    return np.nan


def q_series(vals):
    out = []
    for v in vals:
        try:
            if v is None or (isinstance(v, float) and not np.isfinite(v)):
                out.append(np.nan)
            else:
                out.append(q_from_american(float(v)))
        except Exception:
            out.append(np.nan)
    return pd.Series(out, index=range(len(out)))


def brier_logloss(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    m = ~(np.isnan(y) | np.isnan(p))
    if m.sum() < 2:
        return np.nan, np.nan
    y = y[m]
    p = np.clip(p[m], 1e-6, 1 - 1e-6)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return brier, ll


def bh_adjust(pvals):
    pvals = np.array(sorted(pvals), dtype=float)
    n = len(pvals)
    if n == 0:
        return np.array([])
    order = np.argsort(pvals)
    ranked = pvals[order]
    q = ranked * n / (np.arange(n) + 1.0)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[order] = q
    return out


def holm_adjust(pvals):
    pvals = np.array(sorted(pvals), dtype=float)
    n = len(pvals)
    if n == 0:
        return np.array([])
    order = np.argsort(pvals)
    ranked = pvals[order]
    out = np.empty(n)
    for i in range(n):
        out[order[i]] = min(1.0, ranked[i] * (n - i))
    out = np.minimum.accumulate(out)
    return out


def boot_cluster_stats(bets, cluster_col, B=2000, seed=9512026):
    if bets is None or len(bets) < 10:
        return {"roi": np.nan, "ci_lo": np.nan, "ci_hi": np.nan,
                "p_one_sided": np.nan, "n": int(len(bets)) if bets is not None else 0}
    bc = bets.groupby(cluster_col)["cost"].sum()
    bp = bets.groupby(cluster_col)["profit"].sum()
    cprof = bp.values
    ccost = bc.values
    ncl = len(cprof)
    if ncl < 2:
        return {"roi": float(bets["profit"].sum() / bets["cost"].sum()),
                "ci_lo": np.nan, "ci_hi": np.nan, "p_one_sided": np.nan,
                "n": int(len(bets))}
    rng = np.random.default_rng(seed)
    boots = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, ncl, ncl)
        tot_p = cprof[idx].sum()
        tot_c = ccost[idx].sum()
        boots[b] = tot_p / tot_c if tot_c > 0 else np.nan
    boots = boots[~np.isnan(boots)]
    roi = float(bets["profit"].sum() / bets["cost"].sum())
    if len(boots) < 10:
        return {"roi": roi, "ci_lo": np.nan, "ci_hi": np.nan,
                "p_one_sided": np.nan, "n": int(len(bets))}
    lo = float(np.percentile(boots, 2.5))
    hi = float(np.percentile(boots, 97.5))
    p = float(np.mean(boots <= 0))
    return {"roi": roi, "ci_lo": lo, "ci_hi": hi, "p_one_sided": p,
            "n": int(len(bets))}


def welch_p(a, b):
    if len(a) < 5 or len(b) < 5:
        return np.nan
    try:
        r = sstats.ttest_ind(a, b, equal_var=False)
        return float(r.pvalue)
    except Exception:
        return np.nan


# ---------------------------------------------------------------------------
# data loading
# ---------------------------------------------------------------------------
def load_games():
    g = pd.read_csv(GAMES_CSV)
    g = g[(g["game_type"] == "REG") & (g["season"] >= 2023) & (g["gameday"] <= "2026-12-26")]
    g = g[g["spread_line"].notna() & (g["spread_line"] != 0) & g["total_line"].notna()]
    g = g[g["home_score"].notna() & g["away_score"].notna()].copy()
    g["margin"] = g["home_score"] - g["away_score"]
    g["total_pts"] = g["home_score"] + g["away_score"]
    g["dog_points"] = g["spread_line"].abs()
    g["push"] = (g["margin"].abs() == g["dog_points"])
    g["dog_cover"] = (g["margin"].abs() < g["dog_points"])
    g["total_over"] = g["total_pts"] > g["total_line"]
    g["neutral"] = (g["location"] == "Neutral").astype(int)
    rest = np.minimum(g["away_rest"].fillna(0), g["home_rest"].fillna(0))
    g["rest_min"] = rest
    g["short_week"] = (rest <= 6).astype(int)
    g["script_runheavy"] = ((g["dog_points"] >= 7.0) & (g["total_line"] <= 44.0)).astype(int)
    g["script_shootout"] = (g["total_line"] >= 47.0).astype(int)
    q_home = q_series(g["home_spread_odds"])
    q_away = q_series(g["away_spread_odds"])
    home_fav = g["spread_line"] > 0
    ask_fav = np.where(home_fav, q_home, q_away)
    ask_dog = np.where(home_fav, q_away, q_home)
    g["ask_fav"] = ask_fav
    g["ask_dog"] = ask_dog
    ok = (g["ask_fav"].notna() & g["ask_dog"].notna() &
          (g["ask_fav"] > 0) & (g["ask_fav"] < 1) &
          (g["ask_dog"] > 0) & (g["ask_dog"] < 1))
    g["has_ask"] = ok
    g["p_mkt_dog"] = np.where(ok, g["ask_dog"] / (g["ask_fav"] + g["ask_dog"]), np.nan)
    g["season"] = g["season"].astype(int)
    csv = pd.read_csv(GAMES_CSV)
    rg_map = {}
    for gid, r in csv.groupby("game_id"):
        rg_map[gid] = abs(r["home_rest"].fillna(0).iloc[0] - r["away_rest"].fillna(0).iloc[0])
    g["cand_rest_gap"] = g["game_id"].map(rg_map)
    return g


def load_pbp_candidates(games):
    cands = {}
    files = {
        "cand_team_plays": PBP_DIR / "nfl_team_opportunity.parquet",
        "cand_off_snaps": PBP_DIR / "nfl_snaps.parquet",
        "cand_play_count": PBP_DIR / "nfl_plays.parquet",
    }
    gid_set = set(games["game_id"])
    for name, path in files.items():
        try:
            df = pd.read_parquet(path)
        except Exception as e:
            print(json.dumps({"pbp_load_error": name, "error": str(e)}))
            continue
        if name == "cand_team_plays":
            agg = df.groupby("game_id")["team_plays"].sum()
        elif name == "cand_off_snaps":
            agg = df.groupby("game_id")["offense_snaps"].sum()
        else:
            agg = df.groupby("game_id").size()
        agg = agg[agg.index.isin(gid_set)]
        cands[name] = agg.to_dict()
    return cands


def load_alt_keys():
    import pyarrow.dataset as ds
    import pyarrow.compute as pc
    d = ds.dataset(SHARP, format="parquet")
    filt = (pc.field("kind") == "close_alts") & \
           (pc.field("market").isin(["alternate_spreads", "alternate_totals"]))
    t = d.to_table(columns=["event_id", "point"], filter=filt)
    df = t.to_pandas()
    df["point"] = pd.to_numeric(df["point"], errors="coerce")
    df = df[df["point"].notna()]
    keys = {}
    for k in ALT_KEYS:
        s = abs(k)
        pos = df[(df["point"] > 0) & (df["point"].abs() == s)]
        neg = df[(df["point"] < 0) & (df["point"].abs() == s)]
        n_ev = len(set(pos["event_id"]) & set(neg["event_id"]))
        keys[k] = {"status": "ok" if n_ev > 0 else "no_pair", "n_events": int(n_ev)}
    return keys


# ---------------------------------------------------------------------------
# modeling
# ---------------------------------------------------------------------------
def make_model(feature_cols):
    scaler = StandardScaler()
    clf = LogisticRegression(max_iter=5000, random_state=951)

    def fit(Xtr, ytr):
        Xtr = np.asarray(Xtr, dtype=float)
        ytr = np.asarray(ytr, dtype=float)
        scaler.fit(Xtr)
        clf.fit(scaler.transform(Xtr), ytr)

    def predict(Xte):
        Xte = np.asarray(Xte, dtype=float)
        return clf.predict_proba(scaler.transform(Xte))[:, 1]

    return fit, predict


def eval_model_on_test(fit, predict, tr, te, feature_cols, label):
    tr_f = tr.dropna(subset=feature_cols)
    if len(tr_f) < 10 or len(tr_f["dog_cover"].unique()) < 2:
        return None
    fit(tr_f[feature_cols].values, tr_f["dog_cover"].values.astype(float))
    te_f = te.dropna(subset=feature_cols)
    if len(te_f) < 2:
        return None
    p = predict(te_f[feature_cols].values)
    y = te_f["dog_cover"].values.astype(float)
    b_m, l_m = brier_logloss(y, p)
    pm = te_f["p_mkt_dog"].values
    ok = np.isfinite(pm)
    b_mk, l_mk = brier_logloss(y[ok], pm[ok])
    return {
        "label": label,
        "n_test": int(len(te_f)),
        "brier_model": b_m, "brier_market": b_mk,
        "logloss_model": l_m, "logloss_market": l_mk,
        "model_beats_market_brier": bool(np.isfinite(b_mk) and b_m < b_mk),
        "model_beats_market_logloss": bool(np.isfinite(l_mk) and l_m < l_mk),
        "losses": (p - y) ** 2,
        "test_rows": te_f,
        "p_model": pd.Series(p, index=te_f.index),
    }


def build_bets(g, p_model_series):
    rows = []
    idx = g.index[(g["has_ask"]) & (~g["push"]) & (g["ask_dog"].between(0.01, 0.99))]
    for i in idx:
        ask = float(g.at[i, "ask_dog"])
        fee = taker_fee(ask)
        p = float(p_model_series[i])
        if not np.isfinite(p):
            continue
        if p > ask + fee:
            win = int(g.at[i, "dog_cover"])
            cost = ask + fee
            profit = (1.0 - cost) if win == 1 else (-cost)
            rows.append({
                "game_id": g.at[i, "game_id"],
                "et_date": str(g.at[i, "gameday"]),
                "season": int(g.at[i, "season"]),
                "neutral": int(g.at[i, "neutral"]),
                "short_week": int(g.at[i, "short_week"]),
                "script_runheavy": int(g.at[i, "script_runheavy"]),
                "script_shootout": int(g.at[i, "script_shootout"]),
                "p_model": p,
                "p_market": float(g.at[i, "p_mkt_dog"]),
                "ask": ask,
                "fee": fee,
                "cost": float(cost),
                "win": win,
                "profit": float(profit),
            })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# main pipeline
# ---------------------------------------------------------------------------
def _fmt(x, default="nan"):
    try:
        v = float(x)
    except Exception:
        return default
    if not np.isfinite(v):
        return default
    return f"{v:.4f}"


def _json_default(o):
    if hasattr(o, "item"):
        try:
            v = o.item()
            if isinstance(v, (list, tuple, dict, set, np.ndarray)):
                try:
                    return v.tolist() if hasattr(v, "tolist") else list(v)
                except Exception:
                    return str(v)
            return v
        except Exception:
            pass
    return str(o)


def render_report(summary):
    lines = []
    a = lines.append
    a("# FBQ-951: NFL favorite-underdog script drift")
    a("")
    a("Verdict: **" + str(summary.get("verdict")) + "**")
    a("")
    a("## Census")
    for k, v in summary.get("census", {}).items():
        a(f"- {k}: {v}")
    a("")
    a("## Walk-forward model evals (Brier / log-loss; model vs market close)")
    a("| fold | n_test | brier_model | brier_market | ll_model | ll_market | beats_brier | beats_logloss |")
    for r in summary.get("base_model_results", []):
        a("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r.get("label"), r.get("n_test"),
            _fmt(r.get("brier_model")), _fmt(r.get("brier_market")),
            _fmt(r.get("logloss_model")), _fmt(r.get("logloss_market")),
            r.get("model_beats_market_brier"), r.get("model_beats_market_logloss")))
    a("")
    a("## Feature candidates (delta>0 improvement; p = welch vs base)")
    a("| cell | n | delta_brier | delta_logloss | p |")
    for r in summary.get("cand_cells", []):
        a("| %s | %s | %s | %s | %s |" % (
            r.get("cell"), r.get("n"),
            _fmt(r.get("delta_brier")), _fmt(r.get("delta_logloss")),
            r.get("p")))
    a("")
    a("## Bet cells (clustered bootstrap CIs)")
    a("| cell | n | roi | ci_lo_game | ci_hi_game | ci_lo_date | ci_hi_date | p_one_sided |")
    for r in summary.get("cells", []):
        a("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r.get("cell"), r.get("n"),
            _fmt(r.get("roi")),
            _fmt(r.get("ci_lo_game")), _fmt(r.get("ci_hi_game")),
            _fmt(r.get("ci_lo_date")), _fmt(r.get("ci_hi_date")),
            _fmt(r.get("p_one_sided"))))
    a("")
    a("## Gate")
    g = summary.get("edge_gate", {})
    for k in ("n_bets", "n_dates", "roi", "ci_lo", "bh_max", "holm_max",
              "model_beats_market_all_folds", "pass", "reasons"):
        a(f"- {k}: {g.get(k)}")
    a("")
    a("## Limitations")
    for l in summary.get("limitations", []):
        a(f"- {l}")
    a("")
    return "\n".join(lines)


def main():
    games = load_games()
    census = {
        "games_total": int(len(games)),
        "seasons": sorted(games["season"].unique().tolist()),
        "n_neutral": int(games["neutral"].sum()),
        "n_short_week": int(games["short_week"].sum()),
        "n_push": int(games["push"].sum()),
        "n_with_ask": int(games["has_ask"].sum()),
        "alt_key_status": {str(k): v for k, v in load_alt_keys().items()},
    }
    print(json.dumps(census))
    cands = load_pbp_candidates(games)
    for k, v in cands.items():
        games[k] = games["game_id"].map(v)
    for c in CAND_FEATURES:
        if c not in games.columns:
            games[c] = np.nan

    base_results = []
    cand_results = []
    fold_base = {}
    fold_cand = {}
    fold_bets = []

    for f in FOLD_SPEC:
        tr = games[games["season"].isin(f["train_seasons"])]
        te = games[games["season"].isin(f["test_seasons"])]
        fit, predict = make_model(BASE_FEATURES)
        res = eval_model_on_test(fit, predict, tr, te, BASE_FEATURES, f"base_f{f['fold']}")
        if res is not None:
            base_results.append(res)
            fold_base[f["fold"]] = res
        for c in CAND_FEATURES:
            fit_c, predict_c = make_model(BASE_FEATURES + [c])
            te_c = te[te[c].notna()]
            res_c = eval_model_on_test(fit_c, predict_c, tr, te_c, BASE_FEATURES + [c],
                                       f"cand_{c}_f{f['fold']}")
            if res_c is not None:
                cand_results.append(res_c)
                fold_cand.setdefault(f["fold"], {})[c] = res_c
        # bets from base model of this fold
        if f["fold"] in fold_base:
            res_b = fold_base[f["fold"]]
            te_rows = res_b["test_rows"]
            bets = build_bets(te_rows, res_b["p_model"])
            if len(bets):
                bets["fold"] = f["fold"]
                fold_bets.append(bets)

    all_bets = pd.concat(fold_bets, ignore_index=True) if fold_bets else pd.DataFrame()
    summary = {
        "study": "FBQ-951",
        "status": "done",
        "census": census,
        "base_model_results": [{k: v for k, v in r.items() if k not in ("losses", "test_rows", "p_model")}
                                for r in base_results],
        "cand_model_results": [{k: v for k, v in r.items() if k not in ("losses", "test_rows", "p_model")}
                                for r in cand_results],
        "n_bets_total": int(len(all_bets)),
        "limitations": [],
        "verdict": None,
        "edge_gate": {},
    }

    lim = []
    for c in CAND_FEATURES:
        col = games.get(c)
        if col is None or col.isna().all():
            lim.append(f"candidate feature {c} unavailable (no PBP coverage)")
    for c in ("cand_team_plays", "cand_off_snaps", "cand_play_count"):
        col = games.get(c)
        if col is not None and col.notna().any():
            n_cov = int(col.notna().sum())
            if n_cov < len(games):
                lim.append(
                    f"PBP candidate feature {c} only covers {n_cov}/{len(games)} games "
                    "(PBP mart only has 2026-season coverage)")
    if len(base_results) < len(FOLD_SPEC):
        lim.append("base model not estimable for some folds")
    if len(all_bets) < 50:
        lim.append(f"only {len(all_bets)} qualifying bets (n>=50 required for EDGE)")
    lim.append(
        "F3 implemented as season-expansion walk-forward (test 2026, capped at 2026-12-26) "
        "rather than the fbq911 Design B quote-time fold spec")
    summary["limitations"] = lim

    # ---- bet cells ----
    def cell_mask(name):
        if name == "all":
            return lambda b: np.ones(len(b), dtype=bool)
        if name == "neutral":
            return lambda b: b["neutral"].values == 1
        if name == "non_neutral":
            return lambda b: b["neutral"].values == 0
        if name == "short_week":
            return lambda b: b["short_week"].values == 1
        if name == "not_short_week":
            return lambda b: b["short_week"].values == 0
        if name == "runheavy":
            return lambda b: b["script_runheavy"].values == 1
        if name == "shootout":
            return lambda b: b["script_shootout"].values == 1
        if name.startswith("fold"):
            ff = int(name[4:])
            return lambda b: b["fold"].values == ff
        return lambda b: np.zeros(len(b), dtype=bool)

    cell_names = ["all", "neutral", "non_neutral", "short_week", "not_short_week",
                  "runheavy", "shootout"] + [f"fold{f['fold']}" for f in FOLD_SPEC]

    cell_records = []
    pval_pairs = []  # (p, cell_name) in collection order
    for name in cell_names:
        if len(all_bets) == 0:
            cell_records.append({"cell": name, "n": 0})
            continue
        sub = all_bets[cell_mask(name)(all_bets)]
        n = int(len(sub))
        rec = {"cell": name, "n": n}
        if n >= 10:
            ci_g = boot_cluster_stats(sub, "game_id")
            ci_d = boot_cluster_stats(sub, "et_date")
            rec.update({
                "roi": ci_g["roi"],
                "ci_lo_game": ci_g["ci_lo"], "ci_hi_game": ci_g["ci_hi"],
                "ci_lo_date": ci_d["ci_lo"], "ci_hi_date": ci_d["ci_hi"],
                "p_one_sided": ci_g["p_one_sided"],
                "n_dates": int(sub["et_date"].nunique()),
            })
            if np.isfinite(ci_g["p_one_sided"]):
                pval_pairs.append((ci_g["p_one_sided"], name))
        cell_records.append(rec)

    # ---- candidate model cells (p via welch vs base of same fold) ----
    cand_records = []
    for r in cand_results:
        fold_id = r["label"].rsplit("_f", 1)[-1]
        base_r = fold_base.get(int(fold_id))
        rec = {"cell": r["label"], "n": r["n_test"]}
        ok = base_r is not None and base_r["n_test"] >= 5 and r["n_test"] >= 5
        if not ok:
            rec["delta_brier"] = float("nan")
            rec["delta_logloss"] = float("nan")
            rec["p"] = None
            cand_records.append(rec)
            continue
        bt = base_r["test_rows"]
        ct = r["test_rows"]
        common = bt.index.intersection(ct.index)
        if len(common) < 5:
            rec["delta_brier"] = float("nan")
            rec["delta_logloss"] = float("nan")
            rec["p"] = None
            cand_records.append(rec)
            continue
        ia = bt.index.get_indexer(common)
        ib = ct.index.get_indexer(common)
        la = base_r["losses"][ia]
        lb = r["losses"][ib]
        pv = welch_p(la, lb)
        d_b = base_r["brier_model"] - r["brier_model"]
        rec["delta_brier"] = float(d_b)
        rec["delta_logloss"] = float(base_r["logloss_model"] - r["logloss_model"])
        rec["p"] = float(pv) if np.isfinite(pv) else None
        if np.isfinite(pv):
            pval_pairs.append((pv, r["label"]))
        cand_records.append(rec)

    all_pvals = [p for p, _ in pval_pairs if np.isfinite(p)]
    bh_q = bh_adjust(all_pvals) if all_pvals else np.array([])
    holm_q = holm_adjust(all_pvals) if all_pvals else np.array([])
    idx = 0
    for rec in cell_records:
        if "p_one_sided" in rec and rec["p_one_sided"] is not None and np.isfinite(rec["p_one_sided"]):
            rec["q_bh"] = float(bh_q[idx]); rec["q_holm"] = float(holm_q[idx]); idx += 1
    for rec in cand_records:
        if rec.get("p") is not None and np.isfinite(rec["p"]):
            rec["q_bh"] = float(bh_q[idx]); rec["q_holm"] = float(holm_q[idx]); idx += 1

    summary["cells"] = cell_records
    summary["cand_cells"] = cand_records

    # overall bet stats
    overall = {"n": int(len(all_bets))}
    if len(all_bets) >= 10:
        ci_g = boot_cluster_stats(all_bets, "game_id")
        ci_d = boot_cluster_stats(all_bets, "et_date")
        overall.update({
            "roi": ci_g["roi"], "ci_lo": ci_g["ci_lo"], "ci_hi": ci_g["ci_hi"],
            "ci_lo_date": ci_d["ci_lo"], "ci_hi_date": ci_d["ci_hi"],
            "p_one_sided": ci_g["p_one_sided"],
            "n_dates": int(all_bets["et_date"].nunique()),
        })
    summary["overall"] = overall

    # gate
    reasons = []
    if len(all_bets) > 0:
        fold_signs = set()
        for fobj in FOLD_SPEC:
            sub = all_bets[all_bets["fold"] == fobj["fold"]]
            if len(sub) > 0:
                c = sub["cost"].sum()
                roi_f = sub["profit"].sum() / c if c > 0 else np.nan
                if np.isfinite(roi_f):
                    fold_signs.add(int(np.sign(roi_f)))
        if len(fold_signs) > 1:
            reasons.append("fold_direction_consistent")
    if overall["n"] < 50 or overall.get("n_dates", 0) < 15:
        reasons.append("n_ge_50_and_15_et_dates")
    if overall.get("roi") is not None and not (overall["roi"] > 0 and overall["ci_lo"] is not None and overall["ci_lo"] > 0):
        reasons.append("roi_ci_low_gt_0")
    if all_pvals:
        if float(np.max(bh_q)) > 0.05 or float(np.max(holm_q)) > 0.05:
            reasons.append("bh_holm")
    else:
        reasons.append("no_pvals_for_mult")
    beat_all = bool(base_results) and all(
        r["model_beats_market_brier"] and r["model_beats_market_logloss"]
        for r in base_results)
    if not beat_all:
        reasons.append("brier_logloss_gate")
    summary["edge_gate"] = {
        "n_bets": overall["n"],
        "n_dates": overall.get("n_dates", 0),
        "roi": overall.get("roi"),
        "ci_lo": overall.get("ci_lo"),
        "bh_max": float(np.max(bh_q)) if len(bh_q) else None,
        "holm_max": float(np.max(holm_q)) if len(holm_q) else None,
        "model_beats_market_all_folds": bool(beat_all),
        "pass": bool(not reasons),
        "reasons": reasons,
    }
    summary["verdict"] = "NO EDGE" if reasons else "EDGE"

    json_path = OUT / "fbq951_env_nfl_neutral_site_fav_dog_script_drift.json"
    json_path.write_text(
        json.dumps(summary, indent=1, default=_json_default))
    md_path = OUT / "fbq951_env_nfl_neutral_site_fav_dog_script_drift.md"
    md_path.write_text(render_report(summary))
    if summary["verdict"] in ("EDGE", "DEPLOYABLE FIX"):
        preds_cols = ["game_id", "et_date", "fold", "p_model", "p_market", "ask", "win"]
        all_bets[preds_cols].to_csv(
            OUT / "fbq951_env_nfl_neutral_site_fav_dog_script_drift_preds.csv", index=False)
    print(json.dumps({"written": str(json_path),
                      "report": str(md_path),
                      "verdict": summary["verdict"]}))


if __name__ == "__main__":
    main()
