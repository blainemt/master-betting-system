#!/usr/bin/env python3
"""Exp 88 = IDEA-122: sealed ledger of label=='forced attempt' tickets in data/real_kalshi_combos.jsonl.
PAPER / READ-ONLY. Does not place, does not edit the placer, does not write the jsonl.
Declared before running:
 - Universe: jsonl rows with label == 'forced attempt' (exact) as group 'forced_attempt', and label == 'forced attempt/high-payout' as group 'high_payout' (tags H50/H100/H250b). Groups are snapshotted and summed separately and are never mixed. Snapshot ticket id (or order_id/tag), ts_pt, games, fills, cal fields, and inline legs.
   The snapshot is sealed: later runs may append new tickets and fill outcomes, but must not rewrite previously stored cal_EV_filled / cal_joint / fill_yes_price.
 - Score AFTER 30 tickets OR 10 distinct nights (date of ts_pt, America/Los_Angeles), and only once those tickets are settled.
   Until then this is a count / snapshot, not a score. Gates are per group. The original 3 forced attempts stay in group forced_attempt; the Dec 1 17:42-17:44 PT high-payout rows are a new group.
 - When scoring (one look, later): realized $ vs sum(cal_EV_filled - 1); wins vs sum(cal_joint) and vs sum(fill_yes_price).
   realized $ = payout received - stake_allin (loss => -stake_allin; cash-out => cash_after - stake_allin if present).
   Also report stake-weighted expected $ = sum(stake_allin * (cal_EV_filled - 1)) as a sensitivity, not the primary.
   Game-clustered CIs are not required for the raw sums; nights and tickets are the declared units for the gate only.
 - The 3 current rows have no legs_file, so Exp 63 / Exp 68 cannot count them. This ledger uses inline legs for the snapshot.
   A CODEX_WORK_QUEUE.md entry asks Bet Placer to write a legs_file for forced attempts; Strategy Lab does not change the placer.
"""
import os, json, datetime as dt
from collections import OrderedDict
H = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(os.path.join(H, '../..'))
JSONL = os.path.join(R, 'data/real_kalshi_combos.jsonl')
OUT = os.path.join(H, 'exp88_idea122_ledger.json')
N_TIX, N_NIGHTS = 30, 10

def night(ts):
    if not ts: return None
    s = str(ts).replace('Z', '+00:00')
    t = dt.datetime.fromisoformat(s)
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone(dt.timedelta(hours=-8)))
    return t.astimezone(dt.timezone(dt.timedelta(hours=-8))).date().isoformat()

def group_of(r):
    lab = r.get('label')
    if lab == 'forced attempt':
        return 'forced_attempt'
    if lab == 'forced attempt/high-payout':
        return 'high_payout'
    return None

def row_id(r):
    return r.get('id') or r.get('order_id') or r.get('mve') or ((r.get('tag') or r.get('ticket') or 'row') + '@' + str(r.get('ts_pt') or ''))

def snap(r):
    legs = r.get('legs') or []
    return OrderedDict(
        id=row_id(r), ticket=r.get('ticket') or r.get('tag'), tag=r.get('tag'), group=group_of(r),
        ts_pt=r.get('ts_pt'), night=night(r.get('ts_pt')),
        status=r.get('status'), source=r.get('source'), n_legs=r.get('n_legs') or len(legs),
        games=list(r.get('games') or sorted({L.get('game') for L in legs if L.get('game')})),
        legs_file=r.get('legs_file'), has_inline_legs=bool(legs),
        stake_allin=r.get('stake_allin'), fill_yes_price=r.get('fill_yes_price'),
        cal_EV_filled=r.get('cal_EV_filled'), cal_joint=r.get('cal_joint'),
        model_joint=r.get('model_joint'), allin_mult=r.get('allin_mult'),
        contracts=r.get('contracts'), payout_if_win=r.get('payout_if_win'),
        cash_after=r.get('cash_after'), fee=r.get('fee'), mve=r.get('mve'),
        ev_minus_1=(None if r.get('cal_EV_filled') is None else float(r.get('cal_EV_filled')) - 1.0),
        stake_times_ev_minus_1=(None if r.get('cal_EV_filled') is None or r.get('stake_allin') is None
                                else float(r.get('stake_allin')) * (float(r.get('cal_EV_filled')) - 1.0)),
        realized_pnl=None, won=None,
        legs=[{k: L.get(k) for k in ('ticker', 'leg', 'game', 'tip', 'market', 'line', 'side', 'live_ask',
                                      'model_p', 'cal_p', 'cal_use', 'status')} for L in legs],
    )

