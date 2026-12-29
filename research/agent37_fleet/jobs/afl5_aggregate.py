#!/usr/bin/env python3
"""AFL-5 final aggregation: multiple-testing ledger + promotion bar. Research only."""
import json, math, os, csv
from statistics import NormalDist
import numpy as np

ROOT = '/workspace/master-betting/research/agent37_fleet/outputs/afl5_kalshi_bust_prediction'
SH = ROOT + '/shards'
MAXD = '2026-12-26'
N = NormalDist()

def L(s):
    return json.load(open(f'{SH}/{s:03d}/result.json'))

def p_from_t(t):
    if t is None or (isinstance(t, float) and math.isnan(t)):
        return None
    return 2 * (1 - N.cdf(abs(t)))

def num(x):
    if x is None: return None
    try:
        x = float(x)
    except Exception:
        return None
    return None if math.isnan(x) else x

rows = []
PAIR = json.load(open('/tmp/afl5_pair_date.json'))
def add(track, shard, family, hyp, effect, t_game=None, t_date=None, p_game=None, n=None, games=None, dates=None,
        eligible=True, reason='', sport=None, extra=None):
    t_game, t_date = num(t_game), num(t_date)
    p_game = num(p_game) if p_game is not None else p_from_t(t_game)
    p_date = p_from_t(t_date)
    ps = [p for p in (p_game, p_date) if p is not None]
    p_cons = max(ps) if ps else None
    degen = False
    for t in (t_game, t_date):
        if t is not None and abs(t) > 20:
            degen = True
    if effect is not None and num(effect) is None:
        degen = True
    rows.append(dict(track=track, shard=shard, family=family, hypothesis=hyp, sport=sport,
                     effect=num(effect), t_game=t_game, t_date=t_date, p_game=p_game, p_date=p_date,
                     p_conservative=p_cons, n=n, games=games, dates=dates,
                     eligible_family=bool(eligible), ineligible_reason=reason, degenerate=degen,
                     **(extra or {})))

# ---------------- Track 1 ----------------
def t1_group(s, scope, key, label_keys, diagnostic=False):
    r = L(s)
    for b in r.get(key, []) or []:
        lab = '|'.join(str(b.get(k)) for k in label_keys if k in b)
        sport = b.get('sport', scope)
        reason = ''
        elig = True
        if diagnostic:
            elig, reason = False, 'postgame diagnostic (not pregame-known)'
        if key == 'by_timing' and b.get('timing') == 'in_game':
            elig, reason = False, 'in-game placement (diagnostic; not a pregame decision)'
        if sport == 'NCAAB':
            elig, reason = False, (reason + '; ' if reason else '') + 'NCAAB shadow-only'
        if (b.get('games') or 0) < 30 or (b.get('dates') or 0) < 5:
            elig, reason = False, (reason + '; ' if reason else '') + 'below 30 games / 5 dates'
        if b.get('gap_t_game') is None and b.get('gap_t_date') is None:
            elig, reason = False, (reason + '; ' if reason else '') + 'no clustered t'
        add('T1', s, f'T1_{key}', f'{scope}:{key}:{lab} hit-minus-ask calibration gap', b.get('gap_hit_minus_ask'),
            b.get('gap_t_game'), b.get('gap_t_date'), b.get('gap_p_game'), b.get('n'), b.get('games'), b.get('dates'),
            elig, reason, sport, extra={'roi_net': num(b.get('roi_net')), 'bust_rate': num(b.get('bust_rate'))})

