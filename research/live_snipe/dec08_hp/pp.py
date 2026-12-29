"""Dec 8 period-market tickets (Blaine 3:58/3:59 PM): NHL 1P / NBA 1Q-1H legs, market_fallback p=side ask. usage: pp.py TAG TARGET GAMES(comma) POSTED [TYPES]"""
import sys,os,json,math,time,urllib.request
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/tmp')
import kq
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from research.live_snipe.preplacement_check import kalshi_taker_fee
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles')
TAG,TGT,GAMES,POSTED=sys.argv[1],int(sys.argv[2]),sys.argv[3].split(','),float(sys.argv[4])
TYPES=(sys.argv[5] if len(sys.argv)>5 else 'tot0,tot2n,sprn,tien,wnn').split(',')
EXCL=set(x for x in os.environ.get('EXCL','').split(',') if x)
TC=int(os.environ.get('TC','10500')); MAXUSE=3
now=lambda: datetime.now(PT).isoformat(timespec='seconds')
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
FX={'NY':'NYK','UTAH':'UTA','GS':'GSW','SJ':'SJS','NJ':'NJD','SA':'SAS','NO':'NOP','WSH':'WAS'}
def pre_games():
    ok={}
    for sp,lg in (('basketball/nba','nba'),('hockey/nhl','nhl')):
        for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261208')['events']:
            c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
            code=(FX.get(t['away'],t['away'])+FX.get(t['home'],t['home'])) if lg=='nba' else t['away']+('UTA' if t['home']=='UTAH' else t['home'])
            ok[code]=(e['status']['type']['state']=='pre')
    return ok
def refresh():
    L=[]
    for ser in ('KXNCAAMB1HTOTAL','KXNCAAMB1HSPREAD','KXNCAAMB1H','KXNBA1QTOTAL','KXNBA1QSPREAD','KXNBA1Q','KXNBA1HTOTAL','KXNBA1HSPREAD','KXNBA1H'):
        s,m=kq.req('GET',f'{P}/markets?series_ticker={ser}&status=open&limit=300')
        for x in m.get('markets',[]):
            if '26DEC08' in x['ticker']: L.append(dict(t=x['ticker'],ev=x['event_ticker'],ser=ser,ya=float(x['yes_ask_dollars']),na=float(x['no_ask_dollars']),yb=float(x['yes_bid_dollars']),nb=float(x['no_bid_dollars']),sub=x.get('yes_sub_title'),game=x['event_ticker'].split('26DEC08')[1]))
    return L
CAP=float(os.environ.get('CAP','0.90'))
TIPS={l['game']:l['tip'] for l in json.load(open('half_pool.json'))}
def tip_ok(g):
    t=TIPS.get(g)
    if not t: return False
    t=datetime.fromisoformat(t[:25].replace('~est',''))
    return (t-datetime.now(timezone.utc)).total_seconds()>=float(os.environ.get('MINLEAD_MIN','10'))*60
def nba_ladders(L,okg):
    import re,collections
    G=collections.defaultdict(list)
    for l in L:
        g=l['game']
        if g not in GAMES or not tip_ok(g) or (g in okg and not okg[g]): continue
        if l['ser'] in('KXNCAAMB1H','KXNBA1Q','KXNBA1H'):
            if l['t'].endswith('-TIE'): continue
            if l['t'].endswith('-MEM'): continue
            G[(l['ser'],g,'W')].append((0,l)); continue
        m=re.match(r'(.*?)(\d+)$',l['t'])
        if not m: continue
        fam=(l['ser'],g,'S' if 'SPREAD' in l['ser'] else 'T')
        G[fam].append((int(m.group(2)),l))
    out=[]
    for k,v in G.items():
        opts=[]
        for r,l in v:
            mem_yes=bool(re.search(r'-MEM\d*$',l['t']))
            for side,ask,bid in (('yes',l['ya'],l['yb']),('no',l['na'],l['nb'])):
                if side=='yes' and mem_yes: continue
                if k[2]=='W' and side=='no': continue
                if ask<=CAP and ask>=0.40 and ask-bid<=float(os.environ.get("MAXSPRD","0.07")): opts.append((ask,side,l))
        if not opts: continue
        ask,side,l=max(opts,key=lambda o:o[0])
        out.append(dict(ticker=l['t'],ev=l['ev'],side=side,ask=ask,game=l['game'],kind=k[0].replace('KXNCAAMB','CBB').replace('KXNBA','NBA')+'_'+k[2],sub=l['sub'],ser=l['ser']))
    return out
