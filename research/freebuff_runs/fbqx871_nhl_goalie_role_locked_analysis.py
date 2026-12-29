import json, collections, math, statistics, glob, os
import pandas as pd
import numpy as np

ROOT = '/workspace/master-betting'
EXPORT = f'{ROOT}/research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl'
OUT_DIR = f'{ROOT}/research/freebuff_runs'
TAG = 'fbqx871_nhl_goalie_role_locked'

# ---------- helpers ----------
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

def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float('nan'), float('nan'))
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)

def leg_stats(x):
    N = len(x)
    if N == 0:
        return None
    y = x['y'].to_numpy(float)
    ask = x['ask'].to_numpy(float)
    fee = 0.07 * ask * (1 - ask)
    mfee = 0.0175 * ask * (1 - ask)
    edge = y - ask
    net = edge - fee
    mnet = edge - mfee
    game = x['game'].to_numpy()
    date = x['date'].to_numpy()
    se_edge = max(cluster_se(edge, game), cluster_se(edge, date))
    se_net = max(cluster_se(net, game), cluster_se(net, date))
    lo, hi = wilson(float(y.sum()), N)
    return {
        'n_legs': int(N),
        'n_games': int(x['game'].nunique()),
        'n_dates': int(x['date'].nunique()),
        'hit_pct': 100 * float(y.mean()),
        'ask_c': 100 * float(ask.mean()),
        'bid_c': 100 * float(x['bid'].mean()),
        'edge_c': 100 * float(edge.mean()),
        'se_edge_c': 100 * float(se_edge),
        'taker_net_c': 100 * float(net.mean()),
        'se_net_c': 100 * float(se_net),
        'maker_stress_net_c': 100 * float(mnet.mean()),
        'taker_fee_c': 100 * float(fee.mean()),
        'roi_pct': 100 * float(net.mean() / (ask + fee).mean()),
        'hit_ci_lo': 100 * lo,
        'hit_ci_hi': 100 * hi,
        't_stat': float(net.mean() / se_net) if se_net and not math.isnan(se_net) else float('nan'),
    }

def diff_vs_comp(x, mask, value_col='net'):
    """Return (subset mean - complement mean) and max clustered SE, using real Kalshi ask/taker fee."""
    y = x['y'].to_numpy(float); ask = x['ask'].to_numpy(float)
    fee = 0.07 * ask * (1 - ask)
    val = y - ask - fee if value_col == 'net' else y - ask
    m = np.asarray(mask, dtype=bool)
    n1 = int(m.sum()); n0 = int((~m).sum())
    if n1 == 0 or n0 == 0:
        return None
    mu1 = val[m].mean(); mu0 = val[~m].mean()
    diff = mu1 - mu0
    w = np.where(m, 1.0 / n1, -1.0 / n0)
    contrib = w * val
    def wse(labels):
        df = pd.DataFrame({'v': contrib, 'g': labels})
        sums = df.groupby('g')['v'].sum()
        G = len(sums)
        if G < 2:
            return float('nan')
        return math.sqrt(G / (G - 1) * float(((sums - diff / G) ** 2).sum()))
    se = max(wse(x['game'].to_numpy()), wse(x['date'].to_numpy()))
    return {'diff_c': 100 * float(diff), 'se_c': 100 * float(se),
            't_stat': float(diff / se) if se else float('nan'), 'n_sub': n1, 'n_comp': n0}

# ---------- load legs & map to games ----------
all_legs = [json.loads(l) for l in open(EXPORT)]
legs = [r for r in all_legs if r.get('sport') == 'NHL' and r.get('leg_type') == 'game_total']
nhl_other = collections.Counter((r.get('stat_family'), r.get('leg_type')) for r in all_legs if r.get('sport') == 'NHL')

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

# ---------- CLA-110 config ----------
gm = {}
for l in open(f'{ROOT}/research/claude_architect/reports/CLA-110_scripts/gm.jsonl'):
    g = json.loads(l); gm[g['gid']] = g

