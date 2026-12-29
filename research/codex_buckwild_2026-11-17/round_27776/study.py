"""Registered paper-only NHL goalie joint study. No database or live inputs."""
from pathlib import Path
import gzip
import hashlib
import json
from collections import Counter, defaultdict, deque
from datetime import date

import numpy as np
from scipy.special import ndtri

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
INPUT = ROOT / 'research/codex_manager/builds/2026-12-03_nhl_pricefree/games.json.gz'
LOOK = ROOT / 'research/codex_manager/look_ledger/NHL_R27776_GOALIE_JOINT_LOOK.jsonl'


def prepare(games):
    counts = Counter()
    rows = []
    game_ids = Counter(str(g.get('id')) for g in games if isinstance(g, dict) and str(g.get('id', ''))[:6] in {'202202', '202302', '202402'})
    for g in games:
        if not isinstance(g, dict):
            continue
        gid = str(g.get('id', ''))
        if gid[:6] not in {'202202', '202302', '202402'}:
            continue
        counts['season_games'] += 1
        if len(gid) != 10 or game_ids[gid] != 1:
            counts['duplicate_or_invalid_game'] += 1
            continue
        try:
            day = date.fromisoformat(g['date'])
        except (ValueError, TypeError, KeyError):
            counts['bad_game_date'] += 1
            continue
        year = int(gid[:4])
        if not (date(year, 7, 1) <= day < date(year + 1, 7, 1)):
            counts['season_date_mismatch'] += 1
            continue
        for side in ('homeTeam', 'awayTeam'):
            counts['team_records'] += 1
            team = g.get(side)
            if not isinstance(team, dict) or not isinstance(team.get('goalies'), list):
                counts['missing_team_or_goalies'] += 1
                continue
            starters = [v for v in team['goalies'] if isinstance(v, dict) and v.get('starter') is True]
            if len(starters) != 1:
                counts['ambiguous_starter'] += 1
                continue
            q = starters[0]
            valid_int = lambda x: isinstance(x, int) and not isinstance(x, bool)
            if (not valid_int(q.get('id')) or q['id'] <= 0 or
                not valid_int(q.get('saves')) or not valid_int(q.get('sa')) or
                not 0 <= q['saves'] <= q['sa']):
                counts['invalid_goalie_stats'] += 1
                continue
            rows.append({'game': gid, 'date': day.isoformat(), 'goalie': q['id'], 'season':year,
                         'saves_event':int(q['saves'] >= 25), 'goals_event':int(q['sa'] - q['saves'] >= 3)})
    # Duplicate goalie starts on one date cannot be ordered by known time; exclude both.
    day_counts = Counter((r['goalie'], r['date']) for r in rows)
    counts['duplicate_goalie_day_rows_removed'] = sum(day_counts[(r['goalie'], r['date'])] > 1 for r in rows)
    rows = [r for r in rows if day_counts[(r['goalie'], r['date'])] == 1]
    rows.sort(key=lambda x: (x['date'], x['game'], x['goalie']))
    history = defaultdict(lambda: deque(maxlen=16))
    scored = []
    for r in rows:
        h = history[r['goalie']]
        if r['season'] in (2023, 2024) and len(h) >= 8:
            n = len(h)
            scored.append({**r, 'p_saves': (1 + sum(x[0] for x in h)) / (n + 2),
                           'p_goals': (1 + sum(x[1] for x in h)) / (n + 2)})
        h.append((r['saves_event'], r['goals_event']))
    counts['valid_starter_records'] = len(rows)
    counts['eligible_starts'] = len(scored)
    return scored, dict(counts)


def joint(p1, p2):
    p1, p2 = np.asarray(p1, dtype=float), np.asarray(p2, dtype=float)
    if np.any((p1 <= 0) | (p1 >= 1) | (p2 <= 0) | (p2 >= 1)):
        raise ValueError('marginals must be in (0,1)')
    a, b = ndtri(p1), ndtri(p2)
    nodes, weights = np.polynomial.legendre.leggauss(32)
    t = ((nodes + 1) * .15 / 2)[:, None]
    density = np.exp(-(a*a - 2*t*a*b + b*b)/(2*(1-t*t))) / (2*np.pi*np.sqrt(1-t*t))
    base = p1*p2
    return base, base + (.15 / 2) * (weights[:, None] * density).sum(axis=0)


def analyze(rows):
    if not rows:
        raise ValueError('No eligible starts; fixed study cannot be scored')
    p1 = np.array([r['p_saves'] for r in rows])
    p2 = np.array([r['p_goals'] for r in rows])
    y1 = np.array([r['saves_event'] for r in rows])
    y2 = np.array([r['goals_event'] for r in rows])
    y = y1*y2
    base, cand = joint(p1, p2)
    ids = sorted({r['game'] for r in rows})
    idx = {g:i for i,g in enumerate(ids)}
    grp = np.array([idx[r['game']] for r in rows])
    n = len(ids)
    weights = np.random.default_rng(27776).multinomial(n, np.full(n, 1/n), size=5000)
    ns = np.bincount(grp, minlength=n)
    denom = weights @ ns
    metrics = {}
    for name in ('brier', 'log_loss'):
        if name == 'brier':
            lb, lc = (base-y)**2, (cand-y)**2
        else:
            b = np.clip(base, .001, .999)
            c = np.clip(cand, .001, .999)
            lb = -y*np.log(b)-(1-y)*np.log1p(-b)
            lc = -y*np.log(c)-(1-y)*np.log1p(-c)
        diff = lc-lb
        obs = float(diff.mean())
        boot = (weights @ np.bincount(grp, weights=diff, minlength=n)) / denom
        p = (1 + np.count_nonzero(np.abs(boot-obs) >= abs(obs))) / (len(boot)+1)
        metrics[name] = {'baseline':float(lb.mean()), 'candidate':float(lc.mean()), 'difference':obs,
                         'ci95':np.quantile(boot,[.025,.975]).tolist(), 'p':float(p)}
    order = sorted(metrics, key=lambda k:metrics[k]['p'])
    adjusted = 0.
    for rank, name in enumerate(order):
        adjusted = max(adjusted, min(1., (len(order)-rank)*metrics[name]['p']))
        metrics[name]['holm_p'] = adjusted
    band = (cand >= .70) & (cand <= .90)
    return {'n_starts':len(rows), 'n_games':n, 'n_goalies':len({r['goalie'] for r in rows}),
            'season_starts':dict(Counter(str(r['season']) for r in rows)),
            'date_min':min(r['date'] for r in rows), 'date_max':max(r['date'] for r in rows),
            'metrics':metrics, 'mean_pred_saves':float(p1.mean()), 'mean_hit_saves':float(y1.mean()),
            'mean_pred_goals':float(p2.mean()), 'mean_hit_goals':float(y2.mean()),
            'mean_pred_baseline_joint':float(base.mean()), 'mean_pred_candidate_joint':float(cand.mean()),
            'mean_hit_joint':float(y.mean()), 'joint_hits':int(y.sum()),
            'band_70_90':{'n':int(band.sum()), 'mean_p':float(cand[band].mean()) if band.any() else None,
                          'hit_rate':float(y[band].mean()) if band.any() else None}}


def main():
    if not LOOK.is_file():
        raise RuntimeError('planned registration missing')
    data = INPUT.read_bytes()
    games = json.loads(gzip.decompress(data))
    rows, counts = prepare(games)
    result = analyze(rows)
    result['counts'] = counts
    result['input_sha256'] = hashlib.sha256(data).hexdigest()
    (OUT/'results.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
