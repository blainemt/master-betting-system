#!/usr/bin/env python3
"""GB200-005 (E_live_state, NBA) consolidated recheck.

- Inputs are derived research extracts (read-only):
  research/freebuff_runs/gb200_005_opencode_work/inputs/{states_discovery,quotes_discovery,
      holdout_states,holdout_quotes}.parquet  (built from live_states_preholdout.jsonl and
      research/live_game/capture/2026-12-28.jsonl, 2026-12-29.jsonl; ET slate dates).
  research/live_game/forward/dec28_2026-12-28/dec28_rows_ml.jsonl.gz
  research/live_game/forward/dec29_2026-12-29/dec29_rows_ml.jsonl.gz  (holdout live asks)
  research/gb200_zero_miss/inputs/real_distinct_legs.parquet (real leg context only)
- Time semantics used here (verified from raw feed): `sec` = total game seconds remaining
  (Q1 2160-2880, Q2 1440-2160, Q3 720-1440, Q4 0-720, OT <300); `psec` = seconds remaining
  in the current period. Rules:
    Q1..Q4: period==p & psec<=T & lead>=M
    OT:     period>=5 & psec<=T & lead>=M
    Q4_OT:  period>=4 & psec<=T & lead>=M
    REG_LAST: period<=4 & sec<=T & lead>=M
    LATE_Q3Q4: period in (3,4) & sec<=T & lead>=M
- Discovery = ET slate_date < 2026-12-28; holdout = >= 2026-12-28 (scored once, frozen rules).
- Unit of state analysis = game-entry (first snapshot per game where rule triggers).
- All variants logged; BH q=0.10 + Bonferroni within family.
- Research only: no bets, no DB writes.
"""
import json, math, gzip, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binom, norm

BASE = Path('/workspace/master-betting')
RUN = BASE / 'research/freebuff_runs'
INP = RUN / 'gb200_005_opencode_work/inputs'
OUTPFX = RUN / 'gb200_005_final'

# ---------------- helpers ----------------
def wilson_lo(k, n, z=1.959964):
    if n == 0:
        return float('nan')
    p = k / n
    den = 1 + z * z / n
    cen = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, cen - half)

def cluster_p(vals, codes, G, p0=0.0):
    n = len(vals)
    if n == 0 or G < 2:
        return 1.0
    mean = float(np.mean(vals))
    resid = np.asarray(vals, dtype=float) - p0
    sums = np.bincount(codes, weights=resid, minlength=G)
    var = (G / max(G - 1, 1)) * float(np.sum(sums * sums)) / (n * n)
    if var <= 1e-18:
        z = 0.0 if abs(mean - p0) < 1e-18 else math.copysign(1e9, mean - p0)
    else:
        z = (mean - p0) / math.sqrt(var)
    return float(norm.sf(z)) if z > -8 else 1.0

def bh_adjust(pvals, q=0.10):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([], dtype=bool)
    order = np.argsort(p)
    qq = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        prev = min(prev, p[order[i]] * m / (i + 1))
        qq[order[i]] = min(prev, 1.0)
    ok = p[order] <= q * (np.arange(1, m + 1) / m)
    k = int(np.max(np.where(ok)[0]) + 1) if ok.any() else 0
    rej = np.zeros(m, dtype=bool)
    rej[order[:k]] = True
    return qq, rej

def make_grid():
    T8 = [30, 60, 120, 180, 300, 420, 600, 720]
    T5 = [30, 60, 120, 180, 300]
    T12 = [30, 60, 120, 180, 300, 420, 600, 720, 900, 1080, 1200, 1440]
    T8b = [300, 420, 600, 720, 900, 1080, 1200, 1440]
    Ms = [1, 3, 5, 8, 10, 12, 15, 18, 20, 25, 30]
    rules = []
    vid = 0
    def add(scope, T, M, rule):
        nonlocal vid
        vid += 1
        rules.append(dict(vid=f'S{vid:04d}', scope=scope, T=int(T), M=int(M), rule=rule))
    for p in [1, 2, 3, 4]:
        for T in T8:
            for M in Ms:
                add(f'P{p}', T, M, f'Q{p} clock<={T}s & lead>={M}')
    for T in T5:
        for M in Ms:
            add('P5', T, M, f'OT clock<={T}s & lead>={M}')
    for T in T8:
        for M in Ms:
            add('Q4_OT', T, M, f'(Q4 or OT) clock<={T}s & lead>={M}')
    for T in T12:
        for M in Ms:
            add('REG_LAST', T, M, f'reg last {T}s (period<=4) & lead>={M}')
    for T in T8b:
        for M in Ms:
            add('LATE_Q3Q4', T, M, f'reg last {T}s (period 3-4) & lead>={M}')
    return rules

