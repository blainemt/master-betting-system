#!/usr/bin/env python3
"""CoS-064 G3: run FBQ-400's reusable maker_fill_simulator on (a) the full ET-correct
quote archive panel (20 ET dates) and (b) fbq404_work/shadow_sim.parquet with its slate_date
recomputed in America/New_York from tip_ts (original file used UTC dates).
Writes a compact JSON only; no DB access.
"""
import importlib.util, json
from pathlib import Path
import numpy as np, pandas as pd, duckdb

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/xres037_work"
spec = importlib.util.spec_from_file_location("mfs", ROOT / "research/freebuff_runs/maker_fill_simulator.py")
mfs = importlib.util.module_from_spec(spec); spec.loader.exec_module(mfs)

def summarize(df, label, group_cols):
    rows = []
    for key, g in df.groupby(group_cols):
        key = key if isinstance(key, tuple) else (key,)
        r = {c: k for c, k in zip(group_cols, key)}
        r["label"] = label
        for lim, fc in [("L_bid", "fill_bid"), ("L_1c", "fill_1c")]:
            if len(g) < 200:
                continue
            cs = mfs.cell_stats(g, lim, fc, B=1000, seed=7)
            if cs is None:
                continue
            p = cs["point"]
            r[f"{fc}"] = {"n": p["n"], "n_games": p["n_games"], "n_dates": p["n_dates"],
                          "fill_rate": p["fill_rate"], "y_fill": p["y_fill"],
                          "y_unfilled": p["y_unfilled"], "adverse_vs_unfilled": p["adverse_vs_unfilled"],
                          "adverse_vs_unfilled_ci_gid": cs["ci_gid"].get("adverse_vs_unfilled"),
                          "adverse_vs_unfilled_ci_date": cs.get("ci_date", {}).get("adverse_vs_unfilled"),
                          "roi_fill_ceil": p["roi_fill_ceil"],
                          "roi_fill_ceil_ci_gid": cs["ci_gid"].get("roi_fill_ceil")}
        if len(g) >= 200:
            r["E_y_given_ask_crosses_bid_pretip_1"] = float(g.loc[g.ask_crosses_bid_pretip == 1, "hit"].mean()) if (g.ask_crosses_bid_pretip == 1).any() else None
            r["E_y_given_ask_crosses_bid_pretip_0"] = float(g.loc[g.ask_crosses_bid_pretip == 0, "hit"].mean()) if (g.ask_crosses_bid_pretip == 0).any() else None
            r["n_cross"] = int((g.ask_crosses_bid_pretip == 1).sum())
            r["n"] = int(len(g))
        rows.append(r)
    return rows

# (a) full ET-correct archive panel
st = pd.read_parquet(WORK / "panel_settled.parquet")
st = st[st["spread"] <= mfs.SPREAD_MAX].copy()
q = pd.DataFrame({
    "ticker": st["ticker"].astype(str), "side": st["side"], "series": st["series"], "sport": st["sport"],
    "gid": st["gid"].astype(str), "slate_date": st["slate_et"].astype(str),
    "ts": pd.to_datetime(st["ts"], utc=True), "minutes_to_tip": st["minutes_to_tip"].astype(float),
    "bid": st["bid"].astype(float), "ask": st["ask"].astype(float), "spread": st["spread"].astype(float),
    "model_p": st["model_p"].astype(float), "hit": st["hit"].astype(int),
    "future_min_ask": st["fut_min_ask"].astype(float), "n_future": st["n_future"].astype(int),
})
q = q[q["future_min_ask"].notna()]
entries = mfs.add_resting_orders(q, require_future=True)
entries["ask_crosses_bid_pretip"] = entries["ask_crosses_bid_pretip"].astype(int)
entries["ask_band"] = pd.cut(entries["ask"], [0, 0.35, 0.65, 0.80, 0.95, 1.0001], right=False,
                             labels=["<35", "35-65", "65-80", "80-95", ">=95"]).astype(str)
arch = {
    "n_entries": int(len(entries)),
    "n_dates": int(entries.slate_date.nunique()),
    "dates": [entries.slate_date.min(), entries.slate_date.max()],
    "fill_bid_rate": float(entries.fill_bid.mean()),
    "fill_1c_rate": float(entries.fill_1c.mean()),
    "fill_1c_raw_rate": float(entries.fill_1c_raw.mean()),
    "ask_crosses_rate": float(entries.ask_crosses_bid_pretip.mean()),
    "by_sport_horizon_askband": summarize(entries, "archive", ["sport", "horizon", "ask_band"]),
    "by_sport_horizon": summarize(entries, "archive", ["sport", "horizon"]),
}
# (b) shadow_sim.parquet with ET slate recomputed from tip_ts
s = pd.read_parquet(ROOT / "research/freebuff_runs/fbq404_work/shadow_sim.parquet")
tip = pd.to_datetime(s["tip_ts"], unit="s", utc=True)
s["slate_date_utc_original"] = s["slate_date"].astype(str)
s["slate_date"] = tip.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
mismatch = int((s["slate_date"] != s["slate_date_utc_original"]).sum())
s["hit"] = s["hit"].astype(int)
s["min_side_ask_pretip"] = s["min_side_ask_pretip"].astype(float)
s["future_min_ask"] = s["min_side_ask_pretip"]
s["gid"] = s["gid"].astype(str)
s["model_p"] = s["model_p"].astype(float)
s["spread"] = s["spread"].astype(float)
s["minutes_to_tip"] = s["minutes_to_tip"].astype(float)
tmp = WORK / "shadow_sim_et_recomputed.parquet"
s.to_parquet(tmp, index=False)
sh = mfs.standardize_shadow_cache(tmp)
sh["ask_band"] = pd.cut(sh["ask"], [0, 0.35, 0.65, 0.80, 0.95, 1.0001], right=False,
                        labels=["<35", "35-65", "65-80", "80-95", ">=95"]).astype(str)
shadow = {
    "n_rows": int(len(sh)),
    "slate_date_mismatch_utc_vs_et_rows": mismatch,
    "n_dates": int(sh.slate_date.nunique()),
    "dates": [sh.slate_date.min(), sh.slate_date.max()],
    "coverage_gate_15_dates": bool(sh.slate_date.nunique() >= 15),
    "fill_bid_rate": float(sh.fill_bid.mean()),
    "fill_1c_rate": float(sh.fill_1c.mean()),
    "ask_crosses_rate": float(sh.ask_crosses_bid_pretip.mean()),
    "by_sport_series": summarize(sh, "shadow", ["sport", "series"]),
}
tmp.unlink()  # remove intermediate copy to keep disk small
out = {"archive_full_ET_panel": arch, "shadow_sim_ET_recomputed": shadow}
(WORK / "g3_maker_sim_summary.json").write_text(json.dumps(out, indent=1, default=float))
print(json.dumps({"archive": {k: arch[k] for k in ["n_entries","n_dates","dates","fill_bid_rate","fill_1c_rate","ask_crosses_rate"]},
                  "shadow": {k: shadow[k] for k in ["n_rows","slate_date_mismatch_utc_vs_et_rows","n_dates","dates","coverage_gate_15_dates","fill_bid_rate","fill_1c_rate","ask_crosses_rate"]}}, indent=1, default=float))
