#!/usr/bin/env python3
"""NFL v2 projection input refresh + coverage gate (Issues Bot, Dec 8 2026).

Root cause it fixes: models/v2/nfl/core.py reads data/raw/nfl_v2/snap_counts_{2020..2026}.csv,
which were cached once and never re-downloaded. Every game after the cached snapshot merged
as snap=NaN -> fillna(0), so snap3/snap8/snap_ewma, routes proxy, route_proxy and the
targets/receptions/receiving-yards opportunity chains collapsed toward zero. In Nov 2026 the
2026 snap file stopped at week 6, so by Nov 15-22 most players served snap3=0 and receptions
projections ran ~0.55x season average. The files were later deleted by disk offloads
(Nov 22 and Dec 1), so today core.load() cannot run at all. v3 pbp_teams.csv (dropbacks/EPA)
was lost Nov 22 and never rebuilt (pbp_available=0 on every forecast since Nov 23).

What it does (free nflverse downloads only; atomic tmp+rename; touches nothing else):
  1. snap_counts_<season>.csv: downloads any missing season, and ALWAYS re-downloads the
     current season (the stale-cache failure mode).
  2. --pbp: rebuilds data/raw/nfl_v2/v3/pbp_teams.csv (same columns and per-season aggregation as
     models/v2/nfl/v3_sources.py, which builds range(2020, 2027)) for every season 2020..current
     (--pbp-seasons overrides). Dec 9 2026 fix: the old default 2025 2026 made the 4-hourly cron drop
     2020-24, so retrains could not reproduce the live p0 weights. Per-season aggregates are cached in
     data/raw/nfl_v2/v3/pbp_seasons/pbp_teams_<season>.csv; finished seasons are downloaded only when
     their cache is missing (or seeded from the existing combined file), the current and previous season
     are always re-downloaded. The combined file is backed up to pbp_teams.csv.<YYYYmmddTHHMMSS>.bak in
     the same directory before an atomic replace, and a candidate missing any expected season, or with
     fewer team-games for a season than the current file, is rejected (old file kept).
  3. Roster: always re-downloads data/raw/nfl_v4/roster_weekly_2026.csv (nflverse weekly_rosters, the same
     source predict_daily.py's cached_get used; that cache was write-once and went stale Oct 30, then was
     offloaded Dec 1). Atomic write; verified for rows, week coverage, all 32 teams and ACT skill players.
  4. Coverage gate: for every completed week of the current season in data/raw/nfl_week_<season>.csv,
     share of WR/TE/RB/QB rows with targets/carries/attempts > 0 that have a snap match. Fails (exit 2)
     if any week < --min-coverage (default 0.90). Writes data/raw/nfl_v2/INPUTS_CHECK.json.

Usage (run right before models/v2/nfl/predict_daily.py on every NFL slate):
  nice -n 10 ionice -c2 -n7 python3 scripts/nfl_inputs_refresh.py --pbp
  python3 scripts/nfl_inputs_refresh.py --check-only     # gate only, no downloads
"""
import argparse, gzip, hashlib, io, json, os, sys, tempfile, urllib.request
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from models.harness import norm_name

DATA_ROOT = Path(os.environ.get('NFL_INPUTS_DATA_ROOT', ROOT))  # tests only: temp copy of data/raw
V2 = DATA_ROOT / 'data/raw/nfl_v2'
V4 = DATA_ROOT / 'data/raw/nfl_v4'
SNAP_URL = 'https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_{s}.csv'
ROSTER_URL = 'https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_{s}.csv'
PBP_URL = 'https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{s}.csv.gz'
UA = {'User-Agent': 'master-betting-nfl-inputs-refresh/1.0'}


