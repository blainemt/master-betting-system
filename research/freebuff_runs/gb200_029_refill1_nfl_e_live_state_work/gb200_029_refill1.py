#!/usr/bin/env python3
"""GB200-029 refill pass 1: NFL E_live_state — NEW variants + red-team of prior claims.

Read-only on derived inputs. Writes only inside this work dir (results/ + ledger).
Discovery: NFL live states in inputs/live_states_preholdout.jsonl (ET dates <= 2026-12-27).
Holdout:   NFL live states in research/live_game/capture/2026-12-28..29.jsonl (ET dates >= 2026-12-28).
Holdout rows are NOT used for variant generation, eligibility or freezing.
"""
import json, os, math, glob, collections
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy.stats import binom, beta, norm

ET = ZoneInfo('America/New_York')
ROOT = '/workspace/master-betting'
HERE = os.path.dirname(os.path.abspath(__file__))
PRIOR_DIR = f'{ROOT}/research/freebuff_runs/gb200_029_nfl_e_live_state_work'
LIVE_IN = f'{ROOT}/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
CAP_DIR = f'{ROOT}/research/live_game/capture'
SHARED_LEDGER = f'{ROOT}/research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl'
HOLDOUT_START = '2026-12-28'
RES = f'{HERE}/results'
os.makedirs(RES, exist_ok=True)


