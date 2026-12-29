"""Collect compact cloud outputs into fs_gbdt_results/ and compute global BH."""
import glob, json, os, shutil
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research" / "freebuff_runs"
RES = FR / "fs_gbdt_results"
RES.mkdir(exist_ok=True)

sources = {
    "nba": sorted(glob.glob(str(FR / "fs_gbdt_out_cloud2" / "000" / "output" / "*"))),
    "nfl": sorted(glob.glob(str(FR / "fs_gbdt_out_cloud2" / "001" / "output" / "*"))),
    "nhl": sorted(glob.glob(str(FR / "fs_gbdt_out_nhl2" / "*" / "output" / "*"))),
    "ncaab": sorted(glob.glob(str(FR / "fs_gbdt_out_ncaab3" / "*" / "output" / "*"))),
}
for sport, files in sources.items():
    for f in files:
        shutil.copy2(f, RES / os.path.basename(f))

def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = ~np.isnan(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]; order = np.argsort(pv); ranked = pv[order]; m = len(ranked)
    qv = ranked * m / np.arange(1, m + 1)
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    out = np.empty(m); out[order] = np.clip(qv, 0, 1)
    q[ok] = out
    return q

sports = ["nba", "nhl", "nfl", "ncaab"]
allm, allc, allcal, allss, allsb, allalt = [], [], [], [], [], []
for s in sports:
    for name, bucket in [("metrics", allm), ("comparisons", allc), ("calibration", allcal),
                         ("selection_season", allss), ("selection_bands", allsb),
                         ("alt_calibration", allalt)]:
        p = RES / f"fs_gbdt_{s}_{name}.csv"
        if p.exists() and p.stat().st_size > 1:
            df = pd.read_csv(p)
            if len(df):
                df["sport"] = s
                bucket.append(df)
allm = pd.concat(allm, ignore_index=True)
allc = pd.concat(allc, ignore_index=True)
allcal = pd.concat(allcal, ignore_index=True)
allss = pd.concat(allss, ignore_index=True)
allsb = pd.concat(allsb, ignore_index=True)
allalt = pd.concat(allalt, ignore_index=True)
allc["q_value_global"] = bh(allc["p_value"].to_numpy(float))
allss["q_roi_global"] = bh(allss["p_roi"].to_numpy(float))
allsb["q_roi_global"] = bh(allsb["p_roi"].to_numpy(float))
allm.to_csv(RES / "fs_gbdt_all_metrics.csv", index=False)
allc.to_csv(RES / "fs_gbdt_all_comparisons.csv", index=False)
allcal.to_csv(RES / "fs_gbdt_all_calibration.csv", index=False)
allss.to_csv(RES / "fs_gbdt_all_selection_season.csv", index=False)
allsb.to_csv(RES / "fs_gbdt_all_selection_bands.csv", index=False)
allalt.to_csv(RES / "fs_gbdt_all_alt_calibration.csv", index=False)

# copy forward files into results too
for fn in ["fs_gbdt_forward_quotes.csv", "fs_gbdt_forward_ncaab_legs.csv", "fs_gbdt_forward_summary.json"]:
    if (FR / fn).exists():
        shutil.copy2(FR / fn, RES / fn)

summary = {
    "n_metrics": int(len(allm)), "n_comparisons": int(len(allc)),
    "n_selection_season": int(len(allss)), "n_selection_bands": int(len(allsb)),
    "positive_market_wins_q_global_005": int(((allc["vs"] == "market") & (allc["delta_brier"] < 0) & (allc["q_value_global"] < 0.05)).sum()),
    "positive_roi_band_q_global_005": int(((allsb["roi_pct"] > 0) & (allsb["q_roi_global"] < 0.05)).sum()),
    "positive_roi_season_q_global_005": int(((allss["roi_pct"] > 0) & (allss["q_roi_global"] < 0.05)).sum()),
}
json.dump(summary, open(RES / "fs_gbdt_collect_summary.json", "w"), indent=2)
print(json.dumps(summary, indent=2))
print("results files:", sorted(p.name for p in RES.iterdir()))
