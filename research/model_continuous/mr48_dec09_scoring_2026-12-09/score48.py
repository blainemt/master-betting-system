#!/usr/bin/env python3
"""MR-48: Dec 9 exposed scoring. Follows PREREG.md. Read-only on pools; outcomes from raw/ Kalshi responses."""
import json, glob, copy, math, sys, collections, csv
import numpy as np
from scipy.stats import norm
ROOT='/workspace/master-betting'; HP=ROOT+'/research/live_snipe/dec09_hp/'; MY=ROOT+'/research/model_continuous/mr48_dec09_scoring_2026-12-09/'
sys.path.insert(0,ROOT); sys.dont_write_bytecode=True
from research.cbb import market_anchor as MA
SEED=20261203; B=2000
# ---------- outcomes
RES={}
for f in glob.glob(MY+'raw/events/*.json'):
    for m in json.load(open(f))['markets']:
        RES[m['ticker']]=dict(status=m['status'],result=m['result'],exp=m.get('expiration_value'))
LEG={}
for f in glob.glob(MY+'raw/legs/*.json'):
    m=json.load(open(f))['market']; LEG[m['ticker']]=dict(status=m['status'],result=m['result'],exp=m.get('expiration_value'),strike=m.get('floor_strike'))
for t,v in LEG.items():
    assert RES[t]['result']==v['result'] and RES[t]['status']==v['status'],t
def yof(t,side):
    r=RES.get(t)
    if not r or r['status'] not in ('finalized','settled') or r['result'] not in ('yes','no'): return None
    return int(r['result']==side)
fee=lambda a,y: y-a-0.07*a*(1-a)
# ---------- bootstrap (game-clustered, leg-weighted ratio of sums)
def boot(vals,games,seed=SEED):
    v=np.asarray(vals,float); gs=sorted(set(games)); 
    if len(gs)<3: return None
    gi={g:i for i,g in enumerate(gs)}; k=np.array([gi[g] for g in games])
    S=np.bincount(k,weights=v,minlength=len(gs)); N=np.bincount(k,minlength=len(gs)).astype(float)
    r=np.random.default_rng(seed); idx=r.integers(0,len(gs),(B,len(gs)))
    m=S[idx].sum(1)/N[idx].sum(1)
    return [round(float(np.percentile(m,2.5)),4),round(float(np.percentile(m,97.5)),4)]
def fam_row(name,rows):
    rows=[r for r in rows if r['y'] is not None]
    n=len(rows)
    if n==0: return dict(family=name,n=0)
    g=[r['game'] for r in rows]; y=np.array([r['y'] for r in rows],float); a=np.array([r['ask'] for r in rows],float)
    o=dict(family=name,n=n,games=len(set(g)),hits=int(y.sum()),hit=round(float(y.mean()),4),ask=round(float(a.mean()),4))
    d=y-a; o['hit_minus_ask']=round(float(d.mean()),4); o['hit_minus_ask_ci']=boot(d,g)
    f=np.array([fee(r['ask'],r['y']) for r in rows]); o['fee_ret']=round(float(f.mean()),4); o['fee_ret_ci']=boot(f,g)
    for key in ('model_p','p_cal'):
        rr=[r for r in rows if r.get(key) is not None]
        if rr:
            gg=[r['game'] for r in rr]; yy=np.array([r['y'] for r in rr],float); pp=np.array([r[key] for r in rr],float); aa=np.array([r['ask'] for r in rr],float)
            o['n_'+key]=len(rr); o['mean_'+key]=round(float(pp.mean()),4)
            o['hit_minus_'+key]=round(float((yy-pp).mean()),4); o['hit_minus_%s_ci'%key]=boot(yy-pp,gg)
            br=(pp-yy)**2-(aa-yy)**2; o['brier_%s_minus_ask'%key]=round(float(br.mean()),4); o['brier_%s_minus_ask_ci'%key]=boot(br,gg)
    return o
# ---------- pools
C=json.load(open(HP+'cbbpool.json')); F=json.load(open(HP+'fw_pool.json')); GG=json.load(open(HP+'fw_pool_g.json')); P=json.load(open(HP+'placed_DEC09A.json'))
Ca=copy.deepcopy(C); astats=MA.apply(Ca)
CB={}  # (ticker,bet_side)-> original row ; CA anchored row
for c in C: CB.setdefault((c['t'],c['bet_side']),c)
CAm={}
for c in Ca: CAm.setdefault((c['t'],c['bet_side']),c)
LN=MA.implied_lines(C)
def game_of(t): return t.split('-')[1]
def fam_of(c,side):
    mk=c.get('mkt'); 
    if mk=='SPREAD' and side=='no':
        ln=LN.get(str(c['game']),{}); hs=c.get('book_home_spread'); 
        if hs is not None: line=-hs if c['side']=='home' else hs  # named team's expected margin
        elif ln.get('home_margin') is not None: line=ln['home_margin'] if c['side']=='home' else -ln['home_margin']
        else: return 'NCAAB spread NO (no line)'
        return 'NCAAB favorite-by-X NO' if line>0 else 'NCAAB dog/pick-by-X NO'
    if mk=='TOTAL' and side=='yes': return 'NCAAB total over (YES)'
    if mk=='TOTAL' and side=='no': return 'NCAAB total under (NO)'
    return 'NCAAB other (ML, spread YES)'
