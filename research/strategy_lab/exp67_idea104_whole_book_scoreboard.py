#!/usr/bin/env python3
"""Exp 67 = IDEA-104 whole-book scoreboard (DESCRIPTIVE). PAPER / READ-ONLY, no network.
Sources (read-only): data/real_kalshi_combos.jsonl (window tier), research/risk/typed_tickets.json (ticket types; fill-walked cross-check),
research/risk/raw_historical/hist_fills.json + research/risk/historical_events_labeled.json (historical tier, saved by Risk; no GETs here),
research/live_snipe/*/rfqs*.json (RFQ quotes, counted only).
Definitions (declared before computing):
 - jsonl ORDER row = row with no 'event' key (a placement/fill record); SETTLEMENT row = event == 'settlement'; CLOSE row = event == 'close'.
 - TICKET = distinct (market ticker, position side). Ticker = ticker | market_ticker | market. Side defaults to 'yes'.
 - FILL = an order row with an order_id or fill_id (one row per filled order in the jsonl; exchange fills are counted from Risk's walk).
 - RFQ fill = order row with rfq_id or mode starting 'mve_rfq'. RFQ QUOTE = an entry in research/live_snipe/*/rfqs*.json (never a ticket).
 - Dedup: per ticket, the LAST settlement row (by graded_at, else settled_time, else file order) wins; a CLOSE row marks the ticket
   closed early (sold before settlement) -> excluded from A/E (fill-implied p is for holding to settlement), counted.
 - p_fill = all-in cost / max payout = (stake incl. fees) / max_payout, from the settlement row if it has both, else summed order rows.
   Equivalently 1 / all-in multiple. Leg asks are not used (whole-ticket fill price). prod_ask / ask_now / market_ask / pool_ask never used.
 - Historical tier (events before the Kalshi historical cutoff 2026-10-02): per market, buy fills only: p_fill = sum(count*side price +
   fee) / sum(count); markets with any sell fill = closed early (excluded, counted). won from historical_events_labeled.json.
 - Night = PT date of first placement/fill. Barred = night 2026-11-28 or 2026-11-29 (shown separately; not used to choose anything).
 - A/E = actual wins / sum p_fill; 95% CI by night-clustered bootstrap (B = 2000, seed 104). Bands by all-in multiple 1/p_fill:
   <5x, 5-50x, 50-300x, 300x+. Cut-candidate flag: band with >= 30 tickets and A/E CI upper < 1 (report only).
 - Because a night bootstrap of a 0-win cell is degenerate ([0, 0]), an exact Poisson (Garwood) 95% CI on A/E is also reported:
   [chi2(.025, 2A)/2, chi2(.975, 2A+2)/2] / E. Cut-candidate flag requires n >= 30 AND BOTH CI uppers < 1. (Added before the flag was read.)
 - Also realized ROI = sum pnl / sum stake vs the 'fee-only' expectation (sum over tickets of p_fill*max_payout - stake = 0 by
   construction at fill prices, so any loss beyond 0 is selection/luck, fees are already inside p_fill).
"""
import os, json, glob, collections, datetime as dt
import numpy as np
from scipy.stats import chi2
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
PT = dt.timezone(dt.timedelta(hours=-8))
def night(s):
    if not s: return None
    if isinstance(s, (int, float)): return dt.datetime.fromtimestamp(s, PT).date().isoformat()
    return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00')).astimezone(PT).date().isoformat()
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
rows = [r for r in rows if r.get('row_type') != 'leg_grades']  # Bugs Dec 9: leg_grades rows (no 'event') are not orders
tk = lambda c: c.get('ticker') or c.get('market_ticker') or c.get('market')
O = [c for c in rows if 'event' not in c]; S = [c for c in rows if c.get('event') == 'settlement']; CL = [c for c in rows if c.get('event') == 'close']
other = [c for c in rows if 'event' in c and c.get('event') not in ('settlement', 'close')]
T = collections.defaultdict(lambda: dict(orders=[], settles=[], closes=[]))
for c in O: T[(tk(c), (c.get('side') or 'yes').lower())]['orders'].append(c)
for i, c in enumerate(S): c['_i'] = i; T[(tk(c), (c.get('side') or 'yes').lower())]['settles'].append(c)
for c in CL: T[(tk(c), (c.get('side') or 'yes').lower())]['closes'].append(c)
# order rows sometimes lack side while the settlement row has it: merge by ticker when the ticker has exactly one side elsewhere
byt = collections.defaultdict(list)
for k in list(T): byt[k[0]].append(k)
for t, ks in byt.items():
    if len(ks) == 2 and (t, 'yes') in T and not T[(t, 'yes')]['settles'] and not T[(t, 'yes')]['closes']:
        o = [k for k in ks if k != (t, 'yes')][0]; T[o]['orders'] += T.pop((t, 'yes'))['orders']