def mask_for(df, r):
    sc = r['scope']
    if sc in ('P1', 'P2', 'P3', 'P4'):
        p = int(sc[1])
        return ((df['period'].values == p) & (df['psec'].values <= r['T']) &
                (df['margin'].values >= r['M']))
    if sc == 'P5':
        return ((df['period'].values >= 5) & (df['psec'].values <= r['T']) &
                (df['margin'].values >= r['M']))
    if sc == 'Q4_OT':
        return ((df['period'].values >= 4) & (df['psec'].values <= r['T']) &
                (df['margin'].values >= r['M']))
    if sc == 'REG_LAST':
        return ((df['period'].values <= 4) & (df['sec'].values <= r['T']) &
                (df['margin'].values >= r['M']))
    if sc == 'LATE_Q3Q4':
        return (np.isin(df['period'].values, [3, 4]) & (df['sec'].values <= r['T']) &
                (df['margin'].values >= r['M']))
    raise ValueError(sc)

def game_entry(df, mask):
    sub = df.loc[mask, ['event_id', 'ts', 'leader_won', 'slate_date']].sort_values(['event_id', 'ts'])
    first = sub.groupby('event_id', as_index=False).first()
    return first

def fold_stats(ent, folds=('F1', 'F2', 'F3')):
    out = {}
    for f in folds:
        s = ent[ent['slate_date'].map(fold_of_date) == f] if 'slate_date' in ent else ent
        n = len(s)
        out[f'{f}_n'] = int(n)
        out[f'{f}_hit'] = float(s['leader_won'].mean()) if n else float('nan')
    return out

# ---------------- load states ----------------
disc = pd.read_parquet(INP / 'states_discovery.parquet')
hold = pd.read_parquet(INP / 'holdout_states.parquet')
for c in ['event_id']:
    disc[c] = disc[c].astype(str)
    hold[c] = hold[c].astype(str)
disc['ts'] = pd.to_datetime(disc['ts'], utc=True)
hold['ts'] = pd.to_datetime(hold['ts'], utc=True)
disc['period'] = disc['period'].astype(int)
hold['period'] = hold['period'].astype(int)
dates_sorted = sorted(disc['slate_date'].unique())
k = len(dates_sorted)
b1, b2 = k // 3, (2 * k) // 3
fold_of_date = {d: ('F1' if i < b1 else ('F2' if i < b2 else 'F3'))
                for i, d in enumerate(dates_sorted)}
disc['fold'] = disc['slate_date'].map(fold_of_date)
hold['fold'] = 'HOLD'

print('=== STATES ===')
print('discovery rows', len(disc), 'games', disc.event_id.nunique(), 'dates', disc.slate_date.nunique(),
      'periods', disc.period.value_counts().to_dict())
print('holdout rows', len(hold), 'games', hold.event_id.nunique(), 'dates', sorted(hold.slate_date.unique()),
      'periods', hold.period.value_counts().to_dict())
print('discovery leader_won snapshot rate', round(float(disc.leader_won.mean()), 4))
print('holdout leader_won snapshot rate', round(float(hold.leader_won.mean()), 4))

# ---------------- quote panels ----------------
qdisc = pd.read_parquet(INP / 'quotes_discovery.parquet')
qdisc['event_id'] = qdisc['event_id'].astype(str)
qdisc['ts'] = pd.to_datetime(qdisc['ts'], utc=True)
qdisc['period'] = qdisc['period'].astype(int)
qdisc['fold'] = qdisc['slate_date'].map(fold_of_date)

def build_quotes(files, states):
    recs = []
    for p in files:
        with gzip.open(p, 'rt') as f:
            for line in f:
                if not line.strip():
                    continue
                o = json.loads(line)
                if o.get('market') != 'ML':
                    continue
                recs.append((str(o['event_id']), o['ts'], o['selection'], o['side'],
                             o.get('ask'), o.get('y'), o.get('model')))
    pr = pd.DataFrame(recs, columns=['event_id', 'ts', 'selection', 'side', 'ask', 'y', 'model'])
    pr['ts'] = pd.to_datetime(pr['ts'], utc=True)
    out = []
    for (e, ts, sel), g in pr.groupby(['event_id', 'ts', 'selection']):
        yes = g[g.side == 'YES']
        no = g[g.side == 'NO']
        if len(yes) == 0 or len(no) == 0:
            continue
        y = yes.iloc[0]
        n = no.iloc[0]
        if pd.isna(y['ask']) or pd.isna(n['ask']):
            continue
        out.append(dict(event_id=e, ts=ts, selection=sel, ask_yes=float(y['ask']),
                        ask_no=float(n['ask']), spread=float(y['ask']) + float(n['ask']) - 1.0,
                        y_yes=int(y['y']), model_yes=float(y['model'])))
    q = pd.DataFrame(out)
    st = states.sort_values('ts')[['event_id', 'ts', 'slate_date', 'period', 'sec', 'psec',
                                    'margin', 'margin_home', 'leader', 'leader_won',
                                    'final_margin', 'home', 'away']].copy()
    st = st.rename(columns={'ts': 'state_ts'})
    pieces = []
    for sel in ['home', 'away']:
        qs = q[q.selection == sel].sort_values('ts')
        m = pd.merge_asof(qs, st.sort_values('state_ts'), left_on='ts', right_on='state_ts',
                          by='event_id', direction='backward', tolerance=pd.Timedelta('120s'))
        m['sel_leader'] = (m['leader'] == sel)
        pieces.append(m)
    j = pd.concat(pieces, ignore_index=True)
    j = j[j['sel_leader'] & j['state_ts'].notna()].copy()
    j['age_state_s'] = (j['ts'] - j['state_ts']).dt.total_seconds()
    return j, len(pr)

