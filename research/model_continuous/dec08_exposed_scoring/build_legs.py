"""Dec 8 exposed scoring (CURRENT 19): distinct legs from the 13 settled Dec 8 tickets, model p vs ask vs Kalshi result.
Outcomes: public Kalshi /markets results fetched 2026-12-08 ~21:25 PT (kalshi_results_dec08.json)."""
import json, re, sys, collections, csv
sys.path.insert(0, '/workspace/master-betting/research/cbb')
import market_anchor as MA
R = '/workspace/master-betting/'
OUT = R + 'research/model_continuous/dec08_exposed_scoring/'
T = ['BAa', 'BBa', 'BCb', 'BFa', 'BGa', 'CBa', 'CCa', 'DAa', 'HAa', 'QBa', 'FX1', 'FX2', 'FX3']
res = json.load(open(OUT + 'kalshi_results_dec08.json'))
C = json.load(open(R + 'research/live_snipe/dec08_hp/cbbpool.json'))
cb = {}
for c in C:
    cb.setdefault(c['t'], c)

# fill-row legs (combos jsonl) for side_ask cross-check
L = [json.loads(l) for l in open(R + 'data/real_kalshi_combos.jsonl') if l.strip()]
fill = {}
for r in L:
    if r.get('tag') in T and r.get('event') != 'settlement' and 'legs' in r:
        for x in r['legs']:
            fill.setdefault((r['tag'], x['ticker'], x.get('side')), x)

inst = []
for t in T:
    d = json.load(open(R + f'research/live_snipe/dec08_hp/placed_{t}.json'))
    if isinstance(d, list): d = d[0]
    for x in d['legs']:
        inst.append((t, x))

def ctx(x):
    return 'live' if x.get('p_source') == 'live_ingame' else 'pregame'

groups = collections.OrderedDict()
for t, x in inst:
    k = (x['ticker'], x['side'], ctx(x))
    groups.setdefault(k, []).append((t, x))

def first(vals):
    for v in vals:
        if v is not None:
            return v
    return None

rows = []
for (tk, side, cx), items in groups.items():
    ser = tk.split('-')[0]
    sport = 'ncaab' if ser.startswith('KXNCAAMB') else ('nhl' if ser.startswith('KXNHL') else 'nba')
    mk = ser.replace('KXNCAAMB', '').replace('KXNHL', '').replace('KXNBA', '')
    asks, mps, cals, cus = [], [], [], []
    srcs = set()
    for t, x in items:
        f = fill.get((t, x['ticker'], x['side']), {})
        a = first([x.get('side_ask'), f.get('side_ask'), x.get('ask')])
        asks.append(a)
        mp = x.get('model_p') if x.get('model_p') is not None else x.get('p')
        mps.append(mp)
        cals.append(first([x.get('cal_p'), f.get('cal_p')]))
        cus.append(first([x.get('cal_use'), f.get('cal_use')]))
        srcs.add(str(x.get('p_source')))
    x0 = items[0][1]
    leg = x0.get('leg') or ''
    r = res.get(tk, {})
    status, result = r.get('status'), r.get('result')
    if status == 'finalized' and result in ('yes', 'no'):
        y = int(result == side)
    else:
        y = None
    # family
    if cx == 'live':
        if mk in ('SPREAD', 'TOTAL', 'TEAMTOTAL') and side == 'no':
            fam = 'live_ingame margin/total NO'
        else:
            fam = 'live_ingame other'
    elif sport == 'ncaab' and mk == 'TOTAL' and side == 'yes':
        fam = 'NCAAB total over'
    elif sport == 'ncaab' and mk == 'SPREAD' and side == 'no':
        fam = 'NCAAB spread NO (team by X+ NO)'
    elif sport == 'ncaab':
        fam = 'NCAAB other'
    elif sport == 'nhl' and mk == 'PTS':
        fam = 'NHL points'
    elif sport == 'nba' and 'market_fallback' not in srcs:
        fam = 'NBA'
    else:
        fam = 'other'
    tickets = [t for t, _ in items]
    # book lines / anchor for pregame NCAAB totals/spreads
    bt = bs = None; hside = None; pa = None; strike = None
    if sport == 'ncaab':
        c = cb.get(tk)
        bt = first([x.get('book_total') for _, x in items] + [c.get('book_total') if c else None])
        bs = first([x.get('book_home_spread') for _, x in items] + [c.get('book_home_spread') if c else None])
        hside = c.get('side') if c else None
        m = re.search(r'(\d+(?:\.\d+)?)\s*(?:yes|no)', leg)
        if mk in ('TOTAL', 'SPREAD'):
            try:
                strike = float(first([x.get('line') for _, x in items]) or 'nan')
            except Exception:
                strike = None
            if strike is None or strike != strike:
                strike = float(m.group(1)) if m else None
        mp0 = first(mps)
        if cx == 'pregame' and strike is not None:
            if mk == 'TOTAL' and bt is not None:
                pa = MA.anchored_side_p('TOTAL', strike, 'over', side, line_total=bt, model_p=mp0)
            elif mk == 'SPREAD' and bs is not None and hside in ('home', 'away'):
                pa = MA.anchored_side_p('SPREAD', strike, hside, side, line_home_margin=-bs, model_p=mp0)
    # favorite? book spread of the named team
    fav = ''
    if sport == 'ncaab' and mk == 'SPREAD' and bs is not None and hside in ('home', 'away'):
        team_line = bs if hside == 'home' else -bs
        fav = 'fav' if team_line < 0 else ('dog' if team_line > 0 else 'pick')
    rows.append(dict(
        ticker=tk, side=side, context=cx, family=fam, sport=sport, market=mk, strike=strike,
        leg=re.sub(r'\s+', ' ', leg)[:140], tickets=';'.join(tickets), n_tickets=len(tickets),
        p_source=';'.join(sorted(srcs)),
        ask_mean=sum(asks) / len(asks), ask_list=';'.join(f'{a:.2f}' for a in asks),
        model_p=first(mps), p_cal=first(cals), cal_use=first(cus),
        kalshi_status=status, kalshi_result=result, final_value=r.get('expiration_value'), y=y,
        book_total=bt, book_home_spread=bs, spread_team_side=hside, named_team_fav=fav,
        p_mkt_anchor=pa,
    ))

