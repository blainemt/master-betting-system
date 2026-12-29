import duckdb, pandas as pd, numpy as np, re, json, time
from pathlib import Path
T0=time.time()
ROOT=Path('/workspace/master-betting'); WORK=ROOT/'research/freebuff_runs/fbq787_work'
FAM={'KXNBAPTS':'NBA_points','KXNBAREB':'NBA_rebounds','KXNBAAST':'NBA_assists','KXNBA3PT':'NBA_threes','KXNBASPREAD':'NBA_spread','KXNBATOTAL':'NBA_total','KXNBAGAME':'NBA_game','KXNFLSPREAD':'NFL_spread','KXNFLTOTAL':'NFL_total','KXNFLGAME':'NFL_game','KXNHLPTS':'NHL_points','KXNHLSPREAD':'NHL_spread','KXNHLTOTAL':'NHL_total','KXNHLGAME':'NHL_game','KXNCAAMBSPREAD':'NCAAB_spread','KXNCAAMBTOTAL':'NCAAB_total','KXNCAAMBGAME':'NCAAB_game'}
PROP={'KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS'}
SPREAD={'KXNBASPREAD','KXNFLSPREAD','KXNHLSPREAD','KXNCAAMBSPREAD'}
TOTAL={'KXNBATOTAL','KXNFLTOTAL','KXNHLTOTAL','KXNCAAMBTOTAL'}
LADDER=PROP|SPREAD|TOTAL
def logit(p):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6); return np.log(p/(1-p))
db=duckdb.connect()
q=f"""
WITH q AS (
 SELECT series, ticker, event_ticker, line, yes_sub_title, model_p, yes_bid, yes_ask, game_date_pt,
   snapshot_ts_utc, snapshot_id, (yes_bid+yes_ask)/2.0 AS mid_calc, (yes_ask-yes_bid) AS spr
 FROM read_parquet('/workspace/master-betting/research/model_continuous/quote_time_log/log/*.parquet')
 WHERE pregame AND side='yes' AND minutes_to_tip>0 AND ask_valid
   AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND yes_bid>0 AND yes_ask>yes_bid
   AND (yes_ask-yes_bid)<=0.05 AND (yes_bid+yes_ask)/2.0 BETWEEN 0.005 AND 0.995
   AND model_p IS NOT NULL AND line IS NOT NULL
   AND series IN ({','.join("'"+s+"'" for s in sorted(LADDER))})
), r AS (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC, snapshot_id DESC) rn FROM q
)
SELECT * FROM r WHERE rn=1
"""
D=db.execute(q).fetchdf()
D['family']=D['series'].map(FAM)
D['sport']=D['series'].map(lambda s: {'KXNBA':'NBA','KXNFL':'NFL','KXNHL':'NHL','KXNCAAMB':'NCAAB'}[re.match(r'^(KXNBA|KXNFL|KXNHL|KXNCAAMB)',s).group(1)])
team=D['yes_sub_title'].astype(str).str.extract(r'^(.+?)\s+wins by over',expand=False)
is_spread=D['series'].isin(SPREAD)
base=D['ticker'].str.rsplit('-',n=1).str[0]
D['ladder_id']=np.where(is_spread, D['series']+'|'+D['event_ticker'].astype(str)+'|'+team.fillna('NA'), base)
D.loc[is_spread & team.isna(),'ladder_id']=D.loc[is_spread & team.isna(),'series']+'|'+D.loc[is_spread & team.isna(),'event_ticker'].astype(str)+'|NA'
D['q_mkt']=D['mid_calc']; D['ask_real']=D['yes_ask']
D['n_rungs']=D.groupby('ladder_id')['line'].transform('nunique')
def pava_dec(y):
    blocks=[]
    for v in y:
        blocks.append([float(v),1.0])
        while len(blocks)>1 and blocks[-2][0]/blocks[-2][1] < blocks[-1][0]/blocks[-1][1]:
            b=blocks.pop(); a=blocks.pop(); blocks.append([a[0]+b[0],a[1]+b[1]])
    out=[]
    for s,w in blocks: out.extend([s/w]*int(w+0.5))
    return np.asarray(out,float)