# ex-ante quality cutoffs from 2024-25 and 2025-26 only
prior_q = []; qsum_prior = []
for g in gm.values():
    if g['s'] in (2024, 2025):
        for side in ('H', 'A'):
            if g[side]['n'] >= 10:
                prior_q.append(g[side]['q'])
        if g['H']['n'] >= 5 and g['A']['n'] >= 5:
            qsum_prior.append(g['H']['q'] + g['A']['q'])
medq_prior = statistics.median(prior_q)
save_med_prior = 1.0 - medq_prior
qsum_dec = statistics.quantiles(qsum_prior, n=10)
qsum80 = qsum_dec[7]
qsum20 = qsum_dec[0]
cur_q = [g[side]['q'] for g in gm.values() if g['s'] == 2026 for side in ('H', 'A') if g[side]['n'] >= 10]
medq_2026 = statistics.median(cur_q)

# ---------- extend config to Dec 26 (goalie_games through Dec 22 + raw box Dec 26 only) ----------
gg = [json.loads(l) for l in open(f'{ROOT}/research/claude_architect/reports/CLA-060_scripts/goalie_games.jsonl')]
tg_map = collections.defaultdict(list)
for r in gg:
    tg_map[(r['gid'], r['t'])].append(r)
tg_rows = []
for (gid, t), rs in tg_map.items():
    sts = [x for x in rs if x['gs'] == 1]
    st = sts[0] if sts else max(rs, key=lambda x: x['toi'])
    tg_rows.append({'gid': gid, 's': rs[0]['s'], 'd': rs[0]['d'], 't': t, 'o': rs[0]['o'],
                    'hr': rs[0]['hr'], 'ga': sum(x['ga'] for x in rs), 'sa': sum(x['sa'] for x in rs),
                    'st': st['id'], 'grows': rs})
tg_rows.sort(key=lambda r: (r['d'], r['gid']))
T = {}; G = {}; lg_ga = 0; lg_sa = 0
for r in tg_rows:
    t = r['t']; s = r['s']
    if T.get(t, {}).get('s') != s:
        T[t] = {'s': s, 'games': [], 'gp': {}, 'gs': {}}
    tt = T[t]; n = len(tt['games'])
    S = [g['st'] for g in tt['games'][-10:]]
    n1 = None
    if S:
        cnt = collections.defaultdict(list)
        for i, v in enumerate(S):
            cnt[v].append(i)
        n1 = sorted(cnt.items(), key=lambda kv: (len(kv[1]), max(kv[1])))[-1][0]
    lgr = lg_ga / lg_sa if lg_sa >= 5000 else 0.1
    sid = r['st']
    g = G.get(sid, {'ga': 0, 'sa': 0, 'gs': 0, 'gp': 0})
    top = max(tt['gp'].values()) if tt['gp'] else 0
    if len(tt['games']) > 0:
        pass
    # store end-of-Dec-22 state implicitly by continuing loop (gg ends Dec 22)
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

# Dec 26 raw box starters (skip any file dated >= Dec 27)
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
        n = len(tt['games'])
        S = [g['st'] for g in tt['games'][-10:]]
        n1 = None
        if S:
            cnt = collections.defaultdict(list)
            for i, v in enumerate(S):
                cnt[v].append(i)
            n1 = sorted(cnt.items(), key=lambda kv: (len(kv[1]), max(kv[1])))[-1][0]
        g = G.get(sid, {'ga': 0, 'sa': 0, 'gs': 0, 'gp': 0})
        q = (g['ga'] + 600 * lgr_final) / (g['sa'] + 600)
        top = max(tt['gp'].values()) if tt['gp'] else 0
        gps = (tt['gp'].get(sid, 0) / top) if top >= 5 else None
        sh = (tt['gs'].get(sid, 0) / n) if n > 0 else None
        dec26_cfg[(gid, team_key)] = {'q': q, 'gps': gps, 'isn1': (n1 is not None and n1 == sid),
                                      'sh': sh, 'lgs': g['gs'], 'n': n}

