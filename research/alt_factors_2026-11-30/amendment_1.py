#!/usr/bin/env python3
"""Amendment 1, paper-only. Run from repository root; inputs are read-only."""
import json
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/alt_factors_2026-11-30'
RNG = np.random.default_rng(20261130)
REPS = 2000
EXCLUDE = {'2026-11-28', '2026-11-29'}


def db(path, sql):
    with sqlite3.connect(f'file:{ROOT / path}?mode=ro', uri=True, timeout=30) as con:
        return pd.read_sql_query(sql, con)


def slug(s):
    return re.sub('[^a-z0-9]', '', s.lower()).replace('laclippers', 'losangelesclippers')


def fit(x, y):
    return np.linalg.lstsq(np.asarray(x, float), np.asarray(y, float), rcond=None)[0]


def effect(frame, y, xs, coefficient):
    z = frame.dropna(subset=[y] + xs).copy()
    if len(z) < len(xs) + 5 or z.gid.nunique() < 4:
        return {'n': len(z), 'games': int(z.gid.nunique()), 'estimate': None, 'ci': [None, None]}
    x = np.column_stack([np.ones(len(z)), *[z[c].to_numpy(float) for c in xs]])
    yy = z[y].to_numpy(float)
    if np.linalg.matrix_rank(x) < x.shape[1]:
        return {'n': len(z), 'games': int(z.gid.nunique()), 'estimate': None, 'ci': [None, None], 'reason': 'rank deficient'}
    k = xs.index(coefficient) + 1
    groups = [np.flatnonzero(z.gid.to_numpy() == gid) for gid in z.gid.unique()]
    vals = []
    for _ in range(REPS):
        take = np.concatenate([groups[i] for i in RNG.integers(0, len(groups), len(groups))])
        if np.linalg.matrix_rank(x[take]) == x.shape[1]:
            vals.append(fit(x[take], yy[take])[k])
    return {'n': len(z), 'games': len(groups), 'estimate': float(fit(x, yy)[k]),
            'ci': [float(v) for v in np.quantile(vals, [.025, .975])] if vals else [None, None]}


def rung_summary(d):
    if d.empty:
        return {'n_ask': 0, 'games': 0, 'mean': None, 'ci': [None, None]}
    groups = d.groupby('gid').net.agg(['sum', 'size'])
    v = groups.to_numpy()
    draws = RNG.integers(0, len(v), (REPS, len(v)))
    sums = v[draws].sum(axis=1)
    means = sums[:, 0] / sums[:, 1]
    return {'n_ask': int(len(d)), 'games': len(v), 'dates': int(d.date_pt.nunique()),
            'hit': float(d.hit.mean()), 'ask': float(d.ask.mean()), 'mean': float(d.net.mean()),
            'ci': [float(q) for q in np.quantile(means, [.025, .975])],
            'effective_n': float(len(d)**2 / (groups['size']**2).sum())}


def schedule():
    events = {}
    for p in sorted((ROOT / 'data/raw/nba_v2/scoreboard').glob('2026-*.json')):
        if not '2026-10-20' <= p.stem <= '2026-12-01':
            continue
        for e in json.loads(p.read_text()).get('events', []):
            if e.get('season', {}).get('type') != 2 or not e.get('competitions'):
                continue
            co = e['competitions'][0]
            teams = {c.get('homeAway'): c.get('team', {}) for c in co.get('competitors', [])}
            if set(teams) != {'home', 'away'}:
                continue
            tip = pd.Timestamp(e['date'])
            events[str(e['id'])] = dict(gid=str(e['id']), tip=tip, date_et=str(tip.tz_convert('America/New_York').date()),
                date_pt=str(tip.tz_convert('America/Los_Angeles').date()),
                home=teams['home'].get('abbreviation'), away=teams['away'].get('abbreviation'),
                key='nba:' + str(tip.tz_convert('America/New_York').date()) + ':' + slug(teams['away']['displayName']) + '@' + slug(teams['home']['displayName']))
    games = pd.DataFrame(events.values()).sort_values(['tip', 'gid']).reset_index(drop=True)
    res = db('data/game_lines.db', "SELECT event_key,home_score,away_score FROM game_results WHERE sport='NBA'")
    games = games.merge(res, left_on='key', right_on='event_key', how='left', validate='one_to_one')
    games['total'] = games.home_score + games.away_score
    previous = {}
    flags = []
    known_times = []
    for row in games.itertuples():
        date = pd.Timestamp(row.date_et)
        f = []
        relevant = []
        for team in (row.home, row.away):
            prior = previous.get(team, [])
            window = [(d, tip) for d, tip in prior if 0 < (date - d).days <= 3]
            f.append(int(len(window) >= 2))
            relevant.extend(tip for _, tip in window)
            if pd.notna(row.total):
                previous.setdefault(team, []).append((date, row.tip))
        flags.append(f)
        known_times.append(max(relevant) + pd.Timedelta(hours=4) if relevant else pd.Timestamp('2026-01-01', tz='UTC'))
    games[['home_3in4', 'away_3in4']] = flags
    games['flag_known_at'] = known_times
    games['flag'] = games[['home_3in4', 'away_3in4']].max(axis=1)
    return games[games.total.notna()].copy()


