import json,csv,math,glob,collections
from datetime import datetime
from zoneinfo import ZoneInfo
now=datetime.now(ZoneInfo('America/Los_Angeles'))
D='/workspace/master-betting/research/dabble_tracking/'
B=D+'builders/'
old=list(csv.DictReader(open(B+'2026-12-04_dabble16/grade_2026-12-03/dabble_ledger.csv')))
new=list(csv.DictReader(open('grade_2026-12-07/dabble_ledger.csv')))
summ={x['slip_id']:x for x in json.load(open('grade_2026-12-07/dabble_slips_summary.json'))['slips']}
S={}
for f in glob.glob(D+'slips/*.json'):
    d=json.load(open(f))
    if isinstance(d,dict) and 'slip_id' in d and not d.get('exclude_from_grading'): S[d['slip_id']]=d
delivered_new={'2026-12-04_dabble16_1058','2026-12-07_dabbleA_1547','2026-12-07_dabbleB_1547'}
rows=[r for r in old]+[r for r in new if r['slip_id'] in delivered_new]
def lt(r): return f"{r['league']} {r['market']} {r['side']} {float(r['line']):g}"
cum=collections.defaultdict(lambda:dict(n=0,w=0,ps=[],nr=0))
for r in rows:
    d=S.get(r['slip_id'])
    if not d: continue
    leg=d['legs'][int(r['leg_number'])-1]
    p=leg.get('p_est') or leg.get('model_p'); c=cum[lt(r)]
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
    mine=[r for r in new if r['slip_id']==sid]
    b=collections.OrderedDict()
    for r in mine:
        k=lt(r); c=b.setdefault(k,dict(leg_type=k,legs=0,win=0,loss=0,unresolved=0,misses=[])); c['legs']+=1
        if r['result']=='win': c['win']+=1
        elif r['result']=='loss': c['loss']+=1; c['misses'].append(f"{r['player']} ({r['team']}) actual {float(r['actual']):g}")
        else: c['unresolved']+=1
    rec=collections.Counter(r['result'] for r in mine); w,l=rec['win'],rec['loss']
    return dict(w=w,l=l,u=len(mine)-w-l,b=b,ret=summ[sid]['standard_table_return_x'])
src='research/dabble_tracking/builders/2026-12-08_catchup/grade_2026-12-07/dabble_ledger.csv'
asplayed={'2026-12-07_dabbleA_1547':[('2026-12-07_dabbleA_asplayed_portis','Portis points Less 10.5'),('2026-12-07_dabbleA_asplayed_willander','Willander points Less 0.5')],
          '2026-12-07_dabbleB_1547':[('2026-12-07_dabbleB_asplayed_shead','Shead 3s More 0.5'),('2026-12-07_dabbleB_asplayed_santos','Santos points Less 9.5')]}
for sid in sorted(delivered_new):
    g=block(sid); fp=D+'slips/'+sid+'.json'; s=json.load(open(fp))
    ap=[]
    for vid,lab in asplayed.get(sid,[]):
        v=block(vid); ap.append(dict(variant=vid,replacement=lab,record=dict(win=v['w'],loss=v['l'],unresolved=v['u']),standard_table_return_x=v['ret'],result='lost' if v['l'] else 'won',misses=[m for o in v['b'].values() for m in o['misses']]))
    s['grade']=dict(status='final' if g['u']==0 else 'partial',recorded_at=now.isoformat(),graded_from=src,record=dict(win=g['w'],loss=g['l'],unresolved=g['u']),slip_result=f"{'lost' if g['l'] else 'won'} ({g['w']} of 16 hit)",standard_table_return_x=g['ret'],
      miss_breakdown_by_leg_type=list(g['b'].values()),
      leg_type_check=dict(rule='flag for cap only if n>=30 graded and observed more than 1.5 SE below mean p_est (SE=sqrt(p(1-p)/n))',scope='delivered slips 2026-11-28 final..2026-12-07',cumulative=out,flagged=flag),
      as_played_variants=ap or None,
      note='Graded Dec 8 2026 catch-up (Grok Bot usage outage Dec 4-8). As-played variants: Blaine edited the slip in-app (relayed by Grok Bot); which replacement he actually used is unknown, so both are graded.' if ap else 'Graded Dec 8 2026 catch-up (Grok Bot usage outage Dec 4-8).')
    json.dump(s,open(fp,'w'),indent=1); open(fp,'a').write('\n')
    M=['','## Grade (catch-up, Dec 8)',f"{'Lost' if g['l'] else 'Won'}, {g['w']}–{g['l']} (all 16 resolved: {g['u']==0}). Standard-table return {g['ret']}x of stake (unadjusted). Source: {src}.",'','Miss breakdown by leg type:']
    for o in g['b'].values(): M.append(f"- {o['leg_type']}: {o['win']}–{o['loss']} of {o['legs']}."+(" Misses: "+', '.join(o['misses'])+'.' if o['misses'] else ''))
    for a in ap: M.append(f"- As played, {a['replacement']}: {a['record']['win']}–{a['record']['loss']}, standard-table return {a['standard_table_return_x']}x. Misses: {'; '.join(a['misses'])}.")
    M+=['','Volume-adjusted leg-type check (cumulative Nov 28–Dec 7, delivered slips):']+[f"- {o['leg_type']}: {o['win']}–{o['loss']} over {o['graded']} ({o['observed']:.1%}) vs mean est {o['mean_p_est']:.1%}, z={o['z']}, {'n>=30' if o['graded']>=30 else 'n<30'}, flagged: {'yes' if o['flagged'] else 'no'}" for o in out if o['mean_p_est'] is not None]
    open(D+'slips/'+sid+'.md','a').write('\n'.join(M)+'\n')
    print(sid,g['w'],g['l'],g['ret'],[ (a['variant'],a['record'],a['standard_table_return_x']) for a in ap])
print('flagged',flag)
for o in out[:14]: print(o)