# ---------- flat leg table ----------
records = []
match_fail = []
for r in legs:
    m = match_game(r)
    if m is None:
        match_fail.append(r); continue
    gid, away, home, ga_abbr, gh_abbr = m
    g = gm.get(gid)
    fa = fh = None
    ext = False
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
            ext = True
    if fa is None or fh is None:
        match_fail.append(r); continue
    n_side_a = fa.get('n', 0); n_side_h = fh.get('n', 0)
    records.append({
        'date': r['date'], 'game': r['game'], 'gid': gid, 'away': away, 'home': home,
        'side': r['side'], 'ask': float(r['ask']), 'bid': float(r['bid']),
        'qmb': float(r['quote_minutes_before_start']), 'y': float(r['outcome_hit']),
        'suffix': int(r['kalshi_ticker'].split('-')[-1]),
        'season': 2026 if g is None else g['s'],
        'tot': (g['tot'] if g is not None else None),
        'qa': float(fa['q']), 'qh': float(fh['q']),
        'gpsa': fa.get('gps'), 'gpsh': fh.get('gps'),
        'isn1a': bool(fa.get('isn1')), 'isn1h': bool(fh.get('isn1')),
        'sha': fa.get('sh'), 'shh': fh.get('sh'),
        'na': n_side_a, 'nh': n_side_h,
        'b2b2a': bool(fa.get('b2b2', False)), 'b2b2h': bool(fh.get('b2b2', False)),
        'lgsa': fa.get('lgs'), 'lgsh': fh.get('lgs'),
        'extended_dec26': ext,
    })
df = pd.DataFrame(records)
df['qsum'] = df.qa + df.qh
df['save_both_above_prior'] = (df.qa < medq_prior) & (df.qh < medq_prior)
df['save_avg_above_prior'] = ((df.qa + df.qh) / 2.0 < medq_prior)
df['save_both_above_2026'] = (df.qa < medq_2026) & (df.qh < medq_2026)
df['dual_backup'] = (df.gpsa < 0.5) & (df.gpsh < 0.5)
df['one_backup'] = ((df.gpsa < 0.5) ^ (df.gpsh < 0.5))
df['clean'] = (df.gpsa >= 0.5) & (df.gpsh >= 0.5)
df['both_n1'] = df.isn1a & df.isn1h
df['none_n1'] = (~df.isn1a) & (~df.isn1h)
df['weak_pair'] = df.qsum >= qsum80
df['strong_pair'] = df.qsum <= qsum20
df['b2b2_both'] = df.b2b2a & df.b2b2h
df['split'] = np.where(df.date <= '2026-11-30', 'test',
              np.where(df.date >= '2026-12-01', 'holdout', 'other'))

# ---------- strict pregame DailyFaceoff confirmation status ----------
sc = {}
sc_dates = set()
for l in open(f'{ROOT}/research/claude_architect/reports/CLA-060_scripts/sc_sides.jsonl'):
    s = json.loads(l)
    sc[(str(s['id']), s['side'])] = str(s.get('status')).upper()
    sc_dates.add(s['d'])
dfo = {}
dfo_dates = set()
for l in open(f'{ROOT}/research/claude_architect/reports/CLA-060_scripts/dfo_pages.jsonl'):
    s = json.loads(l)
    et_date = pd.Timestamp(s['t']).tz_convert('America/New_York').date().isoformat()
    dfo[(et_date, frozenset([s['gm'], s['hm']]))] = (
        (str(s.get('as')).upper() if s.get('as') else None,
         str(s.get('hs')).upper() if s.get('hs') else None))
    dfo_dates.add(et_date)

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
df['status_away'] = st_a; df['status_home'] = st_h; df['status_src'] = st_src
df['status_both_confirmed'] = (df.status_away == 'CONFIRMED') & (df.status_home == 'CONFIRMED')
df['status_any'] = df.status_src.notna()

# ---------- variants / ledger ----------
NO = df.side == 'no'
YES = df.side == 'yes'
ALL = df.side.isin(['no', 'yes'])

