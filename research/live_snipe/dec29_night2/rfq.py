import sys, json, time
sys.path.insert(0, '/workspace/master-betting')
from research.live_snipe import kq
from research.live_snipe import fast_parlay_placer as fp
from scripts import requote_loop as rq
D = '/workspace/master-betting/research/live_snipe/dec29_night2/'
legs = json.load(open(D + 'selected.json'))
# refresh prices
for l in legs:
    s, m = kq.req('GET', '/trade-api/v2/markets/' + l['ticker'])
    mk = (m or {}).get('market') or {}
    l['now_status'] = mk.get('status')
    l['now_ask'] = float(mk.get(l['side'] + '_ask_dollars') or 0)
    l['now_bid'] = float(mk.get(l['side'] + '_bid_dollars') or 0)
    print(l['ticker'], l['side'], 'was', l['fresh_ask'], 'now', l['now_ask'], l['now_bid'], mk.get('status'))
json.dump(legs, open(D + 'selected_now.json', 'w'), indent=1, default=str)
if '--quote' in sys.argv:
    sel = [dict(market_ticker=l['ticker'], event_ticker=l['event_ticker'], side=l['side']) for l in legs]
    s, b = kq.req('POST', '/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R', dict(selected_markets=sel, with_market_payload=False))
    print('collection', s, json.dumps(b)[:600])
    mt = (b or {}).get('market_ticker')
    if not mt:
        sys.exit(1)
    s, rid, rb = rq.create_rfq(kq.req, mt, fp.default_ticket_stake())
    print('rfq', s, rid, json.dumps(rb)[:300])
    qs = rq.poll_quotes(kq.req, rid, wait_s=12)
    print('quotes', len(qs))
    for q in qs[:10]:
        print(q.get('id'), 'no_bid', q.get('no_bid_dollars'), 'yes_bid', q.get('yes_bid_dollars'), q.get('status'), 'contracts', q.get('contracts_fp') or q.get('contracts'))
    json.dump(dict(market_ticker=mt, rfq_id=rid, quotes=qs, legs=legs, t=time.time()), open(D + 'rfq_latest.json', 'w'), indent=1, default=str)