def get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.' + path.name + '.')
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def refresh_snaps(seasons, current, log):
    for s in seasons:
        p = V2 / f'snap_counts_{s}.csv'
        if p.exists() and s != current:
            log.append(dict(file=str(p.relative_to(DATA_ROOT)), action='kept')); continue
        body = get(SNAP_URL.format(s=s))
        df = pd.read_csv(io.BytesIO(body), usecols=['game_id', 'week', 'team', 'player', 'offense_pct'])
        if df.empty:
            raise SystemExit(f'empty snap file for {s}')
        old = p.stat().st_size if p.exists() else None
        atomic_write(p, body)
        log.append(dict(file=str(p.relative_to(DATA_ROOT)), action='downloaded', bytes=len(body), prev_bytes=old,
                        sha256=hashlib.sha256(body).hexdigest(), max_week=int(df.week.max())))


def refresh_roster(season, log):
    """Download, verify, then atomically replace data/raw/nfl_v4/roster_weekly_<season>.csv."""
    body = get(ROSTER_URL.format(s=season), timeout=180)
    df = pd.read_csv(io.BytesIO(body), low_memory=False, usecols=['season', 'team', 'week', 'status', 'position', 'gsis_id', 'full_name'])
    problems = []
    if len(df) < 20000: problems.append(f'only {len(df)} rows')
    if set(df.season.unique()) != {season}: problems.append('wrong season')
    if df.team.nunique() < 32: problems.append(f'{df.team.nunique()} teams')
    skill = df[(df.status == 'ACT') & df.position.isin(['WR', 'TE', 'QB', 'RB']) & df.gsis_id.notna()]
    latest = df.groupby('team').week.max()
    thin = [t for t, w in latest.items() if len(skill[(skill.team == t) & (skill.week == w)]) < 8]
    if thin: problems.append('teams with <8 ACT skill players in latest week: ' + ','.join(thin))
    p = V4 / f'roster_weekly_{season}.csv'
    old = p.stat().st_size if p.exists() else None
    if problems:
        log.append(dict(file=str(p.relative_to(DATA_ROOT)), action='REJECTED', problems=problems))
        raise SystemExit('roster refresh rejected: ' + '; '.join(problems))
    atomic_write(p, body)
    log.append(dict(file=str(p.relative_to(DATA_ROOT)), action='downloaded', bytes=len(body), prev_bytes=old, rows=len(df),
                    weeks=[int(df.week.min()), int(df.week.max())], teams=int(df.team.nunique()),
                    sha256=hashlib.sha256(body).hexdigest()))


PBP_COLS = ['game_id', 'posteam', 'defteam', 'epa', 'plays', 'pass_epa', 'pass_plays', 'qb_dropback']
PBP_FIRST_SEASON = 2020  # models/v2/nfl/v3_sources.py: range(2020, 2027)


def pbp_season_of(df):
    return df.game_id.astype(str).str[:4].astype(int)


def aggregate_pbp_season(s):
    """Same per-season aggregation as models/v2/nfl/v3_sources.py (and Issues Bot's earlier rebuild)."""
    needed = ['game_id', 'posteam', 'defteam', 'epa', 'pass', 'rush', 'qb_dropback']
    body = get(PBP_URL.format(s=s), timeout=300)
    sums = []
    for chunk in pd.read_csv(io.BytesIO(body), compression='gzip', usecols=lambda c: c in needed,
                             chunksize=100000, low_memory=False):
        chunk = chunk[chunk.posteam.notna() & chunk.defteam.notna()].copy(); chunk['plays'] = 1
        chunk['pass_epa'] = chunk.epa * chunk['pass']; chunk['pass_plays'] = chunk['pass']
        sums.append(chunk.groupby(['game_id', 'posteam', 'defteam'])[['epa', 'plays', 'pass_epa', 'pass_plays', 'qb_dropback']].sum())
    part = pd.concat(sums).groupby(level=[0, 1, 2]).sum().reset_index()
    nbytes = len(body); del body
    return part[PBP_COLS], nbytes


def backup_file(path):
    """Copy path to path.<YYYYmmddTHHMMSS local>.bak in the same directory (never overwrites a .bak)."""
    import shutil
    stamp = datetime.now().strftime('%Y%m%dT%H%M%S')
    bak = path.with_name(f'{path.name}.{stamp}.bak')
    i = 1
    while bak.exists():
        bak = path.with_name(f'{path.name}.{stamp}_{i}.bak'); i += 1
    shutil.copy2(path, bak)
    return bak


