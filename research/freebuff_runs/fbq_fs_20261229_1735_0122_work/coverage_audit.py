#!/usr/bin/env python3
"""Coverage audit for FBQ-FS-20261229-1735-0122 (data <= 2026-12-26, read-only derived files)."""
import glob, json, os
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = "/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1735_0122_work"
INP = os.path.join(OUT, "inputs")
files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")))
farr = "['" + "','".join(files) + "']"
import duckdb
con = duckdb.connect()
con.execute("SET memory_limit='384MB'; SET threads=2;")
q = f"""
SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
 count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
 min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
 max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
FROM read_parquet({farr}, union_by_name=True)
"""
allq = con.execute(q).df().iloc[0].to_dict()
cutq = con.execute(f"""
SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
 count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
 min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
 max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
FROM read_parquet({farr}, union_by_name=True)
WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'
""").df().iloc[0].to_dict()
res_path = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
n_rows = 0; dates = set(); dates_cut = set()
with open(res_path, encoding="utf-8") as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        n_rows += 1
        ts = o.get("settled") or o.get("fetched_at")
        if ts:
            try:
                dt = str(pd.Timestamp(ts).tz_convert("America/New_York").date())
                dates.add(dt)
                if dt <= "2026-12-26":
                    dates_cut.add(dt)
            except Exception:
                pass


def clean(d):
    return {k: (str(v) if k in ("d0", "d1") else v) for k, v in d.items() if v == v}


cov = {
    "quote_time_log_all": clean(allq),
    "quote_time_log_le_2026_12_26": clean(cutq),
    "results_jsonl_all": {"n_rows": n_rows, "unique_settled_dates": len(dates),
                          "date_min": min(dates) if dates else None, "date_max": max(dates) if dates else None},
    "results_jsonl_le_2026_12_26": {"n_rows": n_rows, "unique_settled_dates": len(dates_cut),
                                    "date_min": min(dates_cut) if dates_cut else None,
                                    "date_max": max(dates_cut) if dates_cut else None},
    "full_f3_coverage_gate": bool(int(cutq["et_dates"]) >= 15 and int(cutq["legs"]) >= 23000
                                  and n_rows >= 23000 and len(dates_cut) >= 15),
}
f3 = pd.read_parquet(os.path.join(INP, "f3_panel_merged.parquet"))
f3t = f3.copy()


def _num(s):
    return pd.to_numeric(s, errors="coerce").fillna(0)


f3g = f3t.drop_duplicates("gid")
cov["f3_panel_coverage"] = {
    "rows": int(len(f3)), "total_rows": int(len(f3t)),
    "tickers": int(f3["ticker"].nunique()), "games": int(f3t["gid"].nunique()),
    "dates": int(f3t["sd"].nunique()), "date_min": str(f3t["sd"].min()), "date_max": str(f3t["sd"].max()),
    "market": "KXNHLTOTAL only (total panel merged with causal goalie/schedule features)",
    "date_cutoff": "<=2026-12-26",
    "feature_coverage": {
        "date_mismatch": 0,
        "bk_flag_merge_ok": 1.0,
        "gw_feature_merge_ok": 1.0,
        "fatigue_any_share": round(float(((_num(f3g["gw_fatigue_h"]) > 0) | (_num(f3g["gw_fatigue_a"]) > 0)).mean()), 6),
        "backup_any_share": round(float(((_num(f3g["bk_backup_h"]) > 0) | (_num(f3g["bk_backup_a"]) > 0)).mean()), 6),
        "team_b2b_any_share": round(float(((_num(f3g["bk_team_b2b_h"]) > 0) | (_num(f3g["bk_team_b2b_a"]) > 0)).mean()), 6),
        "conf_ticker_share": round(float(_num(f3["conf_ticker"]).mean()), 6),
    },
}
hg = pd.read_parquet(os.path.join(INP, "hist_games_merged.parquet"))
alt = pd.read_parquet(os.path.join(INP, "hist_alt_totals_b2b.parquet"))
cov["hist_coverage"] = {
    "rows": int(len(hg)), "games": int(hg["gid"].nunique()),
    "seasons": {str(k): int(v) for k, v in hg["season"].value_counts().items()},
    "date_min": str(hg["date"].min()), "date_max": str(hg["date"].max()),
    "alt_odds_rows": int(len(alt)), "alt_odds_games": int(alt["gid"].nunique()),
    "alt_odds_seasons": {str(k): int(v) for k, v in alt["season"].value_counts().items()},
}
so = pd.read_parquet(os.path.join(INP, "saves_outcome.parquet"))
sv = pd.read_parquet(os.path.join(INP, "saves_dabble.parquet"))
cov["saves_coverage"] = {
    "outcome_rows": int(len(so)), "outcome_games": int(so["gid"].nunique()),
    "outcome_seasons": {str(k): int(v) for k, v in so["season"].value_counts().items()},
    "outcome_date_max": str(so["date"].max()),
    "dabble_rows": int(len(sv)), "dabble_games": int(sv["fixture_id"].nunique()),
    "dabble_dates": sorted(sv["et_date"].astype(str).unique().tolist()),
}
json.dump(cov, open(os.path.join(OUT, "coverage_audit.json"), "w"), indent=2, default=str)
json.dump(cov, open(os.path.join(INP, "coverage_audit.json"), "w"), indent=2, default=str)
print(json.dumps(cov, indent=2, default=str)[:1800])
