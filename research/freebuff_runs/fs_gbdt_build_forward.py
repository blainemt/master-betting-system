"""Build Dec-2026 real Kalshi forward-check summary from multi-date quote_time_log
snapshots + research/forward_tracker/results.jsonl (graded tickers), plus the
graded NCAAB Kalshi legs file. Read-only inputs. Compact aggregated outputs only.
"""
import glob, json, os
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs")
QT_DIR = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log")
RES_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")

# results map ticker -> yes outcome
res = {}
for line in open(RES_PATH):
    try:
        o = json.loads(line)
    except Exception:
        continue
    t = o.get("ticker")
    r = str(o.get("result", "")).lower()
    if t and r in ("yes", "no"):
        res[t] = 1.0 if r == "yes" else 0.0
print("graded result tickers", len(res), flush=True)

files = sorted(glob.glob(os.path.join(QT_DIR, "*.parquet")))
need_cols = ["snapshot_id", "snapshot_ts_utc", "snapshot_ts_pt", "sport", "market_type",
             "ticker", "game_id", "game_date_pt", "minutes_to_tip", "pregame", "side",
             "bid", "ask", "ask_valid", "model_p", "line", "player", "main_line_rank"]
# accumulate latest pregame snapshot per (ticker, side)
latest = {}
n_files = 0
for f in files:
    snap_date = os.path.basename(f).replace("snap_", "").replace(".parquet", "")[:8]
    try:
        d = pd.read_parquet(f, columns=need_cols)
    except Exception:
        continue
    n_files += 1
    d = d[d["ticker"].isin(res)]
    if len(d) == 0:
        continue
    d = d[(d["pregame"] == True) & (d["ask_valid"] == True) & d["model_p"].notna()]
    d = d[(d["ask"] > 0.01) & (d["ask"] < 0.99)]
    if len(d) == 0:
        continue
    d = d.copy()
    d["y_yes"] = d["ticker"].map(res)
    d["y_side"] = np.where(d["side"].astype(str).str.lower() == "yes", d["y_yes"], 1.0 - d["y_yes"])
    d["ask"] = d["ask"].astype(float)
    d["model_p"] = d["model_p"].astype(float)
    # keep latest snapshot per ticker+side (latest snapshot_ts_utc)
    d["key"] = d["ticker"].astype(str) + "|" + d["side"].astype(str)
    d = d.sort_values("snapshot_ts_utc").drop_duplicates("key", keep="last")
    for row in d.itertuples(index=False):
        prev = latest.get(row.key)
        if prev is None or str(row.snapshot_ts_utc) > str(prev["snapshot_ts_utc"]):
            latest[row.key] = row._asdict()
    if n_files % 100 == 0:
        print("scanned files", n_files, "legs", len(latest), flush=True)

legs = pd.DataFrame(list(latest.values()))
print("scanned files total", n_files, "unique graded legs", legs.shape, flush=True)
if len(legs) == 0:
    raise SystemExit("no graded forward legs")

legs["date"] = legs["game_date_pt"].astype(str).str[:10]
legs["ask"] = pd.to_numeric(legs["ask"], errors="coerce")
legs["model_p"] = pd.to_numeric(legs["model_p"], errors="coerce")
legs["y_side"] = pd.to_numeric(legs["y_side"], errors="coerce")
legs["fee"] = np.ceil(7.0 * legs["ask"] * (1.0 - legs["ask"])) / 100.0
legs["cost"] = legs["ask"] + legs["fee"]
legs["roi"] = (legs["y_side"] - legs["cost"]) / legs["cost"] * 100.0
legs["brier"] = (legs["model_p"] - legs["y_side"]) ** 2
legs["edge_pp"] = (legs["y_side"] - legs["model_p"]) * 100.0

def band(price):
    if price < 0.50: return "<0.50"
    if price < 0.60: return "0.50-0.60"
    if price < 0.70: return "0.60-0.70"
    if price < 0.80: return "0.70-0.80"
    if price < 0.90: return "0.80-0.90"
    if price < 0.95: return "0.90-0.95"
    return "0.95-1.00"
legs["ask_band"] = legs["ask"].map(band)

def cluster_ci(g, v, B=400, seed=7):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"g": g, "v": v}).groupby("g")["v"].agg(["sum", "count"])
    if len(df) == 0:
        return (np.nan, np.nan)
    s = df["sum"].to_numpy(); n = df["count"].to_numpy()
    idx = rng.integers(0, len(df), size=(B, len(df)))
    m = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    return (float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)))

rows = []
def add_group(grp, dims):
    if len(grp) < 10:
        return
    g = grp["game_id"].astype(str)
    lo_e, hi_e = cluster_ci(g, grp["edge_pp"].to_numpy())
    lo_r, hi_r = cluster_ci(g, grp["roi"].to_numpy())
    rows.append({**dims, "n": int(len(grp)), "games": int(g.nunique()),
                 "dates": int(grp["date"].nunique()),
                 "hit_rate": float(grp["y_side"].mean()),
                 "mean_model_p": float(grp["model_p"].mean()),
                 "mean_ask": float(grp["ask"].mean()),
                 "edge_vs_model_pp": float(grp["edge_pp"].mean()),
                 "edge_ci_lo": lo_e, "edge_ci_hi": hi_e,
                 "brier": float(grp["brier"].mean()),
                 "roi_pct": float(grp["roi"].mean()),
                 "roi_ci_lo": lo_r, "roi_ci_hi": hi_r})

