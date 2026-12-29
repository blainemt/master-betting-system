"""Write Dec 8 grades (A/B/C/D 1530, all non-superseded) into slips/*.json + .md, refresh Nov 30 partial,
and compute the cumulative volume-adjusted leg-type check (delivered, non-superseded slips Nov 28..Dec 8)."""
import json,csv,math,glob,collections
from datetime import datetime
from zoneinfo import ZoneInfo
now=datetime.now(ZoneInfo('America/Los_Angeles'))
D='/workspace/master-betting/research/dabble_tracking/'; B=D+'builders/'
old=list(csv.DictReader(open(B+'2026-12-04_dabble16/grade_2026-12-03/dabble_ledger.csv')))
cat=list(csv.DictReader(open(B+'2026-12-08_catchup/grade_2026-12-07/dabble_ledger.csv')))
new=list(csv.DictReader(open('grade_2026-12-08/dabble_ledger.csv')))
summ={x['slip_id']:x for x in json.load(open('grade_2026-12-08/dabble_slips_summary.json'))['slips']}
S={}
for f in glob.glob(D+'slips/*.json'):
    d=json.load(open(f))
    if isinstance(d,dict) and 'slip_id' in d and not d.get('exclude_from_grading'): S[d['slip_id']]=d
DEC8=['2026-12-08_dabble%s_1530'%s for s in 'ABCD']
rows=old+[r for r in cat if r['slip_id'] in {'2026-12-04_dabble16_1058','2026-12-07_dabbleA_1547','2026-12-07_dabbleB_1547'}]+[r for r in new if r['slip_id'] in DEC8]
def lt(r): return f"{r['league']} {r['market']} {r['side']} {float(r['line']):g}"
cum=collections.defaultdict(lambda:dict(n=0,w=0,ps=[],nr=0))
for r in rows:
    d=S.get(r['slip_id'])
    if not d: continue
    leg=d['legs'][int(r['leg_number'])-1]
    p=leg.get('p_est') or leg.get('blend_p') or leg.get('model_p'); c=cum[lt(r)]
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
json.dump(out,open('legtype_cum.json','w'),indent=1)
flag=[o['leg_type'] for o in out if o['flagged']]
def block(sid):
    mine=[r for r in new if r['slip_id']==sid]; b=collections.OrderedDict()
    for r in mine:
        k=lt(r); c=b.setdefault(k,dict(leg_type=k,legs=0,win=0,loss=0,unresolved=0,misses=[],unresolved_players=[])); c['legs']+=1
        if r['result']=='win': c['win']+=1
        elif r['result']=='loss': c['loss']+=1; c['misses'].append(f"{r['player']} ({r['team']}) actual {float(r['actual']):g}")
        else: c['unresolved']+=1; c['unresolved_players'].append(f"{r['player']} ({r['team']}) {r['reason']}")
    rec=collections.Counter(r['result'] for r in mine); w,l=rec['win'],rec['loss']
    return dict(w=w,l=l,u=len(mine)-w-l,b=b,ret=summ[sid].get('standard_table_return_x'))
src='research/dabble_tracking/builders/2026-12-09_dabble/grade_2026-12-08/dabble_ledger.csv'
LC=dict(rule='flag for cap only if n>=30 graded and observed more than 1.5 SE below mean p_est (SE=sqrt(p(1-p)/n))',scope='delivered non-superseded slips 2026-11-28..2026-12-08',cumulative=out,flagged=flag)
res={}
for sid in DEC8:
    g=block(sid); fp=D+'slips/'+sid+'.json'; s=json.load(open(fp))
    mt=collections.Counter(f"{l['league']} {l['stat']}" for l in s['legs']); top=mt.most_common(1)[0]
    s['grade']=dict(status='final' if g['u']==0 else 'partial',recorded_at=now.isoformat(),graded_from=src,grader='grade_dabble.py on derived grading copy builders/2026-12-09_dabble/grade_manifests (period/market/event_id added; frozen legs unchanged)',
      record=dict(win=g['w'],loss=g['l'],unresolved=g['u']),slip_result=f"{'lost' if g['l'] else 'won'} ({g['w']} of 16 hit)",standard_table_return_x=g['ret'],
      miss_breakdown_by_leg_type=list(g['b'].values()),leg_type_check=LC,
      concentration_note=(f"{top[1]} of 16 legs are {top[0]}: largely one correlated bet" if top[1]>=9 else None))
    json.dump(s,open(fp,'w'),indent=1); open(fp,'a').write('\n')
    M=['','## Grade (Dec 9 run)',f"{'Lost' if g['l'] else 'Won'}, {g['w']}–{g['l']}"+(f", {g['u']} unresolved" if g['u'] else ' (all 16 resolved)')+f". Standard-table return {g['ret']}x (unadjusted for shields/boosts). Source: {src}.",'','Miss breakdown by leg type:']
    for o in g['b'].values(): M.append(f"- {o['leg_type']}: {o['win']} win / {o['loss']} loss / {o['unresolved']} unresolved of {o['legs']}."+(" Misses: "+', '.join(o['misses'])+'.' if o['misses'] else ''))
    M+=['','Volume-adjusted leg-type check (cumulative Nov 28–Dec 8, delivered non-superseded slips):']+[f"- {o['leg_type']}: {o['win']}–{o['loss']} over {o['graded']} ({o['observed']:.1%}) vs mean est {o['mean_p_est']:.1%}, z={o['z']}, flagged: {'yes' if o['flagged'] else 'no'}" for o in out if o['mean_p_est'] is not None and o['graded']>=10]
    open(D+'slips/'+sid+'.md','a').write('\n'.join(M)+'\n'); res[sid]=(g['w'],g['l'],g['u'])
    print(sid,g['w'],g['l'],g['u'],g['ret'])
# Nov 30 refresh
fp=D+'slips/2026-11-30_dabble16_1058.json'; s=json.load(open(fp)); g=block('2026-11-30_dabble16_1058')
s['grade']['refreshed_at']=now.isoformat()
s['grade']['refresh_note']=(s['grade'].get('refresh_note','')+f" | Refreshed Dec 9 with {src}: still {g['w']}-{g['l']} with {g['u']} unresolved. ESPN final boxes for events 401910066 (SA) and 401910067 (NO) list neither Dylan Harper nor Herbert Jones, so both likely did not dress (void-like); grader keeps them unresolved, not losses.")
json.dump(s,open(fp,'w'),indent=1); open(fp,'a').write('\n')
open(D+'slips/2026-11-30_dabble16_1058.md','a').write(f"\n## Refresh (Dec 9)\nStill {g['w']}–{g['l']}, {g['u']} unresolved: Dylan Harper (SA) and Herbert Jones (NO) are absent from the ESPN final boxes, likely did not dress; kept unresolved.\n")
print('flagged',flag)
for o in out[:20]: print(o)
