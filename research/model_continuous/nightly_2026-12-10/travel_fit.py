#!/usr/bin/env python3
"""Training-only CBB pregame TRAVEL / TIME-ZONE / BODY-CLOCK residual fit, seasons 2024-26 (2023 used only for nothing; 2027 held out).
Venue coords: GeoNames cities500 + 13 manual approximations (venue_geo.csv). All features use only the schedule (known pregame) and strictly earlier-day games."""
import hashlib,json,subprocess,math
from collections import defaultdict,Counter
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import numpy as np,pandas as pd
R=Path('/workspace/master-betting'); O=Path('/workspace/overnight_dec10')
features=['away_lkm_home','home_lkm_home','diff_lkm_home','away_lkm_prev','home_lkm_prev','diff_lkm_prev','away_tz','home_tz','diff_tz','sum_abs_tz','away_clock','home_clock','diff_clock']
def hav(a,b):
    la1,lo1,la2,lo2=map(math.radians,(a[0],a[1],b[0],b[1]));h=math.sin((la2-la1)/2)**2+math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2;return 6371*2*math.asin(min(1,math.sqrt(h)))
def off(tz,t):return ZoneInfo(tz).utcoffset(t.to_pydatetime()).total_seconds()/3600
def panel(seasons):
    geo=pd.read_csv(O/'venue_geo.csv');GEO={(r.city,r.state):(r.lat,r.lon,r.tz) for r in geo.itertuples()}
    g=pd.read_parquet(R/'data/cbb/games.parquet');g=g[g.season.isin(seasons)&(g.final==True)].copy();g['start_utc']=pd.to_datetime(g.start_utc,utc=True)
    sc=pd.concat([pd.read_parquet(R/f'data/cbb/schedule_{s}.parquet',columns=['game_id','venue_address_city','venue_address_state','time_valid','neutral_site','home_id','season']) for s in seasons]).drop_duplicates('game_id')
    sc['loc']=[GEO.get((c,s)) for c,s in zip(sc.venue_address_city,sc.venue_address_state)]
    # team home location = modal venue of its non-neutral home games in that season (schedule is public pregame)
    hm=sc[(sc.neutral_site==False)&sc['loc'].notna()];home={}
    for (s,t),z in hm.groupby(['season','home_id']):home[(int(s),str(t))]=Counter(z['loc']).most_common(1)[0][0]
    allhome={}
    for (s,t),v in home.items():allhome.setdefault(t,v)
    g=g.merge(sc[['game_id','loc','time_valid']],on='game_id',how='left').sort_values(['start_utc','game_id'])
    h=defaultdict(list);rows=[];miss=Counter()
    for r in g.itertuples():
        loc=r.loc;day=r.start_utc.date()
        if not isinstance(loc,tuple):miss['no_venue_loc']+=1;continue
        out={}
        for lab,tid in (('home',str(r.home_id)),('away',str(r.away_id))):
            hl=home.get((int(r.season),tid)) or allhome.get(tid)
            if hl is None:out[lab]=None;continue
            prev=[x for x in h[(r.season,tid)] if x['day']<day];pl=prev[-1]['loc'] if prev else hl
            kh=hav(hl[:2],loc[:2]);kp=hav(pl[:2],loc[:2])
            tz=off(loc[2],r.start_utc)-off(hl[2],r.start_utc)
            clock=0.0
            if r.time_valid is True or r.time_valid==True:
                lt=r.start_utc.tz_convert(hl[2]);clock=lt.hour+lt.minute/60-19.0
            out[lab]=(math.log1p(kh/100),math.log1p(kp/100),tz,clock)
        for lab,tid in (('home',str(r.home_id)),('away',str(r.away_id))):h[(r.season,tid)].append({'day':day,'loc':loc})
        if out['home'] is None or out['away'] is None:miss['no_team_home']+=1;continue
        a,b=out['home'],out['away']
        rows.append({'game_id':str(r.game_id),'season':int(r.season),'start_utc':str(r.start_utc),'neutral':int(bool(r.neutral)),
            'away_lkm_home':b[0],'home_lkm_home':a[0],'diff_lkm_home':a[0]-b[0],'away_lkm_prev':b[1],'home_lkm_prev':a[1],'diff_lkm_prev':a[1]-b[1],
            'away_tz':b[2],'home_tz':a[2],'diff_tz':a[2]-b[2],'sum_abs_tz':abs(a[2])+abs(b[2]),'away_clock':b[3],'home_clock':a[3],'diff_clock':a[3]-b[3],
            'total_result':r.home_score+r.away_score,'margin_result':r.home_score-r.away_score})
    P=pd.DataFrame(rows);P.attrs['miss']=dict(miss);return P
