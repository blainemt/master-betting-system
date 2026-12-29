# Grade coach_round_71 frozen cohorts (incumbent 7 / candidate 20 / added 13) on Nov 10 finals.
# Pre-stated criterion (set before reading outcomes): candidate "added" legs must hit >= their mean ask
# AND candidate LL on all 539 sides must beat incumbent(original_p) LL; else fresh-minutes builder not supported.
import json, math, collections
R=json.load(open('research/overnight_nov3/coach_round_71/pending_evaluation/rows.json'))
stats={}
for ev in {r['identity'][0] for r in R}:
    b=json.load(open(f'data/raw/grading/espn_nba_{ev}.json'))
    st=b['boxscore']['players'][0]['statistics'][0]
    assert b['header']['competitions'][0]['status']['type']['completed'] if 'header' in b else True
    for team in b['boxscore']['players']:
        s=team['statistics'][0]; L=s['labels']
        for a in s['athletes']:
            if a.get('didNotPlay') or not a['stats']: stats[(ev,a['athlete']['id'])]=None; continue
            d=dict(zip(L,a['stats']))
            pts=int(d['PTS']);reb=int(d['REB']);ast=int(d['AST']);thr=int(d['3PT'].split('-')[0])
            stats[(ev,a['athlete']['id'])]={'PROP:player_points':pts,'PROP:player_rebounds':reb,'PROP:player_assists':ast,'PROP:player_threes':thr,'PROP:player_points_rebounds_assists':pts+reb+ast}
out=[];miss=0
for r in R:
    ev,team,aid,mk=r['identity']; s=stats.get((ev,aid),'absent')
    if s in (None,'absent'): miss+=1; continue
    yes = s[mk]>=r['threshold']; hit = yes if r['side']=='yes' else (not yes)
    out.append(dict(r,hit=int(hit),ev=ev))
def ll(p,y): p=min(max(p,1e-4),1-1e-4); return -(y*math.log(p)+(1-y)*math.log(1-p))
res={'graded':len(out),'ungraded_dnp_or_absent':miss}
for name,key in [('incumbent','research_incumbent_selected'),('candidate','research_candidate_selected')]:
    c=[o for o in out if o[key]]
    res[name]=dict(n=len(c),hits=sum(o['hit'] for o in c),mean_p=round(sum(o[{'incumbent':'original_p','candidate':'candidate_p'}[name]] for o in c)/max(1,len(c)),4),mean_ask=round(sum(o['offer']['ask'] for o in c)/max(1,len(c)),4),by_game={f"{a}:{h}":n for (a,h),n in collections.Counter((o['ev'],o['hit']) for o in c).items()})
add=[o for o in out if o['partition']=='added']
res['added']=dict(n=len(add),hits=sum(o['hit'] for o in add),mean_cand_p=round(sum(o['candidate_p'] for o in add)/max(1,len(add)),4),mean_ask=round(sum(o['offer']['ask'] for o in add)/max(1,len(add)),4),legs=[(o['player'],o['identity'][3][12:],o['side'],o['threshold'],round(o['candidate_p'],3),o['offer']['ask'],o['hit']) for o in add])
# side-level probability for the selected side vs yes outcome: convert to P(yes)
def pyes(o,k): return o[k] if o['side']=='yes' else 1-o[k]
for k in ['original_p','candidate_p','stale_p','market_p']:
    v=[o for o in out if o.get(k) is not None]
    res['LL_'+k]=round(sum(ll(pyes(o,k), int(o['hit']==(o['side']=='yes'))) for o in v)/len(v),4); res['n_'+k]=len(v)
crit = res['added']['hits']/max(1,res['added']['n']) >= res['added']['mean_ask'] and res['LL_candidate_p']<res['LL_original_p']
res['criterion_pass']=crit
json.dump(res,open('research/grok_work/coach71_freshminutes_grade/result.json','w'),indent=1,default=str)
print(json.dumps(res,indent=1,default=str))
