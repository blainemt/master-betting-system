#!/usr/bin/env python3
"""Red-team checks for GB200-013 refill pass 1 (discovery + PBP + stored holdout summary).
Does NOT re-read holdout states."""
import json, os, re, csv, collections, statistics
from live_features import load_states, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
BASE = '/workspace/master-betting/research'
LIVE = f'{BASE}/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
PRIOR_FROZEN = f'{BASE}/freebuff_runs/gb200_013_nhl_live_state_work/frozen_rules.json'

raw_rows, ded, finals, bad = load_states([LIVE], max_date='2026-12-27', dedup=True)
_, raw_nodedup, _, _ = load_states([LIVE], max_date='2026-12-27', dedup=False)
print('ded', len(ded), 'raw', len(raw_nodedup), 'events', len(set(r['event_id'] for r in ded)))

# ---------- prior 10 frozen rules (state-only) ----------
prior_rules = []
for r in json.load(open(PRIOR_FROZEN))['rules']:
    m = re.match(r'^(P\d|OT)\|margin(>=|==)(\d+)\|t\[(\d+),(\d+)\]$', r['variant_name'])
    assert m, r['variant_name']
    p = int(m.group(1)[1:])
    spec = {'id': r['id'], 'label': r['label'], 'variant_name': r['variant_name'],
            'name': r['variant_name'], 'pmin': p, 'pmax': p, 'mop': m.group(2),
            'mval': int(m.group(3)), 'tlo': float(m.group(4)), 'thi': float(m.group(5))}
    prior_rules.append(spec)

# new frozen rules
new_frozen = json.load(open(f'{OUT}/frozen_rules_refill.json'))
new_rules = [{'id': r['id'], 'label': r['label'], 'variant_name': r['variant_name'],
              'name': r['variant_name'], 'spec': r['spec']} for r in new_frozen['rules']]

def eval_on(rows, spec):
    sel = [r for r in rows if r['y'] is not None and match_rule(spec, r)]
    n = len(sel)
    if n == 0:
        return {'n': 0, 'games': 0, 'hit': None, 'games_any_loss': 0, 'raw_hit': None}
    k = sum(r['y'] for r in sel)
    by = collections.defaultdict(list)
    for r in sel:
        by[r['event_id']].append(r['y'])
    games_any_loss = sum(1 for v in by.values() if sum(v) < len(v))
    return {'n': n, 'games': len(by), 'hit': round(k / n, 4),
            'games_any_loss': games_any_loss}

def eval_raw(spec):
    return eval_on(raw_nodedup, spec)

# coverage-restricted subset
bygame = collections.defaultdict(list)
for r in ded:
    bygame[r['event_id']].append(r)
good_events = {e for e, rs in bygame.items()
               if len(rs) >= 30 and (max(x['elapsed'] for x in rs) - min(x['elapsed'] for x in rs)) >= 600}
ded_good = [r for r in ded if r['event_id'] in good_events]
print('coverage-restricted games', len(good_events), 'of', len(bygame), 'rows', len(ded_good))

# ---------- LOO date helper ----------
def loo_dates(rows, spec):
    dates = sorted(set(r['et_date'] for r in rows))
    hits = {}
    for d in dates:
        sub = [r for r in rows if r['et_date'] != d and r['y'] is not None and match_rule(spec, r)]
        if sub:
            hits[d] = round(sum(r['y'] for r in sub) / len(sub), 4)
    sel_dates = collections.Counter(r['et_date'] for r in rows if r['y'] is not None and match_rule(spec, r))
    total = sum(sel_dates.values()) or 1
    return {
        'loo_min': min(hits.values()) if hits else None,
        'loo_max': max(hits.values()) if hits else None,
        'n_loo_lt97': sum(1 for v in hits.values() if v < 0.97),
        'max_date_share': round(max(sel_dates.values()) / total, 3) if sel_dates else None,
        'n_dates': len(sel_dates),
    }

