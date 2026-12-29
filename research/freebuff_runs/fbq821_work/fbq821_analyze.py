#!/usr/bin/env python3
"""FBQ-821: Kalshi combo multiplier mechanics and near-guaranteed leg efficiency.

Read-only analysis of:
  A) research/discovery/gb145_rfq_experiments/rfq_round1_results.json + round2 (40 live RFQs)
  B) /workspace/gb144_prot_eve/*_quotes.json (29 earlier evening RFQ quote files)
  C) data/real_kalshi_combos.jsonl (archived fill receipts, read-only)
Writes compact JSON summary only (no raw prediction dumps).
"""
import json, glob, os, math, statistics as st, collections
from datetime import datetime

ROOT = '/workspace/master-betting'
GB145 = ROOT + '/research/discovery/gb145_rfq_experiments'
GB144 = '/workspace/gb144_prot_eve'
OUT = ROOT + '/research/freebuff_runs/fbq821_work/fbq821_summary.json'

def med(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))]
    return round(st.median(xs), 4) if xs else None

def mean(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))]
    return round(sum(xs) / len(xs), 4) if xs else None

def quote_yes_px(q):
    try:
        nb = float(q.get('no_bid_dollars') or 0)
    except Exception:
        return None
    if nb <= 0:
        return None
    return round(1.0 - nb, 8)

def per_maker_best(quotes):
    """Maker -> lowest buyer YES price (best quote for buyer) and raw no_bid."""
    out = {}
    for q in quotes or []:
        yp = quote_yes_px(q)
        if yp is None or yp <= 0:
            continue
        cid = str(q.get('creator_id') or '')[:8]
        if not cid:
            continue
        if cid not in out or yp < out[cid]['yes_px']:
            out[cid] = {'yes_px': yp, 'no_bid': round(1.0 - yp, 6)}
    return out

def ts_parse(s):
    return datetime.fromisoformat(s)