def rebuild_pbp(seasons, current, log):
    seasons = sorted(set(int(x) for x in seasons))
    expected = list(range(PBP_FIRST_SEASON, current + 1))
    out = V2 / 'v3' / 'pbp_teams.csv'
    cache_dir = V2 / 'v3' / 'pbp_seasons'
    # round_trip: pandas' default float parser is off by 1 ulp on some values, which would
    # rewrite cached seasons with slightly different text on every cron run.
    existing = pd.read_csv(out, float_precision='round_trip') if out.exists() else None
    ex_by = {}
    if existing is not None:
        es = pbp_season_of(existing)
        ex_by = {int(k): g.reset_index(drop=True) for k, g in existing.groupby(es)}
    pieces = []
    for s in seasons:
        cache = cache_dir / f'pbp_teams_{s}.csv'
        # Current and previous season are always re-downloaded (new games, late stat corrections);
        # older finished seasons download only when neither the cache nor the combined file has them.
        fresh = s >= current - 1
        if not fresh and cache.exists():
            part = pd.read_csv(cache, float_precision='round_trip')[PBP_COLS]; action = 'cached'
        elif not fresh and s in ex_by:
            part = ex_by[s][PBP_COLS]; action = 'seeded_from_combined'
            atomic_write(cache, part.to_csv(index=False).encode())
        else:
            try:
                part, nbytes = aggregate_pbp_season(s)
            except Exception as e:  # network/parse failure: fall back to what we already have
                if cache.exists():
                    part = pd.read_csv(cache, float_precision='round_trip')[PBP_COLS]; action = f'download_failed_used_cache: {e!r}'[:200]
                elif s in ex_by:
                    part = ex_by[s][PBP_COLS]; action = f'download_failed_used_combined: {e!r}'[:200]
                else:
                    log.append(dict(pbp_season=s, action=f'download_failed_no_fallback: {e!r}'[:200])); continue
            else:
                atomic_write(cache, part.to_csv(index=False).encode())
                log.append(dict(pbp_season=s, action='downloaded', bytes=nbytes, team_games=len(part)))
                pieces.append(part); continue
        log.append(dict(pbp_season=s, action=action, team_games=len(part)))
        pieces.append(part)
    if not pieces:
        log.append(dict(file=str(out.relative_to(DATA_ROOT)), action='REJECTED', problems=['no pbp seasons built']))
        return
    cand = pd.concat(pieces, ignore_index=True)[PBP_COLS]
    cs = pbp_season_of(cand)
    cand_counts = {int(k): int(v) for k, v in cand.groupby(cs).size().items()}
    problems = [f'missing season {y}' for y in expected if cand_counts.get(y, 0) == 0]
    for y, g in ex_by.items():
        if y in seasons and cand_counts.get(y, 0) < len(g):
            problems.append(f'season {y} shrank {len(g)} -> {cand_counts.get(y, 0)} team-games')
    if problems:
        log.append(dict(file=str(out.relative_to(DATA_ROOT)), action='REJECTED', problems=problems,
                        candidate_seasons=cand_counts))
        return
    data = cand.to_csv(index=False).encode()
    if existing is not None and out.read_bytes() == data:
        log.append(dict(file=str(out.relative_to(DATA_ROOT)), action='unchanged', seasons=cand_counts))
        return
    bak = backup_file(out) if out.exists() else None
    atomic_write(out, data)
    log.append(dict(file=str(out.relative_to(DATA_ROOT)), action='rebuilt', seasons=cand_counts,
                    backup=str(bak.relative_to(DATA_ROOT)) if bak else None))


