#!/usr/bin/env python3
"""Exp 89 — Blindspots 'NBA YES 0.85-0.97 hit-ask < 0' : overlap vs Exp 43/87, data inventory, unregistered forward plan.
PAPER / READ-ONLY. No network. No new prereg (registry still 8 open; none can honestly be closed). Exploratory / unregistered.

Declared before computing:
 - This is NOT a new OOS look and does not freeze a builder rule. Nov 28-29 are barred for rule selection.
 - Reproduction (descriptive only): reload Blindspots' paper-trial in-sample (days 2026-11-06..11-28 with leg_grades, aborted dirs excluded;
   NBA YES, grade in {win,loss}, 0.85 <= ask <= 0.97, dedup last ticker). Game-cluster bootstrap B=1000 seed 0, cluster = ticker.split('-')[1].
   Also the same table on 2026-11-06..11-27 only, and Nov 28 shown separately.
 - Comparison (already known, different population): Exp 43 cache, NBA YES only, 0.85 <= a <= 0.97, event dates 2026-11-06..11-27,
   S-2h snapshot, same fee 0.07a(1-a). Report signal hit-ask and fee-adj r separately. B=2000 seed 59, cluster = nba:event-segment.
 - OOS they asked for (Nov 29+ paper-trial leg grades + Dec 1 slate settled props): inventory only. If it does not exist, do not score,
   and state the forward data needed. IDEA-56: n_days < 14 = TOO SHORT.
 - Forward-look plan (exploratory, unregistered): one look when >= 14 nights of post-sample data exist (event dates >= 2026-11-30, with
   Nov 29 shown separately if grades appear; Dec 1+ included once settled). Claim: pooled NBA YES 0.85-0.97 hit-ask < 0, game-cluster CI
   excludes 0. Splits: series and bands [0.85,0.90), [0.90,0.95), [0.95,0.97]. Also report fee-adj r. Preferred source: same paper-trial
   leg_grades schema. Substitute (different population): Exp 43-style public S-2h candles + settlements. No builder change.
"""
import os, json, gzip, datetime as dt
import numpy as np, pandas as pd

H = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(os.path.join(H, '../..'))
DAYS = os.path.join(R, 'data/paper_trial_2026-11-06_to_2026-12-05/days')
C43 = os.path.join(H, 'exp43_cache')
NBA = ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNBASTL', 'KXNBABLK']
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
LO, HI = dt.date(2026, 11, 6), dt.date(2026, 11, 27)
BAR = dt.date(2026, 11, 28)

def ev_date(ev):
    seg = ev.split('-')[1]
    return dt.date(2000 + int(seg[:2]), MON[seg[2:5]], int(seg[5:7]))

def band(a):
    if a < 0.90: return '0.85-0.90'
    if a < 0.95: return '0.90-0.95'
    return '0.95-0.97'

def boot_ci(df, col, cluster, B, seed):
    g = df.groupby(cluster)[col].agg(['sum', 'size'])
    rng = np.random.default_rng(seed)
    k = rng.integers(0, len(g), (B, len(g)))
    v = g['size'].values[k]
    # guard empty
    if len(g) == 0:
        return [None, None]
    m = g['sum'].values[k].sum(1) / v.sum(1)
    return [round(float(q), 2) for q in np.percentile(m, [2.5, 97.5])]

def cell(df, cluster, B, seed, rcol='raw'):
    if df is None or not len(df):
        return dict(n=0)
    days = sorted(df.day.unique())
    return dict(n=int(len(df)), n_games=int(df[cluster].nunique()), n_days=len(days),
                date_min=days[0], date_max=days[-1], TOO_SHORT_IDEA56=len(days) < 14,
                hit=round(float(df.y.mean()), 4), mean_ask=round(float(df.a.mean()), 4),
                signal_hit_minus_ask_pp=round(float(df.raw.mean()), 2),
                signal_ci95=boot_ci(df, 'raw', cluster, B, seed),
                r_after_fee=round(float(df.r.mean()), 2),
                r_ci95=boot_ci(df, 'r', cluster, B, seed))

