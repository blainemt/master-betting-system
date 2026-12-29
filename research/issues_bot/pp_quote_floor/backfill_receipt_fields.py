#!/usr/bin/env python3
"""Sidecar backfill for data/real_kalshi_combos.jsonl (Issues Bot, Dec 9 2026). READ-ONLY on the ledger.

Writes data/real_kalshi_combos_backfill.jsonl (regenerated from scratch each run; the ledger itself is never edited).
One sidecar row per target ledger row, keyed by jsonl_line + order_id / id / ticket_id.

Targets
  A. placement rows dated before 2026-12-01 (PT) with no posted_mult  (the "227 rows": 231 such rows, 227 of them
     without inline legs; all 231 are included and flagged in_227_set).
  B. the Dec 8 FW1-3 / FX1-3 placement rows.

Fields
  posted_mult: 1 / product of recorded side-specific leg asks. Ask sources, in order:
     row.prod_ask (recorded product of leg asks; verified = 1/posted_mult on 25 rows that store both)
     legs (inline or legs_file) field ask -> side_ask -> live_ask -> market_ask
     legs yes_ask only when the leg side is yes or absent (cents if > 1)
     otherwise null + posted_mult_reason.
  FW/FX: chosen_quote (id, created_ts, all-in mult), order, fills[] from read-only Kalshi GETs cached in
     /workspace/issues-bot/receipt_fields/fwfx_kalshi_readonly.json (refresh with --fetch-kalshi; GET only).
     received_ts is null: the placer did not record when it first saw the quote on Dec 8.
  legs_espn: per leg source_game_id, espn_game_id, tip_time_utc from local sources only (master.db events read-only,
     data/cbb/games.parquet, local pool files). Unresolved -> null + reason.
  requote_rule_active: False for every row before the cutover 2026-12-09T01:10:00-08:00.
usage: python3 research/issues_bot/pp_quote_floor/backfill_receipt_fields.py [--fetch-kalshi]
"""
import argparse, json, math, os, sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, ROOT)
from research.issues_bot.pp_quote_floor import receipt_log_fields as R  # local read-only ESPN/tip resolver

LEDGER = os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')
OUT = os.path.join(ROOT, 'data', 'real_kalshi_combos_backfill.jsonl')
CACHE = '/workspace/issues-bot/receipt_fields/fwfx_kalshi_readonly.json'
FWFX = ['FW1', 'FW2', 'FW3', 'FX1', 'FX2', 'FX3']
HP = os.path.join(ROOT, 'research', 'live_snipe', 'dec08_hp')


def row_time(r):
    for k in ('placed_at', 'ts_pt', 'date'):
        if r.get(k): return str(r[k])
    return None


def is_placement(r):
    return not r.get('row_type') and r.get('event') in (None, 'accept_fill', 'accept_fill_reconstructed')


def load_legs(r):
    legs = r.get('legs')
    if isinstance(legs, list) and any(isinstance(l, dict) for l in legs):
        return [l for l in legs if isinstance(l, dict)], 'inline legs'
    lf = r.get('legs_file')
    if lf:
        p = lf if lf.startswith('/') else os.path.join(ROOT, lf)
        if not os.path.exists(p): return None, f'legs_file missing: {lf}'
        try:
            d = json.load(open(p))
        except Exception as e:
            return None, f'legs_file unreadable: {type(e).__name__}'
        L = d if isinstance(d, list) else d.get('legs')
        if isinstance(L, list) and L: return [l for l in L if isinstance(l, dict)], f'legs_file {os.path.basename(lf)}'
    return None, 'no legs recorded (no inline legs, no legs_file)'


def _num(x):
    try: return float(x)
    except (TypeError, ValueError): return None


def leg_side_ask(l):
    for k in ('ask', 'side_ask', 'live_ask', 'market_ask'):
        a = _num(l.get(k))
        if a is not None:
            if a > 1: a = a / 100.0
            return a, k
    side = str(l.get('side') or '').lower()
    if side in ('', 'yes'):
        a = _num(l.get('yes_ask'))
        if a is not None:
            if a > 1: a = a / 100.0
            return a, 'yes_ask'
    return None, None


