"""Transparent NHL assists-Under-0.5 model: shrunk per-player assist rate (2026-27 box scores) -> Poisson P(0), blended with shrunk empirical zero rate.
Boxscores: project data/raw/nhl_box (thru Nov 19) + nhl_box_new/ (Nov 20-27, fetched from api-web.nhle.com)."""
import json,glob,math,os,collections,unicodedata,re
def norm(s):
    s=''.join(ch for ch in unicodedata.normalize('NFKD',s or '') if not unicodedata.combining(ch)); s=re.sub(r"[.'’]","",s.lower()); s=re.sub(r"-"," ",s); return ' '.join(s.split())
def load():
    rows=[]
    for fp in glob.glob('/workspace/master-betting/data/raw/nhl_box/2026*.json')+glob.glob('nhl_box_new/*.json'):
        d=json.load(open(fp))
        if not d.get('playerByGameStats') or d.get('gameState') not in (None,'OFF','FINAL'): continue
        for side in('awayTeam','homeTeam'):
            for grp in('forwards','defense'):
                for p in d['playerByGameStats'][side].get(grp,[]):
                    try: m,s=p['toi'].split(':'); t=int(m)+int(s)/60
                    except Exception: continue
                    if t<=0: continue
                    rows.append(dict(pid=p['playerId'],date=d['gameDate'],team=d[side]['abbrev'],pos='D' if grp=='defense' else 'F',a=p['assists'],pts=p['points'],toi=t))
    seen=set(); out=[]
    for r in sorted(rows,key=lambda r:r['date']): out.append(r)
    return out
def fit(rows,before=None,K=12):
    h=[r for r in rows if before is None or r['date']<before]
    by=collections.defaultdict(list)
    for r in h: by[r['pid']].append(r)
    pri={}
    for pos in 'FD':
        x=[r for r in h if r['pos']==pos]; pri[pos]=(sum(r['a'] for r in x)/len(x), sum(r['a']==0 for r in x)/len(x))
    return by,pri
def p0(by,pri,pid,pos,last=None,K=12):
    g=by.get(pid,[]); 
    if last: g=g[-last:]
    n=len(g); A=sum(r['a'] for r in g); Z=sum(r['a']==0 for r in g)
    lam=(A+K*pri[pos][0])/(n+K); z=(Z+K*pri[pos][1])/(n+K)
    return 0.5*math.exp(-lam)+0.5*z, lam, z, n
if __name__=='__main__':
    rows=load(); print(len(rows),min(r['date'] for r in rows),max(r['date'] for r in rows))
    # walk-forward backtest, dates >= Nov 5
    dates=sorted({r['date'] for r in rows}); bins=collections.defaultdict(lambda:[0,0,0])
    for d in dates:
        if d<'2026-11-05': continue
        by,pri=fit(rows,d)
        for r in rows:
            if r['date']!=d: continue
            n=len(by.get(r['pid'],[]))
            if n<5: continue
            p,_,_,_=p0(by,pri,r['pid'],r['pos'])
            b=min(int(p*20)/20,.85); bins[b][0]+=1; bins[b][1]+=(r['a']==0); bins[b][2]+=p
    for b in sorted(bins): n,h,s=bins[b]; print(f'{b:.2f} n={n} hit={h/n:.3f} pred={s/n:.3f}')