def pt_from_settled(ts):
    if not ts:
        return None
    s = str(ts).replace('Z', '+00:00')
    t0 = dt.datetime.fromisoformat(s)
    if t0.tzinfo is None:
        t0 = t0.replace(tzinfo=dt.timezone.utc)
    return t0.astimezone(dt.timezone(dt.timedelta(hours=-8))).isoformat(timespec='seconds')

def settlement_index(rows):
    idx = {}
    for r in rows:
        if r.get('event') != 'settlement':
            continue
        keys = [r.get('ref_id'), r.get('id'), r.get('ticket'), r.get('tag')]
        tick = r.get('ticker') or ''
        if tick:
            keys.append(tick)
            keys.append(tick.split('-')[-1] if '-' in tick else None)
        rec = dict(result=r.get('result'), won=r.get('won'), pnl=r.get('pnl'),
                   payout=r.get('payout'), stake=r.get('stake'), contracts=r.get('contracts'),
                   settled_time=r.get('settled_time'), settled_time_pt=pt_from_settled(r.get('settled_time')),
                   graded_at=r.get('graded_at'), source=r.get('source'), note=r.get('note'),
                   ticker=r.get('ticker'), ref_id=r.get('ref_id'), leg_hits=r.get('leg_hits'))
        for k in keys:
            if k:
                idx[str(k)] = rec
    return idx

def match_settlement(s, idx):
    for k in (s.get('id'), s.get('ticket'), s.get('tag'), s.get('mve'),
              (str(s.get('mve') or '').split('-')[-1] if s.get('mve') else None)):
        if k and str(k) in idx:
            return idx[str(k)]
    return None

rows = [json.loads(l) for l in open(JSONL) if l.strip()]
force = [r for r in rows if group_of(r)]
SIDX = settlement_index(rows)
# seal: keep prior cal fields if an older ledger exists
prior = {}
if os.path.exists(OUT):
    try:
        old = json.load(open(OUT))
        for t in old.get('tickets') or []:
            prior[t['id']] = t
    except Exception:
        prior = {}
tickets = []
for r in force:
    s = snap(r)
    if s['id'] in prior:
        p = prior[s['id']]
        for k in ('cal_EV_filled', 'cal_joint', 'fill_yes_price', 'stake_allin', 'ev_minus_1', 'stake_times_ev_minus_1'):
            if p.get(k) is not None:
                s[k] = p[k]
        if p.get('legs'):
            s['legs'] = p['legs']
        # outcomes may update from a prior snapshot only if jsonl has not yet provided one
        if p.get('realized_pnl') is not None and s['realized_pnl'] is None:
            s['realized_pnl'] = p['realized_pnl']
            s['won'] = p['won']
    stl = match_settlement(s, SIDX)
    if stl:
        # jsonl settlement is authoritative for outcomes; never rewrite sealed cal fields
        s['realized_pnl'] = stl.get('pnl')
        won = stl.get('won')
        if won is None and stl.get('result'):
            won = str(stl.get('result')).lower() in ('yes', 'won', 'win')
        s['won'] = bool(won)
        s['payout'] = stl.get('payout')
        s['settled_time'] = stl.get('settled_time')
        s['settled_time_pt'] = stl.get('settled_time_pt')
        s['settlement_result'] = stl.get('result')
        s['settlement_ref'] = stl.get('ref_id')
        s['settlement_note'] = stl.get('note')
        s['outcome_source'] = stl.get('source')
        s['leg_hits'] = stl.get('leg_hits')
    tickets.append(s)

def is_settled(t):
    if t.get('realized_pnl') is not None or t.get('won') is not None or t.get('settlement_result'):
        return True
    return str(t.get('status') or '').lower() in ('settled', 'finalized', 'closed', 'won', 'lost', 'cashed')

