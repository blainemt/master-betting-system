#!/usr/bin/env python3
"""GB200-005-O discovery: mutually exclusive NBA clock x lead cell accuracy map (research only)."""
import json, math, os
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binom, t as tdist

INDIR = Path(os.environ['AGENT37_INPUT_DIR'])
OUTDIR = Path(os.environ['AGENT37_OUTPUT_DIR'])

CLOCK = [
    ('OT', lambda d: d.period >= 5),
    ('R0_120', lambda d: (d.period <= 4) & (d.sec_game > 0) & (d.sec_game <= 120)),
    ('R120_180', lambda d: (d.period <= 4) & (d.sec_game > 120) & (d.sec_game <= 180)),
    ('R180_300', lambda d: (d.period <= 4) & (d.sec_game > 180) & (d.sec_game <= 300)),
    ('R300_420', lambda d: (d.period <= 4) & (d.sec_game > 300) & (d.sec_game <= 420)),
    ('R420_600', lambda d: (d.period <= 4) & (d.sec_game > 420) & (d.sec_game <= 600)),
    ('R600_720', lambda d: (d.period <= 4) & (d.sec_game > 600) & (d.sec_game <= 720)),
    ('R720_1080', lambda d: (d.period <= 4) & (d.sec_game > 720) & (d.sec_game <= 1080)),
    ('R1080_1440', lambda d: (d.period <= 4) & (d.sec_game > 1080) & (d.sec_game <= 1440)),
    ('R1440_2160', lambda d: (d.period <= 4) & (d.sec_game > 1440) & (d.sec_game <= 2160)),
    ('R2160_2880', lambda d: (d.period <= 4) & (d.sec_game > 2160) & (d.sec_game <= 2880)),
]
MARGINS = [
    ('1_2', lambda m: (m >= 1) & (m <= 2)),
    ('3_4', lambda m: (m >= 3) & (m <= 4)),
    ('5_7', lambda m: (m >= 5) & (m <= 7)),
    ('8_9', lambda m: (m >= 8) & (m <= 9)),
    ('10_11', lambda m: (m >= 10) & (m <= 11)),
    ('12_14', lambda m: (m >= 12) & (m <= 14)),
    ('15_19', lambda m: (m >= 15) & (m <= 19)),
    ('20p', lambda m: m >= 20),
]


def find(name):
    hits = list(INDIR.rglob(name))
    if not hits:
        raise FileNotFoundError(f'{name} under {INDIR}')
    return hits[0]


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return 0.0
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h)


def bh_quiet(pvals, q=0.10):
    m = len(pvals)
    order = np.argsort(pvals)
    ranked = np.asarray(pvals)[order]
    thresh = q * (np.arange(1, m + 1) / m)
    ok = np.where(ranked <= thresh)[0]
    passed = set()
    if len(ok):
        cutoff = ranked[ok[-1]]
        passed = {int(i) for i, p in enumerate(pvals) if p <= cutoff}
    return passed, (float(ranked[ok[-1]]) if len(ok) else float('nan'))


def conservative_p(k, n, kg, ng, date_rates, p0, direction='pos'):
    nd = len(date_rates)
    if n == 0 or ng == 0 or nd < 2:
        return 1.0
    alt = 'greater' if direction == 'pos' else 'less'
    ps = float(binom.sf(k - 1, n, p0)) if direction == 'pos' else float(binom.cdf(k, n, p0))
    pg = float(binom.sf(kg - 1, ng, p0)) if direction == 'pos' else float(binom.cdf(kg, ng, p0))
    dr = np.asarray(date_rates, dtype=float)
    se = float(dr.std(ddof=1) / math.sqrt(nd))
    if se <= 0:
        pd = 0.0 if ((dr.mean() > p0) if direction == 'pos' else (dr.mean() < p0)) else 1.0
    else:
        tstat = (dr.mean() - p0) / se
        pd = float(tdist.sf(tstat, nd - 1)) if direction == 'pos' else float(tdist.cdf(tstat, nd - 1))
    return max(ps, pg, pd)


