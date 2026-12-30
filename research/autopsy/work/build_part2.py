
SPORT_PREFIX = [('KXNCAAMB', 'cbb'), ('KXNCAAWB', 'cwbb'), ('KXNCAAF', 'cfb'), ('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'), ('KXMLB', 'mlb')]

def sport_of(series, fallback=None):
    for p, s in SPORT_PREFIX:
        if series.startswith(p): return s
    return (fallback or '').lower()

def mtype_of(series):
    s = series
    for p, _ in SPORT_PREFIX:
        if s.startswith(p): s = s[len(p):]; break
    prot = s.endswith('PROT')
    if prot: s = s[:-4]
    if 'TEAMTOTAL' in s: mt = 'team_total'
    elif 'TOTAL' in s: mt = 'total'
    elif 'SPREAD' in s: mt = 'spread'
    elif s in ('GAME', '1H'): mt = 'moneyline'
    else: mt = 'prop_' + s.lower()
    period = 'period' if re.match(r'(1H|2H|1Q|2Q|3Q|4Q)', s) else 'full'
    return mt, prot, period

def fnum(x):
    try:
        if x is None or x == '': return None
        v = float(x)
        if v > 1.0 and v <= 100.0: v = v / 100.0
        return v
    except Exception:
        return None

def leg_price(l, m):
    for v in (l.get('side_ask'), m.get('side_ask'), m.get('ask_at_place'), m.get('ask'), m.get('live_ask')):
        p = fnum(v)
        if p is not None and 0 < p < 1: return p
    return None

def leg_model(l, m):
    for v in (l.get('model_p'), m.get('model_p')):
        try:
            if v is not None: return float(v)
        except Exception: pass
    return None

def start_of(m, la):
    for k in ('start_utc', 'tip', 'start_time', 'sharp_commence_utc', 'game_tip_utc'):
        d = pts(m.get(k))
        if d: return d
    return None

def match_player(gid, code, pname):
    b = BOX.get(gid)
    if not b: return None
    if pname:
        n = norm(pname)
        c = [p for p in b['players'] if norm(p['name']) == n]
        if len(c) == 1: return c[0]
    if not code: return None
    best = []
    for p in b['players']:
        team = p['team']
        if not code.startswith(team): continue
        rest = code[len(team):]
        parts = p['name'].replace('.', '').split()
        if len(parts) < 2: continue
        fi = norm(parts[0])[:1]
        last = norm(parts[-1])
        # handle suffixes like Jr
        if last in ('jr', 'ii', 'iii', 'sr') and len(parts) >= 3: last = norm(parts[-2])
        if rest[:1].lower() == fi and norm(rest[1:]).startswith(last):
            best.append((len(last), p))
        elif rest[:1].lower() == fi and last.startswith(norm(re.sub(r'\d+$', '', rest[1:]))[:5]) and len(norm(re.sub(r'\d+$', '', rest[1:]))) >= 4:
            best.append((len(last) - 0.5, p))
    if best:
        best.sort(key=lambda x: -x[0])
        return best[0][1]
    return None

tickets = []
legs_out = []

def placed_time(t):
    v = ticket_field(t, ['placed_at', 'ts_pt', 'placed', 'ledgered_at'])
    return pts(v) if isinstance(v, str) else None

def build_ticket(t, tag, legs, ticket_result, source):
    s = settle.get(t, {})
    c = close.get(t)
    stake = s.get('stake')
    if stake is None: stake = ticket_field(t, ['stake', 'all_in', 'allin', 'stake_allin'])
    pnl = s.get('pnl')
    if c is not None and c.get('pnl') is not None: pnl = c['pnl']
    payout = s.get('max_payout') or ticket_field(t, ['max_payout', 'contracts', 'payout'])
    pt = placed_time(t)
    tickets.append({'ticker': t, 'tag': tag, 'ticket_result': ticket_result, 'stake': stake, 'pnl': pnl,
                    'cashed_out': c is not None, 'placed': pt.isoformat() if pt else None,
                    'placed_date': pt.astimezone(PT).date().isoformat() if pt else None,
                    'settled_time': s.get('settled_time'), 'n_legs': len(legs), 'source': source,
                    'target_multiple': ticket_field(t, ['target_multiple']), 'ticket_type': 'combo'})
    return pt

