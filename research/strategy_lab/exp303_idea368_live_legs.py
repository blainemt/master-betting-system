#!/usr/bin/env python3
"""Exp 303 / IDEA-368: forward ledger of every LIVE-placed leg on real Kalshi tickets from 2026-12-17 PT on.
Builds on IDEA-238 (live-leg ledger). Paper/offline only. READ-ONLY on data/real_kalshi_combos.jsonl and on
research/live_snipe/**/placed_*.json. No network, no orders, no DB access, not a daemon. Idempotent: every run
rebuilds the outputs from the source files and overwrites them.

Usage (repo root):  python3 research/strategy_lab/exp303_idea368_live_legs.py

Definitions (frozen at creation, Dec 17 2026):
- Live-placed ticket: a non-settlement, non-leg_grades row of data/real_kalshi_combos.jsonl with a legs list and
  PT placement date (ts_pt or placed_at) >= 2026-12-17, that is live if ANY of: live_in_game / live_ingame /
  in_game is true, "LIVE" in tag or ticket_id, or "LIVE_IN_GAME" in the gate text. Top-up rows of the same
  ticket are merged by combo ticker (latest row with legs wins).
- Leg instance: (ticket, market_ticker, side). ask_at_fill = leg side_ask (fallback ask) as logged on the
  placement row = the leg's side ask at the quote used for the fill ("last-recorded ask").
- settled_hit: from the latest row_type == "leg_grades" row for the same combo ticker and (market_ticker, side):
  outcome hit -> 1, miss -> 0, void / unfinalized / missing -> None (excluded from hit stats, counted).
- Unique leg (dedup key): (date_pt, market_ticker, side.lower()). Across instances the LAST-recorded ask is kept
  (instance with the latest leg quote_ts, tie -> latest ticket placement time), matching Ideas' Dec 16
  convention (unique 0.800 vs 0.823). First-recorded-ask and instance-weighted views are reported as sensitivity.
- minutes_left / margin: NOT logged per leg on Dec 16 live tickets. Derived, when possible, from the ticket's
  live_state_accept (game clock / period / score at accept, keyed "AWAY @ HOME") matched to the leg game code
  (e.g. 26DEC16LALMIN -> "LAL @ MIN"); leg-level mins/margin fields are used if a placer ever logs them.
  minutes_left = clock + regulation length of the remaining periods (NBA 4x12, NHL 3x20, NCAAB 2x20); overtime
  -> clock only; unknown layout -> None. margin = |home - away| score.
- model_p: leg p_cal, else model_p (None on Dec 16 live legs).
- Sport: leg sport, else sport_from_series / series prefix.
- Look gates: ONE-SHOT look at >= 300 unique settled legs AND >= 7 distinct PT nights. Under Blaine's standing
  orders < 14 nights is TOO SHORT, so a 14-night full-bar gate is tracked too. Before the gate, the script
  reports counts, coverage and running stats labelled "RUNNING (no look)". LOOK.json is written once, when the
  one-shot gate is first met, and never overwritten.
- CI: date-(night-)clustered bootstrap of mean(hit - ask), B 4000, seed 368, 90% percentile CI, only if n_days >= 2.
- Pre-registered secondary state splits (added Dec 17 2026, zero new data, scored at Exp 303's existing gate):
  * IDEA-372: live NBA/NCAAB NO player props -> late_blowout (|margin| >= 15, minutes_left <= 10) vs
    close_crunch (|margin| <= 6, minutes_left <= 8) vs other_state (plus unknown_state).
  * V-372a: NHL live legs -> empty_net_window (minutes_left <= 3, 1 <= |margin| <= 2) vs non_empty_net (plus unknown_state).
"""
import json, os, re, sys, glob, math, random, datetime, collections

R = '/workspace/master-betting'
SRC = f'{R}/data/real_kalshi_combos.jsonl'
OUT = f'{R}/research/strategy_lab/exp303_data'
START = '2026-12-17'
GATE_LEGS, GATE_NIGHTS, FULL_NIGHTS = 300, 7, 14
B, SEED = 4000, 368


