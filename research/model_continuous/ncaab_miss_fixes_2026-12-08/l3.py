"""L3: placed tickets/legs Dec 3-8. Arm d gate (p_cal>ask), arm f regate, arm e per-game ticket cap, pooled all-sport gate."""
import json,collections,numpy as np,pandas as pd
from datetime import datetime
from lib import *
D='/workspace/master-betting/'
U=pd.read_csv('panel_used_raw.csv'); L2=pd.read_csv('panel_L2.csv')
L1=json.load(open('results_L1_served.json')); wf=L1['wfit']
G=L2.drop_duplicates('game').set_index('game')
# ---------------- CBB placed legs
U=U[U.y.notna()&U.cal_p.notna()&U.ask.notna()].copy(); U['game']=U.game.astype(int)
U['p_cal']=U.cal_p
print('graded used CBB leg-instances',len(U),'unique ticker-side',U.drop_duplicates(['ticker','side']).shape[0],'tickets',U.ticket.nunique())
def yes_orient(r):
    pyes=r.model_p if r.side=='yes' else 1-r.model_p
    return pyes
dirn=[];line=[];pf=[]
for r in U.itertuples():
    if r.mkt=='TOTAL':
        mk=G.mkt_total.get(r.game,np.nan); dirn.append(0); line.append(mk)
        mu=mk+wf['total']['w']*(r.mean_total-mk); py=gtn(mu,wf['total']['sd'],r.strike,False) if not np.isnan(mk) else np.nan
    else:
        pyes=yes_orient(r); X=r.strike if r.mkt=='SPREAD' else -0.5
        c=[(abs(gtn(d*r.mean_margin,r.sd_margin,X,True)-pyes),d) for d in(1,-1)]; d=min(c)[1]; dirn.append(d)
        mk=G.mkt_margin_home.get(r.game,np.nan)
        if np.isnan(mk): py=np.nan; line.append(np.nan)
        else:
            lo=d*mk; line.append(lo); mu=lo+wf['spread']['w']*(d*r.mean_margin-lo); py=gtn(mu,wf['spread']['sd'],X,True)
    pf.append(py)
U['dirn']=dirn; U['line']=line; U['pf_yes']=pf; U['p_f']=np.where(U.side=='yes',U.pf_yes,1-U.pf_yes)
print('used legs with market line',U.p_f.notna().sum(),'of',len(U))
def gate_stats(df,drop,name,cl='game'):
    """df has y; drop = bool Series. returns shares + clustered CIs"""
    d=df.copy(); d['drop']=drop.values; d['miss']=1-d.y; d['hit']=d.y
    g=d.groupby(cl).apply(lambda x: pd.Series(dict(n=len(x),miss=x.miss.sum(),hit=x.hit.sum(),dmiss=(x.miss*x['drop']).sum(),dhit=(x.hit*x['drop']).sum(),keep_n=(~x['drop']).sum(),keep_hit=(x.hit*(~x['drop'])).sum())))
    A=g.to_numpy(float); rng=np.random.default_rng(SEED); idx=rng.integers(0,len(g),(B,len(g)))
    def stat(S):
        n,miss,hit,dmiss,dhit,kn,kh=S
        return dict(miss_removed=dmiss/max(miss,1),hit_removed=dhit/max(hit,1),diff=dmiss/max(miss,1)-dhit/max(hit,1),keep_hit=kh/max(kn,1),base_hit=hit/n,lift=kh/max(kn,1)-hit/n)
    pt=stat(A.sum(0)); bs=[stat(A[i].sum(0)) for i in idx]
    out=dict(name=name,n=int(len(d)),dropped=int(d['drop'].sum()),misses=int(d.miss.sum()),hits=int(d.hit.sum()),**{k:float(v) for k,v in pt.items()})
    for k in('diff','lift'):
        arr=np.array([b[k] for b in bs]); out[k+'_lo']=float(np.percentile(arr,2.5)); out[k+'_hi']=float(np.percentile(arr,97.5)); out[k+'_p']=pval(arr) if k=='lift' else pval(arr)
    out['drop_hit_rate']=float(d.loc[d['drop'],'y'].mean()) if d['drop'].sum() else None
    return out
