import json, math, collections, sys
from datetime import datetime, timezone
NOW=datetime.now(timezone.utc)
PMK=float(sys.argv[1]) if len(sys.argv)>1 else 0.90
CPER=int(sys.argv[2]) if len(sys.argv)>2 else 2
TAG=sys.argv[3] if len(sys.argv)>3 else 'X'
S=json.load(open('college_sched.json'))
C=json.load(open('college_raw.json'))
KIND={'SPREAD':'SPREAD','TOTAL':'TOTAL','TEAMTOTAL':'TEAM_TOTAL','GAME':'ML'}
legs_c=[]
for m in C:
    sp='cfb' if m['ticker'].startswith('KXNCAAF') else 'cbb'
    code=m['event_ticker'].split('-')[1][7:]
    g=S.get(f'{sp}|{code}')
    if not g or g['state']!='pre': continue
    st=datetime.fromisoformat(g['start'].replace('Z','+00:00'))
    if (st-NOW).total_seconds()<25*60: continue
    if m.get('status')!='active': continue
    kind=KIND[m['ticker'].split('-')[0].replace('KXNCAAF','').replace('KXNCAAMB','')]
    ya=float(m.get('yes_ask_dollars') or 0); yb=float(m.get('yes_bid_dollars') or 0)
    if ya<=0 or yb<=0 or ya-yb>0.03: continue
    mid=(ya+yb)/2
    title=m.get('yes_sub_title') or m['ticker']
    for side,p,a,sz in (('yes',mid,ya,float(m.get('yes_ask_size_fp') or 0)),('no',1-mid,round(1-yb,4),float(m.get('yes_bid_size_fp') or 0))):
        if kind in ('TOTAL','TEAM_TOTAL') and side=='no': continue  # overs on low totals only
        if kind=='ML': continue
        if p<PMK or not (0.85<=a<=0.97) or sz<10: continue
        legs_c.append(dict(ticker=m['ticker'],event=m['event_ticker'],series=m['ticker'].split('-')[0],sport=sp,game=g['name'],start_utc=g['start'],tip_pt=st.astimezone().isoformat(),leg=('NOT: ' if side=='no' else '')+title,side=side,price=a,ask_now=a,kind='GAME',market=kind,player=title,team='',p=p,p_method='MARKET-IMPLIED mid (Blaine-approved for CFB/CBB)',ask_size=sz,slack_ok=True,slack_cents=3))
# college: per game best spread + best total/team total, each = lowest ask among p>=PMK
byg=collections.defaultdict(dict)
for c in legs_c:
    sl='SP' if c['market']=='SPREAD' else ('TO' if c['market']=='TOTAL' else 'TT'+c['ticker'].split('-')[-1].rstrip('0123456789'))
    cur=byg[c['game']].get(sl)
    if cur is None or c['ask_now']<cur['ask_now']: byg[c['game']][sl]=c
college=[]
for g,d in byg.items(): college+=sorted(d.values(),key=lambda c:c['ask_now'])[:CPER]
# NBA/NHL from our model (game lines only), p>=0.80, softest-with-multiplier per slot, up to 3/game
sys.path.insert(0,'../nov28_altgames')
import os; os.chdir('../nov28_altgames')
exec(open('sameday.py').read().split("def slot")[0])
os.chdir('../nov28_glonly')
G=[c for c in ALL if c['kind']=='GAME' and c['p']>=0.80]
slots={}
for c in G:
    s=(c['game'],c['market'],c['team'] if c['market']=='TEAM_TOTAL' else '')
    if s not in slots or c['ask_now']<slots[s]['ask_now']: slots[s]=c
pro=list(slots.values())
legs=pro+college
pa=math.prod(c['ask_now'] for c in legs); mj=math.prod(c['p'] for c in legs)
cnt=collections.Counter(c['game'] for c in legs)
print(TAG,'n',len(legs),'pro',len(pro),'college',len(college),collections.Counter(c['sport'] for c in legs),'games',len(cnt),'max/game',cnt.most_common(1)[0][1],'posted',round(1/pa),'joint',f'{mj:.4%}','minp',round(min(c['p'] for c in legs),3),'first',min(c['start_utc'] for c in legs),'last',max(c['start_utc'] for c in legs))
json.dump(legs,open(f'legs_{TAG}.json','w'),indent=1,default=str)
