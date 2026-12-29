#!/usr/bin/env python3
"""Exp 305 / IDEA-369 + V-369a: unique graded real-combo legs hit - side_ask across:
  (A) p_cal >= side_ask (true modeled; excluding market-fallback where p_cal == side_ask by construction)
  (B) p_cal < side_ask  (true modeled)
  (C) market-fallback / unmodeled (note: full Arm C includes <0.80 asks — descriptive eval, not endorsing <0.80;
      Arm C restricted to side_ask >= 0.80 is also reported for apples-to-apples comparison)

Historical baseline: Nov 11 - Dec 16, 2026 PT placement dates (excluding Nov 28-29 from main numbers; Nov 28-29 shown separately).
Forward ledger: PT placement dates >= 2026-12-17. One-shot look gate: >= 14 distinct PT nights AND >= 300 unique settled legs per arm (A, B, C).
Paper/offline only. READ-ONLY on data/real_kalshi_combos.jsonl. No DB, no network, no orders. Idempotent.

Usage (repo root):  python3 research/strategy_lab/exp305_idea369_model_vs_ask.py
"""
import collections
import datetime
import json
import math
import os
import random
import re
import sys

R = '/workspace/master-betting'
SRC = f'{R}/data/real_kalshi_combos.jsonl'
OUT = f'{R}/research/strategy_lab/exp305_data'
BARRED = {'2026-11-28', '2026-11-29'}
FWD_START = '2026-12-17'
GATE_NIGHTS = 14
GATE_LEGS_PER_ARM = 300
B = 4000
SEED = 369


def pt_now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def tk(r):
    return r.get('ticker') or r.get('market_ticker') or r.get('mve')


def ptime(r):
    return str(r.get('ts_pt') or r.get('placed_at') or r.get('fill_pt') or '')


def sport_of(ticker, leg_obj=None):
    s = ''
    if leg_obj:
        s = str(leg_obj.get('sport') or leg_obj.get('sport_from_series') or '').lower()
    if s in ('cbb', 'ncaab', 'ncaamb'):
        return 'cbb'
    if s in ('nba', 'nhl', 'nfl', 'mlb', 'soccer', 'tennis', 'ufc'):
        return s
    t = str(ticker or '')
    if t.startswith('KXNBA'): return 'nba'
    if t.startswith('KXNHL'): return 'nhl'
    if t.startswith('KXNCAAMB') or t.startswith('KXNCAAB') or t.startswith('KXCBB'): return 'cbb'
    if t.startswith('KXNFL'): return 'nfl'
    if t.startswith('KXMLB'): return 'mlb'
    return s if s else 'other'


def game_of(ticker, leg_obj=None):
    if leg_obj and leg_obj.get('game'):
        return str(leg_obj['game'])
    parts = str(ticker or '').split('-')
    return parts[1] if len(parts) > 1 else str(ticker or '')


def is_market_fallback(model_source, p, ask):
    ms = str(model_source or '')
    ms_l = ms.lower()
    if ('market_fallback' in ms_l) or ('kalshi mid' in ms_l) or ('market-implied' in ms_l):
        return True, 'model_source_tag'
    if p is not None and ask is not None and abs(float(p) - float(ask)) < 1e-9:
        # Unlabelled exact p == ask (e.g. D17_LAD_25..1000) is market-fallback by construction.
        # If a named model_source exists, flag separately so sensitivity can test it.
        if not ms.strip():
            return True, 'unlabelled_p_eq_ask'
        return False, 'named_model_p_eq_ask'
    return False, 'modeled'


def classify_arm(p, ask, model_source, treat_named_eq_as_fallback=False):
    if ask is None:
        return None, 'missing_ask'
    if p is None:
        return 'C', 'unmodeled_no_p'
    fb, why = is_market_fallback(model_source, p, ask)
    if fb or (treat_named_eq_as_fallback and why == 'named_model_p_eq_ask'):
        return 'C', why
    if float(p) >= float(ask):
        return 'A', why
    return 'B', why


