"""Disjoint-date retrospective of the frozen T=3 minutes-gap rule on Nov 5 (2 games). Rule fixed at 12:05 PT before this look. Paper only."""
import gzip,json,glob,math
ROOT='/workspace/master-betting'
G=[json.loads(l) for l in gzip.open(f'{ROOT}/research/overnight_nov3/props_round_20/evidence/resolved_v1/cohort/grades.jsonl.gz','rt')]
PN={r['quote']['ticker']:r for r in (json.loads(l) for l in gzip.open(f'{ROOT}/research/overnight_nov3/props_round_4/evidence/complete/forward_offered_panel.jsonl.gz','rt'))}
FC=json.load(open(f'{ROOT}/data/predictions/nba_2026-11-05.json'))['players']
pm={v['athlete_id']:v.get('projected_minutes') for v in FC.values()}
hist={}
for f in glob.glob(f'{ROOT}/data/raw/nba_v2/box/*.json'):
    b=json.load(open(f));dt=b.get('date') or ''
    if not dt or dt>='2026-11-05T12:00Z':continue
    for t in b.get('players',[]):
        ab=t['team']['abbreviation']
        for st in t.get('statistics',[]):
            k=st.get('keys',[])
            if 'minutes' not in k:continue
            for a in st.get('athletes',[]):
                s=a.get('stats') or []
                try:m=float(s[k.index('minutes')])
                except Exception:continue
                if 0<m<=60:hist.setdefault((a['athlete']['id'],ab),[]).append((dt,m))
exec(open('run.py').read().split("rows=[]")[0].split("R=[")[0])
def ll(p,y):p=min(1-1e-6,max(1e-6,p));return -(y*math.log(p)+(1-y)*math.log(1-p))
rows=[]
for g in G:
    if g['side']!='yes' or g.get('conditional_stat_y') is None:continue
    pr=PN.get(g['ticker']);q=pr['quote'] if pr else None
    if not q or not q.get('yes_ask') or not q.get('no_ask'):continue
    M=pm.get(pr['athlete_id']);h=sorted(hist.get((pr['athlete_id'],g['team']),[]))[-3:]
    if M is None or len(h)<3:continue
    gap=sum(x[1] for x in h)/3-M
    rows.append(dict(g=g['event_id'],gap=gap,p=g['original_p'],m=q['yes_ask']/(q['yes_ask']+q['no_ask']),y=g['conditional_stat_y']))
def d(s):return sum(ll(r['p'],r['y'])-ll(r['m'],r['y']) for r in s)/len(s)
hi=[r for r in rows if abs(r['gap'])>=3];lo=[r for r in rows if abs(r['gap'])<3]
inc=sum(ll(r['p'],r['y']) for r in rows)/len(rows);rule=sum(ll(r['m'] if abs(r['gap'])>=3 else r['p'],r['y']) for r in rows)/len(rows);mk=sum(ll(r['m'],r['y']) for r in rows)/len(rows)
up=[r for r in rows if r['gap']>=3];dn=[r for r in rows if r['gap']<=-3]
pg={}
for gid in sorted({r['g'] for r in rows}):
    s=[r for r in rows if r['g']==gid];H=[r for r in s if abs(r['gap'])>=3];L=[r for r in s if abs(r['gap'])<3]
    pg[gid]=dict(n=len(s),n_hi=len(H),diff=d(H)-d(L) if H and L else None)
res=dict(n=len(rows),games=len(pg),n_hi=len(hi),dLL_hi=d(hi) if hi else None,dLL_lo=d(lo),diff=(d(hi)-d(lo)) if hi else None,LL_inc=inc,LL_rule=rule,LL_market=mk,
 n_above=len(up),dLL_above=d(up) if up else None,n_below=len(dn),dLL_below=d(dn) if dn else None,per_game=pg)
print(json.dumps(res,indent=1));json.dump(res,open('nov5_check.json','w'),indent=1)