def farflag(c,side):
    if c.get('mkt')!='SPREAD' or side!='no': return False
    hs=c.get('book_home_spread'); 
    if hs is None: return False
    S=abs(hs); return (c['X']-S)>=15
def rowof(t,side,ask,mp,pc,src):
    c=CB.get((t,side)); a=CAm.get((t,side))
    r=dict(t=t,side=side,game=game_of(t),ask=ask,model_p=mp,p_cal=pc,y=yof(t,side),src=src)
    if c: r['fam']=fam_of(c,side); r['far']=farflag(c,side); r['raw_model_p']=c.get('model_p'); r['p_cal_pool']=c.get('p_cal'); r['p_anch_pool']=a.get('p_cal') if a else None; r['kind']=c.get('kind'); r['mkt']=c.get('mkt')
    return r
# S1
S1=[]
for l in P['legs']:
    r=rowof(l['ticker'],l['side'],l['side_ask'],l['model_p'],l['p_cal'],'S1')
    r['p_cal_preanchor_rec']=l['p_cal_preanchor']; r['anchored_flag']=l['cal_mkt_anchored']; r['bid']=l['side_bid']; S1.append(r)
assert [l['t'] for l in GG['legs']]==[l['ticker'] for l in P['legs']] or sorted(l['t'] for l in GG['legs'])==sorted(l['ticker'] for l in P['legs'])
# S2
S2=[]; seen=set()
for l in F['legs']:
    k=(l['t'],l['side'])
    if k in seen: continue
    seen.add(k); S2.append(rowof(l['t'],l['side'],l['ask'],l['pre'],l['p_cal'],'S2'))
g_ok={l['t'] for l in GG['legs']}
for r in S2: r['gate09']=r['t'] in g_ok
# S3
S3=[]
for (t,side),c in CB.items():
    S3.append(rowof(t,side,c['ask'],c.get('model_p'),c.get('p_cal'),'S3'))
unfin={'S1':sum(1 for r in S1 if r['y'] is None),'S2':sum(1 for r in S2 if r['y'] is None),'S3':sum(1 for r in S3 if r['y'] is None)}
OUT=dict(fetched_at=open(MY+'raw/fetched_at.txt').read(),anchor_apply_stats=astats,n=dict(S1=len(S1),S2=len(S2),S3=len(S3)),unfinalized=unfin,
         pool_raw_rows=len(C),pool_tickers=len({c['t'] for c in C}),pool_ticker_sides=len(CB))
# per-leg S1
OUT['S1_legs']=[dict(ticker=r['t'],side=r['side'],ask=r['ask'],bid=r['bid'],recorded_model_p=r['model_p'],p_cal_preanchor=r['p_cal_preanchor_rec'],anchored=r['anchored_flag'],raw_model_p=r['raw_model_p'],
    result=RES[r['t']]['result'],exp=RES[r['t']]['exp'],y=r['y'],hit_minus_ask=round(r['y']-r['ask'],4),fee_adj=round(fee(r['ask'],r['y']),4),family=r['fam'],far=r['far']) for r in S1]
# families
def fams(rows,label):
    out=[]; names=['NCAAB favorite-by-X NO','NCAAB dog/pick-by-X NO','NCAAB spread NO (no line)','NCAAB total over (YES)','NCAAB total under (NO)','NCAAB other (ML, spread YES)']
    for nm in names:
        rr=[r for r in rows if r.get('fam')==nm]
        if rr: out.append(fam_row(nm,rr))
    out.append(fam_row('far blowout NO (X-|DK S|>=15)',[r for r in rows if r.get('far')]))
    out.append(fam_row('ALL '+label,rows))
    return out
OUT['S1_fam']=fams(S1,'S1 DEC09A')
OUT['S2_fam']=fams(S2,'S2 GATE3 pool (33)')
S2rej=[r for r in S2 if not r['gate09']]; OUT['S2_rej']=[fam_row('S2 minus S1 (gate09-rejected)',S2rej),fam_row('S2 spread NO only, gate09-rejected',[r for r in S2rej if r['side']=='no'])]
band=lambda r:0.85<=r['ask']<0.95
OUT['S3_band_fam']=fams([r for r in S3 if band(r)],'S3 ask in [.85,.95)')
OUT['S3_all_fam']=fams(S3,'S3 all rows')
# S3 by kind/side in band; and anchored-p versions
def anch_rows(rows):
    return [dict(r,p_cal=r['p_anch_pool']) for r in rows if r['p_anch_pool'] is not None]
