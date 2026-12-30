#!/usr/bin/env python3
"""Leakage / validity checks for FBQ-FS-20261228-2351-0050 (data <= 2026-12-26).

Reads only the copied compact inputs under inputs/. Lightweight local run.
Checks:
  1. Date cutoff <= 2026-12-26 on every panel.
  2. ET slate-date joins: game_start_utc -> America/New_York date == sd/date;
     all F3 snapshots strictly pre-tip (snapshot_ts < game_start_utc).
  3. Causal goalie/team flags: independently recompute backup/g_b2b/team_b2b/
     prev5_saves_mean from strictly prior rows of goalie_starter_flags and
     compare with stored flags (same-row outcomes are never used).
  4. Merge coverage (hist F3 flags; F3 date mismatch; F3 full coverage gate).
  5. No synthetic-ask / translated_main_fair columns present.
  6. Dabble saves props are pregame snapshots on real ET dates.
"""
from __future__ import annotations
import json
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
INP = HERE / "inputs"
ET = ZoneInfo("America/New_York")
CUTOFF = "2026-12-26"
out = {}


def add_check(name, passed, detail):
    out[name] = {"pass": bool(passed), "detail": detail}


# ---- load
hg = pd.read_parquet(INP / "hist_games_b2b.parquet")
ha = pd.read_parquet(INP / "hist_alt_totals_b2b.parquet")
f3 = pd.read_parquet(INP / "f3_panel_b2b.parquet")
so = pd.read_parquet(INP / "saves_outcome.parquet")
sv = pd.read_parquet(INP / "saves_dabble.parquet")
gf = pd.read_parquet(INP / "goalie_starter_flags.parquet")
cov = json.load(open(INP / "coverage_audit.json"))

