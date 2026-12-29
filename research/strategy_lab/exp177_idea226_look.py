"""Exp 177 / IDEA-226 FROZEN forward look (spec exp177_FORWARD_SPEC_idea226.md). Official run: Fri Dec 18 2026 7:00 AM PT (after chalk_capture's 06:00 settle), game nights PT Dec 4..Dec 17.
Part R: receipts (exp177_idea226_forward_log.jsonl). Part C: chalk_capture tight-book parallel check (labelled EXTRA). V-226a: NBA/NFL spread NO, descriptive. Public GET: none here (the logger fetches outcomes).
Env F177_START / F177_END / F177_LOG override for plumbing tests only and mark the output DRY RUN."""
import os, re, json, gzip, glob, collections, datetime
import numpy as np
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; B, SEED = 4000, 226
START = os.environ.get('F177_START', '2026-12-04'); END = os.environ.get('F177_END', '2026-12-17'); OFFICIAL = (START, END) == ('2026-12-04', '2026-12-17')
LOG = os.environ.get('F177_LOG', f'{SD}/exp177_idea226_forward_log.jsonl'); CH = f'{SD}/chalk_capture/data'
def gdate(g): return datetime.datetime.strptime(g[:7], '%y%b%d').strftime('%Y-%m-%d')
def gcode(ev): return ev.split('-')[1]
def stat(rows, seed):
    """rows: list of dict(game, y, a, ...) -> d = hit - ask, game-clustered bootstrap."""
    n = len(rows)
    if n == 0: return dict(n_legs=0)
    by = collections.defaultdict(lambda: [0.0, 0.0, 0]); days = set()
    for r in rows: b = by[r['game']]; b[0] += r['y']; b[1] += r['a']; b[2] += 1; days.add(r['day'])
    G = sorted(by); Y = np.array([by[g][0] for g in G]); A = np.array([by[g][1] for g in G]); N = np.array([by[g][2] for g in G])
    rng = np.random.default_rng(seed); ix = rng.integers(0, len(G), (B, len(G))); ds = (Y[ix].sum(1) - A[ix].sum(1)) / N[ix].sum(1)
    d = float(Y.sum() / N.sum() - A.sum() / N.sum()); dd = sorted(days)
    return dict(date_min=dd[0], date_max=dd[-1], n_days=len(dd), n_games=len(G), n_legs=int(n), mean_ask=round(float(A.sum() / N.sum()), 4), hit=round(float(Y.sum() / N.sum()), 4), d=round(d, 4),
                ci95=[round(float(np.percentile(ds, 2.5)), 4), round(float(np.percentile(ds, 97.5)), 4)], lo90=round(float(np.percentile(ds, 10)), 4), hi90=round(float(np.percentile(ds, 90)), 4), too_short=len(dd) < 14)
def call(side_stats, nights, minlegs, mingames, minnights=14):
    dog, fav = side_stats.get('dog', {}), side_stats.get('fav', {})
    thin = [nm for nm, s in (('dog', dog), ('fav', fav)) if s.get('n_legs', 0) < minlegs or s.get('n_games', 0) < mingames]
    if nights < minnights: return f'TOO SHORT: {nights} nights with settled classified legs (< {minnights}); no call'
    if thin: return f'TOO THIN: side(s) {thin} below {minlegs} legs / {mingames} games; no call'
    ok_dog = dog['hi90'] < 0; ok_fav = fav['lo90'] >= -0.01
    return ('PASS' if ok_dog and ok_fav else 'FAIL') + f' (dog-NO hi90 {dog["hi90"]:+.4f} {"<0 ok" if ok_dog else ">=0 not met"}; fav-NO lo90 {fav["lo90"]:+.4f} {">= -0.01 ok" if ok_fav else "< -0.01 not met"})'
out = dict(DRY_RUN=not OFFICIAL, window=[START, END], seed=SEED, B=B)
# ---------------- Part R: receipts
log = [json.loads(l) for l in open(LOG)] if os.path.exists(LOG) else []
legs = collections.defaultdict(lambda: dict(asks=[], cal=[], nights=set()))
for d in log:
    if d['type'] == 'leg':
        x = legs[d['ticker']]; x['sport'] = d['sport']; x['event'] = d['event']
        if d['ask'] is not None: x['asks'].append(d['ask'])
        if d.get('cal_p') is not None: x['cal'].append(d['cal_p'])
        x['nights'].add(d['night'])
cls = {d['ticker']: d for d in log if d['type'] == 'class'}; res = {d['ticker']: d['result'] for d in log if d['type'] == 'outcome'}
R_rows = collections.defaultdict(list); counts = collections.Counter(); R_nights = collections.defaultdict(set)
for t, x in legs.items():
    g = gcode(x['event']); day = gdate(g)
    if not (START <= day <= END): counts['outside_window'] += 1; continue
    c = cls.get(t, {}).get('cls', 'NO_CLASS_LINE'); sd = 'dog' if c == 'dog' else 'fav' if c == 'fav' else 'unclassified'
    if t not in res: counts[f'unsettled|{x["sport"]}'] += 1; continue
    if not x['asks']: counts['no_ask'] += 1; continue
    y = 1 if res[t] == 'no' else 0; a = float(np.mean(x['asks']))
    R_rows[(x['sport'], sd)].append(dict(game=g, y=y, a=a, c=float(np.mean(x['cal'])) if x['cal'] else None, day=day)); counts[f'scored|{x["sport"]}|{sd}'] += 1
    if sd != 'unclassified': R_nights[x['sport']].add(day)