variants = [
    ('NO_tail_all', NO, 'all NO tail totals (suffix 9/10)'),
    ('NO_tail_suffix10', NO & (df.suffix == 10), 'NO Over 9.5 (suffix 10)'),
    ('NO_tail_suffix9', NO & (df.suffix == 9), 'NO Over 8.5 (suffix 9)'),
    ('NO_both_confirmed_above_med_save', NO & df.save_both_above_prior, 'both actual starters (CLA-110 Confirmed arm) and both above prior-median save% (q<0.0990)'),
    ('NO_both_confirmed_avg_above_med_save', NO & df.save_avg_above_prior, 'both actual starters and pair-avg above prior-median save%'),
    ('NO_suffix10_both_above_med_save', NO & (df.suffix == 10) & df.save_both_above_prior, 'NO Over 9.5 only, both above prior-median save%'),
    ('NO_suffix10_avg_above_med_save', NO & (df.suffix == 10) & df.save_avg_above_prior, 'NO Over 9.5 only, pair-avg above prior-median save%'),
    ('NO_suffix10_strict_both_confirmed', NO & (df.suffix == 10) & df.status_any & df.status_both_confirmed, 'NO Over 9.5 only, pregame DailyFaceoff both CONFIRMED'),
    ('NO_suffix10_strict_confirmed_above_med_save', NO & (df.suffix == 10) & df.status_both_confirmed & df.save_both_above_prior, 'NO Over 9.5 only, pregame both CONFIRMED and both above prior-median save%'),
    ('NO_above_med_save_both_2026median', NO & df.save_both_above_2026, 'both q<2026-sample median (sensitivity, not ex-ante)'),
    ('NO_clean_no_backup', NO & df.clean, 'clean: neither starter is builder backup (gps>=0.5 both)'),
    ('NO_one_backup', NO & df.one_backup, 'exactly one builder backup'),
    ('NO_dual_backup', NO & df.dual_backup, 'both starters builder backups'),
    ('NO_both_rolling_n1', NO & df.both_n1, 'both starters rolling No.1'),
    ('NO_none_rolling_n1', NO & df.none_n1, 'neither starter rolling No.1'),
    ('NO_weak_pair', NO & df.weak_pair, 'weak pair: qsum>=prior 80th pct 0.2055'),
    ('NO_strong_pair', NO & df.strong_pair, 'strong pair: qsum<=prior 20th pct 0.1858'),
    ('NO_clean_not_weak', NO & df.clean & (~df.weak_pair), 'clean and not weak pair'),
    ('NO_both_b2b2', NO & df.b2b2_both, 'both teams on second night of back-to-back'),
    ('NO_strict_both_confirmed', NO & df.status_any & df.status_both_confirmed, 'pregame DailyFaceoff both CONFIRMED (status-extract dates only)'),
    ('NO_strict_not_both_confirmed', NO & df.status_any & (~df.status_both_confirmed), 'pregame status extract exists but not both CONFIRMED'),
    ('NO_strict_confirmed_above_med_save', NO & df.status_both_confirmed & df.save_both_above_prior, 'pregame both CONFIRMED and both starters above prior-median save%'),
    ('NO_strict_confirmed_avg_above_med_save', NO & df.status_both_confirmed & df.save_avg_above_prior, 'pregame both CONFIRMED and pair avg above prior-median save%'),
    ('NO_strict_confirmed_clean', NO & df.status_both_confirmed & df.clean, 'pregame both CONFIRMED and clean'),
    ('NO_strict_confirmed_weak_pair', NO & df.status_both_confirmed & df.weak_pair, 'pregame both CONFIRMED and weak pair'),
    ('YES_low_all', YES, 'all YES low totals (suffix 4/5)'),
    ('YES_low_both_above_med_save', YES & df.save_both_above_prior, 'YES low totals both above prior-median save%'),
    ('YES_low_dual_backup', YES & df.dual_backup, 'YES low totals dual backup'),
    ('ALL_legs', ALL, 'all NHL game_total legs 85-95c'),
    ('ALL_both_above_med_save', ALL & df.save_both_above_prior, 'all legs both above prior-median save%'),
    ('ALL_dual_backup', ALL & df.dual_backup, 'all legs dual backup'),
]

ledger = []
for name, mask, desc in variants:
    for split in ('test', 'holdout', 'all'):
        sub = df[mask] if split == 'all' else df[mask & (df.split == split)]
        st = leg_stats(sub)
        if st is None:
            continue
        row = {'variant': name, 'description': desc, 'split': split, **st}
        ledger.append(row)
