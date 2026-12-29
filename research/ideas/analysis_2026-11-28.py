"""Ideas Bot evidence pass (read-only). Run: python3 research/ideas/analysis_2026-11-28.py
Writes research/ideas/evidence_2026-11-28.json. Touches nothing outside research/ideas/."""
import json, glob, math, collections, os
R='data/real_kalshi_combos.jsonl'
rows=[json.loads(l) for l in open(R)]
out={}
# ---------- combo level ----------
pl=[r for r in rows if r.get('event') not in ('settlement','close')]
outc={}
for r in rows:
    if r.get('event') in ('settlement','close'):
        t=r.get('ticker') or ''
        outc.setdefault(t,[]).append(r)
def mt(r): return r.get('market_ticker') or r.get('ticker') or ''
joined=[]
for p in pl:
    o=outc.get(mt(p),[])
    if not o: continue
    close=[x for x in o if x['event']=='close']
    sett=[x for x in o if x['event']=='settlement']
    if close: pnl=sum(x['pnl'] for x in close); res='cashout'
    else:
        s=sett[0]; res='win' if s.get('won') else 'loss'
        pnl=s.get('pnl') if s.get('pnl') is not None else ((s.get('revenue') or 0)-(p.get('stake') or 0))
    joined.append(dict(t=mt(p)[-9:],src=p.get('source'),stake=p.get('stake'),mult=p.get('multiplier'),size=p.get('size'),jm=p.get('joint_model'),res=res,pnl=pnl,date=(p.get('placed_at') or p.get('date') or '')[:10]))
out['combo_joined_n']=len(joined)
out['combo_joined_counts']=collections.Counter(j['res'] for j in joined)
out['combo_joined_stake']=round(sum(j['stake'] or 0 for j in joined),4)
out['combo_joined_pnl']=round(sum(j['pnl'] or 0 for j in joined),4)
out['combo_joined']=joined
out['placements_total']=len(pl)
out['placements_with_joint_model']=sum(1 for p in pl if p.get('joint_model'))
out['sum_joint_model_joined']=round(sum(j['jm'] or 0 for j in joined),4)
# posted vs fill
f=[p for p in pl if p.get('posted_mult') and p.get('multiplier')]
out['fill_pct_of_posted']=[(round(p['posted_mult'],1),p['multiplier'],p.get('fill_pct_of_posted')) for p in f]
# ---------- leg level (Strategy Lab graded legs) ----------
L=json.load(open('research/strategy_lab/real_legs_graded.json'))
g=[x for x in L if x.get('hit') in (0,1)]
out['legs_total']=len(L); out['legs_graded']=len(g)
def series(t): return t.split('-')[0]
def summ(xs):
    xs=[x for x in xs if x.get('ask') is not None]
    n=len(xs)
    if not n: return None
    hp=[x for x in xs if x.get('p') is not None]
    return dict(n=n,hit=round(sum(x['hit'] for x in xs)/n,3),ask=round(sum(x['ask'] for x in xs)/n,3),
                n_p=len(hp),model=round(sum(x['p'] for x in hp)/len(hp),3) if hp else None)
by=collections.defaultdict(list)
for x in g: by[('sport',x.get('sport'))].append(x); by[('series',series(x['ticker']))].append(x); by[('side',x.get('side'))].append(x)
for x in g:
    a=x.get('ask')
    if a is None: continue
    b='<.70' if a<.7 else '.70-.80' if a<.8 else '.80-.90' if a<.9 else '.90-.95' if a<.95 else '>=.95'
    by[('askband',b)].append(x)
    by[('sport_askband',f"{x.get('sport')}|{b}")].append(x)
    if x.get('p') is not None:
        pb='<.75' if x['p']<.75 else '.75-.85' if x['p']<.85 else '.85-.95' if x['p']<.95 else '>=.95'
        by[('modelband',pb)].append(x)
out['leg_groups']={f"{k[0]}:{k[1]}":summ(v) for k,v in by.items() if len(v)>=15}
# ---------- Nov 28 shared-leg exposure ----------
def legs_of(path):
    try: d=json.load(open(path))
    except Exception: return []
    if isinstance(d,dict): d=d.get('legs') or []
    res=[]
    for l in d:
        if isinstance(l,dict) and l.get('ticker'):
            res.append((l['ticker'],(l.get('side') or 'yes').lower(),l.get('leg') or l.get('title') or '',l.get('p'),l.get('price') or l.get('ask'),l.get('p_method'),l.get('market') or l.get('kind')))
    return res
nov28=[p for p in pl if (p.get('placed_at') or p.get('date') or '').startswith('2026-11-28') or 'nov28' in (p.get('legs_file') or '')]
expo=collections.defaultdict(list); legmeta={}
for p in nov28:
    lf=p.get('legs_file')
    if not lf: continue
    for l in legs_of(lf):
        expo[(l[0],l[1])].append(mt(p)[-9:]); legmeta[(l[0],l[1])]=l
out['nov28_tickets_with_legs']=len({mt(p) for p in nov28 if p.get('legs_file')})
out['nov28_unique_legs']=len(expo)
top=sorted(expo.items(),key=lambda kv:-len(set(kv[1])))[:25]
out['nov28_most_shared_legs']=[dict(ticker=k[0],side=k[1],label=legmeta[k][2],p=legmeta[k][3],price=legmeta[k][4],p_method=legmeta[k][5],n_tickets=len(set(v))) for k,v in top]
focus=[dict(ticker=k[0],side=k[1],label=legmeta[k][2],p=legmeta[k][3],price=legmeta[k][4],p_method=legmeta[k][5],n_tickets=len(set(v)),tickets=sorted(set(v))) for k,v in expo.items() if any(s in k[0] for s in ('ORLWAS','WASORL','MARNER','MMARNER')) or 'Marner' in legmeta[k][2] or 'Orlando' in legmeta[k][2] or 'Washington' in legmeta[k][2]]
out['nov28_focus_legs']=focus
pm=collections.Counter(legmeta[k][5] for k in expo)
out['nov28_p_method_counts']=pm
# ---------- RFQ haircut by safe-leg content ----------
Q=json.load(open('research/strategy_lab/c1_rfq_quotes.json'))
qq=[q for q in Q if q.get('ratio') and q.get('posted') and q.get('legs') and q['legs'].get('n_legs')]
out['rfq_n_with_ratio']=len(qq)
def band(q):
    n=q['legs']['n_legs']; return '<=5' if n<=5 else '6-15' if n<=15 else '16-30' if n<=30 else '31+'
bb=collections.defaultdict(list)
for q in qq: bb[band(q)].append(q['ratio'])
out['rfq_ratio_by_legs']={k:dict(n=len(v),median=sorted(v)[len(v)//2]) for k,v in bb.items()}
pb=collections.defaultdict(list)
for q in qq:
    P=q['posted']; b='<10x' if P<10 else '10-100x' if P<100 else '100-1000x' if P<1000 else '1000x+'
    pb[b].append(q['ratio'])
out['rfq_ratio_by_posted']={k:dict(n=len(v),median=sorted(v)[len(v)//2]) for k,v in pb.items()}
json.dump(out,open('research/ideas/evidence_2026-11-28.json','w'),indent=1,default=str)
for k,v in out.items():
    if k in('combo_joined','fill_pct_of_posted'): continue
    print(k, json.dumps(v,default=str)[:3000])