qhold_files = [BASE / 'research/live_game/forward/dec28_2026-12-28/dec28_rows_ml.jsonl.gz',
               BASE / 'research/live_game/forward/dec29_2026-12-29/dec29_rows_ml.jsonl.gz']
qhold, n_hold_pr = build_quotes(qhold_files, hold)
hold_quotes_old = pd.read_parquet(INP / 'holdout_quotes.parquet')

print('\n=== QUOTES ===')
print('disc quotes', len(qdisc), 'games', qdisc.event_id.nunique(), 'dates', qdisc.slate_date.nunique(),
      'mismatch', int((qdisc.y_yes != qdisc.leader_won).sum()),
      'spread_max', round(float(qdisc.spread.max()), 4),
      'dates', sorted(qdisc.slate_date.unique()))
print('hold raw ML rows', n_hold_pr, 'matched leader quotes', len(qhold),
      'games', qhold.event_id.nunique(), 'dates', sorted(qhold.slate_date.unique().astype(str)),
      'mismatch', int((qhold.y_yes != qhold.leader_won).sum()),
      'spread_max', round(float(qhold.spread.max()), 4))
print('prior dec28-only holdout_quotes', len(hold_quotes_old), 'games', hold_quotes_old.event_id.nunique(),
      'dates', sorted(hold_quotes_old.slate_date.astype(str).unique()))

# ---------------- baseline diagnostics ----------------
def p4_baseline(st, label):
    e4 = st[st.period == 4].sort_values(['event_id', 'ts']).groupby('event_id', as_index=False).first()
    print(f'P4 baseline {label}: games={len(e4)} hit={e4.leader_won.mean():.4f} ({int(e4.leader_won.sum())}/{len(e4)})')
    out = []
    for lo, hi, name in [(1, 4, '1-4'), (5, 7, '5-7'), (8, 9, '8-9'), (10, 14, '10-14'),
                         (15, 19, '15-19'), (20, 10**9, '20+')]:
        s = e4[(e4.margin >= lo) & (e4.margin <= hi)]
        out.append((name, len(s), int(s.leader_won.sum()),
                    round(float(s.leader_won.mean()), 4) if len(s) else None))
    print('  by margin at P4 entry:', out)
    return e4

print('\n=== BASELINE ===')
e4d = p4_baseline(disc, 'discovery')
e4h = p4_baseline(hold, 'holdout')

# ---------------- rule grid ----------------
rules = make_grid()
print('\n=== GRID ===', len(rules), 'rules')

# precompute factorized codes
dg_codes = pd.factorize(disc['event_id'])[0]
dg_G = int(dg_codes.max() + 1)
dd_codes = pd.factorize(disc['slate_date'])[0]
dd_G = int(dd_codes.max() + 1)
dq_g_codes = pd.factorize(qdisc['event_id'])[0]
dq_g_G = int(dq_g_codes.max() + 1)
dq_d_codes = pd.factorize(qdisc['slate_date'])[0]
dq_d_G = int(dq_d_codes.max() + 1)