prior_rows = []
for spec in prior_rules:
    ded_s = eval_on(ded, spec)
    raw_s = eval_raw(spec)
    cov_s = eval_on(ded_good, spec)
    loo = loo_dates(ded, spec)
    prior_rows.append({**{k: spec[k] for k in ['id', 'label', 'variant_name']},
                       'dedup': ded_s, 'raw_nodedup': raw_s, 'coverage_ge30_ge600': cov_s, 'loo': loo})

new_rows = []
for rule in new_rules:
    spec = rule['spec']
    ded_s = eval_on(ded, spec)
    raw_s = eval_raw(spec)
    cov_s = eval_on(ded_good, spec)
    loo = loo_dates(ded, spec)
    sel = [r for r in ded if r['y'] is not None and match_rule(spec, r)]
    zero_age = sum(1 for r in sel if r.get('lead_age') == 0.0)
    new_rows.append({**{k: rule[k] for k in ['id', 'label', 'variant_name']},
                     'dedup': ded_s, 'raw_nodedup': raw_s,
                     'coverage_ge30_ge600': cov_s, 'loo': loo,
                     'lead_age_zero_frac': round(zero_age / len(sel), 3) if sel else None})

# ---------- live price proxy table for frozen new rules (discovery Dec 9-13 only) ----------
import glob
JOINED = sorted(glob.glob(f'{BASE}/live_game/capture/joined_ladder/2026-12-*.jsonl'))
BATCHES = sorted(glob.glob(f'{BASE}/live_game/capture/joined_ladder/batches_2026-12-*.jsonl'))
rungs_by_batch = {}
for bf in BATCHES:
    with open(bf) as f:
        for line in f:
            try:
                b = json.loads(line)
            except Exception:
                continue
            if b.get('league') == 'nhl':
                rungs_by_batch[b.get('batch_id')] = b.get('rungs') or []
price_lookup = {}
for jf in JOINED:
    with open(jf) as f:
        for line in f:
            try:
                j = json.loads(line)
            except Exception:
                continue
            if j.get('league') != 'nhl':
                continue
            sp = (j.get('markets') or {}).get('SPREAD')
            if not sp:
                continue
            rs = rungs_by_batch.get(sp.get('batch_id'))
            if not rs:
                continue
            by_team = collections.defaultdict(dict)
            for rg in rs:
                tk = rg.get('ticker') or ''
                suffix = tk.split('-')[-1] if '-' in tk else ''
                if len(suffix) >= 2 and suffix[-1].isdigit():
                    by_team[suffix[:-1]][rg.get('line')] = rg
            price_lookup[j.get('snap_id')] = {'age_s': sp.get('age_s'), 'by_team': by_team}

def match_price(r):
    sid = f"{r['event_id']}|{r['fetched_at']}"
    p = price_lookup.get(sid)
    if not p:
        return None
    team = r['home_abbr'] if r['lead_side'] == 'home' else r['away_abbr']
    rs = p['by_team'].get(team)
    if not rs:
        return None
    rg = rs.get(-1.5)
    if rg is None:
        lines = sorted(rs.keys())
        if not lines:
            return None
        rg = rs[min(lines, key=lambda x: abs(x + 1.5))]
    return {'ask': rg.get('yes_ask'), 'line': rg.get('line'), 'age_s': p['age_s']}

for r in ded:
    r['price'] = match_price(r)

price_rows = []
for rule in new_rules:
    spec = rule['spec']
    sel = [r for r in ded if r['y'] is not None and match_rule(spec, r)
           and r.get('price') and r['price'].get('ask') is not None
           and (r['price'].get('age_s') or 9999) <= 600]
    if not sel:
        price_rows.append({
            'rule_id': rule['id'], 'variant_name': rule['variant_name'],
            'price_rows_age<=600': 0, 'mean_spread_minus1_5_ask': None,
            'observed_win_by2': None, 'edge_win_by2_minus_ask': None,
            'observed_outright_hit': None,
            'proxy_note': 'leading team -1.5 spread yes-ask (Dec 9-13 ladders); NOT live moneyline'})
        continue
    asks = [r['price']['ask'] for r in sel]
    w2 = [r['y_by2'] for r in sel]
    outright = [r['y'] for r in sel]
    mean_ask = round(statistics.mean(asks), 4)
    hit_by2 = round(sum(w2) / len(w2), 4)
    price_rows.append({
        'rule_id': rule['id'], 'variant_name': rule['variant_name'],
        'price_rows_age<=600': len(sel),
        'mean_spread_minus1_5_ask': mean_ask,
        'observed_win_by2': hit_by2,
        'edge_win_by2_minus_ask': round(hit_by2 - mean_ask, 4),
        'observed_outright_hit': round(sum(outright) / len(outright), 4),
        'proxy_note': 'leading team -1.5 spread yes-ask (Dec 9-13 ladders); NOT live moneyline',
    })