scopes = {0: 'NBA', 1: 'NHL', 2: 'NFL', 3: 'NCAAB', 4: 'NCAAF', 5: 'ALL'}
for s, sc in scopes.items():
    r = L(s)
    o = r['overall']
    elig = sc != 'NCAAB' and o['games'] >= 30 and o['dates'] >= 5
    add('T1', s, 'T1_overall', f'{sc}:overall distinct high-prob legs hit-minus-ask gap', o['gap_hit_minus_ask'],
        o.get('gap_t_game'), o.get('gap_t_date'), o.get('gap_p_game'), o['n'], o['games'], o['dates'], elig,
        '' if elig else ('NCAAB shadow-only' if sc == 'NCAAB' else 'below 30 games / 5 dates'), sc,
        extra={'roi_net': num(o.get('roi_net')), 'bust_rate': num(o.get('bust_rate'))})
    for key, lk in (('by_band', ('band',)), ('by_side', ('side',)), ('by_timing', ('timing',)), ('by_month', ('month',)),
                    ('by_sport', ('sport',)), ('by_market', ('sport', 'mtype', 'side')), ('by_prot', ('sport', 'prot', 'side'))):
        t1_group(s, sc, key, lk)
    for b in r.get('pregame_factor_associations', []) or []:
        if 'bust_diff' not in b:
            add('T1', s, 'T1_factor', f'{sc}:factor:{b["factor"]} bust diff flagged-unflagged', None, None, None, None,
                b.get('n'), None, None, False, b.get('note', 'insufficient'), sc)
            continue
        elig = sc != 'NCAAB'
        add('T1', s, 'T1_factor', f'{sc}:factor:{b["factor"]} excess bust vs ask (flagged-unflagged)', b.get('excess_bust_vs_ask_diff'),
            b.get('excess_t_game'), None, None, b.get('n'), None, None, False,
            'factor association lacks game/date counts and date-clustered t in shard output' + ('; NCAAB shadow-only' if sc == 'NCAAB' else ''), sc,
            extra={'bust_diff': num(b.get('bust_diff')), 'n_flag': b.get('n_flag'), 'roi_flag': num(b.get('roi_flag')), 'roi_unflag': num(b.get('roi_unflag'))})
    for k in ('diagnostic_blowout_margin', 'diagnostic_minutes_ratio'):
        for b in r.get(k, []) or []:
            lab = b.get('mb', b.get('mrb'))
            add('T1', s, 'T1_diagnostic', f'{sc}:{k}:{lab} hit-minus-ask gap', b.get('gap_hit_minus_ask'), b.get('gap_t_game'),
                b.get('gap_t_date'), b.get('gap_p_game'), b.get('n'), b.get('games'), b.get('dates'), False,
                'postgame diagnostic (not pregame-known)', sc)
r = L(5)
for k in ('overall_pregame_only', 'overall_in_game_only', 'occurrence_weighted'):
    o = r.get(k)
    if o:
        elig = k == 'overall_pregame_only'
        add('T1', 5, 'T1_overall', f'ALL:{k} hit-minus-ask gap', o['gap_hit_minus_ask'], o.get('gap_t_game'), o.get('gap_t_date'),
            o.get('gap_p_game'), o['n'], o['games'], o['dates'], elig, '' if elig else ('in-game diagnostic' if 'in_game' in k else 'occurrence-weighted duplicates distinct legs'), 'ALL')
r = L(9)
for b in r.get('by_reuse', []) or []:
    elig = b['games'] >= 30 and b['dates'] >= 5
    add('T1', 9, 'T1_reuse', f'ALL:reuse:{b["reuse_bucket"]} hit-minus-ask gap', b['gap_hit_minus_ask'], b.get('gap_t_game'), b.get('gap_t_date'),
        b.get('gap_p_game'), b['n'], b['games'], b['dates'], elig, '' if elig else 'below 30 games / 5 dates', 'ALL')

