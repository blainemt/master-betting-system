"""(1) H2 real-book-line scoring U vs B (2025, lines from odds_hist.db). (2) the 16 Bugs-tagged feature-bug legs: A/B/C probability at the leg line vs outcome."""
import sys,json,pickle
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=Path('/workspace/master-betting')
sys.path[:0]=[str(HERE/'unpatched'),str(ROOT/'models/v2/market'),str(ROOT/'models/v2/nfl'),str(ROOT)]
import numpy as np,pandas as pd
from models.harness import norm_name
P=pd.read_pickle(HERE/'work/preds.pkl')
games=np.array(sorted(P.game_id.unique()));gi={g:i for i,g in enumerate(games)}
IDX=np.random.default_rng(20261203).integers(0,len(games),(2000,len(games)))
def boot(sub,col='d'):
 if len(sub)==0:return dict(n=0)
 s=np.zeros(len(games));c=np.zeros(len(games));g=sub.groupby('game_id')[col].agg(['sum','count']);ids=[gi[x] for x in g.index];s[ids]=g['sum'].values;c[ids]=g['count'].values
 v=s[IDX].sum(1)/np.maximum(c[IDX].sum(1),1);return dict(n=int(len(sub)),diff=float(sub[col].mean()),lo=float(np.quantile(v,.025)),hi=float(np.quantile(v,.975)))
LEGS=[json.loads(l) for l in open(ROOT/'research/bugs/feature_bug_affected_legs.jsonl')][1:]
out={}
# ---- (1) book lines, H2
h=P[(P.H=='H2')&P.book_p.notna()&(P.y!=P.book_line)]
def ll(p,y,line):t=(y>line).astype(float);return -(t*np.log(p)+(1-t)*np.log1p(-p))
a=h[h.model=='U'].set_index(['market','row_id']);b=h[h.model=='B'].set_index(['market','row_id']);assert a.index.equals(b.index)
d=pd.DataFrame({'game_id':a.game_id,'lossU':ll(a.book_p,a.y,a.book_line),'lossB':ll(b.book_p,b.y,b.book_line),'player_id':a.player_id})
d['d']=d.lossB-d.lossU
def amer(x):x=x.astype(float);return np.where(x<0,-x/(-x+100),100/(x+100))
po,pu=amer(a.book_over.values),amer(a.book_under.values);mk=po/(po+pu);d['lossMkt']=ll(np.clip(mk,1e-6,1-1e-6),a.y.values,a.book_line.values)
legs_h2=0  # the 16 legs are 2026 week 8-12 games, none in the 2025 book-line set
out['book_lines_H2']=dict(rows=len(d),games=int(d.game_id.nunique()),by_market=d.reset_index().groupby('market').size().to_dict(),loss_U=float(d.lossU.mean()),loss_B=float(d.lossB.mean()),loss_market_novig=float(d.lossMkt.mean()),B_minus_U=boot(d),
 by_market_diff={m:boot(g) for m,g in d.reset_index().groupby('market')},legs_in_set_with_and_without='identical: 0 of the 16 tagged legs fall in 2025',affected_players=boot(d[d.player_id.isin(set(pd.read_pickle(HERE/'work/d_patched.pkl').pipe(lambda p:p.loc[pd.read_pickle(HERE/'work/d_unpatched.pkl').snap.values!=p.snap.values,'player_id'])))]))
# ---- (2) legs
import core,pickle
from v3_runner import market_frame
fu=pd.read_pickle(HERE/'work/features_unpatched.pkl');fp=pd.read_pickle(HERE/'work/features_patched.pkl')
zU=market_frame(fu,'nfl','player_rush_yds','rushing_yards');zP=market_frame(fp,'nfl','player_rush_yds','rushing_yards')
A=pickle.load(open(ROOT/'models/v2/nfl/artifacts/p0/player_rush_yds.pkl','rb'));B=pickle.load(open(HERE/'model_patched/player_rush_yds.pkl','rb'))
def p_over(m,z,line):mu=m.mean(z);return np.clip(m.dist.sf(np.array(line,float)[:,None],mu[:,None])[:,0],1e-6,1-1e-6),mu
rows=[]
for L in LEGS:
 k=norm_name(L['player']);r=zU[(zU.game_id==L['game_id'])&(zU.player_display_name.map(norm_name)==k)];
 if r.empty:rows.append(dict(leg=L['leg_id'],found=False));continue
 i=r.index[0];ru=zU.loc[[i]];rp=zP.loc[[i]]
 pA,mA=p_over(A,ru,[L['line']]);pC,mC=p_over(A,rp,[L['line']]);pB,mB=p_over(B,rp,[L['line']])
 side=1 if L['side']=='over' else -1;f=lambda p:float(p[0] if side==1 else 1-p[0])
 hit=int(L['graded_hit']);rows.append(dict(leg=L['leg_id'],venue=L['venue'],player=L['player'],side=L['side'],line=L['line'],actual=L['actual'],hit=hit,served=L['served_model_prob'],mean_A=float(mA[0]),mean_C=float(mC[0]),mean_B=float(mB[0]),pA=f(pA),pC=f(pC),pB=f(pB),found=True))
R=pd.DataFrame(rows);ok=R[R.found]
for c in 'ABC':ok['loss'+c]=-(ok.hit*np.log(ok['p'+c])+(1-ok.hit)*np.log1p(-ok['p'+c]))
ok['loss_served']=-(ok.hit*np.log(ok.served)+(1-ok.hit)*np.log1p(-ok.served))
def summ(x):return {k:float(x[k].mean()) for k in ['lossA','lossC','lossB','loss_served','pA','pC','pB','served','hit']}|{'n':len(x)}
out['legs']=dict(n_tagged=len(LEGS),n_found=len(ok),all=summ(ok),dabble=summ(ok[ok.venue=='Dabble']),kalshi=summ(ok[ok.venue=='Kalshi']),unique_player_game_line_side=summ(ok.drop_duplicates(['player','line','side','actual'])),rows=ok.round(4).to_dict('records'))
out['legs']['note']='All 16 legs sit in H1 (2026 weeks 8-12, after the 2026-10-20 training cutoff). Probabilities are raw model p at the leg line (no downstream calibration), so differ from served_model_prob.'
# H1 scoring on non-tagged rows is the main result; tagged legs are a subset of the 10 affected rush rows (+ other lines). With/without table:
json.dump(out,open(HERE/'results_lines.json','w'),indent=1,default=str)
print(json.dumps({k:v for k,v in out.items() if k!='legs'},indent=1,default=str));print(json.dumps({k:v for k,v in out['legs'].items() if k!='rows'},indent=1));print(ok[['leg','player','side','line','actual','hit','served','pA','pC','pB','mean_A','mean_C']].to_string())
