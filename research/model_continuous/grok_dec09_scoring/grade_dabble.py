"""Grade slip 2026-12-09_dabble16_1216 (feed-only, NOT placed) from final ESPN NHL box scores. Read-only; own output only.
Hedge payout multiples from data/dabble_payouts.json 'hedge' table (standard picks only; shields/boosts on the slip change the real app payout)."""
import json, urllib.request, unicodedata, re
import sys
SID=sys.argv[1] if len(sys.argv)>1 else '1216'
S=json.load(open(f'/workspace/master-betting/research/dabble_tracking/slips/2026-12-09_dabble16_{SID}.json'))
PAY=json.load(open('/workspace/master-betting/data/dabble_payouts.json'))['hedge']['16']
def norm(n): n=unicodedata.normalize('NFKD',n).encode('ascii','ignore').decode().lower(); return re.sub(r'[^a-z ]','',n).strip()
box={}
for eid in sorted({l['event_id'] for l in S['legs']}):
    d=json.load(urllib.request.urlopen(urllib.request.Request(f'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/summary?event={eid}',headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
    st=d['header']['competitions'][0]['status']['type']['name']; players={}
    for t in d['boxscore']['players']:
        for grp in t['statistics']:
            keys=grp['keys']
            if 'goals' not in keys: continue
            for a in grp['athletes']:
                v=dict(zip(keys,a['stats'])); 
                players[norm(a['athlete']['displayName'])]=dict(goals=int(v['goals']),assists=int(v['assists']),sog=int(v['shotsTotal']),toi=v['timeOnIce'])
    box[eid]=(st,players)
rows=[];hit=miss=void=0
for l in S['legs']:
    st,pl=box[l['event_id']]; p=pl.get(norm(l['player']))
    if st!='STATUS_FINAL': res='pending';act=None
    elif p is None: res='void_no_boxrow';act=None
    else:
        act={'points':p['goals']+p['assists'],'shots_on_goal':p['sog'],'assists':p['assists']}[l['stat']]
        res=('hit' if (act>l['line'])==(l['side']=='more') else 'miss')
    rows.append(dict(player=l['player'],game=l['short'],stat=l['stat'],side=l['side'],line=l['line'],actual=act,result=res,toi=(p or {}).get('toi')))
    if res=='hit':hit+=1
    elif res=='miss':miss+=1
    else: void+=1
out=dict(slip=S['slip_id'],legs=rows,hits=hit,misses=miss,void_or_pending=void,
  hedge_table_multiple_standard_picks=PAY.get(str(miss)) if void==0 else None,
  note='NOT placed (feed-only slip). Table multiple ignores the 13 shielded and 2 boosted picks, so it is a bracket reference only; the app betslip payout is what would have paid.',
  slip_estimate=S['estimate']['estimate'],slip_estimate_high=S['estimate']['high'])
json.dump(out,open(f'dabble{SID}_grade.json','w'),indent=1)
for r in rows: print(r)
print(hit,miss,void,out['hedge_table_multiple_standard_picks'])
