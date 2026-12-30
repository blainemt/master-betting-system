#!/usr/bin/env python3
"""Coverage audit for FBQ-FS-20261229-1455-0084 (data <= 2026-12-26, ET slate dates)."""
import glob, json, os
import duckdb
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261229_1455_0084_work")
files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")))
farr = "['" + "','".join(files) + "']"
con = duckdb.connect()
con.execute("SET memory_limit='384MB'; SET threads=1; SET preserve_insertion_order=false;")
q = f"""
SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
 count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
 min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
 max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
FROM read_parquet({farr}, union_by_name=True)
WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'
"""
cutq = con.execute(q).df().iloc[0].to_dict()
res_path = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
n_rows = 0
dates_cut = set()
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
                d = str(pd.Timestamp(ts).tz_convert("America/New_York").date())
                if d <= "2026-12-26":
                    dates_cut.add(d)
            except Exception:
                pass
# live panel coverage
live = pd.read_parquet(os.path.join(WORK, "inputs", "panel_live.parquet"))
v1 = pd.read_parquet(os.path.join(WORK, "inputs", "panel_v1.parquet"))
cov = {
    "quote_time_log_le_2026_12_26": {k: (str(v) if k in ("d0", "d1") else int(v)) for k, v in cutq.items()},
    "results_jsonl_all_rows": n_rows,
    "results_jsonl_le_2026_12_26": {"n_rows": n_rows, "unique_settled_dates": len(dates_cut),
                                     "date_min": min(dates_cut) if dates_cut else None,
                                     "date_max": max(dates_cut) if dates_cut else None},
    "full_f3_coverage_gate": bool(int(cutq["et_dates"]) >= 15 and int(cutq["legs"]) >= 23000
                                  and n_rows >= 23000 and len(dates_cut) >= 15),
    "live_panel": {"rows": int(len(live)), "games": int(live["event_id"].nunique()),
                   "et_dates": int(live["et_date"].nunique()),
                   "date_min": str(live["et_date"].min()), "date_max": str(live["et_date"].max()),
                   "rows_by_market": {str(k): int(v) for k, v in live["market"].value_counts().items()},
                   "state_joined_rows": int(live["state_ok"].fillna(False).sum()),
                   "state_joined_et_dates": int(live.loc[live["state_ok"].fillna(False), "et_date"].nunique())},
    "v1_train_panel": {"rows": int(len(v1)), "games": int(v1["event_id"].nunique()),
                       "et_dates": int(v1["et_date"].nunique()),
                       "date_min": str(v1["et_date"].min()), "date_max": str(v1["et_date"].max())},
}
json.dump(cov, open(os.path.join(WORK, "coverage_audit.json"), "w"), indent=2, default=str)
print(json.dumps(cov, indent=2, default=str))