with open(f'{OUT}/live_price_comparison_refill.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(price_rows[0].keys()))
    w.writeheader()
    for r in price_rows:
        w.writerow(r)

# ---------- holdout summary (from stored json; no re-read) ----------
hold = json.load(open(f'{OUT}/holdout_eval_refill.json'))
hold_summary = []
for res in hold['results']:
    h = res['holdout']
    loss_events = list((h.get('loss_events') or {}).values())
    hold_summary.append({
        'id': res['id'], 'verdict': res['verdict'],
        'holdout_n': h['n'], 'holdout_games': h['games'], 'holdout_hit': h['hit'],
        'losses': h.get('losses'),
        'loss_events': [{'date': e['et_date'], 'home': e['home'], 'away': e['away'],
                         'lost_snaps': e['snapshots_lost'], 'example': e['example_state']}
                        for e in loss_events],
        'all_losses_one_game': bool(h.get('losses') and len(loss_events) <= 1),
    })

out = {
    'prior_rules_redteam': prior_rows,
    'new_frozen_rules_redteam': new_rows,
    'live_price_comparison': price_rows,
    'holdout_summary': hold_summary,
    'coverage': {'games_total': len(bygame), 'games_ge30_states_ge600s': len(good_events),
                 'rows_restricted': len(ded_good),
                 'games_single_snapshot': sum(1 for e, rs in bygame.items() if len(rs) < 5)},
}
with open(f'{OUT}/redteam_checks.json', 'w') as f:
    json.dump(out, f, indent=2)

print('\nPRIOR RULES red-team:')
for r in prior_rows:
    print(f"{r['id']:20s} dedup {r['dedup']['hit']} n={r['dedup']['n']} g={r['dedup']['games']} "
          f"raw {r['raw_nodedup']['hit']} cov {r['coverage_ge30_ge600']['hit']}/{r['coverage_ge30_ge600']['games']}g "
          f"loo {r['loo']['loo_min']}..{r['loo']['loo_max']} lt97={r['loo']['n_loo_lt97']} maxdate={r['loo']['max_date_share']}")
print('\nNEW FROZEN RULES red-team:')
for r in new_rows:
    print(f"{r['id']:28s} dedup {r['dedup']['hit']} g={r['dedup']['games']} raw {r['raw_nodedup']['hit']} "
          f"cov {r['coverage_ge30_ge600']['hit']}/{r['coverage_ge30_ge600']['games']}g "
          f"maxdate={r['loo']['max_date_share']} age0={r['lead_age_zero_frac']}")
print('\nLIVE PRICE PROXY (Dec 9-13, -1.5 spread ask):')
for r in price_rows:
    print(f"{r['rule_id']:28s} n={r['price_rows_age<=600']:3d} ask={r['mean_spread_minus1_5_ask']} "
          f"by2={r['observed_win_by2']} edge={r['edge_win_by2_minus_ask']} outright={r['observed_outright_hit']}")
print('\nHOLDOUT loss-game summary:')
for h in hold_summary:
    print(f"{h['id']:28s} {h['verdict']:16s} n={h['holdout_n']:3d} g={h['holdout_games']:2d} hit={h['holdout_hit']} "
          f"losses={h['losses']} one_game_loss={h['all_losses_one_game']} "
          f"{[(e['away'],'@',e['home']) for e in h['loss_events']]}")
