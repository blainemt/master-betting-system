"""Exp 40: scout-2026-11-30-86 (NBA extreme-path tail) on Kalshi in-game game-winner quotes. Prereg: exp40_PREREG.md
(written before in-game candles were fetched). READ-ONLY public Kalshi GETs. Paper/research only.
Usage: python3 exp40_scout86_tail.py fetch   -> caches in-game 1-min candles to exp40_cache/ (no outcomes used)
       python3 exp40_scout86_tail.py analyze -> exp40_scout86_results.json"""
import json, os, sys, random, time, datetime as dt, collections, urllib.request
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import exp37_match as M, exp37_fetch as F
C=os.path.join(H,'exp40_cache'); os.makedirs(C,exist_ok=True)
PT=dt.timezone(dt.timedelta(hours=-8)); iso=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
WIN={'NBA':4*3600,'NHL':4*3600,'NFL':int(4.5*3600)}
def universe():
    ev,_=M.load(); base=[]
    for r in ev:
        if r['season_type']!=2: continue
        S=iso(r['start']); m=r['markets'][r['home_code']]
        if abs((iso(m['occurrence_datetime'])-S).total_seconds()-3*3600)>360: continue
        gd=S.astimezone(PT).date()
        if not (dt.date(2026,10,1)<=gd<=dt.date(2026,11,29)): continue
        if m.get('result') not in ('yes','no'): continue
        base.append(dict(lg=r['lg'],series=r['series'],t=m['ticker'],S=int(S.timestamp()),gd=str(gd),y=1 if m['result']=='yes' else 0))
    return base
def ingame(b):
    f=os.path.join(C,f"ig_{b['t']}_{b['S']}.json")
    if os.path.exists(f): return json.load(open(f))
    a,e=b['S'],b['S']+WIN[b['lg']]
    d=F.get(f"{F.B}/series/{b['series']}/markets/{b['t']}/candlesticks?start_ts={a}&end_ts={e}&period_interval=1")
    v=[{'ts':c['end_period_ts'],'bid':(c.get('yes_bid') or {}).get('close_dollars'),'ask':(c.get('yes_ask') or {}).get('close_dollars')} for c in d.get('candlesticks',[])]
    json.dump(v,open(f,'w')); time.sleep(0.07); return v
fee=lambda p:0.07*p*(1-p)
def first_cross(cs,S,th):
    for c in cs:
        if c['ts']<S+300 or c['bid'] is None or c['ask'] is None: continue
        b,a=float(c['bid']),float(c['ask'])
        if b<=0 or a>=1 or a<b or a-b>0.05: continue
        m=(a+b)/2
        if m>=th-1e-9: return dict(lead='home',q=1-m,p_trail=1-b,p_lead=a,ts=c['ts'])
        if m<=1-th+1e-9: return dict(lead='away',q=m,p_trail=a,p_lead=1-b,ts=c['ts'])
    return None
def boot(rows,key,B=2000,seed=40):
    if not rows: return None
    by=collections.defaultdict(list)
    for r in rows: by[r['gd']].append(r[key])
    days=list(by); rng=random.Random(seed); ms=[]
    for _ in range(B):
        xs=[x for d in (rng.choice(days) for _ in days) for x in by[d]]
        ms.append(sum(xs)/len(xs))
    ms.sort(); mean=sum(r[key] for r in rows)/len(rows)
    return [round(100*mean,2),round(100*ms[int(.025*B)],2),round(100*ms[int(.975*B)-1],2)]
def cell(rows):
    n=len(rows)
    if not n: return dict(n=0)
    return dict(n=n,days=len({r['gd'] for r in rows}),losses=sum(r['L'] for r in rows),
                implied_loss_pts=round(100*sum(r['q'] for r in rows)/n,2),
                E_pts=boot(rows,'E'),FADE_c=boot(rows,'fade'),FOLLOW_c=boot(rows,'follow'),
                med_min_after_S=sorted((r['ts']-r['S'])/60 for r in rows)[n//2])
if __name__=='__main__':
    base=universe(); print('universe',len(base),collections.Counter(b['lg'] for b in base),file=sys.stderr)
    if sys.argv[1]=='fetch':
        for i,b in enumerate(base):
            ingame(b)
            if i%100==0: print(i,file=sys.stderr)
        sys.exit()
    out={'prereg':'exp40_PREREG.md','universe':dict(collections.Counter(b['lg'] for b in base))}
    for th in (0.95,0.90,0.97):
        rows=[]; nocross=collections.Counter()
        for b in base:
            cs=ingame(b); x=first_cross(cs,b['S'],th)
            if not x: nocross[b['lg']]+=1; continue
            lead_won = b['y']==1 if x['lead']=='home' else b['y']==0
            L=0 if lead_won else 1
            rows.append(dict(lg=b['lg'],gd=b['gd'],S=b['S'],ts=x['ts'],q=x['q'],L=L,E=L-x['q'],
                             fade=L-x['p_trail']-fee(x['p_trail']),follow=(1-L)-x['p_lead']-fee(x['p_lead'])))
        res={'no_cross':dict(nocross)}
        for lg in ('NBA','NHL','NFL'):
            R=[r for r in rows if r['lg']==lg]
            res[lg]={'TRAIN':cell([r for r in R if r['gd']<='2026-11-14']),'HOLDOUT':cell([r for r in R if r['gd']>='2026-11-15']),'ALL':cell(R)}
        out[f'theta_{th}']=res
    # pregame arm: S-2 favourite by mid (exp37 cache)
    pre={}
    for lo in (0.80,0.90):
        R=[]
        for b in base:
            cs=F.candles(b['series'],b['t'],b['S']-150*60,b['S']); best=None
            for c in cs:
                if c['ts']<=b['S']-120 and c['bid'] is not None and c['ask'] is not None: best=c
            if not best: continue
            bb,aa=float(best['bid']),float(best['ask'])
            if b['S']-120-best['ts']>1800 or bb<=0 or aa>=1 or aa-bb>0.05: continue
            m=(aa+bb)/2
            if m>=lo: L=1-b['y']; q=1-m; pf=aa
            elif m<=1-lo: L=b['y']; q=m; pf=1-bb
            else: continue
            R.append(dict(lg=b['lg'],gd=b['gd'],S=b['S'],ts=b['S'],q=q,L=L,E=L-q,fade=L-(1-pf)-fee(1-pf) if False else 0.0,follow=(1-L)-pf-fee(pf)))
        pre[f'fav_ge_{lo}']={lg:cell([r for r in R if r['lg']==lg]) for lg in ('NBA','NHL','NFL')}
    out['pregame_S-2']=pre
    json.dump(out,open(os.path.join(H,'exp40_scout86_results.json'),'w'),indent=1)
    print(json.dumps(out,indent=1))