def tables(df, cluster, B, seed):
    if df is None or not len(df):
        return dict(ALL=cell(df, cluster, B, seed))
    out = dict(ALL=cell(df, cluster, B, seed),
               by_band={b: cell(df[df.band == b], cluster, B, seed) for b in ('0.85-0.90', '0.90-0.95', '0.95-0.97')},
               by_series={s: cell(df[df.series == s], cluster, B, seed) for s in sorted(df.series.unique())})
    return out

# ----- inventory (scoped; known paper-trial days folder + jsonl + exp43_cache) -----
day_names = sorted(os.listdir(DAYS)) if os.path.isdir(DAYS) else []
inv_days = {}
for n in day_names:
    p = os.path.join(DAYS, n)
    if not os.path.isdir(p):
        continue
    grades = sorted(f for f in os.listdir(p) if f.startswith('leg_grades'))
    inv_days[n] = grades
want = ['2026-11-29', '2026-11-30', '2026-12-01']
oos_files = {d: inv_days.get(d, 'NO DIR') for d in want}

jsonl_forced, jsonl_dec1_prop_settlements = [], []
for line in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')):
    r = json.loads(line)
    if r.get('label') == 'forced attempt' or str(r.get('source') or '').startswith('dec01'):
        jsonl_forced.append(dict(id=r.get('id'), ticket=r.get('ticket'), status=r.get('status'),
                                 ts_pt=r.get('ts_pt'), n_legs=r.get('n_legs'), legs_file=r.get('legs_file')))
    if r.get('event') == 'settlement':
        t = str(r.get('ticker') or '')
        st = str(r.get('settled_time') or '')
        ga = str(r.get('graded_at') or '')
        note = str(r.get('note') or '')
        # Dec 1 NBA prop legs / Dec 1 forced tickets
        if r.get('label') == 'forced attempt' or '26DEC01' in t or (r.get('source') or '').startswith('dec01'):
            jsonl_dec1_prop_settlements.append(t)

# exp43 cache event-date range
sn = json.load(open(os.path.join(C43, 'snapshots.json')))
mk = {}
for s in NBA:
    fp = os.path.join(C43, f'mk_{s}.json')
    if not os.path.exists(fp):
        continue
    for m in json.load(open(fp)):
        mk[m['ticker']] = m
cache_days = sorted({ev_date(mk[t]['event_ticker']) for t in sn['snaps'] if t in mk and mk[t].get('event_ticker')})

inventory = dict(
    paper_trial='paused on purpose (Blaine Nov 29: no more paper trial); missing 11-30/12-01 day dirs are not a trial-process blocker',
    paper_trial_days_with_leg_grades=sorted(d for d, g in inv_days.items() if g and not d.startswith('_')),
    n_leg_grade_files=sum(len(g) for d, g in inv_days.items() if not d.startswith('_')),
    nov29=dict(dir_exists=('2026-11-29' in inv_days), leg_grades=oos_files['2026-11-29'],
               note='day dir has grades.json (ticket-level) + candidates/tickets, but no leg_grades_*.json.gz'),
    nov30=dict(dir_exists=('2026-11-30' in inv_days), leg_grades=oos_files['2026-11-30']),
    dec01=dict(dir_exists=('2026-12-01' in inv_days), leg_grades=oos_files['2026-12-01']),
    forced_tickets_dec1=jsonl_forced,
    jsonl_dec1_slate_prop_settlements=len(jsonl_dec1_prop_settlements),
    jsonl_note='The only Dec 1 timestamps on settlement rows are Nov 30 evening combo tickets (kalshi_nov30_*) settling in UTC after midnight, plus older-ticket API backfills graded_at Dec 1. Not Dec 1 slate props. T1a/T2a/T3a still status=open.',
    exp43_cache_nba_event_dates=[str(cache_days[0]), str(cache_days[-1])] if cache_days else None,
    exp43_cache_has_dec1_plus=bool(cache_days and cache_days[-1] >= dt.date(2026, 12, 1)),
    OOS_scoreable=False,
    needed=(
        '1) Paper-trial (or same schema) leg_grades_*.json.gz for slate dates >= 2026-11-29: league, side, grade in {win,loss}, ask, ticker; '
        'aborted runs excluded. Nov 29, if later graded, is barred for the verdict and must be shown separately. '
        '2) Dec 1+ settled NBA YES 0.85-0.97 legs, including a leg-by-leg grade of T1a/T2a/T3a (hit vs ask) once those games finalize. '
        '3) One look when n_days >= 14 (IDEA-56); until then TOO SHORT. Preferred population = model-covered paper-trial YES legs (literal OOS of their pass). '
        'If the paper trial stays paused, a substitute is public Kalshi S-2h hourly candles + settlements (Exp 43 method) for NBA YES 0.85-0.97, event dates >= 2026-12-01 — different population, not a literal OOS of the paper-trial pass.'
    ),
)