# ---------------- Track 2 ----------------
for s in range(10, 22):
    r = L(s); sc = r['scope']
    shadow = 'NCAAB' in str(sc)
    for key, fam in (('vetoes', 'T2_model_veto'), ('baseline_veto_lowest_ask', 'T2_baseline_lowest_ask_veto')):
        for v in r.get(key, []) or []:
            g, d = v.get('games_kept'), v.get('dates_kept')
            elig = (not shadow) and (g or 0) >= 30 and (d or 0) >= 5
            reason = '' if elig else ('NCAAB shadow-only' if shadow else 'below 30 games / 5 dates')
            add('T2', s, fam, f'{sc}|{r["model"]}:{key}:veto_frac={v["veto_frac"]} ROI kept minus all', v.get('roi_kept_minus_all'),
                v.get('roi_t_game'), v.get('roi_t_date'), v.get('roi_p_game'), v.get('n_oos'), g, d, elig, reason, sc,
                extra={'roi_all': num(v.get('roi_all')), 'roi_kept': num(v.get('roi_kept')), 'roi_vetoed': num(v.get('roi_vetoed')),
                       'bust_vetoed': num(v.get('bust_vetoed')), 'bust_all': num(v.get('bust_all')), 'n_vetoed': v.get('n_vetoed')})
    for q in r.get('risk_quintiles', []) or []:
        add('T2', s, 'T2_risk_quintile', f'{sc}|{r["model"]}:risk_quintile={q["risk_decile"]} hit-minus-ask gap', q.get('gap_hit_minus_ask'),
            q.get('gap_t_game'), q.get('gap_t_date'), q.get('gap_p_game'), q.get('n'), q.get('games'), q.get('dates'), False,
            'descriptive quintile (veto tests carry the decision)', sc)
for s in range(22, 25):
    r = L(s); sc = r['scope']
    for v in r.get('rules', []) or []:
        if 'roi_kept_minus_all' not in v:
            add('T2', s, 'T2_rule_veto', f'{sc}:rule:{v["rule"]} ROI kept minus all', None, None, None, None, None, None, None, False,
                v.get('note', 'too few flagged'), sc)
            continue
        g, d = v.get('games_kept'), v.get('dates_kept')
        elig = (g or 0) >= 30 and (d or 0) >= 5
        add('T2', s, 'T2_rule_veto', f'{sc}:rule:{v["rule"]} ROI kept minus all', v.get('roi_kept_minus_all'), v.get('roi_t_game'),
            v.get('roi_t_date'), v.get('roi_p_game'), v.get('n'), g, d, elig, '' if elig else 'below 30 games / 5 dates', sc,
            extra={'roi_all': num(v.get('roi_all')), 'roi_kept': num(v.get('roi_kept')), 'roi_flag': num(v.get('roi_flag')),
                   'bust_flag': num(v.get('bust_flag')), 'bust_unflag': num(v.get('bust_unflag')), 'n_flag': v.get('n_flag'),
                   'veto_share': num(v.get('veto_share'))})

# historical transfer (proxy prices) and forward disagreement
for s in range(38, 42):
    r = L(s)
    for v in r.get('vetoes', []) or []:
        add('T2b', s, 'T2b_hist_proxy_veto', f'HIST {r["sport"]}|{r["model"]}:veto_frac={v["veto_frac"]} ROI kept minus all', v.get('roi_kept_minus_all'),
            v.get('roi_t_game'), v.get('roi_t_date'), v.get('roi_p_game'), v.get('n_oos'), v.get('games_kept'), v.get('dates_kept'), False,
            'historical proxy prices (translated_main_fair / book contract), not real Kalshi asks; transfer check only', r['sport'])
r = L(42)
for b in r.get('forward_by_model_minus_ask', []) or []:
    add('T2b', 42, 'T2b_forward_disagreement', f'FWD {b["sport"]}:model_minus_ask bucket {b["disagree_bucket"]} hit-minus-ask gap', b.get('gap_hit_minus_ask'),
        b.get('gap_t_game'), b.get('gap_t_date'), b.get('gap_p_game'), b.get('n'), b.get('games'), b.get('dates'), False,
        'forward transfer check' + ('; NCAAB shadow-only' if b['sport'] == 'NCAAB' else ''), b['sport'])
fv = r.get('forward_model_disagreement_veto') or []
if isinstance(fv, dict): fv = [fv]
for b in fv:
    add('T2b', 42, 'T2b_forward_disagreement_veto', f'FWD {b["sport"]}:{b["rule"]} ROI kept minus all', b.get('roi_kept_minus_all'),
        b.get('roi_t_game'), b.get('roi_t_date'), b.get('roi_p_game'), b.get('n'), b.get('games_kept', b.get('games')), b.get('dates_kept', b.get('dates')), False,
        'forward transfer check' + ('; NCAAB shadow-only' if b['sport'] == 'NCAAB' else ''), b['sport'])