ledger_df = pd.DataFrame(ledger)
ledger_df.to_csv(f'{OUT_DIR}/{TAG}_ledger.csv', index=False)

# key paired deltas (subset minus complement), NO tail, taker net
deltas = {}
base_no = df[NO]
for name, mask in [
    ('both_above_med_save_minus_rest', base_no.save_both_above_prior),
    ('avg_above_med_save_minus_rest', base_no.save_avg_above_prior),
    ('clean_minus_rest', base_no.clean),
    ('dual_backup_minus_rest', base_no.dual_backup),
    ('both_n1_minus_rest', base_no.both_n1),
    ('none_n1_minus_rest', base_no.none_n1),
    ('weak_minus_rest', base_no.weak_pair),
    ('strong_minus_rest', base_no.strong_pair),
    ('strict_both_confirmed_minus_rest', base_no.status_any & base_no.status_both_confirmed),
]:
    d = diff_vs_comp(base_no, mask)
    if d:
        deltas[name] = d

# strict-status subset summary
strict_df = df[df.status_any & (df.side == 'no')]
strict_summary = {
    'n_legs_with_status': int(len(strict_df)),
    'dates': sorted(strict_df.date.unique().tolist()),
    'status_both_confirmed_n': int(strict_df.status_both_confirmed.sum()),
    'status_not_both_confirmed_n': int((~strict_df.status_both_confirmed).sum()),
    'source_counts': strict_df.status_src.value_counts().to_dict(),
}

# ---------- book market check (Dec only) ----------
full_names = {
    'ANA': 'Anaheim Ducks', 'BOS': 'Boston Bruins', 'BUF': 'Buffalo Sabres', 'CGY': 'Calgary Flames',
    'CAR': 'Carolina Hurricanes', 'CHI': 'Chicago Blackhawks', 'COL': 'Colorado Avalanche',
    'CBJ': 'Columbus Blue Jackets', 'DAL': 'Dallas Stars', 'DET': 'Detroit Red Wings',
    'EDM': 'Edmonton Oilers', 'FLA': 'Florida Panthers', 'LAK': 'Los Angeles Kings',
    'MIN': 'Minnesota Wild', 'MTL': 'Montreal Canadiens', 'NSH': 'Nashville Predators',
    'NJD': 'New Jersey Devils', 'NYI': 'New York Islanders', 'NYR': 'New York Rangers',
    'OTT': 'Ottawa Senators', 'PHI': 'Philadelphia Flyers', 'PIT': 'Pittsburgh Penguins',
    'SJS': 'San Jose Sharks', 'SEA': 'Seattle Kraken', 'STL': 'St. Louis Blues',
    'TBL': 'Tampa Bay Lightning', 'TOR': 'Toronto Maple Leafs', 'UTA': 'Utah Mammoth',
    'VAN': 'Vancouver Canucks', 'VGK': 'Vegas Golden Knights', 'WSH': 'Washington Capitals',
    'WPG': 'Winnipeg Jets',
}
name_to_abbr = {v: k for k, v in full_names.items()}
book = pd.read_parquet(f'{ROOT}/research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet')
book_meta = {
    'file_rows': int(len(book)),
    'columns': list(book.columns),
    'sports': book['sport'].value_counts().to_dict(),
    'nhl_rows': int((book['sport'].astype(str).str.lower() == 'nhl').sum()),
    'nhl_books': int(book.loc[book['sport'].astype(str).str.lower() == 'nhl', 'bookmaker'].nunique()),
    'nhl_markets': book.loc[book['sport'].astype(str).str.lower() == 'nhl', 'market'].value_counts().to_dict(),
}
bn = book[(book['sport'].astype(str).str.lower() == 'nhl') & (book['market'] == 'totals')].copy()
bn['lead_h'] = pd.to_numeric(bn['lead_h'], errors='coerce')
bn = bn[bn['lead_h'] >= 0]
latest = bn.sort_values('lead_h').groupby(['event_id', 'bookmaker', 'outcome'], as_index=False).first()
# use Over rows for point and both for no-vig price; consensus line = mean point over bookmakers
ov = latest[latest['outcome'].astype(str).str.lower() == 'over'].copy()
ev_meta = bn.groupby('event_id').agg(commence_time=('commence_time', 'first'),
                                     home_team=('home_team', 'first'),
                                     away_team=('away_team', 'first')).reset_index()
