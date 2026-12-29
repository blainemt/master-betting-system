#!/usr/bin/env python3
"""BUG-051: flag NHL prediction entries whose name key is shared by two rostered skaters.

Background: models/v2/nhl/predict_daily.py writes data/predictions/nhl_<date>.json with players keyed
by normalized name (`out.setdefault(norm_name(display), ...)`). When two rostered skaters share a
name, the first one processed creates the entry (its athlete_id is stamped) and the later one
overwrites the markets. Vancouver rosters both Elias Pettersson F #40 (8480012) and D #25 (8483678);
the entry is stamped 8480012 but carries the defenseman's distribution.

Read-only. Reads prediction JSON files, cached NHL rosters (data/raw/nhl_v2/rosters) and cached NHL
box scores (data/raw/nhl_box, data/raw/nhl_v2/box). Optionally reads a slate leg-pool CSV or a
candidate JSON to list affected legs. Never writes prediction files or databases.

Checks per prediction entry:
  1. name_collision: the entry's normalized display name belongs to 2+ skaters on the cached NHL
     rosters (league-wide, any team). Reported with the rostered ids/jerseys and which id is stamped.
  2. rate_mismatch_collision: (1) holds and, using box scores strictly before the slate date, the
     entry's points (or SOG) mean is closer to another same-name skater's per-game rate than to the
     stamped id's rate (log-ratio distance; needs >= 5 games for each compared player).
  3. rate_outlier (info only): stamped id has >= 5 games and actual per-game rate >= 0.4, and the
     model mean is below half of it. Noisy early in the season / for role changes; not a failure.
  4. duplicate athlete_id inside one file, or missing athlete_id.

Leg check (optional): for NHL prop legs, the ticker player segment is TEAM + first initial + last
name + jersey (e.g. VANEPETTERSSON40). A leg is flagged when its name matches a colliding entry and
the ticker jersey equals the jersey of a same-name skater other than the one whose distribution the
entry carries (the "distribution owner", inferred from rates), or when the distribution owner cannot
be inferred.

Exit code: 2 if any name_collision / rate_mismatch_collision / duplicate id / flagged leg, else 0.

Usage:
  python3 research/bugs/check_nhl_name_collision_bug051.py data/predictions/nhl_2026-12-16.json [...]
  python3 research/bugs/check_nhl_name_collision_bug051.py --all
  python3 research/bugs/check_nhl_name_collision_bug051.py --all --legs research/slate_planner/2026-12-16_leg_pool.csv
  python3 research/bugs/check_nhl_name_collision_bug051.py FILE --roster-dir DIR --box-dir DIR --json
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROSTER_DIR = ROOT / 'data' / 'raw' / 'nhl_v2' / 'rosters'
DEFAULT_BOX_DIRS = [ROOT / 'data' / 'raw' / 'nhl_box', ROOT / 'data' / 'raw' / 'nhl_v2' / 'box']
MIN_GP = 5


def norm_name(s):
    """Same normalization as models/harness.norm_name (the generator's key) and tolerant of a
    Kalshi '(#40)' suffix."""
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = s.replace('.', '').replace("'", '')
    s = re.sub(r'\(#?\d+\)', ' ', s)
    for suf in (' jr', ' sr', ' iii', ' ii'):
        if s.endswith(suf):
            s = s[: -len(suf)]
    return ' '.join(s.split())


def slate_date_of(path, data):
    m = re.search(r'nhl_(\d{4}-\d{2}-\d{2})', os.path.basename(path))
    return m.group(1) if m else str(data.get('date') or '')[:10]


# ------------------------------------------------------------------ rosters
def load_rosters(roster_dir, asof=None):
    """Return list of skaters {team, group, pid, name, key, jersey} from cached roster files.

    Uses, per team, the latest cached roster dated on/before `asof` when one exists, else the
    latest cached roster for that team. Also returns the files used.
    """
    files = sorted(glob.glob(str(Path(roster_dir) / '*.json')))
    by_team = defaultdict(list)
    for f in files:
        b = os.path.basename(f)
        m = re.match(r'([A-Z]+)_(\d{4})_(\d{4}-\d{2}-\d{2})\.json$', b)
        if not m:
            continue
        by_team[m.group(1)].append((m.group(3), f))
    skaters, used = [], []
    for team, lst in sorted(by_team.items()):
        lst.sort()
        pick = None
        if asof:
            before = [x for x in lst if x[0] <= asof]
            pick = before[-1] if before else None
        if pick is None:
            pick = lst[-1]
        used.append(pick[1])
        try:
            r = json.load(open(pick[1]))
        except Exception:
            continue
        for group in ('forwards', 'defensemen'):
            for p in r.get(group, []) or []:
                name = f"{(p.get('firstName') or {}).get('default', '')} {(p.get('lastName') or {}).get('default', '')}".strip()
                skaters.append(dict(team=team, group=group, pid=str(p.get('id')), name=name,
                                    key=norm_name(name), jersey=p.get('sweaterNumber')))
    return skaters, used


def collisions_by_name(skaters):
    by = defaultdict(dict)
    for s in skaters:
        by[s['key']][s['pid']] = s
    return {k: list(v.values()) for k, v in by.items() if len(v) > 1}


# ------------------------------------------------------------------ box scores -> as-of rates
_BOX_CACHE = {}


def load_rates(box_dirs, before_date):
    """Per-player {gp, pts, sog} from cached final box scores with gameDate < before_date."""
    key = (tuple(map(str, box_dirs)), before_date)
    if key in _BOX_CACHE:
        return _BOX_CACHE[key]
    seen = set()
    rates = defaultdict(lambda: dict(gp=0, pts=0, sog=0))
    for d in box_dirs:
        for f in glob.glob(str(Path(d) / '*.json')):
            gid = os.path.basename(f)
            if gid in seen:
                continue
            try:
                b = json.load(open(f))
            except Exception:
                continue
            if 'playerByGameStats' not in b or b.get('gameState') not in ('OFF', 'FINAL'):
                continue
            gd = b.get('gameDate') or ''
            if before_date and not gd < before_date:
                seen.add(gid)
                continue
            seen.add(gid)
            for side in ('homeTeam', 'awayTeam'):
                grp = b['playerByGameStats'].get(side) or {}
                for g in ('forwards', 'defense'):
                    for p in grp.get(g, []) or []:
                        r = rates[str(p.get('playerId'))]
                        r['gp'] += 1
                        r['pts'] += int(p.get('points') or 0)
                        r['sog'] += int(p.get('sog') or 0)
    out = dict(rates)
    _BOX_CACHE[key] = out
    return out


def per_game(rates, pid, stat):
    r = rates.get(str(pid))
    if not r or r['gp'] < MIN_GP:
        return None
    return r[stat] / r['gp']


def _dist(model_mean, rate):
    return abs(math.log((model_mean + 0.02) / (rate + 0.02)))


# ------------------------------------------------------------------ core check
def check_file(path, roster_dir=DEFAULT_ROSTER_DIR, box_dirs=DEFAULT_BOX_DIRS):
    data = json.load(open(path))
    day = slate_date_of(path, data)
    skaters, roster_files = load_rosters(roster_dir, asof=day)
    coll = collisions_by_name(skaters)
    rates = load_rates(box_dirs, day)
    players = data.get('players') or {}
    findings, info = [], []
    ids = defaultdict(list)
    for k, v in players.items():
        aid = v.get('athlete_id')
        if aid in (None, '') and not (v.get('name_collision') and not (v.get('markets') or {})):
            findings.append(dict(kind='missing_athlete_id', key=k))
        else:
            ids[str(aid)].append(k)
    for aid, ks in ids.items():
        if len(ks) > 1:
            findings.append(dict(kind='duplicate_athlete_id', athlete_id=aid, keys=ks))
    for k, v in players.items():
        nm = norm_name(v.get('display', k))
        aid = str(v.get('athlete_id'))
        mk = v.get('markets') or {}
        if '#' in k and nm in coll:
            # patched generator: per-skater entry "<name>#<athlete_id>"; check the key matches the stamped id
            if k.split('#', 1)[1] != aid:
                findings.append(dict(kind='id_key_mismatch', key=k, athlete_id=aid))
            same = {x['pid']: x for x in coll[nm]}
            if aid in same:
                mm = _mean(mk, 'player_points')
                rs = {pid: per_game(rates, pid, 'pts') for pid in same}
                rs = {p_: r_ for p_, r_ in rs.items() if r_ is not None}
                if mm is not None and len(rs) >= 2 and aid in rs:
                    ds = {p_: _dist(mm, r_) for p_, r_ in rs.items()}
                    best = min(ds, key=ds.get)
                    if best != aid and ds[aid] - ds[best] >= 0.25:
                        findings.append(dict(kind='rate_mismatch_id_entry', key=k, athlete_id=aid, closer_to=best,
                                             model_points_mean=round(mm, 3)))
            continue
        if nm in coll and v.get('name_collision') and not mk and v.get('athlete_id') in (None, ''):
            # patched generator (BUG-051 fix): shared name key is an unmodeled marker; each skater is
            # kept under "<name>#<athlete_id>". Only a marker that still carries markets is a failure.
            info.append(dict(kind='collision_marker_unmodeled', key=k, collision_athlete_ids=v.get('collision_athlete_ids')))
            continue
        if nm in coll:
            same = coll[nm]
            f = dict(kind='name_collision', key=k, team=v.get('team'), stamped_athlete_id=aid,
                     rostered=[dict(pid=s['pid'], team=s['team'], jersey=s['jersey'], group=s['group']) for s in same],
                     model_points_mean=_mean(mk, 'player_points'), model_sog_mean=_mean(mk, 'player_shots_on_goal'),
                     rates_asof={s['pid']: dict(gp=rates.get(s['pid'], {}).get('gp', 0),
                                                pts_pg=_round(per_game(rates, s['pid'], 'pts')),
                                                sog_pg=_round(per_game(rates, s['pid'], 'sog'))) for s in same},
                     distribution_owner=None, owner_basis=None)
            owner, basis = infer_owner(f, same, aid)
            f['distribution_owner'], f['owner_basis'] = owner, basis
            if owner is not None and owner != aid:
                f['kind'] = 'rate_mismatch_collision'
            findings.append(f)
        # info-only outliers vs stamped id
        for market, stat in (('player_points', 'pts'), ('player_shots_on_goal', 'sog')):
            mm = _mean(mk, market)
            act = per_game(rates, aid, stat)
            if mm is not None and act is not None and act >= 0.4 and mm < 0.5 * act:
                info.append(dict(kind='rate_outlier', key=k, athlete_id=aid, market=market,
                                 model_mean=round(mm, 3), actual_pg=round(act, 3), name_collision=nm in coll))
    return dict(file=str(path), slate_date=day, players=len(players), roster_files=len(roster_files),
                league_duplicate_names={k: [dict(pid=s['pid'], team=s['team'], jersey=s['jersey']) for s in v] for k, v in coll.items()},
                findings=findings, info=info)


def _mean(mk, market):
    m = mk.get(market)
    if isinstance(m, dict) and isinstance(m.get('mean'), (int, float)):
        return float(m['mean'])
    return None


def _round(x):
    return None if x is None else round(x, 3)


def infer_owner(f, same, aid):
    """Which same-name skater's history the entry's distribution looks like (points first, then SOG)."""
    for field, rk in (('model_points_mean', 'pts_pg'), ('model_sog_mean', 'sog_pg')):
        mm = f[field]
        if mm is None:
            continue
        ds = {pid: _dist(mm, r[rk]) for pid, r in f['rates_asof'].items() if r[rk] is not None}
        if len(ds) < 2:
            continue
        best = min(ds, key=ds.get)
        others = [d for p, d in ds.items() if p != best]
        if others and min(others) - ds[best] >= 0.25:  # clearly closer to one player
            return best, field
    return None, None


# ------------------------------------------------------------------ legs
TICK = re.compile(r'^(KXNHL[A-Z]+)-([0-9]{2}[A-Z]{3}[0-9]{2}[A-Z]+)-([A-Z]+[0-9]*)-([0-9]+)$')


def read_legs(path):
    path = str(path)
    legs = []
    if path.endswith('.csv'):
        for r in csv.DictReader(open(path)):
            lid = r.get('leg_id') or r.get('ticker') or ''
            legs.append(dict(leg_id=lid, ticker=lid.split('|')[0], side=(r.get('side') or '').lower(),
                             sport=(r.get('sport') or r.get('league') or '').upper(), player=r.get('player') or ''))
    else:
        d = json.load(open(path))
        def walk(o):
            if isinstance(o, dict):
                if isinstance(o.get('ticker'), str):
                    legs.append(dict(leg_id=o['ticker'] + '|' + str(o.get('side', '')).lower(), ticker=o['ticker'],
                                     side=str(o.get('side', '')).lower(), sport=str(o.get('league') or o.get('sport') or '').upper(),
                                     player=o.get('player') or ''))
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(d)
    out, seen = [], set()
    for l in legs:
        if not l['ticker'].startswith('KXNHL'):
            continue
        k = (l['ticker'], l['side'])
        if k in seen:
            continue
        seen.add(k)
        out.append(l)
    return out


def check_legs(legs, file_result, pred_players, roster_dir=DEFAULT_ROSTER_DIR):
    coll_entries = {f['key']: f for f in file_result['findings'] if f['kind'] in ('name_collision', 'rate_mismatch_collision')}
    if not coll_entries:
        return []
    flagged = []
    for l in legs:
        m = TICK.match(l['ticker'])
        if not m:
            continue
        seg = m.group(3)
        jm = re.search(r'(\d+)$', seg)
        jersey = int(jm.group(1)) if jm else None
        for key, f in coll_entries.items():
            names = {norm_name(l['player'])} if l['player'] else set()
            disp = norm_name((pred_players.get(key) or {}).get('display', key))
            parts = disp.split()
            code = (parts[0][0] + parts[-1]).upper().replace(' ', '') if len(parts) >= 2 else None
            seg_letters = re.sub(r'\d+$', '', seg)
            team_ok = seg_letters.startswith(str(f.get('team') or '??'))
            if not ((disp in names) or (code and seg_letters.endswith(code) and team_ok)):
                continue
            jerseys = {s['pid']: s['jersey'] for s in f['rostered']}
            owner = f.get('distribution_owner')
            tick_pid = [pid for pid, j in jerseys.items() if j is not None and jersey is not None and int(j) == jersey]
            if owner is None:
                reason = 'distribution owner unknown for colliding name'
            elif tick_pid and owner not in tick_pid:
                reason = f"ticker jersey #{jersey} is {tick_pid[0]}, distribution looks like {owner}"
            elif not tick_pid:
                reason = f"ticker jersey #{jersey} matches no rostered same-name skater"
            else:
                continue
            flagged.append(dict(leg_id=l['leg_id'], player=l['player'], entry=key, reason=reason,
                                stamped_athlete_id=f['stamped_athlete_id'], distribution_owner=owner))
    return flagged


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='*')
    ap.add_argument('--all', action='store_true', help='check every data/predictions/nhl_*.json (non-provenance)')
    ap.add_argument('--legs', action='append', default=[], help='leg pool CSV or candidate JSON (repeatable)')
    ap.add_argument('--roster-dir', default=str(DEFAULT_ROSTER_DIR))
    ap.add_argument('--box-dir', action='append', default=None)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--show-info', action='store_true')
    a = ap.parse_args(argv)
    files = list(a.files)
    if a.all:
        files += [f for f in sorted(glob.glob(str(ROOT / 'data' / 'predictions' / 'nhl_*.json'))) if 'provenance' not in f]
    if not files:
        ap.error('give prediction files or --all')
    box_dirs = a.box_dir or [str(d) for d in DEFAULT_BOX_DIRS]
    bad = 0
    report = []
    legs_by_date = defaultdict(list)
    for lp in a.legs:
        for l in read_legs(lp):
            legs_by_date[lp].append(l)
    for f in files:
        res = check_file(f, a.roster_dir, box_dirs)
        res['flagged_legs'] = []
        if a.legs:
            pred = json.load(open(f)).get('players') or {}
            dcode = None
            try:
                import datetime as _dt
                dcode = _dt.date.fromisoformat(res['slate_date']).strftime('%y%b%d').upper()
            except Exception:
                pass
            for lp, legs in legs_by_date.items():
                sub = [l for l in legs if dcode is None or dcode in l['ticker']]
                for fl in check_legs(sub, res, pred, a.roster_dir):
                    fl['legs_file'] = lp
                    res['flagged_legs'].append(fl)
        fails = [x for x in res['findings'] if x['kind'] != 'rate_outlier']
        if fails or res['flagged_legs']:
            bad += 1
        report.append(res)
        if not a.json:
            print(f"== {res['file']} (slate {res['slate_date']}, {res['players']} players)")
            dn = res['league_duplicate_names']
            print('   league duplicate names on cached rosters:', ', '.join(f"{k} {[x['pid'] + '/#' + str(x['jersey']) for x in v]}" for k, v in dn.items()) or 'none')
            for x in res['findings']:
                print('   FLAG', json.dumps(x, default=str))
            for x in res['flagged_legs']:
                print('   LEG ', json.dumps(x, default=str))
            if a.show_info:
                for x in res['info']:
                    print('   info', json.dumps(x, default=str))
            if not res['findings'] and not res['flagged_legs']:
                print('   ok')
    if a.json:
        print(json.dumps(report, indent=1, default=str))
    print(f'files checked {len(report)}, files with flags {bad}', file=sys.stderr if a.json else sys.stdout)
    return 2 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