def pt_now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def load_rows():
    rows = []
    with open(SRC) as f:
        for i, l in enumerate(f, 1):
            if l.strip():
                r = json.loads(l); r['_line'] = i; rows.append(r)
    return rows


def tkey(r):
    return r.get('ticker') or r.get('market_ticker') or r.get('mve')


def ptime(r):
    return str(r.get('ts_pt') or r.get('placed_at') or r.get('fill_pt') or '')


def is_live(r):
    why = []
    for k in ('live_in_game', 'live_ingame', 'in_game'):
        if r.get(k) is True: why.append(k)
    if 'LIVE' in str(r.get('tag') or '').upper() or 'LIVE' in str(r.get('ticket_id') or '').upper(): why.append('tag_LIVE')
    g = r.get('gate')
    gt = json.dumps(g) if g is not None else ''
    if 'LIVE_IN_GAME' in gt: why.append('gate_LIVE_IN_GAME')
    return why


def sport_of(l):
    s = l.get('sport') or l.get('sport_from_series')
    if s: return str(s).lower()
    t = str(l.get('market_ticker') or l.get('ticker') or '')
    if t.startswith('KXNBA'): return 'nba'
    if t.startswith('KXNHL'): return 'nhl'
    if t.startswith('KXNCAAMB') or t.startswith('KXNCAAB'): return 'ncaab'
    if t.startswith('KXNFL'): return 'nfl'
    return 'other'


def leg_ticker(l):
    return l.get('market_ticker') or l.get('ticker')


def game_of(l):
    g = l.get('game')
    if g: return g
    t = str(leg_ticker(l) or '')
    p = t.split('-')
    return p[1] if len(p) > 1 else None


def clock_min(c):
    try:
        c = str(c)
        if ':' in c:
            m, s = c.split(':'); return float(m) + float(s) / 60
        return float(c)
    except Exception:
        return None


LAYOUT = {'nba': (4, 12.0), 'nhl': (3, 20.0), 'ncaab': (2, 20.0)}


def minutes_left(sport, st):
    status = str(st.get('status') or '')
    if 'FINAL' in status: return 0.0
    per, clk = st.get('period'), clock_min(st.get('clock'))
    if per is None or clk is None: return None
    per = int(per)
    if sport not in LAYOUT: return None
    nper, plen = LAYOUT[sport]
    if sport == 'ncaab' and per > 2: return None  # unexpected layout; do not guess
    if per > nper: return round(clk, 2)  # overtime: only the OT clock is known
    return round(clk + plen * (nper - per), 2)


def margin_of(st):
    sc = str(st.get('score') or '')
    nums = [int(x) for x in re.findall(r'\b(\d+)\b', sc)]
    if len(nums) == 2: return abs(nums[0] - nums[1])
    return None


def state_for_game(states, game):
    """states keyed 'AWAY @ HOME'; game like '26DEC16LALMIN'. Match if AWAY+HOME equals the code after the date."""
    if not states or not game: return None, None
    code = re.sub(r'^\d\d[A-Z]{3}\d\d', '', str(game)).replace('@', '')
    hits = []
    for k, v in states.items():
        if ' @ ' not in k: continue
        a, h = [x.strip() for x in k.split(' @ ', 1)]
        if a + h == code: hits.append((k, v))
    if len(hits) == 1: return hits[0]
    return None, None


def find_placement_file(lg, tag):
    if lg:
        for s in lg.get('placement_sources') or []:
            n = s.get('name') or ''
            if n.endswith('.json') and '/placed_' in n and os.path.exists(f'{R}/{n}'): return f'{R}/{n}'
    if tag:
        c = glob.glob(f'{R}/research/live_snipe/*/placed_{tag}.json')
        if c: return sorted(c)[0]
    return None