def load_all():
    rows = []
    with open(SRC) as f:
        for i, line in enumerate(f, 1):
            if line.strip():
                r = json.loads(line)
                r['_line'] = i
                rows.append(r)

    place = collections.defaultdict(list)
    lg = collections.defaultdict(list)
    for r in rows:
        if r.get('row_type') == 'leg_grades' and r.get('ticker'):
            lg[r['ticker']].append(r)
        elif r.get('row_type') != 'leg_grades' and r.get('event') not in ('settlement', 'close') and tk(r):
            place[tk(r)].append(r)

    # Verify D17_LAD_25..1000 market-fallback claim
    d17_lad_tickets = []
    d17_lad_total = 0
    d17_lad_eq = 0
    d17_lad_c = 0
    for r in rows:
        if r.get('row_type') == 'leg_grades' or r.get('event') in ('settlement', 'close'):
            continue
        tag = str(r.get('tag') or r.get('ticket_id') or '')
        if tag.startswith('D17_LAD_'):
            legs = r.get('legs') or []
            n_eq = 0
            n_c = 0
            for l in legs:
                p = l.get('p_cal') if l.get('p_cal') is not None else l.get('model_p')
                a = l.get('side_ask') if l.get('side_ask') is not None else l.get('ask')
                if p is not None and a is not None and abs(float(p) - float(a)) < 1e-9:
                    n_eq += 1
                arm, _ = classify_arm(p, a, l.get('model_source'))
                if arm == 'C':
                    n_c += 1
            d17_lad_total += len(legs)
            d17_lad_eq += n_eq
            d17_lad_c += n_c
            d17_lad_tickets.append(dict(tag=tag, n_legs=len(legs), n_p_eq_ask=n_eq, n_arm_c=n_c,
                                        posted_mult=r.get('posted_mult'), pct_of_posted=r.get('pct_of_posted')))

    d17_lad_check = dict(
        n_tickets=len(d17_lad_tickets),
        total_legs=d17_lad_total,
        n_p_eq_ask=d17_lad_eq,
        pct_p_eq_ask=round(d17_lad_eq / d17_lad_total, 4) if d17_lad_total else None,
        n_classified_arm_c=d17_lad_c,
        tickets=d17_lad_tickets,
    )

    # Collect graded real-combo leg instances
    instances = []
    skipped_tickets = collections.Counter()
    for t, v in lg.items():
        # Merge leg_grades rows per leg (same rule as Exp 304: first non-null model field wins)
        legs = {}
        for r in v:
            for l in (r.get('legs') or []):
                k = (l['market_ticker'], str(l['side']).lower())
                cur = legs.setdefault(k, dict(outcome=l.get('outcome'), leg_obj=l))
                for f in ('p_cal', 'model_p', 'side_ask', 'model_source', 'sport'):
                    if cur.get(f) is None and l.get(f) is not None:
                        cur[f] = l[f]
                if l.get('outcome') in ('hit', 'miss'):
                    cur['outcome'] = l['outcome']
        if len(legs) < 2:
            skipped_tickets['single_leg'] += 1
            continue
        P = place.get(t, [])
        dates = sorted({ptime(r)[:10] for r in P if ptime(r)})
        if not dates:
            skipped_tickets['no_placement_date'] += 1
            continue
        date_pt = dates[0]
        placed_pt = sorted(ptime(r) for r in P if ptime(r))[-1]
        tag = v[-1].get('tag') or next((r.get('tag') for r in P if r.get('tag')), None)
        plegs = {}
        for r in P:
            for l in (r.get('legs') or []):
                if isinstance(l, dict) and (l.get('ticker') or l.get('market_ticker')):
                    plegs[(l.get('ticker') or l.get('market_ticker'), str(l.get('side')).lower())] = l

        for (mt, side), cur in legs.items():
            outcome = cur.get('outcome')
            if outcome not in ('hit', 'miss'):
                continue
            hit = 1 if outcome == 'hit' else 0
            pl = plegs.get((mt, side)) or {}
            p = cur.get('p_cal') if cur.get('p_cal') is not None else cur.get('model_p')
            if p is None:
                p = next((pl[f] for f in ('p_cal', 'cal_p', 'model_p') if pl.get(f) is not None), None)
            ask = cur.get('side_ask')
            if ask is None:
                ask = pl.get('side_ask') if pl.get('side_ask') is not None else pl.get('ask')
            if ask is None:
                continue
            ask = float(ask)
            p_val = float(p) if p is not None else None
            ms = cur.get('model_source') or pl.get('model_source') or ''
            arm, arm_why = classify_arm(p_val, ask, ms, treat_named_eq_as_fallback=False)
            arm_strict, _ = classify_arm(p_val, ask, ms, treat_named_eq_as_fallback=True)
            sp = sport_of(mt, cur.get('leg_obj') or pl)
            gm = game_of(mt, pl or cur.get('leg_obj'))
            instances.append(dict(
                date_pt=date_pt,
                placed_pt=placed_pt,
                ticket=t,
                tag=tag,
                market_ticker=mt,
                side=side,
                sport=sp,
                game=f'{date_pt}:{gm}',
                p_cal=p_val,
                side_ask=ask,
                model_source=str(ms),
                arm=arm,
                arm_why=arm_why,
                arm_strict=arm_strict,
                hit=hit,
                hit_minus_ask=hit - ask,
            ))

    # Deduplicate to unique graded legs by (date_pt, market_ticker, side)
    # Priority: keep instance with a true modeled arm (A/B) if any ticket modeled it; within that, latest placed_pt.
    # Also record whether arm conflicted across tickets on the same date.
    groups = collections.defaultdict(list)
    for x in instances:
        groups[(x['date_pt'], x['market_ticker'], x['side'])].append(x)

    unique_legs = []
    arm_conflicts = 0
    outcome_conflicts = 0
    for key, vs in sorted(groups.items()):
        hits = {x['hit'] for x in vs}
        if len(hits) > 1:
            outcome_conflicts += 1
            continue
        arms = {x['arm'] for x in vs}
        if len(arms) > 1:
            arm_conflicts += 1
        # Sort so modeled (A/B) preferred over C, then latest placed_pt
        vs_sorted = sorted(vs, key=lambda x: (0 if x['arm'] == 'C' else 1, x['placed_pt'], x['ticket']))
        chosen = dict(vs_sorted[-1])
        chosen['n_instances'] = len(vs)
        chosen['arm_conflict'] = len(arms) > 1
        unique_legs.append(chosen)

    meta = dict(
        n_instances=len(instances),
        n_unique_legs=len(unique_legs),
        arm_conflicts=arm_conflicts,
        outcome_conflicts=outcome_conflicts,
        skipped_tickets=dict(skipped_tickets),
    )
    return unique_legs, meta, d17_lad_check


