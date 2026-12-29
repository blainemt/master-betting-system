import json, math, sys, collections
from datetime import datetime, timezone
sys.path.insert(0,'.')
from spec_helpers import key
NOW=datetime.now(timezone.utc)
R=json.load(open('scored.json')); M={m['ticker']:m for m in json.load(open('markets_raw.json'))}
GL=[]
for r in R:
    if r.get('raw_p') is None or r.get('push_p',0)>0: continue
    m=M[r['ticker']]; ya=float(m.get('yes_ask_dollars') or 0); yb=float(m.get('yes_bid_dollars') or 0)
    py=min(r['raw_p'],r['cal_p']); pn=1-max(r['raw_p'],r['cal_p'])
    for side,p,a,sz in (('yes',py,ya,float(m.get('yes_ask_size_fp') or 0)),('no',pn,round(1-yb,4) if yb>0 else 0,float(m.get('yes_bid_size_fp') or 0))):
        if p>=0.70 and 0.70<=a<=0.95 and a<=p and p-a<0.25 and sz>=10 and m.get('status')=='active':
            GL.append(dict(ticker=r['ticker'],event=r['event'],series=r['series'],sport=r['sport'],game=r['game'],start_utc=r['start_utc'],tip_pt=r['tip_pt'],leg=('NOT: ' if side=='no' else '')+r['leg'],line=r['line'],side=side,price=a,ask_now=a,kind='GAME',market=r['market'],player=r['player'],team=r['team'],raw_p=r['raw_p'],cal_p=r['cal_p'],p=p,gap=p-a,ask_size=sz,p_method='team-score sims; min(raw,cal) YES / 1-max NO'))
def ok(c):
    g,l=c['game'],c['leg']
    if c['sport']=='nhl': return c['market']=='SPREAD'
    if c['market']=='TOTAL': return c['ask_now']>=0.88 and l.startswith('Full Game: Over')
    if c['market']=='ML': return False
    if g=='PHI @ HOU': return l.startswith('Houston over')
    if g=='IND @ CHI': return not l.startswith('Chicago over')
    if g=='ORL @ WSH': return not l.startswith('Orlando over')
    if g=='OKC @ MIL': return c['market']=='SPREAD'
    if g=='BKN @ CHA': return not l.startswith('Charlotte over')
    return True
GL=[c for c in GL if ok(c)]
PR=[c for c in json.load(open('../nov28_big/pool.json'))['U'] if c['ask_now']<=c['p'] and c['ask_size']>=10]
ALL=[c for c in GL+PR if (datetime.fromisoformat(c['start_utc'].replace('Z','+00:00'))-NOW).total_seconds()/60>=25]
def slot(c): return (c['game'],c['market'],c.get('team') if c['market']=='TEAM_TOTAL' else '', key(c['player']) if c['kind']=='PROP' else '')
def sc(c): return math.log(1/c['ask_now'])/math.log(1/c['p'])
def build(pmin,per=2,prefer_gl=True):
    by=collections.defaultdict(list)
    for c in ALL:
        if c['p']>=pmin: by[c['game']].append(c)
    legs=[]
    for g,v in by.items():
        # within a slot keep the one with best multiplier-per-risk; prefer game lines
        best={}
        for c in v:
            s=slot(c)
            if s not in best or c['ask_now']<best[s]['ask_now']: best[s]=c
        v=sorted(best.values(),key=lambda c:(-(c['kind']=='GAME') if prefer_gl else 0, c['ask_now']))
        # NBA: spread first, then one of total/team total
        pick=[];seen=set()
        for c in v:
            if len(pick)>=per: break
            mk=c['market'] if c['kind']=='GAME' else 'P'
            if mk in seen and mk!='P': continue
            if c['kind']=='GAME' and mk in('TOTAL','TEAM_TOTAL') and ({'TOTAL','TEAM_TOTAL'}&seen): continue
            pick.append(c); seen.add(mk)
        legs+=pick
    return legs
def summ(legs):
    pa=math.prod(c['ask_now'] for c in legs); mj=math.prod(c['p'] for c in legs)
    return dict(n=len(legs),gl=sum(c['kind']=='GAME' for c in legs),posted=round(1/pa),mj=mj,fair=round(1/mj),minp=round(min(c['p'] for c in legs),3),games=len({c['game'] for c in legs}),first=min(c['tip_pt'] for c in legs)[11:16],last=max(c['tip_pt'] for c in legs)[11:16])
if __name__=='__main__':
    print('pool GL',len(GL),'props',len(PR),'usable',len(ALL))
    for pm in (0.85,0.82,0.80,0.78,0.75,0.72,0.70):
        L=build(pm); print(pm,summ(L))
        json.dump(L,open(f'legs_SD_{int(pm*100)}.json','w'),indent=1,default=str)
