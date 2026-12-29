import json,math,sys,collections
import numpy as np, pandas as pd
from scipy.stats import norm
from numpy.polynomial.hermite_e import hermegauss
D=pd.read_pickle('/tmp/round_legs.pkl'); meta=json.load(open('round_meta.json'))
# ---- unify game keys: NBA eid -> code ----
pool=json.load(open('/workspace/master-betting/research/live_snipe/dec02_hp/pool.json'))
eid2code={v['eid']:v['code'] for v in pool['games'].values() if v['lg']=='nba'}
D['game']=D.apply(lambda r: eid2code.get(r.game,r.game) if r.lg=='nba' else r.game,axis=1)
D=D[~((D.lg=='cbb')&(D.mins_to_tip>900))].copy()            # CBB games starting Dec 3 are not tonight

# ---- empirical-Bayes shrinkage of family/side offsets (DerSimonian-Laird), winner's-curse guard ----
import numpy as np
offs={k:v for k,v in meta['offsets'].items() if k.split('|')[0] in('nba','nhl')}
keys=list(offs); y_=np.array([offs[k][0] for k in keys]); n_=np.array([offs[k][1] for k in keys])
se_=np.sqrt(0.20/n_)*1.2                    # p(1-p)~.20, x1.2 for game clustering (D~1.18-1.48 -> sqrt~1.1-1.2)
w_=1/se_**2; mu=(w_*y_).sum()/w_.sum(); Q=(w_*(y_-mu)**2).sum(); k_=len(y_)
tau2=max(0,(Q-(k_-1))/(w_.sum()-(w_**2).sum()/w_.sum()))
EB={k:float(mu+(y-mu)*tau2/(tau2+se**2)) for k,y,se in zip(keys,y_,se_)}
HET=dict(pooled_offset=float(mu),Q=float(Q),df=k_-1,tau=float(math.sqrt(tau2)),families={k:dict(raw=float(y),n=int(n),se=float(se),eb=EB[k]) for k,y,n,se in zip(keys,y_,n_,se_)})
json.dump(HET,open('offset_heterogeneity.json','w'),indent=1)
def eb_off(r):
    if r.kind!='prop': return r.bias_off
    if r.lg=='nhl' and r.side=='yes': return r.bias_off
    return EB.get(f'{r.lg}|{r.side}|{r.market}',r.bias_off)
D['p_adj_family']=D.p_adj
D['bias_off_family']=D.bias_off
D['bias_off']=D.apply(eb_off,axis=1)
D['p_adj']=np.where(D.kind=='prop',(D.ask+D.bias_off).clip(.01,.99),D.p_adj)
D['edge_adj']=D.p_adj-D.ask-D.fee
# blowout flag from NBA moneylines
fav={}
for _,r in D[(D.kind=='gameline')&(D.market=='game_ml')&(D.lg=='nba')].iterrows(): fav[r.game]=max(fav.get(r.game,0),r.ask)
D['fav_ml']=D.game.map(fav)
D['blowout_risk']=(D.fav_ml>=0.80)&(D.side=='yes')&(D.kind=='prop')
def tag(r):
    t=[]
    if r.kind=='gameline': return 'NO-EDGE: game lines priced at ask (no model beats the ask; CBB edge=0, NBA game w=0, NHL none)'
    if r.model_p>=0.95: t.append('MODEL95+ (hist hit 82.5% vs 98%)')
    if r.edge_adj>0.01: t.append('EDGE+ after bias adj' )
    elif r.edge_adj>-0.02: t.append('NO-EDGE (fee-sized)')
    else: t.append('NEG-EDGE after bias adj')
    if r.blowout_risk: t.append('BLOWOUT-RISK (fav ML>=.80)')
    if r.mins_to_tip<20: t.append('TIPS<20MIN')
    if r.lg=='nhl' and r.side=='yes': t.append('NHL-PTS-YES overstated ~3-5pt; REPORT ONLY')
    if r.lg=='nba' and r.side=='no': t.append('NO side: bias measured ex-barred, cal=ask-blend')
    return '; '.join(t)
D['tag']=D.apply(tag,axis=1)
def conf(r):
    if r.kind=='gameline': return 'high that no edge exists'
    if r.off_n>=1500 and abs(r.bias_off)>=0.01: return 'moderate (offset n=%d)'%r.off_n
    return 'low-moderate'
D['confidence']=D.apply(conf,axis=1)
D=D.sort_values(['kind','edge_cal','p_adj'],ascending=[True,False,False])
# ---- ranked CSV ----
cols=['kind','tip_pt','mins_to_tip','lg','game','player','team','market','side','line','ask','bid','model_p','cal_p','bias_off','p_adj','fee','edge_cal','edge_adj','model_minus_ask','tag','confidence','ticker']
P_=D[D.kind=='prop'].copy(); P_['conviction_rank']=range(1,len(P_)+1)
P_.to_csv('legs_ranked_props.csv',index=False,columns=['conviction_rank']+cols,float_format='%.4f')
G_=D[D.kind=='gameline'].sort_values(['lg','tip_pt','game']); G_.to_csv('legs_gamelines_noedge.csv',index=False,columns=cols,float_format='%.4f')
# ---- copula joint ----
xn,wn=hermegauss(20); wn=wn/wn.sum()
def joint(p,game,sign,rho_g,rho_x):
    p=np.clip(np.asarray(p),1e-6,1-1e-6); t=norm.ppf(p); sg=np.sqrt(max(1-rho_g,1e-9)); a=np.sqrt(rho_x); b=np.sqrt(max(rho_g-rho_x,0))
    idx=collections.defaultdict(list)
    for i,g in enumerate(game): idx[g].append(i)
    tot=0.0
    for f,wf in zip(xn,wn):
        prod=1.0
        for g,ii in idx.items():
            s=np.asarray(sign)[ii]; ti=t[ii]
            vals=np.prod(norm.cdf((ti[None,:]-s[None,:]*(a*f+b*xn[:,None]))/sg),axis=1)
            prod*=float((vals*wn).sum())
        tot+=wf*prod
    return tot