# ---------------------------------------------------------------- Part A
def part_a():
    recs = []
    for fn, rnd in (('rfq_round1_results.json', 'R1'), ('rfq_round2_results.json', 'R2')):
        for r in json.load(open(os.path.join(GB145, fn))):
            r['_round'] = rnd
            recs.append(r)
    for r in recs:
        r['_ts'] = ts_parse(r['ts_pt'])
        r['_makers'] = per_maker_best(r.get('quotes'))
        if r['_makers']:
            best_mk = min(r['_makers'], key=lambda k: r['_makers'][k]['yes_px'])
            r['_best_px'] = r['_makers'][best_mk]['yes_px']
            r['_best_maker'] = best_mk
        else:
            r['_best_px'] = None
            r['_best_maker'] = None

    base_names = {
        'R1': ['BASE', 'BASE_repeat'],
        'R2': ['BASE_r1', 'BASE_r2', 'BASE_r3', 'BASE_r4'],
    }
    base_recs = [r for r in recs if r['name'] in base_names[r['_round']]]
    variants = [r for r in recs if r['name'] not in base_names[r['_round']]]

    def interp_best(rnd, t):
        bases = sorted([b for b in base_recs if b['_round'] == rnd and b['_best_px']], key=lambda x: x['_ts'])
        if not bases:
            return None
        if t <= bases[0]['_ts']:
            return bases[0]['_best_px']
        if t >= bases[-1]['_ts']:
            return bases[-1]['_best_px']
        for a, b in zip(bases, bases[1:]):
            if a['_ts'] <= t <= b['_ts']:
                span = (b['_ts'] - a['_ts']).total_seconds()
                if span <= 0:
                    return a['_best_px']
                w = (t - a['_ts']).total_seconds() / span
                return a['_best_px'] + w * (b['_best_px'] - a['_best_px'])
        return bases[-1]['_best_px']

    def maker_base_interp(rnd, maker, t):
        bases = sorted([b for b in base_recs if b['_round'] == rnd and maker in b['_makers']],
                       key=lambda x: x['_ts'])
        if not bases:
            return None
        if t <= bases[0]['_ts']:
            return bases[0]['_makers'][maker]['yes_px']
        if t >= bases[-1]['_ts']:
            return bases[-1]['_makers'][maker]['yes_px']
        for a, b in zip(bases, bases[1:]):
            if a['_ts'] <= t <= b['_ts']:
                pa = a['_makers'][maker]['yes_px']
                pb = b['_makers'][maker]['yes_px']
                span = (b['_ts'] - a['_ts']).total_seconds()
                if span <= 0:
                    return pa
                w = (t - a['_ts']).total_seconds() / span
                return pa + w * (pb - pa)
        return bases[-1]['_makers'][maker]['yes_px']

    base_tickers = set()
    for b in base_recs:
        for l in b['legs']:
            base_tickers.add(l['ticker'])

    def classify_leg(l):
        tk = l['ticker']
        ev = l.get('event_ticker') or ''
        # date+game token is second ticker token (e.g. 26DEC26DETCHI)
        parts = tk.split('-')
        game = parts[1] if len(parts) > 1 else ev.split('-')[-1]
        series = parts[0]
        if series.startswith('KXNBA'):
            sport = 'nba'
        elif series.startswith('KXNHL'):
            sport = 'nhl'
        elif series.startswith('KXNFL'):
            sport = 'nfl'
        elif series.startswith('KXNCAAF'):
            sport = 'ncaaf'
        elif series.startswith(('KXEPL', 'KXLIGUE', 'KXSERIE', 'KXEFL')):
            sport = 'soccer'
        else:
            sport = 'other'
        side = str(l.get('side') or '').lower()
        base_games = {'26DEC26DETCHI', '26DEC26MEMLAC', '26DEC26PHXDAL', '26DEC26WASMIN'}
        if game in base_games:
            if side == 'yes' and 'PROT' in series:
                cat = 'same_game_PROT_YES'
            elif side == 'no':
                cat = 'same_game_NO'
            else:
                cat = 'same_game_other'
        elif sport == 'nba':
            cat = 'cross_game_same_sport'
        else:
            cat = 'cross_sport'
        ask = l.get('yes_ask') if side == 'yes' else l.get('no_ask')
        return {'ticker': tk, 'game': game, 'series': series, 'sport': sport, 'side': side,
                'cat': cat, 'ask': ask, 'label': l.get('label')}

    def band(ask):
        if ask is None:
            return None
        c = ask * 100
        if 85 <= c < 89.5:
            return '85-89'
        if 89.5 <= c < 95.5:
            return '90-95'
        if 95.5 <= c < 97.0:
            return '96'
        if 97 <= c < 99.5:
            return '97-99'
        if c >= 99.5:
            return '100'
        return 'other'

    var_rows = []
    maker_rows = {}
    for v in variants:
        added = [l for l in v['legs'] if l['ticker'] not in base_tickers]
        addc = [classify_leg(l) for l in added]
        asks = [a['ask'] for a in addc if a['ask']]
        naive = math.prod(1.0 / a for a in asks) if asks and all(a > 0 for a in asks) else None
        ib = interp_best(v['_round'], v['_ts'])
        bp = v['_best_px']
        marg = (ib / bp) if (ib and bp) else None
        credit = (marg / naive) if (marg and naive) else None
        posted = v.get('posted_mult')
        best_mult = (1.0 / bp) if bp else None
        row = {
            'round': v['_round'], 'name': v['name'], 'ts': v['ts_pt'],
            'added': [{'ticker': a['ticker'], 'cat': a['cat'], 'ask': a['ask'], 'side': a['side'],
                       'band': band(a['ask']), 'label': a['label']} for a in addc],
            'n_added': len(addc),
            'best_px': bp, 'best_maker': v['_best_maker'], 'best_mult': round(best_mult, 4) if best_mult else None,
            'interp_base_px': round(ib, 6) if ib else None,
            'interp_base_mult': round(1.0 / ib, 4) if ib else None,
            'marginal_mult_ratio': round(marg, 4) if marg else None,
            'naive_ratio': round(naive, 4) if naive else None,
            'credit': round(credit, 4) if credit else None,
            'posted_mult': round(posted, 4) if posted else None,
            'best_vs_posted': round(best_mult / posted, 4) if (best_mult and posted) else None,
            'n_quotes': v.get('n_quotes'), 'makers': v['_makers'],
        }
        var_rows.append(row)
        # maker-level rows
        for mk, qd in v['_makers'].items():
            mb = maker_base_interp(v['_round'], mk, v['_ts'])
            mm = (mb / qd['yes_px']) if mb else None
            mc = (mm / naive) if (mm and naive) else None
            maker_rows.setdefault(mk, {'quotes': 0, 'best': 0, 'credits': [], 'margs': [], 'yes_px': [],
                                       'absent_opportunities': 0, 'present_opportunities': 0})
            maker_rows[mk]['quotes'] += 1
            maker_rows[mk]['yes_px'].append(qd['yes_px'])
            if v['_best_maker'] == mk:
                maker_rows[mk]['best'] += 1
            if mc is not None:
                maker_rows[mk]['credits'].append(mc)
            if mm is not None:
                maker_rows[mk]['margs'].append(mm)
        # abstention: makers present on nearest bracketing base(s) but absent here
        rnd_bases = [b for b in base_recs if b['_round'] == v['_round']]
        nearby = sorted(rnd_bases, key=lambda b: abs((b['_ts'] - v['_ts']).total_seconds()))
        # use the two nearest base quotes (same round, in time)
        opp = set()
        for b in sorted(rnd_bases, key=lambda b: abs((b['_ts'] - v['_ts']).total_seconds()))[:2]:
            opp |= set(b['_makers'])
        for mk in opp:
            maker_rows.setdefault(mk, {'quotes': 0, 'best': 0, 'credits': [], 'margs': [], 'yes_px': [],
                                       'absent_opportunities': 0, 'present_opportunities': 0})
            if mk in v['_makers']:
                maker_rows[mk]['present_opportunities'] += 1
            else:
                maker_rows[mk]['absent_opportunities'] += 1

    # base drift table
    base_out = []
    for b in base_recs:
        base_out.append({
            'round': b['_round'], 'name': b['name'], 'ts': b['ts_pt'],
            'best_px': b['_best_px'], 'best_mult': round(1 / b['_best_px'], 4) if b['_best_px'] else None,
            'posted_mult': round(b['posted_mult'], 4) if b.get('posted_mult') else None,
            'leg_asks': {l['ticker'].split('-')[-1]: (l['yes_ask'] if l['side'] == 'yes' else l['no_ask'])
                         for l in b['legs']},
            'makers': b['_makers'],
        })

    # single-leg variant aggregates by leg type and price band
    single = [r for r in var_rows if r['n_added'] == 1]
    multi = [r for r in var_rows if r['n_added'] > 1]

    def agg(rows):
        return {
            'n': len(rows),
            'credit_mean': mean([r['credit'] for r in rows]),
            'credit_median': med([r['credit'] for r in rows]),
            'credit_min': round(min([r['credit'] for r in rows]), 4) if rows else None,
            'credit_max': round(max([r['credit'] for r in rows]), 4) if rows else None,
            'marginal_ratio_mean': mean([r['marginal_mult_ratio'] for r in rows]),
            'best_vs_posted_median': med([r['best_vs_posted'] for r in rows]),
            'rows': [{'name': r['name'], 'round': r['round'], 'cat': r['added'][0]['cat'],
                      'ask': r['added'][0]['ask'], 'band': r['added'][0]['band'],
                      'credit': r['credit'], 'marginal_mult_ratio': r['marginal_mult_ratio'],
                      'best_maker': r['best_maker']} for r in rows],
        }

    by_cat = collections.defaultdict(list)
    by_band = collections.defaultdict(list)
    by_cat_band = collections.defaultdict(list)
    for r in single:
        a = r['added'][0]
        by_cat[a['cat']].append(r)
        by_band[a['band']].append(r)
        by_cat_band[(a['cat'], a['band'])].append(r)

    # maker table
    maker_table = {}
    for mk, d in sorted(maker_rows.items(), key=lambda kv: -kv[1]['quotes']):
        px = d['yes_px']
        maker_table[mk] = {
            'quotes': d['quotes'], 'best_quotes': d['best'],
            'credit_mean': mean(d['credits']), 'credit_median': med(d['credits']),
            'marginal_mean': mean(d['margs']),
            'yes_px_min': round(min(px), 4) if px else None,
            'yes_px_max': round(max(px), 4) if px else None,
            'yes_px_median': med(px),
            'absences': d['absent_opportunities'],
            'presents': d['present_opportunities'],
            'abstain_rate': round(d['absent_opportunities'] / (d['absent_opportunities'] + d['present_opportunities']), 3)
                           if (d['absent_opportunities'] + d['present_opportunities']) else None,
        }

    # drift counterargument check: compare credit using round-start fixed base vs time-interpolated base
    def round_start_best(rnd):
        bs = sorted([b for b in base_recs if b['_round'] == rnd and b['_best_px']], key=lambda x: x['_ts'])
        return bs[0]['_best_px'] if bs else None

    drift_check = []
    for r in single:
        rnd = r['round']
        sb = round_start_best(rnd)
        if not sb or not r['best_px']:
            continue
        naive = r['naive_ratio']
        marg_fixed = sb / r['best_px']
        drift_check.append({'name': r['name'], 'round': rnd,
                            'credit_interp': r['credit'],
                            'credit_fixed_start': round(marg_fixed / naive, 4) if naive else None,
                            'delta_pp': round((r['credit'] - marg_fixed / naive) * 100, 2) if (r['credit'] and naive) else None})

    # makers absent on specific variants (with base presence)
    absent_events = {}
    for v in variants:
        rnd_bases = [b for b in base_recs if b['_round'] == v['_round']]
        opp = set()
        for b in sorted(rnd_bases, key=lambda b: abs((b['_ts'] - v['_ts']).total_seconds()))[:2]:
            opp |= set(b['_makers'])
        for mk in opp:
            if mk not in v['_makers']:
                absent_events.setdefault(mk, []).append(v['name'])

    # per-maker flat-price check: quote yes_px range across variants where they quoted
    flat = {}
    for mk, d in maker_rows.items():
        px = d['yes_px']
        if len(px) >= 3:
            flat[mk] = {'n': len(px), 'min': round(min(px), 4), 'max': round(max(px), 4),
                        'range': round(max(px) - min(px), 4)}

    # tick granularity across all live quotes
    tick = collections.Counter()
    decimals = collections.Counter()
    tick_by_bucket = collections.defaultdict(collections.Counter)
    for rec in (json.load(open(os.path.join(GB145, 'rfq_round1_results.json'))) +
                json.load(open(os.path.join(GB145, 'rfq_round2_results.json')))):
        for q in rec.get('quotes') or []:
            s = str(q.get('no_bid_dollars'))
            decimals[len(s.split('.')[-1]) if '.' in s else 0] += 1
            try:
                v = float(s)
            except Exception:
                continue
            yes = 1.0 - v
            if abs(v * 1000 - round(v * 1000)) < 1e-6:
                tick['0.001_grid'] += 1
                g = '0.001_grid'
            else:
                tick['finer_than_0.001'] += 1
                g = '0.0001_grid'
            bk = 'yes>=0.05' if yes >= 0.05 else ('yes 0.005-0.05' if yes >= 0.005 else 'yes<0.005')
            tick_by_bucket[bk][g] += 1
    return {
        'n_rfqs': len(recs), 'n_bases': len(base_recs), 'n_variants': len(variants),
        'bases': base_out,
        'variants': var_rows,
        'single_leg_by_category': {k: agg(v) for k, v in by_cat.items()},
        'single_leg_by_band': {k: agg(v) for k, v in by_band.items()},
        'single_leg_by_cat_band': {f'{k[0]}|{k[1]}': agg(v) for k, v in by_cat_band.items()},
        'multi_leg_variants': [{'round': r['round'], 'name': r['name'],
                                'added': r['added'], 'naive_ratio': r['naive_ratio'],
                                'marginal_mult_ratio': r['marginal_mult_ratio'],
                                'credit': r['credit'], 'best_maker': r['best_maker'],
                                'best_vs_posted': r['best_vs_posted']} for r in multi],
        'maker_table': maker_table,
        'maker_absent_variants': absent_events,
        'maker_flat_price': flat,
        'drift_check': drift_check,
        'tick_round1_2': {'decimals': dict(decimals), 'grid': dict(tick),
                          'by_yes_bucket': {k: dict(v) for k, v in tick_by_bucket.items()}},
    }