def cluster_boot_mean(items, cluster_key='date_pt', seed=SEED, b_iters=B):
    by = collections.defaultdict(list)
    for x in items:
        by[x[cluster_key]].append(x['hit'] - x['side_ask'])
    keys = sorted(by)
    if len(keys) < 2:
        return None
    rng = random.Random(seed)
    vals = []
    for _ in range(b_iters):
        pick = [rng.choice(keys) for _ in keys]
        s = 0.0
        n = 0
        for k in pick:
            arr = by[k]
            s += sum(arr)
            n += len(arr)
        vals.append(s / n)
    vals.sort()
    return [round(vals[int(0.05 * b_iters)], 4), round(vals[int(0.95 * b_iters) - 1], 4)]


def arm_stats(items):
    days = sorted({x['date_pt'] for x in items})
    games = {x['game'] for x in items}
    n = len(items)
    if n == 0:
        return dict(date_min=None, date_max=None, n_days=0, n_games=0, n_unique_legs=0,
                    hit_rate=None, mean_ask=None, hit_minus_ask=None,
                    ci90_date=None, ci90_game=None)
    hr = sum(x['hit'] for x in items) / n
    ma = sum(x['side_ask'] for x in items) / n
    return dict(
        date_min=days[0],
        date_max=days[-1],
        n_days=len(days),
        n_games=len(games),
        n_unique_legs=n,
        hit_rate=round(hr, 4),
        mean_ask=round(ma, 4),
        hit_minus_ask=round(hr - ma, 4),
        ci90_date=cluster_boot_mean(items, 'date_pt'),
        ci90_game=cluster_boot_mean(items, 'game'),
    )