# ---------------- Track 3 ----------------
for s in range(25, 32):
    r = L(s); sc = r['scope']
    diag = 'in-game' in str(sc)
    for key in ('pairwise_basic', 'pairwise_stat_side'):
        for b in r.get(key, []) or []:
            elig = (not diag) and b['games'] >= 30 and b['dates'] >= 5
            reason = '' if elig else ('in-game diagnostic' if diag else 'below 30 games / 5 dates')
            pv = PAIR.get(f'{s}|{key}|{b["relation"]}')
            t_date_pair = pv['t_date'] if pv and pv['pairs'] == b['pairs'] else None
            if t_date_pair is None:
                elig = False
                reason = (reason + '; ' if reason else '') + 'no date-clustered t'
            add('T3', s, 'T3_pairwise_cobust', f'{sc}:{key}:{b["relation"]} co-bust excess vs independence', b.get('cobust_excess'),
                b.get('cobust_excess_t_game'), t_date_pair, b.get('cobust_excess_p_game'), b.get('pairs'), b.get('games'), b.get('dates'),
                elig, reason, 'ALL', extra={'phi': num(b.get('phi')), 'cond_bust_lift': num(b.get('cond_bust_lift'))})
    tl = []
    if 'ticket_level_all' in r: tl.append(('all', r['ticket_level_all']))
    for key in ('ticket_by_legs', 'ticket_by_max_legs_game', 'ticket_by_max_legs_player', 'ticket_by_sports'):
        for k, t in (r.get(key) or {}).items():
            tl.append((f'{key}:{k}', t))
    for lab, t in tl:
        elig = (not diag) and t['dates'] >= 5 and t['tickets'] >= 30
        reason = '' if elig else ('in-game diagnostic' if diag else 'below 30 tickets / 5 dates')
        reason = (reason + '; ' if reason else '') + 'ticket test date-clustered only (no game cluster; tickets span games)'
        add('T3', s, 'T3_ticket_realized_vs_indep', f'{sc}:ticket:{lab} realized win minus independence-implied', t.get('realized_minus_indep'),
            None, t.get('t_date'), None, t.get('tickets'), None, t.get('dates'), False, reason, 'ALL',
            extra={'realized_win_rate': num(t.get('realized_win_rate')), 'indep_market_expected': num(t.get('indep_market_expected'))})
    for c in r.get('cap_simulations', []) or []:
        add('T3', s, 'T3_cap_simulation', f'{sc}:cap:{json.dumps(c["cap"], sort_keys=True)} realized win minus independence-implied', c.get('realized_minus_indep'),
            None, c.get('t_date'), None, c.get('tickets'), None, c.get('dates'), False,
            'cap simulation descriptive; date-clustered only; EV depends on RFQ haircut', 'ALL',
            extra={'realized_win_rate': num(c.get('realized_win_rate')), 'legs_retained_share': num(c.get('legs_retained_share')),
                   'ev_after_rfq_haircut': num(c.get('ev_after_rfq_haircut')), 'ev_at_posted_market_price': num(c.get('ev_at_posted_market_price'))})

# ---------------- Track 4 ----------------
for s in range(32, 38):
    r = L(s); sc = f"{r['scope']}|{r['model']}"
    for lbl in ('dec26_pregame', 'dec01_26_expanding'):
        d = r.get(lbl) or {}
        for k in ('veto_5', 'veto_10', 'veto_15', 'veto_20'):
            v = d.get(k)
            if not v: continue
            eff = None if v.get('roi_kept') is None or v.get('roi_all') is None else v['roi_kept'] - v['roi_all']
            add('T4', s, 'T4_stress_veto', f'{sc}:{lbl}:{k} ROI kept minus all', eff, None, None, None, d.get('n'), None,
                1 if lbl == 'dec26_pregame' else None, False,
                'stress test descriptive (no clustered t); ' + ('single date Dec 26' if lbl == 'dec26_pregame' else 'expanding OOS Dec 8-26'), r['scope'],
                extra={'share_of_busts_caught': num(v.get('share_of_busts_caught')), 'veto_precision': num(v.get('veto_precision'))})
    for lbl in ('ticket_stress_dec26', 'ticket_stress_dec01_26'):
        t = r.get(lbl)
        if not t: continue
        for k, v in t.items():
            if k.startswith('model_veto'):
                add('T4', s, 'T4_ticket_model_veto', f'{sc}:{lbl}:{k} ticket win after minus before', (v.get('win_after') or 0) - (v.get('win_before') or 0),
                    None, None, None, v.get('tickets'), None, None, False, 'ticket stress descriptive (no clustered t)', r['scope'],
                    extra={'tickets_saved': v.get('tickets_saved'), 'legs_retained': num(v.get('legs_retained'))})

