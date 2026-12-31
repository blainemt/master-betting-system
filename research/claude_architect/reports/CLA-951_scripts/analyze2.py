#!/usr/bin/env python3
"""CLA-951 analysis part 2.
(1) continuous run-churn walk-forward (intercept, intercept + slope) by class and band
(2) robustness of the one lead (unchanged NO ceiling in a high-churn run)
(3) logger-level outage days vs slate calibration
(4) forward (Dec 27-29) flag rates, outcome-free
(5) run status at PLACEMENT time for real placed ticket-legs (Dec 1-26), incl. *PROT floors
(6) run status board for the newest run
Inputs: p951.jsonl, fwd951.jsonl, runs951.jsonl, CLA-695_scripts/pl695.jsonl,
        data/real_kalshi_combos.jsonl (placement rows with slate_date <= 2026-12-26 only: ticket -> placed_at).
"""
import json, math, collections, statistics, bisect
from datetime import datetime, timezone, timedelta

REP = '/workspace/master-betting/research/claude_architect/reports'
D = REP + '/CLA-951_scripts'
PT = timezone(timedelta(hours=-8))
P = [json.loads(l) for l in open(D + '/p951.jsonl')]
F = [json.loads(l) for l in open(D + '/fwd951.jsonl')]
R = [json.loads(l) for l in open(D + '/runs951.jsonl')]
OUT = {}


def prep(r):
    a, b = r['a'], r.get('b')
    r['two'] = int(b is not None and b >= 0.30 and a is not None and 0 < a < 1 and b <= a)
    r['m'] = (a + b) / 2 if r['two'] else None
    r['w'] = round((a - b) * 100) if r['two'] else None
    return r


def lgt(p):
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def expit(x):
    return 1 / (1 + math.exp(-x))


def clus(rows, val):
    n = len(rows)
    vs = [val(r) for r in rows]
    mu = sum(vs) / n
    by = collections.defaultdict(float)
    for r, v in zip(rows, vs):
        by[r['d']] += v - mu
    k = len(by)
    se = math.sqrt(sum(x * x for x in by.values()) * (k / (k - 1) if k > 1 else 1)) / n
    return mu, se, k


def cell(rows, base='m'):
    if not rows:
        return {'n': 0}
    n = len(rows)
    hit = sum(r['y'] for r in rows) / n
    mu, se, k = clus(rows, lambda r: r['y'] - r[base])
    return {'n': n, 'dates': k, 'hit': round(100 * hit, 1), 'base': round(100 * sum(r[base] for r in rows) / n, 1),
            'ask': round(100 * sum(r['a'] for r in rows) / n, 1), 'res': round(100 * mu, 2), 'se': round(100 * se, 2)}


P = [prep(r) for r in P]
F = [prep(r) for r in F]
U = [r for r in P if r.get('y') is not None and r['two'] and r['m'] >= 0.85]
for r in U:
    r['_l'] = lgt(r['m'])
dates = sorted(set(r['d'] for r in U))
CLS = {'ALL': lambda r: True, 'yes_floor': lambda r: r['cls'] == 'yes_floor', 'no_ceiling': lambda r: r['cls'] == 'no_ceiling',
       'tail_total': lambda r: r['cls'] == 'total', 'spread_ml': lambda r: r['cls'] in ('spread', 'ml')}


# ---------- (1) continuous churn walk-forward
def fit2(rows, slope=True):
    a = b = 0.0
    for _ in range(40):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for r in rows:
            x = r['ch'] - 0.5
            p = expit(r['_l'] + a + (b * x if slope else 0.0))
            e = r['y'] - p
            v = p * (1 - p)
            g0 += e
            h00 += v
            if slope:
                g1 += e * x
                h01 += v * x
                h11 += v * x * x
        if not slope:
            st = g0 / max(h00, 1e-9)
            a += max(min(st, 1), -1)
            if abs(st) < 1e-7:
                break
            continue
        h00 += 1e-6
        h11 += 1e-6
        det = h00 * h11 - h01 * h01
        if abs(det) < 1e-12:
            break
        da = (h11 * g0 - h01 * g1) / det
        db = (-h01 * g0 + h00 * g1) / det
        a += max(min(da, 1), -1)
        b += max(min(db, 2), -2)
        if abs(da) + abs(db) < 1e-7:
            break
    return a, b