def make_decile_edges(items, n_bins=10):
    asks = sorted(x['side_ask'] for x in items)
    if not asks:
        return []
    edges = []
    for q in range(1, n_bins):
        idx = int(round(q * (len(asks) - 1) / n_bins))
        edges.append(asks[idx])
    # Deduplicate edges while keeping ascending order
    uniq_edges = []
    for e in edges:
        if not uniq_edges or e > uniq_edges[-1]:
            uniq_edges.append(e)
    return uniq_edges


def bin_of(ask, edges):
    for i, e in enumerate(edges):
        if ask <= e:
            return i
    return len(edges)


def stratified_diff(items1, items2, edges, mode='overlap'):
    """Compute decile-matched difference mean(hit-ask)_1 - mean(hit-ask)_2.
    mode='overlap': Mantel-Haenszel / precision weight w_b = n1*n2/(n1+n2) over shared bins.
    mode='arm1': weight by n1_b over shared bins.
    """
    b1 = collections.defaultdict(list)
    b2 = collections.defaultdict(list)
    for x in items1:
        b1[bin_of(x['side_ask'], edges)].append(x['hit'] - x['side_ask'])
    for x in items2:
        b2[bin_of(x['side_ask'], edges)].append(x['hit'] - x['side_ask'])
    num = 0.0
    den = 0.0
    shared_bins = 0
    n1_used = 0
    n2_used = 0
    for b in sorted(set(b1) & set(b2)):
        a1, a2 = b1[b], b2[b]
        n1, n2 = len(a1), len(a2)
        if n1 == 0 or n2 == 0:
            continue
        m1 = sum(a1) / n1
        m2 = sum(a2) / n2
        w = (n1 * n2) / (n1 + n2) if mode == 'overlap' else float(n1)
        num += w * (m1 - m2)
        den += w
        shared_bins += 1
        n1_used += n1
        n2_used += n2
    if den == 0:
        return None, shared_bins, n1_used, n2_used
    return num / den, shared_bins, n1_used, n2_used


def compare_arms(items1, items2, edges, cluster_key='date_pt', seed=SEED, b_iters=B):
    if not items1 or not items2:
        return dict(n1=len(items1), n2=len(items2), raw_diff=None, raw_ci90_date=None,
                    matched_diff_overlap=None, matched_ci90_date=None, matched_diff_arm1w=None)
    m1 = sum(x['hit'] - x['side_ask'] for x in items1) / len(items1)
    m2 = sum(x['hit'] - x['side_ask'] for x in items2) / len(items2)
    raw_d = m1 - m2
    md_ov, sb, n1u, n2u = stratified_diff(items1, items2, edges, 'overlap')
    md_a1, _, _, _ = stratified_diff(items1, items2, edges, 'arm1')

    # Date-clustered bootstrap for both raw and matched diffs
    by1 = collections.defaultdict(list)
    by2 = collections.defaultdict(list)
    for x in items1: by1[x[cluster_key]].append(x)
    for x in items2: by2[x[cluster_key]].append(x)
    keys = sorted(set(by1) | set(by2))
    raw_ci = None
    mat_ci = None
    if len(keys) >= 2:
        rng = random.Random(seed)
        rvals = []
        mvals = []
        for _ in range(b_iters):
            pick = [rng.choice(keys) for _ in keys]
            s1 = [x for k in pick for x in by1.get(k, ())]
            s2 = [x for k in pick for x in by2.get(k, ())]
            if s1 and s2:
                rm1 = sum(x['hit'] - x['side_ask'] for x in s1) / len(s1)
                rm2 = sum(x['hit'] - x['side_ask'] for x in s2) / len(s2)
                rvals.append(rm1 - rm2)
                md, _, _, _ = stratified_diff(s1, s2, edges, 'overlap')
                if md is not None:
                    mvals.append(md)
        if len(rvals) >= 100:
            rvals.sort()
            raw_ci = [round(rvals[int(0.05 * len(rvals))], 4), round(rvals[int(0.95 * len(rvals)) - 1], 4)]
        if len(mvals) >= 100:
            mvals.sort()
            mat_ci = [round(mvals[int(0.05 * len(mvals))], 4), round(mvals[int(0.95 * len(mvals)) - 1], 4)]

    return dict(
        n1=len(items1),
        n2=len(items2),
        n_shared_days=len(set(by1) & set(by2)),
        n_total_days=len(keys),
        raw_diff=round(raw_d, 4),
        raw_ci90_date=raw_ci,
        matched_diff_overlap=round(md_ov, 4) if md_ov is not None else None,
        matched_ci90_date=mat_ci,
        matched_diff_arm1w=round(md_a1, 4) if md_a1 is not None else None,
        shared_deciles=sb,
        n1_in_shared=n1u,
        n2_in_shared=n2u,
    )


