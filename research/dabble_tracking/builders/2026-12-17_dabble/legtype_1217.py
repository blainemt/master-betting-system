"""Dec 17 run: cumulative volume-adjusted leg-type check through Dec 16 (files only)."""
import json,csv,math,glob,collections
D='/workspace/master-betting/research/dabble_tracking/'; B=D+'builders/'; H=B+'2026-12-17_dabble/'
old=list(csv.DictReader(open(B+'2026-12-04_dabble16/grade_2026-12-03/dabble_ledger.csv')))
cat=list(csv.DictReader(open(B+'2026-12-08_catchup/grade_2026-12-07/dabble_ledger.csv')))
d8=list(csv.DictReader(open(B+'2026-12-09_dabble/grade_2026-12-08/dabble_ledger.csv')))
d9=list(csv.DictReader(open(B+'2026-12-10_dabble/grade_2026-12-09/dabble_ledger.csv')))
d10=list(csv.DictReader(open(B+'2026-12-11_dabble_1100/grade_2026-12-10/dabble_ledger.csv')))
d11=list(csv.DictReader(open(B+'2026-12-16_dabble/grade_2026-12-16/dabble_ledger.csv')))
new=list(csv.DictReader(open(H+'grade_2026-12-17/dabble_ledger.csv')))
S={}
for f in glob.glob(D+'slips/*.json'):
    d=json.load(open(f))
    if isinstance(d,dict) and 'slip_id' in d: S[d['slip_id']]=d
DEC8=['2026-12-08_dabble%s_1530'%s for s in 'ABCD']; DEC9=['2026-12-09_dabble16_1216']
DEC10=['2026-12-10_dabble16_1530_thompson','2026-12-10_entered_300x','2026-12-10_entered_500x']
DEC11=['2026-12-11_dabble16_1142_A','2026-12-11_dabble16_1142_B','2026-12-11_dabble16_1059']
DEC16=['2026-12-16_dabble16_1531']
def dedup(rows,sids):
    seen=set(); out=[]
    for sid in sids:
        for r in rows:
            if r['slip_id']!=sid: continue
            k=(r['player'],r['market'],r['side'],r['line'])
            if k in seen: continue
            seen.add(k); out.append(r)
    return out
rows=old+[r for r in cat if r['slip_id'] in {'2026-12-04_dabble16_1058','2026-12-07_dabbleA_1547','2026-12-07_dabbleB_1547'}]+[r for r in d8 if r['slip_id'] in DEC8]+[r for r in d9 if r['slip_id'] in DEC9]+dedup(d10,DEC10)+dedup(d11,DEC11)+dedup(new,DEC16)
def lt(r): return f"{r['league']} {r['market']} {r['side']} {float(r['line']):g}"
cum=collections.defaultdict(lambda:dict(n=0,w=0,ps=[],nr=0))
miss=0
for r in rows:
    d=S.get(r['slip_id'])
    if not d: continue
    leg=d['legs'][int(r['leg_number'])-1]
    p=leg.get('p_est') or leg.get('blend_p') or leg.get('model_p'); c=cum[lt(r)]
    if r['result'] in('win','loss'):
        c['n']+=1; c['w']+=r['result']=='win'
        if p: c['ps'].append(float(p))
        else: miss+=1
    else: c['nr']+=1
out=[]
for k,c in sorted(cum.items(),key=lambda kv:-kv[1]['n']):
    if not c['n']: continue
    pm=sum(c['ps'])/len(c['ps']) if c['ps'] else None; obs=c['w']/c['n']
    z=(obs-pm)/math.sqrt(pm*(1-pm)/c['n']) if pm else None
    out.append(dict(leg_type=k,graded=c['n'],win=c['w'],loss=c['n']-c['w'],unresolved=c['nr'],observed=round(obs,4),mean_p_est=None if pm is None else round(pm,4),p_est_count=len(c['ps']),z=None if z is None else round(z,2),
        flagged=bool(c['n']>=30 and z is not None and z<-1.5), cap2_small_n=bool(c['n']<30 and z is not None and z<-1.5)))
json.dump(out,open(H+'legtype_cum.json','w'),indent=1)
print('rows',len(rows),'missing p',miss)
for o in out:
    if o['graded']>=4 or o['cap2_small_n'] or o['flagged']: print(o)
print('flagged',[o['leg_type'] for o in out if o['flagged']],'cap2',[o['leg_type'] for o in out if o['cap2_small_n']])