def cands(L,okg):
    if 'nba' in TYPES: return [c for c in nba_ladders(L,okg) if os.environ.get('ALLOWQ','1,H,2')]
    out=[]
    for l in L:
        g=l['game']
        if g not in GAMES or not okg.get(g,True): continue
        t=l['t']; sr=l['ser']
        def add(kind,side,ask,bid):
            if ask>=0.97 or ask<0.45 or ask-bid>0.04: return
            out.append(dict(ticker=l['t'],ev=l['ev'],side=side,ask=ask,game=g,kind=kind,sub=l['sub'],ser=sr))
        if sr=='KXNHL1PTOTAL':
            r=t.rsplit('-',1)[1]
            if r=='1' and 'tot0' in TYPES: add('tot0','yes',l['ya'],l['yb'])
            if r=='3' and 'tot2n' in TYPES: add('tot2n','no',l['na'],l['nb'])
            if r=='2' and 'tot1n' in TYPES: add('tot1n','no',l['na'],l['nb'])
        elif sr=='KXNHL1PSPREAD' and 'sprn' in TYPES: add('sprn','no',l['na'],l['nb'])
        elif sr=='KXNHL1P':
            if t.endswith('-TIE') and 'tien' in TYPES: add('tien','no',l['na'],l['nb'])
            elif 'wnn' in TYPES: add('wnn','no',l['na'],l['nb'])
        elif sr.startswith('KXNBA'):
            if 'nba' in TYPES: add('nba','no' if l['ya']<0.5 else 'yes',l['na'] if l['ya']<0.5 else l['ya'],l['nb'] if l['ya']<0.5 else l['yb'])
    return out
def used_counts():
    import glob,collections
    c=collections.Counter()
    for f in glob.glob('placed_*.json'):
        try: c.update({l['ticker'] for l in json.load(open(f))['legs']})
        except Exception: pass
    return c
def build(L,okg):
    C=cands(L,okg); U=used_counts()
    C=[c for c in C if c['ticker'] not in EXCL and U[c['ticker']]<MAXUSE]
    # at most one team-win NO per game and one NHL tie per game; sort safest first
    C.sort(key=lambda c:-c['ask'])
    sel=[];prod=1.0;seenw=set()
    for c in C:
        if c['kind']=='wnn':
            if c['game'] in seenw: continue
            seenw.add(c['game'])
        sel.append(c); prod*=c['ask']
        if 1/prod>=POSTED and len(sel)>=4: break
    return sel,1/prod
okg=pre_games(); L=refresh()
for _cap in [float(x) for x in os.environ.get('CAPS',str(CAP)).split(',')]:
    CAP=_cap; sel,posted=build(L,okg)
    if posted>=POSTED: break
print('CAP used',CAP)
print(TAG,'legs',len(sel),'games',sorted({c['game'] for c in sel}),'posted',round(posted,1),flush=True)
if posted<0.6*TGT or len(sel)<4: print('too low/few'); sys.exit(5)
if os.environ.get('DRY'): 
    for c in sel: print(c['ticker'],c['side'],c['ask']); sys.exit()
# create MVE (drop legs that Kalshi rejects as duplicated)
for _ in range(80):
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=c['ticker'],event_ticker=c['ev'],side=c['side']) for c in sel],with_market_payload=False))
    if s==200: break
    d=str(j.get('error',{}).get('details',''))
    bad=[t for t in d.split(',') if t]
    print('create fail',s,str(j)[:200]);
    drop=[c for c in sel if c['ticker'] in bad[:1]] if bad else sel[-1:]
    sel=[c for c in sel if c not in drop]
else: sys.exit(2)
posted=1/math.prod(c['ask'] for c in sel); print('after dedup legs',len(sel),'posted',round(posted,1),flush=True)
mt=j['market_ticker']; okg2=pre_games()
if not all(okg2.get(c['game'],True) and tip_ok(c['game']) for c in sel): print('GAME STARTED before RFQ'); sys.exit(6)
s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
if s==409 and os.environ.get('CLEAN409'):
    s2,x=kq.req('GET',P+f'/communications/rfqs?market_ticker={mt}&status=open&limit=20')
    me='d627b2a9a3d29b0ef4a36a7281619b24eee2ac7ac8534c41963771d69cf13d57'
    for q in x.get('rfqs') or []:
        if q.get('creator_id')==me: print('deleting orphan',q['id'],kq.req('DELETE',P+f"/communications/rfqs/{q['id']}")[0])
    sys.exit(3)
if s not in(200,201): print('rfq fail',s,r); sys.exit(3)
rid=r['id']; print('RFQ',TAG,rid,mt,flush=True)
s,u=kq.req('GET',P+'/communications/id'); uid=u.get('communications_id')
def bal():
    for _ in range(8):
        s,b=kq.req('GET',P+'/portfolio/balance')
        if 'balance_breakdown' in b: return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}
        time.sleep(2)
    return {}
SEEN={}; best=None; t0=time.time(); b1=None
def qlist():
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    out=[]
    for x in q.get('quotes') or []:
        if x.get('rfq_id')!=rid or x.get('status')!='open' or x.get('no_bid_dollars') is None: continue
        y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp'])
        if not 0<y<1: continue
        allin=n*y+kalshi_taker_fee(y,n); out.append(dict(x=x,y=y,n=n,allin=allin,mult=n/allin,pct=(1/y)/posted))
    return out
