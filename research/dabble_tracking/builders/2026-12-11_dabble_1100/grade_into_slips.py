"""Dec 11 run: write Dec 10 grades (delivered 1530_thompson + Blaine's actual entries 300x/500x) into slips/ json+md,
and recompute the cumulative leg-type check Nov 28..Dec 10 (Dec 10 legs deduped across the three)."""
import json,csv,math,glob,collections
from datetime import datetime
from zoneinfo import ZoneInfo
now=datetime.now(ZoneInfo('America/Los_Angeles'))
D='/workspace/master-betting/research/dabble_tracking/'; B=D+'builders/'; H=B+'2026-12-11_dabble_1100/'
old=list(csv.DictReader(open(B+'2026-12-04_dabble16/grade_2026-12-03/dabble_ledger.csv')))
cat=list(csv.DictReader(open(B+'2026-12-08_catchup/grade_2026-12-07/dabble_ledger.csv')))
d8=list(csv.DictReader(open(B+'2026-12-09_dabble/grade_2026-12-08/dabble_ledger.csv')))
d9=list(csv.DictReader(open(B+'2026-12-10_dabble/grade_2026-12-09/dabble_ledger.csv')))
new=list(csv.DictReader(open(H+'grade_2026-12-10/dabble_ledger.csv')))
summ={x['slip_id']:x for x in json.load(open(H+'grade_2026-12-10/dabble_slips_summary.json'))['slips']}
S={}
for f in glob.glob(D+'slips/*.json')+glob.glob(H+'*_gradecopy.json'):
    d=json.load(open(f))
    if isinstance(d,dict) and 'slip_id' in d and not d.get('exclude_from_grading'): S[d['slip_id']]=d
DEC8=['2026-12-08_dabble%s_1530'%s for s in 'ABCD']; DEC9=['2026-12-09_dabble16_1216']
DEC10=['2026-12-10_dabble16_1530_thompson','2026-12-10_entered_300x','2026-12-10_entered_500x']
seen=set(); d10=[]
for sid in DEC10:
    for r in new:
        if r['slip_id']!=sid: continue
        k=(r['player'],r['market'],r['side'],r['line'])
        if k in seen: continue
        seen.add(k); d10.append(r)
rows=old+[r for r in cat if r['slip_id'] in {'2026-12-04_dabble16_1058','2026-12-07_dabbleA_1547','2026-12-07_dabbleB_1547'}]+[r for r in d8 if r['slip_id'] in DEC8]+[r for r in d9 if r['slip_id'] in DEC9]+d10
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
    out.append(dict(leg_type=k,graded=c['n'],win=c['w'],loss=c['n']-c['w'],unresolved=c['nr'],observed=round(obs,4),mean_p_est=None if pm is None else round(pm,4),p_est_count=len(c['ps']),z=None if z is None else round(z,2),
        flagged=bool(c['n']>=30 and z is not None and z<-1.5), cap2_small_n=bool(c['n']<30 and z is not None and z<-1.5)))
json.dump(out,open(H+'legtype_cum.json','w'),indent=1)
flag=[o['leg_type'] for o in out if o['flagged']]; cap2=[o['leg_type'] for o in out if o['cap2_small_n']]
def block(sid):
    mine=[r for r in new if r['slip_id']==sid]; b=collections.OrderedDict()
    for r in mine:
        k=lt(r); c=b.setdefault(k,dict(leg_type=k,legs=0,win=0,loss=0,unresolved=0,misses=[],unresolved_players=[])); c['legs']+=1
        if r['result']=='win': c['win']+=1
        elif r['result']=='loss': c['loss']+=1; c['misses'].append(f"{r['player']} ({r['team']}) actual {float(r['actual']):g}")
        else: c['unresolved']+=1; c['unresolved_players'].append(f"{r['player']} ({r['team']}) {r['reason']}")
    rec=collections.Counter(r['result'] for r in mine); w,l=rec['win'],rec['loss']
    return dict(w=w,l=l,u=len(mine)-w-l,b=b,ret=summ[sid].get('standard_table_return_x'))
