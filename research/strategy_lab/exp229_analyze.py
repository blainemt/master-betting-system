"""Exp 228 analysis per exp228_SPEC_scout238_backoos.md (locked). Paper, read-only."""
import json, os, datetime, collections, numpy as np
H=os.path.dirname(os.path.abspath(__file__)); D=os.path.join(H,'exp228_data')
PT=datetime.timezone(datetime.timedelta(hours=-8))
legs=json.load(open(os.path.join(D,'neartip_snapshots.json')))['legs']
res={}; errs=0
for l in open(os.path.join(D,'event_results.jsonl')):
    r=json.loads(l)
    if 'error' in r: errs+=1; continue
    res.update(r['markets'])
rows=[]; excl=collections.Counter()
for r in legs:
    for s,b,a in (('yes',r['yes_bid'],r['yes_ask']),('no',r['no_bid'],r['no_ask'])):
        if b is None or a is None or not (0<b<a<1) or (a+b)/2<0.75: continue
        m=res.get(r['ticker'])
        if m is None: excl['no_result_row']+=1; continue
        if m['result'] not in ('yes','no'): excl['result_'+str(m['result'])]+=1; continue
        ev=r['kalshi_event']; game=r['league']+'|'+ev.split('-',1)[1]
        date=datetime.datetime.fromisoformat(r['start_utc']).astimezone(PT).date().isoformat()
        rows.append(dict(y=1.0 if m['result']==s else 0.0,b=b,a=a,mid=(a+b)/2,sp=round(100*(a-b)),lg=r['league'],se=r['series'],game=game,date=date))
print('event fetch errors',errs,'excluded',dict(excl),'rows',len(rows))
rng=np.random.default_rng(228); B=2000
def boot(v,key,f):
    g=collections.defaultdict(list)
    for x in v: g[x[key]].append(x)
    ks=list(g); out=[]
    for _ in range(B):
        idx=rng.integers(0,len(ks),len(ks)); s=[x for i in idx for x in g[ks[i]]]
        out.append(f(s))
    return [round(float(np.percentile(out,2.5)),2),round(float(np.percentile(out,97.5)),2)]
hm=lambda v: 100*np.mean([x['y']-x['mid'] for x in v])
ea=lambda v: 100*np.mean([x['y']-x['a']-0.07*x['a']*(1-x['a']) for x in v])
def rep(v,label,ci=True):
    if len(v)<40: return dict(label=label,n=len(v),note='too few')
    y=np.mean([x['y'] for x in v]); b=np.mean([x['b'] for x in v]); a=np.mean([x['a'] for x in v])
    o=dict(label=label,n=len(v),games=len({x['game'] for x in v}),dates=len({x['date'] for x in v}),hit=round(100*y,2),bid=round(100*b,2),mid=round(100*(a+b)/2,2),ask=round(100*a,2),
        hit_mid=round(hm(v),2),pos=round((y-b)/max(1e-9,a-b),2),e_ask_fee=round(ea(v),2))
    if ci:
        o['hit_mid_ci_game']=boot(v,'game',hm); o['e_ci_game']=boot(v,'game',ea)
        o['hit_mid_ci_date']=boot(v,'date',hm); o['e_ci_date']=boot(v,'date',ea)
    print(json.dumps(o)); return o
R={}; cells=0
W=[x for x in rows if x['sp']>=3]; Tt=[x for x in rows if x['sp']<=2]
R['WIDE']=rep(W,'WIDE >=3c'); R['TIGHT']=rep(Tt,'TIGHT 1-2c'); cells+=4
for lo,hi,lab in [(1,1,'1c'),(2,2,'2c'),(3,4,'3-4c'),(5,99,'>=5c')]:
    R['sp_'+lab]=rep([x for x in rows if lo<=x['sp']<=hi],'spread '+lab); cells+=1
for lo,hi in [(0.75,0.85),(0.85,0.93),(0.93,1.0)]:
    for nm,cond in (('tight',lambda x:x['sp']<=2),('wide',lambda x:x['sp']>=3)):
        k=f'mid{lo:.2f}-{hi:.2f}_{nm}'; R[k]=rep([x for x in rows if lo<=x['mid']<hi and cond(x)],k); cells+=1
for lg in sorted({x['lg'] for x in rows}):
    for nm,cond in (('tight',lambda x:x['sp']<=2),('wide',lambda x:x['sp']>=3)):
        k=f'{lg}_{nm}'; R[k]=rep([x for x in rows if x['lg']==lg and cond(x)],k); cells+=1
days=sorted({x['date'] for x in rows}); h=len(days)//2
R['halves']=dict(first=[days[0],days[h-1]],second=[days[h],days[-1]])
R['WIDE_h1']=rep([x for x in W if x['date']<days[h]],'WIDE first half'); R['WIDE_h2']=rep([x for x in W if x['date']>=days[h]],'WIDE second half')
R['TIGHT_h1']=rep([x for x in Tt if x['date']<days[h]],'TIGHT first half',False); R['TIGHT_h2']=rep([x for x in Tt if x['date']>=days[h]],'TIGHT second half',False)
cells+=2
# by series, wide only (descriptive)
R['series_wide']={s:rep([x for x in W if x['se']==s],'wide '+s,False) for s in sorted({x['se'] for x in W})}
w=R['WIDE']; t=R['TIGHT']
if w['hit_mid']<0.3: v='KILLED'
elif w['hit_mid']>=0.8 and w['hit_mid_ci_game'][0]>0 and abs(t['hit_mid'])<=0.7 and R['WIDE_h1']['hit_mid']>0 and R['WIDE_h2']['hit_mid']>0: v='REPLICATES'
else: v='INCONCLUSIVE'
R['verdict']=v; R['bet_lead']=bool(w['e_ci_game'][0]>0 and w['e_ci_date'][0]>0)
R['m_cells']=cells; R['n_rows']=len(rows); R['excluded']=dict(excl); R['fetch_errors']=errs
json.dump(R,open(os.path.join(H,'exp228_results.json'),'w'),indent=1)
print('VERDICT',v,'bet_lead',R['bet_lead'],'m_cells',cells)