# ---------------------------------------------------------------- Part B
def part_b():
    files = sorted(glob.glob(os.path.join(GB144, '*_quotes.json')))
    rows = []
    maker = collections.defaultdict(lambda: {'quotes': 0, 'best': 0, 'ratios': [], 'yes_pxs': []})
    tick = collections.Counter()
    tick_by_bucket = collections.defaultdict(collections.Counter)
    for f in files:
        x = json.load(open(f))
        legs = x.get('legs') or []
        asks = [l.get('yes_ask') for l in legs]
        if not asks or any(a is None or a <= 0 for a in asks):
            continue
        posted = math.prod(1.0 / a for a in asks)
        games = collections.Counter((l.get('event_ticker') or l.get('game') or '').split('-')[-1] for l in legs)
        series = collections.Counter(l.get('series') for l in legs)
        qs = x.get('quotes') or []
        pm = per_maker_best(qs)
        for q in qs:
            s = str(q.get('no_bid_dollars'))
            try:
                nb = float(s)
            except Exception:
                continue
            if abs(nb * 1000 - round(nb * 1000)) < 1e-6:
                tick['0.001_grid'] += 1
                g = '0.001_grid'
            else:
                tick['finer_than_0.001'] += 1
                g = '0.0001_grid'
            yes = 1.0 - nb
            bk = 'yes>=0.05' if yes >= 0.05 else ('yes 0.005-0.05' if yes >= 0.005 else 'yes<0.005')
            tick_by_bucket[bk][g] += 1
        if not pm:
            rows.append({'file': os.path.basename(f), 'n_legs': len(legs), 'n_unique_games': len(games),
                         'posted_mult': round(posted, 2), 'n_quotes': 0, 'best_mult': None,
                         'best_ratio_to_posted': None, 'best_maker': None})
            continue
        bm = min(pm, key=lambda k: pm[k]['yes_px'])
        bp = pm[bm]['yes_px']
        best_mult = 1.0 / bp if bp > 0 else None
        ratio = best_mult / posted if best_mult else None
        rows.append({
            'file': os.path.basename(f), 'n_legs': len(legs), 'n_unique_games': len(games),
            'n_same_game_extra': len(legs) - len(games),
            'posted_mult': round(posted, 2), 'n_quotes': len(qs),
            'best_yes_px': bp, 'best_mult': round(best_mult, 2) if best_mult else None,
            'best_maker': bm, 'best_ratio_to_posted': round(ratio, 4) if ratio else None,
            'maker_quotes': {k: {'yes_px': v['yes_px'], 'mult': round(1.0 / v['yes_px'], 2),
                                 'ratio_to_posted': round((1.0 / v['yes_px']) / posted, 4)}
                             for k, v in pm.items()},
            'leg_ask_min': min(a for a in asks), 'leg_ask_max': max(a for a in asks),
            'series_top': series.most_common(5),
        })
        for mk, v in pm.items():
            maker[mk]['quotes'] += 1
            maker[mk]['yes_pxs'].append(v['yes_px'])
            maker[mk]['ratios'].append((1.0 / v['yes_px']) / posted)
            if mk == bm:
                maker[mk]['best'] += 1
    quoted = [r for r in rows if r['best_mult']]
    # group best ratio by posted mult bucket
    buckets = collections.defaultdict(list)
    for r in quoted:
        pm = r['posted_mult']
        if pm < 100:
            b = '<100x'
        elif pm < 500:
            b = '100-500x'
        elif pm < 2000:
            b = '500-2000x'
        else:
            b = '>2000x'
        buckets[b].append(r['best_ratio_to_posted'])
    lpg = collections.defaultdict(list)
    for r in quoted:
        if r['n_unique_games'] <= 0:
            continue
        per = r['n_legs'] / r['n_unique_games']
        if per < 10:
            b = '<10 legs/game'
        elif per < 15:
            b = '10-15 legs/game'
        elif per < 18:
            b = '15-18 legs/game'
        else:
            b = '18+ legs/game'
        lpg[b].append(r['best_ratio_to_posted'])
    return {
        'n_files': len(rows), 'n_quoted_files': len(quoted),
        'rows': rows,
        'ratio_by_posted_bucket': {k: {'n': len(v), 'median': med(v), 'mean': mean(v), 'min': round(min(v), 4), 'max': round(max(v), 4)}
                                   for k, v in buckets.items()},
        'ratio_by_legs_per_game': {k: {'n': len(v), 'median': med(v), 'mean': mean(v)}
                                   for k, v in lpg.items()},
        'maker_table': {mk: {'quotes': d['quotes'], 'best': d['best'],
                             'ratio_mean': mean(d['ratios']), 'ratio_median': med(d['ratios']),
                             'yes_px_min': round(min(d['yes_pxs']), 6) if d['yes_pxs'] else None,
                             'yes_px_max': round(max(d['yes_pxs']), 6) if d['yes_pxs'] else None}
                        for mk, d in sorted(maker.items(), key=lambda kv: -kv[1]['quotes'])},
        'tick_grid': dict(tick),
        'tick_by_yes_bucket': {k: dict(v) for k, v in tick_by_bucket.items()},
    }