def latest_leg_grades(rows):
    lg = {}
    for r in rows:
        if r.get('row_type') == 'leg_grades' and r.get('ticker'):
            lg[r['ticker']] = r  # later line wins
    return lg


def collect(rows, start, end=None):
    """Return (tickets, instances) for live tickets with start <= PT date <= end (end None = open)."""
    lg = latest_leg_grades(rows)
    tickets = {}
    for r in rows:
        if r.get('row_type') == 'leg_grades' or r.get('event') in ('settlement', 'close'): continue
        legs = r.get('legs')
        if not legs or not isinstance(legs, list) or not isinstance(legs[0], dict): continue
        d = ptime(r)[:10]
        if not d or d < start or (end and d > end): continue
        k = tkey(r)
        why = is_live(r)
        if k in tickets:
            tickets[k]['rows'].append(r['_line'])
            if why: tickets[k]['live_why'] = sorted(set(tickets[k]['live_why']) | set(why))
            tickets[k]['row'] = r  # latest row with legs wins
        else:
            tickets[k] = dict(key=k, rows=[r['_line']], live_why=why, row=r, date=d)
    live = {k: t for k, t in tickets.items() if t['live_why']}
    inst = []
    tinfo = []
    for k, t in live.items():
        r = t['row']; tag = r.get('tag') or r.get('ticket_id')
        g = lg.get(k)
        grades = {}
        if g:
            for x in g['legs']:
                grades[(x.get('market_ticker'), str(x.get('side')).lower())] = x
        pf = find_placement_file(g, tag)
        states = None
        if pf:
            try: states = json.load(open(pf)).get('live_state_accept')
            except Exception: states = None
        if states is None and isinstance(r.get('live_state_accept'), dict): states = r['live_state_accept']
        tinfo.append(dict(ticket=k, tag=tag, date_pt=t['date'], placed_pt=ptime(r), n_legs=len(r['legs']),
                          live_why=t['live_why'], rows=t['rows'], leg_grades_found=g is not None,
                          placement_file=pf.replace(R + '/', '') if pf else None, live_state_accept_found=states is not None,
                          ticket_result=(g or {}).get('ticket_result')))
        for l in r['legs']:
            tk = leg_ticker(l); side = str(l.get('side') or '').lower()
            ask = l.get('side_ask'); ask_src = 'side_ask'
            if ask is None: ask = l.get('ask'); ask_src = 'ask'
            sp = sport_of(l)
            gr = grades.get((tk, side))
            if gr is not None and gr.get('side_ask') is not None and ask is None:
                ask = gr.get('side_ask'); ask_src = 'leg_grades.side_ask'
            outcome = (gr or {}).get('outcome')
            hit = 1 if outcome == 'hit' else 0 if outcome == 'miss' else None
            mp = l.get('p_cal') if l.get('p_cal') is not None else l.get('model_p')
            if mp is None and gr is not None:
                mp = gr.get('p_cal') if gr.get('p_cal') is not None else gr.get('model_p')
            ml = l.get('mins'); mg = l.get('margin'); st_src = 'leg_field' if (ml is not None or mg is not None) else None
            state = None
            if ml is None or mg is None:
                key, state = state_for_game(states, game_of(l))
                if state is not None:
                    st_src = f'live_state_accept[{key}]'
                    if ml is None: ml = minutes_left(sp, state)
                    if mg is None: mg = margin_of(state)
            inst.append(dict(date_pt=t['date'], ticket_id=tag, ticket=k, placed_pt=ptime(r), leg_id=tk, side=side,
                             game=game_of(l), sport=sp, ask_at_fill=ask, ask_source=ask_src, quote_ts=l.get('quote_ts'),
                             minutes_left=ml, margin=mg, game_state=state, state_source=st_src, model_p=mp,
                             outcome=outcome, settled_hit=hit,
                             source_fields_present=dict(ask_at_fill=ask is not None, sport=bool(l.get('sport') or l.get('sport_from_series')),
                                                        minutes_left_leg_field=l.get('mins') is not None, margin_leg_field=l.get('margin') is not None,
                                                        game_state_at_accept=state is not None, model_p=mp is not None,
                                                        quote_ts=l.get('quote_ts') is not None, leg_grades=gr is not None)))
    return tinfo, inst


