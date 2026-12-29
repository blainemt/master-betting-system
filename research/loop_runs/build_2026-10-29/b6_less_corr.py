"""B6: read-only Less dependence research. No application imports/hooks or writes to DBs.
Fixed 2023/2024-season training; 2025 season and October 2026 tests.
Pairs exhaustive; combos uniform deterministic samples, maximum 12 per game/size.
"""
from __future__ import annotations
import hashlib
import itertools
import json
import math
import pickle
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.special import ndtri
from scipy.stats import qmc

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.sim import correlation_matrix  # exact incumbent relationship + PSD behavior

OUT = Path(__file__).parent
MARKETS = {'PTS': 'player_points', 'REB': 'player_rebounds', 'AST': 'player_assists',
           '3PM': 'player_threes', 'SOG': 'player_shots_on_goal', 'POINTS': 'player_points'}
TYPES = ('SP', 'TM-S', 'TM-D', 'OP-S', 'OP-D', 'UNKNOWN')


def season(date):
    return int(date[:4]) - (int(date[5:7]) < 8)


def stable_seed(key):
    return int.from_bytes(hashlib.sha256(str(key).encode()).digest()[:4], 'little')


def read_only(name):
    return sqlite3.connect(f'file:{ROOT / "data" / name}?mode=ro', uri=True)


def team_maps():
    teams, names, starts = {}, {}, {}
    for sport, folders in [('nba', ('nba_v2/box', 'nba_box', 'grading', 'w29_boxes')),
                            ('nhl', ('nhl_v2/box', 'nhl_box', 'grading', 'w29_boxes'))]:
        seen = set()
        for folder in folders:
            for path in sorted((ROOT / 'data/raw' / folder).glob('*.json')):
                if folder in ('grading','w29_boxes') and not path.name.startswith((sport+'_','espn_'+sport+'_')): continue
                try:
                    d = json.loads(path.read_text()); gid = str(d.get('id') or d['header']['id'])
                except (ValueError, KeyError):
                    continue
                if gid in seen:
                    continue
                seen.add(gid)
                if 'boxscore' in d and 'header' in d:
                    starts[sport,gid] = d['header']['competitions'][0]['date']
                    for team in d['boxscore'].get('players',[]):
                        tid = str(team.get('team',{}).get('id',''))
                        for stat in team.get('statistics',[]):
                            for a in stat.get('athletes',[]):
                                p = a.get('athlete',{}); pid = str(p.get('id',''))
                                teams[sport,gid,pid] = tid
                                names[sport,gid,norm(p.get('displayName',''))] = pid
                    continue
                if sport == 'nba':
                    starts[sport, gid] = d.get('date', '')
                    for team in d.get('players', []):
                        tid = str(team.get('team', {}).get('id', ''))
                        for stat in team.get('statistics', [])[:1]:
                            for a in stat.get('athletes', []):
                                p = a.get('athlete', {}); pid = str(p.get('id', ''))
                                teams[sport, gid, pid] = tid
                                names[sport, gid, norm(p.get('displayName', ''))] = pid
                else:
                    starts[sport, gid] = d.get('startTimeUTC', '')
                    for side in ('homeTeam', 'awayTeam'):
                        tid = str(d.get(side, {}).get('id', ''))
                        for group in ('forwards', 'defense', 'goalies'):
                            for p in d.get('playerByGameStats', {}).get(side, {}).get(group, []):
                                pid = str(p['playerId']); teams[sport, gid, pid] = tid
    return teams, names, starts


def norm(s):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD', s).lower() if c.isalnum())


def relation(a, b):
    if a['pid'] == b['pid']:
        return 'SP'
    if not a.get('team') or not b.get('team'):
        return 'UNKNOWN'
    return ('TM' if a['team'] == b['team'] else 'OP') + ('-S' if a['stat'] == b['stat'] else '-D')


def contract_rows(cache, teams):
    result = []
    for key, sport in [('basketball_nba', 'nba'), ('icehockey_nhl', 'nhl')]:
        seen = set()
        for c in cache[key]:
            ident = (c['gid'], c['pid'], c['market'])
            if ident in seen:
                raise ValueError(f'duplicate modal contract {ident}')
            seen.add(ident)
            if c['actual'] == c['line']:
                continue
            result.append(dict(sport=sport, game=f"{sport}:{c['gid']}", gid=str(c['gid']),
                               pid=str(c['pid']), player=c['player'], stat=c['market'],
                               team=teams.get((sport, str(c['gid']), str(c['pid']))),
                               date=c['date'], p=1-float(c['market_p']),
                               y=int(c['actual'] < c['line']), line=c['line']))
    return result


