#!/usr/bin/env python3
"""Per-sample look ledger + Holm backtest. PAPER / READ-ONLY. Reads SEGMENT_SCOREBOARD.md, round results.json, git history.
Outputs: ledger.json, LEDGER.md (table), holm_backtest.csv.
Approximation: p-values are normal-approximated from each reported 95% CI (se=(hi-lo)/3.92, z=est/se); est = reported point estimate
else CI midpoint. Percentile-bootstrap CIs are skewed, so p is approximate. Family = every distinct (comparison-name, point estimate)
reported on the sample (identical repeats of the same statistic count as LOOKS but one hypothesis)."""
import re, json, hashlib, math, subprocess, csv
from pathlib import Path
from collections import defaultdict
from statistics import NormalDist
R=Path('/workspace/master-betting/research'); MC=R/'model_continuous'; CB=R/'codex_buckwild_2026-11-17'
times=json.load(open('/tmp/round_times.json')) if Path('/tmp/round_times.json').exists() else {}
def rt(rel):
    v=times.get(rel+'/REPORT.md'); return v[1] if v else None
# ---------- 1. scoreboard parse ----------
lines=[l for l in open(MC/'SEGMENT_SCOREBOARD.md').read().split('\n') if re.match(r'Round \d+ ',l)]
sb={}
for l in lines:
    m=re.match(r'Round (\d+) (.*)',l); sb.setdefault(int(m.group(1)),m.group(2))
def first_n(s):
    m=re.search(r'(\d[\d,]*) (?:reused |newly joined )?(?:exposed|selected)',s); return int(m.group(1).replace(',','')) if m else None
def assign(r,s):
    n=first_n(s) or 0
    if re.search(r'NBA (player-)?points props|NBA player-points|NBA player points',s) and re.search(r'ticket-side|ticker-side',s) and n>=20: return 'NBA-PTS-84'
    if re.search(r'NFL receiving|NFL selected receiving',s) and n>=50: return 'NFL-REC-94'
    if re.search(r'CBB|NCAAB',s) and re.search(r'1 date',s) and r>=309: return 'CBB-DEC1-SHADOW'
    return None
members=defaultdict(list)
for r,s in sorted(sb.items()):
    a=assign(r,s)
    if a: members[a].append(r)
# rounds absent from scoreboard but present as model_continuous 84-pool rounds (rows.jsonl hash check)
def rowshash(r):
    p=MC/f'round_{r}/rows.jsonl'
    if not p.exists(): return None
    try:
        k=sorted((x.get('ticker'),x.get('side')) for x in map(json.loads,open(p)))
        if not k or k[0][0] is None: return None
        return len(k),hashlib.sha256(json.dumps(k).encode()).hexdigest()[:10]
    except Exception: return None
extra=[]
for d in sorted(MC.glob('round_*')):
    r=int(d.name.split('_')[1])
    if r in members['NBA-PTS-84'] or r<200: continue
    h=rowshash(r)
    if h and h[0]==84 and h[1]=='89b68e32d5': extra.append(r)
members['NBA-PTS-84']=sorted(set(members['NBA-PTS-84'])|set(extra))
members['CBB-DEC1-SHADOW']=sorted(set(members['CBB-DEC1-SHADOW'])|{339})  # round 339 (3-snapshot quote-reversal) is absent from the scoreboard; same Dec 1 CBB shadow sides
hashes={r:rowshash(r) for r in members['NBA-PTS-84']}
# ---------- 2. CI extraction ----------
def est_for(d,k):
    for c in ('mean','difference','mean_ll_diff','delta'):
        if isinstance(d.get(c),(int,float)): return d[c]
    for suf in ('_ci','_ci95','ci95','ci'):
        if k.endswith(suf):
            b=k[:-len(suf)]
            if b and isinstance(d.get(b),(int,float)): return d[b]
    return None
def walk(o,path=''):
    if isinstance(o,dict):
        for k,v in o.items():
            if re.search(r'ci',k.lower()) and isinstance(v,list) and len(v)==2 and all(isinstance(x,(int,float)) for x in v):
                yield path+'/'+k, est_for(o,k), v
        for k,v in o.items():
            if isinstance(v,(dict,list)): yield from walk(v,path+'/'+k)
    elif isinstance(o,list):
        for i,v in enumerate(o[:80]):
            if isinstance(v,(dict,list)): yield from walk(v,path+f'[{i}]')
