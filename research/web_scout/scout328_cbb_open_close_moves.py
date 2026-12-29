# scout328: CBB open-to-close line moves (ESPN core odds raw, DraftKings/primary provider open vs close).
# Does the close under- or over-react to the move? Train seasons 2024-26, holdout 2027. read-only, exploratory.
import gzip, json, glob, numpy as np, pandas as pd
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def num(x):
    try: return float(str(x).replace('+',''))
    except: return np.nan
rows=[]
for s in ('2024','2025','2026','2027'):
    for f in glob.glob(f'data/cbb/closing_raw/{s}/**/*.jsonl.gz',recursive=True):
        with gzip.open(f,'rt') as h:
            for l in h:
                try: d=json.loads(l)
                except: continue
                its=(d.get('data') or {}).get('items') or []
                it=None
                for x in its:
                    if str((x.get('provider') or {}).get('id'))=='100': it=x; break
                if it is None and its: it=its[0]
                if not it: continue
                o=it.get('open') or {}; c=it.get('close') or {}
                ot=num(((o.get('total') or {}).get('american'))); ct=num(((c.get('total') or {}).get('american')))
                ho=num((((it.get('homeTeamOdds') or {}).get('open') or {}).get('pointSpread') or {}).get('american'))
                hc=num((((it.get('homeTeamOdds') or {}).get('close') or {}).get('pointSpread') or {}).get('american'))
                rows.append(dict(game_id=d['game_id'],season=int(s),prov=(it.get('provider') or {}).get('name'),ot=ot,ct=ct,ho=ho,hc=hc,fetched=d.get('fetched_at')))
r=pd.DataFrame(rows).sort_values('fetched').drop_duplicates('game_id',keep='last')
P('raw rows',len(rows),'games',len(r), 'providers', r.prov.value_counts().head(4).to_dict())
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True][['game_id','home_score','away_score','neutral']]
d=r.merge(g,on='game_id')
d['act']=d.home_score+d.away_score; d['mv']=d.ct-d.ot; d['tr']=d.act-d.ct
d['m']=d.home_score-d.away_score; d['smv']=d.hc-d.ho; d['sr']=d.m+d.hc
t=d.dropna(subset=['ot','ct']); t=t[(t.ot>90)&(t.ct>90)&(t.mv.abs()<25)]
for lbl,s in (('train 2024-26',t[t.season<=2026]),('holdout 2027',t[t.season==2027])):
    P(f'== TOTALS {lbl} n={len(s)} mean move {s.mv.mean():+.2f} sd {s.mv.std():.2f}; resid vs close {s.tr.mean():+.2f}')
    for lo,hi in ((-99,-4),(-4,-1.5),(-1.5,1.5),(1.5,4),(4,99)):
        q=s[(s.mv>lo)&(s.mv<=hi)] if lo>-99 else s[s.mv<=hi]
        if len(q)<30: P(f'   move ({lo},{hi}] n={len(q)} too few'); continue
        P(f'   move ({lo},{hi}] n={len(q):5d} resid vs close {q.tr.mean():+5.2f} (se {q.tr.std()/np.sqrt(len(q)):.2f}) vs open {(q.act-q.ot).mean():+5.2f} | under close+10 {(q.act<q.ct+10).mean():.3f} over close-10 {(q.act>q.ct-10).mean():.3f}')
    b=np.polyfit(s.mv,s.tr,1)[0]; P(f'   OLS resid-vs-close on move: slope {b:+.3f} (0 = close fully efficient; >0 under-reaction, <0 over-reaction)')
    for ss in sorted(s.season.unique()):
        q=s[s.season==ss]
        if len(q)>100: P(f'     season {ss}: n={len(q)} slope {np.polyfit(q.mv,q.tr,1)[0]:+.3f}')
sp=d.dropna(subset=['ho','hc']); sp=sp[sp.smv.abs()<15]
for lbl,s in (('train 2024-26',sp[sp.season<=2026]),('holdout 2027',sp[sp.season==2027])):
    P(f'== SPREADS {lbl} n={len(s)} mean |move| {s.smv.abs().mean():.2f}')
    for lo,hi in ((-99,-2),(-2,-0.5),(-0.5,0.5),(0.5,2),(2,99)):
        q=s[(s.smv>lo)&(s.smv<=hi)] if lo>-99 else s[s.smv<=hi]
        if len(q)<30: continue
        P(f'   home spread move ({lo},{hi}] n={len(q):5d} home ATS resid vs close {q.sr.mean():+5.2f} (se {q.sr.std()/np.sqrt(len(q)):.2f})')
    P(f'   OLS ATS resid on spread move: slope {np.polyfit(s.smv,s.sr,1)[0]:+.3f} (move<0 = home steamed)')
open('research/web_scout/scout328_cbb_open_close_moves.out.txt','w').write('\n'.join(out)+'\n')
