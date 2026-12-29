"""Independent re-derivation of FBQ-871 headline stats from raw inputs (lightweight).
Compares against the ledger CSV produced by fbqx871_nhl_goalie_role_locked_analysis.py.
Read-only on all inputs; writes nothing except stdout summary.
"""
import json, collections, math, statistics, os
import pandas as pd
import numpy as np

ROOT = '/workspace/master-betting'
EXPORT = f'{ROOT}/research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl'


def cluster_se(vals, labels):
    vals = np.asarray(vals, dtype=float)
    N = len(vals)
    if N < 2:
        return float('nan')
    mu = vals.mean()
    df = pd.DataFrame({'v': vals, 'g': labels})
    g = df.groupby('g')['v']
    sums = g.sum() - g.size() * mu
    G = len(sums)
    if G < 2:
        return float('nan')
    return math.sqrt(G / (G - 1) * float((sums ** 2).sum())) / N


def leg_stats(x):
    N = len(x)
    if N == 0:
        return None
    y = x['y'].to_numpy(float)
    ask = x['ask'].to_numpy(float)
    fee = 0.07 * ask * (1 - ask)
    edge = y - ask
    net = edge - fee
    se_net = max(cluster_se(net, x['game'].to_numpy()), cluster_se(net, x['date'].to_numpy()))
    return {
        'n_legs': int(N),
        'n_games': int(x['game'].nunique()),
        'hit_pct': 100 * float(y.mean()),
        'ask_c': 100 * float(ask.mean()),
        'edge_c': 100 * float(edge.mean()),
        'taker_net_c': 100 * float(net.mean()),
        'se_net_c': 100 * float(se_net),
        'roi_pct': 100 * float(net.mean() / (ask + fee).mean()),
        't_stat': float(net.mean() / se_net) if se_net and not math.isnan(se_net) else float('nan'),
    }


# ---- legs ----
all_legs = [json.loads(l) for l in open(EXPORT)]
legs = [r for r in all_legs if r.get('sport') == 'NHL' and r.get('leg_type') == 'game_total']

ng = pd.read_parquet(f'{ROOT}/research/runpod_gpu/batch19_build/data/nhl_games.parquet')
ng = ng[(ng['date'] >= '2026-10-01') & (ng['date'] <= '2026-12-26')].copy()
teams = sorted(set(ng['away']) | set(ng['home']))
alias = {'NJ': 'NJD', 'LA': 'LAK', 'TB': 'TBL', 'SJ': 'SJS'}
by_date = collections.defaultdict(list)
for _, r in ng.iterrows():
    by_date[r['date']].append((r['away'], r['home'], int(r['gid'])))


def match_game(r):
    s = r['game'].split(':', 1)[1]
    rest = s[7:]
    for i in range(1, len(rest)):
        l, h = rest[:i], rest[i:]
        l2 = alias.get(l, l); h2 = alias.get(h, h)
        if l2 in teams and h2 in teams:
            for ga, gh, gid in by_date.get(r['date'], []):
                if {ga, gh} == {l2, h2}:
                    return gid, l2, h2, ga, gh
    return None


gm = {}
for l in open(f'{ROOT}/research/claude_architect/reports/CLA-110_scripts/gm.jsonl'):
    g = json.loads(l); gm[g['gid']] = g

prior_q = []; qsum_prior = []
for g in gm.values():
    if g['s'] in (2024, 2025):
        for side in ('H', 'A'):
            if g[side]['n'] >= 10:
                prior_q.append(g[side]['q'])
        if g['H']['n'] >= 5 and g['A']['n'] >= 5:
            qsum_prior.append(g['H']['q'] + g['A']['q'])
medq_prior = statistics.median(prior_q)
qsum_dec = statistics.quantiles(qsum_prior, n=10)
qsum80, qsum20 = qsum_dec[7], qsum_dec[0]

# Dec 26 extension via goalie_games + raw box starters (same logic as main script)
gg = [json.loads(l) for l in open(f'{ROOT}/research/claude_architect/reports/CLA-060_scripts/goalie_games.jsonl')]
tg_map = collections.defaultdict(list)
for r in gg:
    tg_map[(r['gid'], r['t'])].append(r)
