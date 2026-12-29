"""MR-37 loss autopsy: placed-ticket legs with served p >= .75, graded; misses by sport/market/role/gap/scratch; what each fix would remove. Read-only."""
import sys, os, json, glob, re, datetime, collections, unicodedata
import numpy as np, pandas as pd
R0='/workspace/master-betting/'; sys.path.insert(0,R0); sys.path.insert(0,R0+'research/model_continuous/nba_dud_mixture_2026-12-04')
from boxlib import box as nba_box, stats as nba_stats
from models.grade_evidence import matched_rows, explicit_dnp
def nm(s): return ' '.join(unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().replace('.','').replace("'",'').split())
F1=json.load(open('results_fix1.json'))['primary_cal_gap_onerung']['fit']; G1,W1=F1['g'],F1['w']
D2=json.load(open('results_fix2a.json'))['fit']['FINAL_2023-25']['delta80']
# results
res={}
for k,v in json.load(open(R0+'research/calibration/market_results_cache.json')).items(): res[k]=v['result']
for l in open(R0+'research/forward_tracker/results.jsonl'):
    r=json.loads(l); res[r['ticker']]=r['result']
missed_reg=set()
for l in open(R0+'data/real_kalshi_combos.jsonl'):
    r=json.loads(l)
    if r.get('event')=='missed_legs_final_regrade':
        for m in r.get('missed_legs_final',[]): missed_reg.add((m['ticker'],m.get('side') or 'yes'))
# predictions: (date,name)->(event_id, mean points)
pred={}
for lg in ['nba','nhl']:
    for f in sorted(glob.glob(R0+f'data/predictions/{lg}_2026-1*.json')):
        d=json.load(open(f)); dt=d.get('date') or re.search(r'(\d{4}-\d\d-\d\d)',f).group(1)
        for k,v in d['players'].items():
            m=v.get('markets',{}).get('player_points') or {}
            pred.setdefault((lg,re.search(r'(\d{4}-\d\d-\d\d)',f).group(1),nm(v.get('display',k))),[]).append((str(v['event_id']),m.get('mean')))
def pred_lookup(lg,date,name):
    L=pred.get((lg,date,nm(name)),[]); 
    if not L: return None,None
    ev=collections.Counter(e for e,_ in L).most_common(1)[0][0]; ms=[m for _,m in L if m is not None]
    return ev,(float(np.median(ms)) if ms else None)