rows = []
for r in rules:
    m = mask_for(disc, r)
    n_snap = int(m.sum())
    hit_snap = float(disc.loc[m, 'leader_won'].mean()) if n_snap else float('nan')
    ent = game_entry(disc, m)
    n = len(ent)
    k_hits = int(ent['leader_won'].sum()) if n else 0
    hit = k_hits / n if n else float('nan')
    dates = int(disc.loc[m, 'slate_date'].nunique()) if n_snap else 0
    if n:
        p90_binom = float(binom.sf(k_hits - 1, n, 0.90))
        p80_binom = float(binom.sf(k_hits - 1, n, 0.80))
        y = ent['leader_won'].values.astype(float)
        ent_codes_g = pd.factorize(ent['event_id'])[0]
        ent_codes_d = pd.factorize(ent['slate_date'])[0]
        p90_game = cluster_p(y, ent_codes_g, int(ent_codes_g.max() + 1), 0.90)
        p90_date = cluster_p(y, ent_codes_d, int(ent_codes_d.max() + 1), 0.90)
        p80_game = cluster_p(y, ent_codes_g, int(ent_codes_g.max() + 1), 0.80)
        p80_date = cluster_p(y, ent_codes_d, int(ent_codes_d.max() + 1), 0.80)
        p90_cons = max(p90_binom, p90_game, p90_date)
        p80_cons = max(p80_binom, p80_game, p80_date)
        wlo = wilson_lo(k_hits, n)
        fs = {}
        for f in ['F1', 'F2', 'F3']:
            sf = ent[ent['slate_date'].map(fold_of_date) == f]
            fs[f'{f}_n'] = int(len(sf))
            fs[f'{f}_hit'] = float(sf['leader_won'].mean()) if len(sf) else float('nan')
    else:
        p90_binom = p80_binom = p90_game = p90_date = p80_game = p80_date = 1.0
        p90_cons = p80_cons = 1.0
        wlo = float('nan')
        fs = {f'{f}_{k}': (0 if k == 'n' else float('nan'))
              for f in ['F1', 'F2', 'F3'] for k in ('n', 'hit')}
    # price variants on discovery matched quotes
    mq = mask_for(qdisc, r)
    nq = int(mq.sum())
    if nq:
        qy = qdisc.loc[mq, 'leader_won'].values.astype(float)
        qa = qdisc.loc[mq, 'ask_yes'].values.astype(float)
        qhit = float(qy.mean())
        qask = float(qa.mean())
        qedge = qhit - qask
        qgames = int(qdisc.loc[mq, 'event_id'].nunique())
        qdates = int(qdisc.loc[mq, 'slate_date'].nunique())
        qg_codes = pd.factorize(qdisc.loc[mq, 'event_id'])[0]
        qd_codes = pd.factorize(qdisc.loc[mq, 'slate_date'])[0]
        pe_game = cluster_p(qy - qa, qg_codes, int(qg_codes.max() + 1), 0.0)
        pe_date = cluster_p(qy - qa, qd_codes, int(qd_codes.max() + 1), 0.0)
        pe_cons = max(pe_game, pe_date)
        qfs = {}
        for f in ['F1', 'F2', 'F3']:
            sm = mq & (qdisc['slate_date'].map(fold_of_date).values == f)
            qfs[f'{f}_n'] = int(sm.sum())
            qfs[f'{f}_hit'] = float(qdisc.loc[sm, 'leader_won'].mean()) if sm.any() else float('nan')
            qfs[f'{f}_ask'] = float(qdisc.loc[sm, 'ask_yes'].mean()) if sm.any() else float('nan')
    else:
        qhit = qask = qedge = float('nan')
        qgames = qdates = 0
        pe_cons = 1.0
        qfs = {f'{f}_{k}': (0 if k == 'n' else float('nan'))
               for f in ['F1', 'F2', 'F3'] for k in ('n', 'hit', 'ask')}
    # price band [0.80,0.95]
    mqb = mq & (qdisc['ask_yes'].values >= 0.80) & (qdisc['ask_yes'].values <= 0.95)
    nb = int(mqb.sum())
    if nb:
        by = qdisc.loc[mqb, 'leader_won'].values.astype(float)
        ba = qdisc.loc[mqb, 'ask_yes'].values.astype(float)
        bhit = float(by.mean()); bask = float(ba.mean()); bedge = bhit - bask
        bgames = int(qdisc.loc[mqb, 'event_id'].nunique())
        bdates = int(qdisc.loc[mqb, 'slate_date'].nunique())
        bg_codes = pd.factorize(qdisc.loc[mqb, 'event_id'])[0]
        bd_codes = pd.factorize(qdisc.loc[mqb, 'slate_date'])[0]
        be_cons = max(cluster_p(by - ba, bg_codes, int(bg_codes.max() + 1), 0.0),
                      cluster_p(by - ba, bd_codes, int(bd_codes.max() + 1), 0.0))
        bfs = {}
        for f in ['F1', 'F2', 'F3']:
            sm = mqb & (qdisc['slate_date'].map(fold_of_date).values == f)
            bfs[f'{f}_n'] = int(sm.sum())
            bfs[f'{f}_hit'] = float(qdisc.loc[sm, 'leader_won'].mean()) if sm.any() else float('nan')
            bfs[f'{f}_ask'] = float(qdisc.loc[sm, 'ask_yes'].mean()) if sm.any() else float('nan')
    else:
        bhit = bask = bedge = float('nan')
        bgames = bdates = 0
        be_cons = 1.0
        bfs = {f'{f}_{k}': (0 if k == 'n' else float('nan'))
               for f in ['F1', 'F2', 'F3'] for k in ('n', 'hit', 'ask')}
    rows.append(dict(
        vid=r['vid'], scope=r['scope'], T=r['T'], M=r['M'], rule=r['rule'],
        disc_snap_n=n_snap, disc_snap_hit=hit_snap,
        disc_n=n, disc_hits=k_hits, disc_hit=hit, disc_wilson_lo=wlo, disc_dates=dates,
        p90_binom=p90_binom, p90_cons=p90_cons, p80_binom=p80_binom, p80_cons=p80_cons,
        **fs,
        price_all_n=nq, price_all_games=qgames, price_all_dates=qdates,
        price_all_hit=qhit, price_all_ask=qask, price_all_edge=qedge,
        price_all_p_edge_cons=pe_cons, **{f'price_all_{kk}': v for kk, v in qfs.items()},
        price_band_n=nb, price_band_games=bgames, price_band_dates=bdates,
        price_band_hit=bhit, price_band_ask=bask, price_band_edge=bedge,
        price_band_p_edge_cons=be_cons, **{f'price_band_{kk}': v for kk, v in bfs.items()},
        entry_games=','.join(sorted(ent['event_id'].astype(str).unique())) if n else '',
    ))