# family refinement: favorite vs dog for spread NO
for r in rows:
    if r['family'] == 'NCAAB spread NO (team by X+ NO)':
        r['family'] = 'NCAAB favorite-by-X NO' if r['named_team_fav'] == 'fav' else ('NCAAB dog/pick-by-X NO' if r['named_team_fav'] in ('dog', 'pick') else 'NCAAB spread NO (fav unknown)')

# anchor-adjusted cal_use and floor
for r in rows:
    pa = r['p_mkt_anchor']
    r['p_cal_anchored'] = None; r['cal_use_anchored'] = None; r['anchor_drops_below_floor'] = ''
    if pa is not None and r['p_cal'] is not None:
        pca = min(r['p_cal'], pa)
        hc = 0.02 if r['market'] in ('SPREAD', 'TOTAL') else 0.0
        cua = min(r['ask_mean'], pca) - hc
        cu0 = min(r['ask_mean'], r['p_cal']) - hc
        r['p_cal_anchored'] = pca; r['cal_use_anchored'] = cua
        before = (cu0 >= 0.80) and (r['ask_mean'] >= 0.825)
        after = (cua >= 0.80) and (r['ask_mean'] >= 0.825)
        r['passes_floor_recorded'] = before
        r['passes_floor_anchored'] = after
        r['anchor_drops_below_floor'] = 'DROPPED' if (before and not after) else ('already below' if not before else 'kept')

for r in rows:
    r['tickets_killed'] = r['n_tickets'] if r['y'] == 0 else (0 if r['y'] == 1 else '')
cols = ['ticker', 'side', 'context', 'family', 'sport', 'market', 'strike', 'leg', 'tickets', 'n_tickets', 'tickets_killed', 'p_source', 'ask_mean', 'ask_list', 'model_p', 'p_cal', 'cal_use',
        'kalshi_status', 'kalshi_result', 'final_value', 'y', 'book_total', 'book_home_spread', 'spread_team_side', 'named_team_fav', 'p_mkt_anchor', 'p_cal_anchored', 'cal_use_anchored', 'passes_floor_recorded', 'passes_floor_anchored', 'anchor_drops_below_floor']
with open(OUT + 'dec08_legs.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for r in rows:
        w.writerow({k: ('' if r.get(k) is None else r.get(k)) for k in cols})
c = collections.Counter((r['family'], r['y'] is not None) for r in rows)
for k, v in sorted(c.items(), key=str): print(k, v)
print('rows', len(rows), 'instances', len(inst))
