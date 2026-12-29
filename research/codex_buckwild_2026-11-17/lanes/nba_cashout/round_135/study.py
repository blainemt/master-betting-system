#!/usr/bin/env python3
"""Fixed, offline, exposed historical bid drift diagnostic; no venue access."""
import collections, datetime, hashlib, json, math, random, subprocess
from pathlib import Path
R = Path('/workspace/master-betting')
H = Path(__file__).resolve().parent
S = H.parent.parent / 'nba_microstructure/round_53/results.json'
C = '608a0ef76'
for name in ('PREREG.md','COACH_PROMPTS.md'):
    p = H / name
    assert p.read_bytes() == subprocess.check_output(['git','show',C+':'+str(p.relative_to(R))], cwd=R)
raw = S.read_bytes()
src = json.loads(raw)
assert len(src['games']) == 42
counts = collections.Counter(x.get('event') for x in src['games'])
excluded = collections.Counter()
rows = []
for g in src['games']:
    try:
        day = datetime.date.fromisoformat(g['date'])
        if not datetime.date(2025,10,1) <= day <= datetime.date(2026,6,30):
            raise ValueError('date outside fixed window')
        if 'exclusion' in g: raise ValueError('upstream exclusion: '+g['exclusion'])
        if not g.get('event') or counts[g['event']] != 1 or not g.get('ticker','').startswith('KXNBAGAME-'):
            raise ValueError('event or ticker identity')
        if g['result'] not in ('yes','no'): raise ValueError('nonbinary result')
        books=[]
        for key in ('early','late'):
            b=g[key]
            if len(b)!=4 or not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and float(x).is_integer() for x in b): raise ValueError('malformed book')
            bid, ask, bs, az = b
            if not (1 <= bid <= ask <= 99 and bs>0 and az>0): raise ValueError('invalid book')
            books.append(b)
        e,l=books
        for side in ('YES','NO'):
            earlybid=e[0] if side=='YES' else 100-e[1]
            latebid=l[0] if side=='YES' else 100-l[1]
            entry=e[1] if side=='YES' else 100-e[0]
            drift=latebid-earlybid
            win=int((g['result']=='yes') == (side=='YES'))
            rows.append(dict(event=g['event'],date=str(day),side=side,direction='up' if drift>0 else 'down' if drift<0 else 'zero',bid=latebid/100,entry=entry/100,win=win))
    except (KeyError,TypeError,ValueError) as e:
        excluded[str(e)] += 1
assert len(rows)//2+sum(excluded.values())==42

def fee(p): return .07*p*(1-p)
for x in rows:
    p=x['bid']; a=x['entry']; stressp=max(0,p-.01); stressa=min(1,a+.01)
    x.update(d=p-fee(p)-x['win'],stressd=stressp-fee(stressp)-x['win'],cost=a+fee(a),stresscost=stressa+fee(stressa),sale=p-fee(p))

def boot(vals,cluster,seed):
    blocks=collections.defaultdict(list)
    for row in vals: blocks[row[cluster]].append(row['d'])
    blocks=list(blocks.values()); rng=random.Random(seed); out=[]
    for _ in range(10000):
        sample=[blocks[rng.randrange(len(blocks))] for _ in blocks]
        out.append(sum(map(sum,sample))/sum(map(len,sample)))
    return sorted(out)

cells={}
for side in ('YES','NO'):
    for dr in ('up','down','zero'):
        rr=[r for r in rows if r['side']==side and r['direction']==dr]
        n=len(rr); nd=len({r['date'] for r in rr})
        cell={'n_games':n,'n_dates':nd,'wins':sum(r['win'] for r in rr)}
        if n:
            mean=lambda k:sum(r[k] for r in rr)/n
            cost=sum(r['cost'] for r in rr); sc=sum(r['stresscost'] for r in rr)
            sale=sum(r['sale'] for r in rr); hold=sum(r['win'] for r in rr)
            cell.update(mean_bid=mean('bid'),hit_rate=mean('win'),mean_sale_minus_hold=mean('d'),exit_stress_difference=mean('stressd'),sale_roi=(sale-cost)/cost,hold_roi=(hold-cost)/cost,entry_stress_sale_roi=(sale-sc)/sc,entry_stress_hold_roi=(hold-sc)/sc)
            if n>=5 and nd>=3 and dr!='zero':
                gb=boot(rr,'event',13501); db=boot(rr,'date',13502)
                cell.update(game_ci=[gb[249],gb[9749]],date_ci=[db[249],db[9749]])
                if n>=20 and nd>=10:
                    obs=mean('d'); cell['p_two_sided']=(1+sum(abs(v-obs)>=abs(obs)-1e-15 for v in db))/10001
        cells[side+'_'+dr]=cell
pvals=[cells[x].get('p_two_sided',1.) for x in ('YES_up','YES_down','NO_up','NO_down')]+[1.,1.]
order=sorted(range(6),key=lambda i:pvals[i]); bh=[1.]*6; by=[1.]*6; b=y=1.; harmonic=sum(1/i for i in range(1,7))
for rank in range(6,0,-1):
    i=order[rank-1]; b=min(b,6*pvals[i]/rank,1); y=min(y,6*harmonic*pvals[i]/rank,1); bh[i]=b; by[i]=y
for i,key in enumerate(('YES_up','YES_down','NO_up','NO_down')):
    if 'p_two_sided' in cells[key]: cells[key].update(bh_q=bh[i],by_q=by[i])
scoreboard={}
for side in ('YES','NO'):
    rr=[r for r in rows if r['side']==side]; n=len(rr)
    cost=sum(r['cost'] for r in rr); sc=sum(r['stresscost'] for r in rr); hold=sum(r['win'] for r in rr); sale=sum(r['sale'] for r in rr)
    scoreboard[side]={'n':n,'ask_log_loss':sum(-math.log(r['entry'] if r['win'] else 1-r['entry']) for r in rr)/n,'hit_rate':hold/n,'mean_ask':sum(r['entry'] for r in rr)/n,'hold_roi':(hold-cost)/cost,'sale_roi':(sale-cost)/cost,'entry_stress_hold_roi':(hold-sc)/sc}
output={'scoreboard':scoreboard,'prereg_commit':C,'source_sha256':hashlib.sha256(raw).hexdigest(),'n_planned_games':42,'n_eligible_games':len(rows)//2,'excluded':dict(excluded),'planned_test_slots':6,'inferential_tests_run':sum('p_two_sided' in c for c in cells.values()),'cells':cells,'records':rows}
(H/'results.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
print(json.dumps({k:v for k,v in output.items() if k!='records'},indent=2,allow_nan=False))