# ---------------------------------------------------------------- Part C
def part_c():
    recs = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
    withlegs = [r for r in recs if isinstance(r.get('legs'), list) and r['legs']]

    def leg_ask(l):
        if not isinstance(l, dict):
            return None
        for k in ('side_ask', 'ask', 'yes_ask', 'no_ask', 'ask_at_build'):
            if l.get(k) is not None:
                try:
                    v = float(l[k])
                    if 0 < v <= 1:
                        return v
                except Exception:
                    pass
        return None

    def game_key(l):
        if not isinstance(l, dict):
            return None
        t = str(l.get('ticker') or l.get('market_ticker') or '')
        parts = t.split('-')
        if len(parts) >= 2 and parts[1]:
            return parts[1]
        for k in ('game', 'ev', 'event', 'event_ticker'):
            if l.get(k):
                return str(l[k])
        return None

    def is_nhl_no95(l):
        if not isinstance(l, dict):
            return False
        t = str(l.get('ticker') or l.get('market_ticker') or '')
        if 'KXNHLTOTAL' not in t:
            return False
        if str(l.get('side') or '').lower() != 'no':
            return False
        txt = ' '.join(str(l.get(k) or '') for k in ('leg', 'label', 'title', 'strike', 'leg_floor_rule'))
        return ('9.5' in txt) or t.endswith('-10') or ('over' in txt.lower() and '9.5' in txt)

    rows = []
    for r in withlegs:
        legs = [l for l in r['legs'] if isinstance(l, dict)]
        if not legs:
            continue
        asks = [leg_ask(l) for l in legs]
        if any(a is None for a in asks):
            continue
        posted_field = r.get('posted_mult')
        prod = math.prod(1.0 / a for a in asks)
        # validate: if posted field exists, use it; else use prod
        posted = float(posted_field) if posted_field else prod
        fill_raw = r.get('fill_yes_price') if r.get('fill_yes_price') is not None else r.get('yes_price')
        fill_raw = float(fill_raw) if fill_raw is not None else None
        raw_mult = (1.0 / fill_raw) if (fill_raw and fill_raw > 0) else None
        allin = float(r['filled_allin_mult']) if r.get('filled_allin_mult') is not None else None
        n = len(legs)
        gk = [game_key(l) for l in legs]
        gk = [g for g in gk if g]
        n_unique = len(set(gk))
        same_extra = len(gk) - n_unique
        has_same = same_extra > 0
        nhl95 = [l for l in legs if is_nhl_no95(l)]
        has_nhl95 = len(nhl95) > 0
        nhl95_asks = [leg_ask(l) for l in nhl95]
        prot_legs = sum(1 for l in legs if 'PROT' in str(l.get('ticker') or l.get('market_ticker') or ''))
        high_ask_legs = sum(1 for a in asks if a >= 0.85)
        sports = collections.Counter(str(l.get('sport') or '').lower() for l in legs)
        tm = r.get('target_multiple')
        try:
            tm_f = float(tm)
        except Exception:
            tm_f = None
        row = {
            'tag': r.get('tag'), 'ts_pt': r.get('ts_pt'), 'placed_at': r.get('placed_at'),
            'paper': r.get('paper'), 'n_legs': n, 'n_unique_games': n_unique,
            'same_game_extra': same_extra, 'has_same_game': has_same,
            'has_nhl_no95': has_nhl95, 'n_nhl_no95': len(nhl95),
            'nhl95_asks': nhl95_asks,
            'n_prot_legs': prot_legs, 'high_ask_legs': high_ask_legs,
            'high_ask_share': round(high_ask_legs / n, 3),
            'leg_ask_min': round(min(asks), 3), 'leg_ask_max': round(max(asks), 3),
            'leg_ask_mean': round(sum(asks) / n, 4),
            'posted_mult': round(posted, 3),
            'raw_mult': round(raw_mult, 3) if raw_mult else None,
            'allin_mult': round(allin, 3) if allin else None,
            'ratio_raw_to_posted': round(raw_mult / posted, 4) if (raw_mult and posted) else None,
            'ratio_allin_to_posted': round(allin / posted, 4) if (allin and posted) else None,
            'posted_is_field': bool(posted_field),
            'target_multiple': tm_f,
            'sport_top': sports.most_common(2),
            'ticket_result': r.get('ticket_result') or r.get('ticket_result'),
        }
        rows.append(row)

    def grp(sel, key):
        return {
            'n': len(sel),
            'ratio_allin_median': med([r[key] for r in sel]),
            'ratio_allin_mean': mean([r[key] for r in sel]),
            'ratio_raw_median': med([r['ratio_raw_to_posted'] for r in sel]),
            'ratio_raw_mean': mean([r['ratio_raw_to_posted'] for r in sel]),
        }

    allin_rows = [r for r in rows if r['ratio_allin_to_posted'] is not None]
    raw_rows = [r for r in rows if r['ratio_raw_to_posted'] is not None]

    groups = {}
    for name, sel, key in [
        ('allin_has_same_game', [r for r in allin_rows if r['has_same_game']], 'ratio_allin_to_posted'),
        ('allin_no_same_game', [r for r in allin_rows if not r['has_same_game']], 'ratio_allin_to_posted'),
        ('allin_has_nhl95', [r for r in allin_rows if r['has_nhl_no95']], 'ratio_allin_to_posted'),
        ('allin_no_nhl95', [r for r in allin_rows if not r['has_nhl_no95']], 'ratio_allin_to_posted'),
        ('raw_has_same_game', [r for r in raw_rows if r['has_same_game']], 'ratio_raw_to_posted'),
        ('raw_no_same_game', [r for r in raw_rows if not r['has_same_game']], 'ratio_raw_to_posted'),
        ('raw_has_nhl95', [r for r in raw_rows if r['has_nhl_no95']], 'ratio_raw_to_posted'),
        ('raw_no_nhl95', [r for r in raw_rows if not r['has_nhl_no95']], 'ratio_raw_to_posted'),
    ]:
        groups[name] = grp(sel, key)

    # by target_multiple for allin rows
    tm_groups = {}
    for tm in (25, 50, 100, 250, 500, 750, 1000):
        sel = [r for r in allin_rows if r['target_multiple'] == tm]
        if sel:
            tm_groups[str(tm)] = grp(sel, 'ratio_allin_to_posted')

    # by n_legs bucket
    leg_buckets = {}
    for lo, hi, label in [(1, 4, '1-4'), (5, 8, '5-8'), (9, 12, '9-12'), (13, 16, '13-16'), (17, 20, '17-20'), (21, 99, '21+')]:
        sel = [r for r in allin_rows if lo <= r['n_legs'] <= hi]
        if sel:
            leg_buckets[label] = grp(sel, 'ratio_allin_to_posted')

    # by unique games bucket (same-game concentration)
    ug_buckets = {}
    for lo, hi, label in [(1, 1, '1 game'), (2, 3, '2-3 games'), (4, 6, '4-6 games'), (7, 99, '7+ games')]:
        sel = [r for r in allin_rows if lo <= r['n_unique_games'] <= hi]
        if sel:
            ug_buckets[label] = grp(sel, 'ratio_allin_to_posted')

    # NHL NO Over 9.5 tickets detail
    nhl_rows = [r for r in rows if r['has_nhl_no95']]
    nhl_detail = [{'tag': r['tag'], 'n_legs': r['n_legs'], 'n_unique_games': r['n_unique_games'],
                   'n_nhl_no95': r['n_nhl_no95'], 'nhl95_asks': r['nhl95_asks'],
                   'posted_mult': r['posted_mult'], 'raw_mult': r['raw_mult'], 'allin_mult': r['allin_mult'],
                   'ratio_raw_to_posted': r['ratio_raw_to_posted'],
                   'ratio_allin_to_posted': r['ratio_allin_to_posted'],
                   'target_multiple': r['target_multiple']} for r in nhl_rows]

    # high-ask share vs ratio (allin)
    hi_buckets = {}
    for lo, hi, label in [(0.0, 0.5, '<50%'), (0.5, 0.8, '50-80%'), (0.8, 0.95, '80-95%'), (0.95, 1.001, '95%+')]:
        sel = [r for r in allin_rows if lo <= r['high_ask_share'] < hi]
        if sel:
            hi_buckets[label] = grp(sel, 'ratio_allin_to_posted')

    # dedupe by (tag, ts_pt) for ratio rows (placement + grading rows may repeat a ticket)
    def dedupe(rs):
        seen = {}
        for r in rs:
            k = (r.get('tag'), r.get('ts_pt'))
            if k[0] is None:
                k = (r.get('tag'), r.get('placed_at'), r.get('n_legs'), r.get('posted_mult'))
            if k not in seen:
                seen[k] = r
            else:
                # prefer row with more non-null price info
                sc = sum(1 for f in ('raw_mult', 'allin_mult', 'ratio_raw_to_posted', 'ratio_allin_to_posted') if r.get(f) is not None)
                sc0 = sum(1 for f in ('raw_mult', 'allin_mult', 'ratio_raw_to_posted', 'ratio_allin_to_posted') if seen[k].get(f) is not None)
                if sc > sc0:
                    seen[k] = r
        return list(seen.values())

    # legs per unique game buckets
    lpg_allin = {}
    for lo, hi, label in [(0, 2, '<=2'), (2, 4, '2-4'), (4, 8, '4-8'), (8, 999, '8+')]:
        sel = [r for r in allin_rows if (r['n_legs'] / max(1, r['n_unique_games'])) > lo
               and (r['n_legs'] / max(1, r['n_unique_games'])) <= hi]
        if sel:
            lpg_allin[label] = grp(sel, 'ratio_allin_to_posted')
    lpg_raw = {}
    for lo, hi, label in [(0, 2, '<=2'), (2, 4, '2-4'), (4, 8, '4-8'), (8, 999, '8+')]:
        sel = [r for r in raw_rows if (r['n_legs'] / max(1, r['n_unique_games'])) > lo
               and (r['n_legs'] / max(1, r['n_unique_games'])) <= hi]
        if sel:
            lpg_raw[label] = grp(sel, 'ratio_raw_to_posted')

    allin_uniq = dedupe(allin_rows)
    raw_uniq = dedupe(raw_rows)
    groups_u = {}
    for name, sel, key in [
        ('allin_has_same_game', [r for r in allin_uniq if r['has_same_game']], 'ratio_allin_to_posted'),
        ('allin_no_same_game', [r for r in allin_uniq if not r['has_same_game']], 'ratio_allin_to_posted'),
        ('allin_has_nhl95', [r for r in allin_uniq if r['has_nhl_no95']], 'ratio_allin_to_posted'),
        ('allin_no_nhl95', [r for r in allin_uniq if not r['has_nhl_no95']], 'ratio_allin_to_posted'),
        ('raw_has_same_game', [r for r in raw_uniq if r['has_same_game']], 'ratio_raw_to_posted'),
        ('raw_no_same_game', [r for r in raw_uniq if not r['has_same_game']], 'ratio_raw_to_posted'),
        ('raw_has_nhl95', [r for r in raw_uniq if r['has_nhl_no95']], 'ratio_raw_to_posted'),
        ('raw_no_nhl95', [r for r in raw_uniq if not r['has_nhl_no95']], 'ratio_raw_to_posted'),
    ]:
        groups_u[name] = grp(sel, key)
    nhl_u = dedupe(nhl_rows)
    dated = [r for r in allin_uniq]
    # tick grid from receipt fill prices
    tick = collections.Counter()
    for r in recs:
        for fld in ('fill_yes_price', 'yes_price'):
            v = r.get(fld)
            if v is None:
                continue
            try:
                fv = float(v)
            except Exception:
                continue
            if fv <= 0:
                continue
            if abs(fv * 10000 - round(fv * 10000)) < 1e-6:
                tick['price_0.0001_grid' if abs(fv * 1000 - round(fv * 1000)) > 1e-6 else 'price_0.001_grid'] += 1
    return {
        'n_records': len(recs), 'n_with_legs_and_asks': len(rows),
        'n_raw_rows': len(raw_rows), 'n_allin_rows': len(allin_rows),
        'n_raw_unique': len(raw_uniq), 'n_allin_unique': len(allin_uniq),
        'groups': groups_u, 'by_target_multiple_allin': tm_groups,
        'by_n_legs_allin': leg_buckets, 'by_unique_games_allin': ug_buckets,
        'by_high_ask_share_allin': hi_buckets,
        'by_legs_per_game_allin': lpg_allin,
        'by_legs_per_game_raw': lpg_raw,
        'nhl_no95_detail': [{'tag': r['tag'], 'n_legs': r['n_legs'], 'n_unique_games': r['n_unique_games'],
                             'n_nhl_no95': r['n_nhl_no95'], 'nhl95_asks': r['nhl95_asks'],
                             'posted_mult': r['posted_mult'], 'raw_mult': r['raw_mult'], 'allin_mult': r['allin_mult'],
                             'ratio_raw_to_posted': r['ratio_raw_to_posted'],
                             'ratio_allin_to_posted': r['ratio_allin_to_posted'],
                             'target_multiple': r['target_multiple']} for r in nhl_u],
        'fill_price_grid': dict(tick),
    }

