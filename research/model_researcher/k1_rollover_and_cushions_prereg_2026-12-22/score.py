#!/usr/bin/env python3
"""MR-63 frozen forward scorer (see PREREG.md in this folder).

Tracks (forward window: PT game date >= 2026-12-23):
  A  : K=1 straight nhl|player_points|no, 0.80 <= ask < 0.85, forward_tracker last pre-tip snapshot.
  B1 : NHL favorite +1.5 (NO on underdog 1.5 strike), 0.55 <= p_fav < 0.60, quote-time log snapshots.
  B2 : NBA favorite +3.5 (NO on underdog 3.5 strike), DK pregame spread favorite by >= 10, quote-time log snapshots.

Read-only inputs. Corrupt/truncated JSONL lines are skipped and counted. Writes only score_forward.json here.
Usage: python3 score.py [--asof YYYY-MM-DD]   (--asof overrides "today" for the Jan 31 2027 deadline check only)
"""
import argparse, glob, json, math, os, re, sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting/'
HERE = os.path.dirname(os.path.abspath(__file__))
PT = ZoneInfo('America/Los_Angeles')
FWD_FROM = '2026-12-23'
SEED, B = 20261223, 2000
DEADLINE = datetime(2027, 2, 1, 0, 0, tzinfo=PT)  # first run on/after this = through Jan 31 2027 reached
NHL_MAP = {'NJ': 'NJD', 'TB': 'TBL', 'LA': 'LAK', 'SJ': 'SJS'}
NBA_ABBR = {
    'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN', 'Charlotte Hornets': 'CHA',
    'Chicago Bulls': 'CHI', 'Cleveland Cavaliers': 'CLE', 'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN',
    'Detroit Pistons': 'DET', 'Golden State Warriors': 'GSW', 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND',
    'Los Angeles Clippers': 'LAC', 'Los Angeles Lakers': 'LAL', 'Memphis Grizzlies': 'MEM', 'Miami Heat': 'MIA',
    'Milwaukee Bucks': 'MIL', 'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NOP', 'New York Knicks': 'NYK',
    'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI', 'Phoenix Suns': 'PHX',
    'Portland Trail Blazers': 'POR', 'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SAS', 'Toronto Raptors': 'TOR',
    'Utah Jazz': 'UTA', 'Washington Wizards': 'WAS'}

ap = argparse.ArgumentParser()
ap.add_argument('--asof', default=None)
ASOF = ap.parse_args().asof


def fee_ceil(a):
    return math.ceil(round(7.0 * a * (1.0 - a), 9)) / 100.0


def fee_cont(a):
    return 0.07 * a * (1.0 - a)


def read_jsonl(path):
    bad = 0
    rows = []
    if not os.path.exists(path):
        return rows, bad
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            try:
                r = json.loads(ln)
            except Exception:
                bad += 1
                continue
            if isinstance(r, dict):
                rows.append(r)
            else:
                bad += 1
    return rows, bad


def parse_ts(s):
    try:
        return datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except Exception:
        return None


def boot_ci(df, col, cluster, rng):
    if len(df) == 0 or df[cluster].nunique() < 2:
        return None
    groups = [g[col].to_numpy(dtype=float) for _, g in df.groupby(cluster)]
    k = len(groups)
    stats = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, k, k)
        stats[b] = np.concatenate([groups[i] for i in idx]).mean()
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return [round(float(lo), 5), round(float(hi), 5)]


def summarize(df, rng):
    o = dict(n=int(len(df)), games=int(df['game'].nunique()) if len(df) else 0,
             dates=int(df['date'].nunique()) if len(df) else 0)
    if len(df) == 0:
        return o
    o.update(wins=int(df['y'].sum()), hit=round(float(df['y'].mean()), 5),
             mean_ask=round(float(df['ask'].mean()), 5),
             mean_r_ceil=round(float(df['r_ceil'].mean()), 5),
             mean_r_cont=round(float(df['r_cont'].mean()), 5),
             roi_ceil=round(float(df['r_ceil'].sum() / (df['ask'] + df['fee_ceil']).sum()), 5),
             roi_cont=round(float(df['r_cont'].sum() / (df['ask'] + df['fee_cont']).sum()), 5))
    o['r_ceil_ci_game'] = boot_ci(df, 'r_ceil', 'game', rng)
    o['r_ceil_ci_date'] = boot_ci(df, 'r_ceil', 'date', rng)
    return o


