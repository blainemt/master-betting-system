#!/usr/bin/env python3
"""Last attempt before 6:55 PT: T100a-like 18-leg ~25x posted stacks
(avoid the 0.66 ORL over that makers haircut). One $1.50, one $1.00.
Fair >=60%. Every leg already 75%+ from prior pool."""
import json, time, math, os, sys
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

exec(open('/tmp/kq.py').read().split('import sys')[0])
_req0 = req
def req(m, path, body=None):
    for i in range(5):
        try:
            return _req0(m, path, body) if body is not None else _req0(m, path)
        except Exception:
            if m not in ('GET','DELETE') or i==4: raise
            time.sleep(2)

PT=ZoneInfo('America/Los_Angeles')
D='/workspace/master-betting/research/grok_work/safe_alt_stack_2026-11-10'
LOG=D+'/place_t100alike.jsonl'
GUARD=D+'/placed_three.json'
uid='<redacted>'
FEE_K=0.07; MIN_RATIO=0.60
MIN_COLLECT_S=22.0; MAX_COLLECT_S=35.0
MIN_MINUTES_TO_START=5
DEADLINE=datetime(2026,11,10,18,55,tzinfo=PT)
COLLECTION='KXMVECROSSCATEGORY-R'
SELF_PREFIX='<redacted>'

def P(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)
def log(**k): open(LOG,'a').write(json.dumps(dict(ts=time.time(),ts_pt=datetime.now(PT).isoformat(),**k),default=str)+'\n')
def guard(): return json.load(open(GUARD)) if os.path.exists(GUARD) else {}
def sg(k,v):
    G=guard(); G[k]=v
    json.dump(G, open(GUARD,'w'), indent=1, default=str)
def allin_mult(y):
    if not y or y<=0: return 0.0
    return 1.0/(y*(1.0+FEE_K*(1.0-y)))
def payout_ratio(y,pa):
    if not y or y<=0 or not pa or pa<=0: return 0.0
    return (1.0/y)/(1.0/pa)