def dedup(inst):
    groups = collections.OrderedDict()
    for x in inst:
        groups.setdefault((x['date_pt'], x['leg_id'], x['side']), []).append(x)
    uniq = []
    for key, v in groups.items():
        vs = sorted(v, key=lambda x: (str(x['quote_ts'] or ''), str(x['placed_pt'] or '')))
        last, first = vs[-1], vs[0]
        asks = [x['ask_at_fill'] for x in vs if x['ask_at_fill'] is not None]
        hits = {x['settled_hit'] for x in v if x['settled_hit'] is not None}
        u = dict(last)
        u['dedup_key'] = list(key)
        u['n_instances'] = len(v)
        u['tickets'] = sorted({x['ticket_id'] for x in v})
        u['ask_last'] = last['ask_at_fill'] if last['ask_at_fill'] is not None else (asks[-1] if asks else None)
        u['ask_first'] = first['ask_at_fill'] if first['ask_at_fill'] is not None else (asks[0] if asks else None)
        u['ask_mean_instances'] = (sum(asks) / len(asks)) if asks else None
        u['ask_differs_across_instances'] = len(set(asks)) > 1
        u['settled_hit'] = (list(hits)[0] if len(hits) == 1 else None)
        u['outcome_conflict'] = len(hits) > 1
        u['hit_minus_ask'] = (u['settled_hit'] - u['ask_last']) if (u['settled_hit'] is not None and u['ask_last'] is not None) else None
        u['is_player_prop'] = is_player_prop(u['leg_id'])
        u['idea372_state'] = idea372_state(u)
        u['v372a_nhl_state'] = v372a_nhl_state(u)
        uniq.append(u)
    return uniq


def boot_ci(items, ask_field='ask_last'):
    by = collections.defaultdict(list)
    for x in items: by[x['date_pt']].append(x['settled_hit'] - x[ask_field])
    days = sorted(by)
    if len(days) < 2: return None
    rng = random.Random(SEED)
    vals = []
    for _ in range(B):
        pick = [rng.choice(days) for _ in days]
        s = [v for d in pick for v in by[d]]
        vals.append(sum(s) / len(s))
    vals.sort()
    return [round(vals[int(0.05 * B)], 4), round(vals[int(0.95 * B) - 1], 4)]


def stats(uniq, ask_field='ask_last', ci=True):
    s = [x for x in uniq if x['settled_hit'] is not None and x.get(ask_field) is not None]
    days = sorted({x['date_pt'] for x in s})
    out = dict(date_min=days[0] if days else None, date_max=days[-1] if days else None, n_days=len(days),
               n_unique_legs=len(s), n_unique_legs_all=len(uniq),
               n_tickets=len({(x['date_pt'], t) for x in uniq for t in x['tickets']}),
               n_unsettled_or_void=sum(1 for x in uniq if x['settled_hit'] is None),
               n_missing_ask=sum(1 for x in uniq if x.get(ask_field) is None))
    if s:
        hr = sum(x['settled_hit'] for x in s) / len(s); ma = sum(x[ask_field] for x in s) / len(s)
        out.update(hit_rate=round(hr, 4), mean_ask=round(ma, 4), hit_minus_ask=round(hr - ma, 4),
                   n_with_model_p=sum(1 for x in s if x['model_p'] is not None))
        out['ci90_date_clustered'] = boot_ci(s, ask_field) if ci else None
    else:
        out.update(hit_rate=None, mean_ask=None, hit_minus_ask=None, n_with_model_p=0, ci90_date_clustered=None)
    return out



GAME_MARKET_SUFFIXES = ('SPREAD', 'TOTAL', 'GAME', 'ML', 'WINNER', 'TEAMTOTAL')