def excl(c): return (c[0]>0 and c[1]>0) or (c[0]<0 and c[1]<0)
def pval(est,c):
    se=(c[1]-c[0])/(2*1.959964)
    if se<=0: return None
    e=est if est is not None else (c[0]+c[1])/2
    z=e/se; return 2*(1-NormalDist().cdf(abs(z)))
def round_dir(r): return MC/f'round_{r}'
def comps_for(rdir):
    f=rdir/'results.json'
    if not f.exists(): return []
    try: j=json.load(open(f))
    except Exception: return []
    out=[]
    for path,e,c in walk(j):
        out.append(dict(path=path,est=e,ci=c,p=pval(e,c)))
    return out
def holm(ps):
    idx=sorted(range(len(ps)),key=lambda i:ps[i]); m=len(ps); adj=[None]*m; run=0
    for rank,i in enumerate(idx):
        run=max(run,(m-rank)*ps[i]); adj[i]=min(1,run)
    return adj
# ---------- 3. samples ----------
def sample_block(sid,desc,rounds,rdirs,ts):
    allc=[]; per_round={}
    for r in rounds:
        cs=comps_for(rdirs[r]); per_round[r]=cs
        for c in cs: c['round']=r; allc.append(c)
    # dedupe: same comparison name + same point estimate = repeated look at one hypothesis
    seen={}; distinct=[]
    for c in allc:
        if c['p'] is None: continue
        leaf='/'.join(c['path'].split('/')[-2:]); leaf=re.sub(r'\[\d+\]','',leaf)
        key=(leaf, None if c['est'] is None else round(c['est'],7), round(sum(c['ci'])/2,3) if c['est'] is None else None)
        c['key']=key
        if key not in seen: seen[key]=c; distinct.append(c)
    adj=holm([c['p'] for c in distinct]) if distinct else []
    for c,a in zip(distinct,adj): c['holm_p']=a
    mk=[c for c in distinct if re.search(r'ask|incumbent',c['path'].lower())]   # market-comparator family (edge-relevant)
    adj_m=holm([c['p'] for c in mk]) if mk else []
    for c,a in zip(mk,adj_m): c['holm_p_market']=a
    unadj=[c for c in distinct if excl(c['ci'])]
    surv=[c for c in unadj if c['holm_p']<0.05]
    unadj_m=[c for c in mk if excl(c['ci'])]
    surv_m=[c for c in unadj_m if c['holm_p_market']<0.05]
    per_round_flag={r:sum(1 for c in cs if c['p'] is not None and excl(c['ci'])) for r,cs in per_round.items()}
    ordered=sorted(rounds,key=lambda r:ts.get(r) or '')
    looks=len(rounds); closed_at=ordered[2] if looks>=3 else None
    return dict(sample_id=sid,description=desc,looks=looks,rounds=ordered,round_times={r:ts.get(r) for r in ordered},
        status='CLOSED' if looks>=3 else f'OPEN ({looks}/3 looks)',closed_at_round=closed_at,looks_after_closure=max(0,looks-3),
        n_ci_reported=len(allc),n_distinct_hypotheses=len(distinct),n_unadj_ci_excl0_distinct=len(unadj),
        n_unadj_ci_excl0_all_reported=sum(1 for c in allc if c['p'] is not None and excl(c['ci'])),
        n_survive_holm05=len(surv),market_family=dict(n_distinct=len(mk),n_unadj_excl0=len(unadj_m),n_survive_holm05=len(surv_m),min_holm_p=(min(c['holm_p_market'] for c in mk) if mk else None),excl0_worse_than_market=sum(1 for c in unadj_m if (c['est'] if c['est'] is not None else sum(c['ci'])/2)>0),excl0_better_than_market=sum(1 for c in unadj_m if (c['est'] if c['est'] is not None else sum(c['ci'])/2)<0),detail=[dict(round=c['round'],path=c['path'],est=c['est'],ci=c['ci'],p_unadj_approx=c['p'],holm_p_market=c['holm_p_market'],survives=c['holm_p_market']<0.05) for c in sorted(unadj_m,key=lambda c:c['p'])]),min_holm_p=(min(c['holm_p'] for c in distinct) if distinct else None),
        rounds_with_unadj_excl0=sorted(r for r,v in per_round_flag.items() if v),
        unadj_excl0_detail=[dict(round=c['round'],path=c['path'],est=c['est'],ci=c['ci'],p_unadj_approx=c['p'],holm_p=c['holm_p'],survives=c['holm_p']<0.05) for c in sorted(unadj,key=lambda c:c['p'])])