tg_rows = []
for (gid, t), rs in tg_map.items():
    sts = [x for x in rs if x['gs'] == 1]
    st = sts[0] if sts else max(rs, key=lambda x: x['toi'])
    tg_rows.append({'gid': gid, 's': rs[0]['s'], 'd': rs[0]['d'], 't': t,
                    'ga': sum(x['ga'] for x in rs), 'sa': sum(x['sa'] for x in rs),
                    'st': st['id'], 'grows': rs})
tg_rows.sort(key=lambda r: (r['d'], r['gid']))
T = {}; G = {}; lg_ga = 0; lg_sa = 0
for r in tg_rows:
    t = r['t']; s = r['s']
    if T.get(t, {}).get('s') != s:
        T[t] = {'s': s, 'games': [], 'gp': {}, 'gs': {}}
    tt = T[t]
    S = [g['st'] for g in tt['games'][-10:]]
    n1 = None
    if S:
        cnt = collections.defaultdict(list)
        for i, v in enumerate(S):
            cnt[v].append(i)
        n1 = sorted(cnt.items(), key=lambda kv: (len(kv[1]), max(kv[1])))[-1][0]
    sid = r['st']
    tt['games'].append({'d': r['d'], 'st': sid})
    for i in set(x['id'] for x in r['grows'] if x['toi'] > 0):
        tt['gp'][i] = tt['gp'].get(i, 0) + 1
    tt['gs'][sid] = tt['gs'].get(sid, 0) + 1
    for x in r['grows']:
        if x['toi'] > 0:
            o = G.get(x['id'], {'ga': 0, 'sa': 0, 'gs': 0, 'gp': 0})
            G[x['id']] = {'ga': o['ga'] + x['ga'], 'sa': o['sa'] + x['sa'],
                          'gs': o['gs'] + x['gs'], 'gp': o['gp'] + 1}
    lg_ga += r['ga']; lg_sa += r['sa']
lgr_final = lg_ga / lg_sa if lg_sa >= 5000 else 0.1

dec26_cfg = {}
for _, row in ng[ng['date'] == '2026-12-26'].iterrows():
    gid = int(row['gid']); f = f'{ROOT}/data/raw/nhl_box/{gid}.json'
    if not os.path.exists(f):
        continue
    bx = json.load(open(f))
    gd = bx.get('gameDate')
    if gd is None or gd > '2026-12-26':
        continue
    for side_key, team_key in (('awayTeam', row['away']), ('homeTeam', row['home'])):
        gs = bx['playerByGameStats'][side_key]['goalies']
        sts = [x for x in gs if x.get('starter')]
        if not sts:
            sts = [max(gs, key=lambda x: x.get('toi', '00:00'))]
        st = sts[0]
        sid = int(st['playerId'])
        tt = T.get(team_key, {'s': 2026, 'games': [], 'gp': {}, 'gs': {}})
        S = [g['st'] for g in tt['games'][-10:]]
        n1 = None
        if S:
            cnt = collections.defaultdict(list)
            for i, v in enumerate(S):
                cnt[v].append(i)
            n1 = sorted(cnt.items(), key=lambda kv: (len(kv[1]), max(kv[1])))[-1][0]
        g = G.get(sid, {'ga': 0, 'sa': 0, 'gs': 0, 'gp': 0})
        q = (g['ga'] + 600 * lgr_final) / (g['sa'] + 600)
        n = len(tt['games'])
        top = max(tt['gp'].values()) if tt['gp'] else 0
        gps = (tt['gp'].get(sid, 0) / top) if top >= 5 else None
        sh = (tt['gs'].get(sid, 0) / n) if n > 0 else None
        dec26_cfg[(gid, team_key)] = {'q': q, 'gps': gps, 'isn1': (n1 is not None and n1 == sid),
                                      'sh': sh, 'lgs': g['gs'], 'n': n}