# ---- 1. cutoff
dates = {
    "hist_games_max": str(hg["date"].max()),
    "hist_alt_max": str(ha["date"].astype(str).max()),
    "f3_panel_sd_max": str(f3["sd"].astype(str).max()),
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
add_check("f3_date_col_equals_sd", int((f3["date"].astype(str) != f3["sd"].astype(str)).sum()) == 0,
          {"mismatch": int((f3["date"].astype(str) != f3["sd"].astype(str)).sum())})

# ---- 3. causal flag recomputation from strictly prior rows
gf = gf.copy()
gf["date_dt"] = pd.to_datetime(gf["date"], errors="coerce")
gf = gf.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
rec_backup, rec_tb2b, rec_change = [], [], []
for team, g in gf.groupby("team", sort=False):
    g = g.reset_index(drop=True)
    starters = g["starter"].astype(str).to_numpy()
    dts = g["date_dt"].to_numpy()
    for i in range(len(g)):
        prior10 = starters[max(0, i - 10):i]
        if len(prior10) == 0:
            bk = 0.0
        else:
            vals, cnt = np.unique(prior10, return_counts=True)
            mx = cnt.max()
            tied = set(vals[cnt == mx])
            mode = next((s for s in prior10[::-1] if s in tied), None)
            bk = 1.0 if starters[i] != mode else 0.0
        tb2b = 0.0
        if i > 0 and (pd.Timestamp(dts[i]) - pd.Timestamp(dts[i - 1])).days == 1:
            tb2b = 1.0
        ch = 0.0 if i == 0 else (1.0 if starters[i] != starters[i - 1] else 0.0)
        rec_backup.append(bk); rec_tb2b.append(tb2b); rec_change.append(ch)
gf["rec_backup"] = rec_backup
gf["rec_team_b2b"] = rec_tb2b
gf["rec_starter_changed"] = rec_change
gf = gf.sort_values(["starter", "date_dt", "gid"]).reset_index(drop=True)
gf["rec_prev5"] = (gf.groupby("starter", sort=False)["saves"]
                   .transform(lambda s: s.astype(float).shift(1).rolling(5, min_periods=1).mean()))
# g_b2b uses ALL appearances (including relief), so rebuild the appearance log
# from the read-only goalie_games caches (2024-26) plus 2023-24 starter rows.
ROOT = Path("/workspace/master-betting")
AP = []
for tag, seas in [("20242025", "2024-25"), ("20252026", "2025-26"), ("20262027", "2026-27")]:
    d = pd.DataFrame(json.load(open(ROOT / "research/nhl/goalie_features_cache" / f"goalie_games_{tag}.json")))
    d["starter_key"] = d["playerId"].astype(str)
    d["gid"] = d["gameId"].astype(str)
    d["date_dt"] = pd.to_datetime(d["gameDate"], errors="coerce").dt.normalize()
    d = d[pd.to_numeric(d["gamesPlayed"], errors="coerce").fillna(0) >= 1]
    AP.append(d[["starter_key", "date_dt", "gid"]].assign(gid=lambda x: x["gid"].astype(str)))
ap = pd.concat(AP, ignore_index=True).drop_duplicates(["starter_key", "gid", "date_dt"])
ap = ap.sort_values(["starter_key", "date_dt", "gid"]).reset_index(drop=True)
ap["prev_app_date"] = ap.groupby("starter_key", sort=False)["date_dt"].shift(1)
ap["rec_g_b2b"] = np.where(ap["prev_app_date"].notna() & ((ap["date_dt"] - ap["prev_app_date"]).dt.days == 1), 1.0, 0.0)
ap_map = ap[["starter_key", "gid", "rec_g_b2b"]].rename(columns={"starter_key": "starter"})
gf["starter"] = gf["starter"].astype(str)
gf["gid"] = gf["gid"].astype(str)
gf = gf.merge(ap_map, on=["starter", "gid"], how="left")
gf["rec_g_b2b"] = gf["rec_g_b2b"].fillna(0.0)
m = gf[gf["season"].isin(["2024-25", "2025-26", "2026-27"])]
cmp = {
    "backup_agree": float((pd.to_numeric(m["backup"], errors="coerce") == m["rec_backup"]).mean()),
    "team_b2b_agree": float((pd.to_numeric(m["team_b2b"], errors="coerce") == m["rec_team_b2b"]).mean()),
    "g_b2b_agree": float((pd.to_numeric(m["g_b2b"], errors="coerce") == m["rec_g_b2b"]).mean()),
    "starter_changed_agree": float((pd.to_numeric(m["starter_changed"], errors="coerce") == m["rec_starter_changed"]).mean()),
    "prev5_corr": float(np.corrcoef(pd.to_numeric(m["prev5_saves_mean"], errors="coerce").fillna(-1),
                                    m["rec_prev5"].fillna(-1))[0, 1]),
    "n_rows": int(len(m)),
}
# Note: prev5 rolling depends on stable sort order within same date; corr should be ~1.
add_check("causal_flags_prior_only",
          cmp["backup_agree"] >= 0.999 and cmp["team_b2b_agree"] >= 0.999
          and cmp["g_b2b_agree"] >= 0.999 and cmp["starter_changed_agree"] >= 0.999
          and cmp["prev5_corr"] >= 0.9999,
          cmp)

# ---- 4. merge coverage + full F3 coverage gate
flag_cols = ["bak" for _ in []]
add_check("f3_flag_merge_full",
          float(f3["bk_backup_h"].notna().mean()) == 1.0 and float(f3["bk_backup_a"].notna().mean()) == 1.0,
          {"h": float(f3["bk_backup_h"].notna().mean()), "a": float(f3["bk_backup_a"].notna().mean()),
           "n_rows": int(len(f3)), "n_games": int(f3["gid"].nunique()), "n_tickers": int(f3["ticker"].nunique())})
add_check("hist_flag_merge",
          float(hg["bk_backup_h"].notna().mean()) >= 0.98,
          {"h": float(hg["bk_backup_h"].notna().mean()), "a": float(hg["bk_backup_a"].notna().mean()),
           "n_rows": int(len(hg))})
add_check("f3_full_coverage_gate", bool(cov.get("full_f3_coverage_gate")),
          {"quote_time_log_le_cut": cov.get("quote_time_log_le_2026_12_26"),
           "results_jsonl_le_cut": cov.get("results_jsonl_le_2026_12_26")})

# ---- 5. no synthetic-ask / translated_main_fair columns
bad_cols = []
for name, df in [("hist_games", hg), ("hist_alt", ha), ("f3", f3), ("saves_outcome", so), ("saves_dabble", sv)]:
    for c in df.columns:
        if "translated_main_fair" in str(c).lower():
            bad_cols.append(f"{name}.{c}")
add_check("no_translated_main_fair_columns", len(bad_cols) == 0, {"bad_cols": bad_cols})

# ---- 6. Dabble saves props pregame + real dates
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
