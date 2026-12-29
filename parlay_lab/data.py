"""Cached contracts and strictly historical D-MKT alternative lines."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import nbinom
from scipy.special import betainc
from scipy.optimize import minimize_scalar
ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT/'data/parlay_cache'
SEED = 20261021

def nb_mean(line, target, alpha):
    line,target=np.broadcast_arrays(np.asarray(line,float),np.asarray(target,float))
    lo=np.zeros_like(line); hi=np.maximum(100.,(line+1)*100)
    for _ in range(40):
        mid=(lo+hi)/2
        q=betainc(np.floor(line)+1,1/alpha,alpha*mid/(1+alpha*mid))
        lo=np.where(q<target,mid,lo); hi=np.where(q>=target,mid,hi)
    return (lo+hi)/2

def load_contracts():
    frames=[]; notes=[]
    for sport,names in {'nba':['points','rebounds','assists','threes'],'nhl':['points','sog'],'nfl':['receptions','receiving_yards','rushing_yards']}.items():
        raw=pd.read_pickle(ROOT/f'data/projection_cache/{sport}_raw.pkl')
        teams=raw[['gid','team']].drop_duplicates().astype(str).groupby('gid').team.agg(list).to_dict()
        for name in names:
            path=ROOT/f'data/projection_cache/{sport}_{name}_scored.pkl'
            if path.exists(): d=pd.read_pickle(path)
            else:
                d=pd.read_pickle(ROOT/'data/projection_cache/nfl_contracts.pkl');d=d[d.market=='player_rush_yds'].copy();d['C2']=np.nan;notes.append('NFL rushing fallback: C2 missing.')
            keep=['event_id','market','player','line','gid','pid','date','team','actual','y','market_p','actual_over_decimal','actual_under_decimal','modal','C2']
            d=d[[c for c in keep+['total_line'] if c in d]].copy();d['sport']=sport
            for c in ['gid','pid','team']: d[c]=d[c].astype(str)
            d['opponent']=[next((t for t in teams.get(g,[]) if t!=team),None) for g,team in zip(d.gid,d.team)]
            d['date']=pd.to_datetime(d.date)
            d=d[d.date<=pd.Timestamp('2026-10-20')]
            d['season']=d.gid.str[:4].astype(int) if sport=='nfl' else d.date.dt.year-(d.date.dt.month<10).astype(int)
            d['slate']='nfl:'+d.gid.str[:7] if sport=='nfl' else d.date.dt.strftime('%Y-%m-%d')
            if sport=='nfl':
                rd=raw[['gid','date']].copy();rd['week']=rd.gid.astype(str).str[:7];rd['date']=pd.to_datetime(rd.date);week_start=rd.groupby('week').date.min()
                d['block_start']=d.gid.str[:7].map(week_start)
            else:d['block_start']=d.date.dt.to_period('M').dt.start_time
            d['game']=sport+':'+d.gid
            frames.append(d)
    d=pd.concat(frames,ignore_index=True).dropna(subset=['market_p','actual','line','y'])
    d=d[d.actual!=d.line].reset_index(drop=True);d['contract']=np.arange(len(d))
    return d,notes

def main_legs(d):
    out=[]
    for side in ['over','under']:
        x=d.copy();x['side']=side;x['kind']='MAIN';x['p']=x.market_p if side=='over' else 1-x.market_p
        x['c2']=x.C2 if side=='over' else 1-x.C2;x['y']=x.y if side=='over' else 1-x.y
        x['decimal']=x['actual_'+side+'_decimal'];out.append(x)
    return pd.concat(out,ignore_index=True)

def alt_legs(d,strict=False):
    out=[];fits=[]
    for (sport,market),g in d.groupby(['sport','market']):
        print('D-MKT',sport,market,'strict' if strict else 'monthly',flush=True)
        for block,test in g[g.modal.astype(bool)].groupby('season' if strict else 'block_start'):
            train=g[g.season<block] if strict else g[g.date<block]
            train=train.drop_duplicates(['game','pid','market'])
            if len(train)<30: continue
            yards='yds' in market
            if yards:
                ratios=np.sort((train.actual/train.line)[train.line>0].dropna().to_numpy())
                if not len(ratios):continue
                quant=np.quantile(ratios,1-test.market_p.to_numpy());scale=1/np.maximum(quant,1e-8)
            else:
                # Profile likelihood: each training contract mean matches its market probability.
                def objective(loga):
                    a=np.exp(loga);mu=nb_mean(train.line.to_numpy(),train.market_p.to_numpy(),a)
                    return -nbinom.logpmf(train.actual.to_numpy(),1/a,1/(1+a*mu)).sum()
                a=float(np.exp(minimize_scalar(objective,bounds=(-6,2),method='bounded',options={'xatol':.01}).x))
                mu=nb_mean(test.line.to_numpy(),test.market_p.to_numpy(),a)
            fits.append(dict(sport=sport,market=market,block=str(block),n=len(train),alpha=None if yards else a))
            over=test.market_p.to_numpy()>=.5
            # Finite favored-side ladder; stop at support or p>.97.
            for step in range(1,101):
                lines=test.line.to_numpy()+np.where(over,-1,1)*step*(10 if yards else 1)
                if yards:
                    threshold=lines/ test.line.to_numpy()/scale
                    po=1-np.searchsorted(ratios,threshold,side='right')/len(ratios)
                else:po=nbinom.sf(np.floor(lines),1/a,1/(1+a*mu))
                p=np.where(over,po,1-po);valid=(p>=.60)&(p<=.97)&((lines>=0)|yards)&(test.actual.to_numpy()!=lines)
                if valid.any():
                    x=test.iloc[np.flatnonzero(valid)].copy();x['line']=lines[valid];x['side']=np.where(over[valid],'over','under');x['p']=p[valid];x['c2']=np.nan;x['kind']='ALT';x['decimal']=.955/x.p
                    x['y']=np.where(over[valid],x.actual.to_numpy()>lines[valid],x.actual.to_numpy()<lines[valid]).astype(int);out.append(x)
                if np.all((p>.97)|((lines<0)&(not yards))):break
    return pd.concat(out,ignore_index=True) if out else pd.DataFrame(),fits