records = []
for r in legs:
    m = match_game(r)
    if m is None:
        continue
    gid, away, home, _, _ = m
    g = gm.get(gid)
    fa = fh = None
    if g is not None:
        for side in ('H', 'A'):
            if g[side]['t'] == away:
                fa = g[side]
            elif g[side]['t'] == home:
                fh = g[side]
    else:
        ea = dec26_cfg.get((gid, away)); eh = dec26_cfg.get((gid, home))
        if ea is not None and eh is not None:
            fa, fh = ea, eh
    if fa is None or fh is None:
        continue
    records.append({
        'date': r['date'], 'game': r['game'], 'gid': gid, 'away': away, 'home': home,
        'side': r['side'], 'ask': float(r['ask']), 'y': float(r['outcome_hit']),
        'suffix': int(r['kalshi_ticker'].split('-')[-1]),
        'qa': float(fa['q']), 'qh': float(fh['q']),
        'gpsa': fa.get('gps'), 'gpsh': fh.get('gps'),
        'isn1a': bool(fa.get('isn1')), 'isn1h': bool(fh.get('isn1')),
        'b2b2a': bool(fa.get('b2b2', False)), 'b2b2h': bool(fh.get('b2b2', False)),
    })
df = pd.DataFrame(records)
df['qsum'] = df.qa + df.qh
df['save_both'] = (df.qa < medq_prior) & (df.qh < medq_prior)
df['save_avg'] = ((df.qa + df.qh) / 2.0 < medq_prior)
df['save_both_2026'] = (df.qa < 0.10165271453577295) & (df.qh < 0.10165271453577295)
df['dual_backup'] = (df.gpsa < 0.5) & (df.gpsh < 0.5)
df['one_backup'] = ((df.gpsa < 0.5) ^ (df.gpsh < 0.5))
df['clean'] = (df.gpsa >= 0.5) & (df.gpsh >= 0.5)
df['both_n1'] = df.isn1a & df.isn1h
df['none_n1'] = (~df.isn1a) & (~df.isn1h)
df['weak_pair'] = df.qsum >= qsum80
df['strong_pair'] = df.qsum <= qsum20
df['b2b2_both'] = df.b2b2a & df.b2b2h
df['split'] = np.where(df.date >= '2026-12-01', 'holdout', 'test')

# strict status
sc = {}
for l in open(f'{ROOT}/research/claude_architect/reports/CLA-060_scripts/sc_sides.jsonl'):
    s = json.loads(l)
    sc[(str(s['id']), s['side'])] = str(s.get('status')).upper()
dfo = {}
for l in open(f'{ROOT}/research/claude_architect/reports/CLA-060_scripts/dfo_pages.jsonl'):
    s = json.loads(l)
    et_date = pd.Timestamp(s['t']).tz_convert('America/New_York').date().isoformat()
    dfo[(et_date, frozenset([s['gm'], s['hm']]))] = (
        (str(s.get('as')).upper() if s.get('as') else None,
         str(s.get('hs')).upper() if s.get('hs') else None))
st_a = []; st_h = []; st_src = []
for _, r in df.iterrows():
    a = h = None; src = None
    k1 = (str(int(r['gid'])), 'away'); k2 = (str(int(r['gid'])), 'home')
    if k1 in sc and k2 in sc:
        a = sc[k1]; h = sc[k2]; src = 'sc_sides'
    else:
        k = (r['date'], frozenset([r['away'], r['home']]))
        if k in dfo:
            a, h = dfo[k]; src = 'dfo_pages'
    st_a.append(a); st_h.append(h); st_src.append(src)
df['status_any'] = pd.Series(st_src).notna()
df['status_both_confirmed'] = (pd.Series(st_a) == 'CONFIRMED') & (pd.Series(st_h) == 'CONFIRMED')

NO = df.side == 'no'
YES = df.side == 'yes'
ALL = df.side.isin(['no', 'yes'])

