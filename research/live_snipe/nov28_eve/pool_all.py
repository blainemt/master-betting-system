import json, math, sys, collections
from datetime import datetime, timezone
sys.path.insert(0,'tonight')
from spec_helpers import key
NOW=datetime.now(timezone.utc)
USED=set(json.load(open('/tmp/eve_used_all.json')))
R=json.load(open('tonight/scored.json'))+json.load(open('tmrw/scored.json')); M={m['ticker']:m for m in json.load(open('tonight/markets_raw.json'))+json.load(open('tmrw/markets_raw.json'))}
GL=[]
for r in R:
    if r.get('kind')!='GAME' or r.get('raw_p') is None or r.get('push_p',0)>0: continue
    m=M[r['ticker']]; ya=float(m.get('yes_ask_dollars') or 0); yb=float(m.get('yes_bid_dollars') or 0)
    py=min(r['raw_p'],r['cal_p']); pn=1-max(r['raw_p'],r['cal_p'])
    for side,p,a,sz in (('yes',py,ya,float(m.get('yes_ask_size_fp') or 0)),('no',pn,round(1-yb,4) if yb>0 else 0,float(m.get('yes_bid_size_fp') or 0))):
        if p>=0.75 and 0.70<=a<=0.95 and a<p and p-a<0.08 and sz>=10 and m.get('status')=='active':
            GL.append(dict(ticker=r['ticker'],event=r['event'],series=r['series'],sport=r['sport'],game=r['game'],start_utc=r['start_utc'],tip_pt=r['tip_pt'],leg=('NOT: ' if side=='no' else '')+r['leg'],line=r['line'],side=side,price=a,ask_now=a,kind='GAME',market=r['market'],player=r['player'],team=r['team'],raw_p=r['raw_p'],cal_p=r['cal_p'],p=p,gap=p-a,ask_size=sz,p_method='team-score sims; min(raw,cal) YES / 1-max NO'))
def ok(c):
    g,l=c['game'],c['leg']
    if c['sport']=='nhl': return c['market']=='SPREAD'
    if c['market']=='TOTAL': return c['ask_now']>=0.88 and l.startswith('Full Game: Over')
    if c['market']=='ML': return False
    if g=='PHI @ HOU': return l.startswith('Houston over')
    if g=='IND @ CHI': return not l.startswith('Chicago over')
    if g=='OKC @ MIL': return c['market']=='SPREAD'
    return True
GL=[c for c in GL if ok(c)]
PR=[dict(c,kind='PROP') for c in json.load(open('props/pool.json'))['U']]
NFL=[dict(c,kind='PROP') for c in json.load(open('nfl29/pool_nfl.json'))]
def fine(c):
    mins=(datetime.fromisoformat(c['start_utc'].replace('Z','+00:00'))-NOW).total_seconds()/60
    return mins>=45 and c['p']>=0.75 and c['ask_now']<c['p'] and c['p']-c['ask_now']<0.08 and c['ask_size']>=10
ALL=[c for c in GL+PR+NFL if fine(c)]
for c in ALL: c['used_today']=c['ticker'] in USED
json.dump(ALL,open('pool_all.json','w'),indent=1,default=str)
print('GL',len(GL),'PR',len(PR),'NFL',len(NFL),'ALL',len(ALL))
print(collections.Counter((c['sport'],c['kind'],c['used_today']) for c in ALL))
for c in sorted(ALL,key=lambda c:(c['tip_pt'],c['game'],-c['p'])):
    print(c['tip_pt'][5:16],c['game'],c['leg'][:55],c['ask_now'],round(c['p'],3),'U' if c['used_today'] else '')
