#!/usr/bin/env python3
"""Build the Polymarket SPORTS parlay/combo trader report from the harvested corpus + the capped probe output.
Offline: no network. Reads corpus/ and parlay/probe_raw.json (written by find_parlay_traders.py)."""
import json, gzip, collections, statistics, re, time, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CORP = os.path.join(ROOT, 'corpus')

def is_combo(t):
    return ' AND ' in (t.get('title') or '')

def usd(t):
    return t.get('usdc_size') if t.get('usdc_size') is not None else (t.get('price') or 0) * (t.get('size') or 0)

def bucket(p):
    return '<15c' if p < .15 else '15-35c' if p < .35 else '35-65c' if p < .65 else '65-85c' if p < .85 else '>85c'

LEG_TYPES = [
    ('moneyline_will_win', lambda l: re.match(r'^Will .+ win', l) is not None),
    ('draw', lambda l: 'draw' in l.lower()),
    ('spread', lambda l: l.startswith('Spread')),
    ('btts', lambda l: 'Both Teams to Score' in l),
    ('total_ou', lambda l: 'O/U' in l),
    ('game_moneyline', lambda l: ' vs' in l and ':' not in l),
]
def leg_type(l):
    for k, f in LEG_TYPES:
        if f(l): return k
    return 'other'

def profile(trades):
    ct = [t for t in trades if t.get('is_combo') or is_combo(t)]
    if not ct:
        return {'sampled_trades': len(trades), 'combo_trades': 0}
    tot = sum(usd(t) or 0 for t in ct)
    out_usd = collections.Counter(); side = collections.Counter()
    legs = collections.Counter(); bk = collections.defaultdict(float); lt = collections.Counter()
    for t in ct:
        oc = 'Yes' if t.get('outcome_index') == 0 else 'No'
        out_usd[oc] += usd(t) or 0; side[f"{t.get('side')}/{oc}"] += 1
        parts = [p.strip() for p in (t.get('title') or '').split(' AND ')]
        legs[str(len(parts)) if len(parts) < 6 else '6+'] += 1
        bk[bucket(t.get('price') or 0)] += usd(t) or 0
        for p in parts: lt[leg_type(p)] += 1
    ts = [t['timestamp'] for t in ct if t.get('timestamp')]
    per = collections.Counter(t.get('condition_id') for t in ct)
    return {
        'sampled_trades': len(trades), 'combo_trades': len(ct),
        'combo_trade_share': round(len(ct) / max(1, len(trades)), 4),
        'combo_usd_sampled': round(tot, 2), 'distinct_combos': len(per),
        'side_outcome_counts': dict(side),
        'no_share_usd': round(out_usd.get('No', 0) / tot, 4) if tot else None,
        'legs_counts': dict(sorted(legs.items())),
        'median_legs': statistics.median([(t.get('title') or '').count(' AND ') + 1 for t in ct]),
        'price_bucket_usd_share': {k: round(v / tot, 4) for k, v in sorted(bk.items())} if tot else {},
        'median_price': round(statistics.median([t.get('price') or 0 for t in ct]), 4),
        'median_fill_usd': round(statistics.median([usd(t) or 0 for t in ct]), 2),
        'leg_types': dict(lt.most_common()),
        'first_combo_trade_utc': time.strftime('%Y-%m-%d', time.gmtime(min(ts))) if ts else None,
        'last_combo_trade_utc': time.strftime('%Y-%m-%d', time.gmtime(max(ts))) if ts else None,
        'sample_titles': [(t.get('title') or '')[:240] + ' | ' + ('Yes' if t.get('outcome_index') == 0 else 'No') + ' ' + str(t.get('side')) + ' @' + str(round(t.get('price') or 0, 3)) for t in ct[:4]],
    }

probe = json.load(open(os.path.join(HERE, 'probe_raw.json')))
metrics = {m['wallet']: m for m in json.load(open(os.path.join(CORP, 'trader_metrics.json')))}
lb = json.load(gzip.open(os.path.join(CORP, 'leaderboards_raw.json.gz')))
lbvol = {}
for k, v in lb.items():
    for r in v:
        lbvol.setdefault(r['user_id'], {})[k] = r['volume']

corpus = {}
legacy = []
for line in gzip.open(os.path.join(CORP, 'traders_raw.jsonl.gz'), 'rt'):
    d = json.loads(line); l = d['leaderboard']; w = l['wallet']
    atp = (d.get('user_stats') or {}).get('all_time_pnl') or {}
    cc = [p for p in (d.get('closed') or []) if re.search(r'parlay', (p.get('title') or ''), re.I)]
    if cc:
        legacy.append({'name': l.get('name'), 'wallet': w, 'closed_parlay_market_positions': len(cc),
                       'pnl': round(sum(p.get('total_pnl') or 0 for p in cc), 2),
                       'titles': sorted(set(p.get('title') for p in cc))[:3]})
    corpus[w] = {'name': l.get('name'), 'lb_pnl': l.get('best_pnl'), 'boards': l.get('boards'),
                 'rc': atp.get('realized_combo_pnl') or 0.0, 'rm': atp.get('realized_market_pnl') or 0.0,
                 'vol': atp.get('volume_usdc') or 0.0, 'trade_count': atp.get('trade_count'),
                 'closed': len(d.get('closed') or []), 'profile': profile(d.get('trades') or []),
                 'nonsport': metrics.get(w, {}).get('nonsport_position_share')}