partR = dict(counts=dict(counts), sports={})
for sp in ('CBB', 'NBA', 'NFL'):
    ss = {sd: stat(R_rows.get((sp, sd), []), SEED + i) for i, sd in enumerate(('dog', 'fav', 'unclassified'))}
    for sd in ('dog', 'fav'):
        cc = [r['c'] for r in R_rows.get((sp, sd), []) if r['c'] is not None]
        if cc: ss[sd]['mean_cal_p'] = round(float(np.mean(cc)), 4); ss[sd]['hit_minus_cal_p_descriptive'] = round(ss[sd]['hit'] - float(np.mean(cc)), 4)
    partR['sports'][sp] = dict(by_side=ss, n_nights_classified=len(R_nights[sp]))
cbbR = partR['sports']['CBB']
partR['CBB_verdict'] = call(cbbR['by_side'], cbbR['n_nights_classified'], 150, 60) + '  [PRIMARY, receipts]'
out['part_R_receipts'] = partR
# ---------------- Part C: chalk_capture parallel check (EXTRA)
snaps = []
for fp in sorted(glob.glob(f'{CH}/snap_*.jsonl.gz')):
    with gzip.open(fp, 'rt') as fh: snaps += [json.loads(l) for l in fh if l.strip()]
settled = {}
if os.path.exists(f'{CH}/settled.jsonl'):
    for l in open(f'{CH}/settled.jsonl'):
        r = json.loads(l)
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): settled[r['ticker']] = r['result']
def occ_day(r):
    return (datetime.datetime.fromisoformat(r['occ'].replace('Z', '+00:00')) - datetime.timedelta(hours=8)).strftime('%Y-%m-%d')   # PT (UTC-8 in Dec)
best = {}
for r in snaps:
    if r['mtype'] != 'SPREAD' or r['spread'] > .05 or r['ask'] < .88 or not (START <= occ_day(r) <= END): continue
    k = (r['ticker'], r['side']); sc = abs(r['hours_to_occ'] - 5)
    if k not in best or sc < best[k][0]: best[k] = (sc, r)
sel = [v[1] for v in best.values()]
byev = collections.defaultdict(list)
for r in sel: byev[r['event']].append(r)
def team_of(t): return re.match(r'^(.*?)(\d+)$', t.split('-')[2]).group(1)
favof = {}
for ev, rs in byev.items():
    yes = {team_of(r['ticker']) for r in rs if r['side'] == 'yes'}
    if len(yes) == 1: favof[ev] = (list(yes)[0], 'rule1_yes_row'); continue
    if len(yes) > 1: continue
    mk = {}
    for r in rs:
        if r['side'] == 'no': tm = team_of(r['ticker']); mk[tm] = min(mk.get(tm, 1e9), r['strike'])
    if len(mk) == 2:
        (t1, k1), (t2, k2) = sorted(mk.items())
        if k1 != k2: favof[ev] = ((t1 if k1 > k2 else t2), 'rule2_min_strike')
C_rows = collections.defaultdict(list); Ccounts = collections.Counter(); C_days = collections.defaultdict(set)
for r in sel:
    if r['side'] != 'no': continue
    sp = r['sport']
    if r['ticker'] not in settled: Ccounts[f'unsettled|{sp}'] += 1; continue
    f_ = favof.get(r['event']); sd = 'unclassified' if not f_ else ('fav' if team_of(r['ticker']) == f_[0] else 'dog')
    C_rows[(sp, sd)].append(dict(game=gcode(r['event']), y=1 if settled[r['ticker']] == 'no' else 0, a=r['ask'], day=occ_day(r))); Ccounts[f'scored|{sp}|{sd}'] += 1
    if sd != 'unclassified': C_days[sp].add(occ_day(r))
partC = dict(label='EXTRA parallel check (chalk_capture tight books, ask >= .88 because capture.py floors at .88; NOT the Exp 166 ask >= .80 universe)', counts=dict(Ccounts), sports={})
for sp in ('CBB', 'NBA', 'NFL'):
    ss = {sd: stat(C_rows.get((sp, sd), []), SEED + 10 + i) for i, sd in enumerate(('dog', 'fav', 'unclassified'))}
    partC['sports'][sp] = dict(by_side=ss, n_days_classified=len(C_days[sp]))
cC = partC['sports']['CBB']; partC['CBB_verdict'] = call(cC['by_side'], cC['n_days_classified'], 300, 100) + '  [EXTRA, chalk_capture]'
out['part_C_chalk'] = partC
out['verdict_summary'] = dict(receipts_CBB=partR['CBB_verdict'], chalk_CBB=partC['CBB_verdict'], V226a='NBA/NFL descriptive only (no pass rule): see part_R_receipts / part_C_chalk sports NBA, NFL')
fn = f'{SD}/exp177_idea226_look_results.json' if OFFICIAL else f'{SD}/exp177_idea226_look_DRYRUN_{START}_{END}.json'
json.dump(out, open(fn, 'w'), indent=1, default=str); print(json.dumps(out['verdict_summary'], indent=1)); print('wrote', fn)