def bootstrap(sums, counts, seed=1029, reps=2000):
    sums, counts = np.asarray(sums), np.asarray(counts)
    if not len(sums):
        return [None, None]
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(reps):
        ix = rng.integers(0, len(sums), len(sums))
        values.append(sums[ix].sum()/counts[ix].sum())
    return np.quantile(values, [.025, .975]).tolist()


def pair_stats(rows):
    """Per-game sufficient statistics; all dependence intervals resample games."""
    grouped = defaultdict(list)
    for r in rows:
        grouped[r['game']].append(r)
    cells = defaultdict(lambda: defaultdict(lambda: np.zeros(10)))
    for game, z in sorted(grouped.items()):
        for a, b in itertools.combinations(z, 2):
            typ = relation(a, b)
            pair = '+'.join(sorted((a['stat'], b['stat'])))
            q, p = a['p'], b['p']; y, v = a['y'], b['y']
            e, f = y-q, v-p
            stats = np.array([1, y*v, q*p, e*f, (e*e+f*f)/2, (e*e+f*f)/2, (e+f)/2, (e+f)/2, (y+v)/2, (y+v)/2])
            for cell in (typ, f'{typ}|{pair}', 'ALL'):
                cells[cell][game] += stats
    report = {}
    for cell, games in sorted(cells.items()):
        arr = np.array(list(games.values())); s = arr.sum(0)
        def metrics(t):
            n, both, expected, cross, e2, f2, e, f, _, _ = t
            cov = cross/n - (e/n)*(f/n)
            den = math.sqrt(max(1e-18, (e2/n-(e/n)**2)*(f2/n-(f/n)**2)))
            return np.array([cov/den, both/expected, cross/expected, cross/n])
        point = metrics(s); rng = np.random.default_rng(stable_seed(cell))
        boots = np.array([metrics(arr[rng.integers(0,len(arr),len(arr))].sum(0)) for _ in range(2000)])
        cis = np.quantile(boots, [.025,.975], axis=0).T.tolist()
        report[cell] = dict(n_pairs=int(s[0]), games=len(games), residual_corr=float(point[0]),
                            residual_corr_ci=cis[0], joint_lift=float(point[1]), joint_lift_ci=cis[1],
                            residual_lift_increment=float(point[2]), residual_lift_increment_ci=cis[2],
                            residual_cross=float(point[3]), residual_cross_ci=cis[3])
    return report


def fit_lifts(report):
    """Prespecified residual cross-product adjustment; 50-game shrinkage.
    Unlike raw joint lift, residual cross-product largely removes marginal bias.
    No tuning on holdout. Unknown relationships remain independence.
    """
    return {k: 1 + v['residual_lift_increment'] * v['games']/(v['games']+50)
            for k, v in report.items() if k in TYPES and k != 'UNKNOWN'}


def joint_adjusted(legs, lifts):
    p = np.array([r['p'] for r in legs]); adjustment = 1.
    for a, b in itertools.combinations(legs, 2):
        adjustment *= max(.01, lifts.get(relation(a,b), 1.))
    return float(np.clip(p.prod()*adjustment, max(0., p.sum()-len(p)+1), p.min()))


def sample_combos(n, k, game, maximum=12):
    count = math.comb(n,k)
    if count <= maximum:
        return list(itertools.combinations(range(n), k))
    rng = np.random.default_rng(stable_seed((game,k))); seen = set()
    while len(seen) < maximum:
        seen.add(tuple(sorted(rng.choice(n,k,replace=False).tolist())))
    return sorted(seen)