def boxes(games):
    known = set(games.gid)
    rows = []
    for p in sorted((ROOT / 'data/raw/nba_box').glob('*.json')):
        if p.stem not in known:
            continue
        b = json.loads(p.read_text())
        for t in b.get('players', []):
            team = t.get('team', {}).get('abbreviation')
            for group in t.get('statistics', []):
                names = group.get('names', [])
                for a in group.get('athletes', []):
                    stats = a.get('stats', [])
                    if len(stats) != len(names) or not stats:
                        continue
                    d = dict(zip(names, stats))
                    try:
                        m = str(d['MIN'])
                        minutes = float(m.split(':')[0]) + (float(m.split(':')[1])/60 if ':' in m else 0)
                        fga = int(d['FG'].split('-')[1]); fta = int(d['FT'].split('-')[1])
                        oreb = int(d['OREB']); tov = int(d['TO'])
                    except (ValueError, KeyError, IndexError):
                        continue
                    rows.append(dict(gid=p.stem, team=team, pid=str(a['athlete']['id']), starter=bool(a.get('starter')),
                                     minutes=minutes, fga=fga, fta=fta, oreb=oreb, tov=tov))
    p = pd.DataFrame(rows).merge(games[['gid', 'tip', 'date_et']], on='gid', validate='many_to_one')
    p = p[p.minutes > 0].copy()
    team = p.groupby(['gid', 'team'], as_index=False).agg(minutes=('minutes', 'sum'), fga=('fga', 'sum'),
            fta=('fta', 'sum'), oreb=('oreb', 'sum'), tov=('tov', 'sum'))
    team['poss'] = team.fga + .44*team.fta - team.oreb + team.tov
    paired = team.merge(team[['gid', 'team', 'poss']], on='gid', suffixes=('', '_other'))
    paired = paired[paired.team != paired.team_other].copy()
    paired['pace'] = (paired.poss + paired.poss_other) / 2 * 240 / paired.minutes.clip(lower=200)
    return p, paired[['gid', 'team', 'pace']]


def features(games, players, pace):
    team_games = pd.concat([games[['gid', 'tip', 'date_et', 'date_pt', 'home']].rename(columns={'home':'team'}),
                            games[['gid', 'tip', 'date_et', 'date_pt', 'away']].rename(columns={'away':'team'})]).sort_values(['tip', 'gid'])
    by_team = {t: g.copy() for t, g in team_games.groupby('team')}
    players = players.sort_values('tip')
    pace = pace.merge(games[['gid','tip']], on='gid')
    by_player = {pid: g for pid, g in players.groupby('pid')}
    features = []
    for row in team_games.itertuples():
        prior = by_team[row.team]
        prior = prior[prior.tip < row.tip - pd.Timedelta(hours=4)]
        # The previous game must be completed and its box must exist.
        if prior.empty:
            continue
        prev = prior.iloc[-1]
        starters = players[(players.gid == prev.gid) & (players.team == row.team) & players.starter]
        if len(starters) != 5:
            continue
        day = pd.Timestamp(row.date_et)
        window_games = prior[pd.to_datetime(prior.date_et) >= day - pd.Timedelta(days=7)]
        boxed_ids = set(players.loc[players.team.eq(row.team), 'gid'])
        complete = set(window_games.gid).issubset(boxed_ids)
        load = None
        if complete:
            load = 0.0
            for pid in starters.pid:
                history = by_player[pid]
                hist = history[(history.tip < row.tip - pd.Timedelta(hours=4)) &
                               (pd.to_datetime(history.date_et) >= day - pd.Timedelta(days=7))]
                load += hist.minutes.sum()
        # Continue a trailing pace only over uninterrupted observed games after the gap.
        prior_rev = prior.iloc[::-1]
        contiguous = []
        for item in prior_rev.itertuples():
            q = pace[(pace.gid == item.gid) & (pace.team == row.team)]
            if len(q) != 1:
                break
            contiguous.append(float(q.iloc[0].pace))
        trailing = float(pd.Series(contiguous[::-1]).ewm(halflife=15, adjust=True).mean().iloc[-1]) if contiguous else None
        features.append(dict(gid=row.gid, team=row.team, prior_gid=prev.gid, prior_tip=prev.tip,
                             starters=','.join(starters.pid), window_complete=complete, min_last7=load,
                             pace=trailing, pace_games=len(contiguous)))
    sides = pd.DataFrame(features)
    h = games[['gid','home']].merge(sides, left_on=['gid','home'], right_on=['gid','team'], how='left').drop(columns='team').add_prefix('h_')
    a = games[['gid','away']].merge(sides, left_on=['gid','away'], right_on=['gid','team'], how='left').drop(columns='team').add_prefix('a_')
    g = games.merge(h, left_on='gid', right_on='h_gid').merge(a, left_on='gid', right_on='a_gid')
    g['load'] = g.h_min_last7 + g.a_min_last7
    g['pace_sum'] = g.h_pace + g.a_pace
    return g


