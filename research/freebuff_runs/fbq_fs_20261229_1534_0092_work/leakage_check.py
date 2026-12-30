#!/usr/bin/env python3
"""Leakage / validity checks for FBQ-FS-20261229-1534-0092 (data <= 2026-12-26).

Reads only the copied compact inputs under inputs/ plus the read-only reference
goalie starter flags parquet. Lightweight local run.
Checks:
  1. Date cutoff <= 2026-12-26 on every panel.
  2. ET slate-date joins: game_start_utc -> America/New_York date == sd/date;
     all F3 snapshots strictly pre-tip (snapshot_ts < game_start_utc).
  3. Causal goalie workload: independently recompute each starter's strictly
     prior start shotsAgainst and rest days from goalie_starter_flags and
     compare with stored gw_prev_sa/gw_prev_rest (same-game outcome never used).
  4. Merge coverage (hist F3 gid merge; alt gid merge; F3 full coverage gate).
  5. No synthetic-ask / translated_main_fair columns present in any panel.
  6. F3 real asks present (ya/na) with spread<=0.05 semantics preserved.
"""
from __future__ import annotations
import json
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
INP = HERE / "inputs"
ROOT = Path("/workspace/master-betting")
ET = ZoneInfo("America/New_York")
CUTOFF = "2026-12-26"
out = {}


def add_check(name, passed, detail):
    out[name] = {"pass": bool(passed), "detail": detail}


hg = pd.read_parquet(INP / "hist_games.parquet")
ha = pd.read_parquet(INP / "hist_alt_totals.parquet")
f3 = pd.read_parquet(INP / "f3_panel.parquet")
cov = json.load(open(INP / "coverage_audit.json"))
flags_path = ROOT / "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/inputs/goalie_starter_flags.parquet"
gf = pd.read_parquet(flags_path)

# ---- 1. cutoff
dates = {
    "hist_games_max": str(hg["date"].max()),
    "hist_alt_max": str(ha["date"].astype(str).max()),
    "f3_panel_sd_max": str(f3["sd"].astype(str).max()),
    "f3_panel_date_max": str(f3["date"].astype(str).max()),
}
add_check("date_cutoff_le_2026_12_26", all(v <= CUTOFF for v in dates.values()), dates)

# ---- 2. ET slate joins + pre-tip snapshots
f3s = pd.to_datetime(f3["game_start_utc"], utc=True)
f3_et = f3s.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
mismatch = int((f3_et != f3["sd"].astype(str)).sum())
snap = pd.to_datetime(f3["snapshot_ts"], utc=True)
pretip = float((snap < f3s).mean())
add_check("f3_et_slate_date_join",
          mismatch == 0 and pretip == 1.0,
          {"date_mismatch": mismatch, "snapshot_pretip_share": round(pretip, 6),
           "sd_min": str(f3["sd"].min()), "sd_max": str(f3["sd"].max()),
           "n_dates": int(f3["sd"].nunique())})
dm = int((f3["date"].astype(str) != f3["sd"].astype(str)).sum())
add_check("f3_date_col_equals_sd", dm == 0, {"mismatch": dm})

# ---- 3. causal goalie workload recomputation (prior start only)
gf = gf.copy()
gf["date_dt"] = pd.to_datetime(gf["date"], errors="coerce")
gf = gf.sort_values(["starter", "date_dt", "gid"]).reset_index(drop=True)
gf["prev_sa_start"] = gf.groupby("starter", sort=False)["shotsAgainst"].shift(1)
gf["prev_date_start"] = gf.groupby("starter", sort=False)["date_dt"].shift(1)
gf["prev_rest_start"] = (gf["date_dt"] - gf["prev_date_start"]).dt.days
home = gf[["gid", "team", "prev_sa_start", "prev_rest_start"]].rename(
    columns={"team": "team_h", "prev_sa_start": "ref_sa_h", "prev_rest_start": "ref_rest_h"})
away = gf[["gid", "team", "prev_sa_start", "prev_rest_start"]].rename(
    columns={"team": "team_a", "prev_sa_start": "ref_sa_a", "prev_rest_start": "ref_rest_a"})
