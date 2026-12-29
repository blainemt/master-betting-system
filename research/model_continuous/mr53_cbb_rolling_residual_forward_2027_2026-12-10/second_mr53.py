# Independent re-computation of the MR-53 primary numbers (different code path: pure-python loops, math.log, own bootstrap loop)
import json,glob,math,random,datetime as dt
import numpy as np
from zoneinfo import ZoneInfo
SH='research/cbb_track_2026-11-30/shadow/'
OUT='research/model_continuous/mr53_cbb_rolling_residual_forward_2027_2026-12-10/'
fits=json.load(open('research/model_continuous/mr51_cbb_rolling_night_residual_2026-12-10/results.json'))['fits']
s=(fits['2025']['s']+fits['2026']['s'])/2;k=(fits['2025']['k2_7']+fits['2026']['k2_7'])/2
def P(t): return dt.datetime.fromisoformat(t.replace('Z','+00:00'))
best={}
for ln,l in enumerate(open(SH+'forecasts.jsonl')):
    r=json.loads(l)
    if r['dry_run'] or not('2026-12-01'<=r['pacific_date']<='2026-12-09'): continue
    o=P(r['observed_at']);st=P(r['start_utc'])
    if not o<st: continue
    key=(o,ln)
    if r['game_id'] not in best or key>best[r['game_id']][0]: best[r['game_id']]=(key,r)
fin={}
for p in glob.glob(SH+'scoreboards/*.json'):
    for e in json.load(open(p))['events']:
        c=e['competitions'][0]
        if c['status']['type']['completed']:
            sc=[float(x['score']) for x in c['competitors']]
            if len(sc)==2: fin[int(e['id'])]=sum(sc)
G=[]
for gid,(key,r) in best.items():
    if gid in fin:
        night=P(r['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
        G.append((night,gid,fin[gid],r['mean_total'],r['sd_total']))
G.sort()
nights=sorted(set(g[0] for g in G))
byn={n:[g for g in G if g[0]==n] for n in nights}
def x_for(i):
    prior=nights[max(0,i-7):i];vals=[g[2]-g[3] for n in prior for g in byn[n]]
    return (sum(vals)/len(vals)) if len(vals)>=30 else 0.0
def nl(a,mu,sd): return math.log(sd)+0.5*math.log(2*math.pi)+(a-mu)**2/(2*sd*sd)
per={}
for i,n in enumerate(nights):
    x=x_for(i);d0=[];d1=[]
    for (_,gid,a,mt,sd) in byn[n]:
        n0=nl(a,mt,sd);n1=nl(a,mt+s,sd);n2=nl(a,mt+k*x,sd)
        d0.append(n0-n2);d1.append(n1-n2)
    per[n]=(sum(d0),sum(d1),len(d0))
tot=lambda j:sum(per[n][j] for n in nights);N=sum(per[n][2] for n in nights)
rng=np.random.default_rng(20261210);idx=rng.integers(0,len(nights),(2000,len(nights)))
def ci(j):
    out=[]
    for row in idx:
        sm=0.0;c=0
        for t in row: sm+=per[nights[t]][j];c+=per[nights[t]][2]
        out.append(sm/c)
    out.sort();return [tot(j)/N]+list(np.percentile(out,[2.5,97.5]))
res={'n_games':N,'n_nights':len(nights),'M2_7_vs_M0':ci(0),'M2_7_vs_M1':ci(1)}
main=json.load(open(OUT+'results.json'))['primary_mean_total_avg']
res['max_abs_point_diff']=max(abs(res['M2_7_vs_M0'][0]-main['nll_M2_7_vs_M0'][0]),abs(res['M2_7_vs_M1'][0]-main['nll_M2_7_vs_M1'][0]))
res['max_abs_ci_diff']=max(abs(a-b) for a,b in zip(res['M2_7_vs_M0'][1:]+res['M2_7_vs_M1'][1:],main['nll_M2_7_vs_M0'][1:]+main['nll_M2_7_vs_M1'][1:]))
json.dump(res,open(OUT+'second_results.json','w'),indent=1);print(json.dumps(res,indent=1))