def training(games):
    d = pd.read_pickle(ROOT / 'data/nba_factors/team_games.pkl')
    d = d[(d.season.isin([2023, 2024, 2025])) & (d.neutral == 0)].sort_values(['team','date','gid']).copy()
    for col in ['pts','opp_pts','pace']:
        d['prior_'+col] = d.groupby('team')[col].transform(lambda x: x.shift().ewm(halflife=15 if col == 'pace' else 20, adjust=True, min_periods=5).mean())
    h = d[d.home.eq(1)].add_prefix('h_'); a = d[d.home.eq(0)].add_prefix('a_')
    t = h.merge(a, left_on='h_gid', right_on='a_gid', validate='one_to_one')
    t = t[(t.h_team == t.a_opp) & (t.a_team == t.h_opp)].copy()
    t['gid'] = t.h_gid
    t['total'] = t.h_pts + t.a_pts
    t['flag'] = t[['h_three_in_four','a_three_in_four']].max(axis=1)
    ratings = ['h_prior_pts','h_prior_opp_pts','a_prior_pts','a_prior_opp_pts']
    t = t.dropna(subset=ratings + ['total'])
    x = np.column_stack([np.ones(len(t)), t[ratings]])
    beta = fit(x, t.total)
    t['b0'] = x @ beta
    # Freeze rating state at the end of training; no holdout outcomes enter the baseline.
    last = d.groupby('team').tail(1).set_index('team')
    end = {}
    for team, part in d.groupby('team'):
        end[team] = [float(part[c].ewm(halflife=20, adjust=True).mean().iloc[-1]) for c in ['pts','opp_pts']]
    g = games.copy()
    g['b0'] = [float(np.dot(beta, [1, *end[h], *end[a]])) if h in end and a in end else np.nan for h,a in zip(g.home,g.away)]
    return t, g