def summarize_cohort(legs, arm_field='arm'):
    edges = make_decile_edges(legs, 10)
    A = [x for x in legs if x[arm_field] == 'A']
    B_arm = [x for x in legs if x[arm_field] == 'B']
    C = [x for x in legs if x[arm_field] == 'C']
    C80 = [x for x in C if x['side_ask'] >= 0.80]
    A80 = [x for x in A if x['side_ask'] >= 0.80]
    B80 = [x for x in B_arm if x['side_ask'] >= 0.80]

    arm_why_counts = collections.Counter((x[arm_field], x['arm_why']) for x in legs)
    c_lt80 = sum(1 for x in C if x['side_ask'] < 0.80)

    # V-369a sport split
    sports = sorted({x['sport'] for x in legs})
    by_sport = {}
    for sp in sports:
        sp_legs = [x for x in legs if x['sport'] == sp]
        sp_edges = make_decile_edges(sp_legs, 10)
        sA = [x for x in sp_legs if x[arm_field] == 'A']
        sB = [x for x in sp_legs if x[arm_field] == 'B']
        sC = [x for x in sp_legs if x[arm_field] == 'C']
        by_sport[sp] = dict(
            A=arm_stats(sA),
            B=arm_stats(sB),
            C=arm_stats(sC),
            A_minus_B=compare_arms(sA, sB, sp_edges),
            A_minus_C=compare_arms(sA, sC, sp_edges),
        )

    return dict(
        n_total_unique_legs=len(legs),
        decile_edges=[round(e, 4) for e in edges],
        arm_reason_counts={f'{a}:{w}': c for (a, w), c in sorted(arm_why_counts.items())},
        arm_C_note=f'Arm C includes {c_lt80}/{len(C)} legs with side_ask < 0.80 (descriptive eval, not endorsing <0.80); C_ask_ge_0.80 restricts Arm C to >=0.80.',
        arms=dict(
            A_p_ge_ask=arm_stats(A),
            B_p_lt_ask=arm_stats(B_arm),
            C_fallback_or_unmodeled=arm_stats(C),
            C_ask_ge_080=arm_stats(C80),
            A_ask_ge_080=arm_stats(A80),
            B_ask_ge_080=arm_stats(B80),
        ),
        comparisons=dict(
            A_minus_B=compare_arms(A, B_arm, edges),
            A_minus_C=compare_arms(A, C, edges),
            B_minus_C=compare_arms(B_arm, C, edges),
            A_minus_C_ge080=compare_arms(A80, C80, make_decile_edges(A80 + C80, 10)),
            B_minus_C_ge080=compare_arms(B80, C80, make_decile_edges(B80 + C80, 10)),
        ),
        v369a_by_sport=by_sport,
    )