def decide(s, min_n, min_games, min_dates, kill_n, deadline_reached, waiting_label='WAITING_FOR_FORWARD_DATA'):
    n = s['n']
    if n == 0:
        return waiting_label
    minn = n >= min_n and s['games'] >= min_games and s['dates'] >= min_dates
    lg = (s.get('r_ceil_ci_game') or [None])[0]
    ld = (s.get('r_ceil_ci_date') or [None])[0]
    passed = bool(minn and lg is not None and ld is not None and lg > 0 and ld > 0)
    if passed:
        return 'PASS'
    if minn and s['mean_r_ceil'] <= 0:
        return 'KILL'
    if n >= kill_n or deadline_reached:
        return 'KILL'
    return 'CONTINUE'


def add_pnl(rows):
    df = pd.DataFrame(rows, columns=['game', 'date', 'ask', 'y'] + (['no_ask_above_be'] if rows and 'no_ask_above_be' in rows[0] else []))
    if len(df):
        df['fee_ceil'] = df['ask'].map(fee_ceil)
        df['fee_cont'] = df['ask'].map(fee_cont)
        df['r_ceil'] = df['y'] - df['ask'] - df['fee_ceil']
        df['r_cont'] = df['y'] - df['ask'] - df['fee_cont']
    return df


# ------------------------------------------------------------------ Track A
def track_a():
    res_rows, res_bad = read_jsonl(ROOT + 'research/forward_tracker/results.jsonl')
    res = {r['ticker']: r['result'] for r in res_rows if r.get('ticker') and r.get('result') in ('yes', 'no')}
    path = ROOT + 'research/forward_tracker/log.jsonl'
    last, bad, lines = {}, 0, 0
    nhl_rows_by_date = {}
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            lines += 1
            try:
                r = json.loads(ln)
            except Exception:
                bad += 1
                continue
            if not isinstance(r, dict):
                bad += 1
                continue
            if r.get('sport') != 'nhl' or r.get('market') != 'player_points' or r.get('side') != 'no':
                continue
            if not str(r.get('ticker', '')).startswith('KXNHLPTS-'):
                continue
            la, tip = parse_ts(r.get('logged_at')), parse_ts(r.get('tip'))
            if la is None or tip is None or la >= tip:
                continue
            d = tip.astimezone(PT).strftime('%Y-%m-%d')
            nhl_rows_by_date[d] = nhl_rows_by_date.get(d, 0) + 1
            leg = r.get('leg')
            if not leg:
                continue
            prev = last.get(leg)
            if prev is None or la >= prev[0]:
                last[leg] = (la, r, d)
    rows, band, unsettled = [], 0, 0
    for leg, (la, r, d) in last.items():
        if d < FWD_FROM:
            continue
        try:
            ask = float(r.get('ask'))
        except Exception:
            continue
        if not (0.80 <= ask < 0.85):
            continue
        band += 1
        rr = res.get(r.get('ticker'))
        if rr not in ('yes', 'no'):
            unsettled += 1
            continue
        ev = r['ticker'].split('-')[1] if '-' in r['ticker'] else r['ticker']
        rows.append(dict(game='nhl|' + ev, date=d, ask=ask, y=1.0 if rr == 'no' else 0.0))
    fwd_dates = sorted(d for d in nhl_rows_by_date if d >= FWD_FROM)
    cov = dict(log_lines=lines, log_corrupt_skipped=bad, results_corrupt_skipped=res_bad,
               nhl_points_no_pretip_rows_by_forward_date={d: nhl_rows_by_date[d] for d in fwd_dates},
               forward_band_legs=band, forward_band_unsettled=unsettled)
    return add_pnl(rows), cov