variants = {
    'NO_tail_all': NO,
    'NO_tail_suffix10': NO & (df.suffix == 10),
    'NO_tail_suffix9': NO & (df.suffix == 9),
    'NO_both_confirmed_above_med_save': NO & df.save_both,
    'NO_both_confirmed_avg_above_med_save': NO & df.save_avg,
    'NO_suffix10_both_above_med_save': NO & (df.suffix == 10) & df.save_both,
    'NO_suffix10_avg_above_med_save': NO & (df.suffix == 10) & df.save_avg,
    'NO_suffix10_strict_both_confirmed': NO & (df.suffix == 10) & df.status_any & df.status_both_confirmed,
    'NO_suffix10_strict_confirmed_above_med_save': NO & (df.suffix == 10) & df.status_both_confirmed & df.save_both,
    'NO_above_med_save_both_2026median': NO & df.save_both_2026,
    'NO_clean_no_backup': NO & df.clean,
    'NO_one_backup': NO & df.one_backup,
    'NO_dual_backup': NO & df.dual_backup,
    'NO_both_rolling_n1': NO & df.both_n1,
    'NO_none_rolling_n1': NO & df.none_n1,
    'NO_weak_pair': NO & df.weak_pair,
    'NO_strong_pair': NO & df.strong_pair,
    'NO_clean_not_weak': NO & df.clean & (~df.weak_pair),
    'NO_both_b2b2': NO & df.b2b2_both,
    'NO_strict_both_confirmed': NO & df.status_any & df.status_both_confirmed,
    'NO_strict_not_both_confirmed': NO & df.status_any & (~df.status_both_confirmed),
    'NO_strict_confirmed_above_med_save': NO & df.status_both_confirmed & df.save_both,
    'NO_strict_confirmed_avg_above_med_save': NO & df.status_both_confirmed & df.save_avg,
    'NO_strict_confirmed_clean': NO & df.status_both_confirmed & df.clean,
    'NO_strict_confirmed_weak_pair': NO & df.status_both_confirmed & df.weak_pair,
    'YES_low_all': YES,
    'YES_low_both_above_med_save': YES & df.save_both,
    'YES_low_dual_backup': YES & df.dual_backup,
    'ALL_legs': ALL,
    'ALL_both_above_med_save': ALL & df.save_both,
    'ALL_dual_backup': ALL & df.dual_backup,
}

ledger = []
for name, mask in variants.items():
    for split in ('test', 'holdout', 'all'):
        sub = df[mask] if split == 'all' else df[mask & (df.split == split)]
        st = leg_stats(sub)
        if st is None:
            continue
        ledger.append({'variant': name, 'split': split, **st})
mine = pd.DataFrame(ledger)

ref = pd.read_csv(f'{ROOT}/research/freebuff_runs/fbqx871_nhl_goalie_role_locked_ledger.csv')

joined = ref.merge(mine, on=['variant', 'split'], suffixes=('_ref', '_mine'))
cols = ['n_legs', 'n_games', 'hit_pct', 'ask_c', 'edge_c', 'taker_net_c', 'se_net_c', 'roi_pct', 't_stat']
mism = []
for _, r in joined.iterrows():
    for c in cols:
        a, b = r[f'{c}_ref'], r[f'{c}_mine']
        if pd.isna(a) and pd.isna(b):
            continue
        tol = 0.051 if c != 'n_legs' and c != 'n_games' else 0.5
        if abs(float(a) - float(b)) > tol:
            mism.append((r['variant'], r['split'], c, round(float(a), 4), round(float(b), 4)))
print('ledger rows ref/mine/matched:', len(ref), len(mine), len(joined))
print('MISMATCHES:', len(mism))
for m in mism[:40]:
    print('  ', m)
missing_in_mine = set(zip(ref.variant, ref.split)) - set(zip(mine.variant, mine.split))
extra_in_mine = set(zip(mine.variant, mine.split)) - set(zip(ref.variant, ref.split))
print('missing in mine:', sorted(missing_in_mine))
print('extra in mine:', sorted(extra_in_mine))

for name in ('NO_tail_all', 'NO_both_confirmed_above_med_save', 'NO_strict_both_confirmed', 'NO_strong_pair'):
    for split in ('test', 'holdout'):
        row = mine[(mine.variant == name) & (mine.split == split)]
        if len(row):
            r = row.iloc[0]
            print(f"{name} {split}: n={r.n_legs} g={r.n_games} hit={r.hit_pct:.2f} ask={r.ask_c:.2f} net={r.taker_net_c:.2f} se={r.se_net_c:.2f} t={r.t_stat:.2f}")

print('train rows:', int((df.date <= '2026-09-30').sum()))
print('rows:', len(df), 'NO:', int(NO.sum()), 'YES:', int(YES.sum()))
print('status NO legs:', int((NO & df.status_any).sum()), 'both conf:', int((NO & df.status_both_confirmed).sum()))
print('medq_prior:', medq_prior, 'qsum80:', qsum80, 'qsum20:', qsum20)