def ladder_slope(x,y):
    dx=x-x.mean(); dy=y-y.mean(); den=(dx*dx).sum()
    return float((dx*dy).sum()/den) if den>1e-12 else np.nan
rows=[]
for family, G in D.groupby('family'):
    n=len(G); nl=G['ladder_id'].nunique(); n_lad2=G[G.n_rungs>=2]['ladder_id'].nunique()
    mp=[]; aq=[]; spansp=[]; spana=[]; brp=0; bra=0; pairs=0; off20=0; flat_span=0; flat_ratio=0; nl3=0
    for lid, g in G[G.n_rungs>=2].groupby('ladder_id'):
        g=g.sort_values('line'); x=g['line'].to_numpy(float); p=g['model_p'].to_numpy(float); a=g['ask_real'].to_numpy(float); m=g['q_mkt'].to_numpy(float)
        b_p=ladder_slope(x,p); b_a=ladder_slope(x,a); b_m=ladder_slope(x,m)
        mp.append(b_p); aq.append(b_a); spansp.append(p.max()-p.min()); spana.append(a.max()-a.min())
        for k in range(len(g)-1):
            pairs+=1
            if p[k+1] > p[k] + 1e-9: brp+=1
            if a[k+1] > a[k] + 1e-9: bra+=1
        off20 += int(np.sum(np.abs(p-a)>0.20))
        if (p.max()-p.min())<0.05 and (x.max()-x.min())>1e-9:
            flat_span+=1
            if abs(b_a)>1e-9 and abs(b_p) < 0.25*abs(b_a): flat_ratio+=1
    # pooled within-ladder demeaned slope
    def pooled_slope(col):
        num=0.; den=0.
        for lid,g in G[G.n_rungs>=2].groupby('ladder_id'):
            x=g['line'].to_numpy(float); y=g[col].to_numpy(float)
            dx=x-x.mean(); dy=y-y.mean(); num+=(dx*dy).sum(); den+=(dx*dx).sum()
        return num/den if den>1e-12 else np.nan
    ps_p=pooled_slope('model_p'); ps_a=pooled_slope('ask_real'); ps_m=pooled_slope('q_mkt')
    rows.append(dict(family=family, n=len(G), ladders=G.ladder_id.nunique(), ladders2=n_lad2,
      mean_ladder_model_slope=round(np.nanmean(mp),5) if mp else None,
      mean_ladder_ask_slope=round(np.nanmean(aq),5) if aq else None,
      pooled_model_slope=round(ps_p,5), pooled_ask_slope=round(ps_a,5), pooled_mid_slope=round(ps_m,5),
      slope_ratio_model_over_ask=round(ps_p/ps_a,4) if ps_a and abs(ps_a)>1e-9 else None,
      slope_ratio_mid_over_ask=round(ps_m/ps_a,4) if ps_a and abs(ps_a)>1e-9 else None,
      p_breaks=brp, p_break_rate=round(brp/pairs,4) if pairs else None,
      ask_breaks=bra, ask_break_rate=round(bra/pairs,4) if pairs else None,
      off_ask_gt20=off20, off_ask_gt20_rate=round(off20/len(G),4),
      flat_span_ladders=flat_span, flat_slope_ladders=flat_ratio,
      flat_span_ladder_rate=round(flat_span/max(n_lad2,1),4),
      median_spread_p=round(float(np.median(spansp)),4) if spansp else None,
      median_spread_ask=round(float(np.median(spana)),4) if spana else None))
out=pd.DataFrame(rows).sort_values('family')
pd.set_option('display.width',240); pd.set_option('display.max_columns',50)
print(out.to_string(index=False))
out.to_csv(WORK/'served_slope_audit.csv',index=False)
out.to_json(WORK/'served_slope_audit.json',orient='records',indent=2)
print('\nelapsed',round(time.time()-T0,1))