# overall / sport / market / ask bands / dates
add_group(legs, {"scope": "pooled", "sport": "all", "market": "all", "ask_band": "all", "date": "all"})
for key, grp in legs.groupby("sport"):
    add_group(grp, {"scope": "sport", "sport": key, "market": "all", "ask_band": "all", "date": "all"})
for key, grp in legs.groupby(["sport", "market_type"]):
    add_group(grp, {"scope": "sport_market", "sport": key[0], "market": key[1], "ask_band": "all", "date": "all"})
    for b, grp2 in grp.groupby("ask_band"):
        add_group(grp2, {"scope": "sport_market_band", "sport": key[0], "market": key[1],
                         "ask_band": b, "date": "all"})
for key, grp in legs.groupby(["sport", "market_type", "ask_band"]):
    add_group(grp, {"scope": "all_sport_band", "sport": key[0], "market": key[1],
                    "ask_band": key[2], "date": "all"})
for key, grp in legs.groupby("date"):
    add_group(grp, {"scope": "date", "sport": "all", "market": "all", "ask_band": "all", "date": key})
# positive-edge selection (model_p > ask + 0.02) by sport/market/ask_band
legs_sel = legs[legs["model_p"] - legs["ask"] >= 0.02].copy()
for key, grp in legs_sel.groupby(["sport", "market_type", "ask_band"]):
    add_group(grp, {"scope": "selected_edge2_band", "sport": key[0], "market": key[1],
                    "ask_band": key[2], "date": "all"})
for key, grp in legs_sel.groupby("sport"):
    add_group(grp, {"scope": "selected_edge2_sport", "sport": key, "market": "all",
                    "ask_band": "all", "date": "all"})

fwd = pd.DataFrame(rows)
# store in summary json / csv compact (not raw legs)
fwd.to_csv(os.path.join(OUT, "fs_gbdt_forward_quotes.csv"), index=False)

# NCAAB oos_legs graded Kalshi legs (actual asks; Nov-Dec 2026)
legs2 = pd.read_parquet(os.path.join(ROOT, "research", "ncaab", "calibration", "oos_legs.parquet"))
legs2 = legs2[legs2["a_ok"].astype(bool)].copy()
legs2["a"] = pd.to_numeric(legs2["a"], errors="coerce")
legs2["p"] = pd.to_numeric(legs2["p"], errors="coerce")
legs2["y"] = pd.to_numeric(legs2["y"], errors="coerce")
legs2["fee"] = np.ceil(7.0 * legs2["a"] * (1.0 - legs2["a"])) / 100.0
legs2["cost"] = legs2["a"] + legs2["fee"]
legs2["roi"] = (legs2["y"] - legs2["cost"]) / legs2["cost"] * 100.0
legs2["brier"] = (legs2["p"] - legs2["y"]) ** 2
legs2["edge_pp"] = (legs2["y"] - legs2["p"]) * 100.0
legs2["ask_band"] = legs2["a"].map(band)
rows2 = []
def add_group2(grp, dims):
    if len(grp) < 10:
        return
    g = grp["game_id"].astype(str)
    lo_e, hi_e = cluster_ci(g, grp["edge_pp"].to_numpy())
    lo_r, hi_r = cluster_ci(g, grp["roi"].to_numpy())
    rows2.append({**dims, "n": int(len(grp)), "games": int(g.nunique()),
                  "dates": int(grp["date"].astype(str).str[:10].nunique()),
                  "hit_rate": float(grp["y"].mean()), "mean_p": float(grp["p"].mean()),
                  "mean_ask": float(grp["a"].mean()),
                  "edge_pp": float(grp["edge_pp"].mean()),
                  "edge_ci_lo": lo_e, "edge_ci_hi": hi_e,
                  "brier": float(grp["brier"].mean()),
                  "roi_pct": float(grp["roi"].mean()),
                  "roi_ci_lo": lo_r, "roi_ci_hi": hi_r})
for split, grp in legs2.groupby("split"):
    add_group2(grp, {"scope": "split", "split": split, "family": "all", "ask_band": "all"})
    for fam, g2 in grp.groupby("family"):
        add_group2(g2, {"scope": "split_family", "split": split, "family": fam, "ask_band": "all"})
        for b, g3 in g2.groupby("ask_band"):
            add_group2(g3, {"scope": "split_family_band", "split": split, "family": fam, "ask_band": b})
add_group2(legs2, {"scope": "all", "split": "ALL", "family": "all", "ask_band": "all"})
fwd2 = pd.DataFrame(rows2)
fwd2.to_csv(os.path.join(OUT, "fs_gbdt_forward_ncaab_legs.csv"), index=False)

summary = {
    "quote_rows": int(len(legs)),
    "quote_dates": sorted(legs["date"].dropna().unique().tolist()),
    "quote_n_dates": int(legs["date"].nunique()),
    "quote_sports": legs["sport"].value_counts().to_dict(),
    "quote_markets": legs["market_type"].value_counts().to_dict(),
    "source_files_scanned": int(n_files),
    "ncaab_oos_legs_rows": int(len(legs2)),
    "ncaab_oos_splits": legs2["split"].value_counts().to_dict(),
    "note": "Forward check uses existing live model_p from quote_time_log (not a GBDT prediction; Dec-2026 player-game features are not in the historical derived files). NCAAB oos_legs uses frozen model p for 2026-27 Kalshi legs.",
}
json.dump(summary, open(os.path.join(OUT, "fs_gbdt_forward_summary.json"), "w"), indent=2)
print(json.dumps(summary, indent=2)[:1500])
print("quote forward rows:", len(fwd), "ncaab forward rows:", len(fwd2))
print(fwd[fwd.scope.isin(["pooled", "sport"])].to_string())