typed = {r['ticker']: r for r in json.load(open(os.path.join(R, 'research/risk/typed_tickets.json')))}
tick = []; recon = collections.Counter()
for (t, side), v in T.items():
    if not t: recon['no ticker'] += 1; continue
    st = sorted(v['settles'], key=lambda c: (str(c.get('graded_at') or c.get('settled_time') or ''), c['_i']))[-1] if v['settles'] else None
    first = min([str(c.get('placed_at') or c.get('placed_pt') or c.get('fill_time_utc') or '') for c in v['orders'] if (c.get('placed_at') or c.get('placed_pt') or c.get('fill_time_utc'))] or [''])
    ty = typed.get(t, {})
    nt = night(first) if first else (night(ty.get('first')) if ty.get('first') else (night(st.get('settled_time')) if st and st.get('settled_time') else None))
    stake = mp = None
    if st and st.get('stake') and st.get('max_payout'): stake, mp = float(st['stake']), float(st['max_payout'])
    elif v['orders']:
        s_ = sum(float(c.get('stake') or c.get('total_cost') or ((c.get('cost') or 0) + (c.get('fees') or 0))) for c in v['orders'])
        m_ = sum(float(c.get('max_payout') or c.get('contracts') or 0) for c in v['orders']); stake, mp = (s_, m_) if s_ and m_ else (None, None)
    status = 'closed_early' if v['closes'] else ('settled' if st is not None and st.get('won') is not None else ('order_no_settlement' if v['orders'] else 'other'))
    tick.append(dict(tier='window', ticker=t, side=side, night=nt, n_order_rows=len(v['orders']), n_settle_rows=len(v['settles']), status=status,
                     won=bool(st['won']) if status == 'settled' else None, stake=stake, max_payout=mp, pnl=float(st['pnl']) if st and st.get('pnl') is not None else None,
                     p_fill=(stake / mp) if stake and mp else None, is_rfq=any(c.get('rfq_id') or str(c.get('mode', '')).startswith('mve_rfq') for c in v['orders']),
                     type=ty.get('type', 'not_in_typed_tickets'), typed_allin_mult=ty.get('allin_mult'), combo='MVE' in t))
# historical tier
hf = json.load(open(os.path.join(R, 'research/risk/raw_historical/hist_fills.json')))
he = json.load(open(os.path.join(R, 'research/risk/historical_events_labeled.json')))['events']
mk = collections.defaultdict(lambda: dict(cnt=0.0, cost=0.0, sells=0, ts=None, side=None))
for f in hf:
    m = mk[f['market_ticker']]
    if f['action'] != 'buy': m['sells'] += 1; continue
    px = float(f['yes_price_dollars'] if f['side'] == 'yes' else f['no_price_dollars']); n = float(f['count_fp'])
    m['cnt'] += n; m['cost'] += n * px + float(f['fee_cost']); m['ts'] = min(m['ts'] or f['ts'], f['ts']); m['side'] = f['side']
hist_win_tickers = set(); recon_h = collections.Counter(n_events=len(he), n_fills=len(hf), n_buy_fills=sum(f['action'] == 'buy' for f in hf), n_markets_with_fills=len(mk))
for e in he:
    ms = [m for m in e['markets'] if m in mk and mk[m]['cnt'] > 0]
    if not ms: recon_h['event_no_buy_fill'] += 1; continue
    if len(e['markets']) > 1: recon_h['multi_market_events'] += 1
    for m in ms:
        x = mk[m]; status = 'closed_early' if x['sells'] else 'settled'
        tick.append(dict(tier='historical', ticker=m, side=x['side'], night=night(x['ts']), n_order_rows=0, n_settle_rows=0, status=status,
                         won=(bool(e['won']) if len(ms) == 1 else None) if status == 'settled' else None, stake=x['cost'], max_payout=x['cnt'],
                         pnl=e['all_in_pnl'] if len(ms) == 1 else None, p_fill=x['cost'] / x['cnt'], is_rfq=None, type='historical_' + e['label'],
                         typed_allin_mult=None, combo='MVE' in m))
rfq_q = 0
for f in glob.glob(os.path.join(R, 'research/live_snipe/*/rfqs*.json')):
    try: rfq_q += sum(1 for v in json.load(open(f)).values() if isinstance(v, dict) and 'legs' in v)
    except Exception: pass