WAIT=int(os.environ.get('WAIT','75')); MINSHOP=int(os.environ.get('SHOP','25')); chosen=None
while time.time()-t0<WAIT:
    Q=qlist()
    for c in Q: SEEN[c['x']['id']]=c
    ok=[c for c in Q if 1.0<=c['allin']<=1.10]
    if ok and time.time()-t0>=MINSHOP and (len(SEEN)>=2 or time.time()-t0>=45):
        chosen=max(ok,key=lambda c:c['mult']); break
    time.sleep(5)
def logq(acc,reason):
    open('rfq_quotes.jsonl','a').write(json.dumps(dict(ts=now(),tag=TAG,rfq_id=rid,mve=mt,legs=[dict(ticker=c['ticker'],side=c['side'],side_ask=c['ask'],p=c['ask'],p_source='market_fallback',kind=c['kind']) for c in sel],ask_product=math.prod(c['ask'] for c in sel),posted_mult=round(posted,2),n_quotes=len(SEEN),
      all_quotes=[dict(implied_mult=round(1/c['y'],2),allin_mult=round(c['mult'],2),allin=round(c['allin'],4),pct_of_posted=round(c['pct'],3)) for c in sorted(SEEN.values(),key=lambda c:-c['mult'])],accepted=acc,reason=reason))+'\n')
if not chosen or os.environ.get('PROBE'):
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); logq(False,'probe only (no accept)' if os.environ.get('PROBE') else 'no acceptable quote (all-in outside 1.00-1.10 or none)'); print('NO QUOTE/PROBE',len(SEEN),[(round(c['mult'],1),round(c['allin'],3)) for c in SEEN.values()]); sys.exit(1)
okg3=pre_games()
bad=[c['game'] for c in sel if not (okg3.get(c['game'],True) and tip_ok(c['game']))]
if bad: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); logq(False,'game started before accept: '+','.join(bad)); print('GAME STARTED',bad); sys.exit(7)
if sum(bal().values())-chosen['allin']<0 or bal().get(1,0)<chosen['allin']+0.02: print('cash short'); sys.exit(12)
x=chosen['x']; st,resp=kq.req('PUT',P+f"/communications/rfqs/{rid}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,resp,flush=True)
F=[]
for i in range(12):
    time.sleep(3); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={mt}&limit=50"); F=[z for z in f.get('fills') or [] if z.get('market_ticker')==mt]
    if F: break
kq.req('DELETE',P+f'/communications/rfqs/{rid}')
if not F: logq(False,'accepted but no fill seen'); print('NO FILL SEEN'); sys.exit(1)
oid=F[0]['order_id']; cnt=sum(float(z['count_fp']) for z in F); cost=sum(float(z['count_fp'])*float(z['yes_price_dollars']) for z in F); fe=sum(float(z['fee_cost']) for z in F); allin=cost+fe
s,o=kq.req('GET',P+f'/portfolio/orders/{oid}')
rec=dict(tag=TAG,ts_pt=now(),source='dec08_hp/pp.py',event='accept_fill',order_id=oid,mve=mt,ticker=mt,rfq=rid,contracts=cnt,fill_yes_price=round(cost/cnt,6),fee=fe,stake_allin=round(allin,4),filled_allin_mult=round(cnt/allin,2),pct_of_posted=round((cnt/allin)/posted,4),posted_mult=round(posted,2),
  model_floor=None,target_multiple=TGT,slate_date='2026-12-08',paper=False,forced_attempt=True,market_fallback=True,label='forced_attempt; half-game markets (NCAAB 1H, NBA 1Q/1H) market_fallback p=side ask, no half/quarter model',under_target=(cnt/allin<0.70*TGT),cell=f'{TGT}x period (no floor)',
  order_status=o['order']['status'],cash_after=bal(),
  legs=[dict(sport='cbb' if 'NCAAMB' in c['ser'] else 'nba',ticker=c['ticker'],ev=c['ev'],game=c['game'],side=c['side'],ask=c['ask'],side_ask=c['ask'],model_p=None,cal_p=None,p=c['ask'],p_source='market_fallback',kind=c['kind'],leg=c['sub'],market=c['ser'],line='',tip=None) for c in sel])
json.dump(rec,open(f'placed_{TAG}.json','w'),indent=1,default=str); logq(True,'accepted'); print('FILLED',{k:rec[k] for k in('order_id','contracts','stake_allin','filled_allin_mult','pct_of_posted','order_status','cash_after')})
open('/workspace/master-betting/data/real_kalshi_combos.jsonl','a').write(json.dumps(dict(rec,ticket_id=TAG,placer='research/live_snipe/dec08_hp/pp.py'),default=str)+'\n')
