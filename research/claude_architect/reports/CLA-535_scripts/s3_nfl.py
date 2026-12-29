"""CLA-535 S3: NFL analog of transition vs half-court = situation-neutral tempo (hurry-up) and
sudden-change (post-turnover) drives. ESPN summaries (data/raw/grading/espn_nfl_*.json plus the Dec 15
guardian backfill), nflverse data/raw/nfl_games.csv (closing spread/total), CLA-081 preds.jsonl rung
probabilities. Holdout: any game whose Pacific kickoff date is 2026-12-27 or later is skipped before parsing plays.
Writes nfl_tempo_games.jsonl and res_nfl535.json.
"""
import json, glob, csv, math, collections, datetime
import numpy as np

S = '/workspace/master-betting/research/claude_architect/reports/CLA-535_scripts/'
R = '/workspace/master-betting/research/claude_architect/reports/'
HOLD = '2026-12-27'
FIX = {'WSH': 'WAS', 'LAR': 'LA'}
SNAP = {'Rush', 'Pass Reception', 'Pass Incompletion', 'Sack', 'Passing Touchdown', 'Rushing Touchdown',
        'Pass Interception Return', 'Fumble Recovery (Own)', 'Fumble Recovery (Opponent)', 'Interception Return Touchdown'}
RUNNING = {'Rush', 'Pass Reception'}


def secs(c):
    try:
        m, s = c.split(':'); return int(m) * 60 + int(s)
    except Exception:
        return None


def ptd(iso):
    return (datetime.datetime.strptime(iso[:16], '%Y-%m-%dT%H:%M') - datetime.timedelta(hours=8)).strftime('%Y-%m-%d')


files = sorted(glob.glob('/workspace/master-betting/data/raw/grading/espn_nfl_*.json')) + \
    sorted(glob.glob('/workspace/master-betting/data/_guardian_backfill/2026-12-15/finals/nfl_summary/*.json'))