src='research/dabble_tracking/builders/2026-12-11_dabble_1100/grade_2026-12-10/dabble_ledger.csv'
LC=dict(rule='flag for cap (max 4) only if n>=30 graded and observed more than 1.5 SE below mean p_est (SE=sqrt(p(1-p)/n)); coaching: cap at 2 per slip when z<-1.5 even with n<30',
        scope='delivered non-superseded slips 2026-11-28..2026-12-10 (Dec 10: 1530_thompson + entered 300x/500x, distinct legs counted once)',cumulative=out,flagged=flag,cap2_small_n=cap2)
for sid in DEC10:
    g=block(sid); fp=D+'slips/'+sid+'.json'; s=json.load(open(fp))
    mt=collections.Counter(f"{l['league']} {l['stat']}" for l in s['legs']); top=mt.most_common(1)[0]
    note={'2026-12-10_dabble16_1530_thompson':'version Grok Bot delivered about 3:30 PM PT (1530 with Coulibaly -> Thompson)',
          '2026-12-10_entered_300x':"Blaine's actual entry 01a26256 (300x, $2): 1530 with Coulibaly -> Evan Mobley",
          '2026-12-10_entered_500x':"Blaine's actual entry 01a2625d (500x, $2)"}[sid]
    s['grade']=dict(status='final' if g['u']==0 else 'partial',recorded_at=now.isoformat(),graded_from=src,
      grader=f'grade_dabble.py on frozen manifest ({note}); 1054/1240/1250/1256/1530 are superseded or held drafts, not graded'+('' if sid.startswith('2026-12-10_dabble') else '; entered file graded via additive grader copy builders/2026-12-11_dabble_1100/'+sid+'_gradecopy.json (market/period fields added, legs unchanged)'),
      record=dict(win=g['w'],loss=g['l'],unresolved=g['u']),slip_result=f"{'lost' if g['l'] else 'won'} ({g['w']} of 16 hit)",standard_table_return_x=g['ret'],
      miss_breakdown_by_leg_type=list(g['b'].values()),leg_type_check=LC,
      concentration_note=(f"{top[1]} of 16 legs are {top[0]}: largely one correlated bet" if top[1]>=8 else None))
    json.dump(s,open(fp,'w'),indent=1,ensure_ascii=False); open(fp,'a').write('\n')
    M=['','## Grade (Dec 11 run)',f"{'Lost' if g['l'] else 'Won'}, {g['w']}–{g['l']}"+(f", {g['u']} unresolved" if g['u'] else ' (all 16 resolved)')+f". Standard-table return {g['ret']}x (unadjusted for shields/boosts). Source: {src}.",'','Miss breakdown by leg type:']
    for o in g['b'].values(): M.append(f"- {o['leg_type']}: {o['win']} win / {o['loss']} loss / {o['unresolved']} unresolved of {o['legs']}."+(" Misses: "+', '.join(o['misses'])+'.' if o['misses'] else ''))
    M+=['','Volume-adjusted leg-type check (cumulative Nov 28–Dec 10, delivered non-superseded slips):']+[f"- {o['leg_type']}: {o['win']}–{o['loss']} over {o['graded']} ({o['observed']:.1%}) vs mean est {o['mean_p_est']:.1%}, z={o['z']}, flagged: {'yes' if o['flagged'] else 'no'}"+(' (cap 2: z<-1.5, n<30)' if o['cap2_small_n'] else '') for o in out if o['mean_p_est'] is not None and o['graded']>=5]
    open(D+'slips/'+sid+'.md','a').write('\n'.join(M)+'\n')
    print(sid,g['w'],g['l'],g['u'],g['ret'])
print('flagged',flag,'cap2',cap2)
for o in out[:25]: print(o)