led = pd.DataFrame(rows)

# families with BH / Bonferroni
family_defs = {
    'state_p90': ('p90_cons', 0.90),
    'state_p80': ('p80_cons', 0.80),
    'price_all': ('price_all_p_edge_cons', 0.0),
    'price_band': ('price_band_p_edge_cons', 0.0),
}
led['bh_q_cons'] = np.nan
led['bh_pass'] = False
led['bonf_pass'] = False
for fam, (pcol, p0) in family_defs.items():
    pv = led[pcol].fillna(1.0).values
    qq, rej = bh_adjust(pv, q=0.10)
    led[f'{fam}_bh_q'] = qq
    led[f'{fam}_bh_pass'] = rej
    led[f'{fam}_bonf_pass'] = pv <= 0.10 / len(led)

# freeze (discovery-only), before touching holdout
def fold_ok_nearlock(row):
    ok = []
    for f in ['F1', 'F2', 'F3']:
        if row[f'{f}_n'] >= 5:
            ok.append(row[f'{f}_hit'] >= 0.90)
    return len(ok) >= 2 and all(ok)

def fold_ok_band(row):
    ok = []
    for f in ['F1', 'F2', 'F3']:
        if row[f'{f}_n'] >= 10:
            ok.append((row[f'{f}_n'], row[f'{f}_hit']))
    if len(ok) < 2:
        return False
    return (sum(1 for _, h in ok if h >= 0.80) >= 2 and all(h >= 0.70 for _, h in ok))

freeze = []
for _, row in led.iterrows():
    tier = None
    if (row['disc_n'] >= 25 and row['disc_hit'] >= 0.97 and row['disc_dates'] >= 5 and
            row['state_p90_bh_pass'] and fold_ok_nearlock(row)):
        tier = 'nearlock97'
    elif (row['disc_n'] >= 40 and 0.80 <= row['disc_hit'] <= 0.95 and row['disc_dates'] >= 8 and
          row['state_p80_bh_pass'] and fold_ok_band(row)):
        tier = 'band80'
    if tier:
        mask_hash = hashlib.sha256(row['entry_games'].encode()).hexdigest()[:12]
        freeze.append({**row.to_dict(), 'tier': tier, 'mask_hash': mask_hash})

frozen = pd.DataFrame(freeze)
# unique by (tier, mask_hash) and also collapse exact masks across tiers? keep per tier
frozen_u = frozen.sort_values(['disc_n', 'disc_hit'], ascending=[False, False]).drop_duplicates(['tier', 'mask_hash'])
print('\n=== FROZEN (discovery-only) ===')
print('frozen parameterizations', len(frozen), 'unique masks by tier',
      frozen_u.groupby('tier').size().to_dict())
# save frozen list BEFORE holdout scoring
freeze_out = {k: v for k, v in {
    'generated': 'discovery-only; holdout not used for selection',
    'grid_rules': len(rules),
    'state_p90_bh_pass': int(led['state_p90_bh_pass'].sum()),
    'state_p80_bh_pass': int(led['state_p80_bh_pass'].sum()),
    'state_p90_bonf_pass': int(led['state_p90_bonf_pass'].sum()),
    'state_p80_bonf_pass': int(led['state_p80_bonf_pass'].sum()),
    'price_all_bh_pass': int(led['price_all_bh_pass'].sum()),
    'price_band_bh_pass': int(led['price_band_bh_pass'].sum()),
    'price_all_bonf_pass': int(led['price_all_bonf_pass'].sum()),
    'price_band_bonf_pass': int(led['price_band_bonf_pass'].sum()),
}.items()}
with open(f'{OUTPFX}_frozen_summary.json', 'w') as f:
    json.dump(freeze_out, f, indent=1)

# score frozen rules ONCE on holdout
hq_g_codes = pd.factorize(qhold['event_id'])[0]
hq_G = int(hq_g_codes.max() + 1)
hq_d_codes = pd.factorize(qhold['slate_date'])[0]
hq_D = int(hq_d_codes.max() + 1)

