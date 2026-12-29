#!/usr/bin/env python3
"""AFL-3 lightweight staging: safe exported research files only. Excludes final holdout 2026-12-28..2027-02-25."""
import json, hashlib
import numpy as np, pandas as pd
R = "/workspace/master-betting"
OUT = R + "/research/agent37_fleet/jobs/afl3_inputs"
H0, H1 = "2026-12-28", "2027-02-25"
meta = {"holdout_window_excluded": [H0, H1], "sources": {}}

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def holdout_mask(dates):
    d = pd.Series(dates).astype(str).str[:10]
    return (d >= H0) & (d <= H1)

# 1) historical fs legs NBA/NFL (proxy prices) with hgb_s features
src = R + "/research/freebuff_runs/fs_parlay_legs.parquet"
fs = pd.read_parquet(src)
fs = fs[fs.sport.isin(["NBA", "NFL"])].copy()
fs["date"] = fs.date.astype(str).str[:10]
ho = holdout_mask(fs.date); meta["fs_legs_holdout_rows_dropped"] = int(ho.sum())
fs = fs[~ho]
fs.to_parquet(OUT + "/fs_legs_nba_nfl.parquet", index=False, compression="zstd")
meta["sources"]["fs_legs_nba_nfl"] = {"source": src, "sha256": sha(src), "rows": int(len(fs)),
    "by": {f"{a}|{b}|{c}": int(n) for (a, b, c), n in fs.groupby(["sport", "season", "price_source"]).size().items()},
    "dates": {s: [g.date.min(), g.date.max()] for s, g in fs.groupby("sport")}}

# 2) Dec-16 scored preds (p_lgbm_tail etc.) for NFL anomaly audit
src2 = R + "/research/agent37_fleet/jobs/afl1_inputs/fs_scored.parquet"
sc = pd.read_parquet(src2)
sc = sc[sc.sport == "NFL"].copy()
sc.to_parquet(OUT + "/fs_scored_nfl.parquet", index=False, compression="zstd")
meta["sources"]["fs_scored_nfl"] = {"source": src2, "rows": int(len(sc))}

# 3) forward NBA real Kalshi asks
src3 = R + "/research/freebuff_runs/fs_parlay_forward_legs.parquet"
fw = pd.read_parquet(src3)
fw = fw[fw.sport == "NBA"].copy(); fw["date"] = fw.date.astype(str).str[:10]
ho = holdout_mask(fw.date); meta["fs_forward_holdout_rows_dropped"] = int(ho.sum()); fw = fw[~ho]
fw.to_parquet(OUT + "/fs_forward_nba.parquet", index=False, compression="zstd")
meta["sources"]["fs_forward_nba"] = {"source": src3, "sha256": sha(src3), "rows": int(len(fw)), "dates": [fw.date.min(), fw.date.max()],
    "price_source": fw.price_source.value_counts().to_dict()}

# 4) legs_all real placed Kalshi legs
src4 = R + "/research/loss_autopsy/legs_all.jsonl"
la = pd.read_json(src4, lines=True)
la["sport"] = la.sport.str.upper().replace({"CBB": "NCAAB"})
la = la[la.sport.isin(["NBA", "NFL"])].copy()
la["slate_date"] = la.slate_date.astype(str).str[:10]
ho = holdout_mask(la.slate_date); meta["legs_all_holdout_rows_dropped"] = int(ho.sum()); la = la[~ho]
keep = ["tag", "combo", "date", "slate_date", "placed", "ticket_n_legs", "sport", "ticker", "side", "market", "player", "line", "ask",
        "model_p", "cal_p", "cal_use", "p_adj", "spread", "result", "event_id", "placed_in_game", "p_source", "reconstructed", "thr", "stat"]
la = la[[c for c in keep if c in la.columns]]
for c in ["line", "floor_rule"]:
    if c in la.columns: la[c] = la[c].astype(str)
la.to_parquet(OUT + "/legs_all_nba_nfl.parquet", index=False, compression="zstd")
meta["sources"]["legs_all_nba_nfl"] = {"source": src4, "sha256": sha(src4), "identical_to_runpod_payload_kalshi_graded_legs": True,
    "rows": int(len(la)), "by_sport": la.sport.value_counts().to_dict(),
    "dates": {s: [g.slate_date.min(), g.slate_date.max()] for s, g in la.groupby("sport")}}

# 5) real Kalshi combo legs (side_ask)
src5 = R + "/research/agent37_fleet/jobs/afl1_inputs/kalshi_combo_legs.parquet"
cl = pd.read_parquet(src5)
cl = cl[cl.sport.isin(["NBA", "NFL"])].copy()
tok = cl.market_ticker.astype(str).str.split("-").str[1].str[:7]
cl["slate_date"] = pd.to_datetime(tok, format="%y%b%d", errors="coerce").dt.strftime("%Y-%m-%d")
ho = holdout_mask(cl.slate_date.fillna("")); meta["combo_legs_holdout_rows_dropped"] = int(ho.sum()); cl = cl[~ho]
cl.to_parquet(OUT + "/kalshi_combo_legs_nba_nfl.parquet", index=False, compression="zstd")
meta["sources"]["kalshi_combo_legs_nba_nfl"] = {"source": "data/real_kalshi_combos.jsonl via afl1_inputs/kalshi_combo_legs.parquet", "rows": int(len(cl)),
    "by_sport": cl.sport.value_counts().to_dict(), "dates": {s: [g.slate_date.min(), g.slate_date.max()] for s, g in cl.groupby("sport")},
    "outcomes": cl.outcome.value_counts().to_dict()}

# 6) RFQ multiplier rows
src6 = R + "/research/agent37_fleet/jobs/afl1_inputs/kalshi_mult_rows.parquet"
m = pd.read_parquet(src6)
m.to_parquet(OUT + "/kalshi_mult_rows.parquet", index=False)
meta["sources"]["kalshi_mult_rows"] = {"source": src6, "rows": int(len(m))}

# 7) NFL 2026 Kalshi quote export (ungraded) for provenance only
src7 = R + "/research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
nf = pd.read_parquet(src7, columns=["source", "date", "y", "yes_ask", "market"])
k = nf[nf.source == "kalshi_2026"]
meta["sources"]["nfl_kalshi_2026_quotes_ns9"] = {"source": src7, "rows": int(len(k)), "graded_rows": int(k.y.notna().sum()),
    "by_date": {str(a): int(b) for a, b in k.groupby("date").size().items()}, "note": "quotes only, outcomes absent; rows dated >= 2026-12-28 are final holdout and unused"}
json.dump(meta, open(OUT + "/inputs_meta.json", "w"), indent=1, default=str)
print(json.dumps(meta, indent=1, default=str))
