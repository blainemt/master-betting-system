"""Late-Out teammate test (hypothesis from Nov 10, fixed before this look): for players listed Questionable/Day-To-Day/Doubtful in the
pregame forecast who then did NOT play, their teammates' over lines are under-priced by the model (model mean p < hit) and market LL < model LL.
Retro on disjoint dates Nov 5/6/7 (quotes cutoff 20:00 UTC, forecast pmf as filed). Also Nov 10 frozen panel for reference. Paper only."""
import gzip,json,math,sys
ROOT='/workspace/master-betting'
def ll(p,y):p=min(1-1e-6,max(1e-6,p));return -(y*math.log(p)+(1-y)*math.log(1-p))
def box(eid):
    b=json.load(open(f'{ROOT}/data/raw/nba_v2/box/{eid}.json'));out={}
    for t in b['players']:
        for st in t['statistics']:
            k=st.get('keys',[])
            if 'minutes' not in k:continue
            for a in st['athletes']:
                s=a.get('stats') or []
                if len(s)!=len(k):continue
                try:m=float(s[k.index('minutes')])
                except Exception:continue
                if m<=0:continue
                g=lambda key:float(s[k.index(key)]);th=int(s[k.index('threePointFieldGoalsMade-threePointFieldGoalsAttempted')].split('-')[0])
                pts,reb,ast=g('points'),g('rebounds'),g('assists')
                out[a['athlete']['displayName']]=dict(player_points=pts,player_rebounds=reb,player_assists=ast,player_threes=th,player_points_rebounds_assists=pts+reb+ast)
    return out
Q=('questionable','day-to-day','doubtful','game time')
def run(panel,fc):
    R=[json.loads(l) for l in gzip.open(panel,'rt')];F=json.load(open(fc))['players']
    B={g:box(g) for g in {r['g'] for r in R}}
    late={}  # (g,team)->[names]
    for v in F.values():
        st=(v.get('injury_status') or '').lower()
        if any(q in st for q in Q) and v['event_id'] in B and v['display'] not in B[v['event_id']]:
            late.setdefault((v['event_id'],v['team']),[]).append(v['display'])
    rows=[]
    for r in R:
        s=B[r['g']].get(r['player'])
        if s is None:continue
        r['y']=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line']));r['coh']=(r['g'],r['team']) in late;rows.append(r)
    def S(X):
        if not X:return None
        n=len(X);return dict(n=n,teams=len({(r['g'],r['team']) for r in X}),p=round(sum(r['p'] for r in X)/n,3),m=round(sum(r['m'] for r in X)/n,3),hit=round(sum(r['y'] for r in X)/n,3),
          LL_model=round(sum(ll(r['p'],r['y']) for r in X)/n,4),LL_mkt=round(sum(ll(r['m'],r['y']) for r in X)/n,4))
    C=[r for r in rows if r['coh']]
    return dict(late_out={f'{k[0]}:{k[1]}':v for k,v in late.items()},cohort=S(C),other=S([r for r in rows if not r['coh']]),
      success=bool(C) and S(C)['LL_mkt']<S(C)['LL_model'] and S(C)['p']<S(C)['hit'])
out={}
for D in ['2026-11-05','2026-11-06','2026-11-07']:
    out[D]=run(f'panel_{D}_frozen.jsonl.gz',f'{ROOT}/data/predictions/nba_{D}.json')
out['2026-11-10_ref']=run('../minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz',f'{ROOT}/data/predictions/nba_2026-11-10.fresh_20261110T0755PT.json')
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