W = [t for t in tick if t['tier'] == 'window']
RECON = dict(jsonl_rows=len(rows), order_rows=len(O), settlement_rows=len(S), close_rows=len(CL), other_event_rows=len(other),
             order_rows_with_order_or_fill_id=sum(1 for c in O if c.get('order_id') or c.get('fill_id')), order_rows_rfq=sum(1 for c in O if c.get('rfq_id') or str(c.get('mode', '')).startswith('mve_rfq')),
             window_tickets=len(W), window_status=dict(collections.Counter(t['status'] for t in W)),
             window_tickets_multi_settlement_rows=sum(t['n_settle_rows'] > 1 for t in W), window_tickets_multi_order_rows=sum(t['n_order_rows'] > 1 for t in W),
             window_in_typed_tickets=sum(t['type'] != 'not_in_typed_tickets' for t in W), typed_tickets_total=len(typed),
             typed_not_in_jsonl_ticket_set=len(set(typed) - {t['ticker'] for t in W}),
             window_wins=sum(1 for t in W if t['won']), typed_wins=sum(1 for r in typed.values() if r['won']),
             window_settled_stake=round(sum(t['stake'] or 0 for t in W if t['status'] == 'settled'), 2), window_settled_pnl=round(sum(t['pnl'] or 0 for t in W if t['status'] == 'settled'), 2),
             p_fill_vs_typed_allin_max_abs_diff=round(max((abs(t['p_fill'] - 1 / t['typed_allin_mult']) for t in W if t['p_fill'] and t['typed_allin_mult']), default=0), 6),
             typed_by_method={k: dict(n=sum(1 for r in typed.values() if r['method'] == k), stake=round(sum(r['stake'] or 0 for r in typed.values() if r['method'] == k), 2), pnl=round(sum(r['pnl'] or 0 for r in typed.values() if r['method'] == k), 2), wins=sum(1 for r in typed.values() if r['method'] == k and r['won'])) for k in sorted({r['method'] for r in typed.values()})},
             historical=dict(recon_h), historical_labeled_won_events=sum(1 for e in he if e['won']), historical_status=dict(collections.Counter(t['status'] for t in tick if t['tier'] == 'historical')),
             historical_wins=sum(1 for t in tick if t['tier'] == 'historical' and t['won']), rfq_quotes_in_live_snipe=rfq_q)
E2 = [t for t in tick if t['status'] == 'settled' and t['won'] is not None and t['p_fill']]
def band(p):
    m = 1 / p; return '<5x' if m < 5 else ('5-50x' if m < 50 else ('50-300x' if m < 300 else '300x+'))
for t in E2: t['band'] = band(t['p_fill']); t['barred'] = t['night'] in ('2026-11-28', '2026-11-29')
def ae(x):
    if not x: return dict(n=0)
    nights = sorted({t['night'] for t in x}); A = sum(t['won'] for t in x); E = sum(t['p_fill'] for t in x)
    by = {n: (sum(t['won'] for t in x if t['night'] == n), sum(t['p_fill'] for t in x if t['night'] == n)) for n in nights}
    a = np.array([by[n][0] for n in nights], float); e = np.array([by[n][1] for n in nights]); rng = np.random.default_rng(104)
    k = rng.integers(0, len(nights), (2000, len(nights))); r = a[k].sum(1) / e[k].sum(1)
    st = sum(t['stake'] for t in x); pn = sum(t['pnl'] for t in x if t['pnl'] is not None)
    o = dict(n=len(x), nights=len(nights), date_min=nights[0], date_max=nights[-1], wins=int(A), expected=round(E, 3), AE=round(A / E, 3) if E else None,
             ci=[round(float(q), 3) for q in np.percentile(r, [2.5, 97.5])], stake=round(st, 2), pnl=round(pn, 2), roi=round(pn / st, 3) if st else None,
             P_zero_wins_if_fair=round(float(np.prod([1 - t['p_fill'] for t in x])), 4))
    o['poisson_ci'] = [round(float(chi2.ppf(.025, 2 * A) / 2 / E) if A > 0 else 0.0, 3), round(float(chi2.ppf(.975, 2 * A + 2) / 2 / E), 3)]
    o['cut_candidate'] = bool(o['n'] >= 30 and o['ci'][1] < 1 and o['poisson_ci'][1] < 1); o['TOO_SHORT_IDEA56'] = o['nights'] < 14; return o
B = ['<5x', '5-50x', '50-300x', '300x+']
def table(x):
    return dict(all=ae(x), bands={b: ae([t for t in x if t['band'] == b]) for b in B},
                types={ty: ae([t for t in x if t['type'] == ty]) for ty in sorted({t['type'] for t in x})},
                type_x_band={f'{ty}|{b}': ae(g) for ty in sorted({t['type'] for t in x}) for b in B if len(g := [t for t in x if t['type'] == ty and t['band'] == b]) >= 10})
OUT = dict(reconciliation=RECON, excluded_from_AE=dict(collections.Counter(t['status'] if t['status'] != 'settled' else ('no p_fill' if not t['p_fill'] else 'won unknown (multi-market event)') for t in tick if t not in E2)),
           all_excl_barred=table([t for t in E2 if not t['barred']]), barred_nov28_29=table([t for t in E2 if t['barred']]), all_incl_barred=table(E2),
           window_excl_barred=table([t for t in E2 if t['tier'] == 'window' and not t['barred']]), historical=table([t for t in E2 if t['tier'] == 'historical']))
json.dump(OUT, open(os.path.join(H, 'exp67_idea104_results.json'), 'w'), indent=1, default=str)
json.dump(tick, open(os.path.join(H, 'exp67_idea104_tickets.json'), 'w'), indent=0, default=str)
print(json.dumps(OUT['reconciliation'], indent=1)); print(OUT['excluded_from_AE'])
for lab in ('all_excl_barred', 'barred_nov28_29', 'all_incl_barred', 'window_excl_barred', 'historical'):
    tb = OUT[lab]; print('==', lab, tb['all'])
    for b, c in tb['bands'].items(): print('  ', b, c)
    if lab == 'all_excl_barred':
        for k, c in tb['types'].items(): print('  T', k, c)
        for k, c in tb['type_x_band'].items(): print('  TB', k, c)