def parse_ts(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def et_date(start_utc):
    return parse_ts(start_utc).astimezone(ET).strftime('%Y-%m-%d')


def load_states(files, finals, states_raw):
    nrows = 0
    for fp in files:
        with open(fp) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                d = json.loads(line)
                if d.get('league') != 'nfl':
                    continue
                nrows += 1
                e = str(d['event_id'])
                hs, aw = d.get('home_score'), d.get('away_score')
                if d.get('is_final'):
                    if hs is not None and aw is not None and hs != aw:
                        finals[e] = (int(hs), int(aw))
                    continue
                if d.get('status') != 'in' or d.get('period') is None:
                    continue
                if hs is None or aw is None or d.get('sec_remaining') is None:
                    continue
                d = dict(d)
                d['event_id'] = e
                states_raw.append(d)
    return nrows


def build_panel():
    finals = {}
    states_raw = []
    n1 = load_states([LIVE_IN], finals, states_raw)
    nh = 0
    for fn in sorted(glob.glob(f'{CAP_DIR}/2026-12-2[89].jsonl')):
        nh += load_states([fn], finals, states_raw)
    print(f'loaded rows: preholdout={n1} holdout_files={nh} finals={len(finals)} raw_states={len(states_raw)}')

    # dedupe exact repeated state snapshots within a game; keep earliest fetched_at
    seen = set()
    ded = []
    mism = 0
    for r in sorted(states_raw, key=lambda x: (x['event_id'], x['fetched_at'])):
        ed = et_date(r['start_utc'])
        if r.get('date') and r['date'] != ed:
            mism += 1
        key = (r['event_id'], int(r['period']), float(r['sec_remaining']),
               int(r['home_score']), int(r['away_score']))
        if key in seen:
            continue
        seen.add(key)
        r = dict(r)
        r['et_date'] = ed
        ded.append(r)

    rows = []
    missing = set()
    for r in ded:
        e = r['event_id']
        ed = r['et_date']
        per = int(r['period'])
        sec = float(r['sec_remaining'])
        hs, aw = int(r['home_score']), int(r['away_score'])
        mh = hs - aw
        if e not in finals:
            missing.add(e)
            y = -1
            fin = ''
        else:
            fh, fa = finals[e]
            winner = 'home' if fh > fa else 'away'
            lead = 'home' if mh > 0 else ('away' if mh < 0 else None)
            y = -1 if lead is None else (1 if winner == lead else 0)
            fin = winner
        if per <= 4:
            pclock = max(0.0, sec - 900.0 * (4 - per))
            reg_clock = sec
        else:
            pclock = max(0.0, sec)
            reg_clock = 0.0
        rem_half = max(0.0, sec - 1800.0) if per <= 2 else 0.0
        wp = r.get('espn_wp_home')
        wp = None if wp is None else float(wp)
        if mh > 0:
            leader_wp = wp
            leader_home = 1
        elif mh < 0:
            leader_wp = (1.0 - wp) if wp is not None else None
            leader_home = 0
        else:
            leader_wp = None
            leader_home = -1
        rows.append(dict(
            event_id=e, et_date=ed, fetched_at=r['fetched_at'],
            t=parse_ts(r['fetched_at']),
            period=per, sec_remaining=sec, period_clock=pclock, reg_clock=reg_clock,
            rem_half=rem_half, home_score=hs, away_score=aw, margin_home=mh,
            abs_margin=abs(mh), lead_side=('home' if mh > 0 else ('away' if mh < 0 else '')),
            y=y, final_winner=fin, is_holdout=1 if ed >= HOLDOUT_START else 0,
            leader_home=leader_home, total=hs + aw,
            leader_wp=(np.nan if leader_wp is None else leader_wp),
            home_abbr=r.get('home_abbr') or '', away_abbr=r.get('away_abbr') or '',
            start_utc=r['start_utc'],
        ))
    df = pd.DataFrame(rows)
    df = df.sort_values(['event_id', 't']).reset_index(drop=True)

    # ---- per-game timeline derived features ----
    lead_fallen = np.zeros(len(df), dtype=float)
    lead_age = np.zeros(len(df), dtype=float)
    recent180 = np.full(len(df), np.nan)
    recent300 = np.full(len(df), np.nan)
    peak_prev = {}
    lead_start = {}
    prev_side = {}
    hist = collections.defaultdict(list)
    for i, row in df.iterrows():
        e = row['event_id']
        t = row['t']
        mh = int(row['margin_home'])
        am = abs(mh)
        peak_prev[e] = max(peak_prev.get(e, 0), am)
        lead_fallen[i] = peak_prev[e] - am
        side = 'home' if mh > 0 else ('away' if mh < 0 else '')
        if side != prev_side.get(e, None):
            lead_start[e] = t if side else None
            prev_side[e] = side
        if side and lead_start.get(e) is not None:
            lead_age[i] = max(0.0, (t - lead_start[e]).total_seconds())
        else:
            lead_age[i] = 0.0
        sgn = 1 if mh > 0 else (-1 if mh < 0 else 0)
        h = hist[e]
        for horizon, arr in ((180, recent180), (300, recent300)):
            ref = None
            for tt, mm in h:
                if (t - tt).total_seconds() >= horizon:
                    ref = mm
                else:
                    break
            if ref is None:
                ref = h[0][1] if h else mh
            arr[i] = sgn * (mh - ref) if sgn != 0 else np.nan
        h.append((t, mh))
    df['lead_fallen'] = lead_fallen
    df['lead_age_s'] = lead_age
    df['recent_delta_180'] = recent180
    df['recent_delta_300'] = recent300

    print('dedup states', len(df), 'events', df['event_id'].nunique(),
          'et dates', sorted(df['et_date'].unique()), 'date field mismatches', mism)
    print('missing-final events', sorted(missing), 'rows', int((df['y'] == -1).sum()))
    print('periods', df['period'].value_counts().sort_index().to_dict())
    for h, g in df.groupby('is_holdout'):
        print('  holdout', h, 'dates', sorted(g['et_date'].unique()),
              'events', g['event_id'].nunique(), 'states', len(g),
              'non-tied', int((g['abs_margin'] > 0).sum()))
    return df


# ---------------- numpy arrays / masks ----------------
def make_arrays(df):
    d = df[df['y'] >= 0].copy()
    d = d.sort_values(['event_id', 't']).reset_index(drop=True)
    ev_code, ev_uniques = pd.factorize(d['event_id'], sort=True)
    dates_sorted = sorted(d['et_date'].unique())
    date_map = {x: i for i, x in enumerate(dates_sorted)}
    date_code = d['et_date'].map(date_map).values.astype(int)
    fold_code = np.where(d['et_date'] <= '2026-12-14', 1,
                         np.where(d['et_date'] <= '2026-12-26', 2, 3))
    A = dict(
        n=len(d),
        event_code=ev_code, dates_sorted=dates_sorted, date_code=date_code,
        fold_code=fold_code.astype(int),
        period=d['period'].values.astype(int),
        period_clock=d['period_clock'].values.astype(float),
        reg_clock=d['reg_clock'].values.astype(float),
        rem_half=d['rem_half'].values.astype(float),
        abs_margin=d['abs_margin'].values.astype(float),
        lead_fallen=d['lead_fallen'].values.astype(float),
        lead_age_s=d['lead_age_s'].values.astype(float),
        recent_delta_180=d['recent_delta_180'].values.astype(float),
        recent_delta_300=d['recent_delta_300'].values.astype(float),
        leader_home=d['leader_home'].values.astype(int),
        total=d['total'].values.astype(float),
        leader_wp=d['leader_wp'].values.astype(float),
        y=d['y'].values.astype(int),
        et_date=d['et_date'].values,
        fetched_at=d['fetched_at'].values,
        event_id=d['event_id'].values,
    )
    return A


def scope_mask(A, scope):
    if scope == 'ALL':
        return np.ones(A['n'], dtype=bool), None
    if scope == 'Q1':
        return A['period'] == 1, A['period_clock']
    if scope == 'Q2':
        return A['period'] == 2, A['period_clock']
    if scope == 'Q3':
        return A['period'] == 3, A['period_clock']
    if scope == 'Q4':
        return A['period'] == 4, A['period_clock']
    if scope == 'Q4_OT':
        return A['period'] >= 4, A['period_clock']
    if scope == 'H1':
        return A['period'] <= 2, A['rem_half']
    if scope == 'H2':
        return A['period'] >= 3, A['reg_clock']
    raise ValueError(scope)


def mask_for(spec, A):
    base, clock = scope_mask(A, spec['scope'])
    base = base & (A['abs_margin'] >= 1)
    kind = spec['kind']
    if kind == 'margin_band':
        m = base & (A['abs_margin'] >= spec['lo']) & (A['abs_margin'] <= spec['hi']) & (clock <= spec['T'])
    elif kind == 'early_clock':
        m = base & (A['abs_margin'] >= spec['M']) & (clock >= spec['T'])
    elif kind == 'lead_dynamics':
        m = base & (A['abs_margin'] >= spec['M']) & (clock <= spec['T'])
        col = spec['gate_col']; op = spec['gate_op']; val = spec['gate_val']
        x = A[col]
        ok = np.isfinite(x)
        if op == 'eq':
            g = ok & (x == val)
        elif op == 'le':
            g = ok & (x <= val)
        elif op == 'ge':
            g = ok & (x >= val)
        else:
            raise ValueError(op)
        m = m & g
    elif kind == 'exact_margin':
        m = base & (A['abs_margin'] == spec['M']) & (clock <= spec['T'])
    elif kind == 'context':
        m = base & (A['abs_margin'] >= spec['M']) & (clock <= spec['T'])
        g = spec['gate']
        if g == 'leader_home':
            m = m & (A['leader_home'] == 1)
        elif g == 'leader_away':
            m = m & (A['leader_home'] == 0)
        elif g == 'total<=44':
            m = m & (A['total'] <= 44)
        elif g == 'total>=45':
            m = m & (A['total'] >= 45)
        elif g == 'total<=38':
            m = m & (A['total'] <= 38)
        elif g == 'total>=51':
            m = m & (A['total'] >= 51)
    elif kind == 'espn_wp':
        m = base & np.isfinite(A['leader_wp']) & (A['leader_wp'] >= spec['thr'])
    elif kind == 'negctrl':
        m = base & (A['abs_margin'] >= spec['M']) & (clock >= spec['T'])
    else:
        raise ValueError(kind)
    return m


def p_binom(n, h, p0):
    if n <= 0 or h <= 0:
        return 1.0
    return float(binom.sf(h - 1, n, p0))


def eval_mask(mask, A):
    idx = np.flatnonzero(mask)
    n = len(idx)
    if n == 0:
        return None
    y = A['y'][idx]
    hits = int(y.sum())
    hit = hits / n
    ev = A['event_code'][idx]
    _, first_pos = np.unique(ev, return_index=True)
    fi = idx[np.sort(first_pos)]
    gy = A['y'][fi]
    games = len(fi)
    ghits = int(gy.sum())
    ghit = ghits / games
    dts = A['date_code'][fi]
    udates = np.unique(dts)
    dates = len(udates)
    d_allwon = 0
    for dd in udates:
        if bool((gy[dts == dd] == 1).all()):
            d_allwon += 1
    # date-cluster test with NULL variance p0(1-p0)/G (fixes residual-variance bug)
    date_rates = np.array([float(gy[dts == dd].mean()) for dd in udates])
    mean_date_rate = float(date_rates.mean()) if dates else 0.0

    def p_date(p0):
        if dates < 2 or mean_date_rate <= p0:
            return 1.0
        se = math.sqrt(p0 * (1.0 - p0) / dates)
        return float(1.0 - norm.cdf((mean_date_rate - p0) / se))

    folds = {}
    for f in (1, 2, 3):
        fm = idx[A['fold_code'][idx] == f]
        fg = fi[A['fold_code'][fi] == f]
        folds[f'F{f}'] = dict(
            n=int(len(fm)), games=int(len(fg)),
            hit=(round(float(A['y'][fm].mean()), 6) if len(fm) else None),
            game_hit=(round(float(A['y'][fg].mean()), 6) if len(fg) else None),
        )
    p097 = max(p_binom(n, hits, 0.97), p_binom(games, ghits, 0.97), p_date(0.97))
    p080 = max(p_binom(n, hits, 0.80), p_binom(games, ghits, 0.80), p_date(0.80))
    return dict(n=int(n), hits=hits, hit=round(float(hit), 6),
                games=int(games), game_hits=ghits, game_hit=round(float(ghit), 6),
                dates=int(dates), date_allwon=int(d_allwon),
                p097=p097, p080=p080, folds=folds)


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(1.0, ranked)
    return q


# ---------------- new variant grid ----------------
def generate_new_variants():
    V = []
    Q_CLOCKS = [60, 120, 180, 240, 300, 420, 600, 900]
    H_CLOCKS = [60, 120, 180, 300, 420, 600, 900, 1200, 1800]

    def add(family, rule, spec):
        spec = dict(spec)
        spec['family'] = family
        spec['rule'] = rule
        V.append(spec)

    # A. margin bands (upper-bounded margin; new dimension)
    BANDS = [(1, 7), (3, 8), (4, 8), (5, 8), (8, 10), (8, 16), (9, 16),
             (10, 16), (11, 17), (3, 10), (1, 10), (5, 10), (1, 14)]
    for scope in ['Q3', 'Q4', 'Q4_OT', 'H2']:
        clocks = H_CLOCKS if scope == 'H2' else Q_CLOCKS
        ccol = 'reg_clock' if scope == 'H2' else 'period_clock'
        for lo, hi in BANDS:
            for T in clocks:
                add('margin_band', f'{scope}|margin_band[{lo},{hi}]|{ccol}<={T}',
                    dict(kind='margin_band', scope=scope, lo=lo, hi=hi, T=T))

    # B. early-clock (clock >= T; just after quarter/half start) — not in prior grid
    for scope in ['Q3', 'Q4', 'Q4_OT', 'H2']:
        Ts = [600, 900, 1200, 1500] if scope == 'H2' else [300, 600, 720, 780, 840]
        ccol = 'reg_clock' if scope == 'H2' else 'period_clock'
        for M in [1, 3, 4, 5, 7, 8, 10, 11, 14]:
            for T in Ts:
                add('early_clock', f'{scope}|margin>={M}|{ccol}>={T}',
                    dict(kind='early_clock', scope=scope, M=M, T=T))

    # C. lead dynamics (sustained lead age, shrink from peak, trailing-team momentum)
    GATES = [
        ('fall_eq0', 'lead_fallen', 'eq', 0),
        ('fall_le3', 'lead_fallen', 'le', 3),
        ('held_ge60', 'lead_age_s', 'ge', 60),
        ('held_ge120', 'lead_age_s', 'ge', 120),
        ('held_ge300', 'lead_age_s', 'ge', 300),
        ('no_trail_180', 'recent_delta_180', 'ge', 0),
        ('no_trail_300', 'recent_delta_300', 'ge', 0),
    ]
    for scope in ['Q4', 'H2']:
        Ms = [1, 3, 4, 5, 7, 8, 10]
        Ts = Q_CLOCKS[:7] if scope == 'Q4' else [120, 180, 300, 420, 600, 900, 1200]
        ccol = 'reg_clock' if scope == 'H2' else 'period_clock'
        for gname, gcol, gop, gval in GATES:
            for M in Ms:
                for T in Ts:
                    add('lead_dynamics',
                        f'{scope}|margin>={M}|{ccol}<={T}|{gname}',
                        dict(kind='lead_dynamics', scope=scope, M=M, T=T,
                             gate=gname, gate_col=gcol, gate_op=gop, gate_val=gval))

    # D. exact margin cells
    for M in range(1, 22):
        for T in [60, 120, 180, 300, 420, 600, 900]:
            add('exact_margin', f'Q4_OT|margin=={M}|period_clock<={T}',
                dict(kind='exact_margin', scope='Q4_OT', M=M, T=T))

    # E. context (leader side, total points)
    for M in [3, 5, 7, 10]:
        for T in [180, 300, 600]:
            for gate in ['leader_home', 'leader_away', 'total<=44', 'total>=45',
                         'total<=38', 'total>=51']:
                add('context', f'Q4|margin>={M}|period_clock<={T}|{gate}',
                    dict(kind='context', scope='Q4', M=M, T=T, gate=gate))

    # F. ESPN live win-probability filter (comparison, not a score/time state)
    for scope in ['ALL', 'Q4', 'H2']:
        for thr in [0.80, 0.85, 0.90, 0.93, 0.95, 0.97, 0.98, 0.99]:
            add('espn_wp', f'{scope}|leader_wp>={thr}',
                dict(kind='espn_wp', scope=scope, thr=thr))

    # G. negative controls (early-quarter leads; clock >= T; new vs prior grid)
    for scope in ['Q1', 'Q2']:
        for M in [7, 10, 14]:
            for T in [300, 600]:
                add('negctrl', f'{scope}|margin>={M}|period_clock>={T}',
                    dict(kind='negctrl', scope=scope, M=M, T=T))
    return V


def folds_ok(row, target):
    if target == 'near97':
        for f in ('F1', 'F2', 'F3'):
            fd = row['folds'][f]
            if fd['n'] >= 10 and fd['hit'] is not None and fd['hit'] < 0.95:
                return False
            if fd['games'] >= 5 and fd['game_hit'] is not None and fd['game_hit'] < 0.90:
                return False
        return True
    else:
        for f in ('F1', 'F2', 'F3'):
            fd = row['folds'][f]
            if fd['n'] >= 10 and fd['hit'] is not None and fd['hit'] < 0.80:
                return False
            if fd['games'] >= 5 and fd['game_hit'] is not None and fd['game_hit'] < 0.70:
                return False
        return True


def wilson_lb(k, n, z=1.645):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    center = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (center - margin) / den)