def combo_test(rows, fits, incumbent, qmc_power=13):
    groups = defaultdict(list)
    for r in rows:
        groups[r['game']].append(r)
    predictions = []
    for game, z in sorted(groups.items()):
        z = sorted(z, key=lambda r:(r['pid'], r['stat']))
        if len(z)<2:
            continue
        # Single QMC panel per game, same marginals and exact engine v1 matrix.
        legs = [dict(r, side='under', opp=next((x['team'] for x in z if x['team'] != r['team']), None)) for r in z]
        matrix, missing, repaired = correlation_matrix(legs, incumbent)
        eig, vec = np.linalg.eigh(matrix)
        u = qmc.Sobol(len(z), scramble=True, seed=stable_seed(game)).random_base2(qmc_power)
        latent = ndtri(np.clip(u,1e-12,1-1e-12)) @ (vec*np.sqrt(np.maximum(eig,0))).T
        hits = latent < ndtri(np.array([r['p'] for r in z]))
        for k in range(2,min(6,len(z))+1):
            for ix in sample_combos(len(z), k, game):
                subset = [z[i] for i in ix]; p = float(np.prod([r['p'] for r in subset]))
                predictions.append(dict(game=game,sport=z[0]['sport'],date=z[0]['date'],k=k,
                    y=int(all(r['y'] for r in subset)),independence=p,
                    adjusted=joint_adjusted(subset,fits[z[0]['sport']]),
                    incumbent=float(hits[:,ix].all(axis=1).mean()),
                    same_player=any(a['pid']==b['pid'] for a,b in itertools.combinations(subset,2))))
    return predictions


def scores(predictions):
    result = {}
    for sport in sorted({r['sport'] for r in predictions}):
        for k in ['all',2,3,4,5,6]:
            z = [r for r in predictions if r['sport']==sport and (k=='all' or r['k']==k)]
            if not z: continue
            y = np.array([r['y'] for r in z]); games = [r['game'] for r in z]
            out = dict(n_combos=len(z),games=len(set(games)),hit_rate=float(y.mean()))
            losses = {}
            for method in ('independence','adjusted','incumbent'):
                p = np.clip([r[method] for r in z],1e-8,1-1e-8)
                losses[method] = {'brier':(p-y)**2, 'logloss':-(y*np.log(p)+(1-y)*np.log1p(-p))}
                out[method] = {name:float(value.mean()) for name,value in losses[method].items()}
                out[method]['stated'] = float(p.mean())
            for baseline in ('independence','incumbent'):
                out[f'gain_vs_{baseline}'] = {}
                for metric in ('brier','logloss'):
                    delta = losses[baseline][metric]-losses['adjusted'][metric]
                    sums = defaultdict(float); counts = defaultdict(int)
                    for g,d in zip(games,delta): sums[g]+=d;counts[g]+=1
                    out[f'gain_vs_{baseline}'][metric] = dict(gain=float(delta.mean()),
                        ci=bootstrap(list(sums.values()),list(counts.values())))
            result[f'{sport}|{k}'] = out
    return result


def pick_rows(teams, names, starts, cache_rows):
    db = read_only('master.db'); db.row_factory = sqlite3.Row
    raw = db.execute("""SELECT * FROM pick_log WHERE shown_at >= '2026-10-01'
        AND shown_at < '2026-10-29T20:06:00' AND league IN ('nba','nhl')
        AND selection='under' AND player IS NOT NULL ORDER BY shown_at,id""").fetchall()
    # Name/date joins bridge ESPN NHL event IDs and NHL official IDs.
    match = {}; seen = {}; audit = defaultdict(int)
    for r in cache_rows:
        match[r['sport'],r['date'],norm(r['player'])] = (r['gid'],r['pid'])
    for (sport,gid,name),pid in names.items():
        date = starts.get((sport,gid),'')[:10]
        match[sport,date,name] = (gid,pid)
    for rr in raw:
        r = dict(rr); audit['raw_rows']+=1
        stat = MARKETS.get(r['market']) or (r['market'][5:] if r['market'].startswith('PROP:') and r['market'][5:] in {'player_points','player_assists','player_rebounds','player_threes','player_shots_on_goal'} else None)
        if stat is None: audit['unsupported_market']+=1;continue
        if not r['start_utc'] or r['shown_at'] >= r['start_utc']:
            audit['no_verified_pregame_timestamp']+=1;continue
        if r['result'] not in ('win','loss') or r['actual'] is None:
            audit['unsettled_void_push']+=1;continue
        # Strict matching line and actual; fair_prob can refer to another line.
        key = (r['league'],r['event_id'],norm(r['player']),stat,float(r['line']))
        if key in seen: audit['duplicate_display']+=1;continue
        nv = same_line_nv(r)
        if nv is None: audit['no_same_line_nv']+=1;continue
        date = r['start_utc'][:10]; identity = match.get((r['league'],date,norm(r['player'])))
        if identity is None:
            # NHL official gameDate is local; UTC start can fall next day.
            from datetime import timedelta
            prior = (datetime.fromisoformat(date)-timedelta(days=1)).date().isoformat()
            identity = match.get((r['league'],prior,norm(r['player'])))
        gid,pid = identity if identity else (str(r['event_id']),norm(r['player']))
        y = int(r['actual'] < r['line'])
        if r['actual']==r['line'] or y != int(r['result']=='win'):
            audit['inconsistent_grade']+=1;continue
        seen[key] = dict(sport=r['league'],game=f"{r['league']}:{gid}",gid=gid,pid=pid,
            team=teams.get((r['league'],gid,pid)),player=r['player'],stat=stat,date=date,
            line=r['line'],p=nv,y=y,shown_at=r['shown_at'],source_event_id=r['event_id'],start_utc=r['start_utc'])
    # One earliest quoted contract per player/stat/game; avoid duplicate rungs.
    unique = {}
    for r in sorted(seen.values(),key=lambda r:r['shown_at']):
        unique.setdefault((r['game'],r['pid'],r['stat']),r)
    audit['retained']=len(unique);audit['games']=len({r['game'] for r in unique.values()})
    audit['unknown_team']=sum(not r['team'] for r in unique.values())
    return list(unique.values()),dict(audit)