for t, d in lg.items():
    pt = build_ticket(t, d.get('tag'), d['legs'], d.get('ticket_result'), 'leg_grades')
    for l in d['legs']:
        legs_out.append({'ticket': t, 'tag': d.get('tag'), 'market_ticker': l['market_ticker'], 'side': l['side'], 'series': l['series'],
                         'outcome': l['outcome'], 'result': l.get('result'), 'expiration_value': l.get('expiration_value'),
                         'g_side_ask': l.get('side_ask'), 'g_model_p': l.get('model_p'), 'sport_g': l.get('sport_from_series'),
                         'placed': pt, 'ticket_result': d.get('ticket_result')})

# Dec 29 tickets not yet in leg_grades
D29 = json.load(open(f'{W}/dec29_fetch.json'))
for mt, v in D29['combos'].items():
    if mt in lg: continue
    files = sorted(v['files'])
    base = json.load(open(files[0]))
    tag = base.get('tag')
    stake = 0.0
    for f in files:
        x = json.load(open(f))
        stake += float(x.get('all_in') or x.get('allin') or x.get('stake') or 0)
    legs = []
    for l in v['legs']:
        r = D29['legs'].get(l['market_ticker'], {})
        rr = r.get('result')
        if rr in ('yes', 'no'): o = 'hit' if rr == l['side'] else 'miss'
        elif rr == 'scalar': o = 'void'
        else: o = 'unfinalized'
        legs.append((l, r, o))
    if v['result'] in ('yes', 'no', 'scalar'): tr = v['result']
    elif any(o == 'miss' for _, _, o in legs): tr = 'no'
    else: tr = 'open'
    pt = placed_time(mt)
    if pt is None: pt = pts(base.get('ts_pt'))
    payout = base.get('contracts') or base.get('max_payout')
    tickets.append({'ticker': mt, 'tag': tag, 'ticket_result': tr, 'stake': round(stake, 4), 'pnl': None, 'cashed_out': False,
                    'placed': pt.isoformat() if pt else None, 'placed_date': pt.astimezone(PT).date().isoformat() if pt else None,
                    'settled_time': None, 'n_legs': len(legs), 'source': 'dec29_fetch', 'target_multiple': base.get('target_multiple'),
                    'ticket_type': 'combo', 'payout': payout, 'files': files})
    for l, r, o in legs:
        series = l['market_ticker'].split('-')[0]
        legs_out.append({'ticket': mt, 'tag': tag, 'market_ticker': l['market_ticker'], 'side': l['side'], 'series': series,
                         'outcome': o, 'result': r.get('result'), 'expiration_value': r.get('expiration_value'),
                         'g_side_ask': None, 'g_model_p': None, 'sport_g': None, 'placed': pt, 'ticket_result': tr})

# cash-out-only tickets (no settlement row): include at ticket level for P&L only
for t, c in close.items():
    if t not in settle and t not in lg:
        tickets.append({'ticker': t, 'tag': c.get('tag'), 'ticket_result': 'cashed_out', 'stake': c.get('stake'), 'pnl': c.get('pnl'),
                        'cashed_out': True, 'placed': None, 'placed_date': None, 'settled_time': None, 'n_legs': None,
                        'source': 'close_only', 'ticket_type': 'combo'})