for i, x in enumerate(rows):
    x['ledger_id'] = i + 1

# ---------------- corrections ----------------
seen = {}
def canon(x):
    h = x['hypothesis']
    if x['track'] == 'T1':
        # sport-scope shards and the ALL shard repeat identical sport-specific slices
        parts = h.split(':')
        if len(parts) > 2 and parts[1] in ('by_market', 'by_prot'):
            h = ':'.join(parts[1:])
        elif parts[1] == 'by_sport':
            h = parts[2] + ':overall distinct high-prob legs hit-minus-ask gap'
        elif parts[0] != 'ALL' and parts[1] in ('overall', 'by_band', 'by_side', 'by_timing', 'by_month') if len(parts) > 1 else False:
            h = parts[0] + ':' + ':'.join(parts[1:])
        if h.startswith('ALL:'):
            rest = h[4:]
            # ALL-shard sport slices duplicate the sport shard
            for pre in ('by_sport:', 'by_market:', 'by_prot:'):
                if rest.startswith(pre):
                    h = rest
    if x['family'] == 'T2_baseline_lowest_ask_veto':
        # baseline does not depend on the model; repeated once per model shard
        sc = h.split('|')[0]
        frac = h.split('veto_frac=')[1]
        h = f'{sc}:baseline_lowest_ask:veto_frac={frac}'
    if x['family'] == 'T3_pairwise_cobust':
        h = h.replace(':pairwise_stat_side:cross_sport', ':pairwise_basic:cross_sport').replace(':pairwise_stat_side:same_sport_same_slate_diff_game', ':pairwise_basic:same_sport_same_slate_diff_game').replace(':pairwise_stat_side:same_sport_diff_slate', ':pairwise_basic:same_sport_diff_slate')
    return h
cands = [x for x in rows if x['eligible_family'] and x['p_conservative'] is not None and not x['degenerate']]
fam = []
for x in cands:
    k = canon(x)
    if k in seen:
        x['duplicate_of'] = seen[k]
        x['eligible_family'] = False
        x['ineligible_reason'] = f'duplicate of ledger row {seen[k]} (same hypothesis repeated across shards)'
        continue
    seen[k] = x['ledger_id']
    fam.append(x)
for x in rows:
    x.setdefault('duplicate_of', None)
m = len(fam)
ps = np.array([x['p_conservative'] for x in fam])
order = np.argsort(ps)
q = np.empty(m)
prev = 1.0
for rank_idx in range(m - 1, -1, -1):
    i = order[rank_idx]
    val = ps[i] * m / (rank_idx + 1)
    prev = min(prev, val)
    q[i] = prev
for x, qq in zip(fam, q):
    x['bh_q'] = float(qq)
    x['bonferroni_p'] = float(min(1.0, x['p_conservative'] * m))