def is_player_prop(leg_id):
    prefix = str(leg_id or '').split('-')[0].upper()
    return bool(prefix) and not any(prefix.endswith(s) for s in GAME_MARKET_SUFFIXES)


def idea372_state(x):
    """Pre-registered secondary split (IDEA-372): live NBA/NCAAB NO player props by game state."""
    if x.get('sport') not in ('nba', 'ncaab') or x.get('side') != 'no' or not is_player_prop(x.get('leg_id')):
        return None
    mg, ml = x.get('margin'), x.get('minutes_left')
    if mg is None or ml is None:
        return 'unknown_state'
    if mg >= 15 and ml <= 10:
        return 'late_blowout'
    if mg <= 6 and ml <= 8:
        return 'close_crunch'
    return 'other_state'


def v372a_nhl_state(x):
    """Pre-registered secondary split (V-372a): NHL live legs by empty-net window."""
    if x.get('sport') != 'nhl':
        return None
    mg, ml = x.get('margin'), x.get('minutes_left')
    if mg is None or ml is None:
        return 'unknown_state'
    if ml <= 3 and 1 <= mg <= 2:
        return 'empty_net_window'
    return 'non_empty_net'


def summarize(tinfo, inst, uniq):
    settled_days = sorted({x['date_pt'] for x in uniq if x['settled_hit'] is not None})
    n_settled = sum(1 for x in uniq if x['settled_hit'] is not None)
    overall = stats(uniq)
    sports = sorted({x['sport'] for x in uniq})
    splits = {f'sport={sp}': stats([x for x in uniq if x['sport'] == sp]) for sp in sports}
    splits['ask_lt_0.85'] = stats([x for x in uniq if x['ask_last'] is not None and x['ask_last'] < 0.85])
    splits['ask_ge_0.85'] = stats([x for x in uniq if x['ask_last'] is not None and x['ask_last'] >= 0.85])
    cov = dict(n_instances=len(inst), n_unique=len(uniq))
    for f in ('ask_at_fill', 'minutes_left', 'margin', 'model_p'):
        cov[f'{f}_nonnull_instances'] = sum(1 for x in inst if x[f] is not None)
    cov['minutes_left_leg_field_instances'] = sum(1 for x in inst if x['source_fields_present']['minutes_left_leg_field'])
    cov['margin_leg_field_instances'] = sum(1 for x in inst if x['source_fields_present']['margin_leg_field'])
    cov['sport_native_instances'] = sum(1 for x in inst if x['source_fields_present']['sport'])
    cov['tickets_with_live_state_accept'] = sum(1 for t in tinfo if t['live_state_accept_found'])
    one = n_settled >= GATE_LEGS and len(settled_days) >= GATE_NIGHTS
    full = n_settled >= GATE_LEGS and len(settled_days) >= FULL_NIGHTS
    gate = dict(one_shot_rule=f'>= {GATE_LEGS} unique settled legs AND >= {GATE_NIGHTS} distinct PT nights',
                n_unique_settled_legs=n_settled, n_settled_nights=len(settled_days),
                one_shot_gate_met=one, full_bar_rule=f'>= {GATE_LEGS} unique settled legs AND >= {FULL_NIGHTS} distinct PT nights',
                full_bar_14_nights_met=full,
                note=('TOO SHORT: fewer than 14 PT nights (Blaine standing orders), even if the 7-night one-shot gate is met'
                      if len(settled_days) < FULL_NIGHTS else '14+ PT nights'))
    idea372_splits = {
        b: stats([x for x in uniq if x.get('idea372_state') == b])
        for b in ('late_blowout', 'close_crunch', 'other_state', 'unknown_state')
    }
    v372a_splits = {
        b: stats([x for x in uniq if x.get('v372a_nhl_state') == b])
        for b in ('empty_net_window', 'non_empty_net', 'unknown_state')
    }
    secondary_preregistered = dict(
        idea372_nba_ncaab_no_player_props=idea372_splits,
        v372a_nhl_empty_net=v372a_splits,
    )
    return dict(overall=overall, splits=splits, secondary_preregistered=secondary_preregistered,
                sensitivity=dict(ask_first=stats(uniq, 'ask_first'), ask_mean_instances=stats(uniq, 'ask_mean_instances'),
                                 instances=instance_stats(inst),
                                 n_unique_with_ask_differing_across_instances=sum(1 for x in uniq if x['ask_differs_across_instances']),
                                 n_outcome_conflicts=sum(1 for x in uniq if x['outcome_conflict'])),
                coverage=cov, gate=gate)