def quotes(games):
    q = db('data/snapshots.db', "SELECT id,event_id,kalshi_event,ticker,line,yes_bid,yes_ask,no_ask,fetched_at FROM kalshi_ladder_snapshot WHERE series='KXNBATOTAL'")
    q['fetched_at'] = pd.to_datetime(q.fetched_at, utc=True, format='mixed', errors='coerce')
    # Resolve a blank event id only when this exact Kalshi event has one unambiguous ID elsewhere in the same source.
    mapping = q[q.event_id.notna() & q.event_id.ne('')].groupby('kalshi_event').event_id.agg(lambda x: sorted(set(x)))
    mapping = mapping[mapping.map(len).eq(1)].map(lambda x: x[0]).to_dict()
    q['gid'] = q.kalshi_event.map(mapping)
    q = q.merge(games[['gid','tip','date_pt','total','flag','flag_known_at','h_prior_tip','a_prior_tip','load','pace_sum','b0']], on='gid', how='inner', validate='many_to_one')
    q = q[(q.fetched_at <= q.tip - pd.Timedelta(minutes=15)) & q.fetched_at.notna() & q.line.notna()].copy()
    q = q.sort_values(['fetched_at','id'])
    target = q.drop_duplicates(['gid','ticker'], keep='last').copy()
    target = target[target.fetched_at >= target.flag_known_at].copy()
    # Last quote for each candidate line as of each rung's own decision time.
    books = db('data/game_lines.db', "SELECT event_key,line,fetched_at,book_or_source FROM game_lines WHERE sport='NBA' AND season=2026 AND market='total' AND line IS NOT NULL")
    books['fetched_at'] = pd.to_datetime(books.fetched_at, utc=True, format='mixed', errors='coerce')
    keys = games.set_index('gid').key.to_dict()
    outputs = []
    for gid, group in target.groupby('gid'):
        allq = q[q.gid.eq(gid)]
        relevant = books[books.event_key.eq(keys[gid])]
        for row in group.itertuples():
            candidates = allq[allq.fetched_at <= row.fetched_at].drop_duplicates('ticker', keep='last').copy()
            candidates = candidates[(candidates.yes_ask > 0) & (candidates.yes_ask < 1)]
            if candidates.empty:
                continue
            valid_bid = (candidates.yes_bid >= 0) & (candidates.yes_bid <= candidates.yes_ask)
            candidates['price'] = np.where(valid_bid, (candidates.yes_bid + candidates.yes_ask)/2, candidates.yes_ask)
            candidates['distance'] = (candidates.price - .5).abs().round(10)
            candidates = candidates[candidates.distance == candidates.distance.min()].copy()
            book = relevant[relevant.fetched_at <= row.fetched_at].sort_values('fetched_at').drop_duplicates('book_or_source', keep='last')
            if len(book):
                consensus = book.line.median()
                candidates['book_dist'] = (candidates.line - consensus).abs()
                candidates = candidates[candidates.book_dist == candidates.book_dist.min()]
            main = candidates.sort_values(['line','ticker']).iloc[0]
            d = row._asdict()
            d.update(main=float(main.line), main_quote_time=main.fetched_at, main_ticker=main.ticker,
                     book_count=len(book), main_price=float(main.price))
            outputs.append(d)
    r = pd.DataFrame(outputs)
    r = r[(r.yes_ask > .03) & (r.yes_ask < .97) & (r.total != r.line)].copy()
    r['ask'] = r.yes_ask
    r['hit'] = (r.total > r.line).astype(int)
    r['net'] = r.hit - r.ask - .07*r.ask*(1-r.ask)
    r['far_over'] = r.line >= r.main + 3
    return r


def injuries(games):
    snaps = []
    for path in sorted((ROOT/'data/raw/nba_v2/injuries').glob('*.json')):
        obj = json.loads(path.read_text())
        if obj.get('status') != 'success' or not obj.get('timestamp'):
            continue
        states = []
        for team in obj.get('injuries', []):
            for item in team.get('injuries', []):
                athlete = item.get('athlete', {})
                ids = re.findall(r'/id/(\d+)', ' '.join(x.get('href','') for x in athlete.get('links',[])))
                states.append((ids[0] if ids else None, item.get('status')))
        snaps.append((pd.Timestamp(obj['timestamp']), states, path.name))
    records = []
    for row in games.itertuples():
        available = [x for x in snaps if x[0] < row.tip]
        if not available or pd.isna(row.h_starters) or pd.isna(row.a_starters) or pd.isna(row.load):
            continue
        stamp, states, name = max(available, key=lambda x:x[0])
        ids = set((row.h_starters+','+row.a_starters).split(','))
        hits = [(pid,status) for pid,status in states if pid in ids]
        records.append(dict(gid=row.gid, date_pt=row.date_pt, snapshot=stamp, file=name, matched_starters=len(hits),
                            statuses=','.join(sorted(set(status for _,status in hits)))))
    return pd.DataFrame(records), snaps


