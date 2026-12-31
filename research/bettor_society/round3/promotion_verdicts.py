#!/usr/bin/env python3
"""GB-210 Round 3: promotion verdicts per PREREGISTRATION_R3.md + ledger rows."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd

BS = Path("/workspace/master-betting/research/bettor_society")
R3 = BS / "round3"
OUT = R3 / "out"

def mcnemar_one_sided(y, pa, pb):
    ca = (pa >= 0.5) == y
    cb = (pb >= 0.5) == y
    b = int(np.sum(ca & ~cb)); c = int(np.sum(~ca & cb))
    if b + c == 0: return b, c, 1.0
    z = (b - c) / math.sqrt(b + c)
    p = 0.5 * math.erfc(z / math.sqrt(2))  # one-sided, H1: parliament better
    return b, c, p

def bh(ps):
    m = len(ps); order = np.argsort(ps); q = np.empty(m); prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, ps[i] * m / rank); q[i] = prev
    return q

def tier_acc(p, y, cov):
    k = max(10, int(round(len(y) * cov)))
    idx = np.argsort(-np.abs(p - 0.5))[:k]
    return float(np.mean((p[idx] >= 0.5) == y[idx])), int(k)

def evaluate(name, path, fresh_eras):
    d = pd.read_parquet(path)
    d = d[d["era"].isin(fresh_eras)]
    y = d["y"].to_numpy(); pp = d["p_parl"].to_numpy(); pb = d["p_base"].to_numpy(); mp = d["market_p"].to_numpy()
    era_rows = []
    for e, g in d.groupby("era"):
        era_rows.append({"era": int(e), "n": int(len(g)),
                         "parl": float(np.mean((g.p_parl >= .5) == g.y)), "base": float(np.mean((g.p_base >= .5) == g.y)),
                         "market": float(np.mean((g.market_p >= .5) == g.y))})
    b, c, p = mcnemar_one_sided(y, pp, pb)
    res = {"candidate": name, "fresh_eras": [int(e) for e in fresh_eras], "n": int(len(y)),
           "parl_100": float(np.mean((pp >= .5) == y)), "base_100": float(np.mean((pb >= .5) == y)),
           "market_100": float(np.mean((mp >= .5) == y)),
           "mcnemar_parl_only_right": b, "mcnemar_base_only_right": c, "p_one_sided_mcnemar": p,
           "era_beat_rate": float(np.mean([r["parl"] >= r["base"] for r in era_rows])), "eras": era_rows}
    for cov in (0.35, 0.10):
        a1, k = tier_acc(pp, y, cov); a2, _ = tier_acc(pb, y, cov)
        res[f"parl_{int(cov*100)}"] = a1; res[f"base_{int(cov*100)}"] = a2; res[f"n_{int(cov*100)}"] = k
    return res

def cluster_boot_alt(path, cov=0.20, reps=5000, seed=7):
    j = pd.read_parquet(path).sort_values("conf", ascending=False).reset_index(drop=True)
    k = max(15, int(round(len(j) * cov)))
    sl = j.iloc[:k]
    games = sl["game_id"].astype(str).to_numpy()
    uniq = np.unique(games)
    idx_by_game = {g: np.where(games == g)[0] for g in uniq}
    hit = sl["actual_hit"].to_numpy(); ask = sl["implied_ask"].to_numpy()
    rng = np.random.default_rng(seed)
    edges = []
    for _ in range(reps):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        ii = np.concatenate([idx_by_game[g] for g in pick])
        edges.append(hit[ii].mean() - ask[ii].mean())
    edges = np.array(edges)
    # per-era edge
    per_era = []
    jj = j.copy()
    for e, g in jj.groupby("era"):
        kk = max(5, int(round(len(g) * cov)))
        s2 = g.sort_values("conf", ascending=False).iloc[:kk]
        per_era.append({"era": int(e), "n": int(len(s2)), "hit": float(s2.actual_hit.mean()), "ask": float(s2.implied_ask.mean()),
                        "edge": float(s2.actual_hit.mean() - s2.implied_ask.mean())})
    return {"n": int(len(sl)), "n_games": int(len(uniq)), "hit": float(hit.mean()), "ask": float(ask.mean()),
            "edge": float(hit.mean() - ask.mean()), "boot_ci95": [float(np.quantile(edges, .025)), float(np.quantile(edges, .975))],
            "p_one_sided_edge_le_0": float(np.mean(edges <= 0)), "per_era": per_era,
            "era_positive_rate": float(np.mean([r["edge"] > 0 for r in per_era]))}

def main():
    cands = [
        ("NBA_PROP_3PM_HYBRID", OUT / "oos_NBA_PROP_3PM_HYBRID.parquet", [20240, 20241]),
        ("NBA_PROP_AST_HYBRID", OUT / "oos_NBA_PROP_AST_HYBRID.parquet", [20240, 20241]),
        ("NCAAB_SPREAD_R2_MONTHLY", OUT / "oos_NCAAB_SPREAD_R2_MONTHLY.parquet", [202401, 202402, 202403]),
    ]
    res = [evaluate(*c) for c in cands]
    q = bh([r["p_one_sided_mcnemar"] for r in res])
    for r, qq in zip(res, q):
        r["bh_fdr"] = float(qq)
        r["passes_gate"] = bool(r["parl_100"] > r["base_100"] and r["era_beat_rate"] >= 0.60 and qq < 0.10)
        r["verdict"] = "PROMOTE" if r["passes_gate"] else "HOLD"
    alt = cluster_boot_alt(R3 / "matched_real_alts_NCAAB_SPREAD_R2.parquet")
    # replication on Round 2 scored eras
    repl = {}
    s2 = json.load(open(BS / "out_r2/summary_r2.json"))
    for k in ["NBA_PROP_3PM_HYBRID", "NBA_PROP_AST_HYBRID", "NCAAB_SPREAD_R2"]:
        r = s2[k]
        repl[k] = {"n": r["n_oos_games"], "parl_100": r["parliament"]["tiers"]["100%"]["acc"], "base_100": r["baseline"]["tiers"]["100%"]["acc"],
                   "parl_35": r["parliament"]["tiers"]["35%"]["acc"], "base_35": r["baseline"]["tiers"]["35%"]["acc"], "era_beat_rate": r["era_beat_rate"]}
    out = {"preregistration": "research/bettor_society/round3/PREREGISTRATION_R3.md", "holdout_touched": False,
           "fresh": res, "ncaab_real_alt_20pct_replication": alt, "round2_replication": repl}
    (R3 / "promotion_verdicts.json").write_text(json.dumps(out, indent=2))
    # ledger
    led = BS / "multiple_testing_ledger.jsonl"
    lines = [l for l in led.read_text().splitlines() if l.strip() and "GB-210_round3" not in l]
    for r in res:
        lines.append(json.dumps({"experiment": "GB-210_round3_preregistered_promotion", "society": r["candidate"], "sample": "fresh_eras",
                                 "fresh_eras": r["fresh_eras"], "n": r["n"], "parl_100": r["parl_100"], "base_100": r["base_100"],
                                 "p_one_sided": r["p_one_sided_mcnemar"], "bh_fdr": r["bh_fdr"], "era_beat_rate": r["era_beat_rate"],
                                 "verdict": r["verdict"], "holdout_touched": False}))
    lines.append(json.dumps({"experiment": "GB-210_round3_preregistered_promotion", "society": "NCAAB_SPREAD_R2_real_alt_20pct",
                             "sample": "replication_round2_eras", "n": alt["n"], "edge": alt["edge"], "p_one_sided": alt["p_one_sided_edge_le_0"],
                             "holdout_touched": False}))
    led.write_text("\n".join(lines) + "\n")
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