def existing(mt):
    F=[x for x in req('GET',f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50')[1].get('fills',[]) if x['market_ticker']==mt]
    Pp=[x for x in req('GET',f'/trade-api/v2/portfolio/positions?ticker={mt}&limit=50')[1].get('market_positions',[]) if x.get('ticker')==mt and float(x.get('position_fp',x.get('position',0)) or 0)!=0]
    O=[x for x in req('GET',f'/trade-api/v2/portfolio/orders?ticker={mt}&limit=50')[1].get('orders',[]) if x.get('ticker')==mt and x.get('status') in ('resting','executed')]
    return F,Pp,O

now_pt=datetime.now(PT)
P('start t100alike', now_pt.isoformat())
if now_pt>=DEADLINE:
    P('past deadline'); sys.exit(1)
G0=guard()
if (G0.get('T150') or {}).get('order_id') and (G0.get('T100b') or {}).get('order_id'):
    P('already done'); sys.exit(0)
s,b=req('GET','/trade-api/v2/portfolio/balance')
P('balance', b.get('balance_dollars'))

# load all unique legs from prior ticket files
by_t={}
for fn in ['ticket_T150_final.json','ticket_T100a_final.json','ticket_T100b_final.json','ticket_T150_14.json','ticket_T100c.json']:
    p=D+'/'+fn
    if not os.path.exists(p): continue
    t=json.load(open(p))
    for r in t['legs']:
        by_t[r['ticker']]=r

def get(*substrings, game=None):
    hits=[]
    for r in by_t.values():
        if game and r['game']!=game: continue
        blob=(r['title']+' '+r['ticker']).lower()
        if all(s.lower() in blob for s in substrings):
            hits.append(r)
    if not hits:
        raise SystemExit(f'missing leg {substrings} {game}')
    # prefer exact-ish shortest title
    hits.sort(key=lambda r: (r['ask'], len(r['title'])))
    return hits[0]

# T150: T100a structure (the one that filled at 64%), equal-ask swaps only
# T100a had: MONTSF 136.5, SF wins, Black 1+ stl, Acuff 1+ 3s, Bane 2+ ast,
# Cain 1+ 3s, Achiuwa 4+ reb, SAC over 103.5, Wendell 4+ reb, OKC 1H 99.5,
# Mara 10+ PRA, Mitchell 15+, Lillard 10+, Clingan 6+, Over 210.5, POR 103.5,
# SGA 4+ ast, Camara 1+ 3s. NO ORL over 215.5.
t150_legs = [
    get('over 136.5', game='MONTSF'),
    get('san francisco wins', game='MONTSF'),
    get('anthony black', '1+', game='ORLSAC'),
    get('darius acuff', game='ORLSAC'),
    get('desmond bane', game='ORLSAC'),
    get('jamal cain', game='ORLSAC'),
    get('precious achiuwa', '10+', game='ORLSAC'),  # swap vs 4+ on T100a
    get('sacramento over 103.5', game='ORLSAC'),
    get('wendell carter', '4+', game='ORLSAC'),
    get('1st half', 'over 99.5', game='OKCPOR'),
    get('aday mara', '10+', game='OKCPOR'),
    get('ajay mitchell', game='OKCPOR'),
    get('damian lillard', '2+', game='OKCPOR'),  # swap vs 10+ on T100a
    get('donovan clingan', '6+', game='OKCPOR'),
    get('over 210.5', game='OKCPOR'),
    get('portland over 103.5', game='OKCPOR'),
    get('gilgeous-alexander', '4+', game='OKCPOR'),
    get('toumani camara', '1+', game='OKCPOR'),
]

# T100b: distinct alts, still no 0.66, target ~25x. Use leftover lines.
t100_legs = [
    get('1st half', 'over 104.5', game='ORLSAC'),  # not on T100a
    get('wendell carter', '10+', game='ORLSAC'),
    get('aday mara', '1+', game='OKCPOR'),  # blocks
    get('donovan clingan', '8+', game='OKCPOR'),
    get('toumani camara', '2+', game='OKCPOR'),
    get('precious achiuwa', '10+', game='ORLSAC'),
    get('over 136.5', game='MONTSF'),
    get('san francisco wins', game='MONTSF'),
    get('anthony black', '1+', game='ORLSAC'),
    get('desmond bane', game='ORLSAC'),
    get('jamal cain', game='ORLSAC'),
    get('ajay mitchell', game='OKCPOR'),
    get('1st half', 'over 99.5', game='OKCPOR'),
    get('over 210.5', game='OKCPOR'),
    get('portland over 103.5', game='OKCPOR'),
    get('gilgeous-alexander', '4+', game='OKCPOR'),
    get('darius acuff', game='ORLSAC'),
    get('damian lillard', '2+', game='OKCPOR'),
]
# no SAC over 0.67, no ORL 215.5 0.66 on T100b

def uniq_check(legs, tag):
    evs=[r['event'] for r in legs]
    if len(evs)!=len(set(evs)):
        raise SystemExit(f'{tag} duplicate events')
    tks=[r['ticker'] for r in legs]
    if len(tks)!=len(set(tks)):
        raise SystemExit(f'{tag} duplicate tickers {tks}')
    pa=math.prod(r['ask'] for r in legs)
    pj=math.prod(r['hit_p'] for r in legs)
    P(f'{tag} n={len(legs)} posted={1/pa:.1f}x allin={allin_mult(pa):.1f}x allin60={allin_mult(pa/0.60):.1f}x joint={pj:.4%}')
    for r in legs:
        P(f"  {r['game']:6} {r['title'][:50]:50} {r['pkind']} {r['hit_p']:.1%} ask={r['ask']:.3f}")
    return pa,pj

uniq_check(t150_legs,'T150_like')
uniq_check(t100_legs,'T100d')

# if T100d posted is way off 20-30x, print warning but still RFQ
need_150=not (G0.get('T150') or {}).get('order_id')
need_100=not (G0.get('T100b') or {}).get('order_id')

cands=[]
if need_150:
    pa,pj=math.prod(r['ask'] for r in t150_legs), math.prod(r['hit_p'] for r in t150_legs)
    cands.append(dict(tag='T150_like', family='T150', stake_cc=14000, legs=[dict(r) for r in t150_legs], prod_ask=pa, mid_joint=pj, posted=1/pa, allin_posted=allin_mult(pa), n=len(t150_legs)))
if need_100:
    pa,pj=math.prod(r['ask'] for r in t100_legs), math.prod(r['hit_p'] for r in t100_legs)
    cands.append(dict(tag='T100d', family='T100b', stake_cc=9000, legs=[dict(r) for r in t100_legs], prod_ask=pa, mid_joint=pj, posted=1/pa, allin_posted=allin_mult(pa), n=len(t100_legs)))

now=datetime.now(timezone.utc)
active=[]
for rec in cands:
    L=rec['legs']
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(c['ticker'] for c in L)+'&limit=100')
    Q={m['ticker']:m for m in (j.get('markets') or [])} if s==200 else {}
    bad=[]
    for c in L:
        m=Q.get(c['ticker'],{})
        if m.get('status')!='active':
            bad.append(('inactive',c['title'],m.get('status')))
        start=datetime.fromisoformat(c['start_utc'].replace('Z','+00:00'))
        mins=(start-now).total_seconds()/60.0
        c['mins_to_start']=mins
        if mins<MIN_MINUTES_TO_START:
            bad.append(('too_close',c['title'],c['start_pt'],round(mins,1)))
        ask=float(m.get('yes_ask_dollars') or 0); bid=float(m.get('yes_bid_dollars') or 0)
        c['ask_now']=ask; c['bid_now']=bid
        if ask<=0: bad.append(('no_ask',c['title']))
        elif ask>c.get('price',c['ask'])+0.05: bad.append(('ask_up',c['title'],c.get('price'),ask))
        elif ask>0.96: bad.append(('ask_high',c['title'],ask))
    if bad:
        P(rec['tag'],'LIVE FAIL',bad); continue
    pa=math.prod(c['ask_now'] for c in L)
    rec['prod_ask']=pa; rec['posted']=1/pa; rec['allin_posted']=allin_mult(pa)
    rec['mid_joint']=math.prod(c['hit_p'] for c in L)
    P(f"{rec['tag']} live posted={rec['posted']:.1f}x allin={rec['allin_posted']:.1f}x allin60={allin_mult(pa/0.60):.1f}x")
    json.dump(rec, open(D+f"/legs_live_{rec['tag']}.json",'w'), indent=1, default=str)
    active.append(rec)

if not active:
    P('none survived'); sys.exit(3)

for rec in active:
    body=dict(selected_markets=[dict(market_ticker=c['ticker'],event_ticker=c['event'],side='yes') for c in rec['legs']], with_market_payload=True)
    s,j=req('POST',f'/trade-api/v2/multivariate_event_collections/{COLLECTION}',body)
    if s!=200:
        P(rec['tag'],'create fail',s,j); continue
    rec['market']=j['market_ticker']
    P(rec['tag'],'created',rec['market'])
    F,Pp,O=existing(rec['market'])
    if F or Pp or O:
        P(rec['tag'],'existing skip'); continue
    s,r=req('POST','/trade-api/v2/communications/rfqs', dict(market_ticker=rec['market'], target_cost_centi_cents=rec['stake_cc'], rest_remainder=False))
    if s not in (200,201):
        P(rec['tag'],'rfq fail',s,r); continue
    rec['rfq']=r['id']; P(rec['tag'],'rfq',rec['rfq'])
    log(stage='rfq',tag=rec['tag'],rfq=rec['rfq'],market=rec['market'],posted=rec['posted'])

rfqs=[r for r in active if r.get('rfq')]
if not rfqs:
    P('no RFQs'); sys.exit(4)

t0=time.time()
hist={r['tag']:{'makers':{},'best_yes':None,'n':0} for r in rfqs}
best_q={r['tag']:None for r in rfqs}

def snap():
    for rec in rfqs:
        s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rec['rfq']}&limit=100")
        qs=[x for x in (q.get('quotes') or []) if x.get('rfq_id')==rec['rfq'] and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF_PREFIX) and x.get('no_bid_dollars') is not None]
        hist[rec['tag']]['n']=len(qs)
        cands=[]
        for x in qs:
            y=1-float(x['no_bid_dollars']); am=allin_mult(y); pr=payout_ratio(y,rec['prod_ask'])
            hist[rec['tag']]['makers'][str(x.get('creator_id',''))[:8]]=dict(allin=round(am,1),price_mult=round(1/y,1),ratio=round(pr,3))
            if hist[rec['tag']]['best_yes'] is None or y<hist[rec['tag']]['best_yes']:
                hist[rec['tag']]['best_yes']=y
            if am>0 and pr>=MIN_RATIO-1e-12:
                max_stake=1.50 if rec['stake_cc']>=12000 else 1.00
                est_cost=rec['stake_cc']/10000.0
                est_stake=est_cost+FEE_K*est_cost*(1.0-y)
                if est_stake<=max_stake+0.02:
                    cands.append((am,pr,y,x,est_stake))
        if cands:
            cands.sort(key=lambda t:(-t[0],-t[1],t[2]))
            best_q[rec['tag']]=cands[0]