def wf2(fn):
    rows = [r for r in U if fn(r) and r['ch'] is not None]
    by = collections.defaultdict(list)
    for r in rows:
        by[r['d']].append(r)
    per = []
    n = 0
    ab = None
    for k, d in enumerate(dates):
        if k < 5 or d not in by:
            continue
        tr = [r for r in rows if r['d'] < d]
        if len(tr) < 200:
            continue
        a1, _ = fit2(tr, slope=False)
        a2, b2 = fit2(tr, slope=True)
        ab = (a1, a2, b2)
        s0 = s1 = s2 = 0.0
        for r in by[d]:
            p0 = min(max(r['m'], 0.005), 0.995)
            p1 = expit(r['_l'] + a1)
            p2 = expit(r['_l'] + a2 + b2 * (r['ch'] - 0.5))
            s0 += (r['y'] - p0) ** 2
            s1 += (r['y'] - p1) ** 2
            s2 += (r['y'] - p2) ** 2
        per.append((s1 - s0, s2 - s0, s2 - s1))
        n += len(by[d])
    if len(per) < 4:
        return None
    K = len(per)
    def t(ix):
        xs = [x[ix] for x in per]
        mu = sum(xs) / K
        sd = statistics.pstdev(xs) * math.sqrt(K / (K - 1))
        return round(mu / (sd / math.sqrt(K)), 2) if sd > 0 else 0.0
    return {'n_test': n, 'test_dates': K, 'last_fit(a_only,a,b)': [round(x, 3) for x in ab],
            'dBrier_intercept': round(sum(x[0] for x in per) / n, 6), 't_intercept': t(0),
            'dBrier_int_plus_churn': round(sum(x[1] for x in per) / n, 6), 't_int_plus_churn': t(1),
            'dBrier_churn_increment': round(sum(x[2] for x in per) / n, 6), 't_churn_increment': t(2)}


OUT['1_churn_wf'] = {}
for cn, cf in CLS.items():
    for bn, bf in (('m85p', lambda r: True), ('m90p', lambda r: r['m'] >= 0.90)):
        OUT['1_churn_wf'][f'{cn}|{bn}'] = wf2((lambda cf, bf: (lambda r: cf(r) and bf(r)))(cf, bf))