def coverage(current, min_cov):
    games = pd.read_csv(DATA_ROOT / 'data/raw/nfl_games.csv')
    w = pd.read_csv(DATA_ROOT / f'data/raw/nfl_week_{current}.csv', low_memory=False,
                    usecols=['player_id', 'player_display_name', 'position', 'team', 'week', 'game_id', 'targets', 'carries', 'attempts'])
    w = w[w.position.isin(['WR', 'TE', 'QB', 'RB']) & w.player_id.notna() & w.player_display_name.notna()].copy()
    for c in ('targets', 'carries', 'attempts'):
        w[c] = pd.to_numeric(w[c], errors='coerce').fillna(0)
    w = w[(w.targets + w.carries + w.attempts) > 0]
    w['namekey'] = w.player_display_name.map(norm_name)
    p = V2 / f'snap_counts_{current}.csv'
    if not p.exists():
        return dict(ok=False, reason=f'missing {p.relative_to(DATA_ROOT)}', weeks={})
    s = pd.read_csv(p, usecols=['game_id', 'team', 'player', 'offense_pct'])
    s = s[s.player.notna()].copy(); s['namekey'] = s.player.map(norm_name)
    s = s.groupby(['game_id', 'team', 'namekey'], as_index=False).offense_pct.max()
    m = w.merge(s, on=['game_id', 'team', 'namekey'], how='left')
    by = m.groupby('week').apply(lambda x: round(float(x.offense_pct.notna().mean()), 4), include_groups=False).to_dict()
    bad = {int(k): v for k, v in by.items() if v < min_cov}
    missing_seasons = [y for y in range(2020, current + 1) if not (V2 / f'snap_counts_{y}.csv').exists()]
    pbp = V2 / 'v3' / 'pbp_teams.csv'
    pbp_cov = None
    if pbp.exists():
        pt = pd.read_csv(pbp, usecols=['game_id', 'posteam'])
        played = set(map(tuple, w[['game_id', 'team']].drop_duplicates().values))
        have = set(map(tuple, pt.values))
        pbp_cov = round(len(played & have) / max(len(played), 1), 4)
    pbp_expected = list(range(PBP_FIRST_SEASON, current + 1))
    pbp_seasons = {}
    if pbp.exists():
        ps = pd.read_csv(pbp, usecols=['game_id'])
        pbp_seasons = {int(k): int(v) for k, v in ps.groupby(pbp_season_of(ps)).size().items()}
    pbp_missing = [y for y in pbp_expected if pbp_seasons.get(y, 0) == 0]
    return dict(ok=not bad and not missing_seasons and not pbp_missing,
                pbp_seasons=pbp_seasons, pbp_expected_seasons=pbp_expected, pbp_missing_seasons=pbp_missing,
                weeks={int(k): v for k, v in by.items()}, below_min=bad,
                missing_snap_seasons=missing_seasons, latest_stat_week=int(w.week.max()),
                pbp_teams_present=pbp.exists(), pbp_team_game_coverage_current=pbp_cov)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--season', type=int, default=2026)
    ap.add_argument('--check-only', action='store_true')
    ap.add_argument('--pbp', action='store_true')
    ap.add_argument('--pbp-seasons', type=int, nargs='+', default=None,
                    help='default: every season 2020..--season (same as models/v2/nfl/v3_sources.py)')
    ap.add_argument('--min-coverage', type=float, default=0.90)
    a = ap.parse_args()
    log = []
    if not a.check_only:
        refresh_snaps(range(2020, a.season + 1), a.season, log)
        refresh_roster(a.season, log)
        if a.pbp:
            rebuild_pbp(a.pbp_seasons or list(range(PBP_FIRST_SEASON, a.season + 1)), a.season, log)
    cov = coverage(a.season, a.min_coverage)
    report = dict(checked_at=datetime.now(timezone.utc).isoformat(), actions=log, coverage=cov)
    V2.mkdir(parents=True, exist_ok=True)
    atomic_write(V2 / 'INPUTS_CHECK.json', json.dumps(report, indent=1).encode())
    print(json.dumps(report, indent=1))
    if not cov['ok']:
        why = []
        if cov.get('below_min') or cov.get('missing_snap_seasons') or 'reason' in cov: why.append('snap coverage')
        if cov.get('pbp_missing_seasons'): why.append('pbp_teams.csv missing seasons ' + ','.join(map(str, cov['pbp_missing_seasons'])))
        print('NFL INPUTS GATE FAILED (' + ('; '.join(why) or 'see INPUTS_CHECK.json') + '): do not issue NFL v2 forecasts until fixed', file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
