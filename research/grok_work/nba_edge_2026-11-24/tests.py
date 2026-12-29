"""All preregistered cells (PREREG.md §6–7 + Amendment 1) in ONE BH family. Read-only on b_bets.parquet + k_legs.parquet."""
import pandas as pd, numpy as np, json
from scipy import stats
rng=np.random.default_rng(11)
fee=lambda p: np.ceil(0.07*p*(1-p)*100-1e-9)/100
def prep(d,slip=0.0):
    a=np.clip(d.ask.values+slip,0.01,0.99); f=fee(a); cost=a+f; pnl=np.where(d.y.values==1,1-cost,-cost)
    return pnl,cost
def cstats(d,slip=0.0,boot=False):
    if len(d)==0: return dict(n=0,games=0)
    pnl,cost=prep(d,slip); g=d.game.values
    df=pd.DataFrame(dict(g=g,p=pnl,c=cost)).groupby('g').sum()
    G=len(df); N=len(d); roi=df.p.sum()/df.c.sum()
    # cluster-robust ratio t: residual per game
    r=df.p-roi*df.c; se=np.sqrt((r**2).sum()*G/(G-1))/df.c.sum() if G>1 else np.nan
    t=roi/se if se and se>0 else np.nan; p=1-stats.t.cdf(t,G-1) if G>1 and not np.isnan(t) else np.nan
    out=dict(n=N,games=G,hit=round(float(d.y.mean()),4),ask=round(float(d.ask.mean()),4),roi=round(float(roi),4),p=float(p) if p==p else None)
    if boot and G>1:
        P,C=df.p.values,df.c.values; bs=[]
        for _ in range(2000):
            i=rng.integers(0,G,G); bs.append(P[i].sum()/C[i].sum())
        out['ci90']=[round(float(x),4) for x in np.percentile(bs,[5,95])]
    return out
# ---------- data
import os
b=pd.read_parquet(os.environ.get('BIN','b_bets.parquet')); b['game']=b.eid.astype(str); b['src']='B'
k=pd.read_parquet('/workspace/master-betting/research/mass_search/data/k_legs.parquet'); k=k[k.league=='nba'].copy()
k['split']=np.where(k.day<='2026-11-15','disc',np.where(k.day<='2026-11-19','val','hold')); k['src']='A'
cells=[]   # (name, dataset, mask-function)
def add(name,ds,fn): cells.append((name,ds,fn))
P=lambda d: d.kind=='prop'
KINDS=['prop','spread','total']; SIDES=['yes','no']
bands=[(.02,.10),(.10,.20),(.20,.35),(.35,.50),(.50,.65),(.65,.80),(.80,.90),(.90,.981)]
for kd in KINDS:
    for s in SIDES:
        for lo,hi in bands: add(f'd:band[{lo},{hi})|{kd}|{s}','B',lambda d,kd=kd,s=s,lo=lo,hi=hi:(d.kind==kd)&(d.side==s)&(d.ask>=lo)&(d.ask<hi))
        add(f'd:yes_ask_in[.80,.97]|{kd}|{s}','B',lambda d,kd=kd,s=s:(d.kind==kd)&(d.side==s)&(d.yes_ask>=.80)&(d.yes_ask<=.97))
