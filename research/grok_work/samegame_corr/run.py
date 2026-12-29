"""Pre-stated 2026-11-11 22:50 PT before computing: same-game correlation of prop outcomes beyond market prices.
Residual e = y_over - m (market no-vig over prob). Pairs of rows (distinct players) within the same game, split same-team vs opposing-team,
and by market pair (pts-pts etc). Statistic: mean product e_i*e_j / (sd^2) ~ residual correlation. Game-cluster bootstrap CI.
SUCCESS (correlation exists) iff same-team pooled CI excludes 0. Then: implied joint-hit inflation for a k-leg all-over same-team ticket. Paper only."""
import gzip,json,math,random,itertools
ROOT='/workspace/master-betting'
exec(open(f'{ROOT}/research/grok_work/lateout_retro/analyze.py').read().split("Q=('")[0])
P={'2026-11-05':'../lateout_retro/panel_2026-11-05_frozen.jsonl.gz','2026-11-06':'../lateout_retro/panel_2026-11-06_frozen.jsonl.gz',
 '2026-11-07':'../lateout_retro/panel_2026-11-07_frozen.jsonl.gz','2026-11-10':'../minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz',
 '2026-11-11':'../daily_panel/panel_2026-11-11_frozen.jsonl.gz'}
rows=[]
for d,f in P.items():
    R=[json.loads(l) for l in gzip.open(f,'rt')];Bx={g:box(g) for g in {r['g'] for r in R}}
    for r in R:
        s=Bx[r['g']].get(r['player'])
        if s is None or r.get('team') is None:continue
        y=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line']))
        rows.append(dict(g=r['g'],t=r['team'],pl=r['player'],mk=r['market'].replace('PROP:player_',''),e=y-r['m'],v=r['m']*(1-r['m'])))
# one row per (player, market): pick line with m closest to 0.5 to avoid same-player ladder duplication
best={}
for r in rows:
    k=(r['g'],r['pl'],r['mk'])
    if k not in best or abs(r['v']-0.25)<abs(best[k]['v']-0.25):best[k]=r
rows=list(best.values())
G={};[G.setdefault(r['g'],[]).append(r) for r in rows]
def pairs(gs,cond):
    num=den=0;n=0
    for g in gs:
        for a,b in itertools.combinations(G[g],2):
            if a['pl']==b['pl'] or not cond(a,b):continue
            num+=a['e']*b['e'];den+=math.sqrt(a['v']*b['v']);n+=1
    return num/den if den else float('nan'),n
conds={'same_team_all':lambda a,b:a['t']==b['t'],'opp_team_all':lambda a,b:a['t']!=b['t'],
 'same_team_pts':lambda a,b:a['t']==b['t'] and a['mk']==b['mk']=='points','opp_team_pts':lambda a,b:a['t']!=b['t'] and a['mk']==b['mk']=='points',
 'same_team_reb':lambda a,b:a['t']==b['t'] and a['mk']==b['mk']=='rebounds','same_team_ast':lambda a,b:a['t']==b['t'] and a['mk']==b['mk']=='assists'}
gs=list(G);out={'rows':len(rows),'games':len(gs)}
for k,c in conds.items():
    est,n=pairs(gs,c);random.seed(5);bs=[]
    for _ in range(1000):
        s=[random.choice(gs) for _ in gs];bs.append(pairs(s,c)[0])
    bs=sorted(x for x in bs if x==x);out[k]=dict(rho=round(est,4),pairs=n,ci=[round(bs[25],4),round(bs[974],4)])
out['success']=out['same_team_all']['ci'][0]>0 or out['same_team_all']['ci'][1]<0
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
