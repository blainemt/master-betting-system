import json, re, unicodedata, math, collections, sys
sys.path.insert(0, '/workspace/master-betting/research/dabble_tracking/board')
import slip_estimator as se
def norm(s):
    s = ''.join(ch for ch in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(ch))
    s = re.sub(r"[.'’]", "", s.lower()); s = re.sub(r"-", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s); return ' '.join(s.split())
def pmf_over(pmf, line):
    k = int(math.floor(line)) + 1
    return sum(pmf[k:]) if k < len(pmf) else 0.0
def ncdf(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
def inv(p):
    lo,hi=-5.0,5.0
    for _ in range(40):
        m=0.5*(lo+hi)
        if ncdf(m)<p: lo=m
        else: hi=m
    return 0.5*(lo+hi)
txt=open('live_nba_alt/nba_inj_0500.txt').read()
pdf=set(); in_1217=False
for ln in txt.splitlines():
    if '12/17/2026' in ln: in_1217=True
    elif '12/18/2026' in ln: in_1217=False
    if not in_1217: continue
    m=re.search(r'([A-Z][a-zA-Z\'\-\.]*(?:\s+[A-Z][a-zA-Z\'\-\.]*)*,\s*[A-Z][a-zA-Z\'\-\.]*(?:\s+[A-Z][a-zA-Z\'\-\.]*)*)\s+(Out|Doubtful|Questionable|Probable)\b',ln)
    if m:
        rn=m.group(1).strip()
        for tw in ('Mavericks','76ers','Blazers','Pacers','Hawks','Nuggets'):
            if tw in rn: rn=rn.split(tw,1)[1].strip()
        parts=[p.strip() for p in rn.split(',',1)]
        if len(parts)==2: pdf.add(norm(f"{parts[1]} {parts[0]}"))
INJ=set()
for t in json.load(open('live_nba_alt/inj_nba.json')).get('injuries',[]):
    for i in t.get('injuries',[]):
        if i.get('status') and i.get('status')!='Active': INJ.add(norm((i.get('athlete') or {}).get('displayName')))
RB=set(); RT={}
for a in json.load(open('live_nba_alt/rosters.json'))['nba']:
    nm=norm(a['name']); RT[nm]=a['team']
    if a.get('status')!='Active' or any(st!='Active' for st,_ in a.get('inj',[])): RB.add(nm)
pred=json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-17.json'))
P={norm(k):v for k,v in pred['players'].items()}
print("model generated:", pred['generated'])
GI={}
for e in json.load(open('live_nba_alt/sb_nba.json'))['events']:
    o=e['competitions'][0].get('odds') or [{}]
    GI[e['id']]=dict(short=e['shortName'],state=e['status']['type']['state'])
MAP={'points':('player_points',[-1,-2,-3,-4,-5]),'rebounds':('player_rebounds',[-1,-2]),'assists':('player_assists',[-1,-2]),'three-made':('player_threes',[-1])}
rows=json.load(open('live_nba_alt/nba_rows.json'))
C=[]
for r in rows:
    if r['raw_type'] not in MAP: continue
    mkey,steps=MAP[r['raw_type']]; nm=norm(r['player'])
    if nm in pdf or nm in INJ or nm in RB: continue
    po=P.get(nm)
    if not po or po.get('injury_effective_status') not in ('Not listed','Available',None) or po.get('cold_start'): continue
    mk=po.get('markets',{}).get(mkey)
    if not mk or not mk.get('pmf'): continue
    gi=GI.get(po['event_id'],{})
    if gi.get('state')!='pre': continue
    op,up=r.get('over_price'),r.get('under_price')
    if not op or not up: continue
    pmf=mk['pmf']; mean=float(mk['mean']); sd=max(float(mk['predictive_sd']),0.75)
    main=float(r['line'])
    pmo=(1/op)/((1/op)+(1/up))
    mkt_mean=main-inv(min(0.98,max(0.02,1-pmo)))*sd
    for d in steps:
        alt=main+d
        if alt<0.5: continue
        if r['raw_type']=='points' and alt<4.5: continue
        pm=pmf_over(pmf,alt); pk=1-ncdf((alt-mkt_mean)/sd)
        dec=round(1/(pk*1.04),2); m,k,_=se.leg_multiplier(dec)
        C.append(dict(player=r['player'],team=po['team'],short=gi['short'],stat=r['raw_type'],main=main,alt=alt,delta=d,
                      p_mod=pm,p_mkt=pk,m=m,ev=pm*m,mean=mean,over_dec=op,start_pt=r['start_pt']))
json.dump(C,open('live_nba_alt/cands16.json','w'))
# best per player among sensible rungs: mult>=0.5, market prob <=0.82 (avoid near-certain rungs Dabble likely hides)
best={}
for c in C:
    if c['m']<0.5 or c['p_mkt']>0.82: continue
    if c['player'] not in best or c['ev']>best[c['player']]['ev']: best[c['player']]=c
B=sorted(best.values(), key=lambda c:-c['ev'])
print(f"healthy players with a usable lowered-More rung: {len(B)}")
for i,c in enumerate(B,1):
    print(f"{i:2d}. {c['player']:<24} {c['team']:<3} {c['short']:<9} {c['stat']:<10} More {c['alt']:<4g} (main {c['main']:g}) proj {c['mean']:.1f} | mod {c['p_mod']*100:.1f}% mkt~{c['p_mkt']*100:.1f}% | est {c['m']}x | EV {c['ev']:.3f}")