RHO={'low':(0.0086,0.005),'central':(0.04,0.02),'high':(0.10,0.03)}
# ---- payout model: Dec 2 observed fills (posted->pct) ----
obs=[(80.22,.9589),(118.61,.8782),(307.21,.757),(273.98,.7157),(1333.77,.5355),(1291.38,.5531)]
x=np.log([o[0] for o in obs]); y=np.array([o[1] for o in obs]); bq,aq=np.polyfit(x,y,1)
FEE=1.07; CAP=667.6
def pct_obs(P): return float(np.clip(aq+bq*math.log(P),0.2,1.0))
def pct_cons(P): return float(min(1.0,math.exp(1.0353)*P**(-0.329)))   # params.json haircut fit (n=164 RFQ)
def mult(P,pf): return min(CAP,pf(P)*P/FEE)
# ---- builder ----
def build(target,pool_df,maxper_game=3,askmin=0.5):
    c=pool_df[(pool_df.ask>=askmin)&(pool_df.mins_to_tip>=20)&(~pool_df.blowout_risk)&(~((pool_df.lg=='nhl')&(pool_df.side=='yes')))].copy()
    c['score']=np.log(c.ask)/np.log(c.p_adj.clip(.01,.99))
    c=c.sort_values('score',ascending=False)
    sel=[];pc=set();gc=collections.Counter()
    # required posted
    if target>=1000: need=1300.0
    else:
        need=target*FEE
        for _ in range(60): need=target*FEE/pct_obs(need)
    for _,r in c.iterrows():
        if r.player in pc or gc[r.game]>=maxper_game: continue
        sel.append(r); pc.add(r.player); gc[r.game]+=1
        if math.prod(1/s.ask for s in sel)>=need: break
    return pd.DataFrame(sel),need
out=[]; allt={}
for VAR,(mpg,amin) in {'A_evmax':(3,0.5),'B_diversified':(2,0.60)}.items():
  for T in (50,100,250,500,1000):
      S,need=build(T,P_[P_.kind=='prop'],mpg,amin)
      posted=math.prod(1/S.ask); n=len(S)
      res=dict(variant=VAR,target=T,n_legs=n,games=S.game.nunique(),posted=posted,payout_obs=mult(posted,pct_obs),payout_cons=mult(posted,pct_cons),
               pct_obs=pct_obs(posted),pct_cons=pct_cons(posted),ask_joint=math.prod(S.ask),cal_joint_indep=math.prod(S.cal_p),padj_joint_indep=math.prod(S.p_adj))
      for nm,(rg,rx) in RHO.items():
          res[f'cal_joint_corr_{nm}']=joint(S.cal_p,S.game,S.sign,rg,rx); res[f'padj_joint_corr_{nm}']=joint(S.p_adj,S.game,S.sign,rg,rx)
      po,pc_=res['payout_obs'],res['payout_cons']
      res['EV_indep_cal']=res['cal_joint_indep']*po
      res['EV_corr_cal']=res['cal_joint_corr_central']*po
      res['EV_corr_biasadj']=res['padj_joint_corr_central']*po
      res['EV_corr_famoff']=joint(S.p_adj_family,S.game,S.sign,*RHO['central'])*po
      # range: pessimistic = p_adj-0.02/leg, high rho, conservative payout fit ; optimistic = engine cal, low rho, observed payout
      pess=joint((S.p_adj-0.01).clip(.01),S.game,S.sign,*RHO['high'])*pc_
      res['EV_range_low']=pess
      res['EV_range_high']=max(res['EV_indep_cal'],res['EV_corr_cal'],res['EV_corr_biasadj'],res['EV_corr_famoff'],joint(S.p_adj,S.game,S.sign,*RHO['high'])*po,joint(S.cal_p,S.game,S.sign,*RHO['high'])*po)
      res['EV_at_ask_product_no_bias']=math.prod(S.ask)*po   # if every leg hit exactly at ask (market-efficient, no fee on legs)
      res['stake_usd']=1.0
      out.append(res); allt[T]=S
      S2=S.copy(); S2.insert(0,'ticket',f'{VAR}_{T}x'); S2.to_csv(f'ticket_{VAR}_{T}x_legs.csv',index=False,columns=['ticket','tip_pt','mins_to_tip','lg','game','player','market','side','line','ask','model_p','cal_p','p_adj','edge_adj','tag','ticker'],float_format='%.4f')
R=pd.DataFrame(out); R.to_csv('tickets_summary.csv',index=False,float_format='%.5f')
pd.set_option('display.width',250); print(R.T.to_string())
json.dump(dict(pct_obs_fit=dict(a=aq,b=bq,points=obs),cap=CAP,fee_mult=FEE,rho=RHO),open('payout_and_rho_params.json','w'),indent=1)
# summaries
print(P_.groupby(['lg','side']).agg(n=('ask','size'),edge_adj_mean=('edge_adj','mean'),edge_pos=('edge_adj',lambda s:(s>0.005).sum()),edge_cal_pos=('edge_cal',lambda s:(s>0.005).sum()),mean_ask=('ask','mean')).round(4))
print(P_.head(25)[['tip_pt','player','market','side','line','ask','model_p','cal_p','p_adj','edge_adj','tag']].to_string())
D.to_pickle('/tmp/round_legs2.pkl')