# ---------- (2) robustness of STORMSTALE on NO ceilings
nc = [r for r in U if r['cls'] == 'no_ceiling' and r['ch'] is not None]
third = {d: min(2, i * 3 // len(dates)) for i, d in enumerate(dates)}
rob = {}
for nm, fn in (('unchanged_hi_churn(>=.5)', lambda r: r['ch'] >= 0.5 and not r['chg']), ('changed_hi_churn', lambda r: r['ch'] >= 0.5 and r['chg']),
               ('unchanged_lo_churn(<.5)', lambda r: r['ch'] < 0.5 and not r['chg']), ('changed_lo_churn', lambda r: r['ch'] < 0.5 and r['chg']),
               ('unchanged_churn>=.7', lambda r: r['ch'] >= 0.7 and not r['chg'])):
    rob[nm] = {'m85_90': cell([r for r in nc if fn(r) and r['m'] < 0.90]), 'm90p': cell([r for r in nc if fn(r) and r['m'] >= 0.90]),
               'm85_90_by_third': [cell([r for r in nc if fn(r) and r['m'] < 0.90 and third[r['d']] == t]) for t in range(3)],
               'm85_90_by_sport': {s: cell([r for r in nc if fn(r) and r['m'] < 0.90 and r['s'] == s]) for s in ('nba', 'nhl')}}
OUT['2_stormstale_no_ceiling'] = rob
# change age control: unchanged legs by change-age band, NO ceilings 85-90
OUT['2_change_age_no_ceiling_m85_90'] = {nm: cell([r for r in nc if r['m'] < 0.90 and lo <= r['qa'] < hi]) for nm, lo, hi in
                                         (('qa<60', 0, 60), ('60-180', 60, 180), ('180-360', 180, 360), ('360+', 360, 1e9))}

# ---------- (3) logger-level outage days
all_t = sorted(set(h['t'] for h in R))
by_day = collections.defaultdict(list)
for t in all_t:
    by_day[datetime.fromtimestamp(t, PT).strftime('%Y-%m-%d')].append(t)
day_health = {}
for d, ts in by_day.items():
    day_ts = [t for t in ts if 8 <= datetime.fromtimestamp(t, PT).hour <= 21]
    gaps = [(b - a) / 60 for a, b in zip(day_ts, day_ts[1:])]
    day_health[d] = {'runs': len(ts), 'max_gap_8_21h': round(max(gaps)) if gaps else None}
OUT['3_logger_days'] = {d: day_health.get(d, {'runs': 0, 'max_gap_8_21h': None}) for d in dates}
bad_days = set(d for d in dates if day_health.get(d, {'runs': 0})['runs'] <= 6 or (day_health[d]['max_gap_8_21h'] or 0) > 180)
m90 = [r for r in U if r['m'] >= 0.90]
OUT['3_outage_days_vs_calibration'] = {'outage_days': sorted(bad_days),
    'on': {cn: cell([r for r in m90 if r['d'] in bad_days and cf(r)]) for cn, cf in CLS.items()},
    'off': {cn: cell([r for r in m90 if r['d'] not in bad_days and cf(r)]) for cn, cf in CLS.items()}}
# day after an outage day (catch-up day)
after = set()
for i, d in enumerate(dates[1:], 1):
    if dates[i - 1] in bad_days and d not in bad_days:
        after.add(d)
OUT['3_day_after_outage'] = {'days': sorted(after), 'ALL_m90p': cell([r for r in m90 if r['d'] in after])}

# ---------- (4) forward rates, Dec 27-29 only (decision time already passed), no outcomes on disk in fwd951
def flags(r):
    f = {'R_GAP': int(r['lg'] > 90), 'R_CHURN': int(r['ch'] is not None and r['ch'] >= 0.5), 'R_THIN': int(r['cpgr'] is not None and r['cpgr'] < 0.6),
         'R_POSTGAP': int(r['pg'] is not None and r['pg'] > 180), 'R_SPARSE': int(r['n6'] <= 2)}
    f['R_STORMSTALE'] = int(f['R_CHURN'] and not r['chg'])
    f['R_ANY'] = int(any(f[k] for k in ('R_GAP', 'R_CHURN', 'R_THIN', 'R_POSTGAP', 'R_SPARSE')))
    f['W5'] = int(r['w'] is not None and r['w'] >= 5)
    return f
def rates(rows):
    c = collections.Counter()
    for r in rows:
        c['n'] += 1
        for k, v in flags(r).items():
            c[k] += v
    return {k: (c[k] if k == 'n' else round(100 * c[k] / max(1, c['n']), 1)) for k in ['n', 'R_GAP', 'R_CHURN', 'R_THIN', 'R_POSTGAP', 'R_SPARSE', 'R_STORMSTALE', 'R_ANY', 'W5']}
FW = [r for r in F if r['two'] and r['m'] >= 0.85 and r['d'] <= '2026-12-29']
OUT['4_forward_rates'] = {'history_dec03_26': {s: rates([r for r in U if r['s'] == s]) for s in ('nba', 'ncaab', 'nhl')},
                          'forward_dec27_29': {s: rates([r for r in FW if r['s'] == s]) for s in ('nba', 'ncaab', 'nhl')},
                          'forward_by_date': {d: rates([r for r in FW if r['d'] == d]) for d in sorted(set(r['d'] for r in FW))},
                          'forward_one_sided_ask90': sum(1 for r in F if not r['two'] and r['a'] and r['a'] >= 0.90 and r['d'] <= '2026-12-29'),
                          'forward_ask90': sum(1 for r in F if r['a'] and r['a'] >= 0.90 and r['d'] <= '2026-12-29')}

# ---------- (5) placed ticket-legs: run status at placement
PL = [json.loads(l) for l in open(REP + '/CLA-695_scripts/pl695.jsonl')]
tks = set(r['tk'] for r in PL)
import re
SD_RE = re.compile(r'"slate_date":\s*"(\d{4}-\d{2}-\d{2})"')
TS_RE = re.compile(r'"(?:ts_pt|placed_at)":\s*"(\d{4}-\d{2}-\d{2})')
placed_at = {}
n_place_rows = 0
for ln in open('/workspace/master-betting/data/real_kalshi_combos.jsonl', errors='replace'):
    if '"placed_at"' not in ln and '"ts_pt"' not in ln:
        continue
    if '"legs"' not in ln or '"row_type"' in ln or '"event"' in ln:
        continue  # placement rows only; settlement and leg_grades rows are never parsed here
    mm = SD_RE.search(ln) or TS_RE.search(ln)
    sd = mm.group(1) if mm else ''
    if not sd or sd > '2026-12-26':
        continue  # sealed slates are skipped unparsed
    try:
        r = json.loads(ln)
    except Exception:
        continue
    n_place_rows += 1
    try:
        t = datetime.fromisoformat(r.get('placed_at') or r.get('ts_pt')).timestamp()
    except Exception:
        continue
    for key in ('ticker', 'market_ticker', 'ticket_id', 'mve'):
        v = r.get(key)
        if not isinstance(v, str):
            continue
        for seg in [v] + v.split('-'):
            if seg in tks and seg not in placed_at:
                placed_at[seg] = t
runs_s = collections.defaultdict(list)
hmap = {}
for h in R:
    runs_s[h['s']].append(h['t'])
    hmap[(h['s'], h['t'])] = h
for s in runs_s:
    runs_s[s].sort()
rows = []
for r in PL:
    t = placed_at.get(r['tk'])
    if t is None or r.get('y') is None or r.get('v') or r.get('a') is None:
        continue
    s = r['sp']
    r2 = dict(r)
    r2['base'] = r['mid'] if r.get('mid') is not None else r['a']
    ts = runs_s.get(s)
    if not ts:
        r2['f'] = {'R_NOCOV': 1}
    else:
        i = bisect.bisect_right(ts, t) - 1
        if i < 0:
            r2['f'] = {'R_NOCOV': 1}
        else:
            h = hmap[(s, ts[i])]
            lg = (t - ts[i]) / 60
            n6 = i + 1 - bisect.bisect_right(ts, t - 6 * 3600)
            f = {'R_NOCOV': 0, 'R_GAP': int(lg > 90), 'R_CHURN': int(h['churn'] is not None and h['churn'] >= 0.5),
                 'R_POSTGAP': int(h['pgap'] is not None and h['pgap'] > 180), 'R_SPARSE': int(n6 <= 2)}
            f['R_ANY'] = int(f['R_GAP'] or f['R_CHURN'] or f['R_POSTGAP'] or f['R_SPARSE'])
            r2['f'] = f
            r2['lg'] = lg
    rows.append(r2)
OUT['5_placed_join'] = {'pl695_rows': len(PL), 'tickets': len(tks), 'tickets_with_time': len(placed_at), 'placement_rows_read': n_place_rows,
                        'usable_ticket_legs': len(rows), 'by_sport': dict(collections.Counter(r['sp'] for r in rows)),
                        'nocov': sum(r['f'].get('R_NOCOV', 0) for r in rows)}
LC = {'prot_yes': lambda r: r['lc'] == 'prot_yes', 'prot_yes_96c+': lambda r: r['lc'] == 'prot_yes' and r['a'] >= 0.96,
      'prot_yes_<96c': lambda r: r['lc'] == 'prot_yes' and r['a'] < 0.96, 'no_ceil': lambda r: r['lc'] == 'no_ceil',
      'boosters(game_tot,line,team_tot)': lambda r: r['lc'] in ('game_tot', 'line', 'team_tot'), 'yes_unprot': lambda r: r['lc'] == 'yes_unprot', 'ALL': lambda r: True}
def pcell(rs):
    if not rs:
        return {'n': 0}
    n = len(rs)
    uq = {}
    for r in rs:
        uq.setdefault((r['mt'], r['sd']), r)
    u = list(uq.values())
    mu, se, k = clus(rs, lambda r: r['y'] - r['a'])
    mub, seb, _ = clus(rs, lambda r: r['y'] - r['base'])
    muu, seu, _ = clus(u, lambda r: r['y'] - r['a'])
    return {'ticket_legs': n, 'unique_legs': len(u), 'dates': k, 'hit': round(100 * sum(r['y'] for r in rs) / n, 1), 'ask': round(100 * sum(r['a'] for r in rs) / n, 1),
            'res_ask': round(100 * mu, 2), 'se': round(100 * se, 2), 'res_base': round(100 * mub, 2), 'uniq_res_ask': round(100 * muu, 2), 'uniq_se': round(100 * seu, 2)}
pre90 = [r for r in rows if r['ph'] == 'pre' and r['a'] >= 0.90]
pt = {}
for fl in ('R_ANY', 'R_GAP', 'R_CHURN', 'R_POSTGAP', 'R_SPARSE'):
    for ln, lf in LC.items():
        base = [r for r in pre90 if lf(r) and not r['f'].get('R_NOCOV')]
        on = [r for r in base if r['f'].get(fl)]
        off = [r for r in base if not r['f'].get(fl)]
        if len(on) >= 20:
            pt[f'{fl}|{ln}'] = {'on': pcell(on), 'off': pcell(off)}
for ln, lf in LC.items():
    on = [r for r in pre90 if lf(r) and r['f'].get('R_NOCOV')]
    off = [r for r in pre90 if lf(r) and not r['f'].get('R_NOCOV')]
    if len(on) >= 20:
        pt[f'R_NOCOV(sport not tracked)|{ln}'] = {'on': pcell(on), 'off': pcell(off)}
OUT['5_placed_cells_pre_ask90'] = pt
# walk-forward offset on placed legs (ask as offset)
pdates = sorted(set(r['d'] for r in pre90))
def pwalk(fl, lf):
    on = [r for r in pre90 if lf(r) and r['f'].get(fl)]
    by = collections.defaultdict(list)
    for r in on:
        by[r['d']].append(r)
    per = []
    n = 0
    for k, d in enumerate(pdates):
        if k < 5 or d not in by:
            continue
        tr = [r for r in on if r['d'] < d]
        if len(tr) < 30:
            continue
        dl = 0.0
        for _ in range(30):
            g = h = 0.0
            for r in tr:
                p = expit(lgt(r['a']) + dl)
                g += r['y'] - p
                h += p * (1 - p)
            st = g / max(h, 1e-9)
            dl += max(min(st, 1), -1)
            if abs(st) < 1e-7:
                break
        s = 0.0
        for r in by[d]:
            p0 = min(max(r['a'], 0.005), 0.995)
            p1 = expit(lgt(r['a']) + dl)
            s += (r['y'] - p1) ** 2 - (r['y'] - p0) ** 2
        per.append(s)
        n += len(by[d])
    if len(per) < 4:
        return None
    K = len(per)
    mu = sum(per) / K
    sd = statistics.pstdev(per) * math.sqrt(K / (K - 1))
    return {'n_test': n, 'test_dates': K, 'dBrier_per_leg': round(sum(per) / n, 6), 't': round(mu / (sd / math.sqrt(K)), 2) if sd > 0 else 0.0}
# control: the same class offset WITHOUT the flag (all placed pre legs of the class) shows what the flag adds
OUT['5_placed_wf'] = {f'{fl}|{ln}': pwalk(fl, lf) for fl in ('R_ANY', 'R_CHURN', 'R_SPARSE', 'R_POSTGAP', 'R_GAP') for ln, lf in LC.items()}
for r in pre90:
    r['f']['ALLROWS'] = 1
OUT['5_placed_wf_class_control'] = {ln: pwalk('ALLROWS', lf) for ln, lf in LC.items()}

# ---------- (6) run status board for the newest run of each sport
board = []
for s, ts in runs_s.items():
    h = hmap[(s, ts[-1])]
    board.append({'schema': 'cla951.run_board.v1', 'sport': s, 'run_at_pt': datetime.fromtimestamp(h['t'], PT).isoformat(), 'candidates': h['cand'],
                  'appended': h['app'], 'churn': h['churn'] and round(h['churn'], 3), 'pretip_games': h['ng'], 'cand_per_game': h['cpg'] and round(h['cpg'], 1),
                  'cpg_ratio_vs_expanding_median': h['cpgr'] and round(h['cpgr'], 2), 'prev_run_gap_min': h['pgap'] and round(h['pgap'], 1),
                  'status': 'GREEN' if not ((h['pgap'] or 0) > 180 or (h['cpgr'] is not None and h['cpgr'] < 0.6)) else 'AMBER', 'action': 'TELEMETRY_ONLY'})
OUT['6_run_board_latest'] = board
with open(D + '/run_board_latest.jsonl', 'w') as fh:
    for b in board:
        fh.write(json.dumps(b, separators=(',', ':')) + '\n')
# ---------- (7) post hoc lead check: leg state differs from board state (DEV = changed XOR high-churn run)
def walk1(rows_on):
    by = collections.defaultdict(list)
    for r in rows_on:
        by[r['d']].append(r)
    per = []
    n = 0
    res = []
    for k, d in enumerate(dates):
        if k < 5 or d not in by:
            continue
        tr = [r for r in rows_on if r['d'] < d]
        if len(tr) < 30:
            continue
        dl = 0.0
        for _ in range(30):
            g = h = 0.0
            for r in tr:
                p = expit(r['_l'] + dl)
                g += r['y'] - p
                h += p * (1 - p)
            st = g / max(h, 1e-9)
            dl += max(min(st, 1), -1)
            if abs(st) < 1e-7:
                break
        s = 0.0
        for r in by[d]:
            p0 = min(max(r['m'], 0.005), 0.995)
            s += (r['y'] - expit(r['_l'] + dl)) ** 2 - (r['y'] - p0) ** 2
        per.append(s)
        n += len(by[d])
        res.extend(by[d])
    if len(per) < 4:
        return None
    K = len(per)
    mu = sum(per) / K
    sd = statistics.pstdev(per) * math.sqrt(K / (K - 1))
    o = clus(res, lambda r: r['y'] - r['m'])
    return {'n_test': n, 'test_dates': K, 'dBrier_per_leg': round(sum(per) / n, 6), 't_brier': round(mu / (sd / math.sqrt(K)), 2) if sd > 0 else 0.0,
            'oos_res_pp': round(100 * o[0], 2), 'oos_se_pp': round(100 * o[1], 2)}


dev = {}
for cn, cf in CLS.items():
    for bn, bf in (('m85_90', lambda r: r['m'] < 0.90), ('m90p', lambda r: r['m'] >= 0.90)):
        base = [r for r in U if cf(r) and bf(r) and r['ch'] is not None]
        on = [r for r in base if bool(r['chg']) != (r['ch'] >= 0.5)]
        off = [r for r in base if bool(r['chg']) == (r['ch'] >= 0.5)]
        dev[f'{cn}|{bn}'] = {'on': cell(on), 'off': cell(off), 'wf': walk1(on)}
OUT['7_dev_leg_vs_board'] = dev
FD = [r for r in F if r['two'] and r['d'] <= '2026-12-29' and r['cls'] == 'no_ceiling' and r['ch'] is not None and 0.85 <= r['m'] < 0.90]
OUT['7_forward_dev_no_ceiling_m85_90'] = {'n': len(FD), 'dev_on': sum(1 for r in FD if bool(r['chg']) != (r['ch'] >= 0.5)),
                                          'by_date': dict(collections.Counter(r['d'] for r in FD if bool(r['chg']) != (r['ch'] >= 0.5)))}
OUT['7_runs_per_day_all'] = {d: len(ts) for d, ts in sorted(by_day.items()) if d >= '2026-12-22'}
json.dump(OUT, open(D + '/a951_results2.json', 'w'), indent=1)
for k, v in OUT.items():
    if k[0] in '5' or k.startswith('7_forward'):
        print(k, json.dumps(v))