line_by_event = ov.groupby('event_id')['point'].agg(['mean', 'median', 'count']).reset_index()
ev_meta = ev_meta.merge(line_by_event, on='event_id', how='left')
ev_meta['et_date'] = pd.to_datetime(ev_meta['commence_time'], utc=True).dt.tz_convert('America/New_York').dt.date.astype(str)
ev_meta['away_abbr'] = ev_meta['away_team'].map(name_to_abbr)
ev_meta['home_abbr'] = ev_meta['home_team'].map(name_to_abbr)
ev_meta['key'] = list(zip(ev_meta['et_date'], ev_meta.apply(lambda r: frozenset([r['away_abbr'], r['home_abbr']]), axis=1)))
book_map = {}
for _, r in ev_meta.iterrows():
    if r['count'] == r['count'] and not pd.isna(r['mean']):
        book_map[r['key']] = {'consensus_total': float(r['mean']), 'median_total': float(r['median']),
                              'n_books': int(r['count'])}
# attach to unique games in df
df['book_key'] = list(zip(df['date'], df.apply(lambda r: frozenset([r['away'], r['home']]), axis=1)))
df['book_total'] = df['book_key'].map(lambda k: book_map.get(k, {}).get('consensus_total'))
book_matched = df[df.book_total.notna()]
# one row per game
gdf = book_matched.drop_duplicates('gid')
book_check = {
    'meta': book_meta,
    'n_events_with_consensus': len(book_map),
    'n_matched_legs': int(len(book_matched)),
    'n_matched_games': int(len(gdf)),
    'corr_book_total_vs_qsum': float(np.corrcoef(gdf['book_total'], gdf['qsum'])[0, 1]) if len(gdf) > 2 else None,
    'mean_total_by_config': {},
}
for lab, m in [
    ('both_above_med_save', gdf.save_both_above_prior),
    ('not_both_above_med_save', ~gdf.save_both_above_prior),
    ('clean', gdf.clean), ('not_clean', ~gdf.clean),
    ('weak_pair', gdf.weak_pair), ('not_weak_pair', ~gdf.weak_pair),
    ('dual_backup', gdf.dual_backup), ('not_dual_backup', ~gdf.dual_backup),
]:
    if int(m.sum()) > 0:
        book_check['mean_total_by_config'][lab] = {
            'games': int(m.sum()),
            'mean_consensus_total': float(gdf.loc[m, 'book_total'].mean()),
            'qsum_mean': float(gdf.loc[m, 'qsum'].mean()),
        }

# ---------- provenance check of Kalshi snapshots ----------
snap_path = f'{ROOT}/research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet'
import pyarrow.parquet as pq
snap_meta_file = pq.ParquetFile(snap_path)
snap_rows = snap_meta_file.metadata.num_rows
snap_cols = snap_meta_file.schema.names
snap = pd.read_parquet(snap_path, columns=['series', 'ticker', 'game_start_utc', 'minutes_to_tip', 'pregame', 'side', 'bid', 'ask'],
                       filters=[('series', '=', 'KXNHLTOTAL')])
snap_groups = {k: v for k, v in snap.groupby(['ticker', 'side'])}
snap_match = 0; snap_missing = 0; snap_exact = 0; snap_maxdiff = 0.0
for r in legs:
    k = (r['kalshi_ticker'], r['side'])
    if k not in snap_groups:
        snap_missing += 1; continue
    g = snap_groups[k]
    j = (g['minutes_to_tip'] - float(r['quote_minutes_before_start'])).abs().idxmin()
    diff = abs(float(g.loc[j, 'ask']) - float(r['ask']))
    snap_maxdiff = max(snap_maxdiff, diff)
    snap_exact += int(diff < 1e-9)
    snap_match += 1

