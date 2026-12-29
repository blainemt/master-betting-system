#!/usr/bin/env python3
"""FS-PARLAY: lightweight correlation, RFQ fill and real-ticket summary."""
import json
import os
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/freebuff_runs/fs_parlay_work/fs_parlay_corr_rfq.json")
STAGE = os.path.join(ROOT, "research/freebuff_runs/fs_parlay_work/stage")
os.makedirs(STAGE, exist_ok=True)

# 1) correlation table from FBQ-015 pair stats
ps = pd.read_csv(os.path.join(ROOT, "research/freebuff_runs/fbq015_pair_stats.csv"))
p_all = ps[ps["regime"].astype(str) == "all"].copy()
rho = {}
for sp in sorted(p_all["sport"].unique()):
    rho[sp] = {}
    for combo in ["yes_yes", "no_no", "mixed"]:
        sub = p_all[(p_all["sport"] == sp) & (p_all["side_combo"] == combo)]
        if len(sub) == 0:
            rho[sp][combo] = 0.0
            continue
        w = sub["n_pairs"].astype(float).to_numpy()
        r = pd.to_numeric(sub["resid_corr"], errors="coerce").to_numpy()
        ok = np.isfinite(r) & (w > 0)
        rho[sp][combo] = round(float(np.average(r[ok], weights=w[ok])), 5) if ok.any() else 0.0
pair_rows = []
for _, row in p_all.iterrows():
    if row["pairtype"] in ("same_team_starter", "opponent_starter", "same_team_starter_fav",
                           "same_team_starter_dog"):
        pair_rows.append({
            "sport": str(row["sport"]), "pairtype": str(row["pairtype"]),
            "side_combo": str(row["side_combo"]), "n_pairs": int(row["n_pairs"]),
            "resid_corr": round(float(row["resid_corr"]), 5),
            "lo": round(float(row["resid_corr_lo"]), 5),
            "hi": round(float(row["resid_corr_hi"]), 5),
            "p": float(row["p_corr"]),
        })

# 2) RFQ fills
rfq = pq.read_table(os.path.join(ROOT, "research/agent37_fleet/jobs/afl7_inputs/rfq_fills.parquet")).to_pandas()
rfq_summary = {
    "n_fills": int(len(rfq)),
    "median_ratio": round(float(rfq.ratio.median()), 4),
    "mean_ratio": round(float(rfq.ratio.mean()), 4),
    "quantiles": {str(q): round(float(rfq.ratio.quantile(q)), 4) for q in [0.1, 0.25, 0.5, 0.75, 0.9]},
    "median_n_legs": float(rfq.n_legs.median()),
    "note": "rfq_execution_study.md and rfq_fills.csv (stated 123 fills, median 64%) were not present; "
            "this parquet has 431 fills, median ratio 0.605. Both 0.64 (prompt) and 0.605 (local) are reported."
}

# 3) real ticket descriptive summary
combos_path = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
n_lines = 0
mults, stakes, nlegs, pnl, won = [], [], [], [], []
fields = {}
with open(combos_path, "r", errors="ignore") as f:
    for line in f:
        n_lines += 1
        try:
            d = json.loads(line)
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        for k in d:
            fields[k] = fields.get(k, 0) + 1
        def num(x):
            try:
                v = float(x)
                return v if np.isfinite(v) else None
            except Exception:
                return None
        c = num(d.get("cost"))
        mp = num(d.get("max_payout"))
        if c and mp and c > 0:
            mults.append(mp / c)
        s = num(d.get("stake"))
        if s is not None:
            stakes.append(s)
        nl = num(d.get("n_legs"))
        if nl is not None:
            nlegs.append(nl)
        pn = num(d.get("pnl"))
        if pn is not None:
            pnl.append(pn)
        if "won" in d and d.get("won") is not None:
            won.append(1 if d.get("won") in (True, 1, "true", "True", "yes") else 0)