res={}
U['fee']=0.07*U.ask*(1-U.ask)
res['d_cbb']=gate_stats(U,~(U.p_cal>U.ask),'d NCAAB placed legs: keep p_cal>ask')
res['d_cbb_fee']=gate_stats(U,~(U.p_cal>U.ask+U.fee),'d NCAAB placed legs: keep p_cal>ask+fee')
fU=U[U.p_f.notna()].copy(); pfin=np.minimum(fU.p_cal,fU.p_f)
res['f_floor75']=gate_stats(fU,~(pfin>=.75),'f NCAAB placed legs: keep min(p_cal,p_f)>=.75')
res['f_floor80']=gate_stats(fU,~(pfin>=.80),'f NCAAB placed legs: keep min(p_cal,p_f)>=.80')
res['f_gt_ask']=gate_stats(fU,~(pfin>fU.ask),'f NCAAB: keep min(p_cal,p_f)>ask')
# unique ticker-side version (no ticket multiplicity)
Uu=U.drop_duplicates(['ticker','side']); fUu=Uu[Uu.p_f.notna()]
res['d_cbb_unique']=gate_stats(Uu,~(Uu.p_cal>Uu.ask),'d unique legs')
res['f_floor75_unique']=gate_stats(fUu,~(np.minimum(fUu.p_cal,fUu.p_f)>=.75),'f unique legs floor .75')
# by-day breakdown for f floor .75
for d_,g_ in fU.groupby('date'):
    pf_=np.minimum(g_.p_cal,g_.p_f); res[f'f_floor75_{d_}']=gate_stats(g_,~(pf_>=.75),f'f floor.75 {d_}')
# ---------------- pooled all-sport placed legs
resmap={}
for k,v in json.load(open(D+'research/calibration/market_results_cache.json')).items(): resmap[k]=v['result']
for l in open(D+'research/forward_tracker/results.jsonl'):
    r=json.loads(l); resmap[r['ticker']]=r['result']
rows=[json.loads(l) for l in open(D+'data/real_kalshi_combos.jsonl')]
PL=[]
for r in rows:
    if not str(r.get('event','')).startswith('accept_fill'): continue
    for l in r.get('legs',[]):
        if not isinstance(l,dict) or 'ticker' not in l: continue
        import re as _re
        m_=_re.search(r'-26DEC(\d\d)',l['ticker'])
        if not m_: continue
        d='2026-12-'+m_.group(1)
        if not('2026-12-03'<=d<='2026-12-08'): continue
        rs=resmap.get(l['ticker']); 
        if rs not in('yes','no'): continue
        side=l.get('side','yes'); p=l.get('cal_p') if l.get('cal_p') is not None else l.get('p_adj')
        a=l.get('ask')
        if p is None or a is None: continue
        PL.append(dict(ticket=r.get('ticker'),game=str(l.get('game')),sport=l.get('sport'),ticker=l['ticker'],side=side,y=int((rs=='yes')==(side=='yes')),p_cal=float(p),p_adj=l.get('p_adj'),cal_use=l.get('cal_use'),ask=float(a),date=d))
P=pd.DataFrame(PL); P['fee']=0.07*P.ask*(1-P.ask)
print('pooled graded leg-instances',len(P),P.groupby('sport').y.agg(['size','mean']).to_string())
Pu=P.drop_duplicates(['ticker','side']).copy()
res['pooled_inst']=gate_stats(P,~(P.p_cal>P.ask),'pooled all sports instances: keep p_cal>ask')
res['pooled_unique']=gate_stats(Pu,~(Pu.p_cal>Pu.ask),'pooled unique legs: keep p_cal>ask')
res['pooled_unique_fee']=gate_stats(Pu,~(Pu.p_cal>Pu.ask+Pu.fee),'pooled unique legs: keep p_cal>ask+fee')
for sp,g in Pu.groupby('sport'): res[f'pooled_unique_{sp}']=gate_stats(g,~(g.p_cal>g.ask),f'unique {sp}')
# ---------------- arm e
settle={}
for r in rows:
    if r.get('event')=='settlement': settle[r.get('ticker')]=r
