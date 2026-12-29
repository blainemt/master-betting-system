"""Dec 1 2026 forced-attempt parlay: accept best passing quote on OUR OWN rfq for one tag (argv: tag1 [tag2 ...] = variants of ONE ticket; places at most one)."""
import json,time,sys,re,math,urllib.request,subprocess
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); sys.path.insert(0,'/workspace/master-betting')
import kq
from research.live_snipe.preplacement_check import kalshi_taker_fee
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); uid='<redacted>'; SELF='<redacted>'; EVMIN=0.40
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
R=json.load(open('rfqs.json')); tags=sys.argv[1:]
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def bal():
    for i in range(5):
        s,b=kq.req('GET',P+'/portfolio/balance')
        if 'balance_breakdown' in b: return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}
        time.sleep(2)
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
te=now()
EHN=J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries'); EH={norm(x['athlete']['displayName']):x.get('status') for t in EHN.get('injuries',[]) for x in t.get('injuries',[])}
E_=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
EI={norm(x['athlete']['displayName']):x.get('status') for t in E_.get('injuries',[]) for x in t.get('injuries',[])}
# newest official PDF
rep=None
for t in ('10_00PM','09_30PM','09_00PM','08_30PM','08_00PM','07_30PM','07_00PM','06_30PM'):
    try:
        d=urllib.request.urlopen(urllib.request.Request(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-01_{t}.pdf',headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read(); open('rep_now.pdf','wb').write(d); rep=t; break
    except Exception: continue
subprocess.run(['pdftotext','-layout','rep_now.pdf','rep_now.txt'])
REP={}
for ln in open('rep_now.txt'):
    for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
        last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm(m.group(2)+' '+last)]=m.group(3)
FX={'NY':'NYK','UTAH':'UTA','GS':'GSW','SJ':'SJS','NJ':'NJD'}; ST={}
for sp in ('basketball/nba','hockey/nhl'):
  for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261201')['events']:
    c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
    stt=e['status']['type']['state']
    if stt=='pre' and datetime.fromisoformat(e['date'].replace('Z','+00:00'))<=datetime.now(timezone.utc): stt='tip time passed'
    ST[FX.get(t['away'],t['away'])+FX.get(t['home'],t['home'])]=stt
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
b1=bal(); cands=[]
for tag in tags:
    r=R[tag]; bad=[]
    for g in r['games']:
        if ST.get(g)!='pre': bad.append((g,'not pregame',ST.get(g)))
    for l in r['legs']:
        nba=l['ticker'].startswith('KXNBA'); rs=REP.get(norm(l['leg']),'not listed') if nba else 'n/a (no official NHL feed)'; es=(EI if nba else EH).get(norm(l['leg']),'not listed'); l['injury_at_entry']=f'official NBA PDF {rep} ET edition: {rs}; ESPN {"NBA" if nba else "NHL"} injuries {te}: {es}'
        if (nba and rs not in('not listed','Available')) or es not in('not listed','Active'): bad.append((l['leg'],rs,es))
    if bad: print(tag,'BAD',bad); r['bad']=bad; continue
    for x in quotes(r['rfq']):
        age=(datetime.now(timezone.utc)-datetime.fromisoformat(x['created_ts'].replace('Z','+00:00'))).total_seconds()
        y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp']); allin=n*y+kalshi_taker_fee(y,n)
        tick=0.0001 if y<0.1 else 0.001; y5=max(y-1*tick,tick); allin5=n*y5+kalshi_taker_fee(y5,n)
        pct=(1/y)/r['posted_mult']; ev=r['cal_joint']*n/allin
        why=[]
        if age>=80: why.append('quote age %d>=80s'%age)
        if not pct>=0.40: why.append('pct<40%')
        if allin<1.0: why.append('allin<$1')
        if allin5<1.0: why.append('allin could drop <$1')
        if ev<EVMIN: why.append(f'EV {ev:.3f}<{EVMIN}')
        if b1[1]<allin+0.05: why.append('shard1 cash short')
        cands.append(dict(tag=tag,x=x,age=age,y=y,n=n,allin=allin,allin5=allin5,pct=pct,ev=ev,why=why))
ok=[c for c in cands if not c['why']]
print('cands',len(cands),'ok',len(ok))
for c in sorted(cands,key=lambda c:-c['ev'])[:6]: print(c['tag'],round(c['age']),c['y'],c['n'],round(c['allin'],4),round(c['allin5'],4),round(c['pct'],3),round(c['ev'],3),c['why'])
if not ok:
    open(LOG,'a').write(json.dumps(dict(ts_pt=now(),source='dec01_hp_forced',event='skip',tags=tags,best=[{k:v for k,v in c.items() if k!='x'} for c in sorted(cands,key=lambda c:-c['ev'])[:3]]),default=str)+'\n'); sys.exit(1)
c=max(ok,key=lambda c:c['n']); tag=c['tag']; r=R[tag]; x=c['x']; y=c['y']
rec={k:v for k,v in r.items()}; rec.update(ts_pt=now(),source='dec01_hp_forced',label='forced attempt/high-payout',chosen_quote={k:v for k,v in x.items() if k!='creator_id'},quote_age_s=round(c['age']),pct_of_posted_quote=round(c['pct'],4),cal_EV_quote=round(c['ev'],3),est_allin=round(c['allin'],4),est_allin_5ticks_better=round(c['allin5'],4),official_pdf=rep,espn_inj_recheck_pt=te)
st,resp=kq.req('PUT',P+f"/communications/rfqs/{r['rfq']}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',tag,st,resp)
F=[]
for i in range(12):
    time.sleep(3); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={r['mve']}&limit=50")
    F=[z for z in f.get('fills') or [] if z.get('market_ticker')==r['mve']]
    if F: break
if not F:
    print(tag,'NO FILL SEEN'); rec.update(placed=False,accept=(st,resp)); open(LOG,'a').write(json.dumps(dict(rec,event='accept_nofill'),default=str)+'\n'); sys.exit(1)
oid=F[0]['order_id']; s,f2=kq.req('GET',P+f"/portfolio/fills?order_id={oid}&limit=50"); F2=[z for z in f2.get('fills') or [] if z.get('order_id')==oid] or F
cnt=sum(float(z['count_fp']) for z in F2); cost=sum(float(z['count_fp'])*float(z['yes_price_dollars']) for z in F2); fe=sum(float(z['fee_cost']) for z in F2)
s,o=kq.req('GET',P+f"/portfolio/orders/{oid}"); b2=bal(); yp=cost/cnt
rec.update(placed=True,event='accept_fill',order_id=oid,fills=F2,order=o.get('order'),contracts=cnt,fill_yes_price=round(yp,6),fee=fe,cost=round(cost,4),stake_allin=round(cost+fe,4),payout_if_win=cnt,
    filled_allin_mult=round(cnt/(cost+fe),2),filled_pct_of_posted=round((1/yp)/r['posted_mult'],4),cal_EV_filled=round(r['cal_joint']*cnt/(cost+fe),3),cash_before=b1,cash_after=b2)
print('FILLED',tag,{k:rec[k] for k in('order_id','contracts','fill_yes_price','fee','stake_allin','filled_allin_mult','filled_pct_of_posted','cal_EV_filled','cash_after')},flush=True)
open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); json.dump(rec,open(f'placed_{tag}.json','w'),indent=1,default=str)