# ------------------------------------------------------------------ quote-time log
QCOLS = ['snapshot_ts_utc', 'series', 'ticker', 'event_ticker', 'game_date_pt', 'line', 'minutes_to_tip',
         'yes_bid', 'yes_ask', 'side']


def load_quotes(series):
    files = sorted(glob.glob(ROOT + 'research/model_continuous/quote_time_log/log/snap_*.parquet'))
    parts, bad = [], 0
    for f in files:
        try:
            d = pd.read_parquet(f, columns=QCOLS)
        except Exception:
            bad += 1
            continue
        parts.append(d[d['series'].isin(series)])
    if not parts:
        return pd.DataFrame(columns=QCOLS), len(files), bad
    d = pd.concat(parts, ignore_index=True)
    d['game_date_pt'] = d['game_date_pt'].astype(str)
    return d, len(files), bad


def chosen_snapshots(d, spread_series):
    """Latest snapshot per spread event with 1 <= minutes_to_tip <= 240."""
    s = d[(d['series'] == spread_series) & (d['minutes_to_tip'] >= 1) & (d['minutes_to_tip'] <= 240)]
    if len(s) == 0:
        return s
    last = s.groupby('event_ticker')['snapshot_ts_utc'].transform('max')
    return s[s['snapshot_ts_utc'] == last]


def code_of(ticker):
    return re.sub(r'\d+$', '', str(ticker).split('-')[-1])


def load_results(sport):
    con = sqlite3.connect('file:' + ROOT + 'data/game_lines.db?mode=ro', uri=True)
    try:
        r = pd.read_sql("select e.game_date, e.home, e.away, r.home_score, r.away_score from game_results r "
                        "join game_events e on e.event_key = r.event_key where e.sport = ?", con, params=(sport,))
    finally:
        con.close()
    return r


# ------------------------------------------------------------------ Track B1
def track_b1():
    d, nfiles, badfiles = load_quotes(['KXNHLSPREAD', 'KXNHLGAME'])
    cov = dict(quote_snapshot_files=nfiles, unreadable_snapshot_files=badfiles)
    if nfiles == 0 or len(d) == 0:
        return add_pnl([]), cov, 'BLOCKED_NO_SPREAD_QUOTES'
    sp = chosen_snapshots(d, 'KXNHLSPREAD')
    res = load_results('NHL')
    rows = []
    c = dict(forward_events_seen=0, forward_events_with_quote=0, no_ml_quote=0, band_games=0, no_dog_1p5_quote=0,
             unsettled=0)
    allev = d[d['series'] == 'KXNHLSPREAD'][['event_ticker', 'game_date_pt']].drop_duplicates()
    allev = allev[allev['game_date_pt'] >= FWD_FROM]
    c['forward_events_seen'] = int(len(allev))
    for ev, g in sp.groupby('event_ticker'):
        gd = str(g['game_date_pt'].iloc[0])
        if gd < FWD_FROM:
            continue
        c['forward_events_with_quote'] += 1
        tok = ev.split('-')[1]
        ts = g['snapshot_ts_utc'].iloc[0]
        ml = d[(d['series'] == 'KXNHLGAME') & (d['event_ticker'] == 'KXNHLGAME-' + tok) &
               (d['snapshot_ts_utc'] == ts) & (d['side'] == 'yes')].copy()
        ml = ml.dropna(subset=['yes_bid', 'yes_ask'])
        if ml['ticker'].nunique() != 2:
            c['no_ml_quote'] += 1
            continue
        ml['code'] = ml['ticker'].map(code_of)
        ml['mid'] = (ml['yes_bid'] + ml['yes_ask']) / 2.0
        ml = ml.sort_values(['mid', 'code'], ascending=[False, True])
        fav, dog = ml.iloc[0], ml.iloc[1]
        if fav['mid'] == dog['mid']:
            c['no_ml_quote'] += 1
            continue
        pf = fav['mid'] / (fav['mid'] + dog['mid'])
        if not (0.55 <= pf < 0.60):
            continue
        c['band_games'] += 1
        dd = g[(g['side'] == 'yes') & (g['line'] == 1.5)].copy()
        dd['code'] = dd['ticker'].map(code_of)
        dd = dd[(dd['code'] == dog['code']) & dd['yes_bid'].notna() & (dd['yes_bid'] > 0)]
        if len(dd) == 0:
            c['no_dog_1p5_quote'] += 1
            continue
        ask = round(1.0 - float(dd['yes_bid'].iloc[0]), 4)
        if not (0 < ask < 1):
            c['no_dog_1p5_quote'] += 1
            continue
        teams = tok[7:]
        rr = res[res['game_date'] == gd]
        hit = None
        favn = NHL_MAP.get(fav['code'], fav['code'])
        for _, x in rr.iterrows():
            h, a = x['home'], x['away']
            if {NHL_MAP.get(fav['code'], fav['code']), NHL_MAP.get(dog['code'], dog['code'])} == {h, a}:
                fm = (x['home_score'] - x['away_score']) if favn == h else (x['away_score'] - x['home_score'])
                hit = 1.0 if fm >= -1 else 0.0
                break
        if hit is None:
            c['unsettled'] += 1
            continue
        rows.append(dict(game='nhl|' + tok, date=gd, ask=ask, y=hit))
    cov.update(c)
    return add_pnl(rows), cov, None


