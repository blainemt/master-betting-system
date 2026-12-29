#!/usr/bin/env python3
"""Daily game-context builder (absorbed from Officials & Context; generalised from build_context_2026-12-08.py).

Usage:  python3 research/matchup_features/build_context.py [--date YYYY-MM-DD] [--leagues nba,nhl,ncaab]
                                                          [--out-dir DIR] [--refresh-all] [--no-raw]
Output: research/context/YYYY-MM-DD.json  (one entry per game, key LEAGUE:AWAY@HOME:DATE, ESPN abbreviations)

Exit codes / stdout markers (one marker line, always the last line on stdout):
  0  OK          "OK wrote <path> games: NBA=.. NHL=.. NCAAB=.."   (file written or changed)
  0  NO_CHANGE   "NO_CHANGE <path> ..."                          (output exists, content identical; file untouched)
  2  DUPLICATE_KEY  "DUPLICATE_KEY <key> ..."  (nothing written)
  3  FAIL        "FAIL <reason>"  hard failure of a core source (scoreboard / team schedule / standings); nothing written
  4  PARTIAL     "PARTIAL wrote <path>; <what failed>"  output written but an auxiliary source (NBA/NHL officials pages) errored
"Not posted yet" for officials is NOT an error: games get officials=null + officials_status. Re-run later; if anything changed the
file is rewritten, otherwise NO_CHANGE.

Sources (free plain fetches only): ESPN public site API (scoreboard, team schedule, standings), official.nba.com referee assignments
(posted ~9:00 AM ET game day), scoutingtherefs.com daily NHL referees post. Read-only on repo sources; no DB access.
Freeze rule: a game already in the existing file whose tip has passed is carried over untouched (pre-game standings/records/officials
stay pre-game); games not yet tipped are rebuilt. Use --refresh-all to override.
Same-game rule: one ESPN event = one entry. If a re-run sees an existing event under a different key (e.g. neutral-site home/away swap
NCAAB:DUQ@RMU vs NCAAB:RMU@DUQ), the existing entry is kept under its original key and the scoreboard copy is dropped. If a file already holds
both keys for one event (same league + ESPN event id, or league + unordered team pair + date when an id is missing), exit 2 DUPLICATE_KEY.
"""
import argparse, concurrent.futures as cf, datetime as dt, gzip, hashlib, html as htmllib, json, os, re, sys, time, urllib.parse, urllib.request, zoneinfo

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
REFH = os.path.join(HERE, 'from_officials_context', 'ref_history')
PT = zoneinfo.ZoneInfo('America/Los_Angeles')
UA = 'Mozilla/5.0 (compatible; matchup-ctx/1.0)'
ESPN = 'https://site.api.espn.com/apis/site/v2/sports'
ESPN_V2 = 'https://site.api.espn.com/apis/v2/sports'
SPORT = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'ncaab': 'basketball/mens-college-basketball'}
ALT_FT_NHL = {'CGY': 3428, 'COL': 5280, 'UTA': 4226, 'EDM': 2159}  # arena-city elevation (public knowledge)
CITY2NHL = {'Montreal': 'MTL', 'Ottawa': 'OTT', 'Boston': 'BOS', 'Sunrise': 'FLA', 'New York': 'NYR', 'Raleigh': 'CAR', 'Philadelphia': 'PHI', 'Winnipeg': 'WPG', 'Chicago': 'CHI', 'Pittsburgh': 'PIT', 'Denver': 'COL', 'St. Louis': 'STL', 'Nashville': 'NSH', 'Calgary': 'CGY', 'Edmonton': 'EDM', 'Saint Paul': 'MIN', 'Seattle': 'SEA', 'San Jose': 'SJS', 'Las Vegas': 'VGK', 'Anaheim': 'ANA', 'Newark': 'NJD', 'Elmont': 'NYI', 'Tampa': 'TBL', 'Columbus': 'CBJ', 'Washington': 'WSH', 'Vancouver': 'VAN', 'Buffalo': 'BUF', 'Detroit': 'DET', 'Toronto': 'TOR', 'Dallas': 'DAL', 'Los Angeles': 'LAK', 'Salt Lake City': 'UTA'}
NATIONAL_TV = ['ESPN', 'ABC', 'TNT', 'NBA TV', 'Prime Video', 'NBC', 'Peacock', 'NBCSN', 'ESPN2', 'TBS', 'truTV', 'NHL Net', 'Disney+', 'Hulu', 'ESPNU', 'FS1', 'CBS', 'CBSSN', 'FOX', 'ESPN+', 'Peacock', 'Paramount+', 'TNT Sports']
VOLATILE = {'generated_at_pt', 'fetched_at'}

class DuplicateKey(Exception): pass
class CoreFail(Exception): pass


def log(*a): print(*a, file=sys.stderr)

# ---------------------------------------------------------------- fetch
def fetch(url, retries=3, timeout=30):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa
            last = e
            if getattr(e, 'code', None) in (400, 404):
                break
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f'fetch failed {url}: {last}')

def fetch_json(url): return json.loads(fetch(url))

def save_raw(rawdir, name, data):
    if not rawdir: return
    os.makedirs(os.path.dirname(os.path.join(rawdir, name)), exist_ok=True)
    b = data if isinstance(data, bytes) else json.dumps(data).encode()
    with gzip.open(os.path.join(rawdir, name + '.gz'), 'wb') as f: f.write(b)