# ----- reproduce paper-trial in-sample (descriptive) -----
rows = []
for day in sorted(d for d, g in inv_days.items() if g and not d.startswith('_')):
    for fn in inv_days[day]:
        L = json.load(gzip.open(os.path.join(DAYS, day, fn)))
        if isinstance(L, dict):
            L = L.get('legs') or L.get('rows') or L.get('leg_grades') or []
            if isinstance(L, dict):
                L = list(L.values())
        for i, l in enumerate(L or []):
            if not isinstance(l, dict):
                continue
            if str(l.get('league') or '').lower() != 'nba':
                continue
            if str(l.get('side') or '').lower() != 'yes':
                continue
            if str(l.get('grade') or '') not in ('win', 'loss'):
                continue
            a = l.get('ask')
            try:
                a = float(a)
            except Exception:
                continue
            if not (0.85 <= a <= 0.97):
                continue
            t = l.get('ticker') or ''
            if not t:
                continue
            y = 1.0 if l['grade'] == 'win' else 0.0
            fee = 0.07 * a * (1 - a)
            rows.append(dict(ticker=t, day=day, gm=t.split('-')[1] if t.count('-') >= 1 else t,
                             series=t.split('-')[0], a=a, y=y, raw=(y - a) * 100, r=(y - a - fee) * 100,
                             ord=(day, fn, i)))
P = pd.DataFrame(rows)
if len(P):
    P = P.sort_values('ord').drop_duplicates('ticker', keep='last').copy()
    P['band'] = P.a.map(band)
P28 = P[P.day <= '2026-11-28'] if len(P) else P
P27 = P[P.day <= '2026-11-27'] if len(P) else P
Pbar = P[P.day == '2026-11-28'] if len(P) else P
paper = dict(method='NBA YES, 0.85-0.97 ask, grade win/loss, last ticker, cluster ticker-segment, B=1000 seed 0; DESCRIPTIVE reproduction, not an OOS look',
             their_insample_nov6_28=tables(P28, 'gm', 1000, 0),
             clean_nov6_27=tables(P27, 'gm', 1000, 0),
             barred_nov28_shown_only=tables(Pbar, 'gm', 1000, 0))

# ----- Exp 43 cache comparison, NBA YES 0.85-0.97, Nov 6-27 -----
crows = []
for t, v in sn['snaps'].items():
    if t not in mk:
        continue
    m = mk[t]; c = v['c']
    if not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None:
        continue
    bid, ask = float(c['bid']), float(c['ask'])
    if not (0 < bid <= ask < 1):
        continue
    try:
        d = ev_date(m['event_ticker'])
    except Exception:
        continue
    if not (LO <= d <= HI):
        continue
    res = m.get('result')
    if res not in ('yes', 'no'):
        continue
    y = 1.0 if res == 'yes' else 0.0
    a = ask  # YES side only
    if not (0.85 <= a <= 0.97):
        continue
    fee = 0.07 * a * (1 - a)
    crows.append(dict(ticker=t, day=d.isoformat(), gm='nba:' + m['event_ticker'].split('-')[1],
                      series=t.split('-')[0], a=a, y=y, raw=(y - a) * 100, r=(y - a - fee) * 100))
C = pd.DataFrame(crows)
if len(C):
    C['band'] = C.a.map(band)
cache = dict(method='Exp 43 S-2h public NBA YES only, 0.85-0.97, event dates 2026-11-06..11-27 (Nov 28-29/30 excluded). Different population than paper-trial model-covered legs. B=2000 seed 59. Comparison only.',
             table=tables(C, 'gm', 2000, 59))