rows = {}
for w, c in corpus.items():
    if c['rc'] or c['profile'].get('combo_trades'):
        rows[w] = dict(c, wallet=w, source='corpus_analyzed_250', profile_source='corpus trades sample (latest <=3000)')
# probe results
for c in probe['candidates']:
    w = c['wallet']
    if c['source'] == 'zero_lb_volume_probe' and ((c.get('realized_combo_pnl') or 0) or (c.get('profile') or {}).get('combo_trades')):
        rows[w] = {'wallet': w, 'name': c['name'], 'lb_pnl': c.get('sports_lb_pnl_best'), 'boards': c.get('boards'),
                   'rc': c.get('realized_combo_pnl') or 0.0, 'rm': c.get('realized_market_pnl') or 0.0, 'vol': c.get('volume_usdc') or 0.0,
                   'closed': None, 'profile': None, 'nonsport': None, 'source': 'zero_lb_volume_probe (not in analyzed 250)'}
for w, c in corpus.items():
    pass
# activity profiles from probe (fresh, includes is_combo flag) override for wallets probed
act = {c['wallet']: c for c in probe['candidates'] if c.get('activity_status') == 200 and c.get('profile')}

def classify(r):
    rc, rm = r['rc'], r['rm']
    if rc <= 0:
        return 'combo_loser_or_negligible'
    share = rc / (rc + rm) if (rc + rm) > 0 else None
    if share is not None and share >= 0.9:
        return 'combo_specialist'
    if share is not None and share >= 0.2:
        return 'combo_significant_mixed'
    return 'combo_side_income'

out_rows = []
for w, r in rows.items():
    prof = r.get('profile'); psrc = r.get('profile_source', 'n/a')
    if w in act and (act[w].get('profile') or {}).get('combo_trades'):
        # prefer corpus profile when it has more combo trades (longer history)
        ap = act[w]['profile']
        if not prof or (prof.get('combo_trades') or 0) < (ap.get('combo_trades') or 0):
            prof = {k: ap.get(k) for k in ap}
            psrc = 'v2 /activity latest 500 (probe)'
    lb_zero_vol = all((v or 0) == 0 for v in lbvol.get(w, {1: 1}).values())
    vol = r['vol']
    out_rows.append({
        'name': r['name'], 'wallet': w, 'source': r['source'],
        'sports_leaderboard_pnl': round(r['lb_pnl'] or 0, 2),
        'realized_combo_pnl': round(r['rc'], 2), 'realized_market_pnl': round(r['rm'], 2),
        'combo_share_of_positive_realized': round(r['rc'] / (r['rc'] + r['rm']), 4) if (r['rc'] + r['rm']) > 0 and r['rc'] > 0 else None,
        'volume_usdc': round(vol, 2),
        'roi_on_volume': round(((r['lb_pnl'] or 0) / vol), 4) if vol else None,
        'leaderboard_volume_is_zero': lb_zero_vol,
        'closed_single_market_positions_returned': r['closed'],
        'nonsport_position_share': r['nonsport'],
        'class': classify(r),
        'profile_source': psrc, 'combo_profile': prof,
    })
out_rows.sort(key=lambda x: -x['realized_combo_pnl'])

result = {
    'generated_at_pt': time.strftime('%Y-%m-%d %H:%M PT'),
    'scope': 'Polymarket SPORTS leaderboards only (category=SPORTS), strictly sports combos',
    'api_requests_this_study': probe['requests_used'] + 10,
    'api_exposure': probe['api_exposure'],
    'zero_volume_probe': probe['zero_volume_probe'],
    'traders': out_rows,
    'legacy_single_market_parlay_titles': legacy,
    'notes': [
        'Combo detection uses title containing " AND " (corpus) or is_combo=true (v2 activity). condition_id ending in zeros is NOT a combo marker: 170,342 non-combo trades share that suffix.',
        'realized_combo_pnl comes from v2 /user-stats all_time_pnl and is account-wide, not sport-filtered.',
        'Profiles are samples of recent fills, not full histories; outcome (Yes/No) is the combo side bought.',
    ],
}
json.dump(result, open(os.path.join(ROOT, 'parlay_traders.json'), 'w'), indent=1, ensure_ascii=False, default=str)
for x in out_rows[:40]:
    p = x['combo_profile'] or {}
    print(f"{str(x['name'])[:22]:22} {x['class'][:14]:14} lb={x['sports_leaderboard_pnl']:>10,.0f} combo={x['realized_combo_pnl']:>10,.0f} mkt={x['realized_market_pnl']:>11,.0f} vol={x['volume_usdc']:>12,.0f} roi={x['roi_on_volume']} zlv={x['leaderboard_volume_is_zero']} ct={p.get('combo_trades')} no={p.get('no_share_usd')} legs={p.get('median_legs')} px={p.get('median_price')} {p.get('first_combo_trade_utc')}..{p.get('last_combo_trade_utc')} ns={x['nonsport_position_share']} src={x['profile_source'][:12]}")
print('legacy', [(l['name'], l['closed_parlay_market_positions'], l['pnl']) for l in legacy])