for s in SIDES:
    add(f'a:late_teammate_out_stale_quote|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.late_teammate_out_stale==1))
    add(f'a:late_self_downgrade|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.late_self_downgrade==1))
    for lab,fn in [('0',lambda d:d.n_out_sig==0),('>=1',lambda d:d.n_out_sig>=1),('>=2',lambda d:d.n_out_sig>=2)]:
        add(f'b:n_out_sig{lab}|prop|{s}','B',lambda d,s=s,fn=fn:P(d)&(d.side==s)&fn(d))
    for se in ['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA']:
        add(f'b:n_out_sig>=1|{se}|{s}','B',lambda d,s=s,se=se:(d.series==se)&(d.side==s)&(d.n_out_sig>=1))
        add(f'base:series|{se}|{s}','B',lambda d,s=s,se=se:(d.series==se)&(d.side==s))
    for kd in ['prop','spread']:
        for lab,fn in [('b2b',lambda d:d.rest==0),('opp_b2b',lambda d:d.opp_rest==0),('rest_adv>=1',lambda d:(d.rest-d.opp_rest)>=1),
                       ('rest_disadv>=1',lambda d:(d.rest-d.opp_rest)<=-1),('3in4',lambda d:d.three_in_four==1),
                       ('lose_streak>=3',lambda d:d.lose_streak>=3),('win_streak>=3',lambda d:d.win_streak>=3),('revenge',lambda d:d.revenge==1),
                       ('public_team',lambda d:d.team.isin(['LAL','GSW','BOS','NYK','PHI'])),('home',lambda d:d.is_home==1),('away',lambda d:d.is_home==0)]:
            add(f'{"c" if lab in ("b2b","opp_b2b","rest_adv>=1","rest_disadv>=1","3in4") else "x"}:{lab}|{kd}|{s}','B',lambda d,s=s,kd=kd,fn=fn:(d.kind==kd)&(d.side==s)&fn(d))
    for kd in KINDS:
        add(f'x:division_game|{kd}|{s}','B',lambda d,s=s,kd=kd:(d.kind==kd)&(d.side==s)&(d.division_game==1))
        for lab,fn in [('steam>=+3c',lambda d:d.move>=.03),('drift<=-3c',lambda d:d.move<=-.03),('flat|<1c|',lambda d:d.move.abs()<.01)]:
            add(f'f:{lab}|{kd}|{s}','B',lambda d,s=s,kd=kd,fn=fn:(d.kind==kd)&(d.side==s)&fn(d))
        add(f'x:quote_unchanged>=120m|{kd}|{s}','B',lambda d,s=s,kd=kd:(d.kind==kd)&(d.side==s)&(d.quote_stale_min>=120))
        add(f'x:quote_changed<=30m|{kd}|{s}','B',lambda d,s=s,kd=kd:(d.kind==kd)&(d.side==s)&(d.quote_stale_min<=30))
    for lab,fn in [('>=+3c',lambda d:(d.pin_p-d.ask)>=.03),('>=+6c',lambda d:(d.pin_p-d.ask)>=.06),('<=-3c',lambda d:(d.pin_p-d.ask)<=-.03)]:
        add(f'e:book_gap{lab}|prop|{s}','B',lambda d,s=s,fn=fn:P(d)&(d.side==s)&fn(d))
    RN={9.5,14.5,19.5,24.5,29.5,34.5,39.5}
    add(f'x:round_number_rung(PTS/PRA)|prop|{s}','B',lambda d,s=s:d.series.isin(['KXNBAPTS','KXNBAPRA'])&(d.side==s)&d.floor_strike.isin(RN))
    add(f'x:non_round_rung(PTS/PRA)|prop|{s}','B',lambda d,s=s:d.series.isin(['KXNBAPTS','KXNBAPRA'])&(d.side==s)&~d.floor_strike.isin(RN))
    add(f'x:blowout_spread>=10|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.fav_margin>=10))
    add(f'x:blowout_spread>=10|total|{s}','B',lambda d,s=s:(d.kind=='total')&(d.side==s)&(d.fav_margin>=10))
    add(f'x:star(pts_main>=24.5)&blowout>=10|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.pts_main>=24.5)&(d.fav_margin>=10))
    add(f'x:star(pts_main>=24.5)|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.pts_main>=24.5))
    add(f'x:pace_total>=235|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.game_total>=235))
    add(f'x:pace_total<=222|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.game_total<=222))
    add(f'x:prev_game_hit_same_rung|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.prev_hit==1))
    add(f'x:prev_game_missed_same_rung|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.prev_hit==0))
    add(f'x:thin_book(ask_size<200)|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.ask_size<200))
    add(f'x:deep_book(ask_size>=2000)|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.ask_size>=2000))
    add(f'x:softest_rung|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.rung_rank==0))
    add(f'x:deep_alt_rung>=3|prop|{s}','B',lambda d,s=s:P(d)&(d.side==s)&(d.rung_rank>=3))
    # A (paper legs with model)
    for lab,fn in [('model-ask>=+5c',lambda d:(d.model_p-d.ask)>=.05),('model-ask>=+10c',lambda d:(d.model_p-d.ask)>=.10),('model-ask<=-5c',lambda d:(d.model_p-d.ask)<=-.05)]:
        add(f'calib:{lab}|prop|{s}','A',lambda d,s=s,fn=fn:(d.side==s)&fn(d))
    for st in ['Questionable','Probable','Day-To-Day']:
        add(f'a:self_injury={st}|prop|{s}','A',lambda d,s=s,st=st:(d.side==s)&(d.injury==st))
    add(f'x:proj_min<24(bench)|prop|{s}','A',lambda d,s=s:(d.side==s)&(d.proj_min<24))
    add(f'x:proj_min>=34(heavy)|prop|{s}','A',lambda d,s=s:(d.side==s)&(d.proj_min>=34))
    add(f'x:blowout_high_flag|prop|{s}','A',lambda d,s=s:(d.side==s)&(d.blowout_high==True))
    add(f'x:quote_age>=45m|prop|{s}','A',lambda d,s=s:(d.side==s)&(d.quote_age_min>=45))
rows=[]
for name,ds,fn in cells:
    d=b if ds=='B' else k
    m=fn(d).fillna(False).astype(bool); s=d[m]
    D=s[s.split=='disc']; r=dict(cell=name,data=ds,family=name.split(':')[0])
    sd=cstats(D)
    if sd['n']<100 or sd['games']<30: r.update(status='skipped_small',disc_n=sd['n'],disc_games=sd['games']); rows.append(r); continue
    r.update(status='tested',**{f'disc_{k_}':v for k_,v in sd.items()})
    r['_val']=s[s.split=='val']; r['_hold']=s[s.split=='hold']; r['_disc']=D
    rows.append(r)
T=[r for r in rows if r['status']=='tested']; m=len(T)
ps=np.array([r['disc_p'] if r['disc_p'] is not None else 1 for r in T]); o=np.argsort(ps); q=np.empty(m)
q[o]=np.minimum.accumulate((ps[o]*m/np.arange(1,m+1))[::-1])[::-1]; q=np.minimum(q,1)
for r,qq in zip(T,q):
    r['disc_q']=float(qq); r['bh_pass']=bool(qq<=0.10)
    # descriptive OOS for every tested cell (val+hold), gating only for BH passers
    sv=cstats(r['_val']); r.update({f'val_{k_}':v for k_,v in sv.items()})
    if r['bh_pass']:
        r['val_pass']=bool(sv['n']>0 and sv['games']>=10 and sv['roi']>0 and sv.get('p') is not None and sv['p']<0.05)
        if r['val_pass']:
            sh=cstats(r['_hold'],boot=True); r.update({f'hold_{k_}':v for k_,v in sh.items()}); r['hold_pass']=bool(sh['n']>0 and sh['roi']>0)
            r['hold_roi_slip1c']=cstats(r['_hold'],slip=0.01)['roi']
        r['disc_ci90']=cstats(r['_disc'],boot=True)['ci90']; r['val_ci90']=cstats(r['_val'],boot=True).get('ci90')
    r['PASS']=bool(r.get('bh_pass') and r.get('val_pass') and r.get('hold_pass'))
for r in rows:
    for x in ['_val','_hold','_disc']: r.pop(x,None)
out=pd.DataFrame(rows); out.to_csv(os.environ.get('COUT','cells_tested.csv'),index=False)
print('cells enumerated',len(rows),'tested',m,'skipped_small',len(rows)-m,'BH passers',int(out.bh_pass.fillna(False).sum()),'val passers',int(out.get('val_pass',pd.Series(dtype=bool)).fillna(False).sum()),'FULL PASS',int(out.PASS.sum()))
pd.set_option('display.width',250); pd.set_option('display.max_columns',30)
cols=['cell','disc_n','disc_games','disc_hit','disc_ask','disc_roi','disc_p','disc_q','val_n','val_games','val_roi','val_p']
print(out[out.status=='tested'].sort_values('disc_p')[cols].head(30).to_string())
print(out[out.bh_pass==True].drop(columns=['data','family','status']).to_string())