overlap = dict(
    already_known=(
        'Exp 43/87 already showed, on the public S-2h universe (not model-covered paper legs), that high-ask NBA sides lose to the ask after fees, '
        'game-clustered CI excluding 0. Exp 87 freeze window 2026-11-06..11-27, 21 days, 158 NBA games: NBA 0.87-0.99 (YES+NO) r -2.12 [-2.68, -1.55], '
        'signal hit-ask -1.66. PRA was already the worst cell (r -9.39 [-13.03, -5.98], signal -8.80). YES-only (NBA+NHL, 0.87-0.99) r -2.10 [-3.12, -1.03]. '
        'The directional claim “short-priced NBA favorites hit below the ask” is not new on the public-candle universe.'
    ),
    what_is_new=(
        '1) Population: model-covered paper-trial legs, not every listed Kalshi side at a fixed S-2h candle. '
        '2) Filter: NBA YES only, band 0.85-0.97 (vs Exp 87’s YES+NO 0.87-0.99). '
        '3) Metric they led with is raw hit-ask (signal), not fee-adj r (beats-the-price); both should be reported. '
        '4) Proposed OOS: Nov 29+ paper-trial leg grades and the Dec 1 slate, which Exp 87 did not score (and which do not yet exist). '
        '5) Splits they asked to freeze: series plus bands 0.85-0.90 / 0.90-0.95 / 0.95-0.97. '
        'None of (4) is scoreable today, so there is no new structural result beyond a reproduction of their in-sample and a same-band public-candle comparison.'
    ),
)

plan = dict(
    status='exploratory unregistered forward-look plan; no new prereg',
    why_no_prereg=(
        'Registry has 8 still open (exp33, IDEA-97, IDEA-96, IDEA-100, IDEA-101, IDEA-105, SAMEGAME-DEC1-7, IDEA-106). '
        'None has met its trigger or its CLOSED-NO-DATA date, so none can honestly be closed. Policy forbids opening a 9th without a closure. '
        'This plan is written in the experiment log only; frozen preregs were not edited.'
    ),
    claim='pooled NBA YES 0.85-0.97 hit-ask < 0, game-clustered 95% CI excludes 0',
    splits='by series and by ask band [0.85,0.90), [0.90,0.95), [0.95,0.97]',
    metrics='signal = (hit-ask)*100 reported separately from beats-the-price r = (hit-ask-fee)*100, fee=0.07a(1-a)',
    cluster='ticker event-segment (paper-trial) or nba:event-segment (if public-candle substitute)',
    window='one look on event/slate dates >= 2026-11-30 plus Dec 1+, once settled; Nov 28-29 barred and shown separately; IDEA-56 n_days<14 = TOO SHORT (do not call the claim confirmed or rejected until n_days>=14)',
    source='preferred: paper-trial leg_grades same schema; substitute: Exp 43 S-2h public candles + settlements (different population — label it as such)',
    no_builder_change=True,
)

out = dict(experiment='Exp 89', source_finding='research/blindspots/2026-12-01_nba-short-favorites-hit-under-ask.md',
           source_commit='42d05a93d', overlap=overlap, inventory=inventory,
           paper_trial_reproduction=paper, exp43_cache_comparison=cache, forward_plan=plan)
json.dump(out, open(os.path.join(H, 'exp89_blindspots_nba_yes_shortfav.json'), 'w'), indent=1, default=str)

def brief(tag, t):
    print('====', tag, 'ALL', t['ALL'])
    print('  bands', t.get('by_band'))
    print('  series', t.get('by_series'))

print('OOS_scoreable', inventory['OOS_scoreable'])
print('inv nov29/30/01', inventory['nov29'], inventory['nov30'], inventory['dec01'])
print('forced', inventory['forced_tickets_dec1'])
brief('paper Nov6-28', paper['their_insample_nov6_28'])
brief('paper Nov6-27', paper['clean_nov6_27'])
brief('paper Nov28 only', paper['barred_nov28_shown_only'])
brief('cache Nov6-27 NBA YES 0.85-0.97', cache['table'])