def posted_for(r):
    legs, lsrc = load_legs(r)
    pa = _num(r.get('prod_ask'))
    leg_posted = None; fields = None; leg_reason = None
    if legs:
        res = [leg_side_ask(l) for l in legs]
        if all(a is not None and 0 < a < 1 for a, _ in res):
            leg_posted = 1 / math.prod(a for a, _ in res)
            fields = sorted(set(k for _, k in res))
        else:
            n_bad = sum(1 for a, _ in res if a is None or not (0 < a < 1))
            no_side = sum(1 for l in legs if str(l.get('side') or '').lower() == 'no' and l.get('yes_ask') is not None
                          and all(l.get(k) is None for k in ('ask', 'side_ask', 'live_ask', 'market_ask')))
            leg_reason = f'{n_bad}/{len(legs)} legs have no side-specific ask in {lsrc}' + (f' ({no_side} NO legs carry only yes_ask)' if no_side else '')
    if pa and 0 < pa < 1:
        out = dict(posted_mult=round(1 / pa, 4), posted_mult_source='row.prod_ask (1/prod_ask)')
        if leg_posted: out['posted_mult_check_from_legs'] = round(leg_posted, 4)
        return out
    if leg_posted:
        return dict(posted_mult=round(leg_posted, 4), posted_mult_source=f'{lsrc}: product of ' + '/'.join(fields))
    reason = leg_reason or lsrc
    return dict(posted_mult=None, posted_mult_source=None, posted_mult_reason=reason)


def espn_legs(legs):
    out = []
    for l in legs or []:
        e = R.resolve_leg(l)
        out.append(dict(ticker=l.get('ticker') or l.get('t') or l.get('market_ticker') or l.get('kalshi_ticker'),
                        source_game_id=e['source_game_id'], espn_game_id=e['espn_game_id'], tip_time_utc=e['tip_time_utc'],
                        espn_source=e['espn_source'], espn_reason=e['espn_reason']))
    return out