def instance_stats(inst):
    s = [x for x in inst if x['settled_hit'] is not None and x['ask_at_fill'] is not None]
    if not s: return dict(n_instances=0)
    hr = sum(x['settled_hit'] for x in s) / len(s); ma = sum(x['ask_at_fill'] for x in s) / len(s)
    return dict(n_instances=len(s), hit_rate=round(hr, 4), mean_ask=round(ma, 4), hit_minus_ask=round(hr - ma, 4))


def dec16_baseline(rows):
    tinfo, inst = collect(rows, '2026-12-16', '2026-12-16')
    uniq = dedup(inst)
    S = summarize(tinfo, inst, uniq)
    # ticket-level settlement baseline for all Dec 16 placed tickets
    st = [r for r in rows if r.get('event') == 'settlement' and str(r.get('settled_time') or '') >= '2026-12-17T00']
    st = [r for r in st if not str(r.get('tag') or '').startswith('U15')]
    base = dict(n_settled_tickets=len(st), stake=round(sum(r.get('stake') or 0 for r in st), 4),
                pnl=round(sum(r.get('pnl') or 0 for r in st), 4),
                wins=[dict(tag=r.get('tag'), n_legs=r.get('n_legs'), pnl=r.get('pnl')) for r in st if r.get('won')])
    S['tickets_settled_dec16_placed'] = base
    S['live_tickets'] = tinfo
    return S, uniq, inst


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = load_rows()
    tinfo, inst = collect(rows, START)
    uniq = dedup(inst)
    S = summarize(tinfo, inst, uniq)
    base, buniq, binst = dec16_baseline(rows)
    status = dict(exp=303, idea='IDEA-368', generated_pt=pt_now(), window_start=START, source='data/real_kalshi_combos.jsonl (read-only)',
                  dedup_key='(date_pt, market_ticker, side.lower()); ask = last-recorded ask across instances',
                  live_tickets=tinfo, forward=S, baseline_dec16_reference_only=base,
                  label='RUNNING (no look)' if not S['gate']['one_shot_gate_met'] else 'ONE-SHOT GATE MET')
    look = f'{OUT}/LOOK.json'
    if S['gate']['one_shot_gate_met'] and not os.path.exists(look):
        json.dump(dict(status, look_written_pt=pt_now()), open(look, 'w'), indent=1, default=str)
    status['look_file_exists'] = os.path.exists(look)
    with open(f'{OUT}/ledger_instances.jsonl', 'w') as f:
        for x in inst: f.write(json.dumps(x, default=str) + '\n')
    with open(f'{OUT}/ledger_unique_legs.jsonl', 'w') as f:
        for x in uniq: f.write(json.dumps(x, default=str) + '\n')
    with open(f'{OUT}/baseline_dec16_unique_legs.jsonl', 'w') as f:
        for x in buniq: f.write(json.dumps(x, default=str) + '\n')
    json.dump(status, open(f'{OUT}/status.json', 'w'), indent=1, default=str)
    o = S['overall']
    print(json.dumps(dict(label=status['label'], forward_live_tickets=len(tinfo), forward_overall=o, gate=S['gate'],
                          coverage=S['coverage'], baseline_dec16=dict(tickets=base['tickets_settled_dec16_placed'], live=base['overall'],
                          splits=base['splits'], secondary_preregistered=base['secondary_preregistered'], sensitivity=base['sensitivity'], coverage=base['coverage'])), indent=1, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