while time.time()-t0<MAX_COLLECT_S+5:
    if datetime.now(PT)>=DEADLINE:
        P('deadline during collect'); break
    elapsed=time.time()-t0
    snap()
    parts=[]
    for rec in rfqs:
        h=hist[rec['tag']]; by=h['best_yes']; b=best_q[rec['tag']]
        if by:
            parts.append(f"{rec['tag']}:n={h['n']} best={1/by:.1f}x allin={allin_mult(by):.1f}x ratio={payout_ratio(by,rec['prod_ask']):.0%} fair={None if not b else round(b[0],1)}")
        else:
            parts.append(f"{rec['tag']}:n={h['n']} none")
    P(f'collect {elapsed:.0f}s',' | '.join(parts))
    log(stage='collect',elapsed=elapsed,hist=hist)
    if elapsed>=MIN_COLLECT_S and all(hist[r['tag']]['n']>=1 for r in rfqs):
        break
    if elapsed>=MAX_COLLECT_S: break
    time.sleep(3)

def accept_one(rec, pack):
    if not pack: return None
    fam=rec['family']
    if fam=='T150' and (guard().get('T150') or {}).get('order_id'):
        P('T150 already filled'); return None
    if fam=='T100b' and (guard().get('T100b') or {}).get('order_id'):
        P('T100b already filled'); return None
    am,pr,y,quote,est_stake=pack
    P(f"ACCEPT {rec['tag']} yes={y:.4f} price={1/y:.1f}x allin={am:.1f}x ratio={pr:.0%} stake~{est_stake:.3f} joint={rec['mid_joint']:.4%}")
    F,Pp,O=existing(rec['market'])
    if F or Pp or O:
        P('existing skip'); return None
    r2=req('PUT',f"/trade-api/v2/communications/rfqs/{rec['rfq']}/quotes/{quote['id']}/accept",{"accepted_side":"no"})
    log(stage='accept_sent',tag=rec['tag'],rfq=rec['rfq'],quote=quote['id'],yes=y,allin=am,resp=r2)
    P('accept resp',r2)
    time.sleep(6)
    F=existing(rec['market'])[0]
    if not F:
        time.sleep(8); F=existing(rec['market'])[0]
    if not F:
        P(rec['tag'],'no fill, NOT retrying'); return None
    cnt=sum(float(f['count_fp']) for f in F)
    yp=float(F[0]['yes_price_dollars'])
    fee=sum(float(f['fee_cost']) for f in F)
    bal2=req('GET','/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
    stake=cnt*yp+fee
    recf=dict(tag=rec['tag'],family=fam,market=rec['market'],rfq=rec['rfq'],quote=quote['id'],
              order_id=F[0]['order_id'],fill_id=F[0].get('fill_id') or F[0].get('id'),
              contracts=cnt,yes_price=yp,cost=cnt*yp,fees=fee,stake=stake,
              max_payout=cnt,payout_if_win=cnt,
              mult_price=round(1/yp,2) if yp else None,
              mult_all_in=round(cnt/stake,2) if stake else None,
              prod_ask=rec['prod_ask'],posted_mult=round(rec['posted'],2),
              quote_pct_of_posted=round(payout_ratio(yp,rec['prod_ask']),4),
              naive_joint=rec['mid_joint'],implied_by_allin=(stake/cnt) if cnt else None,
              n_legs=rec['n'],placed_at=F[0]['created_time'],
              placed_at_pt=datetime.now(PT).isoformat(),balance_after=bal2,
              maker=quote.get('creator_id'), legs_file=D+f"/legs_live_{rec['tag']}.json")
    sg(fam, recf); sg(rec['tag'], recf)
    log(stage='filled',**recf)
    P('FILLED', json.dumps({k:recf[k] for k in recf if k!='maker'}, default=str))
    return recf

# $1.50 first, then $1
for fam,key in (('T150','T150_like'),('T100b','T100d')):
    rec=next((r for r in rfqs if r['family']==fam), None)
    if not rec:
        continue
    if best_q.get(rec['tag']):
        accept_one(rec, best_q[rec['tag']])
    else:
        P(rec['tag'],'no fair quote')

for rec in rfqs:
    try:
        req('DELETE',f"/trade-api/v2/communications/rfqs/{rec['rfq']}")
        P('cancelled leftover', rec['tag'])
    except Exception as e:
        P('cancel err', rec['tag'], e)

s,b=req('GET','/trade-api/v2/portfolio/balance')
P('END balance', b.get('balance_dollars'))
sg('summary_t100alike', dict(at=datetime.now(PT).isoformat(), balance=b.get('balance_dollars'), hist=hist))
