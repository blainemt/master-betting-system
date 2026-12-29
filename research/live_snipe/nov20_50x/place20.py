#!/usr/bin/env python3
"""Nov 20 $1.50 Kalshi combos (Blaine t1102u: 3 x $1.50, 50-100x strategy). Supports NO-side legs.
Usage: place_r3.py TAG legs.json min_ratio collect_s min_allin_mult accept(0/1)
Usage: place_one.py TAG legs.json [min_ratio] [collect_s]
Live-checks legs (active, ask not up >4c, game >=10 min from tip), creates combo,
RFQ ~$0.90 cost, collects quotes, accepts best all-in multiple with ratio>=min_ratio
and stake<=1.00. Writes guard/log. Auto-bet stays paused; one-off only."""
import json, time, math, os, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
exec(open('/tmp/kq.py').read().split('import sys')[0])
PT = ZoneInfo('America/Los_Angeles')
D = os.path.dirname(os.path.abspath(__file__))
TAG, LEGS = sys.argv[1], sys.argv[2]
MIN_RATIO = float(sys.argv[3]) if len(sys.argv) > 3 else 0.45
COLLECT = float(sys.argv[4]) if len(sys.argv) > 4 else 60
MIN_MULT = float(sys.argv[5]) if len(sys.argv) > 5 else 0
ACCEPT = (sys.argv[6] == '1') if len(sys.argv) > 6 else True
GUARD = D + '/placed.json'; LOG = D + '/place.jsonl'
uid = '<redacted>'; SELF = '<redacted>'
FEE_K = 0.07; COLL = 'KXMVECROSSCATEGORY-R'; STAKE_CC = int(os.environ.get('STAKE_CC','9500'))
def P(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)
def log(**k): open(LOG, 'a').write(json.dumps(dict(ts_pt=datetime.now(PT).isoformat(), **k), default=str) + '\n')
def guard(): return json.load(open(GUARD)) if os.path.exists(GUARD) else {}
def sg(k, v):
    G = guard(); G[k] = v; json.dump(G, open(GUARD, 'w'), indent=1, default=str)
def allin(y): return 0 if not y else 1/(y*(1+FEE_K*(1-y)))
if guard().get(TAG, {}).get('order_id'): P('already placed', TAG); sys.exit(0)
legs = json.load(open(LEGS))
now = datetime.now(timezone.utc)
s, j = req('GET', '/trade-api/v2/markets?tickers=' + ','.join(c['ticker'] for c in legs) + '&limit=100')
Q = {m['ticker']: m for m in j.get('markets') or []}
bad = []
for c in legs:
    m = Q.get(c['ticker'], {})
    st = datetime.fromisoformat(c['start_utc'].replace('Z', '+00:00'))
    c['mins_to_start'] = (st - now).total_seconds()/60
    ya = float(m.get('yes_ask_dollars') or 0); yb = float(m.get('yes_bid_dollars') or 0)
    if c.get('side','yes') == 'no': a = round(1 - yb, 4) if yb > 0 else 0; b = round(1 - ya, 4)
    else: a, b = ya, yb
    c['ask_now'], c['bid_now'] = a, b
    if m.get('status') != 'active': bad.append(('inactive', c['leg']))
    if c['mins_to_start'] < float(os.environ.get('MINSTART','10')): bad.append(('started/too close', c['leg']))
    if a <= 0 or a > c['price'] + 0.04: bad.append(('ask', c['leg'], c['price'], a))
if bad: P('LIVE FAIL', bad); log(stage='live_fail', tag=TAG, bad=bad); sys.exit(3)

