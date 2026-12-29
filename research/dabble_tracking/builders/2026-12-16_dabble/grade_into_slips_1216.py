"""Dec 16 run: write Dec 11 grades (held 1059 paper grade + Blaine's entered A/B) into slips/ json+md with miss breakdown by leg type,
refresh Nov 30 partial, add A/B to results_ledger.csv."""
import json,csv,collections
from datetime import datetime
from zoneinfo import ZoneInfo
now=datetime.now(ZoneInfo('America/Los_Angeles'))
D='/workspace/master-betting/research/dabble_tracking/'; H=D+'builders/2026-12-16_dabble/'
new=list(csv.DictReader(open(H+'grade_2026-12-16/dabble_ledger.csv')))
summ={x['slip_id']:x for x in json.load(open(H+'grade_2026-12-16/dabble_slips_summary.json'))['slips']}
LC_cum=json.load(open(H+'legtype_cum.json'))
flag=[o['leg_type'] for o in LC_cum if o['flagged']]; cap2=[o['leg_type'] for o in LC_cum if o['cap2_small_n']]
LC=dict(rule='flag for cap (max 4) only if n>=30 graded and observed more than 1.5 SE below mean p_est (SE=sqrt(p(1-p)/n)); coaching: cap at 2 per slip when z<-1.5 even with n<30',
        scope='non-superseded slips 2026-11-28..2026-12-11 (Dec 10: 1530_thompson + entered 300x/500x; Dec 11: entered A/B + held 1059 paper; distinct legs counted once per date)',cumulative=LC_cum,flagged=flag,cap2_small_n=cap2)
src='research/dabble_tracking/builders/2026-12-16_dabble/grade_2026-12-16/dabble_ledger.csv'
def lt(r): return f"{r['league']} {r['market']} {r['side']} {float(r['line']):g}"
def block(sid):
    mine=sorted([r for r in new if r['slip_id']==sid],key=lambda r:int(r['leg_number'])); b=collections.OrderedDict()
    for r in mine:
        k=lt(r); c=b.setdefault(k,dict(leg_type=k,legs=0,win=0,loss=0,unresolved=0,misses=[],unresolved_players=[])); c['legs']+=1
        if r['result']=='win': c['win']+=1
        elif r['result']=='loss': c['loss']+=1; c['misses'].append(f"{r['player']} ({r['team']}) actual {float(r['actual']):g}")
        else: c['unresolved']+=1; c['unresolved_players'].append(f"{r['player']} ({r['team']}) {r['reason']}")
    rec=collections.Counter(r['result'] for r in mine); w,l=rec['win'],rec['loss']
    return dict(w=w,l=l,u=len(mine)-w-l,b=b,ret=summ[sid].get('standard_table_return_x'),rows=mine)
NOTES={
 '2026-12-11_dabble16_1059':'held paper slip (never delivered; exclude_from_grading kept true); graded via grader copy builders/2026-12-16_dabble/grade_manifests/2026-12-11_dabble16_1059.json',
 '2026-12-11_dabble16_1142_A':"Blaine's entered slip A ($2 to win $2,000 per coach note Dec 11 12:30 PM PT); graded via grader copy builders/2026-12-16_dabble/grade_manifests/2026-12-11_dabble16_1142_A.json (market/period fields added, legs unchanged)",
 '2026-12-11_dabble16_1142_B':"Blaine's entered slip B ($2.23 at ~4,500x per coach note Dec 11 12:30 PM PT); graded via grader copy builders/2026-12-16_dabble/grade_manifests/2026-12-11_dabble16_1142_B.json (market/period fields added, legs unchanged)",
}
for sid in NOTES:
    g=block(sid); fp=D+'slips/'+sid+'.json'; s=json.load(open(fp))
    extra=''
    if sid.endswith('1059') and g['u']:
        extra=' Quinton Byfield (LA) points More 0.5 is unresolved: neither the ESPN final box (event 401892908) nor the NHL API boxscore (2026020513) lists Byfield for LAK on Dec 11, so he did not dress (void-like; grader keeps it unresolved, not a loss).'
    s['grade']=dict(status='final' if g['u']==0 else 'partial',recorded_at=now.isoformat(),graded_from=src,
      grader='grade_dabble.py --allow-network on '+NOTES[sid],
      record=dict(win=g['w'],loss=g['l'],unresolved=g['u']),slip_result=f"lost ({g['w']} of 16 hit"+(f"; {g['u']} unresolved" if g['u'] else '')+")",
      standard_table_return_x=g['ret'],miss_breakdown_by_leg_type=list(g['b'].values()),leg_type_check=LC,note=extra.strip() or None,
      leg_results=[dict(leg=int(r['leg_number']),player=r['player'],team=r['team'],leg_type=lt(r),actual=r['actual'] or None,result=r['result']) for r in g['rows']])
    json.dump(s,open(fp,'w'),indent=1,ensure_ascii=False); open(fp,'a').write('\n')
    M=['','## Grade (Dec 16 run)',f"{'Lost' if g['l'] else 'Won'}, {g['w']}–{g['l']}"+(f", {g['u']} unresolved" if g['u'] else ' (all 16 resolved)')+f" = {g['w']} of 16 hit. Standard-table return {g['ret']}x (unadjusted for shields/boosts). Source: {src}."+(extra if extra else ''),'','Miss breakdown by leg type:']
    for o in g['b'].values(): M.append(f"- {o['leg_type']}: {o['win']} win / {o['loss']} loss / {o['unresolved']} unresolved of {o['legs']}."+(" Misses: "+', '.join(o['misses'])+'.' if o['misses'] else '')+(" Unresolved: "+', '.join(o['unresolved_players'])+'.' if o['unresolved_players'] else ''))
    open(D+'slips/'+sid+'.md','a').write('\n'.join(M)+'\n')
    print(sid,g['w'],g['l'],g['u'],g['ret'])
# Nov 30 refresh
sid='2026-11-30_dabble16_1058'; g=block(sid); fp=D+'slips/'+sid+'.json'; s=json.load(open(fp))
prev=s['grade'].get('refresh_note','')
s['grade']['refreshed_at']=now.isoformat()
s['grade']['refresh_note']=prev+f" | Refreshed Dec 16 with {src}: still {g['w']}-{g['l']} with {g['u']} unresolved. ESPN final boxes for events 401910066 (SA) and 401910067 (NO) still list neither Dylan Harper nor Herbert Jones."
s['grade']['record']=dict(win=g['w'],loss=g['l'],unresolved=g['u'])
s['grade']['miss_breakdown_by_leg_type']=list(g['b'].values())
json.dump(s,open(fp,'w'),indent=1,ensure_ascii=False); open(fp,'a').write('\n')
open(D+'slips/'+sid+'.md','a').write(f"\n\n## Grade refresh (Dec 16 run)\nStill {g['w']}–{g['l']} with {g['u']} unresolved (Harper, H. Jones not in ESPN final boxes; likely DNP/void).\n")
print(sid,g['w'],g['l'],g['u'])