seen = set(); games = []; skipped = 0
for f in files:
    try:
        d = json.load(open(f))
    except Exception:
        continue
    gid = d['header']['id']
    if gid in seen:
        continue
    comp = d['header']['competitions'][0]
    if ptd(comp['date']) >= HOLD:
        skipped += 1
        continue
    seen.add(gid)
    tm = {c['team']['id']: FIX.get(c['team']['abbreviation'], c['team']['abbreviation']) for c in comp['competitors']}
    ha = {c['homeAway']: FIX.get(c['team']['abbreviation'], c['team']['abbreviation']) for c in comp['competitors']}
    sc = {FIX.get(c['team']['abbreviation'], c['team']['abbreviation']): float(c.get('score') or 0) for c in comp['competitors']}
    T = {t: collections.Counter() for t in tm.values()}
    gaps = {t: [] for t in tm.values()}
    drives = d.get('drives', {}).get('previous', [])
    prev_result = None; prev_team = None
    for dv in drives:
        t = FIX.get(dv.get('team', {}).get('abbreviation'), dv.get('team', {}).get('abbreviation'))
        if t not in T:
            continue
        T[t]['drives'] += 1
        if prev_team is not None and prev_team != t and prev_result in ('INT', 'FUMBLE', 'INT TD', 'FUMBLE TD', 'DOWNS'):
            T[t]['sudden'] += 1
            T[t]['sudden_pts'] += 7 if dv.get('result') == 'TD' else (3 if dv.get('result') == 'FG' else 0)
        T[t]['drive_pts'] += 7 if dv.get('result') == 'TD' else (3 if dv.get('result') == 'FG' else 0)
        prev_result, prev_team = dv.get('result'), t
        last = None
        for p in dv.get('plays', []):
            ty = p.get('type', {}).get('text')
            txt = p.get('text', '') or ''
            per = p.get('period', {}).get('number')
            ck = secs(p.get('clock', {}).get('displayValue', ''))
            if ty in SNAP:
                T[t]['snaps'] += 1
                T[t]['nohuddle_txt'] += 'No Huddle' in txt
                if (p.get('statYardage') or 0) >= 20:
                    T[t]['explosive'] += 1
                hs, as_ = p.get('homeScore', 0) or 0, p.get('awayScore', 0) or 0
                diff = (hs - as_) if t == ha.get('home') else (as_ - hs)
                neutral = per in (1, 2, 3) and abs(diff) <= 8 and not (per == 2 and ck is not None and ck <= 120)
                if neutral:
                    T[t]['neutral_snaps'] += 1
                if last is not None and neutral and last['per'] == per and last['ty'] in RUNNING and ck is not None and last['ck'] is not None:
                    g = last['ck'] - ck
                    if 0 < g <= 60:
                        gaps[t].append(g)
                last = {'per': per, 'ck': ck, 'ty': ty} if not p.get('scoringPlay') else None
            elif ty in ('Penalty', 'Timeout', 'Official Timeout', 'Two-minute warning', 'End Period'):
                last = None
    row = {'gid': gid, 'd': ptd(comp['date']), 'ts': comp['date'], 'week': d['header'].get('week'),
           'home': ha.get('home'), 'away': ha.get('away'), 'T': {}}
    for t in T:
        g = sorted(gaps[t])
        base0 = {k: 0 for k in ('drives', 'sudden', 'sudden_pts', 'drive_pts', 'snaps', 'nohuddle_txt', 'explosive', 'neutral_snaps')}
        row['T'][t] = {**base0, **T[t], 'pts': sc[t], 'n_gap': len(g), 'gap_med': g[len(g) // 2] if g else None,
                       'gap_mean': float(np.mean(g)) if g else None, 'fast_share': (sum(x <= 22 for x in g) / len(g)) if g else None}
    games.append(row)
games.sort(key=lambda r: r['ts'])
with open(S + 'nfl_tempo_games.jsonl', 'w') as fo:
    for r in games:
        fo.write(json.dumps(r) + '\n')

OUT = {'games': len(games), 'skipped_holdout': skipped, 'weeks': sorted(set(r['week'] for r in games))}
allT = [t for r in games for t in r['T'].values()]
OUT['totals'] = {k: sum(t.get(k, 0) for t in allT) for k in ('snaps', 'neutral_snaps', 'nohuddle_txt', 'explosive', 'drives', 'sudden', 'sudden_pts', 'drive_pts')}
OUT['totals']['gap_mean_all'] = float(np.mean([t['gap_mean'] for t in allT if t['gap_mean']]))
OUT['totals']['pts_per_drive'] = OUT['totals']['drive_pts'] / OUT['totals']['drives']
OUT['totals']['pts_per_sudden_drive'] = OUT['totals']['sudden_pts'] / max(OUT['totals']['sudden'], 1)

# persistence (split half by game parity per team)
TG = collections.defaultdict(list)
for r in games:
    for t, v in r['T'].items():
        o = [x for x in r['T'] if x != t][0]
        TG[t].append({**v, 'snapsA': r['T'][o]['snaps'], 'ptsA': r['T'][o]['pts']})


def corr(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float)
    return float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 else None


pers = {}
for name, fn in (('gap_mean', lambda h: np.mean([x['gap_mean'] for x in h if x['gap_mean']])),
                 ('fast_share', lambda h: np.mean([x['fast_share'] for x in h if x['fast_share'] is not None])),
                 ('snaps_pg', lambda h: np.mean([x['snaps'] for x in h])),
                 ('nohuddle_share', lambda h: sum(x['nohuddle_txt'] for x in h) / sum(x['snaps'] for x in h)),
                 ('explosive_rate', lambda h: sum(x['explosive'] for x in h) / sum(x['snaps'] for x in h)),
                 ('sudden_pg', lambda h: np.mean([x['sudden'] for x in h])),
                 ('pts_pg', lambda h: np.mean([x['pts'] for x in h]))):
    xs, ys = [], []
    for t, rows in TG.items():
        if len(rows) >= 4:
            xs.append(fn(rows[0::2])); ys.append(fn(rows[1::2]))
    r = corr(xs, ys)
    pers[name] = {'teams': len(xs), 'r_half': r, 'sb': 2 * r / (1 + r) if r is not None else None}
OUT['persistence'] = pers
gz = [r for r in games if sum(v['nohuddle_txt'] for v in r['T'].values()) == 0]
OUT['nohuddle_feed_check'] = {'games_with_zero_tags': len(gz), 'games': len(games),
                              'corr_team_game_nohuddle_share_vs_gap': corr(
                                  [v['nohuddle_txt'] / v['snaps'] for r in games for v in r['T'].values() if v['gap_mean'] and v['snaps']],
                                  [v['gap_mean'] for r in games for v in r['T'].values() if v['gap_mean'] and v['snaps']])}

# as-of team tempo (strictly earlier Pacific dates)
asof = {}
hist = collections.defaultdict(list)
for r in games:
    for t in r['T']:
        h = hist[t]
        if len(h) >= 2:
            asof[(r['gid'], t)] = {'gap': float(np.mean([x['gap_mean'] for x in h if x['gap_mean']])),
                                   'fast': float(np.mean([x['fast_share'] for x in h if x['fast_share'] is not None])),
                                   'snaps': float(np.mean([x['snaps'] for x in h])), 'n': len(h),
                                   'nh': sum(x['nohuddle_txt'] for x in h) / max(sum(x['snaps'] for x in h), 1)}
    for t, v in r['T'].items():
        hist[t].append(v)

# closing lines from nflverse
lines = {}
for row in csv.DictReader(open('/workspace/master-betting/data/raw/nfl_games.csv')):
    if row['season'] != '2026' or not row['total_line']:
        continue
    lines[(row['gameday'], row['home_team'], row['away_team'])] = (float(row['spread_line']), float(row['total_line']), row['week'])
gl = []
for r in games:
    a, h = r['away'], r['home']
    fa, fh = asof.get((r['gid'], a)), asof.get((r['gid'], h))
    key = None
    for k in lines:
        if k[1] == h and k[2] == a and abs((datetime.date.fromisoformat(k[0]) - datetime.date.fromisoformat(r['d'])).days) <= 1:
            key = k
    if not key or not fa or not fh:
        continue
    sp, tot, wk = lines[key]
    ih, ia = (tot + sp) / 2, (tot - sp) / 2
    gl.append({'d': r['d'], 'tot_res': r['T'][h]['pts'] + r['T'][a]['pts'] - tot, 'tot': tot,
               'pace_idx': -(fa['gap'] + fh['gap']), 'nh_idx': fa['nh'] + fh['nh'], 'snaps_idx': fa['snaps'] + fh['snaps'],
               'snaps_real': r['T'][h]['snaps'] + r['T'][a]['snaps'],
               'team': [(r['T'][h]['pts'] - ih, -fh['gap'], r['T'][h]['snaps']), (r['T'][a]['pts'] - ia, -fa['gap'], r['T'][a]['snaps'])]})


def slope(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    z = (x - x.mean()) / x.std()
    X = np.column_stack([np.ones_like(z), z]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    Xi = np.linalg.inv(X.T @ X); V = Xi @ (X.T * e ** 2) @ X @ Xi
    return {'b_per_sd': float(b[1]), 'se': float(math.sqrt(V[1, 1])), 'z': float(b[1] / math.sqrt(V[1, 1])), 'n': len(x)}


OUT['totals_link'] = {'games': len(gl),
                      'pace_idx_vs_total_residual': slope([g['pace_idx'] for g in gl], [g['tot_res'] for g in gl]) if len(gl) > 10 else None,
                      'pace_idx_vs_realised_snaps': slope([g['pace_idx'] for g in gl], [g['snaps_real'] for g in gl]) if len(gl) > 10 else None,
                      'pace_idx_vs_close_total': corr([g['pace_idx'] for g in gl], [g['tot'] for g in gl]) if len(gl) > 10 else None,
                      'team_pace_vs_team_total_residual': slope([t[1] for g in gl for t in g['team']], [t[0] for g in gl for t in g['team']]) if len(gl) > 10 else None,
                      'nh_idx_vs_total_residual': slope([g['nh_idx'] for g in gl], [g['tot_res'] for g in gl]) if len(gl) > 10 else None,
                      'nh_idx_vs_realised_snaps': slope([g['nh_idx'] for g in gl], [g['snaps_real'] for g in gl]) if len(gl) > 10 else None,
                      'nh_idx_vs_close_total': corr([g['nh_idx'] for g in gl], [g['tot'] for g in gl]) if len(gl) > 10 else None,
                      'over_by_14plus_rate_by_pace_tercile': None}
if len(gl) > 30:
    xs = sorted(g['pace_idx'] for g in gl); c1, c2 = xs[len(xs) // 3], xs[2 * len(xs) // 3]
    OUT['totals_link']['over_by_14plus_rate_by_pace_tercile'] = [
        {'n': len(c), 'mean_res': float(np.mean([g['tot_res'] for g in c])), 'over14': float(np.mean([g['tot_res'] >= 14 for g in c])),
         'under14': float(np.mean([g['tot_res'] <= -14 for g in c]))}
        for c in ([g for g in gl if g['pace_idx'] < c1], [g for g in gl if c1 <= g['pace_idx'] < c2], [g for g in gl if g['pace_idx'] >= c2])]

# player rungs: CLA-081 preds (2026 rows) offset by own-team as-of pace
wk_team = {}
for r in games:
    for t in r['T']:
        if (r['gid'], t) in asof:
            wk_team[(r['week'], t)] = asof[(r['gid'], t)]
P = []
for l in open(R + 'CLA-081_scripts/preds.jsonl'):
    x = json.loads(l)
    if x.get('kind') != 'p' or x.get('s') != 2026:
        continue
    f = wk_team.get((x['w'], x['tm']))
    if not f:
        continue
    for k, y, p in zip(x['ks'], x['y'], x['p2']):
        if p is None:
            continue
        reg = 'floor' if p >= 0.6 else ('tail' if 0.03 <= p < 0.25 else None)
        if reg:
            P.append({'mk': x['mk'], 'reg': reg, 'w': x['w'], 'g': x['g'], 'y': y, 'p': min(max(p, 0.005), 0.995), 'pace': -f['gap'], 'snaps': f['snaps'], 'nh': f['nh']})


def lg(p): return math.log(p / (1 - p))


def score_test(rows, feat):
    """one-step score statistic for an offset slope on the standardised feature, clustered by game"""
    if len(rows) < 40:
        return None
    x = np.array([r[feat] for r in rows]); z = (x - x.mean()) / x.std()
    e = np.array([r['y'] - r['p'] for r in rows]); w = np.array([r['p'] * (1 - r['p']) for r in rows])
    U = collections.defaultdict(float)
    for zi, ei, r in zip(z, e, rows):
        U[r['g']] += zi * ei
    u = np.array(list(U.values()))
    return {'n': len(rows), 'games': len(u), 'hit': float(np.mean([r['y'] for r in rows])), 'p': float(np.mean([r['p'] for r in rows])),
            'slope_logit_per_sd': float((z * e).sum() / (w * z * z).sum()), 'z': float(u.sum() / math.sqrt((u ** 2).sum()))}


OUT['player_rungs'] = {'rows': len(P), 'weeks': sorted(set(r['w'] for r in P))}
for mk in ('ry', 'recy', 'rec'):
    for reg in ('floor', 'tail'):
        rr = [r for r in P if r['mk'] == mk and r['reg'] == reg]
        OUT['player_rungs'][mk + '_' + reg] = {'pace': score_test(rr, 'pace'), 'nohuddle': score_test(rr, 'nh')}
json.dump(OUT, open(S + 'res_nfl535.json', 'w'), indent=1)
print(json.dumps(OUT, indent=1))
