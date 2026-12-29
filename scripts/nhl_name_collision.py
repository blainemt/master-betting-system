"""BUG-051/052 helper: NHL skater names shared by 2+ rostered players (read-only).

data/predictions/nhl_<date>.json is keyed by normalized name (models/v2/nhl/predict_daily.py line 73),
so a name shared by two skaters holds one entry that can carry the other skater's distribution
(VAN Elias Pettersson #40 / F 8480012 priced off D #25 / 8483678). Consumers that join by name
should treat such legs as unmodeled until the generator writes per-athlete_id entries (R-49).

Same roster rule as the slate planner guard (scripts/slate_planner.py nhl_duplicate_names):
per team, the latest cached roster in data/raw/nhl_v2/rosters dated on/before `date`, else the latest.
Fails closed: state() is INACTIVE when no roster is readable, when nhl_<date>.json is missing or
unreadable, or when a slate team has no readable roster. blocked() then blocks every NHL leg.
"""
import glob
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_CACHE = {}
_SUFFIXES = (' jr', ' sr', ' iii', ' ii', ' iv')
# stat words that follow the player name in Kalshi/Dabble leg descriptions
_STAT_WORDS = {'points', 'point', 'pts', 'shots', 'shot', 'sog', 'assists', 'assist', 'goals', 'goal',
               'anytime', 'blocked', 'blocks', 'saves', 'power', 'plus'}


def norm_name(n):
    n = unicodedata.normalize('NFKD', str(n or '')).encode('ascii', 'ignore').decode().lower()
    n = re.sub(r'\(#?\d+\)', ' ', n)          # drop jersey tags like "(#40)"
    n = n.replace('.', '').replace("'", '').replace('-', ' ')
    n = ' '.join(n.split())
    for suf in _SUFFIXES:
        if n.endswith(suf):
            n = n[: -len(suf)]
    return ' '.join(n.split())


def name_from_description(desc):
    """'Elias Pettersson (#40) points no 3+' / 'Elias Pettersson (#40): 1+ points' -> 'elias pettersson'."""
    s = str(desc or '').split(':')[0]
    words = []
    for w in s.split():
        wl = w.lower().strip(',')
        if wl in _STAT_WORDS or wl.split('_')[0] in _STAT_WORDS or wl in ('less', 'more', 'over', 'under', 'yes', 'no') \
                or re.match(r'^\d', w):
            break
        words.append(w)
    return norm_name(' '.join(words))


def _scan(date, root):
    key = (str(date), str(root))
    if key in _CACHE:
        return _CACHE[key]
    by_team = {}
    for f in sorted(glob.glob(str(Path(root) / 'data' / 'raw' / 'nhl_v2' / 'rosters' / '*.json'))):
        m = re.match(r'([A-Z]+)_(\d{4})_(\d{4}-\d{2}-\d{2})\.json$', Path(f).name)
        if m:
            by_team.setdefault(m.group(1), []).append((m.group(3), f))
    ids, loaded = {}, set()
    for team, lst in by_team.items():
        lst.sort()
        before = [x for x in lst if x[0] <= str(date)]
        pick = (before or lst)[-1][1]
        try:
            r = json.load(open(pick))
        except Exception:
            continue
        loaded.add(team)
        for grp in ('forwards', 'defensemen'):
            for p in r.get(grp) or []:
                nm = norm_name(f"{(p.get('firstName') or {}).get('default', '')} {(p.get('lastName') or {}).get('default', '')}")
                ids.setdefault(nm, set()).add(str(p.get('id')))
    dup = {k: sorted(v) for k, v in ids.items() if len(v) > 1}
    _CACHE[key] = (dup, loaded)
    return dup, loaded


def duplicate_names(date, root=ROOT):
    return _scan(date, root)[0]


def state(date, root=ROOT):
    """('ACTIVE', detail) or ('INACTIVE', reason)."""
    _, loaded = _scan(date, root)
    if not loaded:
        return 'INACTIVE', 'no readable NHL roster cache'
    pf = Path(root) / 'data' / 'predictions' / f'nhl_{date}.json'
    if not pf.exists():
        return 'INACTIVE', f'{pf.name} missing: cannot check roster coverage of the slate teams'
    try:
        teams = {v.get('team') for v in (json.load(open(pf)).get('players') or {}).values() if v.get('team')}
    except Exception as e:
        return 'INACTIVE', f'{pf.name} unreadable ({type(e).__name__})'
    missing = sorted(t for t in teams if t not in loaded)
    if missing:
        return 'INACTIVE', 'no readable roster for slate teams ' + ','.join(missing)
    return 'ACTIVE', f'{len(loaded)} team rosters read; all {len(teams)} slate teams covered'


def blocked(date, name, root=ROOT):
    """(True, reason) if an NHL leg for `name` must be treated as unmodeled; else (False, None)."""
    st, detail = state(date, root)
    if st != 'ACTIVE':
        return True, f'NHL name-collision guard INACTIVE ({detail}); NHL legs fail closed (BUG-052)'
    nn = norm_name(name)
    dup = duplicate_names(date, root)
    if nn in dup:
        return True, (f"'{nn}' is shared by {len(dup[nn])} rostered NHL skaters ({', '.join(dup[nn])}); "
                      'the name-keyed prediction may hold the other skater\'s distribution (BUG-051)')
    return False, None