def main():
    x=panel([2024,2025,2026]);miss=x.attrs['miss'];cl=pd.read_parquet(R/'data/cbb/closing_lines.parquet');cl=cl[cl.season.isin([2024,2025,2026])].sort_values(['game_id','priority']).drop_duplicates('game_id');cl['game_id']=cl.game_id.astype(str);x=x.merge(cl[['game_id','total','home_spread']],on='game_id',how='inner');fits={}
    mu=x[features].mean();sd=x[features].std().replace(0,1)
    for name,target,line in [('total','total_result','total'),('margin','margin_result','home_spread')]:
        d=x.dropna(subset=[target,line]+features).copy();y=(d[target]-d[line] if name=='total' else d[target]+d[line]).to_numpy(float)
        Z=((d[features]-mu)/sd).to_numpy(float);X=np.column_stack([np.ones(len(d)),Z]);pen=np.eye(X.shape[1])*100;pen[0,0]=0;coef=np.linalg.solve(X.T@X+pen,X.T@y)
        # in-sample per-feature date-cluster bootstrap of coefficients (descriptive)
        dates=pd.to_datetime(d.start_utc).dt.tz_convert('America/Los_Angeles').dt.date.to_numpy();ud=np.unique(dates);gi={u:np.where(dates==u)[0] for u in ud};rng=np.random.default_rng(20261210);B=[]
        for _ in range(300):
            ix=np.concatenate([gi[u] for u in rng.choice(ud,len(ud))]);Xb=X[ix];B.append(np.linalg.solve(Xb.T@Xb+pen,Xb.T@y[ix]))
        B=np.array(B);ci={f:np.quantile(B[:,i+1],[.025,.975]).tolist() for i,f in enumerate(features)}
        fits[name]={'n':len(d),'games_by_season':{str(k):int(v) for k,v in d.season.value_counts().sort_index().items()},'intercept':float(coef[0]),'coefficients_per_sd':dict(zip(features,coef[1:].tolist())),'coef_ci95_date_boot300':ci,'ridge':100.0,'in_sample_mse_zero':float(np.mean(y**2)),'in_sample_mse_fit':float(np.mean((y-X@coef)**2))}
    paths=['data/cbb/games.parquet','data/cbb/closing_lines.parquet']+[f'data/cbb/schedule_{s}.parquet' for s in (2024,2025,2026)]
    out={'trained_at':subprocess.check_output(['date','-Is'],text=True).strip(),'seasons':[2024,2025,2026],'features':features,'feature_mean':mu.to_dict(),'feature_sd':sd.to_dict(),'fits':fits,'panel_missing':miss,
         'sha256':{p:hashlib.sha256((R/p).read_bytes()).hexdigest() for p in paths}|{'venue_geo.csv':hashlib.sha256((O/'venue_geo.csv').read_bytes()).hexdigest()},
         'note':'Standardized features (training mean/sd), ridge 100 on slopes, unpenalized intercept. Shift = intercept + sum coef*z. lkm=log1p(km/100). tz = venue UTC offset minus team home UTC offset (h, east +). clock = tip local hour at team home tz minus 19 (0 when tip time not valid).'}
    (O/'frozen_travel.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:out[k] for k in ('trained_at','panel_missing')},indent=1));
    for k,v in fits.items():print(k,v['n'],'int',round(v['intercept'],3),'mse0',round(v['in_sample_mse_zero'],3),'mseF',round(v['in_sample_mse_fit'],3));[print('  ',f,round(c,3),[round(z,3) for z in v['coef_ci95_date_boot300'][f]]) for f,c in v['coefficients_per_sd'].items()]
if __name__=='__main__':main()