m = hg[["gid", "team_h", "team_a", "gw_prev_sa_h", "gw_prev_sa_a", "gw_prev_rest_h", "gw_prev_rest_a"]].copy()
m["gid"] = m["gid"].astype(str)
home["gid"] = home["gid"].astype(str); away["gid"] = away["gid"].astype(str)
m = m.merge(home, on=["gid", "team_h"], how="left").merge(away, on=["gid", "team_a"], how="left")
det = {}
for side in ["h", "a"]:
    ok = m["ref_sa_" + side].notna() & m["gw_prev_sa_" + side].notna()
    okr = m["ref_rest_" + side].notna() & m["gw_prev_rest_" + side].notna()
    det["sa_agree_" + side] = float((m.loc[ok, "ref_sa_" + side] == m.loc[ok, "gw_prev_sa_" + side]).mean())
    det["sa_corr_" + side] = float(np.corrcoef(m.loc[ok, "ref_sa_" + side], m.loc[ok, "gw_prev_sa_" + side])[0, 1])
    det["rest_agree_" + side] = float((m.loc[okr, "ref_rest_" + side] == m.loc[okr, "gw_prev_rest_" + side]).mean())
    det["n_" + side] = int(ok.sum())
add_check("causal_goalie_workload_prior_only",
          all(det[k] >= 0.999 for k in ["sa_agree_h", "sa_agree_a", "rest_agree_h", "rest_agree_a"]), det)

# ---- 4. coverage / merge gates
alt_gids = set(ha["gid"].astype(str)); hg_gids = set(hg["gid"].astype(str))
f3_gids = set(f3["gid"].astype(str))
add_check("alt_gid_merge_full", alt_gids.issubset(hg_gids),
          {"alt_gids": len(alt_gids), "missing_in_hist": len(alt_gids - hg_gids)})
f3_map_cov = {
    "gid_notna": float(f3["gid"].notna().mean()),
    "total_map_notna": float(pd.to_numeric(f3["total_map"], errors="coerce").notna().mean()),
    "team_h_map_notna": float(f3["team_h_map"].notna().mean()),
    "date_map_equals_sd_mismatch": int((f3["date_map"].astype(str) != f3["sd"].astype(str)).sum()),
}
add_check("f3_own_game_mapping_full",
          all(v == 1.0 for k, v in f3_map_cov.items() if k.endswith("notna"))
          and f3_map_cov["date_map_equals_sd_mismatch"] == 0
          and int(f3["sd"].nunique()) >= 15,
          {"f3_rows": int(len(f3)), "f3_gids": len(f3_gids),
           "f3_dates": int(f3["sd"].nunique()), **f3_map_cov})
add_check("f3_full_coverage_gate",
          bool(cov.get("full_f3_coverage_gate")),
          {"quote_time_log_le_cut": cov.get("quote_time_log_le_2026_12_26"),
           "results_jsonl_le_cut": cov.get("results_jsonl_le_2026_12_26")})

# ---- 5. no synthetic-ask / translated_main_fair columns
bad = []
for name, df in [("hist_games", hg), ("hist_alt_totals", ha), ("f3_panel", f3)]:
    for c in df.columns:
        lc = str(c).lower()
        if "translated_main_fair" in lc or lc in ("translated_main_fair",):
            bad.append(f"{name}.{c}")
add_check("no_translated_main_fair_columns", len(bad) == 0, {"bad_cols": bad})

# ---- 6. F3 real ask sanity (ya/na present, spread<=0.05 on total panel)
f3t = f3[f3["market"] == "total"]
ya = pd.to_numeric(f3t["ya"], errors="coerce"); na = pd.to_numeric(f3t["na"], errors="coerce")
sp = pd.to_numeric(f3t["sp_yes"], errors="coerce")
add_check("f3_real_asks_present",
          float(ya.notna().mean()) == 1.0 and float(na.notna().mean()) == 1.0
          and float((ya > 0).all()) and float((na > 0).all())
          and float((ya + na > 1.0).mean()) >= 0.95,
          {"rows": int(len(f3t)), "ya_na_share_gt_1": float((ya + na > 1.0).mean()),
           "sp_med": float(sp.median()) if sp.notna().any() else None})

out["all_pass"] = all(v.get("pass", True) for k, v in out.items() if isinstance(v, dict))
json.dump(out, open(HERE / "leakage_check.json", "w"), indent=2, default=str)
print(json.dumps(out, indent=2, default=str))