def main():
    games = schedule()
    players, pace = boxes(games)
    games = features(games, players, pace)
    train, games = training(games)
    primary = games[(~games.date_pt.isin(EXCLUDE)) & (games.date_pt >= '2026-10-21')].copy()
    valid_load = primary[(primary.date_pt >= '2026-11-12') & primary.load.notna()]
    quotes_all = quotes(games)
    r = quotes_all[~quotes_all.date_pt.isin(EXCLUDE)].copy()
    far = r[r.flag.eq(1) & r.far_over].copy()
    # One main at the 15-minute cutoff for the game-level main-control analysis.
    game_main = r.sort_values(['gid','fetched_at','id']).drop_duplicates('gid', keep='last')[['gid','main','fetched_at']]
    primary = primary.merge(game_main, on='gid', how='left')
    injury_join, snaps = injuries(games)
    game_dates = int(valid_load.date_pt.nunique())
    result = {'provenance': {'games_results': len(games), 'game_date_min': games.date_pt.min(), 'game_date_max': games.date_pt.max(),
              'primary_games': len(primary), 'excluded_dates': sorted(EXCLUDE), 'bootstrap_reps': REPS, 'bootstrap_seed': 20261130,
              'box_game_count': int(players.gid.nunique()), 'player_rows': len(players)},
              'A': {'status':'blocked-no-data'}, 'B': {'status':'blocked-no-data; aggregates are PROXY only'},
              'C': {'primary_flagged_games': int(primary.flag.sum()), 'train_qa': effect(train,'total',['b0','flag'],'flag'),
                    'oos_qa':effect(primary,'total',['b0','flag'],'flag'),
                    'oos_main_control':effect(primary,'total',['main','flag'],'flag'),
                    'far_over':rung_summary(far), 'quotes_primary_games':int(r.gid.nunique()),
                    'main_control_game_count':int(primary.main.notna().sum()),
                    'book_consensus_far_rows': int((far.book_count > 0).sum())},
              'D': {'joinable_games':len(valid_load), 'joinable_primary_dates':game_dates,
                    'joinable_date_list': sorted(valid_load.date_pt.unique().tolist()),
                    'status':'TOO SHORT' if game_dates < 14 else 'run'},
              'E': {}, 'F': {}}
    e = primary.dropna(subset=['pace_sum','main']).copy()
    e = e[(e.fetched_at >= e.h_prior_tip + pd.Timedelta(hours=4)) & (e.fetched_at >= e.a_prior_tip + pd.Timedelta(hours=4))]
    result['E'] = {'pace_joinable_primary_games':int(primary.pace_sum.notna().sum()),
                   'main_controlled':effect(e,'total',['main','pace_sum'],'pace_sum')}
    ec = result['E']['main_controlled']['ci']
    real = ec[0] is not None and (ec[0] > 0 or ec[1] < 0)
    result['E']['status'] = 'Q-A real; conditional alt step' if real else ('blocked-no-data' if len(e)<4 else 'Q-A not real; no alt test')
    if real:
        er = r[r.far_over & r.pace_sum.notna() & (r.fetched_at >= r.h_prior_tip + pd.Timedelta(hours=4)) & (r.fetched_at >= r.a_prior_tip + pd.Timedelta(hours=4))]
        result['E']['alt'] = {'summary':rung_summary(er), 'pace_residual':effect(er,'net',['pace_sum','main'],'pace_sum')}
    if game_dates >= 14:
        dr = r[r.load.notna() & r.far_over]
        result['D']['far_overs'] = {'summary':rung_summary(dr), 'load_residual':effect(dr,'net',['load','main'],'load')}
        # Opposite side of exactly the same TOTAL rungs, using contemporaneous no ask.
        under = dr[(dr.no_ask > .03) & (dr.no_ask < .97)].copy()
        under['ask'] = under.no_ask
        under['hit'] = 1-under.hit
        under['net'] = under.hit-under.ask-.07*under.ask*(1-under.ask)
        result['D']['far_unders'] = {'summary':rung_summary(under), 'load_residual':effect(under,'net',['load','main'],'load')}
        result['D']['qualification'] = 'High load has no preregistered numeric boundary; slope is continuous, no high-load subset invented. Spread far direction/main spread are not specified.'
    ij = injury_join[~injury_join.date_pt.isin(EXCLUDE)] if len(injury_join) else injury_join
    result['F'] = {'status':'blocked-join', 'successful_snapshot_files':len(snaps), 'primary_games_with_snapshot_and_starter_load':len(ij),
                   'primary_games_starter_status_matches':int((ij.matched_starters > 0).sum()) if len(ij) else 0,
                   'all_feed_statuses':sorted(set(s for _, states, _ in snaps for _,s in states if s)),
                   'reason':'No affirmative return/available status in feed; last-game starters exclude players who missed that game. Absence from injury list is not evidence of a pre-tip first return; current-game participation would leak.'}
    games.to_parquet(OUT/'amendment_1_games.parquet', index=False)
    quotes_all.to_parquet(OUT/'amendment_1_quotes.parquet', index=False)
    injury_join.to_parquet(OUT/'amendment_1_injury_join.parquet', index=False)
    (OUT/'amendment_1_results.json').write_text(json.dumps(result, allow_nan=False, **{'indent': 2})+'\n')
    print(json.dumps(result, allow_nan=False, **{'indent': 2}))


if __name__ == '__main__':
    main()