def same_line_nv(row):
    try: quotes = json.loads(row.get('book_prices_json') or '[]')
    except (ValueError, TypeError): return None
    books = defaultdict(dict)
    for q in quotes:
        if str(q.get('book','')).lower() in ('dabble','kalshi','prizepicks'): continue
        if q.get('captured_at') and row.get('shown_at') and q['captured_at'] > row['shown_at']: continue
        if q.get('line') is None or abs(float(q['line'])-float(row['line']))>1e-8: continue
        if q.get('selection') not in ('under','over'): continue
        price = q.get('price')
        if price is None or not np.isfinite(float(price)) or float(price)==0: continue
        # pick_log book_prices_json stores American prices.
        price = float(price); implied = -price/(100-price) if price<0 else 100/(100+price)
        books[(q.get('book'),q.get('captured_at'))][q['selection']] = implied
    probs = [b['under']/(b['under']+b['over']) for b in books.values() if 'under' in b and 'over' in b]
    return float(np.median(probs)) if probs else None


def total_strata(picks):
    """Descriptive October-only pregame closing-total strata; no fitted total effect."""
    bounds = {}; latest = {}; mapped = {}
    for r in picks:
        key = (r['sport'],r['source_event_id'])
        bounds[key] = r['start_utc']
    with read_only('snapshots.db') as db:
        for sport,event,source,line,ts in db.execute("SELECT league,event_id,source,line,fetched_at FROM line_snapshot WHERE market='TOTAL' AND selection='under' AND source != 'Kalshi' AND line IS NOT NULL ORDER BY fetched_at,id"):
            key=(sport,event)
            if key in bounds and ts < bounds[key]: latest[sport,event,source]=float(line)
    for key in bounds:
        vals=[line for (sport,event,_),line in latest.items() if (sport,event)==key]
        if vals: mapped[key]=float(np.median(vals))
    out={}
    for sport,cut in [('nba',230.),('nhl',6.)]:
        for label,cond in [('low',lambda v:v<cut),('high',lambda v:v>=cut)]:
            z=[r for r in picks if r['sport']==sport and (sport,r['source_event_id']) in mapped and cond(mapped[sport,r['source_event_id']])]
            out[f'{sport}|{label}']=dict(threshold=cut,n=len(z),games=len({r['game'] for r in z}),pairs=pair_stats(z))
    return out