scored = []
for _, fr in frozen_u.iterrows():
    r = dict(scope=fr['scope'], T=fr['T'], M=fr['M'])
    hm = mask_for(hold, r)
    ent = game_entry(hold, hm)
    hn = len(ent)
    hh = int(ent['leader_won'].sum()) if hn else 0
    hhit = hh / hn if hn else float('nan')
    hwil = wilson_lo(hh, hn)
    hsnap_n = int(hm.sum())
    hsnap_hit = float(hold.loc[hm, 'leader_won'].mean()) if hsnap_n else float('nan')
    hdates = int(hold.loc[hm, 'slate_date'].nunique()) if hsnap_n else 0
    if fr['tier'] == 'nearlock97':
        verdict = ('CONFIRMED' if (hn >= 10 and hhit >= 0.97) else
                   ('NOT CONFIRMED' if hn >= 10 else 'INCONCLUSIVE'))
    else:
        verdict = ('CONFIRMED' if (hn >= 10 and hhit >= 0.80) else
                   ('NOT CONFIRMED' if hn >= 10 else 'INCONCLUSIVE'))
    # holdout price
    qm = mask_for(qhold, r)
    hqn = int(qm.sum())
    if hqn:
        hqy = qhold.loc[qm, 'leader_won'].values.astype(float)
        hqa = qhold.loc[qm, 'ask_yes'].values.astype(float)
        hqhit = float(hqy.mean()); hqask = float(hqa.mean()); hqedge = hqhit - hqask
        hq_g = pd.factorize(qhold.loc[qm, 'event_id'])[0]
        hq_d = pd.factorize(qhold.loc[qm, 'slate_date'])[0]
        hq_cons = max(cluster_p(hqy - hqa, hq_g, int(hq_g.max() + 1), 0.0),
                      cluster_p(hqy - hqa, hq_d, int(hq_d.max() + 1), 0.0))
    else:
        hqhit = hqask = hqedge = float('nan'); hq_cons = 1.0
    scored.append(dict(
        tier=fr['tier'], rule=fr['rule'], mask_hash=fr['mask_hash'],
        disc_n=int(fr['disc_n']), disc_hits=int(fr['disc_hits']), disc_hit=float(fr['disc_hit']),
        disc_wilson_lo=float(fr['disc_wilson_lo']), disc_dates=int(fr['disc_dates']),
        F1_n=int(fr['F1_n']), F1_hit=float(fr['F1_hit']),
        F2_n=int(fr['F2_n']), F2_hit=float(fr['F2_hit']),
        F3_n=int(fr['F3_n']), F3_hit=float(fr['F3_hit']),
        disc_price_n=int(fr['price_all_n']), disc_price_ask=float(fr['price_all_ask']),
        disc_price_hit=float(fr['price_all_hit']), disc_price_edge=float(fr['price_all_edge']),
        disc_price_band_n=int(fr['price_band_n']), disc_price_band_ask=float(fr['price_band_ask']),
        disc_price_band_hit=float(fr['price_band_hit']),
        hold_n=hn, hold_hits=hh, hold_hit=hhit, hold_wilson_lo=hwil,
        hold_snap_n=hsnap_n, hold_snap_hit=hsnap_hit, hold_dates=hdates,
        hold_price_n=hqn, hold_price_ask=hqask, hold_price_hit=hqhit,
        hold_price_edge=hqedge, hold_price_p_cons=hq_cons,
        hold_games=','.join(sorted(ent['event_id'].astype(str).unique())) if hn else '',
        verdict=verdict,
        hol_passed_verdict_note='holdout n<10 (under-covered)' if hn < 10 else '',
    ))
sc = pd.DataFrame(scored)
print('\n=== HOLDOUT SCORING (frozen unique rules) ===')
print('unique frozen rules scored', len(sc))
print('verdicts', sc.verdict.value_counts().to_dict())
print('verdicts by tier', sc.groupby(['tier', 'verdict']).size().to_dict())