def summarize(tix):
    nights = sorted({t['night'] for t in tix if t['night']})
    settled = [t for t in tix if is_settled(t)]
    open_ = [t for t in tix if t not in settled]
    scoreable = (len(tix) >= N_TIX or len(nights) >= N_NIGHTS) and len(open_) == 0 and len(tix) > 0
    gate = dict(need_tickets=N_TIX, need_nights=N_NIGHTS, n_tickets=len(tix), n_nights=len(nights),
                nights=nights, n_open=len(open_), n_settled=len(settled),
                n_missing_legs_file=sum(1 for t in tix if not t.get('legs_file')),
                scoreable=scoreable, scored=False)
    sums = dict(
        sum_cal_EV_filled_minus_1=round(sum(t['ev_minus_1'] or 0 for t in tix), 6),
        sum_stake_times_ev_minus_1=round(sum(t['stake_times_ev_minus_1'] or 0 for t in tix), 6),
        sum_cal_joint=round(sum((t['cal_joint'] or 0) for t in tix), 6),
        sum_fill_yes_price=round(sum((t['fill_yes_price'] or 0) for t in tix), 6),
        sum_stake_allin=round(sum((t['stake_allin'] or 0) for t in tix), 6),
    )
    # Descriptive partial on the settled subset only — not the one-look score
    desc = None
    if settled:
        desc = dict(
            label='DESCRIPTIVE_PARTIAL_NOT_A_SCORE',
            n_settled=len(settled),
            n_open=len(open_),
            realized_pnl=round(sum(t['realized_pnl'] or 0 for t in settled), 6),
            n_wins=sum(1 for t in settled if t.get('won')),
            vs_sum_cal_EV_filled_minus_1_settled=round(sum(t['ev_minus_1'] or 0 for t in settled), 6),
            vs_sum_cal_joint_settled=round(sum((t['cal_joint'] or 0) for t in settled), 6),
            vs_sum_fill_yes_price_settled=round(sum((t['fill_yes_price'] or 0) for t in settled), 6),
            sum_stake_allin_settled=round(sum((t['stake_allin'] or 0) for t in settled), 6),
        )
    score = None
    if scoreable:
        realized = sum(t['realized_pnl'] or 0 for t in tix)
        wins = sum(1 for t in tix if t.get('won'))
        score = dict(realized_pnl=realized, vs_sum_cal_EV_filled_minus_1=sums['sum_cal_EV_filled_minus_1'],
                     n_wins=wins, vs_sum_cal_joint=sums['sum_cal_joint'], vs_sum_fill_yes_price=sums['sum_fill_yes_price'])
        gate['scored'] = True
    return dict(gate=gate, running_sums=sums, descriptive_partial=desc, score=score)

groups = OrderedDict()
for gname in ('forced_attempt', 'high_payout'):
    groups[gname] = summarize([t for t in tickets if t.get('group') == gname])
# never mix the two groups into one sum; keep a count-only header
header = dict(n_tickets_all=len(tickets), groups=list(groups),
              note='Groups are scored and summed separately and must not be added together.')

out = dict(experiment='Exp 88', idea='IDEA-122', asof_pt=dt.datetime.now().astimezone().isoformat(timespec='seconds'),
           jsonl='data/real_kalshi_combos.jsonl', groups=groups, header=header, tickets=tickets,
           note='Groups not mixed: (1) forced_attempt = T1a/T2a/T3a; (2) high_payout = H50/H100/H250b. Order rows may still say status=open after a separate settlement event; outcomes come from event==settlement joined by ref_id. Score withheld per group until 30 tickets or 10 nights, all settled. Descriptive partials are not that score. Inline legs sealed.')
json.dump(out, open(OUT, 'w'), indent=1)
print('ALL', len(tickets))
for gname, g in groups.items():
    print('GROUP', gname, 'gate', g['gate'], 'sums', g['running_sums'], 'partial', g.get('descriptive_partial'))
for t in tickets:
    print(t.get('group'), t.get('tag') or t.get('ticket'), t['id'], t['ts_pt'], t['status'], 'stake', t['stake_allin'],
          'fill', t['fill_yes_price'], 'cal_EV', t['cal_EV_filled'], 'won', t.get('won'), 'pnl', t.get('realized_pnl'), 'settled_pt', t.get('settled_time_pt'))