ts_mc={r:rt(f'research/model_continuous/round_{r}') for r in sb}
for d in MC.glob('round_*'):
    r=int(d.name.split('_')[1]); ts_mc.setdefault(r,rt(f'research/model_continuous/round_{r}'))
rd_mc=lambda r: round_dir(r)
samples=[]
samples.append(sample_block('NBA-PTS-84 [rows-hash 89b68e32d5]','NBA player-points, 84 reused ticket-sides / 39 games / 11 dates (Nov 2-27) + subsets/overlaps of it (n>=20)',members['NBA-PTS-84'],{r:round_dir(r) for r in members['NBA-PTS-84']},ts_mc))
samples.append(sample_block('CBB-DEC1-SHADOW','CBB Dec 1 shadow YES spread/total sides, ~724-1,646 sides / 50-51 games / 1 date',members['CBB-DEC1-SHADOW'],{r:round_dir(r) for r in members['CBB-DEC1-SHADOW']},ts_mc))
samples.append(sample_block('NFL-REC-94','NFL receiving/rushing/reception props, 94 sides / 15 games / 5 dates (+subsets 82/57/51)',members['NFL-REC-94'],{r:round_dir(r) for r in members['NFL-REC-94']},ts_mc))
# tail family (codex_buckwild; each dir keyed by label)
TAIL={'1208':'round_1208','1218':'round_1218','1219':'round_1219','1224':'round_1224','1225':'round_1225','1226':'round_1226','1227':'round_1227','nfl_props_163':'lanes/nfl_props/round_163','nba_maker_164':'lanes/nba_maker/round_164','nba_micro_165':'lanes/nba_microstructure/round_165'}
tail_dirs={k:CB/v for k,v in TAIL.items() if (CB/v/'results.json').exists()}
tail_ts={k:rt('research/codex_buckwild_2026-11-17/'+TAIL[k]) for k in tail_dirs}
samples.append(sample_block('PROP-TAIL-NOV6-27 (p>0.9 player-prop tail; 731 sides/124 event-day proxies/9 dates)','Player-prop raw-p>0.9 tail-shrink/cap family, Nov 6-27 paper-trial leg_grades (train earlier, test Nov 19/25-27)',list(tail_dirs),tail_dirs,tail_ts))
# 5-6 AM hour rounds: group across samples
am=[r for r,t in ts_mc.items() if t and t.startswith('2026-12-02T0') and 5<=int(t[11:13])<=6]
am_by_sample=defaultdict(list)
for r in sorted(am):
    sid=next((s['sample_id'].split(' ')[0] for s in samples if r in s['rounds']),'UNMAPPED/other')
    am_by_sample[sid].append(r)
json.dump(dict(samples=samples,hour_5_6_am_rounds=dict(am_by_sample),n_5_6_am=len(am),rowshash_check={str(k):v for k,v in hashes.items()}),open('ledger.json','w'),indent=1,default=str)
with open('holm_backtest.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['sample','round','comparison_path','est','ci_lo','ci_hi','p_unadj_approx','holm_p','survives_holm_0.05'])
    for s in samples:
        for d in s['unadj_excl0_detail']: w.writerow([s['sample_id'].split(' ')[0],d['round'],d['path'],d['est'],d['ci'][0],d['ci'][1],d['p_unadj_approx'],d['holm_p'],d['survives']])
for s in samples:
    print(s['sample_id'][:30],'looks',s['looks'],s['status'],'| CIs',s['n_ci_reported'],'distinct',s['n_distinct_hypotheses'],'| unadj excl0 distinct',s['n_unadj_ci_excl0_distinct'],'(all reported',s['n_unadj_ci_excl0_all_reported'],')| Holm survivors',s['n_survive_holm05'],'minHolm',s['min_holm_p'])
    print('   rounds',s['rounds'], 'excl0 rounds',s['rounds_with_unadj_excl0'])
print('5-6AM rounds',len(am),dict(am_by_sample))
print('market family:',[(x['sample_id'][:12],x['market_family']['n_distinct'],x['market_family']['n_unadj_excl0'],x['market_family']['n_survive_holm05'],x['market_family']['excl0_worse_than_market'],x['market_family']['excl0_better_than_market'],x['market_family']['min_holm_p']) for x in samples])
strict=[r for r,h in hashes.items() if h and h[1]=='89b68e32d5']; print('strict 84 rounds',len(strict),strict,'no-hash',[r for r,h in hashes.items() if h is None])