# ---------------- band calibration and cells on real quotes ----------------
def band_calib(q, label, folds=(('F1', 'F2', 'F3') if 'fold' in q.columns else ())):
    out = {}
    for lo, hi, name in [(0.80, 0.85, 'ask[0.80,0.85)'), (0.85, 0.90, 'ask[0.85,0.90)'),
                         (0.90, 0.95, 'ask[0.90,0.95]')]:
        m = (q.ask_yes >= lo) & (q.ask_yes < hi if hi < 0.95 else q.ask_yes <= hi)
        n = int(m.sum())
        if n:
            y = q.loc[m, 'leader_won'].values.astype(float)
            a = q.loc[m, 'ask_yes'].values.astype(float)
            gc = pd.factorize(q.loc[m, 'event_id'])[0]
            dc = pd.factorize(q.loc[m, 'slate_date'])[0]
            pcons = max(cluster_p(y - a, gc, int(gc.max() + 1), 0.0),
                        cluster_p(y - a, dc, int(dc.max() + 1), 0.0))
            out[name] = dict(n=n, games=int(q.loc[m, 'event_id'].nunique()),
                             dates=int(q.loc[m, 'slate_date'].nunique()),
                             hit=float(y.mean()), ask=float(a.mean()),
                             edge=float(y.mean() - a.mean()), p_cons=pcons,
                             wilson_lo=wilson_lo(int(y.sum()), n))
        else:
            out[name] = dict(n=0, games=0, dates=0, hit=float('nan'), ask=float('nan'),
                             edge=float('nan'), p_cons=1.0, wilson_lo=float('nan'))
    return out

cal_disc = band_calib(qdisc, 'discovery')
cal_hold = band_calib(qhold, 'holdout')
# BH over 3 discovery calibration bands
cal_pv = np.array([cal_disc[k]['p_cons'] for k in cal_disc])
cal_q, cal_rej = bh_adjust(cal_pv, q=0.10)
for i, kk in enumerate(cal_disc):
    cal_disc[kk]['bh_q'] = float(cal_q[i]); cal_disc[kk]['bh_pass'] = bool(cal_rej[i])

# cells on band quotes (descriptive) - 16 cells
def cell_of(row):
    p = row['period']
    if p >= 5:
        cb = 'OT'
    elif p <= 2:
        cb = 'Q1-Q2'
    else:
        cb = '<=180s' if row['psec'] <= 180 else ('181-420s' if row['psec'] <= 420 else '>420s')
    m = row['margin']
    mb = '1-4' if m < 5 else ('5-7' if m < 8 else ('8-11' if m < 12 else '12+'))
    return cb, mb

bq_d = qdisc[(qdisc.ask_yes >= 0.80) & (qdisc.ask_yes <= 0.95)].copy()
bq_h = qhold[(qhold.ask_yes >= 0.80) & (qhold.ask_yes <= 0.95)].copy()
cells = []
for cb in ['Q1-Q2', '<=180s', '181-420s', '>420s', 'OT']:
    for mb in ['1-4', '5-7', '8-11', '12+']:
        md = bq_d[(bq_d.apply(lambda x: cell_of(x)[0], axis=1) == cb) &
                  (bq_d.apply(lambda x: cell_of(x)[1], axis=1) == mb)]
        mh = bq_h[(bq_h.apply(lambda x: cell_of(x)[0], axis=1) == cb) &
                  (bq_h.apply(lambda x: cell_of(x)[1], axis=1) == mb)]
        nd = len(md)
        if nd:
            yd = md.leader_won.values.astype(float); ad = md.ask_yes.values.astype(float)
            gd = pd.factorize(md.event_id)[0]; dd = pd.factorize(md.slate_date)[0]
            ed = float(yd.mean() - ad.mean())
            pcons = max(cluster_p(yd - ad, gd, int(gd.max() + 1), 0.0),
                        cluster_p(yd - ad, dd, int(dd.max() + 1), 0.0))
            h1 = float(yd.mean()); a1 = float(ad.mean())
        else:
            ed = h1 = a1 = float('nan'); pcons = 1.0
        nh = len(mh)
        h2 = float(mh.leader_won.mean()) if nh else float('nan')
        a2 = float(mh.ask_yes.mean()) if nh else float('nan')
        cells.append(dict(clock=cb, margin=mb, disc_n=nd, disc_games=int(md.event_id.nunique()),
                          disc_dates=int(md.slate_date.nunique()), disc_hit=h1, disc_ask=a1,
                          disc_edge=ed, disc_p_edge_cons=pcons,
                          hold_n=nh, hold_games=int(mh.event_id.nunique()),
                          hold_hit=h2, hold_ask=a2))
cells = pd.DataFrame(cells)
cpv = cells['disc_p_edge_cons'].fillna(1.0).values
cq, crej = bh_adjust(cpv, q=0.10)
cells['bh_q'] = cq; cells['bh_pass'] = crej
cells['bonf_pass'] = cpv <= 0.10 / len(cells)

print('\n=== BAND CALIBRATION (discovery) ===')
for kk, v in cal_disc.items():
    print(kk, {k: (round(val, 4) if isinstance(val, float) else val) for k, val in v.items()})
print('=== BAND CALIBRATION (holdout) ===')
for kk, v in cal_hold.items():
    print(kk, {k: (round(val, 4) if isinstance(val, float) else val) for k, val in v.items()})
print('\n=== CELLS (band quotes) ===')
print(cells.to_string(index=False))