# odds_hist read-only inspection summary
odds_meta = {}
try:
    import sqlite3
    con = sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro', uri=True)
    con.execute('PRAGMA query_only=ON')
    cur = con.cursor()
    rows = cur.execute("select sport, count(*), min(commence_time), max(commence_time) from events group by 1").fetchall()
    odds_meta = {'sports': {x[0]: {'events': x[1], 'min': x[2], 'max': x[3]} for x in rows}}
    con.close()
except Exception as e:
    odds_meta = {'error': str(e)}

summary = {
    'input_counts': {
        'export_rows_total': len(all_legs),
        'export_nhl_rows': sum(1 for r in all_legs if r.get('sport') == 'NHL'),
        'nhl_stat_family_leg_type': {f'{k[0]}|{k[1]}': v for k, v in nhl_other.items()},
        'nhl_game_total_legs': len(legs),
        'nhl_game_total_unique_games': int(len(set(r['game'] for r in legs))),
        'nhl_game_total_dates': int(len(set(r['date'] for r in legs))),
        'nhl_game_total_date_min': min(r['date'] for r in legs),
        'nhl_game_total_date_max': max(r['date'] for r in legs),
        'nhl_game_total_sides': dict(collections.Counter(r['side'] for r in legs)),
        'nhl_game_total_suffixes': dict(collections.Counter(int(r['kalshi_ticker'].split('-')[-1]) for r in legs)),
        'team_total_rows_in_export': sum(1 for r in all_legs if r.get('sport') == 'NHL' and 'team_total' in str(r.get('leg_type'))),
    },
    'join_counts': {
        'matched_to_nhl_games': int(len(legs) - len(match_fail)),
        'matched_to_goalie_config': int(len(df)),
        'extended_dec26_rows': int(df.extended_dec26.sum()),
        'gm_rows': len(gm),
        'gm_date_min': min(g['d'] for g in gm.values()),
        'gm_date_max': max(g['d'] for g in gm.values()),
        'nhl_games_rows_filtered': int(len(ng)),
        'nhl_games_date_max': str(ng['date'].max()),
        'goalie_games_rows': len(gg),
        'goalie_games_date_max': max(x['d'] for x in gg),
        'unjoined_examples': [r['game'] for r in match_fail[:5]],
    },
    'split_counts': df.groupby(['split', 'side']).size().reset_index(name='n').to_dict('records'),
    'train_rows': int((df.date <= '2026-09-30').sum()),
    'cutoffs': {
        'prior_seasons': '2024-25 and 2025-26',
        'prior_q_n': len(prior_q),
        'median_q_prior': medq_prior,
        'median_save_prior': save_med_prior,
        'median_q_2026_sample_sensitivity': medq_2026,
        'qsum80_prior': qsum80,
        'qsum20_prior': qsum20,
        'lgr_final_used_dec26': lgr_final,
    },
    'strict_status': strict_summary,
    'key_stats': {
        'NO_all': {'test': leg_stats(df[NO & (df.split == 'test')]), 'holdout': leg_stats(df[NO & (df.split == 'holdout')])},
        'NO_both_confirmed_above_med_save': {
            'test': leg_stats(df[NO & df.save_both_above_prior & (df.split == 'test')]),
            'holdout': leg_stats(df[NO & df.save_both_above_prior & (df.split == 'holdout')]),
        },
        'NO_both_confirmed_avg_above_med_save': {
            'test': leg_stats(df[NO & df.save_avg_above_prior & (df.split == 'test')]),
            'holdout': leg_stats(df[NO & df.save_avg_above_prior & (df.split == 'holdout')]),
        },
        'NO_strict_both_confirmed': {
            'test': leg_stats(df[NO & df.status_any & df.status_both_confirmed & (df.split == 'test')]),
            'holdout': leg_stats(df[NO & df.status_any & df.status_both_confirmed & (df.split == 'holdout')]),
        },
        'NO_strict_confirmed_above_med_save': {
            'test': leg_stats(df[NO & df.status_both_confirmed & df.save_both_above_prior & (df.split == 'test')]),
            'holdout': leg_stats(df[NO & df.status_both_confirmed & df.save_both_above_prior & (df.split == 'holdout')]),
        },
        'YES_all': {'test': leg_stats(df[YES & (df.split == 'test')]), 'holdout': leg_stats(df[YES & (df.split == 'holdout')])},
        'ALL_all': {'test': leg_stats(df[ALL & (df.split == 'test')]), 'holdout': leg_stats(df[ALL & (df.split == 'holdout')])},
    },
    'deltas_NO_taker_net': deltas,
    'book_check': book_check,
    'kalshi_snapshot_check': {
        'file_rows': int(snap_rows),
        'columns': snap_cols,
        'series_rows_nhl_total': int(len(snap)),
        'series_game_start_min': str(snap['game_start_utc'].min()),
        'series_game_start_max': str(snap['game_start_utc'].max()),
        'matched_legs': snap_match,
        'missing_legs': snap_missing,
        'exact_ask_matches': snap_exact,
        'max_abs_ask_diff': snap_maxdiff,
    },
    'odds_hist_readonly_check': odds_meta,
    'config_counts_NO': {
        'clean': int((NO & df.clean).sum()),
        'one_backup': int((NO & df.one_backup).sum()),
        'dual_backup': int((NO & df.dual_backup).sum()),
        'both_n1': int((NO & df.both_n1).sum()),
        'none_n1': int((NO & df.none_n1).sum()),
        'weak_pair': int((NO & df.weak_pair).sum()),
        'strong_pair': int((NO & df.strong_pair).sum()),
        'above_med_save_both': int((NO & df.save_both_above_prior).sum()),
        'above_med_save_avg': int((NO & df.save_avg_above_prior).sum()),
    },
    'taker_fee_formula': '0.07*P*(1-P)',
    'maker_stress_fee_formula': '0.0175*P*(1-P) on same taker fills only; no maker-fill claim',
    'composition': {
        'NO_both_above_med_save_by_split_suffix': (
            df[NO & df.save_both_above_prior].groupby(['split', 'suffix']).size().reset_index(name='n').to_dict('records')),
        'NO_strong_pair_by_split_suffix': (
            df[NO & df.strong_pair].groupby(['split', 'suffix']).size().reset_index(name='n').to_dict('records')),
        'NO_dual_backup_by_split_suffix': (
            df[NO & df.dual_backup].groupby(['split', 'suffix']).size().reset_index(name='n').to_dict('records')),
        'NO_strict_both_confirmed_by_date': (
            df[NO & df.status_any & df.status_both_confirmed].groupby('date').size().to_dict()),
        'NO_strong_pair_games': sorted(df[NO & df.strong_pair]['game'].unique().tolist()),
    },
}