def main():
    os.makedirs(OUT, exist_ok=True)
    unique_legs, meta, d17_lad_check = load_all()

    base_main = [x for x in unique_legs if '2026-11-11' <= x['date_pt'] <= '2026-12-16' and x['date_pt'] not in BARRED]
    base_barred = [x for x in unique_legs if x['date_pt'] in BARRED]
    fwd_legs = [x for x in unique_legs if x['date_pt'] >= FWD_START]

    baseline_main_sum = summarize_cohort(base_main, arm_field='arm')
    baseline_strict_sum = summarize_cohort(base_main, arm_field='arm_strict')
    baseline_barred_sum = summarize_cohort(base_barred, arm_field='arm')

    # Forward ledger gate check
    fwd_days = sorted({x['date_pt'] for x in fwd_legs})
    fwd_counts = {a: sum(1 for x in fwd_legs if x['arm'] == a) for a in ('A', 'B', 'C')}
    gate_met = (len(fwd_days) >= GATE_NIGHTS) and all(fwd_counts[a] >= GATE_LEGS_PER_ARM for a in ('A', 'B', 'C'))
    fwd_gate = dict(
        rule=f'>= {GATE_NIGHTS} distinct PT nights AND >= {GATE_LEGS_PER_ARM} unique settled legs per arm (A, B, C) starting {FWD_START}',
        n_settled_nights=len(fwd_days),
        n_legs_per_arm=fwd_counts,
        gate_met=gate_met,
    )
    fwd_sum = summarize_cohort(fwd_legs, arm_field='arm') if fwd_legs else dict(n_total_unique_legs=0)

    baseline_out = dict(
        exp=305,
        idea='IDEA-369 + V-369a',
        generated_pt=pt_now(),
        source='data/real_kalshi_combos.jsonl (read-only)',
        dedup_key='(date_pt, market_ticker, side.lower()); prefer modeled instance over unmodeled, then latest placed_pt',
        meta=meta,
        d17_lad_verification=d17_lad_check,
        baseline_nov11_dec16_excl_nov28_29=baseline_main_sum,
        sensitivity_named_eq_as_arm_C=dict(
            arms=baseline_strict_sum['arms'],
            comparisons=baseline_strict_sum['comparisons'],
        ),
        barred_nov28_29_separate=baseline_barred_sum,
    )
    json.dump(baseline_out, open(f'{OUT}/baseline_summary.json', 'w'), indent=1, default=str)

    status = dict(
        exp=305,
        idea='IDEA-369 + V-369a',
        generated_pt=pt_now(),
        forward_start=FWD_START,
        label='ONE-SHOT GATE MET' if gate_met else 'RUNNING (no look)',
        gate=fwd_gate,
        forward_summary=fwd_sum,
    )
    look_path = f'{OUT}/LOOK.json'
    if gate_met and not os.path.exists(look_path):
        json.dump(dict(status, look_written_pt=pt_now()), open(look_path, 'w'), indent=1, default=str)
    status['look_file_exists'] = os.path.exists(look_path)

    with open(f'{OUT}/forward_unique_legs.jsonl', 'w') as f:
        for x in fwd_legs:
            f.write(json.dumps(x, default=str) + '\n')
    json.dump(status, open(f'{OUT}/status.json', 'w'), indent=1, default=str)

    # Compact stdout summary
    bm = baseline_main_sum
    print(json.dumps(dict(
        exp=305,
        d17_lad=dict(n_tickets=d17_lad_check['n_tickets'], total_legs=d17_lad_check['total_legs'],
                     n_p_eq_ask=d17_lad_check['n_p_eq_ask'], n_arm_c=d17_lad_check['n_classified_arm_c']),
        meta=meta,
        baseline_arms=bm['arms'],
        baseline_comparisons=bm['comparisons'],
        v369a_sports={k: dict(A=v['A'], B=v['B'], A_minus_B=v['A_minus_B']) for k, v in bm['v369a_by_sport'].items()},
        barred_nov28_29=baseline_barred_sum['arms'],
        forward_gate=fwd_gate,
    ), indent=1, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