# ---------------- real distinct legs context ----------------
legs = pd.read_parquet(BASE / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
ln = legs[legs.sport == 'nba'].copy()
ln_live = ln[ln.live == True]
print('\n=== REAL LEGS CONTEXT (NBA) ===')
print('all nba legs', len(ln), 'live nba legs', len(ln_live),
      'live pre-holdout', int((~ln_live.is_holdout.astype(bool)).sum()),
      'live holdout', int(ln_live.is_holdout.astype(bool).sum()))
print('live pre-holdout hit', round(float(ln_live.loc[~ln_live.is_holdout.astype(bool), 'hit'].mean()), 4),
      'holdout hit', round(float(ln_live.loc[ln_live.is_holdout.astype(bool), 'hit'].mean()), 4) if ln_live.is_holdout.any() else None)
print('live mtype', ln_live['mtype'].value_counts().head(8).to_dict())

# ---------------- write outputs ----------------
led.to_csv(f'{OUTPFX}_ledger.csv', index=False)
frozen.to_csv(f'{OUTPFX}_frozen_all.csv', index=False)
frozen_u.to_csv(f'{OUTPFX}_frozen_unique.csv', index=False)
sc.to_csv(f'{OUTPFX}_holdout_scored.csv', index=False)
cells.to_csv(f'{OUTPFX}_band_cells.csv', index=False)
summary = dict(
    discovery=dict(rows=int(len(disc)), games=int(disc.event_id.nunique()),
                   dates=int(disc.slate_date.nunique()),
                   snap_hit=float(disc.leader_won.mean())),
    holdout=dict(rows=int(len(hold)), games=int(hold.event_id.nunique()),
                 dates=sorted(hold.slate_date.unique().astype(str)),
                 snap_hit=float(hold.leader_won.mean())),
    quotes=dict(disc_n=int(len(qdisc)), disc_games=int(qdisc.event_id.nunique()),
                disc_dates=int(qdisc.slate_date.nunique()),
                disc_mismatch=int((qdisc.y_yes != qdisc.leader_won).sum()),
                hold_n=int(len(qhold)), hold_games=int(qhold.event_id.nunique()),
                hold_dates=sorted(qhold.slate_date.unique().astype(str)),
                hold_mismatch=int((qhold.y_yes != qhold.leader_won).sum())),
    baseline_p4_discovery=dict(n=int(len(e4d)), hit=float(e4d.leader_won.mean()),
                               hits=int(e4d.leader_won.sum())),
    baseline_p4_holdout=dict(n=int(len(e4h)), hit=float(e4h.leader_won.mean()),
                             hits=int(e4h.leader_won.sum())),
    grid_rules=int(len(rules)),
    families={k: dict(n=int(len(led)),
                      bh_pass=int(led[f'{k}_bh_pass'].sum()),
                      bonf_pass=int(led[f'{k}_bonf_pass'].sum())) for k in family_defs},
    frozen_param=int(len(frozen)), frozen_unique=int(len(frozen_u)),
    frozen_by_tier=frozen_u.groupby('tier').size().to_dict(),
    verdicts=sc.verdict.value_counts().to_dict(),
    verdicts_by_tier=sc.groupby(['tier', 'verdict']).size().to_dict(),
    cal_disc=cal_disc, cal_hold=cal_hold,
    total_variants=int(len(led) * 4 + len(cells) + 3),
)
def _conv(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, dict):
        return {str(k): _conv(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_conv(v) for v in o]
    return o
with open(f'{OUTPFX}_summary.json', 'w') as f:
    json.dump(_conv(summary), f, indent=1, default=str)

print('\n=== SUMMARY ===')
print(json.dumps(_conv(summary), indent=1))
print('\nwrote', OUTPFX, 'ledger/frozen/scored/cells/summary')
print('\nTOP NEARLOCK FROZEN:')
print(sc[sc.tier == 'nearlock97'][['verdict', 'rule', 'disc_n', 'disc_hit', 'hold_n', 'hold_hit',
                                    'disc_price_ask', 'hold_price_ask']].sort_values(
    ['verdict', 'hold_hit'], ascending=[True, False]).head(30).to_string(index=False))
print('\nTOP BAND FROZEN (CONFIRMED):')
print(sc[(sc.tier == 'band80') & (sc.verdict == 'CONFIRMED')][
    ['verdict', 'rule', 'disc_n', 'disc_hit', 'hold_n', 'hold_hit', 'disc_price_ask',
     'hold_price_ask']].sort_values(['hold_hit', 'disc_n'], ascending=[False, False]).head(30).to_string(index=False))
print('\nBAND FROZEN (NOT CONFIRMED / INCONCLUSIVE):')
print(sc[(sc.tier == 'band80') & (sc.verdict != 'CONFIRMED')][
    ['verdict', 'rule', 'disc_n', 'disc_hit', 'hold_n', 'hold_hit']].sort_values(
    ['verdict', 'disc_hit'], ascending=[True, False]).head(30).to_string(index=False))
