import duckdb, pandas as pd, numpy as np, json
con=duckdb.connect()
base="research/model_continuous/quote_time_log/log/snap_*.parquet"
# build per ticker-side selected snapshot closest to 30 min pre-tip
q=f"""
WITH base AS (
  SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, player, team,
         snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
         yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
         CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
         row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
  FROM read_parquet('{base}', union_by_name=True)
  WHERE pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
)
SELECT ticker, series, max(sport) sport, max(line) line, max(game_key) gid, max(player) player, max(team) team,
       max(sd) sd, max(snapshot_ts_utc) snap, max(minutes_to_tip) mtt,
       max(CASE WHEN side='yes' THEN model_p END) p_yes_model,
       max(CASE WHEN side='no' THEN model_p END) p_no_model,
       max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
FROM base WHERE rn=1 GROUP BY ticker, series
"""
df=con.execute(q).df()
print("raw tickers",len(df))
# results map
res={}
with open("research/forward_tracker/results.jsonl") as fh:
    for line in fh:
        o=json.loads(line)
        if o.get("status")=="finalized" and o.get("result") in ("yes","no"):
            res[str(o["ticker"])]=o["result"]
df["result"]=df.ticker.astype(str).map(res)
print("with result",df.result.notna().sum(), "dates",df.sd.nunique(), df.sd.min(), df.sd.max())
print("by sport", df.groupby("sport").size().to_dict())
print("by series", df.groupby("series").size().sort_values(ascending=False).to_dict())
for c in ["line","yb","ya","nb","na","p_yes_model","p_no_model"]:
    df[c]=pd.to_numeric(df[c],errors="coerce")
df["sd"]=df["sd"].astype(str)
df["sp_yes"]=df.ya-df.yb; df["sp_no"]=df.na-df.nb
df["ok_spread"]=(df.sp_yes>=-1e-9)&(df.sp_yes<=0.05+1e-9)&(df.sp_no>=-1e-9)&(df.sp_no<=0.05+1e-9)&(df.ya>0)&(df.ya<1)&(df.na>0)&(df.na<1)
df["has_model"]=df.p_yes_model.notna()&df.p_no_model.notna()
print("has result & ok_spread", ((df.result.notna())&df.ok_spread).sum(), "dates", df.loc[(df.result.notna())&df.ok_spread,"sd"].nunique())
print("has result & ok_spread & model", ((df.result.notna())&df.ok_spread&df.has_model).sum(), "dates", df.loc[(df.result.notna())&df.ok_spread&df.has_model,"sd"].nunique())
# date counts after filters
sub=df[(df.result.notna())&df.ok_spread&df.has_model].copy()
print(sub.groupby(["sd"]).size().to_string())
# candidate side = higher model p
sub["p_yes"]=sub.p_yes_model; sub["p_no"]=sub.p_no_model
sub["side"]=np.where(sub.p_yes>=sub.p_no,"yes","no")
sub["p_side"]=np.where(sub.side=="yes",sub.p_yes,sub.p_no)
sub["ask_side"]=np.where(sub.side=="yes",sub.ya,sub.na)
sub["bid_side"]=np.where(sub.side=="yes",sub.yb,sub.nb)
sub["result_yes"]=(sub.result=="yes").astype(int)
sub["hit"]=np.where(sub.side=="yes",sub.result_yes,1-sub.result_yes)
print("cand side p distribution:", sub.p_side.describe().to_dict())
print("counts p>=0.75 per date:")
print(sub.assign(hi=sub.p_side>=0.75).groupby("sd").hi.sum().to_string())
print("counts p>=0.8 per date:")
print(sub.assign(hi=sub.p_side>=0.80).groupby("sd").hi.sum().to_string())
print("series counts in sub:", sub.groupby("series").size().sort_values(ascending=False).to_dict())
sub.to_parquet("research/freebuff_runs/fbq704_work_v2/f3_legs.parquet", index=False)
print("saved", len(sub))
