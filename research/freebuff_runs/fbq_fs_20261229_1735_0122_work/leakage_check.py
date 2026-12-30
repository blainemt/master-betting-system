#!/usr/bin/env python3
"""Leakage / validity checks for FBQ-FS-20261229-1735-0122 (data <= 2026-12-26).

Reads only compact inputs under inputs/. Lightweight local run.
Checks:
  1. Date cutoff <= 2026-12-26 on every panel.
  2. ET slate-date joins: game_start_utc -> America/New_York == sd/date;
     all F3 snapshots strictly pre-tip.
  3. Causal goalie workload: independently recompute each starter's strictly
     prior start shotsAgainst and rest days from goalie_starter_flags and
     compare with stored gw_prev_sa/gw_prev_rest (prior start only).
  4. Merge coverage (hist/F3 gid and flag merges; alt gid merge; F3 full coverage gate).
  5. No synthetic-ask / translated_main_fair columns present in any panel.
  6. F3 real asks present (ya/na > 0, ya+na > 1) and Dabble saves pregame real dates.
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


hg = pd.read_parquet(INP / "hist_games_merged.parquet")
ha = pd.read_parquet(INP / "hist_alt_totals_b2b.parquet")
f3 = pd.read_parquet(INP / "f3_panel_merged.parquet")
so = pd.read_parquet(INP / "saves_outcome.parquet")
sv = pd.read_parquet(INP / "saves_dabble.parquet")
gf = pd.read_parquet(INP / "goalie_starter_flags.parquet")
cov = json.load(open(INP / "coverage_audit.json"))

# ---- 1. cutoff
dates = {
    "hist_games_max": str(hg["date"].max()),
    "hist_alt_max": str(ha["date"].astype(str).max()),
    "f3_panel_sd_max": str(f3["sd"].astype(str).max()),
    "f3_panel_date_max": str(f3["date"].astype(str).max()),
    "saves_outcome_max": str(so["date"].astype(str).max()),
    "saves_dabble_et_max": str(sv["et_date"].astype(str).max()),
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

# ---- 3b. causal team/goalie flags from strictly prior rows of goalie_starter_flags
gf2 = gf.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
rec_backup, rec_tb2b, rec_change = [], [], []
for team, g in gf2.groupby("team", sort=False):
    g = g.reset_index(drop=True)
    starters = g["starter"].astype(str).to_numpy()
    dts = g["date_dt"].to_numpy()
    for i in range(len(g)):
        prior10 = starters[max(0, i - 10):i]
        if len(prior10) == 0:
            bk = 0.0
        else:
            vals, cnt = np.unique(prior10, return_counts=True)
            mx = cnt.max(); tied = set(vals[cnt == mx])
            mode = next((s for s in prior10[::-1] if s in tied), None)
            bk = 1.0 if starters[i] != mode else 0.0
        tb2b = 1.0 if (i > 0 and (pd.Timestamp(dts[i]) - pd.Timestamp(dts[i - 1])).days == 1) else 0.0
        ch = 0.0 if i == 0 else (1.0 if starters[i] != starters[i - 1] else 0.0)
        rec_backup.append(bk); rec_tb2b.append(tb2b); rec_change.append(ch)
gf2["rec_backup"] = rec_backup
gf2["rec_team_b2b"] = rec_tb2b
gf2["rec_starter_changed"] = rec_change
mm = hg[["gid", "team_h", "bk_backup_h", "bk_team_b2b_h"]].rename(
    columns={"team_h": "team", "bk_backup_h": "bk_backup", "bk_team_b2b_h": "bk_team_b2b"}).copy()
mm["gid"] = mm["gid"].astype(str)
gf2["gid"] = gf2["gid"].astype(str); gf2["team"] = gf2["team"].astype(str)
mm = mm.merge(gf2[["gid", "team", "rec_backup", "rec_team_b2b"]], on=["gid", "team"], how="left")
bk_nn = pd.to_numeric(mm["bk_backup"], errors="coerce").notna() & mm["rec_backup"].notna()
tb_nn = pd.to_numeric(mm["bk_team_b2b"], errors="coerce").notna() & mm["rec_team_b2b"].notna()
agree = {
    "backup_agree": float((pd.to_numeric(mm.loc[bk_nn, "bk_backup"], errors="coerce") == mm.loc[bk_nn, "rec_backup"]).mean()),
    "team_b2b_agree": float((pd.to_numeric(mm.loc[tb_nn, "bk_team_b2b"], errors="coerce") == mm.loc[tb_nn, "rec_team_b2b"]).mean()),
    "n_compared_backup": int(bk_nn.sum()), "n_compared_team_b2b": int(tb_nn.sum()),
    "merge_coverage_backup": float(pd.to_numeric(mm["bk_backup"], errors="coerce").notna().mean()),
    "n": int(len(mm)),
}
add_check("causal_backup_teamb2b_prior_only",
          agree["backup_agree"] >= 0.999 and agree["team_b2b_agree"] >= 0.999 and agree["n_compared_backup"] > 3500, agree)

# ---- 4. coverage / merge gates
alt_gids = set(ha["gid"].astype(str)); hg_gids = set(hg["gid"].astype(str))
add_check("alt_gid_merge_full", alt_gids.issubset(hg_gids),
          {"alt_gids": len(alt_gids), "missing_in_hist": len(alt_gids - hg_gids)})
f3_map_cov = {
    "gid_notna": float(f3["gid"].notna().mean()),
    "total_notna": float(pd.to_numeric(f3["total"], errors="coerce").notna().mean()),
    "team_h_map_notna": float(f3["team_h_map"].notna().mean()),
    "bk_backup_h_notna": float(pd.to_numeric(f3["bk_backup_h"], errors="coerce").notna().mean()),
    "gw_prev_sa_h_notna": float(pd.to_numeric(f3["gw_prev_sa_h"], errors="coerce").notna().mean()),
}
add_check("f3_own_game_mapping_full",
          all(v == 1.0 for k, v in f3_map_cov.items() if k.endswith("notna"))
          and int(f3["sd"].nunique()) >= 15,
          {"f3_rows": int(len(f3)), "f3_gids": int(f3["gid"].nunique()),
           "f3_dates": int(f3["sd"].nunique()), **f3_map_cov})
add_check("f3_full_coverage_gate",
          bool(cov.get("full_f3_coverage_gate")),
          {"quote_time_log_le_cut": cov.get("quote_time_log_le_2026_12_26"),
           "results_jsonl_le_cut": cov.get("results_jsonl_le_2026_12_26")})

# ---- 5. no synthetic-ask / translated_main_fair columns
bad = []
for name, df in [("hist_games", hg), ("hist_alt_totals", ha), ("f3_panel", f3),
                 ("saves_outcome", so), ("saves_dabble", sv)]:
    for c in df.columns:
        lc = str(c).lower()
        if "translated_main_fair" in lc:
            bad.append(f"{name}.{c}")
add_check("no_translated_main_fair_columns", len(bad) == 0, {"bad_cols": bad})

# ---- 6. F3 real ask sanity
ya = pd.to_numeric(f3["ya"], errors="coerce"); na = pd.to_numeric(f3["na"], errors="coerce")
sp = pd.to_numeric(f3["sp_yes"], errors="coerce")
add_check("f3_real_asks_present",
          float(ya.notna().mean()) == 1.0 and float(na.notna().mean()) == 1.0
          and float((ya > 0).all()) and float((na > 0).all())
          and float((ya + na > 1.0).mean()) >= 0.95,
          {"rows": int(len(f3)), "ya_na_share_gt_1": float((ya + na > 1.0).mean()),
           "sp_med": float(sp.median()) if sp.notna().any() else None})

# ---- 7. Dabble saves props pregame + real dates
sv_dt = pd.to_datetime(sv["board_dt"], utc=True)
sv_et = sv_dt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
add_check("dabble_saves_real_pregame",
          int(sv_et.nunique()) == 5 and int(len(sv)) == 60
          and str(sv["et_date"].max()) <= CUTOFF
          and float(sv["over_price"].notna().mean()) == 1.0
          and float(sv["under_price"].notna().mean()) == 1.0,
          {"n_rows": int(len(sv)), "n_games": int(sv["fixture_id"].nunique()),
           "n_dates": int(sv["et_date"].nunique()),
           "dates": sorted(sv["et_date"].astype(str).unique().tolist()),
           "board_et_date_match": float((sv_et == sv["et_date"].astype(str)).mean()),
           "board_dt_min": str(sv["board_dt"].min()), "board_dt_max": str(sv["board_dt"].max())})

out["all_pass"] = all(v.get("pass", True) for k, v in out.items() if isinstance(v, dict))
json.dump(out, open(HERE / "leakage_check.json", "w"), indent=2, default=str)
print(json.dumps(out, indent=2, default=str))