# ------------------------------------------------------------------ Track B2
def track_b2():
    d, nfiles, badfiles = load_quotes(['KXNBASPREAD'])
    cov = dict(quote_snapshot_files=nfiles, unreadable_snapshot_files=badfiles)
    if nfiles == 0 or len(d) == 0:
        return add_pnl([]), cov, 'BLOCKED_NO_SPREAD_QUOTES'
    sp = chosen_snapshots(d, 'KXNBASPREAD')
    con = sqlite3.connect('file:' + ROOT + 'data/game_lines.db?mode=ro', uri=True)
    try:
        l = pd.read_sql("select game_date, event_key, home, away, line, fetched_at, notes from game_lines "
                        "where sport = 'NBA' and market = 'spread' and game_date >= ?", con, params=(FWD_FROM,))
    finally:
        con.close()
    l['start'] = pd.to_datetime(l['notes'].map(lambda s: (json.loads(s) or {}).get('start_utc') if s else None),
                                utc=True, errors='coerce')
    l['fetched'] = pd.to_datetime(l['fetched_at'], utc=True, errors='coerce')
    l = l[l['start'].notna() & l['fetched'].notna() & (l['fetched'] < l['start'])].sort_values('fetched')
    lastline = l.groupby('event_key').tail(1).copy()
    lastline['h'] = lastline['home'].map(NBA_ABBR)
    lastline['a'] = lastline['away'].map(NBA_ABBR)
    res = load_results('NBA')
    res['h'] = res['home'].map(NBA_ABBR)
    res['a'] = res['away'].map(NBA_ABBR)
    c = dict(forward_dk_games=int(len(lastline)), dk_fav_10plus=0, no_quote_snapshot=0, dog_3p5_not_listed=0, unsettled=0)
    rows = []
    for _, g in lastline.iterrows():
        if pd.isna(g['line']) or abs(float(g['line'])) < 10 or pd.isna(g['h']) or pd.isna(g['a']):
            continue
        c['dk_fav_10plus'] += 1
        fav = g['h'] if g['line'] < 0 else g['a']
        dog = g['a'] if g['line'] < 0 else g['h']
        teams = g['a'] + g['h']
        x = sp[(sp['game_date_pt'] == g['game_date']) &
               (sp['event_ticker'].str.split('-').str[1].str[7:] == teams)]
        if len(x) == 0:
            c['no_quote_snapshot'] += 1
            continue
        x = x[x['side'] == 'yes'].copy()
        x['code'] = x['ticker'].map(code_of)
        x = x[(x['code'] == dog) & (x['line'] == 3.5) & x['yes_bid'].notna() & (x['yes_bid'] > 0)]
        if len(x) == 0:
            c['dog_3p5_not_listed'] += 1
            continue
        ask = round(1.0 - float(x['yes_bid'].iloc[0]), 4)
        if not (0 < ask < 1):
            c['dog_3p5_not_listed'] += 1
            continue
        rr = res[(res['game_date'] == g['game_date']) & (res['h'] == g['h']) & (res['a'] == g['a'])]
        if len(rr) == 0:
            c['unsettled'] += 1
            continue
        fm = (rr['home_score'].iloc[0] - rr['away_score'].iloc[0]) if fav == g['h'] else \
             (rr['away_score'].iloc[0] - rr['home_score'].iloc[0])
        rows.append(dict(game='nba|' + g['game_date'] + '|' + teams, date=g['game_date'], ask=ask,
                         y=1.0 if fm >= -3 else 0.0, no_ask_above_be=bool(ask > 0.89)))
    cov.update(c)
    df = add_pnl(rows)
    return df, cov, None