def fetch_kalshi():
    sys.path.insert(0, '/tmp')
    import kq  # signed GET helper
    P = '/trade-api/v2'; uid = '<redacted>'
    d = {}
    for t in FWFX:
        r = json.load(open(os.path.join(HP, f'placed_{t}.json')))
        o = dict(order_id=r['order_id'], rfq=r['rfq'], mve=r['mve'])
        s, j = kq.req('GET', P + f"/portfolio/orders/{r['order_id']}"); o['order'] = j.get('order')
        s, j = kq.req('GET', P + f"/portfolio/fills?order_id={r['order_id']}&limit=100")
        o['fills'] = [f for f in (j.get('fills') or []) if f.get('order_id') == r['order_id']]
        s, j = kq.req('GET', P + f"/communications/quotes?rfq_creator_user_id={uid}&rfq_id={r['rfq']}&limit=100")
        o['quotes'] = [q for q in (j.get('quotes') or []) if q.get('rfq_id') == r['rfq']]
        d[t] = o
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(d, open(CACHE, 'w'), indent=1)
    return d


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--fetch-kalshi', action='store_true'); a = ap.parse_args()
    cache = fetch_kalshi() if a.fetch_kalshi else (json.load(open(CACHE)) if os.path.exists(CACHE) else {})
    side = []
    for i, line in enumerate(open(LEDGER), 1):
        try: r = json.loads(line)
        except Exception: continue
        if not is_placement(r): continue
        t = row_time(r)
        tag = r.get('tag') if r.get('tag') in FWFX else (r.get('ticket_id') if r.get('ticket_id') in FWFX else None)
        pre = bool(t) and t[:10] < '2026-12-01' and r.get('posted_mult') is None
        if not pre and not tag: continue
        legs, lsrc = load_legs(r)
        inline = isinstance(r.get('legs'), list) and bool(r.get('legs'))
        row = dict(jsonl_line=i, order_id=r.get('order_id'), id=r.get('id'), tag=r.get('tag'), ticket_id=r.get('ticket_id'),
                   row_time=t, source=r.get('source'), backfill_kind=[k for k, v in (('pre_dec1_missing_posted_mult', pre), ('fw_fx_dec8', bool(tag))) if v],
                   in_227_set=bool(pre and not inline))
        if pre:
            row.update(posted_for(r))
        ft = t
        row['requote_rule_active'] = R.requote_rule_active(ft, False) if (ft and ('T' in ft)) else False
        row['requote_rule_cutover'] = R.REQUOTE_RULE_CUTOVER.isoformat()
        row['legs_espn'] = espn_legs(legs)
        row['legs_source'] = lsrc
        if tag:
            rec = json.load(open(os.path.join(HP, f'placed_{tag}.json')))
            c = cache.get(tag, {})
            qs = c.get('quotes') or []
            ex = [q for q in qs if q.get('status') == 'executed'] or qs
            q = ex[0] if ex else None
            allin_mult = rec['contracts'] / rec['stake_allin']
            row['chosen_quote'] = (dict(id=q.get('id'), created_ts=q.get('created_ts'), received_ts=None,
                                        received_ts_reason='not recorded by pp3/pp4 on Dec 8 (received time only logged from the Dec 9 receipt-fields patch on)',
                                        accepted_ts=q.get('accepted_ts'), no_bid_dollars=q.get('no_bid_dollars'), no_contracts_fp=q.get('no_contracts_fp'),
                                        allin_mult=round(allin_mult, 4), pct_of_posted_allin=rec.get('pct_of_posted'),
                                        source='Kalshi GET /communications/quotes (read-only)') if q else None)
            od = c.get('order')
            if od:
                ic = _num(od.get('initial_count_fp')); fc = _num(od.get('fill_count_fp'))
                row['order'] = dict({k: od.get(k) for k in ('order_id', 'status', 'created_time', 'initial_count_fp', 'fill_count_fp', 'remaining_count_fp',
                                                            'taker_fill_cost_dollars', 'taker_fees_dollars', 'yes_price_dollars')},
                                    pct_filled=(round(fc / ic, 4) if ic else None), source='Kalshi GET /portfolio/orders/{id} (read-only)')
            else:
                row['order'] = None
            fl = c.get('fills') or []
            row['fills'] = [dict({k: f.get(k) for k in ('fill_id', 'order_id', 'created_time', 'count_fp', 'yes_price_dollars', 'fee_cost', 'is_taker')},
                                 requote_rule_active=R.requote_rule_active(f.get('created_time'), False)) for f in fl]
            if rec.get('posted_mult') is not None:
                row['posted_mult'] = rec.get('posted_mult'); row['posted_mult_source'] = 'receipt (already logged)'
            row['legs_espn'] = espn_legs(rec.get('legs'))
        side.append(row)
    tmp = OUT + '.tmp'
    with open(tmp, 'w') as f:
        for row in side: f.write(json.dumps(row, default=str) + '\n')
    os.replace(tmp, OUT)
    # summary
    A = [x for x in side if 'pre_dec1_missing_posted_mult' in x['backfill_kind']]
    A227 = [x for x in A if x['in_227_set']]
    B = [x for x in side if 'fw_fx_dec8' in x['backfill_kind']]
    def cnt(rows, key):
        return sum(1 for x in rows if x.get(key) not in (None, [], {}))
    print(f'sidecar rows: {len(side)}  pre-Dec1 missing posted_mult: {len(A)} (in_227_set: {len(A227)})  FW/FX: {len(B)}')
    print(f'  posted_mult filled: {cnt(A, "posted_mult")}/{len(A)} (227-set: {cnt(A227, "posted_mult")}/{len(A227)})')
    import collections
    print('  posted sources:', dict(collections.Counter(x.get('posted_mult_source') for x in A)))
    print('  null reasons:', dict(collections.Counter(x.get('posted_mult_reason') for x in A if x.get('posted_mult') is None)))
    for name, rows in (('pre-Dec1', A), ('FW/FX', B)):
        tl = sum(len(x['legs_espn']) for x in rows)
        te = sum(1 for x in rows for l in x['legs_espn'] if l['espn_game_id'])
        tt = sum(1 for x in rows for l in x['legs_espn'] if l['tip_time_utc'])
        rows_any = sum(1 for x in rows if x['legs_espn'])
        rows_all = sum(1 for x in rows if x['legs_espn'] and all(l['espn_game_id'] for l in x['legs_espn']))
        print(f'  {name}: legs {tl}; espn_game_id {te}; tip_time_utc {tt}; rows with legs {rows_any}; rows all legs resolved {rows_all}')
    print(f'  FW/FX chosen_quote {cnt(B, "chosen_quote")}/{len(B)}  order {cnt(B, "order")}/{len(B)}  fills {cnt(B, "fills")}/{len(B)}')
    print(f'  requote_rule_active true: {sum(1 for x in side if x.get("requote_rule_active"))}/{len(side)}')


if __name__ == '__main__':
    main()