def assign_cells(df):
    d = df.copy()
    cname = np.full(len(d), '', dtype=object)
    for label, fn in CLOCK:
        m = fn(d).to_numpy()
        cname[m] = label
    mname = np.full(len(d), '', dtype=object)
    for label, fn in MARGINS:
        m = fn(d['margin'].to_numpy())
        mname[m] = label
    d['clock_bin'] = cname
    d['margin_bin'] = mname
    return d


def cell_stats(sub, p0=None):
    n = len(sub)
    if n == 0:
        return dict(n=0, games=0, dates=0, hit=np.nan, game_hit=np.nan,
                    date_hit=np.nan, any_miss_games=0, p=np.nan)
    k = int(sub.leader_won.sum())
    g = sub.groupby('event_id').leader_won.agg(['mean', 'size'])
    kg = int((g['mean'] == 1).sum())
    ng = len(g)
    any_miss_games = int((g['mean'] < 1).sum())
    dt = sub.groupby('slate_date').leader_won.mean()
    kd = int((dt == 1).sum())
    nd = len(dt)
    return dict(n=n, games=ng, dates=nd, hit=k / n, k=k,
                game_k=kg, game_hit=kg / ng, date_hit=float(dt.mean()),
                any_miss_games=any_miss_games)


def main():
    st = pd.read_parquet(find('states_discovery.parquet'))
    q = pd.read_parquet(find('quotes_discovery.parquet'))
    st['sec_game'] = np.where(st.period <= 4, st.sec + 720.0 * (4 - st.period), -st.sec)
    q['sec_game'] = np.where(q.period <= 4, q.sec + 720.0 * (4 - q.period), -q.sec)
    st = assign_cells(st)
    q = assign_cells(q)
    st['cell'] = st.clock_bin + '|' + st.margin_bin
    q['cell'] = q.clock_bin + '|' + q.margin_bin

    cells = [(c, m) for c, _ in CLOCK for m, _ in MARGINS]
    names = [c + '|' + m for c, m in cells]
    rows = []
    ledger = []
    for cname, mname in cells:
        name = cname + '|' + mname
        sub = st[st.cell == name]
        s = cell_stats(sub)
        fold = {}
        for f in ['F1', 'F2', 'F3']:
            fs = sub[sub.fold == f]
            fold[f] = dict(n=len(fs), games=int(fs.event_id.nunique()),
                           hit=float(fs.leader_won.mean()) if len(fs) else np.nan,
                           game_hit=float(fs.groupby('event_id').leader_won.mean().mean()) if len(fs) else np.nan)
        qs = q[q.cell == name]
        qb = qs[(qs.ask_yes >= 0.80) & (qs.ask_yes <= 0.95)]
        row = dict(sport='NBA', cell=name, clock_bin=cname, margin_bin=mname,
                   discovery_n=s['n'], discovery_games=s['games'], discovery_dates=s['dates'],
                   discovery_hit=s['hit'], discovery_game_hit=s['game_hit'],
                   discovery_date_hit=s['date_hit'],
                   discovery_wilson_lo=wilson(int(s['hit'] * s['n']) if s['n'] else 0, s['n']),
                   any_miss_games=s['any_miss_games'],
                   fold1_n=fold['F1']['n'], fold1_games=fold['F1']['games'], fold1_hit=fold['F1']['hit'],
                   fold2_n=fold['F2']['n'], fold2_games=fold['F2']['games'], fold2_hit=fold['F2']['hit'],
                   fold3_n=fold['F3']['n'], fold3_games=fold['F3']['games'], fold3_hit=fold['F3']['hit'],
                   price_n=len(qs), price_games=int(qs.event_id.nunique()),
                   price_dates=int(qs.slate_date.nunique()),
                   price_hit=float(qs.leader_won.mean()) if len(qs) else np.nan,
                   price_ask=float(qs.ask_yes.mean()) if len(qs) else np.nan,
                   band_n=len(qb), band_games=int(qb.event_id.nunique()),
                   band_hit=float(qb.leader_won.mean()) if len(qb) else np.nan,
                   band_ask=float(qb.ask_yes.mean()) if len(qb) else np.nan)
        rows.append(row)
        for hyp, p0, direction in [('hi97', 0.97, 'pos'), ('hi80', 0.80, 'pos'), ('lo80', 0.80, 'neg')]:
            dg = sub.groupby(['slate_date', 'event_id']).leader_won.first().groupby('slate_date').mean() if s['n'] else []
            p = conservative_p(int(s['hit'] * s['n']) if s['n'] else 0, s['n'],
                               int(s['game_hit'] * s['games']) if s['games'] else 0, s['games'],
                               dg.to_numpy() if s['n'] else [], p0, direction)
            ledger.append(dict(sport='NBA', family='cell_' + hyp, cell=name,
                               rule='clock=' + cname + ' & lead=' + mname,
                               p0=p0, direction=direction, n=s['n'], games=s['games'],
                               dates=s['dates'], hit=s['hit'], game_hit=s['game_hit'], p=p))
    d = pd.DataFrame(rows)
    led = pd.DataFrame(ledger)
    for hyp in ['hi97', 'hi80', 'lo80']:
        idx = led.index[led.family == 'cell_' + hyp].to_numpy()
        passed, cutoff = bh_quiet(led.loc[idx, 'p'].to_numpy(), 0.10)
        led.loc[idx, 'bh_pass'] = False
        led.loc[idx[sorted(passed)], 'bh_pass'] = True
        led.loc[idx, 'bh_cutoff'] = cutoff
    led['bonf_pass'] = led.p <= (0.10 / len(led))
    d.to_csv(OUTDIR / 'discovery_cells.csv', index=False)
    led.to_csv(OUTDIR / 'ledger_discovery.csv', index=False)

    frozen = []
    for hyp, thr in [('hi97', 0.97), ('hi80', 0.80), ('lo80', 0.80)]:
        sub = led[(led.family == 'cell_' + hyp) & (led.bh_pass) &
                  (led.games >= 8) & (led.dates >= 3)].copy()
        if hyp != 'lo80':
            fold_cols = ['fold1_hit', 'fold2_hit', 'fold3_hit']
            fc = d.set_index('cell').loc[sub.cell, fold_cols]
            ng = d.set_index('cell').loc[sub.cell, ['fold1_games', 'fold2_games', 'fold3_games']]
            n_ok = ((ng.to_numpy() >= 2) & (fc.to_numpy() >= thr)).sum(axis=1)
            sub = sub[n_ok >= 2]
        for _, r in sub.iterrows():
            frozen.append(dict(sport='NBA', family='cell_' + hyp, cell=r.cell,
                               rule=r.rule, p0=r.p0, direction=r.direction,
                               disc_n=int(r.n), disc_games=int(r.games),
                               disc_hit=float(r.hit), disc_p=float(r.p)))
    (OUTDIR / 'frozen_candidates.json').write_text(json.dumps(dict(
        n_cells=len(names), n_variants=len(led),
        bh_pass={h: int(led[(led.family == 'cell_' + h) & led.bh_pass].shape[0]) for h in ['hi97', 'hi80', 'lo80']},
        bonf_pass=int(led.bonf_pass.sum()),
        frozen=frozen), indent=2))
    print(json.dumps(dict(n_cells=len(names), n_variants=len(led),
                          bh_pass={h: int(led[(led.family == 'cell_' + h) & led.bh_pass].shape[0]) for h in ['hi97', 'hi80', 'lo80']},
                          frozen=len(frozen),
                          price_n=int(q.shape[0]), price_dates=int(q.slate_date.nunique()),
                          state_n=int(st.shape[0]), state_dates=int(st.slate_date.nunique()))))


if __name__ == '__main__':
    main()