def cp_lb(k, n, alpha=0.05):
    if n == 0 or k == 0:
        return 0.0
    if k == n:
        return alpha ** (1.0 / n)
    return float(beta.ppf(alpha, k, n - k + 1))


def verdict_for(target, h):
    games = h['games']
    gh = h['game_hit']
    hit = h['hit']
    if target == 'negctrl':
        if games >= 1 and (gh is None or gh < 0.90):
            return 'NOT CONFIRMED'
        return 'INCONCLUSIVE'
    if games >= 5:
        if target == 'near97':
            return 'CONFIRMED' if (hit is not None and gh is not None and hit >= 0.97 and gh >= 0.97) else 'NOT CONFIRMED'
        return 'CONFIRMED' if (hit is not None and gh is not None and hit >= 0.80 and gh >= 0.80) else 'NOT CONFIRMED'
    if games >= 1:
        if target == 'near97' and (gh is None or gh < 0.90):
            return 'NOT CONFIRMED'
        if target == 'band80' and (gh is None or gh < 0.70):
            return 'NOT CONFIRMED'
        return 'INCONCLUSIVE'
    return 'INCONCLUSIVE'


def main():
    df = build_panel()
    A = make_arrays(df[df['is_holdout'] == 0])
    Ah = make_arrays(df[df['is_holdout'] == 1])
    print('discovery analysis states', A['n'], 'events', len(np.unique(A['event_code'])),
          'dates', A['dates_sorted'])
    print('holdout analysis states', Ah['n'], 'events', len(np.unique(Ah['event_code'])),
          'dates', Ah['dates_sorted'])

    # ============ NEW VARIANTS (discovery only) ============
    specs = generate_new_variants()
    print('new parameterizations generated', len(specs))
    rules_out = []
    for sp in specs:
        m = mask_for(sp, A)
        ev = eval_mask(m, A)
        if ev is None:
            continue
        row = dict(sp)
        row.update(ev)
        rules_out.append(row)
    print('non-empty variants', len(rules_out), 'empty skipped', len(specs) - len(rules_out))

    p097 = np.array([r['p097'] for r in rules_out])
    p080 = np.array([r['p080'] for r in rules_out])
    q097 = bh(p097)
    q080 = bh(p080)
    mcount = len(rules_out)
    for i, r in enumerate(rules_out):
        r['q097'] = float(q097[i])
        r['q080'] = float(q080[i])
        r['bh_pass97'] = bool(q097[i] <= 0.10)
        r['bonf_pass97'] = bool(p097[i] <= 0.10 / mcount)
        r['bh_pass80'] = bool(q080[i] <= 0.10)
        r['bonf_pass80'] = bool(p080[i] <= 0.10 / mcount)
        is_near = (r['family'] != 'negctrl' and r['hit'] >= 0.97 and
                   r['game_hit'] >= 0.97 and r['n'] >= 50 and r['games'] >= 8 and
                   r['dates'] >= 5 and folds_ok(r, 'near97'))
        is_band = (r['family'] != 'negctrl' and 0.80 <= r['hit'] < 0.95 and
                   r['n'] >= 50 and r['games'] >= 8 and r['dates'] >= 5 and
                   r['bh_pass80'] and folds_ok(r, 'band80'))
        r['elig97'] = bool(is_near)
        r['elig_band'] = bool(is_band)

    fam_counts = collections.Counter(r['family'] for r in rules_out)
    print('by family:', dict(fam_counts))
    print('BH q<=0.10 pass: H97', int(sum(r['bh_pass97'] for r in rules_out)),
          'H80', int(sum(r['bh_pass80'] for r in rules_out)),
          '| Bonferroni: H97', int(sum(r['bonf_pass97'] for r in rules_out)),
          'H80', int(sum(r['bonf_pass80'] for r in rules_out)))
    print('eligible near97', int(sum(r['elig97'] for r in rules_out)),
          'eligible band80', int(sum(r['elig_band'] for r in rules_out)))

    # ============ FREEZE (before any holdout scoring) ============
    frozen = []

    def caption(r):
        if r['family'] == 'lead_dynamics':
            return (r['family'], r['scope'], r['gate'])
        if r['family'] == 'context':
            return (r['family'], r['scope'], r['gate'])
        if r['family'] == 'espn_wp':
            return (r['family'], r['scope'])
        if r['family'] in ('margin_band', 'exact_margin'):
            return (r['family'], r['scope'])
        return (r['family'], r['scope'])

    near = [r for r in rules_out if r['elig97']]
    near.sort(key=lambda r: (-r['games'], -r['n'], r['p097']))
    seen_cap = set()
    for r in near:
        c = caption(r)
        if c in seen_cap:
            continue
        seen_cap.add(c)
        frozen.append((r, 'near97'))
    # keep cap 24 near-lock rules (largest games then n)
    if len(frozen) > 24:
        frozen = frozen[:24]
    band = [r for r in rules_out if r['elig_band']]
    band.sort(key=lambda r: (-r['n'], -r['games']))
    cap_b = collections.Counter()
    n_frozen_before = len(frozen)
    for r in band:
        c = caption(r)
        if cap_b[c] >= 2:
            continue
        cap_b[c] += 1
        frozen.append((r, 'band80'))
        if len(frozen) - n_frozen_before >= 20:
            break
    # negative controls: freeze all (diagnostic)
    neg = [r for r in rules_out if r['family'] == 'negctrl']
    neg.sort(key=lambda r: r['rule'])
    for r in neg:
        frozen.append((r, 'negctrl'))

    frozen_map = {}
    for r, target in frozen:
        key = r['rule']
        if key in frozen_map:
            continue
        spec = {k: r[k] for k in ['family', 'rule', 'kind', 'scope', 'T', 'lo', 'hi',
                                  'M', 'gate', 'gate_col', 'gate_op', 'gate_val', 'thr']
                if k in r}
        frozen_map[key] = dict(
            target=target, spec=spec, family=r['family'], rule=r['rule'],
            discovery=dict(n=r['n'], hits=r['hits'], hit=r['hit'], games=r['games'],
                           game_hits=r['game_hits'], game_hit=r['game_hit'],
                           dates=r['dates'], p097=r['p097'], q097=r['q097'],
                           bh_pass97=r['bh_pass97'], bonf_pass97=r['bonf_pass97'],
                           p080=r['p080'], q080=r['q080'], bh_pass80=r['bh_pass80'],
                           folds=r['folds']),
        )
    frozen_list = list(frozen_map.values())
    with open(f'{RES}/refill1_frozen_rules.json', 'w') as fh:
        json.dump(dict(
            created_for='GB200-029 refill pass 1 NFL E_live_state',
            frozen_before_holdout_scoring=True,
            sport='NFL',
            discovery_dates='ET <= 2026-12-27',
            holdout_dates='ET >= 2026-12-28',
            variant_count=mcount,
            parameterizations=len(specs),
            criterion_near97=('discovery hit>=0.97 AND game-entry hit>=0.97 AND n>=50 AND games>=8 '
                              'AND dates>=5 AND folds state>=0.95 (n>=10) / game>=0.90 (games>=5); '
                              'BH/Bonferroni reported (H97 underpowered at <=32 games)'),
            criterion_band80=('0.80<=hit<0.95 AND n>=50 AND games>=8 AND dates>=5 AND BH q080<=0.10 '
                              'AND folds state>=0.80 (n>=10) / game>=0.70 (games>=5)'),
            verdict_rule=('holdout games>=5: CONFIRMED if target hit & game-entry hit clear bar; '
                          'games 1-4: INCONCLUSIVE unless clear failure (near97 game_hit<0.90 / '
                          'band80 game_hit<0.70 -> NOT CONFIRMED); 0 matching games: INCONCLUSIVE; '
                          'negative controls never CONFIRMED'),
            n_frozen=len(frozen_list),
            rules=frozen_list,
        ), fh, indent=1, default=str)
    print('FROZEN written before holdout scoring:', len(frozen_list),
          collections.Counter(x['target'] for x in frozen_list))

    # ============ HOLDOUT SCORING (once) ============
    hold_rows = []
    for rec in frozen_list:
        m = mask_for(rec['spec'], Ah)
        ev = eval_mask(m, Ah)
        if ev is None:
            ev = dict(n=0, hits=0, hit=None, games=0, game_hits=0, game_hit=None,
                      dates=0, date_allwon=0, p097=1.0, p080=1.0, folds={})
        v = verdict_for(rec['target'], ev)
        hold_rows.append(dict(
            target=rec['target'], family=rec['family'], rule=rec['rule'],
            discovery=rec['discovery'],
            holdout=dict(n=ev['n'], hits=ev['hits'], hit=ev['hit'], games=ev['games'],
                         game_hits=ev['game_hits'], game_hit=ev['game_hit'],
                         dates=ev['dates'],
                         wilson_lb_state=wilson_lb(ev['hits'], ev['n']),
                         wilson_lb_game=wilson_lb(ev['game_hits'], ev['games'])),
            verdict=v,
        ))
    vc = collections.Counter(x['verdict'] for x in hold_rows)
    hc = collections.Counter(
        (t['target'], x['verdict']) for t in hold_rows for x in [t])
    print('HOLDOUT verdicts:', dict(vc))
    print('HOLDOUT by target:', {f'{k[0]}:{k[1]}': v for k, v in hc.items()})
    with open(f'{RES}/refill1_holdout_results.json', 'w') as fh:
        json.dump(dict(
            holdout_dates=Ah['dates_sorted'],
            holdout_events=sorted(set(Ah['event_id'].tolist())),
            holdout_games=len(set(Ah['event_id'].tolist())),
            holdout_states=int(Ah['n']),
            verdicts=dict(vc),
            rules=hold_rows,
        ), fh, indent=1, default=str)

    # ============ RED-TEAM OF PRIOR 1,084-VARIANT GRID ============
    prior_scan = json.load(open(f'{PRIOR_DIR}/results/state_rule_scan_discovery.json'))
    prior_frozen = json.load(open(f'{PRIOR_DIR}/results/frozen_rules.json'))
    red = []
    for r in prior_scan:
        scope = r['scope']
        M = int(r['margin_min'])
        if scope == 'GAME':
            m = (A['abs_margin'] >= 1) & (A['abs_margin'] >= M)
        else:
            base, clock = scope_mask(A, scope)
            ccol = r['clock_col']
            sec_max = r['sec_max']
            clock_arr = A['period_clock'] if ccol == 'period_clock' else (
                A['reg_clock'] if ccol == 'reg_clock' else A['rem_half'])
            clock_ok = np.ones(A['n'], bool) if sec_max is None else (clock_arr <= float(sec_max))
            m = base & (A['abs_margin'] >= M) & clock_ok
        ev = eval_mask(m, A)
        if ev is None:
            continue
        red.append(dict(rule=r['rule'], scope=scope, margin_min=M,
                        n=ev['n'], hit=ev['hit'], games=ev['games'], game_hit=ev['game_hit'],
                        dates=ev['dates'], date_allwon=ev['date_allwon'],
                        p097_corr=ev['p097'], p080_corr=ev['p080'],
                        prior_p097=r.get('p097'), prior_q097=r.get('q097'),
                        prior_bh97=r.get('bh_pass97'), prior_bonf97=r.get('bonf_pass97'),
                        prior_p080=r.get('p080'), prior_bh80=r.get('bh_pass80'),
                        prior_bonf80=r.get('bonf_pass80'),
                        prior_p_game97=r.get('p_game97'), prior_p_date97=r.get('p_date97')))
    p97c = np.array([x['p097_corr'] for x in red])
    p80c = np.array([x['p080_corr'] for x in red])
    q97c = bh(p97c)
    q80c = bh(p80c)
    mred = len(red)
    for i, x in enumerate(red):
        x['q097_corr'] = float(q97c[i])
        x['q080_corr'] = float(q80c[i])
        x['bh97_corr'] = bool(q97c[i] <= 0.10)
        x['bonf97_corr'] = bool(p97c[i] <= 0.10 / mred)
        x['bh80_corr'] = bool(q80c[i] <= 0.10)
        x['bonf80_corr'] = bool(p80c[i] <= 0.10 / mred)
    prior_bh97 = int(sum(x['prior_bh97'] for x in red))
    prior_bonf97 = int(sum(x['prior_bonf97'] for x in red))
    prior_bh80 = int(sum(x['prior_bh80'] for x in red))
    prior_bonf80 = int(sum(x['prior_bonf80'] for x in red))
    corr_bh97 = int(sum(x['bh97_corr'] for x in red))
    corr_bonf97 = int(sum(x['bonf97_corr'] for x in red))
    corr_bh80 = int(sum(x['bh80_corr'] for x in red))
    corr_bonf80 = int(sum(x['bonf80_corr'] for x in red))
    bug_zero_game = int(sum(1 for x in red if x['prior_p_game97'] == 0.0 and x['game_hit'] == 1.0))
    allwin_games = int(sum(1 for x in red if x['game_hit'] == 1.0))
    print('RED-TEAM prior grid n=', mred,
          'claimed BH97', prior_bh97, '-> corrected', corr_bh97,
          '| Bonf97', prior_bonf97, '->', corr_bonf97,
          '| BH80', prior_bh80, '->', corr_bh80,
          '| Bonf80', prior_bonf80, '->', corr_bonf80)
    print('prior p_game97==0 with game_hit==1:', bug_zero_game, '/', allwin_games, 'all-win variants')

    # LOO jackknife for prior frozen rules
    prior_fr = prior_frozen['rules_97'] + prior_frozen['rules_band']
    loo = []
    frozen_rule_objs = {}
    for fr in prior_fr:
        scope = fr['scope']; M = int(fr['margin_min'])
        if scope == 'GAME':
            m = A['abs_margin'] >= M
        else:
            base, clock = scope_mask(A, scope)
            ccol = fr['clock_col']; sec_max = fr['sec_max']
            clock_arr = A['period_clock'] if ccol == 'period_clock' else (
                A['reg_clock'] if ccol == 'reg_clock' else A['rem_half'])
            clock_ok = np.ones(A['n'], bool) if sec_max is None else (clock_arr <= float(sec_max))
            m = base & (A['abs_margin'] >= M) & clock_ok
        idx = np.flatnonzero(m)
        ev = A['event_code'][idx]
        y = A['y'][idx]
        games_l = np.unique(ev)
        lohits = []
        for g in games_l:
            keep = ev != g
            if keep.sum() == 0:
                continue
            lohits.append(float(y[keep].mean()))
        # game-entry first
        _, fp = np.unique(ev, return_index=True)
        fi = idx[np.sort(fp)]
        g_y = A['y'][fi]
        g_ev = A['event_code'][fi]
        loo_games = []
        for g in np.unique(g_ev):
            keep = g_ev != g
            if keep.sum() == 0:
                continue
            loo_games.append(float(g_y[keep].mean()))
        loo.append(dict(
            family=fr.get('family', '?'), rule=fr['rule'], n=int(len(idx)),
            games=int(len(games_l)), hit=fr.get('hit'),
            loo_min_state_hit=(min(lohits) if lohits else None),
            loo_min_game_hit=(min(loo_games) if loo_games else None),
            cp95_game_lb=cp_lb(int(g_y.sum()), int(len(g_y))),
            cp95_state_lb=cp_lb(int(y.sum()), int(len(y))),
            espn_leader_wp_mean=(float(np.nanmean(A['leader_wp'][idx]))
                                 if len(idx) and np.isfinite(A['leader_wp'][idx]).any() else None),
        ))
    need_n_97 = math.ceil(math.log(0.05) / math.log(0.97))
    print('LOO prior frozen rules:', len(loo), '| games needed for 95% LB>=0.97 at 0 losses:', need_n_97)

    # top red-team rows (worst corrected vs prior) for report
    red_sorted = sorted(red, key=lambda x: (x['p097_corr']))
    top_corr = [dict(rule=x['rule'], n=x['n'], hit=x['hit'], games=x['games'],
                     game_hit=x['game_hit'], dates=x['dates'],
                     prior_p097=x['prior_p097'], prior_q097=x['prior_q097'],
                     p097_corr=x['p097_corr'], q097_corr=x['q097_corr'],
                     p080_corr=x['p080_corr'], q080_corr=x['q080_corr'])
                for x in red_sorted[:5]]
    with open(f'{RES}/refill1_redteam.json', 'w') as fh:
        json.dump(dict(
            prior_grid_variants=mred,
            prior_claimed=dict(bh97=prior_bh97, bonf97=prior_bonf97,
                               bh80=prior_bh80, bonf80=prior_bonf80),
            corrected_conservative=dict(bh97=corr_bh97, bonf97=corr_bonf97,
                                        bh80=corr_bh80, bonf80=corr_bonf80,
                                        min_p097_corr=float(p97c.min()),
                                        min_p080_corr=float(p80c.min())),
            bug_zero_game_p_count=bug_zero_game,
            allwin_variants=allwin_games,
            p_null_note=('Corrected conservative p = max(exact binomial on states, exact binomial '
                         'on game-entry first states, and one-sided date-cluster z-test using null '
                         'variance p0(1-p0)/G). Prior cluster test used residual variance around the '
                         'observed mean and returned 0 for every all-win variant.'),
            games_needed_97_95lb=need_n_97,
            top5_by_corrected_p097=top_corr,
            prior_frozen_loo=loo,
            grid_details=red,
        ), fh, indent=1, default=str)

    # ============ SCAN SUMMARY + LEDGER ============
    fam_summary = {}
    for fam in sorted(fam_counts):
        sub = [r for r in rules_out if r['family'] == fam]
        fam_summary[fam] = dict(
            non_empty=len(sub), empty=None,
            hit_ge_0p97=int(sum(1 for r in sub if r['hit'] >= 0.97)),
            elig97=int(sum(1 for r in sub if r['elig97'])),
            band_ge0p80_lt0p95=int(sum(1 for r in sub if 0.80 <= r['hit'] < 0.95)),
            bh97=int(sum(1 for r in sub if r['bh_pass97'])),
            bh80=int(sum(1 for r in sub if r['bh_pass80'])),
            frozen=int(sum(1 for x in frozen_list if x['family'] == fam)),
            best_hit=round(max(r['hit'] for r in sub), 6) if sub else None,
            max_games=int(max(r['games'] for r in sub)) if sub else None,
        )
    # non-frozen top discovery rows for report
    top_near = sorted([r for r in rules_out if r['hit'] >= 0.97 and r['games'] >= 8],
                      key=lambda r: (-r['games'], -r['n']))[:10]
    top_band = sorted([r for r in rules_out if 0.80 <= r['hit'] < 0.95 and r['n'] >= 50],
                      key=lambda r: (-r['n'], -r['games']))[:10]
    with open(f'{RES}/refill1_scan_summary.json', 'w') as fh:
        json.dump(dict(
            parameterizations=len(specs), non_empty=mcount, empty=len(specs) - mcount,
            discovery_states=int(A['n']),
            discovery_events=int(len(np.unique(A['event_code']))),
            discovery_dates=A['dates_sorted'],
            folds={'F1': '<=2026-12-14', 'F2': '2026-12-15..2026-12-26', 'F3': '>=2026-12-27'},
            bh_pass=dict(h97=int(sum(r['bh_pass97'] for r in rules_out)),
                         h80=int(sum(r['bh_pass80'] for r in rules_out)),
                         bonf97=int(sum(r['bonf_pass97'] for r in rules_out)),
                         bonf80=int(sum(r['bonf_pass80'] for r in rules_out))),
            eligible=dict(near97=int(sum(r['elig97'] for r in rules_out)),
                          band80=int(sum(r['elig_band'] for r in rules_out))),
            frozen_counts=dict(collections.Counter(x['target'] for x in frozen_list)),
            families=fam_summary,
            top_near97=[dict(rule=r['rule'], family=r['family'], n=r['n'], hit=r['hit'],
                             games=r['games'], game_hit=r['game_hit'], dates=r['dates'],
                             p097=r['p097'], q097=r['q097'], bh_pass97=r['bh_pass97'],
                             bonf_pass97=r['bonf_pass97'], frozen=bool(r['rule'] in frozen_map))
                        for r in top_near],
            top_band=[dict(rule=r['rule'], family=r['family'], n=r['n'], hit=r['hit'],
                           games=r['games'], game_hit=r['game_hit'], dates=r['dates'],
                           p080=r['p080'], q080=r['q080'], frozen=bool(r['rule'] in frozen_map))
                      for r in top_band],
        ), fh, indent=1, default=str)

    frozen_rules_set = set(frozen_map.keys())
    with open(f'{RES}/refill1_variant_ledger.jsonl', 'w') as fh:
        for r in rules_out:
            spec = {k: r[k] for k in ['family', 'rule', 'kind', 'scope', 'T', 'lo', 'hi',
                                      'M', 'gate', 'gate_col', 'gate_op', 'gate_val', 'thr']
                    if k in r}
            fh.write(json.dumps(dict(
                variant_id='refill1::' + r['rule'], family=r['family'], sport='NFL',
                spec=spec, n=r['n'], hits=r['hits'], hit=r['hit'],
                games=r['games'], game_hits=r['game_hits'], game_hit=r['game_hit'],
                dates=r['dates'], date_allwon=r['date_allwon'],
                p097=r['p097'], q097=r['q097'], bh_pass97=r['bh_pass97'],
                bonf_pass97=r['bonf_pass97'],
                p080=r['p080'], q080=r['q080'], bh_pass80=r['bh_pass80'],
                bonf_pass80=r['bonf_pass80'],
                elig97=r['elig97'], elig_band=r['elig_band'],
                frozen_for_holdout=bool(r['rule'] in frozen_rules_set),
                folds=r['folds'],
            ), default=str) + '\n')
    print('wrote results:', sorted(os.listdir(RES)))

    # append one summary record to shared multiple-testing ledger
    rec = dict(
        recorded_pt=datetime.now().strftime('%Y-%m-%d %H:%M'),
        lane='freebuff', key='GB200-029_refill1:NFL_E_live_state',
        theme='E_live_state', sport='NFL',
        variants_tested=mcount, parameterizations=len(specs),
        price_variants=0,
        bh_pass_state_097=int(sum(r['bh_pass97'] for r in rules_out)),
        bh_pass_state_080=int(sum(r['bh_pass80'] for r in rules_out)),
        prior_grid_bh97_claimed=prior_bh97, prior_grid_bh97_corrected=corr_bh97,
        frozen_rules=len(frozen_list),
        verdicts=dict(vc),
        holdout_dates=Ah['dates_sorted'],
        holdout_games=len(set(Ah['event_id'].tolist())),
        holdout_states=int(Ah['n']),
        live_leader_quotes=0,
        research_only=True,
    )
    with open(SHARED_LEDGER, 'a') as fh:
        fh.write(json.dumps(rec, default=str) + '\n')
    print('appended shared ledger summary')


if __name__ == '__main__':
    main()
