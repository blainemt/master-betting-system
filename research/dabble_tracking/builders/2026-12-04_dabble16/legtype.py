import json,csv,math,glob,collections
L=list(csv.DictReader(open('grade_2026-12-03/dabble_ledger.csv')))
S={}
for f in glob.glob('/workspace/master-betting/research/dabble_tracking/slips/*.json'):
    d=json.load(open(f))
    if isinstance(d,dict) and 'slip_id' in d and not d.get('exclude_from_grading'): S[d['slip_id']]=d
def lt(r): return f"{r['league']} {r['market']} {r['side']} {float(r['line']):g}" if r['market']=='assists' and r['league']=='nhl' else f"{r['league']} {r['market']} {r['side']} {float(r['line']):g}"
cum=collections.defaultdict(lambda:dict(n=0,w=0,ps=[],nr=0))
for r in L:
    d=S.get(r['slip_id']); 
    if not d: continue
    leg=d['legs'][int(r['leg_number'])-1]
    p=leg.get('p_est') or leg.get('model_p')
    c=cum[lt(r)]
    if r['result'] in('win','loss'):
        c['n']+=1; c['w']+=r['result']=='win'
        if p: c['ps'].append(float(p))
    else: c['nr']+=1
out=[]
for k,c in sorted(cum.items(),key=lambda kv:-kv[1]['n']):
    if not c['n']: continue
    pm=sum(c['ps'])/len(c['ps']) if c['ps'] else None; obs=c['w']/c['n']
    z=(obs-pm)/math.sqrt(pm*(1-pm)/c['n']) if pm else None
    out.append(dict(leg_type=k,graded=c['n'],win=c['w'],loss=c['n']-c['w'],unresolved=c['nr'],observed=round(obs,4),mean_p_est=None if pm is None else round(pm,4),p_est_count=len(c['ps']),z=None if z is None else round(z,2),flagged=bool(c['n']>=30 and z is not None and z<-1.5)))
print(sorted({r['slip_id'] for r in L}))
for o in out: print(o)
json.dump(out,open('legtype_cum.json','w'),indent=1)