for x in rows:
    x.setdefault('bh_q', None); x.setdefault('bonferroni_p', None)
    tg, td = x['t_game'], x['t_date']
    both = tg is not None and td is not None
    same_sign = both and (tg * td > 0)
    tmin = min(abs(tg), abs(td)) if both else None
    x['t_min_abs'] = tmin
    size_ok = (x['games'] or 0) >= 30 and (x['dates'] or 0) >= 5
    x['clears_t3_both_clusters'] = bool(both and same_sign and tmin >= 3.0)
    x['promoted'] = bool(x['eligible_family'] and not x['degenerate'] and size_ok and x['clears_t3_both_clusters']
                         and x['bh_q'] is not None and x['bh_q'] <= 0.05 and x['bonferroni_p'] <= 0.05
                         and (x['effect'] or 0) > 0 or False)
    # promotion requires a favorable direction only for veto families (ROI kept minus all > 0).
    if x['family'] in ('T2_model_veto', 'T2_rule_veto', 'T2_baseline_lowest_ask_veto') and not (x['effect'] or 0) > 0:
        x['promoted'] = False
    fails = []
    if not x['eligible_family']: fails.append(x['ineligible_reason'] or 'not in eligible family')
    if x['degenerate']: fails.append('degenerate')
    if not size_ok: fails.append('size < 30 games or < 5 dates')
    if not both: fails.append('missing game or date clustered t')
    elif not x['clears_t3_both_clusters']: fails.append('clustered |t| < 3 on game or date')
    if x['bh_q'] is None or x['bh_q'] > 0.05: fails.append('BH q > 0.05 or not tested')
    if x['bonferroni_p'] is None or x['bonferroni_p'] > 0.05: fails.append('Bonferroni p > 0.05 or not tested')
    x['fail_reasons'] = '; '.join(dict.fromkeys(fails))


cols = ['ledger_id', 'track', 'shard', 'family', 'hypothesis', 'sport', 'effect', 't_game', 't_date', 't_min_abs', 'p_game', 'p_date',
        'p_conservative', 'bh_q', 'bonferroni_p', 'n', 'games', 'dates', 'eligible_family', 'degenerate', 'clears_t3_both_clusters',
        'promoted', 'ineligible_reason', 'duplicate_of', 'fail_reasons', 'roi_net', 'bust_rate', 'roi_all', 'roi_kept', 'roi_vetoed', 'roi_flag',
        'bust_flag', 'bust_unflag', 'bust_vetoed', 'bust_all', 'n_vetoed', 'n_flag', 'veto_share', 'bust_diff', 'phi', 'cond_bust_lift',
        'realized_win_rate', 'indep_market_expected', 'legs_retained_share', 'ev_after_rfq_haircut', 'ev_at_posted_market_price',
        'share_of_busts_caught', 'veto_precision', 'tickets_saved', 'legs_retained']
with open(ROOT + '/multiple_testing_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
    w.writeheader()
    for x in rows: w.writerow(x)
with open(ROOT + '/multiple_testing_ledger.jsonl', 'w') as f:
    for x in rows: f.write(json.dumps(x, default=str) + '\n')

promoted = [x for x in rows if x['promoted']]
t3_any = [x for x in rows if x['clears_t3_both_clusters']]
stat = dict(ledger_rows=len(rows), eligible_family=m,
            promoted=len(promoted),
            clear_t3_both_clusters_total=len(t3_any),
            clear_t3_eligible=sum(1 for x in fam if x['clears_t3_both_clusters']),
            bh_pass_eligible=sum(1 for x in fam if x['bh_q'] <= 0.05),
            bonf_pass_eligible=sum(1 for x in fam if x['bonferroni_p'] <= 0.05))
json.dump(dict(stats=stat, promoted=promoted,
               t3_clear_rows=[{k: x[k] for k in ('ledger_id','track','family','hypothesis','effect','t_game','t_date','bh_q','bonferroni_p','games','dates','eligible_family','promoted','fail_reasons')} for x in t3_any]),
          open('/tmp/afl5_agg_stats.json', 'w'), indent=1, default=str)
print(json.dumps(stat))
for x in t3_any:
    print(x['ledger_id'], x['track'], x['family'], x['hypothesis'][:110], 'eff', None if x['effect'] is None else round(x['effect'], 4),
          'tg', round(x['t_game'], 2), 'td', round(x['t_date'], 2), 'q', None if x['bh_q'] is None else round(x['bh_q'], 4),
          'bonf', None if x['bonferroni_p'] is None else round(x['bonferroni_p'], 4), 'g', x['games'], 'd', x['dates'], 'elig', x['eligible_family'], 'PROM', x['promoted'])
