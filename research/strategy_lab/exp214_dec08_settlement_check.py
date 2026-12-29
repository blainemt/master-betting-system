"""Exp 214 part 0: Dec 8 ticket settlement status from Kalshi PUBLIC unauthenticated GET market endpoints (no auth, no orders), plus combos-ledger rows for comparison.
Reads data/real_kalshi_combos.jsonl read-only. Writes exp214_dec08_settlement.json. Per ticket: combo market status/result, each leg's market result, missed legs, voided/unfinalized legs."""
import sys, os, json, collections, datetime
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..')); sys.path.insert(0, ROOT)
from research.forward_tracker import ft_common as C
rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')) if l.strip()]
d8 = [r for r in rows if r.get('slate_date') == '2026-12-08' and r.get('event') == 'accept_fill']
evs = sorted({l['ev'] for r in d8 for l in r['legs']}); mk = {}; warn = []
for e in evs:
    try:
        for m in C.kalshi_markets(event=e, status=None): mk[m['ticker']] = m
    except Exception as ex: warn.append((e, str(ex)))
out = dict(checked_at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), events=len(evs), markets_fetched=len(mk), warnings=warn, tickets=[])
legres = {}
for r in d8:
    cm = None
    try: cm = C.J(f"{C.KALSHI}/markets/{r['ticker']}").get('market')
    except Exception as ex: warn.append((r['ticker'], str(ex)))
    legs = []; miss = []; unfin = []; void = []
    for l in r['legs']:
        m = mk.get(l['ticker']); res = m.get('result') if m else None; st = m.get('status') if m else None
        if res in ('yes', 'no') and st in ('finalized', 'settled', 'determined'):
            hit = (res == str(l['side']).lower()); legs.append(dict(ticker=l['ticker'], side=l['side'], leg=l.get('leg'), game=l.get('game'), sport=l.get('sport'), market=l.get('market'), result=res, hit=hit))
            if not hit: miss.append(l)
        elif res in (None, '') : unfin.append((l['ticker'], st)); legs.append(dict(ticker=l['ticker'], side=l['side'], result=None, status=st))
        else: void.append((l['ticker'], res, st)); legs.append(dict(ticker=l['ticker'], side=l['side'], result=res, status=st))
    led = [x for x in rows if x.get('event') == 'settlement' and (x.get('ticker') == r['ticker'] or (r.get('order_id') and x.get('order_id') == r.get('order_id')))]
    t = dict(tag=r['tag'], ticker=r['ticker'], n_legs=len(r['legs']), combo_market_status=(cm or {}).get('status'), combo_market_result=(cm or {}).get('result'), combo_settlement_ts=(cm or {}).get('settlement_ts'),
             ledger_settlement_row=[dict(result=x.get('result'), won=x.get('won'), settled_time=x.get('settled_time')) for x in led],
             legs_finalized=sum(1 for g in legs if g.get('hit') is not None), legs_unfinalized=len(unfin), legs_void_or_other=void, n_missed=len(miss),
             missed=[dict(ticker=l['ticker'], side=l['side'], leg=l.get('leg'), game=l.get('game'), sport=l.get('sport'), market=l.get('market'), line=l.get('line'), ask=l.get('side_ask'), cal_use=l.get('cal_use'), model_p=l.get('model_p')) for l in miss])
    out['tickets'].append(t); legres.update({(g['ticker'], g['side']): g for g in legs})
out['unique_leg_results'] = [dict(ticker=k[0], side=k[1], **{a: b for a, b in v.items() if a not in ('ticker', 'side')}) for k, v in legres.items()]
json.dump(out, open(os.path.join(H, 'exp214_dec08_settlement.json'), 'w'), indent=1, default=str)
for t in out['tickets']: print(t['tag'], t['combo_market_status'], t['combo_market_result'], 'legs fin', t['legs_finalized'], '/', t['n_legs'], 'unfin', t['legs_unfinalized'], 'void', len(t['legs_void_or_other']), 'missed', t['n_missed'], 'ledger', t['ledger_settlement_row'])
print('warnings', warn[:5])
