"""T3 forward check: does the 2023-26 odds_hist Under bias (fit before Oct 2026) improve saved Oct-2026 pick_log probabilities? Read-only."""
import sys, json, pickle, sqlite3
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT))
from engine.cal_blend import cal_prob
D=Path(__file__).parent
C=pickle.load((D/'cache_contracts.pkl').open('rb'))
L={'basketball_nba':'nba','icehockey_nhl':'nhl'}
bias={}
for s in L:
    for m in {c['market'] for c in C[s]}:
        z=[c for c in C[s] if c['market']==m]
        bias[(L[s],m)]=float(np.mean([(1-c['y'])-(1-c['market_p']) for c in z]))
print({f'{k[0]}|{k[1]}':round(v,4) for k,v in bias.items()})
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True); c.row_factory=sqlite3.Row
rows=[];seen=set()
for v in c.execute("""select p.*,e.start_utc est from pick_log p join events e using(event_id) where p.result in ('win','loss') and p.market_nv is not null
  and p.shown_at<e.start_utc and ifnull(p.flags,'') not like '%placed_in_game%' and p.selection in ('over','under') order by p.shown_at,p.id"""):
    m=v['market'].removeprefix('PROP:')
    if (v['league'],m) not in bias: continue
    k=(v['event_id'],v['player'],m,v['selection'],v['line'])
    if k in seen: continue
    seen.add(k)
    nv=v['market_nv']; b=bias[(v['league'],m)]
    adj=min(max(nv+(b if v['selection']=='under' else -b),.01),.99)
    r=dict(ev=v['event_id'],side=v['selection'],lg=v['league'],m=m,y=int(v['result']=='win'),nv=nv,adj=adj,p=v['model_prob'])
    if r['p'] is not None:
        r['cal']=cal_prob(r['p'],nv,r['side'],r['lg']); r['cal_adj']=cal_prob(r['p'],adj,r['side'],r['lg'])
    rows.append(r)
rng=np.random.default_rng(7)
def boot(d,g,B=3000):
    u,inv=np.unique(np.array(g),return_inverse=True); s=np.bincount(inv,weights=d); n=np.bincount(inv)
    ix=rng.integers(0,len(u),(B,len(u))); x=s[ix].sum(1)/n[ix].sum(1); return [round(float(np.quantile(x,.025)),5),round(float(np.quantile(x,.975)),5)]
out={}
for side in ('under','over','all'):
    z=[r for r in rows if side=='all' or r['side']==side]
    y=np.array([r['y'] for r in z]); a=np.array([r['nv'] for r in z]); b=np.array([r['adj'] for r in z]); g=[r['ev'] for r in z]
    d=(a-y)**2-(b-y)**2
    res=dict(n=len(z),games=len(set(g)),hit=float(y.mean()),nv=float(a.mean()),adj=float(b.mean()),book_brier_gain=float(d.mean()),ci=boot(d,g))
    zm=[r for r in z if r.get('cal') is not None]
    if zm:
        y=np.array([r['y'] for r in zm]); a=np.array([r['cal'] for r in zm]); b=np.array([r['cal_adj'] for r in zm]); g=[r['ev'] for r in zm]
        d=(a-y)**2-(b-y)**2; res.update(cal_n=len(zm),cal_games=len(set(g)),cal_brier_gain=float(d.mean()),cal_ci=boot(d,g),cal_mean=float(a.mean()),cal_adj_mean=float(b.mean()),cal_hit=float(y.mean()))
    out[side]=res; print(side,res)
json.dump(dict(bias={f'{k[0]}|{k[1]}':v for k,v in bias.items()},results=out),(D/'I_t3_forward.json').open('w'),indent=1)