MON={'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}
def tdate(t):
    m=re.search(r'-(\d\d)([A-Z]{3})(\d\d)',t); 
    return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{m.group(3)}' if m else None
def nhl_box(e):
    f=R0+f'data/raw/grading/espn_nhl_{e}.json'
    if os.path.exists(f):
        b=json.load(open(f)); return b if b.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed') else None
def scratch_status(lg,ev,name):
    if ev is None: return 'unknown(no event map)'
    if lg=='nba':
        b=nba_box(ev); 
        if b is None: return 'unknown(no box)'
        s,_=nba_stats(b,name); return {'ok':'played','dnp':'SCRATCH','min0':'SCRATCH','nomatch':'SCRATCH?(not in box)'}.get(s,s)
    b=nhl_box(ev)
    if b is None: return 'unknown(NHL ids not ESPN; no box map)'
    rows=matched_rows(b,'nhl',name)
    if not rows: return 'SCRATCH?(not in box)'
    if explicit_dnp(b,'nhl',name): return 'SCRATCH'
    return 'played'
legs=[]; nfiles=0
for f in sorted(glob.glob(R0+'data/real_bets/*receipt*.json')):
    try: d=json.load(open(f))
    except Exception: continue
    if not isinstance(d,dict) or not isinstance(d.get('legs'),list): continue
    placed=bool(d.get('placed')) or str(d.get('event','')).startswith('accept_fill')
    if not placed: continue
    nfiles+=1
    fl=d.get('model_floor') or (d.get('floor_test')/100 if d.get('floor_test') else None) or .75
    for l in d['legs']:
        if not isinstance(l,dict) or 'ticker' not in l: continue
        t=l['ticker']; side=l.get('side') or 'yes'
        ps=[l.get(k) for k in ('p_adj','cal_p','model_p')]; ps=[float(x) for x in ps if x is not None]
        if not ps: continue
        p=ps[0]
        ask=None
        for k in ('side_ask','ask'):   # side-specific; ask_at_place/yes_ask_at_place/live_ask are the YES ask (bug fixed 2026-12-08: NO legs were using it)
            if l.get(k) is not None: ask=float(l[k]); break
        if ask is None and side=='yes':
            for k in ('ask_at_place','live_ask'):
                if l.get(k) is not None: ask=float(l[k]); break
        legs.append(dict(t=t,side=side,p=p,mp=l.get('model_p'),ask=ask,floor=float(fl),f=os.path.basename(f),leg=l.get('leg'),line=l.get('line')))
L=pd.DataFrame(legs); print('placed receipts',nfiles,'leg instances',len(L))
L['pre']=L.p; 
def sport(t): return 'nba' if t.startswith('KXNBA') else 'nhl' if t.startswith('KXNHL') else 'cbb' if t.startswith('KXNCAAMB') else 'nfl' if t.startswith('KXNFL') else 'other'
L['sport']=L.t.map(sport); L['mkt']=L.t.str.split('-').str[0]
L['inst']=1
G=L.groupby(['t','side'],as_index=False).agg(p=('p','mean'),mp=('mp','first'),ask=('ask','mean'),floor=('floor','min'),inst=('inst','sum'),leg=('leg','first'),sport=('sport','first'),mkt=('mkt','first'))
def grade(r):
    x=res.get(r.t)
    if x in('yes','no'): return float(x==r.side)
    if (r.t,r.side) in missed_reg: return 0.0
    return np.nan
G['y']=G.apply(grade,axis=1)
U=G[G.p>=.75].copy(); out=dict(placed_receipt_files=nfiles,leg_instances=int(len(L)),distinct_legs=int(len(G)),used_distinct=int(len(U)),used_ungraded=int(U.y.isna().sum()))
U=U[U.y.notna()].copy(); U['date']=U.t.map(tdate)
# role + scratch for NBA/NHL points player legs
ev=[];mu=[]
for r in U.itertuples():
    if r.mkt in('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS'):
        e,m=pred_lookup('nba' if r.sport=='nba' else 'nhl',r.date,r.leg); ev.append(e); mu.append(m if r.mkt=='KXNBAPTS' else None)
    else: ev.append(None); mu.append(None)
U['ev']=ev; U['mu']=mu
U['role']=np.where(U.mkt=='KXNBAPTS',np.where(U.mu.isna(),'unknown',np.where(U.mu<15,'role(<15)','star(>=15)')),'n/a')
sc=[]
for r in U.itertuples():
    if r.mkt in('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS') and r.y==0.0:
        lg='nba' if r.sport=='nba' else 'nhl'; e=r.ev if r.ev else pred_lookup(lg,r.date,r.leg)[0]
        sc.append(scratch_status(lg,e,r.leg))
    elif r.mkt in('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS'): sc.append('(hit)')
    else: sc.append('n/a (team market)')
U['scratch']=sc
U['gap']=U.mp.astype(float)-U.ask
U['gapbin']=pd.cut(U.gap,[-9,0,.04,.08,9],labels=['<0','0-.04','.04-.08','>=.08']).astype(str).replace('nan','no ask')
# fixes' removal
cal=U.p.values; ask=U.ask.values
g1=(cal-ask)>=G1-1e-12; p1=np.where(np.isfinite(ask)&g1,ask+W1*(cal-ask),cal); U['p_fix1']=p1; U['rm1']=p1<U.floor.values-1e-12
U['rm2']=((U.mkt=='KXNBAPTS')&(U.side=='yes')&(U.role=='role(<15)')&(U.p+D2<U.floor.values-1e-12))
U['rm_any']=U.rm1|U.rm2
out['fix1_params']=dict(g=G1,w=W1); out['fix2_delta']=D2
out['n_used_graded']=int(len(U)); out['hit']=float(U.y.mean()); out['mean_p']=float(U.p.mean()); out['n_missed']=int((U.y==0).sum())
def tab(by):
    t=(U[U.y==0] if by=='scratch' else U).groupby(by).apply(lambda d:pd.Series(dict(n=len(d),missed=int((d.y==0).sum()),hit=round(d.y.mean(),3),mean_p=round(d.p.mean(),3),gap_pp=round((d.y.mean()-d.p.mean())*100,1))),include_groups=False)
    return t
for by in ['sport','mkt','role','gapbin','scratch']:
    print('\n== by',by); print(tab(by).to_string()); out['by_'+by]=tab(by).reset_index().to_dict('records')
M=U[U.y==0]; H=U[U.y==1]
for k in ['rm1','rm2','rm_any']:
    out[k]=dict(missed_removed=int(M[k].sum()),missed_total=int(len(M)),share_missed_removed=float(M[k].mean()),hit_removed=int(H[k].sum()),hit_total=int(len(H)),share_hit_removed=float(H[k].mean()),
                removed_hit_rate=float(U[U[k]].y.mean()) if U[k].sum() else None)
    print(k,out[k])
# NBA points served-p role gap (receipts, p_adj path)
X=U[(U.mkt=='KXNBAPTS')&(U.side=='yes')]
out['nba_pts_yes_served']={g:dict(n=int(len(d)),hit=float(d.y.mean()),p=float(d.p.mean()),gap_pp=float((d.y.mean()-d.p.mean())*100),mp=float(d.mp.astype(float).mean()),mp_gap_pp=float((d.y.mean()-d.mp.astype(float).mean())*100)) for g,d in X.groupby('role')}
print(json.dumps(out['nba_pts_yes_served'],indent=1))
# by date totals
print(U.groupby('date').apply(lambda d:pd.Series(dict(n=len(d),missed=int((d.y==0).sum()))),include_groups=False).T.to_string())
json.dump(out,open('results_autopsy.json','w'),indent=1,default=float)
U.drop(columns=['leg']).to_csv('autopsy_used_legs.csv',index=False)
M2=M[['t','side','p','ask','mp','role','scratch','gapbin','rm1','rm2']].sort_values('p',ascending=False); M2.to_csv('autopsy_missed_legs.csv',index=False)
# served-p minus ask (Fix 1's own gap definition), hit - served p
U['pgap']=U.p-U.ask
U['pgapbin']=pd.cut(U.pgap,[-9,0,.05,.10,9],labels=['<0','0-.05','.05-.10','>=.10']).astype(str).replace('nan','no ask')
for by in [['pgapbin'],['sport','pgapbin']]:
    t=U.groupby(by).apply(lambda d:pd.Series(dict(n=len(d),missed=int((d.y==0).sum()),hit=round(d.y.mean(),3),mean_p=round(d.p.mean(),3),gap_pp=round((d.y.mean()-d.p.mean())*100,1))),include_groups=False)
    print('\n== hit - served p by served-p minus ask',by); print(t.to_string()); out['by_'+'_'.join(by)]=t.reset_index().to_dict('records')
json.dump(out,open('results_autopsy.json','w'),indent=1,default=float)