real_summary = {
    "n_lines": int(n_lines),
    "n_with_cost_max_payout": int(len(mults)),
    "multiple_median": None if not mults else round(float(np.median(mults)), 1),
    "multiple_p10_p90": None if not mults else [round(float(np.percentile(mults, 10)), 1),
                                                 round(float(np.percentile(mults, 90)), 1)],
    "n_stakes": int(len(stakes)),
    "stake_median": None if not stakes else round(float(np.median(stakes)), 2),
    "stake_mean": None if not stakes else round(float(np.mean(stakes)), 2),
    "n_legs_records": int(len(nlegs)),
    "n_legs_median": None if not nlegs else round(float(np.median(nlegs)), 1),
    "n_pnl_records": int(len(pnl)),
    "pnl_sum": None if not pnl else round(float(np.sum(pnl)), 2),
    "n_won_records": int(len(won)),
    "won_rate": None if not won else round(float(np.mean(won)), 4),
    "field_counts": dict(sorted(fields.items(), key=lambda x: -x[1])[:20]),
}

# 4) current-season panels
corr = pq.read_table(os.path.join(ROOT, "research/freebuff_runs/xres042_work/inputs/corr_legs.parquet")).to_pandas()
corr["sport_u"] = corr["sport"].str.upper()
corr["game_id"] = corr["game"].astype(str)
corr["date"] = corr["date"].astype(str)
corr["side"] = corr["side"].str.lower()
corr[["date", "sport_u", "game_id", "player_key", "market", "side", "line", "p", "ask", "hit"]].rename(
    columns={"sport_u": "sport"}).to_parquet(os.path.join(STAGE, "fs_parlay_corr_legs.parquet"), index=False)
corr_summary = {
    "rows": int(len(corr)), "dates": int(corr.date.nunique()),
    "date_min": str(corr.date.min()), "date_max": str(corr.date.max()),
    "sports": corr["sport"].value_counts().to_dict(),
    "ask_ge_p_frac": round(float((corr.ask >= corr.p - 1e-9).mean()), 4),
    "ask_eq_p_frac": round(float((np.abs(corr.ask - corr.p) < 1e-9).mean()), 4),
    "hit_rate": round(float(corr.hit.mean()), 4),
}

t = pq.read_table(os.path.join(ROOT, "research/freebuff_runs/xres042_work/inputs/panel_entries.parquet"),
                  columns=["ticker", "side", "gid", "slate_et", "sport", "series", "market_type",
                           "line", "model_p", "ask", "bid", "hit", "horizon_min"]).to_pandas()
h = t[t.horizon_min == 60].copy()
h["player_key"] = h.ticker.str.split("-").str[-2]
h["date"] = h.slate_et.astype(str)
h["p"] = h.model_p.astype(float)
h["ask"] = h.ask.astype(float)
h["hit"] = h.hit.astype(int)
h["side"] = h.side.astype(str).str.lower()
h["sport"] = h.sport.astype(str).str.upper()
h[["date", "sport", "gid", "player_key", "series", "market_type", "side", "line", "p", "ask", "bid", "hit"]].to_parquet(
    os.path.join(STAGE, "fs_parlay_panel_h60.parquet"), index=False)
panel_summary = {
    "horizon_min": 60, "rows": int(len(h)), "dates": int(h.date.nunique()),
    "date_min": str(h.date.min()), "date_max": str(h.date.max()),
    "sports": h["sport"].value_counts().to_dict(),
    "unique_ticker_side": int(h.groupby(["ticker", "side"]).ngroups),
    "ask_gt_bid_frac": round(float((h.ask > h.bid).mean()), 4),
    "hit_rate": round(float(h.hit.mean()), 4),
}

out = {"pair_rho_weighted": rho, "pair_rows_sample": pair_rows[:60],
       "rfq_fills": rfq_summary, "real_tickets": real_summary,
       "corr_legs": corr_summary, "panel_h60": panel_summary}
with open(OUT, "w") as f:
    json.dump(out, f, indent=1)
print(json.dumps({k: out[k] for k in ["pair_rho_weighted", "rfq_fills", "real_tickets",
                                      "corr_legs", "panel_h60"]}, indent=1))