tk=[]
for r in rows:
    if not str(r.get('event','')).startswith('accept_fill'): continue
    cg=[str(l['game']) for l in r.get('legs',[]) if isinstance(l,dict) and str(l.get('ticker','')).startswith('KXNCAAMB')]
    if not cg: continue
    s=settle.get(r.get('ticker')); 
    ts=r.get('ts_pt')
    # date by earliest CBB leg tip
    tips=[l['tip'] for l in r['legs'] if isinstance(l,dict) and str(l.get('ticker','')).startswith('KXNCAAMB')]
    d=datetime.fromisoformat(min(tips)).astimezone(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).strftime('%Y-%m-%d')
    # outcome: settled result, else lost if any graded leg missed
    out_='pending'
    if s is not None and s.get('result') in('yes','no'): out_='won' if s['result']=='yes' else 'lost'
    tk.append(dict(ticket=r.get('ticker'),tag=r.get('tag'),ts=ts,date=d,games=sorted(set(cg)),n_cbb_games=len(set(cg)),outcome=out_,stake=s and s.get('stake') or r.get('stake_allin'),pnl=s and s.get('pnl'),payout=r.get('payout_if_win')))
TK=pd.DataFrame(tk)
# known-lost: any CBB leg missed (from graded panel)
miss_t=set(U[U.y==0].ticket); TK['outcome']=np.where((TK.outcome=='pending')&TK.ticket.isin(miss_t),'lost',TK.outcome)
TK=TK[(TK.date>='2026-12-03')&(TK.date<='2026-12-08')].sort_values('ts').drop_duplicates('ticket').reset_index(drop=True)
print('CBB tickets',len(TK),TK.outcome.value_counts().to_dict(),'by date',TK.date.value_counts().sort_index().to_dict())
ek={}
for k in (1,2,3,5):
    cnt=collections.Counter(); keep=[]
    for r in TK.itertuples():
        ok=all(cnt[g]<k for g in r.games); keep.append(ok)
        if ok:
            for g in r.games: cnt[g]+=1
    rem=TK[~np.array(keep)]
    ek[k]=dict(n=len(TK),removed=len(rem),removed_lost=int((rem.outcome=='lost').sum()),removed_won=int((rem.outcome=='won').sum()),removed_pending=int((rem.outcome=='pending').sum()),
               kept_lost=int(((TK.outcome=='lost')&np.array(keep)).sum()),kept_won=int(((TK.outcome=='won')&np.array(keep)).sum()),removed_stake=float(rem.stake.astype(float).sum()),removed_pnl=float(rem.pnl.astype(float).sum()) if rem.pnl.notna().any() else None)
    print('k',k,ek[k])
# max tickets per game observed
cg=collections.Counter(g for r in TK.itertuples() for g in r.games)
res['e']=ek; res['e_max_tickets_per_game']=dict(sorted(cg.items(),key=lambda x:-x[1])[:10])
print('top tickets per CBB game',res['e_max_tickets_per_game'])
# ticket-level miss structure: how many lost CBB tickets died on how many distinct missed games
ticket_games_missed=U[U.y==0].groupby('ticket').game.nunique()
print('lost placed tickets with a graded CBB miss',len(ticket_games_missed),'median games missed',ticket_games_missed.median())
# game concentration: for each CBB miss game, # of tickets killed
kill=U[U.y==0].groupby('game').ticket.nunique().sort_values(ascending=False)
print('tickets killed per missed CBB game (top):',kill.head(8).to_dict())
res['kills_per_game']=kill.head(12).to_dict()
for k,v in res.items():
    if isinstance(v,dict) and 'name' in v: print(v['name'],'| n',v['n'],'dropped',v['dropped'],'misses',v['misses'],'hits',v['hits'],'| miss_rm %.1f%% hit_rm %.1f%% diff %.3f [%.3f,%.3f] | keep_hit %.3f base %.3f lift %.4f [%.4f,%.4f] p %.3f'%(100*v['miss_removed'],100*v['hit_removed'],v['diff'],v['diff_lo'],v['diff_hi'],v['keep_hit'],v['base_hit'],v['lift'],v['lift_lo'],v['lift_hi'],v['lift_p']),'| drop_hit',v['drop_hit_rate'])
json.dump(res,open('results_L3.json','w'),indent=1,default=float)
U.to_csv('panel_used_graded.csv',index=False)
