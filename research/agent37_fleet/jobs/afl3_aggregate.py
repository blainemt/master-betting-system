#!/usr/bin/env python3
"""AFL-3 aggregation: multiple-testing ledger, BH/Bonferroni, summary.json/md. Local, lightweight."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting/research/agent37_fleet/outputs/afl3_kalshi_ask_shrinkage")
SH = BASE / "shards"
ledger = []

def f(x):
    try:
        x = float(x)
        return x if np.isfinite(x) else None
    except Exception:
        return None

def add(**kw):
    ledger.append(kw)

# ---------- Track 1 proxy reproduction (reference only, not real Kalshi) ----------
for s in ("000", "001"):
    r = pd.read_csv(SH / s / "rows.csv")
    for _, x in r.iterrows():
        add(shard=int(s), track=x.track, sport=x.sport, dataset="fs_parlay_legs (proxy prices)", price_source=x.price_source,
            real_kalshi_ask=False, test_window=x.test_season, version=x.rule, n=int(x.n) if pd.notna(x.n) else 0,
            metric="net_roi_pct", effect=f(x.get("roi_pct")), t_game=f(x.get("roi_t_game")), t_date=f(x.get("roi_t_date")),
            p_cons=f(x.get("roi_p_cons")), eligible_for_promotion=False, note="proxy price reproduction of AFL-1; not a real Kalshi ask")
    sc = pd.read_csv(SH / s / "scores.csv")
    for _, x in sc.iterrows():
        add(shard=int(s), track=x.track, sport=x.sport, dataset="fs_parlay_legs (proxy prices)", price_source=x.price_source,
            real_kalshi_ask=False, test_window=x.test_season, version="hgb_s|brier_vs_ask", n=int(x.n),
            metric="brier_diff_model_minus_ask", effect=f(x.get("brier_diff_mean")), t_game=f(x.get("brier_diff_t_game")),
            t_date=f(x.get("brier_diff_t_date")), p_cons=f(x.get("brier_diff_p_cons")), eligible_for_promotion=False,
            note="proxy price reproduction of AFL-1; not a real Kalshi ask")

# ---------- NFL tail audit ----------
r = pd.read_csv(SH / "002" / "rows.csv")
for _, x in r.iterrows():
    add(shard=2, track=x.track, sport="NFL", dataset="fs_parlay_legs + fs_scored (Dec-16 tail models)", price_source="book_contract",
        real_kalshi_ask=False, test_window=x.test_season, version=x.rule, n=int(x.n), metric="net_roi_pct", effect=f(x.roi_pct),
        t_game=f(x.roi_t_game), t_date=f(x.roi_t_date), p_cons=f(x.roi_p_cons), eligible_for_promotion=False,
        note="audit of AFL-1 anomaly; sportsbook contract price")
aud = json.load(open(SH / "002" / "result.json"))
for x in aud["real_kalshi_nfl_floor_compare"]:
    add(shard=2, track="T1_nfl_lgbm_tail_audit", sport="NFL", dataset=x["dataset"], price_source="real Kalshi ask", real_kalshi_ask=True,
        test_window="2026-27", version=f"{x['predictor']}|floor_{x['floor']:.2f}", n=int(x["n"]), metric="net_roi_pct",
        effect=f(x.get("roi_pct")), t_game=f(x.get("roi_t_game")), t_date=f(x.get("roi_t_date")), p_cons=f(x.get("roi_p_cons")),
        eligible_for_promotion=False, note="logged production model, not hgb_s/p_lgbm_tail; comparison only")

# ---------- Track 1 real Kalshi ----------
for s in ("003", "004", "005", "006", "007"):
    r = pd.read_csv(SH / s / "rows.csv")
    for _, x in r.iterrows():
        base = dict(shard=int(s), track=x.track, sport=x.sport, dataset=x.dataset, price_source=x.price_source,
                    real_kalshi_ask=True, test_window="2026-27")
        if x.track == "T1_real_kalshi_market_baseline":
            add(**base, version=x.rule, n=int(x.n), metric="net_roi_pct", effect=f(x.get("roi_pct")), t_game=f(x.get("roi_t_game")),
                t_date=f(x.get("roi_t_date")), p_cons=f(x.get("roi_p_cons")), eligible_for_promotion=False, note="market baseline")
            add(**base, version=x.rule + "|hit_minus_ask", n=int(x.n), metric="hit_minus_ask", effect=f(x.get("gap_hit_minus_ask_mean")),
                t_game=f(x.get("gap_hit_minus_ask_t_game")), t_date=f(x.get("gap_hit_minus_ask_t_date")),
                p_cons=f(x.get("gap_hit_minus_ask_p_cons")), eligible_for_promotion=False, note="calibration diagnostic")
        else:
            n = int(x.n) if pd.notna(x.n) else 0
            elig = bool(n >= 100 and x.cost_model == "base")
            add(**base, version=x.rule, n=n, metric="net_roi_pct", effect=f(x.get("roi_pct")), t_game=f(x.get("roi_t_game")),
                t_date=f(x.get("roi_t_date")), p_cons=f(x.get("roi_p_cons")), eligible_for_promotion=elig,
                note="" if elig else ("sensitivity cost model" if x.cost_model != "base" else "n<100"))
    sc = pd.read_csv(SH / s / "scores.csv")
    for _, x in sc.iterrows():
        add(shard=int(s), track="T1_real_kalshi_score", sport=x.sport, dataset=x.dataset, price_source=x.price_source, real_kalshi_ask=True,
            test_window="2026-27", version=f"{x.predictor}|brier_vs_ask", n=int(x.n), metric="brier_diff_model_minus_ask",
            effect=f(x.get("brier_diff_mean")), t_game=f(x.get("brier_diff_t_game")), t_date=f(x.get("brier_diff_t_date")),
            p_cons=f(x.get("brier_diff_p_cons")), eligible_for_promotion=False, note="scoring diagnostic (negative = model beats ask)")

# ---------- Track 2 ----------
for s in ("008", "009", "010", "011"):
    r = pd.read_csv(SH / s / "rows.csv")
    res = json.load(open(SH / s / "result.json"))
    seg = res["spec"][1]; ds = res["spec"][2]
    for _, x in r.iterrows():
        n = int(x.n_kept) if pd.notna(x.n_kept) else 0
        excl = str(x.kind) in ("exclude", "ask_cap")
        if not excl and x.candidate != "identity_ask":
            # improvement: negative brier diff; t sign follows effect
            elig = bool(n >= 100 and pd.notna(x.get("brier_diff_p_cons")))
            add(shard=int(s), track="T2_shrinkage", sport="NBA", dataset=f"{ds}|{seg}", price_source="real Kalshi ask", real_kalshi_ask=True,
                test_window="2026-27 walk-forward eval dates", version=f"{x.candidate}|{x.eval_subset}|brier_vs_ask", n=n,
                metric="brier_diff_adj_minus_ask", effect=f(x.get("brier_diff_mean")), t_game=f(x.get("brier_diff_t_game")),
                t_date=f(x.get("brier_diff_t_date")), p_cons=f(x.get("brier_diff_p_cons")), eligible_for_promotion=elig,
                direction="negative_is_better", note="" if elig else "n<100 or no p")
        elif excl:
            add(shard=int(s), track="T2_exclusion", sport="NBA", dataset=f"{ds}|{seg}", price_source="real Kalshi ask", real_kalshi_ask=True,
                test_window="2026-27 walk-forward eval dates", version=f"{x.candidate}|{x.eval_subset}|kept_buy_net_roi", n=n,
                metric="net_roi_pct", effect=f(x.get("kept_buy_roi_pct")), t_game=f(x.get("kept_buy_roi_t_game")),
                t_date=f(x.get("kept_buy_roi_t_date")), p_cons=f(x.get("kept_buy_roi_p_cons")),
                eligible_for_promotion=bool(n >= 100 and x.eval_subset == "segment_all"), direction="positive_is_better", note="exclusion/cap rule economics")
        else:
            add(shard=int(s), track="T2_baseline", sport="NBA", dataset=f"{ds}|{seg}", price_source="real Kalshi ask", real_kalshi_ask=True,
                test_window="2026-27 walk-forward eval dates", version=f"identity_ask|{x.eval_subset}|hit_minus_ask", n=n,
                metric="hit_minus_ask", effect=f(x.get("gap_hit_minus_ask_mean")), t_game=f(x.get("gap_hit_minus_ask_t_game")),
                t_date=f(x.get("gap_hit_minus_ask_t_date")), p_cons=f(x.get("gap_hit_minus_ask_p_cons")), eligible_for_promotion=False,
                note="pocket calibration diagnostic")
    p = pd.read_csv(SH / s / "parlays.csv")
    for _, x in p.iterrows():
        if x.candidate == "identity_ask" or not x.n_parlays:
            continue
        if str(x.kind) if "kind" in p.columns else False:
            pass
        add(shard=int(s), track="T2_parlay", sport="NBA", dataset=f"{ds}|{seg}", price_source="real Kalshi ask", real_kalshi_ask=True,
            test_window="2026-27 walk-forward eval dates", version=f"{x.candidate}|{x['mode']}|k={int(x.k)}|joint_brier_vs_ask",
            n=int(x.n_parlays), metric="joint_brier_diff_adj_minus_ask", effect=f(x.get("joint_brier_diff_adj_minus_ask")),
            t_game=None, t_date=f(x.get("joint_brier_diff_adj_minus_ask_t_date")), p_cons=f(x.get("joint_brier_diff_adj_minus_ask_p_date")),
            eligible_for_promotion=False, direction="negative_is_better",
            note="Monte Carlo parlays overlap heavily within a date; diagnostic only")

L = pd.DataFrame(ledger)
L.insert(0, "ledger_id", [f"AFL3-{i:04d}" for i in range(len(L))])

# ---------- multiplicity over eligible hypotheses with a p-value ----------
fam = L[L.eligible_for_promotion & L.p_cons.notna()].copy()
m = len(fam)
fam = fam.sort_values("p_cons")
ranks = np.arange(1, m + 1)
bh = fam.p_cons.to_numpy() * m / ranks
bh = np.minimum.accumulate(bh[::-1])[::-1]
fam["bh_q"] = np.minimum(bh, 1.0)
fam["bonf_p"] = np.minimum(fam.p_cons * m, 1.0)
L["bh_q"] = np.nan; L["bonf_p"] = np.nan
L.loc[fam.index, "bh_q"] = fam.bh_q; L.loc[fam.index, "bonf_p"] = fam.bonf_p

def promoted(x):
    if not x.eligible_for_promotion or pd.isna(x.bh_q):
        return False
    tg, td = x.t_game, x.t_date
    if pd.isna(tg) or pd.isna(td):
        return False
    better_neg = x.get("direction") == "negative_is_better"
    sign_ok = (x.effect < 0 and tg <= -3 and td <= -3) if better_neg else (x.effect > 0 and tg >= 3 and td >= 3)
    return bool(sign_ok and x.bh_q <= 0.05 and x.bonf_p <= 0.05)
L["promoted"] = L.apply(promoted, axis=1)
L["family_size_m"] = m
L.to_csv(BASE / "multiple_testing_ledger.csv", index=False)
with open(BASE / "multiple_testing_ledger.jsonl", "w") as fh:
    for rec in L.to_dict(orient="records"):
        fh.write(json.dumps({k: (None if (isinstance(v, float) and not np.isfinite(v)) else v) for k, v in rec.items()}, default=str) + "\n")
print("ledger rows", len(L), "family m", m, "promoted", int(L.promoted.sum()))
print(L.groupby("track").size().to_string())
# near misses
nm = L[L.eligible_for_promotion].copy()
nm["tmin"] = nm[["t_game", "t_date"]].abs().min(axis=1)
print(nm.sort_values("p_cons")[["ledger_id", "track", "sport", "dataset", "version", "n", "effect", "t_game", "t_date", "p_cons", "bh_q", "bonf_p"]].head(15).round(4).to_string(index=False))