# ---------- enrich legs ----------
game_cache = {}
match_stats = collections.Counter()
for L in legs_out:
    t = L['ticket']
    m = meta.get((t, L['market_ticker'], L['side']), {})
    la = legs_all.get((t, L['market_ticker'], L['side']), {})
    sport = sport_of(L['series'], L.get('sport_g'))
    mt, prot, period = mtype_of(L['series'])
    L['sport'] = sport; L['mtype'] = mt; L['prot'] = prot; L['period'] = period
    L['price'] = leg_price({'side_ask': L['g_side_ask']}, m)
    if L['price'] is None and la.get('ask') is not None: L['price'] = fnum(la.get('ask'))
    L['model_p'] = leg_model({'model_p': L['g_model_p']}, m)
    if L['model_p'] is None and la.get('model_p') is not None: L['model_p'] = la.get('model_p')
    L['cal_p'] = m.get('cal_p', m.get('p_cal', la.get('cal_use')))
    L['player'] = m.get('player') or la.get('player')
    L['proj_min_logged'] = m.get('projected_minutes', m.get('proj_min'))
    L['injury_status'] = m.get('injury_status') or la.get('injury_at_entry')
    parts = L['market_ticker'].split('-')
    key = parts[1] if len(parts) > 1 else ''
    L['game_key'] = key
    gk = (sport, key)
    if gk not in game_cache: game_cache[gk] = find_game(sport, key)
    g = game_cache[gk]
    L['game_id'] = g['id'] if g else None
    placed = L['placed']
    start = start_of(m, la) or (g['start'] if g else None)
    L['start'] = start.isoformat() if start else None
    live = None
    if m.get('phase') in ('live', 'pregame'): live = m['phase'] == 'live'
    elif isinstance(m.get('is_live'), bool): live = m['is_live']
    elif isinstance(m.get('live'), bool): live = m['live']
    elif la.get('placed_in_game') is not None: live = bool(la.get('placed_in_game'))
    if live is None and placed and start: live = placed >= start
    L['live'] = live
    L['lead_h'] = ((start - placed).total_seconds() / 3600.0) if (placed and start) else None
    # home/away of the leg's subject
    subj = None
    if g and len(parts) > 2:
        tail = parts[2]
        for tm in (g['home'], g['away']):
            if tail.startswith(tm):
                if subj is None or len(tm) > len(subj): subj = tm
    if g and mt in ('total',) : subj = None
    L['subject_team'] = subj
    L['home_away'] = None if not (g and subj) else ('home' if subj == g['home'] else 'away')
    if g:
        L['game_margin'] = (abs(g['hs'] - g['as']) if g['hs'] is not None and g['as'] is not None and g['final'] else None)
        if subj:
            rd = rest_days(sport, subj, g)
            L['rest_days'] = rd
            L['b2b'] = (rd == 1) if rd is not None else None
        opp = None
        if subj: opp = g['away'] if subj == g['home'] else g['home']
        L['opp_b2b'] = (rest_days(sport, opp, g) == 1) if opp and rest_days(sport, opp, g) is not None else None
    # NBA player minutes
    if sport == 'nba' and mt.startswith('prop_') and g:
        code = parts[2] if len(parts) > 2 else None
        p = match_player(g['id'], code, L['player'] if isinstance(L['player'], str) else None)
        b = BOX.get(g['id'])
        if p and b and b['completed']:
            match_stats['matched'] += 1
            L['p_name'] = p['name']; L['p_id'] = p['id']; L['p_team'] = p['team']
            L['act_min'] = p['min']; L['act_starter'] = p['starter']; L['act_dnp'] = p['dnp']; L['dnp_reason'] = p['reason']
            L.update(baseline(p['id'], g['start']))
            if L['player'] is None: L['player'] = p['name']
            mg = L.get('game_margin')
            L['blowout20'] = (mg >= 20) if mg is not None else None
        else:
            match_stats['unmatched_or_incomplete'] += 1
    L['placed'] = placed.isoformat() if placed else None

json.dump({'tickets': tickets, 'legs': legs_out}, open(f'{W}/dataset.json', 'w'), default=str)
print('tickets', len(tickets), collections.Counter(x['ticket_result'] for x in tickets))
print('legs', len(legs_out), collections.Counter(L['outcome'] for L in legs_out))
print('price missing', sum(L['price'] is None for L in legs_out), 'model missing', sum(L['model_p'] is None for L in legs_out))
print('live', collections.Counter(str(L['live']) for L in legs_out))
print('game matched', collections.Counter((L['sport'], L['game_id'] is not None) for L in legs_out if L['sport'] in ('nba', 'nhl')))
print('minutes', match_stats)
print('placed missing', sum(L['placed'] is None for L in legs_out))