if __name__ == '__main__':
    out = {'part_a_live_rfq': part_a(), 'part_b_gb144_evening': part_b(), 'part_c_receipts': part_c()}
    json.dump(out, open(OUT, 'w'), indent=1)
    # compact printed summary
    a = out['part_a_live_rfq']
    print('=== A live RFQ ===')
    print('rfqs', a['n_rfqs'], 'bases', a['n_bases'], 'variants', a['n_variants'])
    print('bases', [(b['name'], b['ts'][11:19], b['best_px'], b['best_mult'], b['posted_mult']) for b in a['bases']])
    print('by category:')
    for k, v in a['single_leg_by_category'].items():
        print(' ', k, 'n', v['n'], 'credit med/mean', v['credit_median'], v['credit_mean'],
              'min/max', v['credit_min'], v['credit_max'], 'best_vs_posted', v['best_vs_posted_median'])
    print('by band:')
    for k, v in a['single_leg_by_band'].items():
        print(' ', k, 'n', v['n'], 'credit med/mean', v['credit_median'], v['credit_mean'],
              'min/max', v['credit_min'], v['credit_max'])
    print('maker table:')
    for k, v in a['maker_table'].items():
        print(' ', k, v)
    print('multi:', [(m['name'], m['naive_ratio'], m['marginal_mult_ratio'], m['credit']) for m in a['multi_leg_variants']])
    print('tick', a['tick_round1_2'])
    b = out['part_b_gb144_evening']
    print('=== B GB-144 evening ===')
    print('files', b['n_files'], 'quoted', b['n_quoted_files'])
    print('ratio by posted bucket:', b['ratio_by_posted_bucket'])
    print('maker:', b['maker_table'])
    print('tick', b['tick_grid'])
    c = out['part_c_receipts']
    print('=== C receipts ===')
    print('records', c['n_records'], 'with legs+asks', c['n_with_legs_and_asks'],
          'raw', c['n_raw_rows'], 'allin', c['n_allin_rows'])
    for k, v in c['groups'].items():
        print(' ', k, v)
    print('by tm:', c['by_target_multiple_allin'])
    print('by nlegs:', c['by_n_legs_allin'])
    print('by unique games:', c['by_unique_games_allin'])
    print('by high ask share:', c['by_high_ask_share_allin'])
    print('nhl95 detail n:', len(c['nhl_no95_detail']))
    for r in c['nhl_no95_detail'][:25]:
        print(' ', r)