with open(f'{OUT_DIR}/{TAG}_summary.json', 'w') as f:
    json.dump(summary, f, indent=2)
print(json.dumps({k: summary[k] for k in ('input_counts', 'join_counts', 'cutoffs', 'strict_status', 'kalshi_snapshot_check', 'config_counts_NO')}, indent=2))
print('\nKEY STATS')
for k, v in summary['key_stats'].items():
    for sp, st in v.items():
        if st:
            print(f"{k:42s} {sp:7s} n={st['n_legs']:3d} g={st['n_games']:3d} hit={st['hit_pct']:.1f} ask={st['ask_c']:.1f} edge={st['edge_c']:+.2f}±{st['se_edge_c']:.2f} net={st['taker_net_c']:+.2f}±{st['se_net_c']:.2f} roi={st['roi_pct']:+.2f}%")
print('\nDELTAS')
for k, v in deltas.items():
    print(f"{k:36s} diff={v['diff_c']:+.2f}±{v['se_c']:.2f} t={v['t_stat']:+.2f} (n={v['n_sub']} vs {v['n_comp']})")
print('\nLEDGER ROWS', len(ledger_df))
print(ledger_df[ledger_df.split != 'all'][['variant', 'split', 'n_legs', 'hit_pct', 'ask_c', 'taker_net_c', 'se_net_c', 'roi_pct', 't_stat']].round(2).to_string(index=False))
print('\nBOOK CHECK', json.dumps(book_check, indent=2))
print('\nODDS HIST', json.dumps(odds_meta, indent=2))
