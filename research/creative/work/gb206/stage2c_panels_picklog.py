
import os, json, math, sqlite3, warnings, functools
import numpy as np
import pandas as pd
from scipy import stats

print = functools.partial(print, flush=True)
warnings.filterwarnings("ignore")
ROOT = "/workspace/master-betting"
os.chdir(ROOT)
HOLDOUT_START = "2026-12-28"

print("=== PART 4A: SPORTSBOOK PANELS (NBA, NFL, NHL) PRE-HOLDOUT ===")
for sp in ["NBA", "NFL", "NHL"]:
    p = f"research/freebuff_runs/gh029_work/panel_{sp}.parquet"
    if not os.path.exists(p): continue
    df = pd.read_parquet(p)
    df["dstr"] = df["date_et"].astype(str).str.slice(0, 10)
    df = df[df["dstr"] < HOLDOUT_START].copy()
    df = df.sort_values("lead_min").groupby(["event_id", "market", "pn", "line", "side"], as_index=False).first()
    df = df[df["y_side"].notna() & df["fair_p"].notna()].copy()
    print(f"\n--- Panel {sp} (n={len(df):,}, dates={df['dstr'].min()}..{df['dstr'].max()}) ---")
    for label, m in [
        ("ALL", pd.Series(True, index=df.index)),
        ("CLV > +0.01 (positive CLV)", df["clv_entry"] > 0.01),
        ("CLV < -0.01 (negative CLV)", df["clv_entry"] < -0.01),
        ("edge >= +0.02 & clean", (df["edge"] >= 0.02) & (df["conflict_outlier8"] == 0) & (df["conflict_hold"] == 0)),
        ("conflict_outlier8 == 1", df["conflict_outlier8"] == 1),
        ("quote_age_min > 60 (stale)", df["quote_age_min"] > 60),
    ]:
        s = df[m]
        if len(s) >= 50:
            print(f"  {label:38s}: n={len(s):6d}, fair={s['fair_p'].mean():.4f}, hit={s['y_side'].mean():.4f}, edge={100*(s['y_side'].mean()-s['fair_p'].mean()):+.2f}pp")

print("\n=== PART 4B: PICK_LOG GRADED (READ-ONLY FAST QUERY, PRE-HOLDOUT) ===")
con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
# Use single scan on graded rows only
pl = pd.read_sql_query("""
    SELECT league, market, selection, line, actual, venue_implied, fair_prob, model_prob, blended_prob, cal_p,
           result, line_clv, prob_clv, projected_stat, projection_margin, projection_margin_sd,
           SUBSTR(shown_at, 1, 10) AS dstr
    FROM pick_log
    WHERE result IN ('win', 'loss', 'W', 'L', 'hit', 'miss')
      AND SUBSTR(shown_at, 1, 10) < '2026-12-28'
""", con)
con.close()
print(f"pick_log graded pre-holdout rows: {len(pl):,}")
pl["y"] = pl["result"].str.lower().isin(["win", "w", "hit"]).astype(float)
for col in ["venue_implied", "fair_prob", "model_prob", "cal_p", "line", "actual", "line_clv", "prob_clv", "projected_stat", "projection_margin", "projection_margin_sd"]:
    pl[col] = pd.to_numeric(pl[col], errors="coerce")

print("By league (n>=100):")
g = pl.groupby("league").agg(n=("y","size"), hit=("y","mean"), fair=("fair_prob","mean"), mp=("model_prob","mean"), clv=("prob_clv","mean"))
g["hit_minus_fair_pp"] = (g["hit"] - g["fair"]) * 100
print(g[g["n"]>=100].sort_values("n", ascending=False).round(4).to_string())

# Check prob_clv & projection_margin_sd & actual-line tier clearance in pick_log!
pl_clv = pl[pl["prob_clv"].notna() & pl["fair_prob"].notna()]
if len(pl_clv) >= 200:
    print("\npick_log CLV split (all sports):")
    for lbl, m in [("prob_clv > +0.01", pl_clv["prob_clv"] > 0.01), ("prob_clv < -0.01", pl_clv["prob_clv"] < -0.01)]:
        s = pl_clv[m]
        print(f"  {lbl:20s}: n={len(s):6d}, fair={s['fair_prob'].mean():.4f}, hit={s['y'].mean():.4f}, edge={100*(s['y'].mean()-s['fair_prob'].mean()):+.2f}pp")

# Check shadow_log.jsonl
print("\n=== PART 4C: SHADOW LOG SUMMARY ===")
with open("research/creative/shadow_log.jsonl") as f:
    slines = [json.loads(l) for l in f if l.strip()]
print(f"shadow_log.jsonl entries: {len(slines)}")
for r in slines[-4:]:
    print(f"  slate={r.get('slate_date')} kind={r.get('kind')} markets={r.get('markets')} groups_with_lean={r.get('groups_with_lean')} sf_picks={len(r.get('side_first_picks', []))}")
