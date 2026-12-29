"""MR-55 D2/D3 builder: served 2026-27 pmfs joined to realized box stats. Writes /tmp/mr55/d2_<stat>.npz and /tmp/mr55/d3_snaps.pkl (Dec 10 snapshots, pmf for legs)."""
import json, glob, os, sys, pickle, collections
import numpy as np
ROOT = '/workspace/master-betting'
MK = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes'}
KMAX = {'points': 90, 'rebounds': 50, 'assists': 40, 'threes': 22}
# realized
real = {}   # (event_id, athlete_id) -> dict
for pat in ('data/raw/nba_box/*.json', 'data/raw/nba_v2/box/*.json'):
    for f in glob.glob(f'{ROOT}/{pat}'):
        d = json.load(open(f))
        if d['date'] < '2026-10-20': continue
        for t in d['players']:
            for s in t.get('statistics', [])[:1]:
                keys = s.get('keys') or []
                for a in s.get('athletes', []):
                    st = a.get('stats') or []
                    if a.get('didNotPlay') or len(st) != len(keys): continue
                    v = dict(zip(keys, st))
                    try: mins = float(v['minutes'])
                    except Exception: continue
                    if mins <= 0: continue
                    num = lambda k: float(v[k]) if v.get(k) not in (None, '', '--') else 0.0
                    th = float(str(v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '0-0')).split('-')[0] or 0)
                    real[(str(d['id']), str(a['athlete']['id']))] = dict(minutes=mins, points=num('points'), rebounds=num('rebounds'), assists=num('assists'), threes=th)
print('realized player-games', len(real))
snap = {}   # key -> (built_at, rec)
dec10 = {}  # all Dec 10 files keyed file -> {key: rec}
files = sorted(glob.glob(f'{ROOT}/data/predictions/nba_2026-1*.json'))
files = [f for f in files if not f.endswith('provenance.json') and 'bak' not in f]
nskip = collections.Counter()
for f in files:
    try: d = json.load(open(f))
    except Exception as e: nskip['bad_json'] += 1; continue
    if not isinstance(d, dict) or 'players' not in d: nskip['noplayers'] += 1; continue
    base = os.path.basename(f)
    for k, p in d['players'].items():
        key = (str(p.get('event_id')), str(p.get('athlete_id')))
        built = p.get('forecast_built_at') or d.get('generated'); tip = p.get('game_tip_utc')
        rec = dict(date=d['date'], tip=tip, built=built, status=str(p.get('injury_effective_status')), cold=bool(p.get('cold_start')), team=p.get('team'), name=p.get('display'),
                   mk={m: dict(mean=v.get('mean'), pmf=np.array(v['pmf'], dtype=np.float64)) for m, v in p['markets'].items() if m in MK and v.get('pmf')}, file=base)
        if d['date'] == '2026-12-10':
            dec10.setdefault(base, {})[key] = rec
        if tip and built and built.replace('Z', '+00:00') >= tip.replace('Z', '+00:00') if (tip and built) else False: nskip['after_tip'] += 1; continue
        if key not in snap or snap[key][0] < built: snap[key] = (built, rec)
print('files', len(files), 'snapshot keys', len(snap), dict(nskip))
rows = {s: [] for s in MK.values()}
cnt = collections.Counter()
for key, (built, r) in snap.items():
    if r['date'] >= '2026-12-10': continue
    if key not in real: cnt['no_box'] += 1; continue
    if r['cold']: cnt['cold'] += 1; continue
    if r['status'].strip().lower() == 'out': cnt['out'] += 1; continue
    for m, s in MK.items():
        if m not in r['mk']: continue
        pmf = r['mk'][m]['pmf']
        if len(pmf) == 1: cnt['degenerate'] += 1; continue
        rows[s].append((key[0], key[1], r['date'], real[key][s], r['mk'][m]['mean'], pmf, real[key]['minutes']))
        cnt['kept_'+s] += 1
print(dict(cnt))
for s, L in rows.items():
    K = KMAX[s]; M = np.zeros((len(L), K+1), np.float32)
    for i, x in enumerate(L):
        n = min(len(x[5]), K+1); M[i, :n] = x[5][:n]
    np.savez_compressed(f'/tmp/mr55/d2_{s}.npz', pmf=M, gid=np.array([x[0] for x in L]), aid=np.array([x[1] for x in L]), date=np.array([x[2] for x in L]), y=np.array([x[3] for x in L]), mu=np.array([x[4] for x in L], float), minutes=np.array([x[6] for x in L]),
                        tail=np.array([float(x[5][K+1:].sum()) if len(x[5]) > K+1 else 0. for x in L]))
pickle.dump(dec10, open('/tmp/mr55/d3_snaps.pkl', 'wb'))
print({s: len(L) for s, L in rows.items()})
