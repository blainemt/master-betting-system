"""Nov 10 minutes-forecast error on the frozen panel players (pregame projected_minutes, recent3) vs ESPN actual minutes.
Pre-stated: (1) which forecast has lower MAE among players who played; (2) are errors larger / signed positive (actual>proj)
for teammates of late Outs (NY Hart, MIA Herro, UTAH Markkanen) — the mechanism behind the minutes-gap result. Paper only."""
import gzip,json,statistics as st
ROOT='/workspace/master-betting'
R=[json.loads(l) for l in gzip.open('../minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz','rt')]
P={}
for r in R:P.setdefault(r['player'],r)
act={}
for g in {r['g'] for r in R}:
    b=json.load(open(f'{ROOT}/data/raw/nba_v2/box/{g}.json'))
    for t in b['players']:
        for s in t['statistics']:
            k=s.get('keys',[])
            if 'minutes' not in k:continue
            for a in s['athletes']:
                v=a.get('stats') or []
                try:act[a['athlete']['displayName']]=float(v[k.index('minutes')]) if len(v)==len(k) else 0.0
                except Exception:act[a['athlete']['displayName']]=0.0
rows=[]
for n,r in P.items():
    if n not in act or r['projected_minutes'] is None:continue
    rows.append(dict(player=n,team=r['team'],proj=r['projected_minutes'],rec=r['recent3'],act=act[n]))
late={'NY','MIA','UTAH'}
def summ(S):
    pl=[x for x in S if x['act']>0];out=dict(n=len(S),played=len(pl))
    if not pl:return out
    out['MAE_proj']=round(st.mean(abs(x['act']-x['proj']) for x in pl),2)
    wr=[x for x in pl if x['rec'] is not None]
    if wr:out.update(n_rec=len(wr),MAE_rec=round(st.mean(abs(x['act']-x['rec']) for x in wr),2),MAE_blend=round(st.mean(abs(x['act']-(x['proj']+x['rec'])/2) for x in wr),2),MAE_proj_same=round(st.mean(abs(x['act']-x['proj']) for x in wr),2))
    out['bias_act_minus_proj']=round(st.mean(x['act']-x['proj'] for x in pl),2)
    return out
res=dict(all=summ(rows),late_out_teams=summ([x for x in rows if x['team'] in late]),other=summ([x for x in rows if x['team'] not in late]),
 dnp=[x['player'] for x in rows if x['act']<=0],
 biggest=sorted(({'p':x['player'],'t':x['team'],'proj':round(x['proj'],1),'rec':x['rec'],'act':x['act']} for x in rows if x['act']>0),key=lambda z:-abs(z['act']-z['proj']))[:8])
json.dump(res,open('result.json','w'),indent=1);print(json.dumps(res,indent=1))