def main():
    cache = pickle.load((ROOT/'research/loop_runs/ideas_2026-10-29/cache_contracts.pkl').open('rb'))
    teams,names,starts = team_maps(); rows = contract_rows(cache,teams)
    incumbent = json.loads((ROOT/'data/parlay_corr_v1.json').read_text())['leagues']
    result = {'protocol':dict(train='season 2023 and 2024',holdout='season 2025',
        forward='season 2026; pick_log read cutoff 2026-10-29T20:06 UTC',
        candidate='product of pair residual lifts; 50-game shrinkage; Frechet clipping',
        combos='12 uniform unique index combinations per game per size 2-6; no outcome selection',
        bootstrap='2000 whole-game resamples; combo-weighted estimand; fixed fit uncertainty omitted',
        incumbent_caveat='v1 through 2026-10-20 overlaps historical holdout; descriptive only'),
        'counts':{},'pairs':{},'fits':{},'combo_scores':{},'total_coverage':{},
        'cache_sha256':hashlib.sha256((ROOT/'research/loop_runs/ideas_2026-10-29/cache_contracts.pkl').read_bytes()).hexdigest(),
        'incumbent_sha256':hashlib.sha256((ROOT/'data/parlay_corr_v1.json').read_bytes()).hexdigest()}
    # Audit totals, read-only; no outcome-derived pace proxies.
    for filename, query in [('game_lines.db','select sport,market,count(*) from game_lines group by 1,2'),
                              ('odds_hist.db','select market,count(*) from prop_lines group by 1')]:
        with read_only(filename) as db: result['total_coverage'][filename]=db.execute(query).fetchall()
    for sport in ('nba','nhl'):
        for split,ss in [('train',(2023,2024)),('holdout',(2025,)),('forward_cache',(2026,))]:
            z = [r for r in rows if r['sport']==sport and season(r['date']) in ss]
            result['counts'][f'{sport}|{split}']=dict(n=len(z),games=len({r['game'] for r in z}),
                unknown_team=sum(not r['team'] for r in z),date_min=min((r['date'] for r in z),default=None),date_max=max((r['date'] for r in z),default=None))
            result['pairs'][f'{sport}|{split}']=pair_stats(z)
        result['fits'][sport]=fit_lifts(result['pairs'][f'{sport}|train'])
    all_predictions = {}
    for label,ss in [('holdout',(2025,)),('forward_cache',(2026,))]:
        z = [r for r in rows if season(r['date']) in ss]
        pred = combo_test(z,result['fits'],incumbent)
        result['combo_scores'][label]=scores(pred);all_predictions[label]=pred
        print(label,json.dumps({k:v for k,v in result['combo_scores'][label].items() if k.endswith('|all')}),flush=True)
    # Marginal-bias sensitivity: same train-only additive market correction for all methods.
    bias = {}
    for sport in ('nba','nhl'):
        for stat in sorted({r['stat'] for r in rows if r['sport']==sport}):
            tr=[r for r in rows if r['sport']==sport and r['stat']==stat and season(r['date']) in (2023,2024)]
            bias[sport,stat]=float(np.mean([r['y']-r['p'] for r in tr]))
    adjusted_rows=[dict(r,p=float(np.clip(r['p']+bias[r['sport'],r['stat']],.01,.99))) for r in rows]
    bias_fits={sport:fit_lifts(pair_stats([r for r in adjusted_rows if r['sport']==sport and season(r['date']) in (2023,2024)])) for sport in ('nba','nhl')}
    result['marginal_bias_train']={f'{a}|{b}':v for (a,b),v in bias.items()}
    pred=combo_test([r for r in adjusted_rows if season(r['date'])==2025],bias_fits,incumbent)
    result['combo_scores']['holdout_bias_corrected']=scores(pred)
    picks,audit = pick_rows(teams,names,starts,rows);result['pick_audit']=audit
    result['saved_pick_total_strata']=total_strata(picks)
    for sport in ('nba','nhl'):
        z = [r for r in picks if r['sport']==sport]
        result['pairs'][f'{sport}|saved_picks']=pair_stats(z)
        result['counts'][f'{sport}|saved_picks']=dict(n=len(z),games=len({r['game'] for r in z}),unknown_team=sum(not r['team'] for r in z))
    pred=combo_test(picks,result['fits'],incumbent)
    all_predictions['saved_picks']=pred;result['combo_scores']['saved_picks']=scores(pred)
    result['combo_scores']['saved_picks_post_v1']=scores([r for r in pred if r['date']>'2026-10-20'])
    for split,pred in all_predictions.items():
        result['combo_scores'][split+'_same_player']=scores([r for r in pred if r['same_player']])
        result['combo_scores'][split+'_distinct_players']=scores([r for r in pred if not r['same_player']])
    result['decision']='paper_only: historical incumbent contaminated; prospective saved-pick gate must also pass; no automatic promotion'
    (OUT/'B6_results.json').write_text(json.dumps(result,indent=2)+'\n')
    with (OUT/'B6_predictions.jsonl').open('w') as f:
        for split,pred in all_predictions.items():
            for r in pred: f.write(json.dumps(dict(split=split,**r))+'\n')
    print('saved_pick_audit',audit,flush=True)


if __name__=='__main__': main()