# --- last-minute injury recheck (Nov 13 rule): refetch ESPN, fail if any prop player not OK, or a >=25-min player on a ticket team worsened since build
import urllib.request as _u
sys.path.insert(0,'/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import key as _key
OKS={'', 'not listed', 'active', 'probable'}

def eff_status(i):
    """Nov 14: ESPN 'Day-To-Day' refined via today's comment (probable allowed; Q/D/O excluded)."""
    st=(i.get('status') or '')
    c=(i.get('shortComment') or '').lower()
    if st.lower()=='day-to-day' and 'friday' in c:
        for w,o in (('doubtful','doubtful'),('questionable','questionable'),('ruled out','out'),('probable','probable'),(' out ','out')):
            if w in c: return o
    return st

def _inj(sport):
    path={'nba':'basketball/nba','nhl':'hockey/nhl','nfl':'football/nfl'}[sport]
    d=json.load(_u.urlopen(_u.Request(f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
    mp={}
    for t in d.get('injuries') or []:
        for i in t.get('injuries') or []:
            n=(i.get('athlete') or {}).get('displayName') or ''
            if n: mp[_key(n)]=dict(name=n,team=t.get('displayName'),status=eff_status(i))
    return mp
def _old(sport):
    mp={}
    for t in json.load(open(D+f'/espn_injuries_{sport}_base.json'))['data'].get('injuries') or []:
        for i in t.get('injuries') or []:
            n=(i.get('athlete') or {}).get('displayName') or ''
            if n: mp[_key(n)]=eff_status(i)
    return mp
NOWI={s:_inj(s) for s in {c['sport'] for c in legs}}; OLDI={s:_old(s) for s in NOWI}
injbad=[]
for c in legs:
    if c['kind']=='PROP':
        st=(NOWI[c['sport']].get(_key(c['player']),{}).get('status') or '').lower()
        if st not in OKS: injbad.append(('prop_player',c['player'],st,c['leg']))
pred={s:json.load(open(f'/workspace/master-betting/data/predictions/{s}_2026-11-20.json')) for s in NOWI}
teams={(c['sport'],t) for c in legs for t in c['game'].split(' @ ')}
from research.codex_nov5_spec_alts.score_spec import canon as _canon
for s in NOWI:
    for p in pred[s]['players'].values():
        if s!='nba': continue
        if (s,p.get('team_name')) not in teams or (p.get('projected_minutes_adjusted') or 0)<25: continue
        k=_key(p['display']); new=(NOWI[s].get(k,{}).get('status') or '').lower(); old=(OLDI[s].get(k) or '').lower()
        if new!=old and new not in OKS: injbad.append(('team_change',p['display'],p['team'],old,'->',new))
P('injury recheck', 'OK' if not injbad else injbad); log(stage='injury_recheck', tag=TAG, bad=injbad)
if injbad and os.environ.get('INJ_OVERRIDE')!='1': P('INJURY FAIL'); sys.exit(8)
pa = math.prod(c['ask_now'] for c in legs)
mj = math.prod(c['ask_now'] for c in legs); modj = math.prod(c['p'] for c in legs)
P(f'{TAG} n={len(legs)} posted={1/pa:.1f}x mkt_joint={mj:.3%} model_joint={modj:.2%}')
body = dict(selected_markets=[dict(market_ticker=c['ticker'], event_ticker=c['event'], side=c.get('side','yes')) for c in legs], with_market_payload=False)
s, j = req('POST', f'/trade-api/v2/multivariate_event_collections/{COLL}', body)
if s != 200: P('create fail', s, j); sys.exit(4)
mt = j['market_ticker']; P('market', mt)
s, r = req('POST', '/trade-api/v2/communications/rfqs', dict(market_ticker=mt, target_cost_centi_cents=STAKE_CC, rest_remainder=False))
if s not in (200, 201): P('rfq fail', s, r); sys.exit(5)
rfq = r['id']; P('rfq', rfq); log(stage='rfq', tag=TAG, rfq=rfq, market=mt, posted=1/pa)
t0 = time.time(); best = None; seen = {}
while time.time() - t0 < COLLECT:
    s, q = req('GET', f'/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rfq}&limit=100')
    for x in q.get('quotes') or []:
        if x.get('rfq_id') != rfq or x.get('status') != 'open' or str(x.get('creator_id','')).startswith(SELF) or x.get('no_bid_dollars') is None: continue
        y = 1 - float(x['no_bid_dollars']); ratio = pa / y
        seen[x['id']] = dict(maker=str(x.get('creator_id'))[:8], mult=round(1/y,1), allin=round(allin(y),1), ratio=round(ratio,3))
        est = STAKE_CC/1e4*(1+FEE_K*(1-y))
        if ratio >= MIN_RATIO and allin(y) >= MIN_MULT and est <= float(os.environ.get('MAXSTAKE','1.50')) and (best is None or y < best[0]): best = (y, x)
    P(f'{time.time()-t0:.0f}s quotes={len(seen)} best={None if not best else round(allin(best[0]),1)}x', sorted(seen.values(), key=lambda v:-v['mult'])[:4])
    time.sleep(4)
log(stage='quotes', tag=TAG, rfq=rfq, quotes=seen)
if not best or not ACCEPT:
    req('DELETE', f'/trade-api/v2/communications/rfqs/{rfq}'); P('NO FAIR QUOTE or probe-only; cancelled'); sg(TAG+'_noquote', dict(rfq=rfq, market=mt, seen=seen)); sys.exit(6)
y, x = best
r2 = req('PUT', f"/trade-api/v2/communications/rfqs/{rfq}/quotes/{x['id']}/accept", {'accepted_side': 'no'})
P('accept', r2); log(stage='accept', tag=TAG, quote=x['id'], resp=r2)
F = []
for i in range(6):
    time.sleep(5)
    s, f = req('GET', f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50')
    F = [z for z in f.get('fills', []) if z['market_ticker'] == mt]
    if F: break
if not F:
    P('accepted, NO FILL seen; not retrying'); sg(TAG+'_nofill', dict(rfq=rfq, market=mt, quote=x['id'])); 
    try: req('DELETE', f'/trade-api/v2/communications/rfqs/{rfq}')
    except Exception: pass
    sys.exit(7)
cnt = sum(float(z['count_fp']) for z in F); yp = float(F[0]['yes_price_dollars']); fee = sum(float(z['fee_cost']) for z in F)
stake = cnt*yp + fee
bal = req('GET', '/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
rec = dict(tag=TAG, market=mt, rfq=rfq, quote=x['id'], order_id=F[0]['order_id'], contracts=cnt, yes_price=yp, fees=fee,
           stake=round(stake,4), payout_if_win=cnt, mult_all_in=round(cnt/stake,2), posted_mult=round(1/pa,2),
           fill_pct_of_posted=round(pa/yp,3), market_joint=mj, model_joint=modj, payout_implied=stake/cnt,
           n_legs=len(legs), legs=[dict(leg=c['leg'], side=c.get('side','yes'), game=c['game'], tip_pt=c['tip_pt'], ticker=c['ticker'], market_ask=c['ask_now'], model_p=round(c['p'],4), mins_to_start=round(c['mins_to_start'],1)) for c in legs],
           placed_at=F[0]['created_time'], placed_at_pt=datetime.now(PT).isoformat(), balance_after=bal, quotes_seen=seen)
sg(TAG, rec); log(stage='filled', **{k:v for k,v in rec.items() if k!='legs'})
P('FILLED', json.dumps({k:v for k,v in rec.items() if k not in ('legs','quotes_seen')}))
