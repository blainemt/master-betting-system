#!/usr/bin/env python3
"""IDEA-411 outcome-free ladder slope audit. Read-only on quote_time_log parquet."""
import duckdb, json, numpy as np, pandas as pd
ROOT = "/workspace/master-betting"
Q = ROOT + "/research/model_continuous/quote_time_log/log/snap_*.parquet"
c = duckdb.connect(); c.execute("set threads=2"); c.execute("set memory_limit='1GB'")
df = c.execute(f"""
select snapshot_ts_utc, sport, series, event_ticker, ticker, player, line, ask, model_p, model_source, game_date_pt, game_key
from read_parquet('{Q}', union_by_name=true)
where side='yes' and model_p is not null and ask_valid and ask>0 and ask<1 and line is not null
  and series in ('KXNBA3PT','KXNBAAST','KXNBAPTS','KXNBAREB','KXNHLPTS','KXNCAAMBSPREAD','KXNCAAMBTOTAL','KXNFLSPREAD','KXNFLTOTAL','KXNBASPREAD','KXNBATOTAL','KXNHLSPREAD','KXNHLTOTAL')
""").df()
cov = c.execute(f"""
select series, count(*) n_yes_rows, count(model_p) n_model from read_parquet('{Q}', union_by_name=true) where side='yes'
 and series in ('KXNBASPREAD','KXNBATOTAL','KXNHLSPREAD','KXNHLTOTAL') group by 1 order by 1
""").df()
df["suffix"] = df.ticker.str.rsplit("-", n=1).str[-1]
df["team_code"] = df.suffix.str.extract(r"^([A-Za-z]+)")[0]
is_prop = df.series.isin(['KXNBA3PT','KXNBAAST','KXNBAPTS','KXNBAREB','KXNHLPTS'])
is_spread = df.series.str.endswith("SPREAD")
df["lkey"] = np.where(is_prop, df.player.fillna(df.suffix), np.where(is_spread, df.team_code.fillna(df.suffix), "TOTAL"))
def fam(r):
    s = r.series
    if s in ("KXNFLSPREAD", "KXNFLTOTAL"):
        src = "flat_v2frozen" if "v2-games-frozen" in str(r.model_source) else ("alt_dist_v1" if "alt_dist" in str(r.model_source) else "other")
        return s + "|" + src
    return s
df["family"] = df.apply(fam, axis=1)
df["lad"] = df.snapshot_ts_utc.astype(str) + "|" + df.series + "|" + df.event_ticker + "|" + df.lkey.astype(str)
df = df.drop_duplicates(["lad", "line"])
g = df.groupby("lad")
lad = g.agg(family=("family","first"), n=("line","size"), ndl=("line","nunique"),
            span=("line", lambda s: s.max()-s.min()),
            mspan=("model_p", lambda s: s.max()-s.min()),
            game_key=("game_key","first"), date=("game_date_pt","first")).reset_index()
lad = lad[lad.ndl >= 3]
# slopes via covariance
def slopes(sub):
    x = sub.line.values.astype(float)
    def sl(y):
        vx = ((x-x.mean())**2).sum()
        return ((x-x.mean())*(y-y.mean())).sum()/vx if vx>0 else np.nan
    return pd.Series({"mslope": sl(sub.model_p.values.astype(float)), "aslope": sl(sub.ask.values.astype(float))})
df2 = df[df.lad.isin(set(lad.lad))].sort_values(["lad","line"])
sl = df2.groupby("lad")[["line","model_p","ask"]].apply(slopes).reset_index()
# monotonicity
df2["dm"] = df2.groupby("lad").model_p.diff()
df2["da"] = df2.groupby("lad").ask.diff()
mono = df2.groupby("lad").agg(pairs=("dm", lambda s: s.notna().sum()),
                              mbreak=("dm", lambda s: (s > 0.005).sum()),
                              abreak=("da", lambda s: (s > 0.005).sum())).reset_index()
lad = lad.merge(sl, on="lad").merge(mono, on="lad")
lad["ratio"] = np.where(lad.aslope.abs() > 0.002, lad.mslope/lad.aslope, np.nan)
out = {}
rows = []
for f, s in lad.groupby("family"):
    wide = s[(s.span >= (10 if f.startswith(("KXNFLTOTAL","KXNCAAMBTOTAL")) else 3))]
    r = dict(family=f, ladders=int(len(s)), rows=int(s.n.sum()), games=int(s.game_key.nunique()), dates=int(s.date.nunique()),
             median_model_slope=float(s.mslope.median()), median_ask_slope=float(s.aslope.median()),
             ratio_of_medians=float(s.mslope.median()/s.aslope.median()) if s.aslope.median()!=0 else None,
             median_ladder_ratio=float(s.ratio.median()) if s.ratio.notna().any() else None,
             share_ladders_ratio_lt_0p5=float((s.ratio < 0.5).mean()) if s.ratio.notna().any() else None,
             share_model_slope_nonneg=float((s.mslope >= 0).mean()),
             model_break_pair_share=float(s.mbreak.sum()/s.pairs.sum()),
             ask_break_pair_share=float(s.abreak.sum()/s.pairs.sum()),
             share_ladders_with_model_break=float((s.mbreak > 0).mean()),
             share_ladders_with_ask_break=float((s.abreak > 0).mean()),
             wide_ladders=int(len(wide)), flat_wide_share=float((wide.mspan < 0.05).mean()) if len(wide) else None,
             model_p_min=float(df2[df2.lad.isin(set(s.lad))].model_p.min()), model_p_max=float(df2[df2.lad.isin(set(s.lad))].model_p.max()))
    rr = r["ratio_of_medians"]
    r["flag"] = bool(rr is not None and (rr < 0.5 or rr > 2))
    rows.append(r)
res = {"families": rows, "nba_nhl_alt_coverage": cov.to_dict("records"),
       "ladder_rows_total": int(len(lad))}
json.dump(res, open(ROOT + "/research/model_researcher/mr91_idea410_411_2026-12-26/slope_audit.json","w"), indent=1, default=str)
lad.to_csv(ROOT + "/research/model_researcher/mr91_idea410_411_2026-12-26/ladders.csv", index=False)
print(pd.DataFrame(rows).T.to_string())
print(cov.to_string())