OUT['S3_band_anchored']=fams(anch_rows([r for r in S3 if band(r)]),'S3 band, p_cal := MA.apply anchored')
# ticket-level
asks=[l['ask'] for l in S1]; mps=[l['model_p'] for l in S1]
OUT['ticket']=dict(prod_ask=float(np.prod(asks)),prod_recorded_p=float(np.prod(mps)),filled_mult=P['filled_allin_mult'],fill_yes_price=P['fill_yes_price'],stake=P['stake_allin'],payout=P['payout'],
   hits=sum(r['y'] for r in S1),n=len(S1))
# ---------- counterfactual sd
ORIG_SD=MA._PARAMS['spread']['sd']
def cf_pool(sd):
    MA._PARAMS['spread']['sd']=sd
    try:
        Cx=copy.deepcopy(C); MA.apply(Cx)
    finally: MA._PARAMS['spread']['sd']=ORIG_SD
    return {(c['t'],c['bet_side']):c for c in Cx}
CF={sd:cf_pool(sd) for sd in (ORIG_SD,12.0,12.5)}
repro=[]
for l in F['legs']:
    c=CF[ORIG_SD].get((l['t'],l['side']))
    repro.append(dict(t=l['t'],pre=l['pre'],mine=c['p_cal'],diff=round(c['p_cal']-l['pre'],5)))
OUT['repro_fw_pool']=dict(max_abs_diff=max(abs(r['diff']) for r in repro),n=len(repro),over_0p002=[r for r in repro if abs(r['diff'])>0.002])
def gate09_cf(sd):
    keep=[]; G=collections.defaultdict(list); drops=collections.Counter()
    for l in F['legs']:
        c=CF[sd][(l['t'],l['side'])]; pre=c['p_cal']; ask=l['ask']
        if not (0.85<=ask<0.95): drops['ask band']+=1; continue
        if pre<=ask: drops['p<=ask']+=1; continue
        if pre>ask+0.05: drops['gap veto']+=1; continue
        if l['lg']=='cbb' and l['total'] and (l['side']=='yes' or not l.get('under')): continue
        G[tuple(l['lad'])].append((l,pre))
    k=[max(v,key=lambda x:(x[1],x[0]['ask'])) for v in G.values()]
    pg=collections.Counter(); out=[]
    for l,pre in sorted(k,key=lambda x:x[0]['ask']):
        if pg[l['game']]>=2: continue
        pg[l['game']]+=1; out.append((l['t'].split('-',1)[1],l['ask'],round(pre,4)))
    return out
OUT['cf_gate09']={}
for sd in CF:
    adm=gate09_cf(sd)
    OUT['cf_gate09'][str(sd)]=dict(admitted=adm,n=len(adm),recorded_7_all_still_admitted=all(any(a[0]==l['ticker'].split('-',1)[1] for a in adm) for l in P['legs']))
    # per S1 leg p'
OUT['cf_S1']=[]
for l in P['legs']:
    k=(l['ticker'],l['side']); d=dict(t=l['ticker'].split('-',1)[1],ask=l['side_ask'],recorded=l['model_p'],y=yof(*k))
    for sd in CF:
        c=CF[sd][k]; d['p_sd_%s'%sd]=round(c['p_cal'],4); d['pass_sd_%s'%sd]=bool(0.85<=l['side_ask']<0.95 and l['side_ask']<c['p_cal']<=l['side_ask']+0.05)
    OUT['cf_S1'].append(d)
# MARQ50 closed form
mq=CB[('KXNCAAMBSPREAD-26DEC09UNHMARQ-MARQ50','no')]; ln=LN[str(mq['game'])]
line=ln['home_margin']  # home = Marquette
X=mq['X']; 
def anch(sd,line=line,X=X): return 1-float(norm.sf((math.floor(X)+.5-line)/sd)) 
sd_need=(X-line)/norm.ppf(0.89)
OUT['MARQ50']=dict(line=line,line_src=ln['src_margin'],X=X,dk_home_spread=mq['book_home_spread'],ask=0.89,margin=51,
   p_sd=dict((str(s),round(anch(s),4)) for s in (11.1734,12.0,12.5,13.0,13.38)),sd_where_p_equals_ask=round(float(sd_need),3),
   z_actual_under_sd=dict((str(s),round((51-0.5-line)/s,3)) for s in (11.1734,12.0,13.38)),
   p_loss_under_sd=dict((str(s),round(float(norm.sf((49.5-line)/s)),4)) for s in (11.1734,12.0,13.38)),
   p_pre_anchor=mq['p_cal'],raw=mq['model_p'])
json.dump(OUT,open(MY+'results.json','w'),indent=1,default=str)
json.dump(dict(S1=S1,S2=S2,S3=S3),open(MY+'legs_scored.json','w'),default=str)
print(json.dumps({k:OUT[k] for k in ['fetched_at','n','unfinalized','anchor_apply_stats','ticket','repro_fw_pool','cf_gate09','MARQ50']},indent=1,default=str))
for r in OUT['S1_legs']: print(r)
for k in ['S1_fam','S2_fam','S2_rej','S3_band_fam','S3_all_fam','S3_band_anchored']:
    print('==',k)
    for r in OUT[k]: print(json.dumps(r))
for r in OUT['cf_S1']: print(r)