def main():
    now = datetime.fromisoformat(ASOF).replace(tzinfo=PT) if ASOF else datetime.now(PT)
    deadline = now >= DEADLINE
    out = dict(prereg='MR-63', forward_from=FWD_FROM, seed=SEED, bootstrap_draws=B,
               run_at_pt=now.isoformat(timespec='seconds'), deadline_reached=deadline)
    rng = np.random.default_rng(SEED)

    a, cova = track_a()
    sa = summarize(a, rng)
    out['track_A'] = dict(definition='nhl|player_points|no, 0.80<=ask<0.85, forward_tracker last pre-tip',
                          summary=sa, coverage=cova,
                          status=decide(sa, 100, 30, 5, 250, deadline))

    b1, covb1, blocked1 = track_b1()
    sb1 = summarize(b1, rng)
    out['track_B1'] = dict(definition='NHL fav +1.5, 0.55<=p_fav<0.60 (no ENG filter: none defined in 6673420e9)',
                           summary=sb1, coverage=covb1,
                           status=blocked1 or decide(sb1, 40, 40, 8, 80, deadline))

    b2, covb2, blocked2 = track_b2()
    sb2 = summarize(b2, rng)
    out['track_B2'] = dict(definition='NBA fav +3.5, DK pregame spread fav >= 10',
                           summary=sb2, coverage=covb2,
                           break_even_no_ask_ceiling=dict(multiseason_hit_0p9073_ceil=0.89, ytd_hit_0p9298_ceil=0.91),
                           legs_above_be_ceiling_0p89=int(b2['no_ask_above_be'].sum()) if len(b2) and 'no_ask_above_be' in b2 else 0,
                           status=blocked2 or decide(sb2, 30, 30, 8, 60, deadline))

    with open(os.path.join(HERE, 'score_forward.json'), 'w') as fh:
        json.dump(out, fh, indent=1, sort_keys=True)

    def fmt(t):
        s = out[t]['summary']
        ci = lambda v: 'na' if not v else f"[{v[0]:+.4f},{v[1]:+.4f}]"
        r = 'na' if 'mean_r_ceil' not in s else f"{s['mean_r_ceil']:+.4f}"
        return (f"{t}: n={s['n']} games={s['games']} dates={s['dates']} mean_r_ceil={r} "
                f"CI_game={ci(s.get('r_ceil_ci_game'))} CI_date={ci(s.get('r_ceil_ci_date'))} STATUS={out[t]['status']}")
    print(f"MR-63 forward window PT date >= {FWD_FROM} | seed={SEED} B={B} | deadline_reached={deadline}")
    for t in ('track_A', 'track_B1', 'track_B2'):
        print(fmt(t), '| coverage', json.dumps(out[t]['coverage'], sort_keys=True))


if __name__ == '__main__':
    main()