def ptdate(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(PT)

# ---------------------------------------------------------------- repo geo / rivalry (read-only imports)
sys.path.insert(0, REPO)
def _geo():
    from models.nba_situ.geo import CITY, miles
    from models.nhl_situ.geo import TEAM as NHLT, km
    return CITY, miles, NHLT, km

def rivalry(lg, a, b):
    p = os.path.join(REPO, 'data', 'ref', f'rivalries_{lg}.json')
    if not os.path.exists(p): return None
    f = json.load(open(p)); al = f.get('aliases', {}); n = lambda t: al.get(t, t)
    for pr in f['pairs']:
        if {n(a), n(b)} == {n(x) for x in pr['teams']}: return pr['weight']
    return 0

# ---------------------------------------------------------------- schedules
def slim_schedule(j):
    ev = []
    me_id = j['team']['id']
    for e in j.get('events', []):
        c = e['competitions'][0]
        me = [x for x in c['competitors'] if x['team']['id'] == me_id]
        if not me: continue
        me = me[0]; opp = [x for x in c['competitors'] if x is not me][0]
        v = c.get('venue', {}).get('address', {})
        ev.append(dict(id=e['id'], dt=e['date'], home=me['homeAway'] == 'home', opp=opp['team'].get('abbreviation'), opp_id=opp['team']['id'],
                       city=v.get('city'), completed=c['status']['type'].get('completed', False), detail=c['status']['type'].get('detail'),
                       neutral=c.get('neutralSite'), notes=[n.get('headline') for n in c.get('notes', [])],
                       broadcasts=[b for x in c.get('broadcasts', []) for b in (x.get('names') or [(x.get('media') or {}).get('shortName')]) if b]))
    return sorted(ev, key=lambda x: x['dt'])

def get_schedule(lg, team_id, rawdir):
    j = fetch_json(f'{ESPN}/{SPORT[lg]}/teams/{team_id}/schedule')
    ev = slim_schedule(j)
    save_raw(rawdir, f'sched/{lg}_{team_id}.json', ev)
    return ev

def team_spot(lg, ev, event_id, opp_abbr, target, home, travel_fn):
    if not ev: return None
    for e in ev: e['_dt'] = ptdate(e['dt'])
    tonight = [e for e in ev if e['id'] == event_id] or [e for e in ev if e['_dt'].date() == target and e['opp'] == opp_abbr]
    if not tonight: return None
    t = tonight[0]
    prior = [e for e in ev if e['_dt'] < t['_dt'] and e['completed']]
    nxt = [e for e in ev if e['_dt'] > t['_dt']]
    d = lambda e: e['_dt'].date()
    pdays = [(target - d(e)).days for e in prior]
    rest = pdays[-1] - 1 if prior else None
    n_in = lambda w: 1 + sum(1 for x in pdays if x <= w - 1)
    seq = [(not e['home']) or bool(e['neutral']) for e in prior]  # neutral-site games count as away
    k = 0
    for a in reversed(seq):
        if a: k += 1
        else: break
    if not home or bool(t['neutral']): trip_no, after = k + 1, None
    else: trip_no, after = 0, (k if k > 0 else 0)
    last = prior[-1] if prior else None
    out = dict(team=None, games_before_tonight_in_window=[dict(date=str(d(e)), opp=e['opp'], home=e['home'], city=e['city'], result_detail=e['detail']) for e in prior[-6:]],
               days_rest=rest, back_to_back=(rest == 0) if rest is not None else None,
               games_in_last_4_days_incl_tonight=n_in(4), games_in_last_6_days_incl_tonight=n_in(6), games_in_last_8_days_incl_tonight=n_in(8),
               three_in_four=n_in(4) >= 3, four_in_six=n_in(6) >= 4, five_in_eight=n_in(8) >= 5,
               road_trip_game_number_if_away=(trip_no if not home else None), first_home_game_after_road_trip_len=(after if home else None),
               prev_game_city=last['city'] if last else None, prev_game_detail=last['detail'] if last else None,
               prev_game_overtime=bool(last and re.search(r'OT|SO', last['detail'] or '')) if last else None)
    out['travel_from_prev_game'] = travel_fn(last['city'], t['city']) if (last and travel_fn) else None
    out['next_game'] = dict(date=str(d(nxt[0])), opp=nxt[0]['opp'], home=nxt[0]['home'], days_after=(d(nxt[0]) - target).days,
                            rivalry_weight_vs_next_opp=None, notes=nxt[0]['notes']) if nxt else None
    return out, nxt

# ---------------------------------------------------------------- standings / motivation
def standings(lg, rawdir):
    j = fetch_json(f'{ESPN_V2}/{SPORT[lg]}/standings')
    save_raw(rawdir, f'standings_{lg}.json', j)
    out = {}
    def walk(n):
        if 'standings' in n:
            for e in n['standings']['entries']:
                out[e['team']['abbreviation']] = {x['name']: x.get('displayValue') for x in e['stats']}
        for c in n.get('children', []): walk(c)
    walk(j)
    if not out: raise CoreFail(f'standings {lg}: empty')
    return out

def mot(st, ab, lg):
    s = st.get(ab, {})
    return dict(record=s.get('overall') or (f"{s.get('wins')}-{s.get('losses')}" if s.get('wins') else None), playoff_seed=s.get('playoffSeed'),
                games_behind=s.get('gamesBehind'), streak=s.get('streak'), last10=s.get('Last Ten Games'), points=s.get('points') if lg == 'nhl' else None)

# ---------------------------------------------------------------- officials
def norm_ref(s): return s.replace('J.B.', 'JB').replace('.', '')

REF_SHRINK_K = 30  # shrinkage constant used by from_officials_context/ref_history/{nba_ref_tests,nhl_ref_tests}.py: dev_shrunk = S / (games + K)

def collapse_ref_index(df, k=REF_SHRINK_K):
    """Make an officials-history index (indexed by normalized name) unique.

    Duplicate labels are spelling variants of ONE official that normalization merges (verified Dec 10 2026 in the game-level
    ref files: NBA 'J.D. Ralls' 2023-11..2025-04 vs 'JD Ralls' 2025-10..2026-04; NHL 'Jordan Samuels-Thomas' ..2025-26 vs
    'Jordan Samuels Thomas' 2026-27; neither pair ever appears together in one game). They are combined exactly the way the
    index builder would have: recover the deviation sum S = dev_shrunk * (games + K) per variant, sum S and games, re-shrink
    with S_tot / (N_tot + K); raw devs = S_tot / N_tot. If a variant has no usable games count, fall back to the single variant
    with the most games (ties: first row in file order), so lookups always return one row. Returns (unique_df, notes list).
    """
    import pandas as pd
    notes = []
    if df.index.is_unique: return df, notes
    shr = [c for c in df.columns if c.endswith('_dev_shrunk')]
    out = []
    for name, grp in df.groupby(level=0, sort=False):
        if len(grp) == 1: out.append(grp); continue
        g = pd.to_numeric(grp['games'], errors='coerce')
        variants = [str(v) for v in grp['_src_name'].tolist()] if '_src_name' in grp.columns else []
        if g.notna().all() and (g > 0).all() and shr:
            n_tot = float(g.sum()); row = grp.iloc[0].copy(); row['games'] = int(round(n_tot))
            for c in shr:
                S = float((pd.to_numeric(grp[c], errors='coerce') * (g + k)).sum()); row[c] = S / (n_tot + k)
                raw = c.replace('_dev_shrunk', '_dev_raw')
                if raw in grp.columns: row[raw] = S / n_tot
            out.append(row.to_frame().T); how = f'aggregated {len(grp)} spelling variants (games {int(round(n_tot))})'
        else:
            j = int(g.fillna(-1).values.argmax()); out.append(grp.iloc[[j]]); how = f'picked variant with most games ({len(grp)} rows)'
        notes.append(f'{name}: {how}' + (f' [{", ".join(variants)}]' if variants else ''))
    res = pd.concat(out)
    for c in df.columns:  # restore dtypes lost by transpose
        if pd.api.types.is_numeric_dtype(df[c]): res[c] = pd.to_numeric(res[c], errors='coerce')
    res.index.name = df.index.name
    return res, notes

def one_row(df, key):
    """Single-row lookup that never returns a DataFrame (defensive; the index is de-duplicated at load)."""
    import pandas as pd
    r = df.loc[key]
    if isinstance(r, pd.DataFrame):
        g = pd.to_numeric(r['games'], errors='coerce').fillna(-1).values if 'games' in r.columns else [0] * len(r)
        r = r.iloc[int(g.argmax())]
    return r

def fetch_nba_crews(target, rawdir):
    """-> (crews dict {'Boston @ Atlanta': [4 names]}, status str). Page shows only the current game day."""
    b = fetch('https://official.nba.com/referee-assignments/')
    save_raw(rawdir, 'nba_official_assign.html', b)
    h = b.decode('utf8', 'ignore')
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', h, flags=re.S); t = re.sub(r'<[^>]+>', '\n', t)
    L = [x.strip() for x in t.split('\n') if x.strip()]
    if 'NBA Referee Assignments' not in L: raise RuntimeError('NBA assignments page layout changed (header missing)')
    i = L.index('NBA Referee Assignments')
    page_date = L[i + 1] if i + 1 < len(L) else ''
    try: pd_ = dt.datetime.strptime(page_date, '%B %d, %Y').date()
    except Exception: raise RuntimeError(f'NBA assignments page date unparsable: {page_date!r}')
    if pd_ != target: return {}, f'page_shows_{pd_}_not_{target} (only the current game day is published)'
    out = {}; k = i
    while k < len(L) and not L[k].startswith('G League'):
        if ' @ ' in L[k]:
            out[L[k]] = [re.sub(r'\s*\(#\d+\)', '', x).strip() for x in L[k + 1:k + 5] if '(#' in x]
        k += 1
    return out, ('ok' if out else 'not_posted_yet (assignments post ~9:00 AM ET game day)')

# official.nba.com assignment-page spellings that differ from ESPN's location/displayName/shortDisplayName/name.
# Keyed by ESPN abbreviation; compared after team_key() normalisation (lowercase, periods dropped, spaces collapsed).
NBA_TEAM_ALIASES = {
    'LAL': ['L.A. Lakers', 'LA Lakers', 'Los Angeles Lakers'],
    'LAC': ['L.A. Clippers', 'LA Clippers', 'Los Angeles Clippers'],
    'NY': ['NY Knicks', 'N.Y. Knicks'],
    'BKN': ['BK Nets', 'Brooklyn'],
    'GS': ['Golden St Warriors', 'Golden St.'],
    'NO': ['NOLA Pelicans', 'N.O. Pelicans'],
    'SA': ['San Antonio', 'San Antonio Spurs'],
    'OKC': ['OKC Thunder', 'Oklahoma City'],
    'PHX': ['Phoenix'], 'POR': ['Portland', 'Portland Trailblazers'], 'UTAH': ['Utah'],
}

def team_key(s):
    s = (s or '').lower().replace('.', '')
    return re.sub(r'\s+', ' ', s).strip()

def team_names(team):
    names = {team_key(x) for x in (team.get('location'), team.get('displayName'), team.get('shortDisplayName'), team.get('name')) if x}
    names |= {team_key(x) for x in NBA_TEAM_ALIASES.get(team.get('abbreviation'), [])}
    return names

def nba_official_block(names, oi, asof_sd, rawfetch):
    roles = ['crew_chief', 'referee', 'umpire', 'alternate']
    b = {r: (names[i] if i < len(names) else None) for i, r in enumerate(roles)}
    prof = {}
    for n in names:
        if oi is not None and norm_ref(n) in oi.index:
            r = one_row(oi, norm_ref(n))
            prof[n] = dict(games_in_history=int(r.games), whistle_dev_per100poss=round(r.whistle_dev_shrunk, 3), fta_dev_per100poss=round(r.fta_rate_dev_shrunk, 3), pace_dev_per48=round(r.pace48_dev_shrunk, 3), pts_total_dev=round(r.pts_tot_dev_shrunk, 2))
        else: prof[n] = None
    ok = [p for p in prof.values() if p]; crew = None
    if len(ok) >= 2 and asof_sd:
        import numpy as np
        crew = dict(whistle_idx=round(float(np.mean([p['whistle_dev_per100poss'] for p in ok])), 3), fta_idx=round(float(np.mean([p['fta_dev_per100poss'] for p in ok])), 3), pace_idx=round(float(np.mean([p['pace_dev_per48'] for p in ok])), 3))
        crew['whistle_z'] = round(crew['whistle_idx'] / asof_sd['whistle'], 2); crew['fta_z'] = round(crew['fta_idx'] / asof_sd['fta_rate'], 2); crew['pace_z'] = round(crew['pace_idx'] / asof_sd['pace48'], 2)
    b.update(source_url='https://official.nba.com/referee-assignments/', fetched_at=rawfetch, ref_profiles=prof, crew_index_asof_through_2025_26=crew,
             index_note='dev = shrunk (k=30) deviation vs rolling-300-game league baseline; whistle=fouls/100 poss (both teams), fta=FTA/100 poss, pace=poss/48. History: ESPN officials 2023-24..2025-26 (repo cache); z = crew idx / SD of crew idx in train seasons. See from_officials_context/factor_tests.md: crew effects are UNPROVEN for prop prices.',
             proven_for_model=False)
    return b

def find_str_url(target):
    slug = f'-{target.month}-{target.day}-{target.year % 100}/'
    h = fetch('https://scoutingtherefs.com/?s=todays-nhl-referees').decode('utf8', 'ignore')
    urls = sorted(set(re.findall(r'https://scoutingtherefs\.com/20\d\d/\d\d/\d+/todays-nhl-referees-and-linespersons[^"\s<>]*', h)))
    m = [u for u in urls if u.endswith(slug)]
    return m[0] if m else None

STR_LAB = ['Games', 'Goals/Gm', 'PP Opp/Gm', 'Penl/Gm', 'PIM/Gm', 'Minor penalties/gm', 'Home Win %', 'OT/SO Games', 'Penl Diff.*', '% PP Opp for Home']
def parse_str(h):
    heads = [(m.start(), m.group(1), m.group(2)) for m in re.finditer(r'([A-Z][A-Za-z\. ]+ at [A-Z][A-Za-z\. ]+)\s*(?:<[^>]+>\s*)*(\d+:\d\d [AP]M ET)', h)]
    def cells(seg):
        seg = re.sub(r'<script.*?</script>|<style.*?</style>', '', seg, flags=re.S)
        seg = re.sub(r'</t[dh]>', '\x00', seg); seg = re.sub(r'<[^>]+>', ' ', seg)
        out = []
        for c in seg.split('\x00'):
            out.append(htmllib.unescape(re.sub(r'\s+', ' ', c.replace('\xa0', ' '))).strip())
        return [c for c in out if c != '']
    res = {}
    for k, (pos, g, t) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(h)
        c = cells(h[pos:end])
        try: i = next(x for x, y in enumerate(c) if y.endswith('REFEREES'))
        except StopIteration: continue
        names = [x for x in c[i + 1:i + 8] if '#' in x][:2]
        try:
            li = next(x for x, y in enumerate(c) if y.endswith('LINESPERSONS'))
            lines = [re.sub(r'\s*#\d+', '', n) for n in [x for x in c[li + 1:li + 6] if '#' in x][:2]]
        except StopIteration: lines = []
        stats = {}
        for lab in STR_LAB:
            try: j = c.index(lab, i)
            except ValueError: continue
            stats[lab] = c[j + 1:j + 5]
        res[g] = {'linespersons': lines, 'away_home': g, 'time_et': t, 'referees': [re.sub(r'\s*#\d+', '', n) for n in names], 'stats_raw': stats}
    return res

def fetch_nhl_refs(target, rawdir):
    url = find_str_url(target)
    if not url: return {}, None, 'not_posted_yet (no scoutingtherefs post for this date)'
    b = fetch(url); save_raw(rawdir, 'scoutingtherefs.html', b)
    p = parse_str(b.decode('utf8', 'ignore'))
    save_raw(rawdir, 'nhl_refs_parsed.json', p)
    return p, url, ('ok' if p else 'post_found_but_parse_empty')

def _pv(x):
    m = re.match(r'([\-\d\.]+%?)\s*(?:\((\d+)\))?', x or '')
    if not m: return None
    return dict(value=float(m.group(1).rstrip('%')), rank=int(m.group(2)) if m.group(2) else None)

def nhl_official_block(d, url, nri, nl, fetched):
    import numpy as np
    refs = d['referees']; st = d['stats_raw']; prof = {}
    for i, r in enumerate(refs):
        e = {}
        for lab, key in [('PP Opp/Gm', 'pp_opp_per_gm'), ('Penl/Gm', 'penalties_per_gm'), ('PIM/Gm', 'pim_per_gm'), ('Games', 'games')]:
            v = st.get(lab)
            if v and len(v) >= 4: e[key] = {'2025-26': _pv(v[2 * i]), '2026-27': _pv(v[2 * i + 1])}
        if nri is not None and r in nri.index:
            x = one_row(nri, r); e['asof_index_from_api_history'] = dict(games=int(x.games), pp_opp_dev_per_game=round(x.pp_opp_dev_shrunk, 3), pim_dev_per_game=round(x.pim_dev_shrunk, 3), ppg_dev_per_game=round(x.ppg_dev_shrunk, 3))
        prof[r] = e
    crew = None
    if nri is not None and nl is not None and refs and all(r in nri.index for r in refs):
        sdp = nl['validity']['pp_opp']['train']['sd_index']; sdm = nl['validity']['pim']['train']['sd_index']
        pi = float(np.mean([one_row(nri, r).pp_opp_dev_shrunk for r in refs])); mi = float(np.mean([one_row(nri, r).pim_dev_shrunk for r in refs]))
        crew = dict(pp_opp_idx_per_game=round(pi, 3), pp_opp_z=round(pi / sdp, 2), pim_idx_per_game=round(mi, 3), pim_z=round(mi / sdm, 2),
                    note='as-of through games in ref_history (NHL API right-rail history 2023-24..2026-27 YTD as of 12/8/26, not refreshed daily); league avg ~5.9 PP opps/game both teams, ~18.3 PIM/game')
    return dict(referees=refs, linespersons=d['linespersons'], crew_index_asof=crew, source_url=url, fetched_at=fetched, ref_profiles=prof,
                stats_note='rank in parentheses = scoutingtherefs rank among NHL referees (1 = highest). 2025-26 = full season; 2026-27 = season to date as published.', proven_for_model=False)

def key_parts(key):
    """'LEAGUE:AWAY@HOME:YYYY-MM-DD' -> (league, away, home, date); None if unparsable."""
    try:
        lg, rest = key.split(':', 1); teams, d = rest.rsplit(':', 1); a, h = teams.split('@')
        return lg, a, h, d
    except ValueError:
        return None

def same_game(k1, g1, k2, g2):
    """True if two entries are the same game: by ESPN event id when both have one, else by league + unordered team pair + date."""
    if k1 == k2: return True
    p1, p2 = key_parts(k1), key_parts(k2)
    l1 = (g1.get('league') or (p1[0] if p1 else '')).upper(); l2 = (g2.get('league') or (p2[0] if p2 else '')).upper()
    if l1 and l2 and l1 != l2: return False  # ESPN event ids are per sport; never match across leagues
    i1, i2 = g1.get('espn_event_id'), g2.get('espn_event_id')
    if i1 not in (None, '') and i2 not in (None, ''): return str(i1) == str(i2)
    if not p1 or not p2: return False
    t1 = {g1.get('away') or p1[1], g1.get('home') or p1[2]}; t2 = {g2.get('away') or p2[1], g2.get('home') or p2[2]}
    return p1[0] == p2[0] and p1[3] == p2[3] and t1 == t2 and len(t1) == 2

# ---------------------------------------------------------------- build
def tvflag(names): return [n for n in names if n in NATIONAL_TV and 'Local' not in n]

def build(target, leagues, rawdir, existing):
    CITY, miles, NHLT, km = _geo()
    now = dt.datetime.now(PT)
    date = str(target); ds = target.strftime('%Y%m%d')
    games = {}; warns = []; cov = dict((existing or {}).get('coverage', {})); fetched = {}

    def add(key, g):
        if key in games: raise DuplicateKey(f'{key} already present (espn_event_id {games[key].get("espn_event_id")} vs {g.get("espn_event_id")})')
        # same ESPN event under a different LEAGUE:AWAY@HOME key (e.g. neutral-site home/away swap) = same game -> duplicate
        for ok, og in games.items():
            if same_game(key, g, ok, og):
                raise DuplicateKey(f'{key} and {ok} are the same game (espn_event_id {g.get("espn_event_id")} / {og.get("espn_event_id")}; home/away swap or repeated event)')
        games[key] = g

    def nba_travel(c1, c2):
        if c1 is None or c2 is None: return None
        m = miles(c1, c2); tz = lambda c: CITY[c][2] if c in CITY else None
        return dict(from_city=c1, to_city=c2, miles=round(m) if m is not None else None, tz_shift_hours=(tz(c2) - tz(c1)) if tz(c1) is not None and tz(c2) is not None else None)
    def nhl_travel(c1, c2):
        a, b = CITY2NHL.get(c1), CITY2NHL.get(c2)
        if not a or not b: return dict(from_city=c1, to_city=c2, km=None, tz_shift_hours=None, note='city not in repo geo table')
        return dict(from_city=c1, to_city=c2, km=round(km(a, b)), tz_shift_hours=NHLT[b][2] - NHLT[a][2])
    travel = {'nba': nba_travel, 'nhl': nhl_travel, 'ncaab': None}

    # per-game freeze (pre-game integrity): a game already in the existing file whose tip has passed is carried over untouched,
    # so standings/records/officials never get contaminated by results from that day. Not-yet-tipped games are rebuilt.
    frozen_keys = set()
    if existing:
        for k, g in existing.get('games', {}).items():
            if g.get('league', '').lower() not in leagues:  # league not requested this run: keep as-is (subset runs never drop data)
                add(k, g)
            elif g.get('league', '').lower() in leagues and g.get('tip_pt') and now >= dt.datetime.fromisoformat(g['tip_pt']):
                add(k, g); frozen_keys.add(k)
    cov['frozen_games_carried_over'] = len(frozen_keys)

    # --- scoreboards
    sb = {}
    for lg in leagues:
        q = f'dates={ds}' + ('&groups=50&limit=400' if lg == 'ncaab' else '')
        try: j = fetch_json(f'{ESPN}/{SPORT[lg]}/scoreboard?{q}')
        except Exception as e: raise CoreFail(f'{lg} scoreboard: {e}')
        save_raw(rawdir, f'scoreboard_{lg}.json', j)
        def ekey(e, lg=lg):
            cc = e['competitions'][0]['competitors']
            return f"{lg.upper()}:{[x for x in cc if x['homeAway']=='away'][0]['team']['abbreviation']}@{[x for x in cc if x['homeAway']=='home'][0]['team']['abbreviation']}:{date}"
        sb[lg] = [e for e in j.get('events', []) if ptdate(e['date']).date() == target and ekey(e) not in frozen_keys]
    fetched['espn'] = now.isoformat(timespec='seconds')

    # Same-game guard (home/away swaps, e.g. neutral-site NCAAB:DUQ@RMU vs NCAAB:RMU@DUQ): an existing entry is the
    # canonical record of its ESPN event. If the scoreboard now lists that event under a different key, drop the scoreboard
    # copy and carry the existing entry over under its ORIGINAL key (frozen or not), so no second entry is ever added.
    ex_games = (existing or {}).get('games', {})
    swapped_carried = []
    if ex_games:
        for lg in list(sb):
            keep = []
            for e in sb[lg]:
                nk = ekey(e, lg=lg); cc = e['competitions'][0]['competitors']
                ng = dict(league=lg.upper(), espn_event_id=e['id'], away=[x for x in cc if x['homeAway'] == 'away'][0]['team']['abbreviation'],
                          home=[x for x in cc if x['homeAway'] == 'home'][0]['team']['abbreviation'])
                match = next((xk for xk, xg in ex_games.items() if xk != nk and (xg.get('league') or '').upper() == lg.upper() and same_game(nk, ng, xk, xg)), None)
                if match is None: keep.append(e); continue
                if match not in games:
                    add(match, ex_games[match])
                    if ex_games[match].get('tip_pt') and now >= dt.datetime.fromisoformat(ex_games[match]['tip_pt']): frozen_keys.add(match)
                swapped_carried.append(f'{match} (scoreboard key {nk})')
            sb[lg] = keep
    if swapped_carried:
        log('same ESPN event under a different key; kept existing entry:', '; '.join(swapped_carried))

    # --- standings (nba/nhl)
    ST = {}
    for lg in ('nba', 'nhl'):
        if lg in sb and sb[lg]:
            try: ST[lg] = standings(lg, rawdir)
            except Exception as e: raise CoreFail(f'{lg} standings: {e}')

    # --- team schedules (only teams playing)
    sched = {}
    def need(lg):
        for e in sb.get(lg, []):
            for x in e['competitions'][0]['competitors']: yield x['team']['id']
    for lg in sb:
        ids = sorted(set(need(lg)))
        def one(tid, lg=lg):
            try: return tid, get_schedule(lg, tid, rawdir), None
            except Exception as ex: return tid, None, str(ex)
        with cf.ThreadPoolExecutor(max_workers=4) as pool:
            for tid, ev, err in pool.map(one, ids):
                if err:
                    if lg == 'ncaab': warns.append(f'ncaab schedule {tid}: {err[:120]}')
                    else: raise CoreFail(f'{lg} schedule team {tid}: {err}')
                sched[(lg, tid)] = ev
    fetched['espn_sched'] = dt.datetime.now(PT).isoformat(timespec='seconds')

    # --- officials (auxiliary: failures -> PARTIAL, not-posted -> status only)
    aux_fail = []
    nba_crews, nba_status, nba_fetched = {}, ('no_games_to_build' if 'nba' in sb else 'not_requested'), None
    if 'nba' in sb and sb['nba']:
        try: nba_crews, nba_status = fetch_nba_crews(target, rawdir); nba_fetched = dt.datetime.now(PT).isoformat(timespec='seconds')
        except Exception as e: nba_status = f'fetch_error: {e}'[:200]; aux_fail.append('NBA officials: ' + str(e)[:150])
    nhl_refs, nhl_url, nhl_status, nhl_fetched = {}, None, ('no_games_to_build' if 'nhl' in sb else 'not_requested'), None
    if 'nhl' in sb and sb['nhl']:
        try: nhl_refs, nhl_url, nhl_status = fetch_nhl_refs(target, rawdir); nhl_fetched = dt.datetime.now(PT).isoformat(timespec='seconds')
        except Exception as e: nhl_status = f'fetch_error: {e}'[:200]; aux_fail.append('NHL officials: ' + str(e)[:150])
    cov['nba_officials_status'] = nba_status; cov['nhl_officials_status'] = nhl_status
    # Header preservation on old-date re-runs: a league whose games were ALL carried over as already tipped (frozen) is not
    # re-fetched for officials, so its status would be rewritten to 'no_games_to_build' and the NHL referee post link to the
    # 'not posted' placeholder. Keep the existing header values for such leagues instead (nothing new was learned about them).
    ex_cov = (existing or {}).get('coverage', {}); ex_src = (existing or {}).get('sources', {})
    frozen_only = set()
    for lg in ('nba', 'nhl'):
        if lg in sb and not sb[lg] and any(k.startswith(lg.upper() + ':') for k in frozen_keys):
            frozen_only.add(lg)
            if f'{lg}_officials_status' in ex_cov: cov[f'{lg}_officials_status'] = ex_cov[f'{lg}_officials_status']
    if existing and frozen_keys and len(frozen_keys) == len(existing.get('games', {})) and 'frozen_games_carried_over' in ex_cov:
        cov['frozen_games_carried_over'] = ex_cov['frozen_games_carried_over']
    nhl_src = nhl_url or 'https://scoutingtherefs.com/?s=todays-nhl-referees (not posted at build time)'
    if 'nhl' in frozen_only and ex_src.get('nhl_officials'): nhl_src = ex_src['nhl_officials']

    oi = asof_sd = nri = nl = None
    try:
        import pandas as pd
        oi = pd.read_csv(os.path.join(REFH, 'nba_official_index.csv')); oi['_src_name'] = oi['official']; oi = oi.set_index('official'); oi.index = [norm_ref(x) for x in oi.index]
        oi, _n1 = collapse_ref_index(oi)
        asof = pd.read_csv(os.path.join(REFH, 'nba_games_refs_asof.csv'))
        asof_sd = dict(whistle=asof[asof.season <= 2024].crew_whistle.std(), fta_rate=asof[asof.season <= 2024].crew_fta_rate.std(), pace48=asof[asof.season <= 2024].crew_pace48.std())
        nri = pd.read_csv(os.path.join(REFH, 'nhl_referee_index.csv')); nri['_src_name'] = nri['referee']; nri = nri.set_index('referee')
        nri, _n2 = collapse_ref_index(nri)
        nl = json.load(open(os.path.join(REFH, 'nhl_ref_results.json')))
        for _n in _n1 + _n2: log('ref_history duplicate name collapsed:', _n)
    except Exception as e: aux_fail.append(f'ref_history load: {e}'[:200])

    def spot(lg, team_obj, other_abbr, home_flag, event_id):
        ev = sched.get((lg, team_obj['id']))
        if ev is None: return None
        r = team_spot(lg, ev, event_id, other_abbr, target, home_flag, travel[lg])
        if r is None: return None
        s, nxt = r; s['team'] = team_obj['abbreviation']
        if nxt:
            n = nxt[0]; s['next_game']['rivalry_weight_vs_next_opp'] = rivalry(lg, team_obj['abbreviation'], n['opp'])
            s['lookahead_flag'] = bool((s['next_game']['rivalry_weight_vs_next_opp'] or 0) >= 0.8 and (rivalry(lg, team_obj['abbreviation'], other_abbr) or 0) < 0.6)
        else: s['lookahead_flag'] = False
        return s

    for lg in sb:
        for e in sb[lg]:
            c = e['competitions'][0]
            away = [x for x in c['competitors'] if x['homeAway'] == 'away'][0]; home = [x for x in c['competitors'] if x['homeAway'] == 'home'][0]
            a, h = away['team']['abbreviation'], home['team']['abbreviation']
            key = f'{lg.upper()}:{a}@{h}:{date}'
            v = c.get('venue') or {}; names = [b for x in c.get('broadcasts', []) for b in (x.get('names') or [])]
            g = dict(league=lg.upper(), away=a, home=h, espn_event_id=e['id'], tip_pt=ptdate(e['date']).isoformat(timespec='minutes'), venue=v.get('fullName'),
                     venue_city=(v.get('address') or {}).get('city'), neutral_site=c.get('neutralSite'), indoor=v.get('indoor'),
                     national_tv=dict(networks=tvflag(names), all_broadcasts=names, source='ESPN scoreboard', fetched_at=fetched['espn']))
            sp = dict(away=spot(lg, away['team'], h, False, e['id']), home=spot(lg, home['team'], a, True, e['id']), source='ESPN team schedule API', fetched_at=fetched['espn_sched'])
            g['schedule'] = sp
            if lg == 'nba':
                gk = None
                hits = []
                for k in nba_crews:
                    if k.count(' @ ') != 1: continue
                    aw, hm = [team_key(z) for z in k.split(' @ ')]
                    if aw in team_names(away['team']) and hm in team_names(home['team']): hits.append(k)
                if len(hits) == 1: gk = hits[0]
                elif len(hits) > 1: warns.append(f'NBA crew match ambiguous for {key}: {hits}')
                g['officials'] = nba_official_block(nba_crews[gk], oi, asof_sd, nba_fetched) if gk else None
                g['officials_status'] = 'ok' if gk else (nba_status if not nba_crews else 'game_not_in_published_assignments')
                alt = CITY.get((v.get('address') or {}).get('city'), (None,) * 4)[3]
                g['altitude'] = dict(venue_elevation_ft=alt, source='repo models/nba_situ/geo.py city table (public knowledge)')
                g['weather'] = None; g['weather_note'] = 'indoor arena; not applicable'
                g['motivation'] = dict(competition=[n['headline'] for n in c.get('notes', [])], stage=([n['headline'] for n in c.get('notes', [])] or [None])[0],
                                       away=mot(ST['nba'], a, 'nba'), home=mot(ST['nba'], h, 'nba'), rivalry_weight=rivalry('nba', a, h), tanking=None, clinched=None,
                                       note='ESPN notes headline (e.g. NBA Cup stage) lists competition context; tanking/clinched not determinable in early season (null).', source='ESPN standings + scoreboard notes; rivalry weights from repo data/ref/rivalries_nba.json (subjective)')
            elif lg == 'nhl':
                full = f"{away['team']['displayName']} at {home['team']['displayName']}"
                d = nhl_refs.get(full)
                g['officials'] = nhl_official_block(d, nhl_url, nri, nl, nhl_fetched) if d else None
                g['officials_status'] = 'ok' if d else (nhl_status if not nhl_refs else 'game_not_in_published_post')
                alt = ALT_FT_NHL.get(h)
                g['altitude'] = dict(venue_elevation_ft=alt if alt else 'sea-level/low (<1000ft) per repo knowledge; not tabulated', source='static public-knowledge table in builder (CGY 3428, COL 5280, UTA 4226, EDM 2159)')
                g['weather'] = None; g['weather_note'] = 'indoor arena; not applicable'
                g['motivation'] = dict(away=mot(ST['nhl'], a, 'nhl'), home=mot(ST['nhl'], h, 'nhl'), rivalry_weight=rivalry('nhl', a, h), tanking=None, clinched=None,
                                       note='no standings-based tanking/clinch call made early in the season (null).', source='ESPN standings; repo data/ref/rivalries_nhl.json (subjective)')
            else:  # ncaab
                rec = lambda x: next((r['summary'] for r in x.get('records', []) if r.get('name') == 'overall'), None)
                def rk(x):
                    r = (x.get('curatedRank') or {}).get('current')
                    return r if r and r != 99 else None
                g['officials'] = None; g['officials_status'] = 'not_covered_ncaab'
                g['conference_game'] = c.get('conferenceCompetition'); g['altitude'] = None; g['weather'] = None; g['weather_note'] = 'not collected' if not v.get('indoor') else 'indoor arena; not applicable'
                g['motivation'] = dict(competition=[n.get('headline') for n in c.get('notes', [])], away=dict(record=rec(away), ap_rank=rk(away)), home=dict(record=rec(home), ap_rank=rk(home)), rivalry_weight=None,
                                       tanking=None, clinched=None, note='ESPN scoreboard records/rank (pre-game at fetch time); no repo rivalry table for NCAAB.', source='ESPN scoreboard')
            add(key, g)

    if any(sp is None for g in games.values() for sp in [g.get('schedule', {}).get('away'), g.get('schedule', {}).get('home')] if g.get('league') != 'NCAAB'):
        warns.append('some NBA/NHL team schedule spots are null (game not found in team schedule)')
    counts = {lg: sum(1 for g in games.values() if g['league'] == lg) for lg in ('NBA', 'NHL', 'NCAAB')}
    cov.update({f'{k.lower()}_games': v for k, v in counts.items()})
    cov['ncaab_note'] = 'ESPN scoreboard (groups=50, all D1-involved games) + team schedules for rest/B2B/density; travel/officials/weather not collected'
    cov['warnings'] = warns
    cov['nfl_ncaaf'] = 'not covered by this builder'
    out = dict(date=date, generated_at_pt=now.isoformat(timespec='seconds'), builder='research/matchup_features/build_context.py',
               schema='LEAGUE:AWAY@HOME:DATE (matches repo ticker-style keys; ESPN abbreviations, e.g. NBA SA/GS/NY/NO/UTAH, NHL SJ/NJ/TB/LA)', coverage=cov,
               sources=dict(nba_officials='https://official.nba.com/referee-assignments/', nhl_officials=nhl_src,
                            espn=f'{ESPN}/{{basketball/nba,hockey/nhl,basketball/mens-college-basketball}}/{{scoreboard,teams/<id>/schedule}}; {ESPN_V2}/{{basketball/nba,hockey/nhl}}/standings',
                            raw_snapshots=f'research/context/raw/{date}/ (gz, not committed)'),
               factor_status='ALL ref/schedule factors UNPROVEN for model use (see from_officials_context/factor_tests.md); recorded for monitoring only.',
               games=games)
    return out, aux_fail

# ---------------------------------------------------------------- idempotency
def strip_volatile(o):
    if isinstance(o, dict): return {k: strip_volatile(v) for k, v in o.items() if k not in VOLATILE}
    if isinstance(o, list): return [strip_volatile(x) for x in o]
    return o
def digest(o): return hashlib.sha256(json.dumps(strip_volatile(o), sort_keys=True, default=str).encode()).hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--date', help='YYYY-MM-DD (default: today, America/Los_Angeles)')
    ap.add_argument('--leagues', default='nba,nhl,ncaab')
    ap.add_argument('--out-dir', default=os.path.join(REPO, 'research', 'context'))
    ap.add_argument('--refresh-all', action='store_true', help='ignore the per-league freeze after first tip')
    ap.add_argument('--no-raw', action='store_true', help='do not save raw gz snapshots')
    a = ap.parse_args()
    try:
        target = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(PT).date()
    except ValueError:
        print(f'FAIL bad --date {a.date!r} (want YYYY-MM-DD)'); return 3
    leagues = [x.strip().lower() for x in a.leagues.split(',') if x.strip()]
    bad = [x for x in leagues if x not in SPORT]
    if bad: print(f'FAIL unknown league(s) {bad}; allowed {sorted(SPORT)}'); return 3
    path = os.path.join(a.out_dir, f'{target}.json')
    existing = None
    if os.path.exists(path):
        try: existing = json.load(open(path))
        except Exception as e: print(f'FAIL existing output unreadable {path}: {e}'); return 3
    rawdir = None if a.no_raw else os.path.join(REPO, 'research', 'context', 'raw', str(target))
    try:
        out, aux_fail = build(target, leagues, rawdir, None if a.refresh_all else existing)
    except DuplicateKey as e:
        print(f'DUPLICATE_KEY {e}'); return 2
    except CoreFail as e:
        print(f'FAIL core source: {e}'); return 3
    except Exception as e:
        import traceback; traceback.print_exc(file=sys.stderr)
        print(f'FAIL unexpected {type(e).__name__}: {e}'); return 3
    counts = ' '.join(f"{lg}={sum(1 for g in out['games'].values() if g['league'] == lg.upper())}" for lg in ('NBA', 'NHL', 'NCAAB'))
    # carry over fetched_at/generated_at only if unchanged is handled by digest; changed -> new file
    if existing is not None and digest(existing) == digest(out) and not aux_fail:
        print(f'NO_CHANGE {path} games: {counts}'); return 0
    os.makedirs(a.out_dir, exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w') as f: json.dump(out, f, indent=1, default=str)
    os.replace(tmp, path)
    if aux_fail:
        print(f'PARTIAL wrote {path} games: {counts}; auxiliary failures: ' + ' | '.join(aux_fail)); return 4
    print(f'OK wrote {path} games: {counts}'); return 0

if __name__ == '__main__':
    sys.exit(main())
