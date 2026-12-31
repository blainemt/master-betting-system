#!/usr/bin/env python3
"""Canonical Dabble 16-leg selector v2 (DP-20 overhaul, Dec 26 2026).

Built around research/dabble_tracking/ALL_TIME_AUTOPSY_2026-12-26.md and the four
overhaul directives relayed by Grok Bot:

1. No 0.8x-only / payout-first pool. Every offered side with multiplier 0.5x-1.0x
   is a candidate; ranking is by hit probability (market-anchored p_est), and the
   payout is checked AFTER probability selection.
2. Live sharp-book consensus from The Odds API (env ODDS_API_KEY, never printed or
   written). market_fair_p = sharp consensus when matched (anchor_source
   "sharp_odds_api"), else Dabble no-vig ("dabble_novig"). Hard cap: drop a leg when
   model_p - market_fair_p > 0.07. p_est <= max(model_p, market_fair_p) and
   p_est <= market_fair_p + 0.03 (guards raw model_p >= 70% overconfidence).
3. Chronic leak markets (NBA threes Less, NBA assists Less, NBA points any side,
   NHL points Less, NHL shots on goal Less) only with sharp_p >= 0.75.
4. Verified high-hit rare-event Less restored where the feed offers the side
   (NBA double-double / triple-double Less; model_p from the Nov 25 independence
   proxy over model pts/reb/ast pmfs). Balanced mix: 6-10 anchor legs
   (market_fair_p >= 0.80 or 0.5x-0.6x) + 6-10 medium legs (0.7x-0.85x), all-16
   estimated payout >= 25x (ideal 30x-80x), exactly 16 legs.

v2.2 (DP-22, Dec 30 2026, manager decision: THE PAYOUT FLOOR WINS):
only complete 16-leg slips whose CONSERVATIVE estimated all-hit payout
(slip_estimator 'estimate' = 7000 x product of leg multipliers, not the shield 'high'
bracket) is >= the payout floor (default 25x, --payout-floor) qualify; among them the
selector maximizes joint p_est. Solved as a constrained knapsack by Lagrangian
relaxation (score = log p_est + lambda*log mult, binary search on lambda), greedy
1-/2-leg repair, and 1-/2-leg swap local search holding the floor. NBA double-double
Less + triple-double Less combined are capped (default 3, --shield-cap). Every leg
must be on the model's side (model_p > 0.5). If no qualifying slip exists the output
is a held record with status NO_QUALIFYING_SLIP (exit 0), not a slip.

Standing hygiene kept: NBA + NHL only (no NFL props, CoS-028), unstarted games
only, 1 leg/player, max 1 leg per team per stat, <= 2 NBA Less per game,
<= 2 NBA threes More 0.5, side cap <= 10, app_not_offered.json respected,
Q/O/D/DTD/GTD/Out/scratched excluded, player must have played the team's last
game, NHL goals Less excluded (Nov 25 standing order), boosts > 1.0x excluded.

Output: <output-dir>/<slip_id>.json and .md, status held_for_review, delivered
false, placed false, exclude_from_grading true. Raw feeds stay in the work dir
(default under /tmp); never commit them.

Example:
  python3 research/dabble_tracking/build_dabble16_v2.py --dry-run --output-dir /tmp/dab_v2_test
"""
import argparse, functools, glob, hashlib, json, math, os, re, subprocess, sys, time, unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = '/workspace/master-betting'
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(HERE, 'board'))
import slip_estimator as se  # noqa: E402
from research.dabble_tracking.mainline_markets import RAW as MK  # noqa: E402

PT = ZoneInfo('America/Los_Angeles')
UTC = timezone.utc
VERSION = 'dabble16_v2.2'

# ---- v2 rule constants -------------------------------------------------------
DISAGREE_CAP = 0.07          # drop when model_p - market_fair_p > 7 pp
MARKET_HEADROOM = 0.03       # p_est <= market_fair_p + 3 pp
LEAK_SHARP_MIN = 0.75        # chronic leak markets need sharp consensus >= 75%
PROB_FLOOR = 0.70            # autopsy rule 1 hard floor on market_fair_p
PROB_TARGET = 0.80
PAYOUT_FLOOR = 25.0
RARE_STATS = ('double_double', 'triple_double')
# ---- v2.1 (GB-151 overhaul, Dec 26 2026) -------------------------------------
DISAGREE_EXEMPT_MARKET = 0.75  # autopsy rule 6: disagreement drop only applies when market_fair_p < 0.75
MODEL_BELOW_MARKET_CAP = 0.10  # drop when the model is > 10 pp BELOW the market anchor (market may be stale/wrong)
BOOK_DISAGREE_CAP = 0.08      # sharp consensus vs Dabble no-vig gap above this -> leg dropped
CORE_SPORTS = ('nba', 'nfl', 'nhl', 'ncaab', 'ncaaf', 'cfb', 'mlb')   # cfb == NCAAF; never soccer/tennis/UFC
DABBLE_SPORTS = ('nba', 'nhl')  # NFL props off (CoS-028); NCAAB/NCAAF/MLB not fetched by this selector
MAX_LEGS_PER_GAME = 4         # exposure cap per game (Nov 10-27 winning slips never had more than 3)
RARE_LESS_PER_GAME = 3        # rare-event Less (DD/TD) legs allowed per game (Nov 20/21/23 winners had 3)
SIDE_CAP_HIGHP = 16           # side cap lifted when every leg on the majority side has market_fair_p >= 0.75
PAYOUT_FLOOR_V21 = 20.0       # autopsy rule 3: ~20x; below this, swap deep shields only for >= floor replacements
FILL_MIN = 0.65               # below-floor fill legs must still be >= 65% (never 55% payout-chasing coinflips)
SHIELD_PAYOUT_TRIGGER = 0.65  # payout repair may only swap out legs at <= 0.65x
IDEAL_LO, IDEAL_HI = 30.0, 80.0
ANCHOR_MIN, ANCHOR_MAX = 6, 10
MEDIUM_MIN, MEDIUM_MAX = 6, 10
SIDE_CAP = 10
NBA_LESS_PER_GAME = 2
NBA_THREES_MORE_HALF_CAP = 2
MULT_LO, MULT_HI = 0.5, 1.0
N_LEGS = 16
N_BACKUPS = 6
# ---- v2.2 (DP-22, Dec 30 2026): the payout floor wins -------------------------------
SHIELD_CLUSTER_CAP = 3        # max NBA double-double Less + triple-double Less legs combined per slip
_ACTIVE_SHIELD_CAP = SHIELD_CLUSTER_CAP
TEAMMATE_POINTS_OPPOSITE_BAN = True  # no teammate points Less + points More pair (Dec 8 standing rule)

SPORT_KEY = {'nba': 'basketball_nba', 'nhl': 'icehockey_nhl'}
ODDS_MARKETS = {
    'nba': ['player_points', 'player_rebounds', 'player_assists', 'player_threes',
            'player_points_rebounds_assists', 'player_points_rebounds', 'player_points_assists',
            'player_rebounds_assists', 'player_double_double', 'player_triple_double',
            'player_points_alternate', 'player_rebounds_alternate', 'player_assists_alternate',
            'player_threes_alternate'],
    'nhl': ['player_shots_on_goal', 'player_points', 'player_assists', 'player_goals',
            'player_shots_on_goal_alternate', 'player_points_alternate', 'player_assists_alternate'],
}
# Odds API market key (without _alternate) -> canonical Dabble stat
ODDS_STAT = {
    'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists',
    'player_threes': 'threes', 'player_points_rebounds_assists': 'points_rebounds_assists',
    'player_points_rebounds': 'points_rebounds', 'player_points_assists': 'points_assists',
    'player_rebounds_assists': 'rebounds_assists', 'player_double_double': 'double_double',
    'player_triple_double': 'triple_double', 'player_shots_on_goal': 'shots_on_goal',
    'player_goals': 'goals',
}
SHARP_BOOKS = {'pinnacle', 'circasports', 'betonlineag'}
MAJOR_BOOKS = {'pinnacle', 'circasports', 'betonlineag', 'fanduel', 'draftkings', 'betmgm',
               'williamhill_us', 'espnbet', 'fanatics', 'betrivers'}
MODEL_MARKETS = {'nba': {'points': 'player_points', 'rebounds': 'player_rebounds', 'assists': 'player_assists',
                         'threes': 'player_threes', 'points_rebounds_assists': 'player_points_rebounds_assists'},
                 'nhl': {'shots_on_goal': 'player_shots_on_goal', 'points': 'player_points'}}
TEAM_ALIAS = {'la clippers': 'los angeles clippers', 'lac': 'los angeles clippers'}


def team_name(t):
    n = norm(t)
    return TEAM_ALIAS.get(n, n)


TEAM_FIX = {'SJ': 'SJS', 'LA': 'LAK', 'NJ': 'NJD', 'TB': 'TBL', 'UTAH': 'UTA', 'WAS': 'WSH', 'NYK': 'NY',
            'GSW': 'GS', 'NOP': 'NO', 'BRK': 'BKN', 'PHO': 'PHX', 'MON': 'MTL'}
STAT_LABEL = {'threes': '3-pointers', 'shots_on_goal': 'shots on goal', 'points_rebounds_assists': 'pts+reb+ast',
              'double_double': 'double-double', 'triple_double': 'triple-double',
              'points_rebounds': 'pts+reb', 'points_assists': 'pts+ast', 'rebounds_assists': 'reb+ast'}


def team(t):
    return TEAM_FIX.get(t, t)


@functools.lru_cache(maxsize=50000)
def norm(s):
    s = ''.join(c for c in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(c))
    s = re.sub(r"[.'’]", '', s.lower()).replace('-', ' ')
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s)
    return ' '.join(s.split())


def dt(s):
    return datetime.fromisoformat(str(s).replace('Z', '+00:00'))


def lgt(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sig(x):
    return 1 / (1 + math.exp(-x))


def now_pt():
    return datetime.now(PT)


# ---- fetching ----------------------------------------------------------------
def curl(url, path, timeout=60):
    """Default curl User-Agent (api.dabble.com returns 200 to it; no Mozilla spoof)."""
    r = subprocess.run(['curl', '--compressed', '-sS', '-m', str(timeout), '-w', '%{http_code}', '-o', path, url],
                       capture_output=True, text=True)
    return r.stdout.strip()


def curl_json(url, path, timeout=60):
    code = curl(url, path, timeout)
    if code != '200':
        raise RuntimeError(f'HTTP {code} for {url.split("?")[0]}')
    return json.load(open(path))


def fetch_dabble(work):
    comps = curl_json('https://api.dabble.com/competitions/active', os.path.join(work, 'comps.json'))
    status = {'competitions_active': 200}
    acc = defaultdict(list)
    for c in comps['data']['activeCompetitions']:
        lg = (c.get('code') or '').lower()
        if lg in ('nba', 'nhl') and c.get('name') in ('NBA', 'US NHL', 'NHL'):
            p = os.path.join(work, f'raw_{lg}_{c["id"]}.json')
            d = curl_json(f"https://api.dabble.com/frontend-api/competitions/{c['id']}/sport-fixtures", p)
            status[f'sport_fixtures_{lg}'] = 200
            acc[lg].extend(d.get('data', []))
    for lg in ('nba', 'nhl'):
        json.dump({'data': acc.get(lg, [])}, open(os.path.join(work, f'raw_{lg}.json'), 'w'))
    return status


def fetch_espn(work, date):
    ymd = date.replace('-', '')
    for lg, sp in (('nba', 'basketball'), ('nhl', 'hockey')):
        root = f'https://site.api.espn.com/apis/site/v2/sports/{sp}/{lg}'
        curl_json(f'{root}/scoreboard?dates={ymd}', os.path.join(work, f'sb_{lg}.json'))
        curl_json(f'{root}/injuries', os.path.join(work, f'inj_{lg}.json'))


def fetch_official_pdf(work, date):
    now = datetime.now(ZoneInfo('America/New_York'))
    t = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0)
    for _ in range(16):
        stamp = t.strftime('%Y-%m-%d_%I_%M%p')
        url = f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{stamp}.pdf'
        p = os.path.join(work, 'official_try.pdf')
        code = curl(url, p, 30)
        if code == '200' and os.path.exists(p) and open(p, 'rb').read(4) == b'%PDF':
            os.replace(p, os.path.join(work, 'official.pdf'))
            subprocess.run(['pdftotext', '-layout', os.path.join(work, 'official.pdf'), os.path.join(work, 'official.txt')], check=True)
            open(os.path.join(work, 'official_url.txt'), 'w').write(url + '\n')
            return url
        t -= timedelta(minutes=15)
    return None


def fetch_context(work, date, event_ids):
    """ESPN rosters + each team's last completed game box score (played / DNP)."""
    import concurrent.futures
    cache = os.path.join(work, 'cache')
    os.makedirs(cache, exist_ok=True)

    def get(u, name=None):
        fp = os.path.join(work, name) if name else os.path.join(cache, hashlib.md5(u.encode()).hexdigest() + '.json')
        if os.path.exists(fp):
            try:
                return json.load(open(fp))
            except Exception:
                pass
        for _ in range(2):
            r = subprocess.run(['curl', '-sS', '-m', '25', u], capture_output=True)
            try:
                d = json.loads(r.stdout)
                open(fp, 'wb').write(r.stdout)
                return d
            except Exception:
                pass
        raise RuntimeError('failed ' + u)

    def team_data(lg, e, c):
        sp = 'basketball' if lg == 'nba' else 'hockey'
        t = c['team']
        ab = t['abbreviation']
        root = f'https://site.api.espn.com/apis/site/v2/sports/{sp}/{lg}'
        ro = get(f"{root}/teams/{t['id']}/roster", f'roster_{lg}_{ab}.json')
        a = ro.get('athletes', [])
        if a and 'items' in a[0]:
            a = [i for g in a for i in g.get('items', [])]
        roster = []
        for i in a:
            st = i.get('status') or {}
            roster.append(dict(event_id=e['id'], team=ab, name=i.get('displayName'), id=i.get('id'),
                               status=st.get('name') or st.get('type') if isinstance(st, dict) else st,
                               inj=[dict(status=x.get('status')) for x in i.get('injuries', [])]))
        sc = get(f"{root}/teams/{t['id']}/schedule", f'schedule_{lg}_{ab}.json')
        prev = []
        for ev in sc.get('events', []):
            comp = ev['competitions'][0]
            if dt(ev['date']).astimezone(PT).date().isoformat() < date and comp.get('status', {}).get('type', {}).get('completed'):
                prev.append(ev)
        if not prev:
            return lg, ab, roster, None
        last = max(prev, key=lambda x: x['date'])
        box = get(f"{root}/summary?event={last['id']}", f"last_{lg}_{last['id']}.json")
        played = []
        for bt in box.get('boxscore', {}).get('players', []):
            if bt['team']['abbreviation'] != ab:
                continue
            for st in bt.get('statistics', []):
                names = st.get('names') or st.get('labels') or []
                for p in st.get('athletes', []):
                    v = dict(zip(names, p.get('stats') or []))
                    tm = v.get('MIN') if lg == 'nba' else v.get('TOI')
                    if not p.get('didNotPlay') and tm not in (None, '', '--', '0', '0:00', '00:00'):
                        played.append(dict(name=p['athlete']['displayName'], id=p['athlete']['id'], time=tm))
        return lg, ab, roster, dict(event_id=last['id'], date=last['date'], played=played)

    tasks = []
    for lg in ('nba', 'nhl'):
        for e in json.load(open(os.path.join(work, f'sb_{lg}.json')))['events']:
            if (lg, e['id']) not in event_ids:
                continue
            for c in e['competitions'][0]['competitors']:
                tasks.append((lg, e, c))
    ros = {'nba': [], 'nhl': []}
    last = {'nba': {}, 'nhl': {}}
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        futs = {ex.submit(team_data, *t): t for t in tasks}
        for f in concurrent.futures.as_completed(futs):
            t = futs[f]
            try:
                lg, ab, r, l = f.result()
                ros[lg] += r
                last[lg][ab] = l
            except Exception as exn:
                print('context ERR', t[0], t[2]['team']['abbreviation'], repr(exn), file=sys.stderr)
    json.dump(ros, open(os.path.join(work, 'rosters.json'), 'w'))
    json.dump(last, open(os.path.join(work, 'last_games.json'), 'w'))


# ---- Dabble feed parsing -----------------------------------------------------
PER = ('first-', 'second-', 'third-', 'fourth-', '1st', '2nd', '3rd', 'period', 'quarter', 'half', 'inning')


def parse_rows(work):
    rows = []
    for lg in ('nba', 'nhl'):
        fp = os.path.join(work, f'raw_{lg}.json')
        if not os.path.exists(fp):
            continue
        for e in json.load(open(fp)).get('data', []):
            st = e.get('advertisedStart')
            if not st:
                continue
            sdt = dt(st)
            prices = {p['selectionId']: p for p in e.get('prices', [])}
            sb = defaultdict(list)
            for s in e.get('selections', []):
                p = prices.get(s['id'])
                if p:
                    sb[p['marketId']].append((s, p))
            for m in e.get('markets', []):
                raw = m.get('resultingType') or ''
                if str(m.get('status', 'open')).lower() != 'open' or m.get('isDisplayed') is False or m.get('isDfsAllowed') is False:
                    continue
                period = any(p in (raw + ' ' + (m.get('name') or '')).lower() for p in PER)
                suffix = r'\s*\+\s*'.join(re.escape(x) for x in raw.split('_'))
                bl = {}
                for s, p in sb.get(m['id'], []):
                    if s.get('isScratched') or s.get('isDisplayed') is False:
                        continue
                    if str(s.get('status', 'open')).lower() not in ('open', 'active', 'available'):
                        continue
                    if str(p.get('status', 'open')).lower() not in ('open', 'active', 'available'):
                        continue
                    if not isinstance(p.get('price'), (int, float)) or p['price'] <= 1:
                        continue
                    sm = re.match(r'(.+)\s+([\d.]+)\s+(over|under)$', s.get('name') or '', re.I)
                    if not sm:
                        continue
                    player = re.sub(r'\s+' + suffix + r'$', '', sm[1], flags=re.I).strip()
                    if '&' in player or re.search(r'\btotal\b', player, re.I):
                        continue
                    r = bl.setdefault((player, float(sm[2])), dict(
                        league=lg, game=e['name'], fixture_id=e['id'], fixture_status=e.get('status'),
                        fixture_actual_start=e.get('actualStart'), fixture_displayed=e.get('isDisplayed'),
                        start_utc=st, player=player, line=float(sm[2]), raw_type=raw, market_id=m['id'], period=period))
                    side = sm[3].lower()
                    r[side + '_price'] = p.get('price')
                    r[side + '_sel'] = s['id']
                    r[side + '_pid'] = p.get('id')
                    r[side + '_upd'] = p.get('updated')
                rows += list(bl.values())
    return rows


# ---- Odds API sharp consensus ------------------------------------------------
def fetch_odds_api(work, games, cache_minutes=20, offline=False):
    """games: list of (league, away_name, home_name, start_dt). Returns {event_id: payload} + stats.
    Cached per event under <work>/odds_cache; the key is never written or logged."""
    cache = os.path.join(work, 'odds_cache')
    os.makedirs(cache, exist_ok=True)
    stats = dict(events_listed=0, events_requested=0, events_cached=0, credits_used=0, errors=[], key_present=bool(os.environ.get('ODDS_API_KEY')))
    key = os.environ.get('ODDS_API_KEY')
    out = {}
    listings = {}
    for lg in sorted({g[0] for g in games}):
        lp = os.path.join(cache, f'events_{lg}.json')
        fresh = os.path.exists(lp) and time.time() - os.path.getmtime(lp) < cache_minutes * 60
        if not fresh and not offline:
            if not key:
                stats['errors'].append('ODDS_API_KEY not set')
                continue
            code = curl(f'https://api.the-odds-api.com/v4/sports/{SPORT_KEY[lg]}/events?apiKey={key}', lp, 30)
            if code != '200':
                stats['errors'].append(f'events {lg} HTTP {code}')
                continue
        if os.path.exists(lp):
            listings[lg] = json.load(open(lp))
    for lg, away, home, start in games:
        ev = None
        for e in listings.get(lg, []):
            if team_name(e.get('away_team')) == team_name(away) and team_name(e.get('home_team')) == team_name(home) and abs((dt(e['commence_time']) - start).total_seconds()) < 3 * 3600:
                ev = e
                break
        if not ev:
            stats['errors'].append(f'no Odds API event for {lg} {away} @ {home}')
            continue
        stats['events_listed'] += 1
        ep = os.path.join(cache, f"props_{lg}_{ev['id']}.json")
        fresh = os.path.exists(ep) and time.time() - os.path.getmtime(ep) < cache_minutes * 60
        if not fresh and not offline:
            mk = ','.join(ODDS_MARKETS[lg])
            url = (f"https://api.the-odds-api.com/v4/sports/{SPORT_KEY[lg]}/events/{ev['id']}/odds?regions=us,eu,us2"
                   f"&markets={mk}&oddsFormat=decimal&apiKey={key}")
            hdr = os.path.join(cache, f"props_{lg}_{ev['id']}.hdr")
            r = subprocess.run(['curl', '-sS', '-m', '45', '-D', hdr, '-o', ep + '.tmp', '-w', '%{http_code}', url], capture_output=True, text=True)
            code = r.stdout.strip()
            if code == '200':
                os.replace(ep + '.tmp', ep)
                stats['events_requested'] += 1
                try:
                    for ln in open(hdr):
                        if ln.lower().startswith('x-requests-last:'):
                            stats['credits_used'] += int(float(ln.split(':', 1)[1]))
                except Exception:
                    pass
            else:
                stats['errors'].append(f'props {lg} {away} @ {home} HTTP {code}')
                if os.path.exists(ep + '.tmp'):
                    os.remove(ep + '.tmp')
        elif fresh:
            stats['events_cached'] += 1
        if os.path.exists(ep):
            try:
                out[(lg, ev['id'])] = json.load(open(ep))
            except Exception:
                stats['errors'].append(f'bad cache {ep}')
    return out, stats


def build_sharp_index(payloads):
    """Index: (league, norm player, stat, line) -> dict(over={book: dec}, under={book: dec})."""
    idx = defaultdict(lambda: {'over': {}, 'under': {}, 'yes': {}, 'no': {}})
    for (lg, _eid), d in payloads.items():
        for b in d.get('bookmakers', []):
            for m in b.get('markets', []):
                base = m['key'][:-len('_alternate')] if m['key'].endswith('_alternate') else m['key']
                stat = ODDS_STAT.get(base)
                if not stat:
                    continue
                for o in m.get('outcomes', []):
                    nm = (o.get('name') or '').lower()
                    player = o.get('description') or ''
                    price = o.get('price')
                    if not isinstance(price, (int, float)) or price <= 1:
                        continue
                    if stat in ('double_double', 'triple_double'):
                        line = 0.5
                        side = {'yes': 'over', 'no': 'under', 'over': 'over', 'under': 'under'}.get(nm)
                    else:
                        line = o.get('point')
                        side = {'over': 'over', 'under': 'under'}.get(nm)
                    if side is None or line is None:
                        continue
                    idx[(lg, norm(player), stat, float(line))][side][b['key']] = float(price)
    return idx


def sharp_consensus(idx, lg, player, stat, line, selection):
    rec = idx.get((lg, norm(player), stat, float(line)))
    if not rec:
        return None
    opp = 'under' if selection == 'over' else 'over'
    per_book = {}
    for bk, dec in rec[selection].items():
        o = rec[opp].get(bk)
        if o:
            per_book[bk] = (1 / dec) / (1 / dec + 1 / o)
    if not per_book:
        return None
    sharp = {k: v for k, v in per_book.items() if k in SHARP_BOOKS}
    major = {k: v for k, v in per_book.items() if k in MAJOR_BOOKS}
    use = sharp if sharp else (major if major else per_book)
    vals = sorted(use.values())
    n = len(vals)
    med = vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2
    return dict(sharp_p=med, n_books=len(per_book), books=sorted(per_book), consensus_books=sorted(use),
                consensus_tier='sharp' if sharp else ('major' if major else 'all'),
                pinnacle_p=per_book.get('pinnacle'))


# ---- injury / availability ---------------------------------------------------
BAD_STATUS_WORDS = ('out', 'doubtful', 'questionable', 'day-to-day', 'day to day', 'dtd', 'gtd', 'game time decision',
                    'injured reserve', 'suspension', 'suspended', 'inactive')


def official_report(work, date):
    fp = os.path.join(work, 'official.txt')
    if not os.path.exists(fp):
        return {}, None
    mm, dd, yy = date[5:7], date[8:10], date[0:4]
    want = f'{mm}/{dd}/{yy}'
    out = {}
    day = None
    for ln in open(fp).read().splitlines():
        m = re.search(r'\b(\d{2}/\d{2}/\d{4})\b', ln)
        if m:
            day = m.group(1)
        if day != want:
            continue
        sm = re.search(r'\s(Out|Doubtful|Questionable|Probable|Available)(?:\s|$)', ln)
        if not sm:
            continue
        field = re.split(r'\s{2,}', ln[:sm.start()].strip())[-1]
        if ',' not in field:
            continue
        last, first = [x.strip() for x in field.split(',', 1)]
        out[norm(first + ' ' + last)] = sm.group(1)
    url = None
    up = os.path.join(work, 'official_url.txt')
    if os.path.exists(up):
        url = open(up).read().strip()
    return out, url


def load_not_offered():
    return json.load(open(os.path.join(HERE, 'app_not_offered.json')))['entries']


def not_offered(x, entries, date):
    side = x['side']
    for e in entries:
        st = e.get('status')
        if st in ('dtd_exclude', 'exclude_team'):
            if e.get('date') == date and (e.get('player') == x['player'] or (st == 'exclude_team' and e.get('team') == x['team'])):
                return st
            continue
        if st == 'unverified_and_likely_missing':
            # NHL points Less 0.5: only allowed when this exact player is confirmed offered.
            if (e.get('league'), e.get('market'), e.get('side')) == (x['league'], x.get('dabble_raw_type'), side) and float(e.get('line') or -1) == float(x['line']):
                confirmed = any(c.get('status') == 'confirmed_offered' and c.get('player') and norm(c['player']) == norm(x['player']) for c in entries)
                if not confirmed:
                    return st
            continue
        if st not in ('confirmed_not_offered', 'default_exclude_type', 'confirmed_label_mismatch') and e.get('offered') is not False:
            continue
        if e.get('league') not in (None, x['league']):
            continue
        if e.get('market') not in (None, x.get('dabble_raw_type'), x['stat']):
            continue
        if e.get('side') not in (None, '', side):
            continue
        if e.get('line') not in (None, '') and float(e['line']) != float(x['line']):
            continue
        if e.get('player') is None or norm(e['player']) == norm(x['player']):
            return st
    return None


# ---- candidate gates (pure; unit-tested) -------------------------------------
def leak_market(x):
    lg, stat, side = x['league'], x['stat'], x['side']
    if lg == 'nba' and stat == 'threes' and side == 'less':
        return 'nba_threes_less'
    if lg == 'nba' and stat == 'assists' and side == 'less':
        return 'nba_assists_less'
    if lg == 'nba' and stat == 'points':
        return 'nba_points'
    if lg == 'nhl' and stat == 'points' and side == 'less':
        return 'nhl_points_less'
    if lg == 'nhl' and stat == 'shots_on_goal' and side == 'less':
        return 'nhl_sog_less'
    return None


def apply_probability_gates(x):
    """Return None if the leg passes the v2 probability gates, else a skip reason.
    Expects model_p, market_fair_p, sharp_p (or None), est_multiplier."""
    m = x.get('est_multiplier')
    if m is None or m < MULT_LO - 1e-9 or m > MULT_HI + 1e-9:
        return 'multiplier_outside_0.5_1.0'
    if x.get('model_p') is None:
        return 'no_model_p'
    if x['model_p'] <= 0.5 + 1e-12:
        return 'model_side_not_above_50'   # v2.2: every leg must be on the model's side
    if x.get('league') not in CORE_SPORTS:
        return 'non_core_sport'
    gap = x['model_p'] - x['market_fair_p']
    if gap > DISAGREE_CAP + 1e-12 and x['market_fair_p'] < DISAGREE_EXEMPT_MARKET - 1e-12:
        return 'disagree_gt_7pp'
    if -gap > MODEL_BELOW_MARKET_CAP + 1e-12:
        return 'model_below_market_gt_10pp'
    if x.get('book_disagreement') is not None and x['book_disagreement'] > BOOK_DISAGREE_CAP + 1e-12:
        return 'sharp_vs_dabble_disagree_gt_8pp'
    leak = leak_market(x)
    if leak:
        if x.get('sharp_p') is None or x['sharp_p'] < LEAK_SHARP_MIN - 1e-12:
            return 'leak_market_without_sharp_75:' + leak
    if abs(m - 1.0) < 1e-9 and x['market_fair_p'] < 0.65:
        return 'standard_1x_market_below_65'
    if x['league'] == 'nhl' and x['stat'] == 'goals' and x['side'] == 'less':
        return 'nhl_goals_less_standing_exclusion'
    return None


def compute_p_est(model_p, market_fair_p, cal_blend):
    """v2.1 ranking probability = market anchor (sharp consensus devig, else Dabble no-vig).

    v2.0 used min(cal_blend_v1, max(model_p, market_fair_p), market_fair_p + 0.03). Because
    cal_blend_v1 is a ceiling there, it pulled legs BELOW both model and market (e.g. Ausar
    Thompson DD Less: market 0.817, model 0.771, cal 0.667 -> p_est 0.667), so the
    probability-first ranking preferred ~60% legs. The autopsy found market no-vig the best
    calibrated high-probability signal (market >= 0.80 hit 90.2%). cal_blend stays unused
    for ranking (live=false) and is still recorded per leg for provenance."""
    return market_fair_p


def is_anchor(x):
    # v2.1: anchor means high hit probability only (v2.0 also counted any 0.5x-0.6x leg,
    # including ~60% NHL points More 0.5 shields).
    return x['market_fair_p'] >= PROB_TARGET - 1e-12


def is_medium(x):
    return (not is_anchor(x)) and 0.7 - 1e-9 <= x['est_multiplier'] <= 0.85 + 1e-9


def payout_all16(legs):
    return se.estimate_slip([x['est_multiplier'] for x in legs])


# ---- slip constraints (pure; unit-tested) ------------------------------------
def constraint_violations(legs, require_n=N_LEGS):
    v = []
    if require_n is not None and len(legs) != require_n:
        v.append(f'leg_count_{len(legs)}')
    pc = Counter(norm(x['player']) for x in legs)
    if any(c > 1 for c in pc.values()):
        v.append('duplicate_player')
    tc = Counter((x['league'], team(x['team']), x['stat']) for x in legs)
    if any(c > 1 for c in tc.values()):
        v.append('same_team_same_stat')
    if any(x['league'] not in DABBLE_SPORTS for x in legs):
        v.append('non_nba_nhl_leg')
    if any(x['league'] not in CORE_SPORTS for x in legs):
        v.append('non_core_sport_leg')
    # NBA Less per game: rare-event Less (double-double / triple-double) counted separately,
    # capped at RARE_LESS_PER_GAME (the Nov 18-23 DD slips stacked up to 3 DD Less per game).
    gl = Counter(x.get('espn_event') or x['short'] for x in legs
                 if x['league'] == 'nba' and x['side'] == 'less' and x['stat'] not in RARE_STATS)
    if any(c > NBA_LESS_PER_GAME for c in gl.values()):
        v.append('nba_less_per_game_gt_2')
    rl = Counter(x.get('espn_event') or x['short'] for x in legs
                 if x['league'] == 'nba' and x['side'] == 'less' and x['stat'] in RARE_STATS)
    if any(c > RARE_LESS_PER_GAME for c in rl.values()):
        v.append('nba_rare_less_per_game_gt_3')
    gc = Counter(x.get('espn_event') or x['short'] for x in legs)
    if any(c > MAX_LEGS_PER_GAME for c in gc.values()):
        v.append('legs_per_game_gt_4')
    if sum(1 for x in legs if x['league'] == 'nba' and x['stat'] == 'threes' and x['side'] == 'more' and abs(float(x['line']) - 0.5) < 1e-9) > NBA_THREES_MORE_HALF_CAP:
        v.append('nba_threes_more_half_gt_2')
    # v2.2: correlated shield cluster cap (NBA DD Less + TD Less combined)
    if shield_count(legs) > _ACTIVE_SHIELD_CAP:
        v.append(f'shield_cluster_dd_td_less_gt_{_ACTIVE_SHIELD_CAP}')
    if TEAMMATE_POINTS_OPPOSITE_BAN:
        tp = defaultdict(set)
        for x in legs:
            if x['stat'] == 'points':
                tp[(x['league'], team(x['team']))].add(x['side'])
        if any(len(s) > 1 for s in tp.values()):
            v.append('teammate_points_less_more_pair')
    sc = Counter(x['side'] for x in legs)
    for side, c in sc.items():
        if c > SIDE_CAP:
            # v2.1: the only 15/16 and 16/16 slips (Nov 10-27) were 14-16 Less legs of
            # high-probability rare-event types, so the side cap is lifted when every leg
            # on that side is a >= 75% market leg.
            if c > SIDE_CAP_HIGHP or any(x['market_fair_p'] < DISAGREE_EXEMPT_MARKET - 1e-12 for x in legs if x['side'] == side):
                v.append('side_cap_gt_10')
    return v


def mix_counts(legs):
    a = sum(1 for x in legs if is_anchor(x))
    m = sum(1 for x in legs if is_medium(x))
    return a, m


# ---- optimizer ---------------------------------------------------------------
def _lp(legs):
    return sum(math.log(max(x['p_est'], 1e-6)) for x in legs)


def _pay(legs):
    return se.base_payout(16) * math.prod(x['est_multiplier'] for x in legs)


def _greedy(pool, key):
    sel = []
    for x in sorted(pool, key=key):
        if len(sel) >= N_LEGS:
            break
        if not constraint_violations(sel + [x], require_n=None):
            sel.append(x)
    return sel


def _swap_neighbours(cur, pool):
    cur_ids = {id(x) for x in cur}
    players = [norm(x['player']) for x in cur]
    for i in range(len(cur)):
        others = set(players[:i] + players[i + 1:])
        for y in pool:
            if id(y) in cur_ids or norm(y['player']) in others:
                continue
            t = cur[:i] + [y] + cur[i + 1:]
            if constraint_violations(t):
                continue
            yield t


def _refine(cur, pool, accept, max_rounds=30):
    """Best-improvement 1-leg swaps maximizing sum log p_est subject to accept()."""
    for _ in range(max_rounds):
        best = None
        base = _lp(cur)
        for t in _swap_neighbours(cur, pool):
            s = _lp(t)
            if s > base + 1e-12 and accept(t) and (best is None or s > best[0]):
                best = (s, t)
        if best is None:
            return cur
        cur = best[1]
    return cur


def _climb_payout_v21(cur, pool, max_steps=60, target=None):
    """v2.1 payout repair (autopsy rule 3): only swap OUT a deep shield (<= 0.65x) and only
    swap IN a leg that still clears the 0.70 probability floor. v2.0 climbed to 25x by
    swapping 0.5x-0.6x legs for 0.8x-0.9x legs regardless of probability, which is how the
    Dec 26 dry run fell from its probability-first slip to avg market 0.635."""
    target = PAYOUT_FLOOR_V21 if target is None else target
    for _ in range(max_steps):
        pay = _pay(cur)
        if pay >= target - 1e-9:
            break
        best = None
        cur_ids = {id(x) for x in cur}
        for i in range(len(cur)):
            if cur[i]['est_multiplier'] > SHIELD_PAYOUT_TRIGGER + 1e-9:
                continue
            others = {norm(x['player']) for j, x in enumerate(cur) if j != i}
            for y in pool:
                if id(y) in cur_ids or norm(y['player']) in others:
                    continue
                if y['est_multiplier'] <= cur[i]['est_multiplier'] + 1e-9:
                    continue
                # replacement must clear the 0.70 floor, or at least be no less likely than the leg it replaces
                if y['market_fair_p'] < PROB_FLOOR - 1e-12 and y['market_fair_p'] < cur[i]['market_fair_p'] - 1e-12:
                    continue
                t = cur[:i] + [y] + cur[i + 1:]
                if constraint_violations(t):
                    continue
                tp = _pay(t)
                if tp <= pay + 1e-12:
                    continue
                loss = max(_lp(cur) - _lp(t), 0.0)
                gain = math.log(min(tp, target) / pay)
                score = (loss / max(gain, 1e-9), loss)
                if best is None or score < best[0]:
                    best = (score, t)
        if best is None:
            break
        cur = best[1]
    return cur


def _climb_payout(cur, pool, max_steps=60):
    """Raise payout toward the floor with the smallest probability loss per unit of log-payout gain."""
    for _ in range(max_steps):
        pay = _pay(cur)
        if pay >= PAYOUT_FLOOR - 1e-9:
            break
        best = None
        for t in _swap_neighbours(cur, pool):
            tp = _pay(t)
            if tp <= pay + 1e-12:
                continue
            loss = max(_lp(cur) - _lp(t), 0.0)
            gain = math.log(min(tp, PAYOUT_FLOOR) / pay)
            score = (loss / max(gain, 1e-9), loss)
            if best is None or score < best[0]:
                best = (score, t)
        if best is None:
            break
        cur = best[1]
    return cur


# ---- v2.2 payout-floor selector (DP-22, Dec 30 2026 manager decision: THE PAYOUT FLOOR WINS) ----
# Constrained multiple-choice knapsack: choose exactly 16 legs maximizing sum(log p_est)
# subject to sum(log est_multiplier) >= log(floor / base_16) and the slip caps.
# Method: Lagrangian relaxation score = log p + lambda * log mult, lambda found by binary
# search; each relaxed problem is solved by multi-start greedy + 1-swap local search on the
# Lagrangian score; infeasible results are repaired with greedy 1- and 2-leg swaps; every
# feasible slip is improved with 1- and 2-leg swap local search that keeps payout >= floor.
EPS = 1e-9


def is_shield_cluster(x):
    """NBA double-double / triple-double Less: correlated rare-event 'shield' legs."""
    return x.get('league') == 'nba' and x.get('side') == 'less' and x.get('stat') in RARE_STATS


def shield_count(legs):
    return sum(1 for x in legs if is_shield_cluster(x))


def floor_payout(legs):
    """Conservative estimated all-hit payout: slip_estimator 'estimate' = 7000 x product of the
    per-leg Dabble multipliers. NOT the optimistic 'high' bracket (shields floored at 0.7x)."""
    return float(payout_all16(legs)['estimate'])


def _lm(legs):
    return sum(math.log(max(float(x['est_multiplier']), 1e-9)) for x in legs)


def _need_lm(floor):
    return math.log(floor / se.base_payout(N_LEGS))


def _meets_floor(legs, floor):
    return floor_payout(legs) >= floor - 1e-6


def model_side_pool(pool):
    """Every leg on the model's side: model_p for the chosen side must be > 0.5."""
    keep, dropped = [], 0
    for x in pool:
        mp = x.get('model_p')
        if mp is None or mp <= 0.5 + 1e-12:
            dropped += 1
            continue
        keep.append(x)
    return keep, dropped


def _key(legs):
    return tuple(sorted(id(x) for x in legs))


OPTIMIZE_TIME_BUDGET = 45.0   # wall-clock seconds for the whole selector (hard target: < 60s)
TWO_SWAP_TOP_K = 10           # per removed slot: top candidates by Lagrangian score
TWO_SWAP_EXTRA_K = 3          # plus a few top-probability and top-multiplier candidates for diversity
_SEARCH = dict(deadline=None, timed_out=False, lam=0.5, incumbent=None)

def _time_up():
    d = _SEARCH['deadline']
    if d is not None and time.monotonic() >= d:
        _SEARCH['timed_out'] = True
        return True
    return False

def _remember(legs, floor):
    """Keep the best feasible slip seen, so a time-budget stop never loses a qualifying slip."""
    if legs is None or floor is None or len(legs) != N_LEGS:
        return
    inc = _SEARCH['incumbent']
    if inc is not None and _lp(legs) <= _lp(inc) + 1e-12:
        return
    if _meets_floor(legs, floor) and fast_valid(legs):
        _SEARCH['incumbent'] = list(legs)

def _greedy_fill(pool, key, seed=None):
    sel = list(seed or [])
    ids = {id(x) for x in sel}
    for x in sorted(pool, key=key):
        if len(sel) >= N_LEGS:
            break
        if id(x) in ids:
            continue
        if fast_valid(sel + [x], require_n=None):
            sel.append(x)
            ids.add(id(x))
    return sel


def _lagrangian_starts(pool, lam):
    _prep(pool)
    lp = lambda x: x['_lp']
    lm = lambda x: x['_lmv']
    keys = [
        lambda x: (-(lp(x) + lam * lm(x)), -x['p_est']),
        lambda x: (-(lp(x) + lam * lm(x)), -lm(x)),
        lambda x: (-x['p_est'], -lm(x)),
        lambda x: (-lm(x), -x['p_est']),
        lambda x: (-(lp(x) / max(-lm(x), 0.02) if lm(x) < 0 else lp(x) + 10), -x['p_est']),
    ]
    starts = []
    for k in keys:
        st = _greedy_fill(pool, k)
        if len(st) == N_LEGS:
            starts.append(st)
    # seeded starts: force in the best few payout legs, then fill by Lagrangian score
    by_mult = sorted(pool, key=lambda x: (-lm(x), -x['p_est']))
    for nseed in (4, 8, 12):
        seed = _greedy_fill(by_mult[:max(nseed * 3, nseed)], lambda x: (-lm(x), -x['p_est']))[:nseed]
        st = _greedy_fill(pool, keys[0], seed=seed)
        if len(st) == N_LEGS:
            starts.append(st)
    unique, seen = [], set()
    for st in starts:
        k = _key(st)
        if k not in seen:
            seen.add(k)
            unique.append(st)
    return unique


def _one_swaps(cur, pool, prune=None):
    _prep(cur)
    _prep(pool)
    cur_ids = {id(x) for x in cur}
    players = [x['_pk'] for x in cur]
    outside = [y for y in pool if id(y) not in cur_ids]
    for i in range(len(cur)):
        if _time_up():
            return
        others = set(players[:i] + players[i + 1:])
        xi = cur[i]
        for y in outside:
            if y['_pk'] in others:
                continue
            if prune is not None and not prune(xi, y):
                continue
            t = cur[:i] + [y] + cur[i + 1:]
            if not fast_valid(t):
                continue
            yield t


def _best_two_swap(cur, pool, mode, floor=None, base=None):
    """Best bounded 2-leg swap (replace two slip legs with two pool legs).
    For each removed slot, consider only the top-K candidates by Lagrangian score,
    plus a few top-probability and top-multiplier candidates.
    mode 'lp': maximize sum log p_est, requiring conservative payout >= floor.
    mode 'lm': maximize sum log multiplier (best achievable payout).
    mode 'repair': prefer swaps that reach the floor directly; otherwise take the smallest
                   probability loss per unit of log-payout gain.
    Returns (score, slip) or None."""
    if _time_up():
        return None
    _prep(cur)
    _prep(pool)
    cur_ids = {id(x) for x in cur}
    outside = [y for y in pool if id(y) not in cur_ids]
    n = len(cur)
    tot_lp = sum(x['_lp'] for x in cur)
    tot_lm = sum(x['_lmv'] for x in cur)
    need = _need_lm(floor) if floor is not None else None
    lam = _SEARCH['lam']
    if mode == 'lm':
        lam = 100.0
    by_lag = sorted(outside, key=lambda y: (-(y['_lp'] + lam * y['_lmv']), -y['_lp']))
    by_prob = sorted(outside, key=lambda y: (-y['_lp'], -y['_lmv']))
    by_mult = sorted(outside, key=lambda y: (-y['_lmv'], -y['_lp']))
    best = None
    direct = None   # repair: swap that reaches the floor immediately
    max_mult = [y['_lmv'] for y in by_mult[:2]]

    def slot_candidates(rest, removed):
        rest_players = {x['_pk'] for x in rest}
        chosen, seen = [], set()

        def take(order, k):
            got = 0
            for y in order:
                if got >= k:
                    break
                if y['_pk'] in rest_players:
                    continue
                single = rest + [y]
                if not fast_valid(single, require_n=None):
                    continue
                if id(y) not in seen:
                    seen.add(id(y))
                    chosen.append(y)
                got += 1
        take(by_lag, TWO_SWAP_TOP_K)
        take(by_prob, TWO_SWAP_EXTRA_K)
        take(by_mult, TWO_SWAP_EXTRA_K)
        return chosen

    for i in range(n):
        xi = cur[i]
        for j in range(i + 1, n):
            if _time_up():
                return direct if mode == 'repair' and direct is not None else best
            xj = cur[j]
            out_lp = xi['_lp'] + xj['_lp']
            out_lm = xi['_lmv'] + xj['_lmv']
            rest_lm = tot_lm - out_lm
            if len(max_mult) < 2:
                continue
            if mode == 'lp':
                if floor is not None and rest_lm + sum(max_mult) < need - 1e-9:
                    continue   # cannot lift this pair's payout to the floor
                if len(by_prob) >= 2 and tot_lp - out_lp + by_prob[0]['_lp'] + by_prob[1]['_lp'] <= base + 1e-12:
                    continue
            rest = cur[:i] + cur[i + 1:j] + cur[j + 1:]
            # The other removed slot is empty, so both incoming legs must fit the same 14-leg rest.
            avail = slot_candidates(rest, (xi, xj))
            m = len(avail)
            for a in range(m):
                ya = avail[a]
                for b_ in range(a + 1, m):
                    yb = avail[b_]
                    if yb['_pk'] == ya['_pk']:
                        continue
                    in_lp = ya['_lp'] + yb['_lp']
                    in_lm = ya['_lmv'] + yb['_lmv']
                    is_direct = False
                    if mode == 'lp':
                        if floor is not None and rest_lm + in_lm < need - 1e-9:
                            continue
                        sc = tot_lp - out_lp + in_lp
                        if sc <= base + 1e-12 or (best is not None and sc <= best[0] + 1e-12):
                            continue
                    elif mode == 'lm':
                        sc = rest_lm + in_lm
                        if sc <= base + 1e-12 or (best is not None and sc <= best[0] + 1e-12):
                            continue
                    else:  # repair
                        tlm = rest_lm + in_lm
                        if tlm <= tot_lm + 1e-12:
                            continue
                        loss = max(out_lp - in_lp, 0.0)
                        gain = min(tlm, need) - tot_lm
                        if tlm >= need - 1e-9:
                            is_direct = True
                            sc = (loss, -tlm)
                            if direct is not None and sc >= direct[0]:
                                continue
                        else:
                            if direct is not None:
                                continue
                            sc = (loss / max(gain, 1e-9), loss, -tlm)
                            if best is not None and sc >= best[0]:
                                continue
                    t = rest + [ya, yb]
                    if not fast_valid(t):
                        continue
                    if mode == 'lp' and floor is not None and not _meets_floor(t, floor):
                        continue
                    if is_direct:
                        direct = (sc, t)
                    else:
                        best = (sc, t)
    if mode == 'repair' and direct is not None:
        return direct
    return best


def _ls_score(cur, pool, lam, max_rounds=60):
    """1-swap local search maximizing the Lagrangian score (caps only)."""
    _prep(cur)
    _prep(pool)
    for _ in range(max_rounds):
        if _time_up():
            break
        best = None
        best_delta = 1e-12
        def prune(x, y):
            return (y['_lp'] - x['_lp']) + lam * (y['_lmv'] - x['_lmv']) > best_delta
        for t in _one_swaps(cur, pool, prune=prune):
            # compute delta against the current slip; only one position differs
            for a, c in zip(cur, t):
                if a is not c:
                    delta = (c['_lp'] - a['_lp']) + lam * (c['_lmv'] - a['_lmv'])
                    break
            else:
                continue
            if delta > best_delta:
                best_delta = delta
                best = t
        if best is None:
            return cur
        cur = best
    return cur


def _delta(cur, t, mode):
    d = 0.0
    k = '_lmv' if mode == 'lm' else '_lp'
    for a, c in zip(cur, t):
        if a is not c:
            d += c[k] - a[k]
    return d


def _ls_objective(cur, pool, objective, feasible, use_two=True, max_rounds=20, two_cand_limit=None, floor=None):
    """Best-improvement 1-leg (then bounded 2-leg) swap local search maximizing objective."""
    _prep(cur)
    _prep(pool)
    mode = 'lm' if objective is _lm else 'lp'
    if floor is not None:
        _remember(cur, floor)
    for _ in range(max_rounds):
        if _time_up():
            break
        base = objective(cur)
        best = None
        best_delta = 1e-12
        tot_lm = sum(x['_lmv'] for x in cur)
        need = _need_lm(floor) if floor is not None else None

        def prune(x, y):
            if mode == 'lm':
                return y['_lmv'] - x['_lmv'] > best_delta
            if y['_lp'] - x['_lp'] <= best_delta:
                return False
            if need is not None and tot_lm - x['_lmv'] + y['_lmv'] < need - 0.001:
                return False
            return True

        for t in _one_swaps(cur, pool, prune=prune):
            d = _delta(cur, t, mode)
            if d > best_delta and feasible(t):
                best_delta = d
                best = (base + d, t)
        if best is None and use_two and not _time_up():
            best = _best_two_swap(cur, pool, mode, floor=floor if mode == 'lp' else None, base=base)
            if best is not None and not feasible(best[1]):
                best = None
        if best is None:
            return cur
        cur = best[1]
        if floor is not None:
            _remember(cur, floor)
    return cur


def _repair_to_floor(cur, pool, floor, max_steps=20):
    """Greedy repair of a sub-floor slip: prefer a direct jump to the floor; otherwise take the
    valid 1- or 2-leg swap with the smallest probability loss per unit of log-payout gain."""
    _prep(cur)
    _prep(pool)
    need = _need_lm(floor)
    for _ in range(max_steps):
        if _meets_floor(cur, floor):
            _remember(cur, floor)
            return cur
        if _time_up():
            return None
        base_lm = sum(x['_lmv'] for x in cur)
        best = None
        direct = None
        for i, x in enumerate(cur):
            if _time_up():
                break
            ids = {id(z) for z in cur}
            for y in pool:
                if id(y) in ids or y['_lmv'] <= x['_lmv'] + 1e-12:
                    continue
                tlm = base_lm - x['_lmv'] + y['_lmv']
                loss = max(x['_lp'] - y['_lp'], 0.0)
                gain = min(tlm, need) - base_lm
                is_direct = tlm >= need - 1e-9
                score = (loss, -tlm) if is_direct else (loss / max(gain, 1e-9), loss, -tlm)
                ref = direct if is_direct else best
                if ref is not None and score >= ref[0]:
                    continue
                t = cur[:i] + [y] + cur[i + 1:]
                if not fast_valid(t):
                    continue
                if is_direct and _meets_floor(t, floor):
                    direct = (score, t)
                else:
                    best = (score, t)
        if direct is not None:
            _remember(direct[1], floor)
            return direct[1]
        if best is None:
            # no 1-leg swap raises payout: try 2-leg swaps (a paired swap can clear a cap that blocks each single swap)
            best = _best_two_swap(cur, pool, 'repair', floor=floor)
        if best is None:
            return None
        cur = best[1]
    if _meets_floor(cur, floor):
        _remember(cur, floor)
        return cur
    return None


def max_payout_slip(pool):
    """Best achievable conservative all-hit payout over valid 16s (caps + model side), ignoring probability."""
    best = None
    starts = []
    for k in (lambda x: (-x['est_multiplier'], -x['p_est']), lambda x: (-x['p_est'], -x['est_multiplier'])):
        s = _greedy_fill(pool, k)
        if len(s) == N_LEGS:
            starts.append(s)
    for s in _lagrangian_starts(pool, 50.0):
        starts.append(s)
    unique = {}
    for s in starts:
        unique.setdefault(_key(s), s)
    ordered = sorted(unique.values(), key=_lm, reverse=True)
    for idx, s in enumerate(ordered):
        if _time_up() and best is not None:
            break
        t = _ls_objective(s, pool, _lm, lambda z: True, use_two=(idx < 2))
        if best is None or _lm(t) > _lm(best) + 1e-12:
            best = t
    return best


def best_probability_slip(pool):
    """Highest joint-probability valid 16 ignoring the payout floor (reference only)."""
    best = None
    for idx, s in enumerate(_lagrangian_starts(pool, 0.0)):
        if _time_up():
            if best is None:
                best = s
            break
        t = _ls_score(s, pool, 0.0)
        if idx == 0:
            t = _ls_objective(t, pool, _lp, lambda z: True, use_two=True)
        if best is None or _lp(t) > _lp(best) + 1e-12:
            best = t
    return best


def select_payout_floor(pool, payout_floor=None, shield_cap=None, log=print, time_budget=None):
    """v2.2 selector. Returns (legs or None, info).
    legs is a valid 16 with conservative all-hit payout >= payout_floor maximizing joint p_est;
    None when no such slip is found (info['status'] == 'NO_QUALIFYING_SLIP')."""
    floor = PAYOUT_FLOOR if payout_floor is None else float(payout_floor)
    cap = SHIELD_CLUSTER_CAP if shield_cap is None else int(shield_cap)
    budget = OPTIMIZE_TIME_BUDGET if time_budget is None else float(time_budget)
    global _ACTIVE_SHIELD_CAP
    prev_cap = _ACTIVE_SHIELD_CAP
    prev_search = dict(_SEARCH)
    _ACTIVE_SHIELD_CAP = cap
    start = time.monotonic()
    _SEARCH.update(deadline=start + budget, timed_out=False, lam=0.5, incumbent=None,
                   start=start, budget=budget, total_deadline=start + budget)
    try:
        legs, info = _select_payout_floor(pool, floor, cap, log)
        info['elapsed_seconds'] = round(time.monotonic() - start, 2)
        info['time_budget_seconds'] = budget
        info['time_budget_reached'] = bool(_SEARCH['timed_out'])
        info['two_swap_top_k'] = TWO_SWAP_TOP_K
        return legs, info
    finally:
        _ACTIVE_SHIELD_CAP = prev_cap
        _SEARCH.clear()
        _SEARCH.update(prev_search)


def _phase(fraction):
    """Reserve time for later phases while sharing one overall wall-clock budget."""
    if _SEARCH.get('total_deadline') is not None:
        _SEARCH['deadline'] = min(_SEARCH['total_deadline'], _SEARCH['start'] + fraction * _SEARCH['budget'])


def _select_payout_floor(pool, floor, cap, log):
    pool, dropped_model = model_side_pool(pool)
    _prep(pool)
    players = {norm(x['player']) for x in pool}
    info = dict(method=('v2.2 constrained knapsack: Lagrangian relaxation (score = log p_est + lambda*log mult, '
                        'binary search on lambda) + multi-start greedy + 1-swap Lagrangian local search; '
                        'greedy 1-/2-leg repair to the floor; 1- and 2-leg swap local search holding payout >= floor'),
                payout_floor=floor, payout_floor_bracket='conservative estimate (slip_estimator estimate = 7000 x product of leg multipliers), not the shield high bracket',
                shield_cluster_cap=cap, model_side_rule='model_p > 0.5 for the chosen side',
                pool_legs=len(pool), pool_players=len(players), dropped_model_side=dropped_model)
    if len(players) < N_LEGS:
        info.update(status='NO_QUALIFYING_SLIP', reason=f'only {len(players)} distinct eligible players on the model side (>50%) after gates')
        return None, info
    feasible = {}
    infeasible = []
    solved = {}

    def solve(lam):
        k = round(lam, 9)
        if k in solved:
            return solved[k]
        if _time_up():
            return None
        best = None
        for s in _lagrangian_starts(pool, lam):
            t = _ls_score(s, pool, lam)
            for z in (s, t):
                if _meets_floor(z, floor):
                    feasible.setdefault(_key(z), z)
                    _remember(z, floor)
            sc = sum(math.log(max(x['p_est'], 1e-6)) + lam * math.log(max(float(x['est_multiplier']), 1e-9)) for x in t)
            if best is None or sc > best[0] + 1e-12:
                best = (sc, t)
        res = None if best is None else best[1]
        solved[k] = res
        if res is not None:
            if _meets_floor(res, floor):
                feasible.setdefault(_key(res), res)
            else:
                infeasible.append(res)
        return res

    if not _lagrangian_starts(pool, 0.0):
        longest = max((len(_greedy_fill(pool, lambda x: -x['p_est'])),), default=0)
        info.update(status='NO_QUALIFYING_SLIP',
                    reason=f'no valid 16-leg combination on this board under the slip constraints (best valid partial = {longest} legs)')
        return None, info

    trace = []
    _phase(0.35)
    r0 = solve(0.0)
    if r0 is not None and not _meets_floor(r0, floor):
        lo, hi = 0.0, 1.0
        # grow hi until the relaxed solution clears the floor or hi is large
        while hi <= 256:
            r = solve(hi)
            trace.append((hi, None if r is None else round(floor_payout(r), 3)))
            if r is not None and _meets_floor(r, floor):
                break
            lo = hi
            hi *= 2
        for _ in range(12):
            if _time_up():
                break
            mid = (lo + hi) / 2
            r = solve(mid)
            trace.append((round(mid, 4), None if r is None else round(floor_payout(r), 3)))
            if r is not None and _meets_floor(r, floor):
                hi = mid
            else:
                lo = mid
    # Use the final Lagrangian weight to rank candidates for bounded 2-swaps.
    if trace:
        _SEARCH['lam'] = max(0.0, min(2.0, float(hi)))
    # repair distinct infeasible Lagrangian solutions (covers duality gaps)
    _phase(0.50 if feasible else 0.65)
    repaired = 0
    unique_infeasible = {}
    for s in infeasible:
        unique_infeasible.setdefault(_key(s), s)
    for s in sorted(unique_infeasible.values(), key=_lp, reverse=True)[:5]:
        if _time_up():
            break
        t = _repair_to_floor(s, pool, floor)
        if t is not None:
            repaired += 1
            feasible.setdefault(_key(t), t)

    max_cache = None
    if not feasible:
        _phase(0.80)
        max_cache = max_payout_slip(pool)
        mp = max_cache
        if mp is not None and _meets_floor(mp, floor):
            t = _repair_to_floor(mp, pool, floor) or mp
            feasible.setdefault(_key(t), t)
    if _SEARCH['incumbent'] is not None:
        inc = _SEARCH['incumbent']
        feasible.setdefault(_key(inc), inc)
    info['lambda_trace'] = trace
    info['repaired_solutions'] = repaired
    if not feasible:
        mp = max_cache
        if mp is None:
            _phase(0.85)
            mp = max_payout_slip(pool)
        _phase(1.0)
        bp = best_probability_slip(pool)
        info.update(status='NO_QUALIFYING_SLIP',
                    reason=(f'no valid 16-leg slip reaches the {floor:g}x conservative all-hit payout floor '
                            f'(best achievable {floor_payout(mp):.3f}x)' if mp is not None else 'no valid 16-leg slip'),
                    best_achievable_payout=None if mp is None else round(floor_payout(mp), 3),
                    best_achievable_payout_high_bracket=None if mp is None else payout_all16(mp).get('high'),
                    best_achievable_legs=None if mp is None else [desc(x) for x in order_legs(mp)],
                    best_probability_reference=None if bp is None else dict(
                        joint_p_est=math.exp(_lp(bp)), payout=round(floor_payout(bp), 3),
                        shield_cluster_legs=shield_count(bp), legs=[desc(x) for x in order_legs(bp)]))
        info['_best_probability_legs'] = bp
        info['_max_payout_legs'] = mp
        return None, info
    # improve the most promising feasible candidates with 1- and 2-leg swaps holding the floor and caps
    _phase(0.90)
    best = None
    for s in sorted(feasible.values(), key=_lp, reverse=True)[:4]:
        if best is None:
            best = s
        if _time_up():
            break
        t = _ls_objective(s, pool, _lp, lambda z: _meets_floor(z, floor), use_two=True, floor=floor)
        if best is None or _lp(t) > _lp(best) + 1e-12 or (abs(_lp(t) - _lp(best)) <= 1e-12 and _lm(t) > _lm(best)):
            best = t
    inc = _SEARCH['incumbent']
    if inc is not None and _lp(inc) > _lp(best) + 1e-12:
        best = inc
    assert len(best) == N_LEGS and _meets_floor(best, floor) and not constraint_violations(best)
    _phase(1.0)
    # probability-first reference: lambda=0 result is already a local optimum
    bp = r0 if r0 is not None else best_probability_slip(pool)
    a, m = mix_counts(best)
    info.update(status='QUALIFYING', sum_log_p=_lp(best), joint_p_est=math.exp(_lp(best)),
                payout=floor_payout(best), payout_high_bracket=payout_all16(best).get('high'),
                payout_floor_met=True, anchors=a, medium=m, shield_cluster_legs=shield_count(best),
                feasible_candidates=len(feasible),
                probability_first_payout=None if bp is None else round(floor_payout(bp), 3),
                probability_first_joint=None if bp is None else math.exp(_lp(bp)),
                probability_first_avg_market=None if bp is None else sum(x['market_fair_p'] for x in bp) / len(bp),
                probability_first_legs=None if bp is None else [desc(x) for x in bp])
    return best, info


def make_backups_floor(legs, pool, payout_floor=None, n_backups=N_BACKUPS):
    """About n_backups backups, each naming the slip leg it replaces. A backup is kept only if
    swapping it in for that leg leaves a valid 16 (all caps, shield cap) at/above the floor,
    and the backup player is on the model's side and not already used."""
    floor = PAYOUT_FLOOR if payout_floor is None else float(payout_floor)
    pool, _ = model_side_pool(pool)
    used = {norm(x['player']) for x in legs}
    backups, covered = [], set()
    cands = sorted([x for x in pool if norm(x['player']) not in used], key=lambda x: -x['p_est'])
    for _ in range(n_backups):
        best = None
        taken = {norm(z['player']) for z in backups}
        for b in cands:
            if norm(b['player']) in taken:
                continue
            targets = []
            for i in range(len(legs)):
                t = legs[:i] + [b] + legs[i + 1:]
                if constraint_violations(t):
                    continue
                if not _meets_floor(t, floor):
                    continue
                targets.append(i)
            if not targets:
                continue
            new = [i for i in targets if i not in covered] or targets
            i = max(new, key=lambda j: (legs[j]['league'] == b['league'], legs[j]['side'] == b['side'],
                                        -abs(legs[j]['p_est'] - b['p_est'])))
            score = (i not in covered, b['p_est'])
            if best is None or score > best[0]:
                best = (score, b, i, targets)
        if not best:
            break
        _, b, i, targets = best
        b = dict(b)
        b['replaces'] = desc(legs[i])
        b['replaces_players'] = [legs[i]['player']]
        b['also_valid_for'] = [desc(legs[j]) for j in targets if j != i]
        t = legs[:i] + [b] + legs[i + 1:]
        b['swapped_slip_payout'] = round(floor_payout(t), 3)
        b['swapped_slip_joint_p_est'] = math.exp(_lp(t))
        covered.add(i)
        backups.append(b)
    return backups



def optimize(pool, beam_width=None, log=print, payout_floor=None, shield_cap=None):
    """v2.2: payout-floor-first selection (see select_payout_floor). Returns (legs or None, info)."""
    return select_payout_floor(pool, payout_floor=payout_floor, shield_cap=shield_cap, log=log)




def _prep(pool_all):
    """Attach cached normalized keys used by the fast constraint checker."""
    for x in pool_all:
        if '_pk' not in x:
            x['_pk'] = norm(x['player'])
            x['_tk'] = (x['league'], team(x['team']), x['stat'])
            x['_gk'] = x.get('espn_event') or x['short']
            x['_shield'] = is_shield_cluster(x)
            x['_nba_less_other'] = x['league'] == 'nba' and x['side'] == 'less' and x['stat'] not in RARE_STATS
            x['_nba_rare_less'] = x['league'] == 'nba' and x['side'] == 'less' and x['stat'] in RARE_STATS
            x['_t3half'] = x['league'] == 'nba' and x['stat'] == 'threes' and x['side'] == 'more' and abs(float(x['line']) - 0.5) < 1e-9
            x['_pts'] = x['stat'] == 'points'
            x['_teamk'] = (x['league'], team(x['team']))
            x['_lp'] = math.log(max(x['p_est'], 1e-6))
            x['_lmv'] = math.log(max(float(x['est_multiplier']), 1e-9))


def fast_valid(legs, require_n=N_LEGS):
    """Same verdict as `not constraint_violations(legs, require_n)`, with cached keys."""
    if require_n is not None and len(legs) != require_n:
        return False
    pk, tk, gl, rl, gc, side_n, side_low, tps = set(), set(), {}, {}, {}, {}, {}, {}
    shields = 0
    t3 = 0
    cap = _ACTIVE_SHIELD_CAP
    for x in legs:
        if '_pk' not in x:
            _prep([x])
        p = x['_pk']
        if p in pk:
            return False
        pk.add(p)
        t = x['_tk']
        if t in tk:
            return False
        tk.add(t)
        lg = x['league']
        if lg not in DABBLE_SPORTS or lg not in CORE_SPORTS:
            return False
        g = x['_gk']
        gc[g] = gc.get(g, 0) + 1
        if gc[g] > MAX_LEGS_PER_GAME:
            return False
        if x['_nba_less_other']:
            gl[g] = gl.get(g, 0) + 1
            if gl[g] > NBA_LESS_PER_GAME:
                return False
        if x['_nba_rare_less']:
            rl[g] = rl.get(g, 0) + 1
            if rl[g] > RARE_LESS_PER_GAME:
                return False
        if x['_t3half']:
            t3 += 1
            if t3 > NBA_THREES_MORE_HALF_CAP:
                return False
        if x['_shield']:
            shields += 1
            if shields > cap:
                return False
        if TEAMMATE_POINTS_OPPOSITE_BAN and x['_pts']:
            k = x['_teamk']
            prev = tps.get(k)
            if prev is None:
                tps[k] = x['side']
            elif prev != x['side']:
                return False
        sd = x['side']
        side_n[sd] = side_n.get(sd, 0) + 1
        if x['market_fair_p'] < DISAGREE_EXEMPT_MARKET - 1e-12:
            side_low[sd] = True
    for sd, c in side_n.items():
        if c > SIDE_CAP:
            if c > SIDE_CAP_HIGHP or side_low.get(sd):
                return False
    return True

def order_legs(legs):
    return sorted(legs, key=lambda x: (0 if x['league'] == 'nhl' else 1, x['start_ts'], x['short'], x['player']))


def make_backups(legs, pool, n_backups=N_BACKUPS):
    used = {norm(x['player']) for x in legs}
    backups = []
    # Dec 28 2026 edge case: when the slip itself is already under the payout floor (shield-heavy
    # board, PAYOUT_BELOW_FLOOR), requiring swapped slips to reach the floor yields 0 backups.
    # Then a backup only has to keep the swapped slip valid and not lower its payout.
    base_pay = payout_all16(legs)['estimate']
    backup_pay_min = min(PAYOUT_FLOOR_V21, base_pay) - 1e-9
    covered = set()
    cands = sorted([x for x in pool if norm(x['player']) not in used], key=lambda x: -x['p_est'])
    for _ in range(n_backups):
        best = None
        for b in cands:
            if any(norm(b['player']) == norm(z['player']) for z in backups):
                continue
            targets = []
            for i, x in enumerate(legs):
                trial = legs[:i] + [b] + legs[i + 1:]
                if constraint_violations(trial):
                    continue
                if payout_all16(trial)['estimate'] < backup_pay_min:
                    continue
                targets.append(i)
            if not targets:
                continue
            new = [i for i in targets if i not in covered] or targets
            i = max(new, key=lambda j: (legs[j]['league'] == b['league'], legs[j]['side'] == b['side'], -abs(legs[j]['p_est'] - b['p_est'])))
            score = (i not in covered, b['p_est'])
            if best is None or score > best[0]:
                best = (score, b, i, targets)
        if not best:
            break
        _, b, i, targets = best
        b = dict(b)
        chosen = [i] + [j for j in targets if j != i and j not in covered][:2]
        b['replaces'] = ' or '.join(desc(legs[j]) for j in chosen)
        b['replaces_players'] = [legs[j]['player'] for j in chosen]
        covered.update(chosen)
        backups.append(b)
    return backups


def ensure_pick_buffer(legs, backups, pool, minimum=4):
    """Aim for 16 slip legs + 4 eligible backup picks = about 20 picks."""
    out = list(backups)
    used = {norm(x['player']) for x in list(legs) + out}
    for b in sorted(pool, key=lambda x: -x['p_est']):
        if len(out) >= minimum:
            break
        if norm(b['player']) in used:
            continue
        targets = [i for i in range(len(legs))
                   if not constraint_violations(legs[:i] + [b] + legs[i + 1:])]
        if not targets:
            continue
        i = max(targets, key=lambda j: (legs[j]['league'] == b['league'], legs[j]['side'] == b['side'],
                                        -abs(legs[j]['p_est'] - b['p_est'])))
        chosen = [i] + [j for j in targets if j != i][:2]
        z = dict(b)
        z['replaces'] = ' or '.join(desc(legs[j]) for j in chosen)
        z['replaces_players'] = [legs[j]['player'] for j in chosen]
        out.append(z)
        used.add(norm(b['player']))
    return out


def desc(x):
    return f"{x['player']} ({x['team']}) {x.get('stat_label', x['stat'])} {x['side'].capitalize()} {float(x['line']):g}"


# ---- candidate construction --------------------------------------------------
def build_candidates(work, date, as_of, sharp_idx, log=print):
    skip = Counter()
    notes = []
    off, pdf_url = official_report(work, date)
    entries = load_not_offered()
    cal = json.load(open(os.path.join(ROOT, 'data/iteration/cal_blend_v1.json')))
    ros = json.load(open(os.path.join(work, 'rosters.json')))
    last = json.load(open(os.path.join(work, 'last_games.json')))
    events = {}
    roster = defaultdict(list)
    inj = {}
    pred = {}
    preds = {}
    for lg in ('nba', 'nhl'):
        for e in json.load(open(os.path.join(work, f'sb_{lg}.json')))['events']:
            cs = e['competitions'][0]['competitors']
            events[(lg, frozenset(c['team']['displayName'] for c in cs))] = e
        for a in ros[lg]:
            roster[(lg, a['event_id'], norm(a['name']))].append(a)
        for t in json.load(open(os.path.join(work, f'inj_{lg}.json'))).get('injuries', []):
            for i in t.get('injuries', []):
                inj.setdefault((lg, norm((i.get('athlete') or {}).get('displayName'))), []).append(i)
        pp = os.path.join(ROOT, f'data/predictions/{lg}_{date}.json')
        if os.path.exists(pp):
            preds[lg] = json.load(open(pp))
            for p in preds[lg]['players'].values():
                pred[(lg, norm(p['display']))] = p
        else:
            notes.append(f'missing predictions {pp}')
    rows = parse_rows(work)
    cands = []
    rejected = []
    sharp_matched = 0
    considered = 0
    for r in rows:
        lg = r['league']
        n = norm(r['player'])
        if r['period']:
            skip['period'] += 1
            continue
        if r['raw_type'] not in MK.get(lg, {}):
            skip['market_not_allowed'] += 1
            continue
        stat = MK[lg][r['raw_type']][0]
        sdt = dt(r['start_utc'])
        if sdt.astimezone(PT).date().isoformat() != date:
            skip['not_date'] += 1
            continue
        if sdt.timestamp() <= as_of.timestamp() + 600:
            skip['started_or_imminent'] += 1
            continue
        if str(r.get('fixture_status', '')).lower() != 'open' or r.get('fixture_displayed') is False or r.get('fixture_actual_start'):
            skip['fixture_closed'] += 1
            continue
        names = [t.replace('Los Angeles Clippers', 'LA Clippers') for t in r['game'].split(' @ ')]
        e = events.get((lg, frozenset(names)))
        if not e:
            skip['no_espn_event'] += 1
            continue
        edt = dt(e['date'])
        if e['status']['type']['state'] != 'pre' or edt.timestamp() <= as_of.timestamp() + 600:
            skip['started_or_imminent'] += 1
            continue
        modeled = stat in MODEL_MARKETS[lg]
        dd = lg == 'nba' and stat in ('double_double', 'triple_double')
        if not modeled and not dd:
            skip['no_model_market'] += 1
            continue
        ra = roster.get((lg, e['id'], n), [])
        if len(ra) != 1:
            skip['roster_unmatched'] += 1
            continue
        a = ra[0]
        if a['status'] != 'Active' or any(i['status'] != 'Active' for i in a['inj']):
            skip['roster_injury'] += 1
            continue
        ii = inj.get((lg, n), [])
        if any(str(i.get('status')) != 'Active' for i in ii):
            skip['espn_injury'] += 1
            continue
        oi = off.get(n) if lg == 'nba' else None
        if oi and oi != 'Available':
            skip['official_' + oi] += 1
            continue
        p = pred.get((lg, n))
        if not p:
            skip['no_model'] += 1
            continue
        if team(p.get('team')) != team(a['team']):
            skip['prediction_team_mismatch'] += 1
            continue
        if lg == 'nba':
            bad = [p.get(k) for k in ('injury_status', 'injury_raw_status', 'injury_effective_status')]
            if any(v and str(v).lower() not in ('not listed', 'active', 'none', 'available', 'healthy', 'probable') for v in bad):
                skip['prediction_injury'] += 1
                continue
            mins = p.get('projected_minutes_adjusted', p.get('projected_minutes'))
            if mins is not None and mins < 12:
                skip['minutes_floor'] += 1
                continue
        lt = last[lg].get(a['team'])
        played = [q for q in (lt or {}).get('played', []) if str(q['id']) == str(a['id']) or norm(q['name']) == n]
        if not played:
            skip['not_played_last_game'] += 1
            continue
        o, u = r.get('over_price'), r.get('under_price')
        if not o or not u:
            skip['one_sided'] += 1
            continue
        line = float(r['line'])
        if not dd and abs(line % 1 - 0.5) > 1e-9:
            skip['non_half_line'] += 1
            continue
        if modeled:
            mk = p.get('markets', {}).get(MODEL_MARKETS[lg][stat])
            if not mk or not mk.get('pmf'):
                skip['no_model'] += 1
                continue
            pmf = mk['pmf']
            under = min(1.0, sum(v for k, v in enumerate(pmf) if k < line))
            model_src = f"data/predictions/{lg}_{date}.json pmf (generated {dt(preds[lg]['generated']).astimezone(PT).strftime('%-I:%M %p PT %b %-d')})"
            mean = mk.get('mean')
        else:
            try:
                ge10 = [1 - sum(p['markets'][k]['pmf'][:10]) for k in ('player_points', 'player_rebounds', 'player_assists')]
            except KeyError:
                skip['no_model'] += 1
                continue
            pa, pb, pc = ge10
            yes = (pa * pb + pa * pc + pb * pc - 2 * pa * pb * pc) if stat == 'double_double' else pa * pb * pc
            under = 1 - yes
            model_src = 'proxy: independence over model pts/reb/ast pmfs (Nov 25 builder convention; raw, uncalibrated)'
            mean = None
        for selection, dec, opp in (('over', o, u), ('under', u, o)):
            side = 'more' if selection == 'over' else 'less'
            if dd and side == 'more':
                skip['rare_event_more_side'] += 1
                continue
            considered += 1
            mp = under if selection == 'under' else max(0.0, 1 - under)
            nv = (1 / dec) / (1 / o + 1 / u)
            sh = sharp_consensus(sharp_idx, lg, a['name'], stat, line, selection)
            if sh:
                sharp_matched += 1
            fair = sh['sharp_p'] if sh else nv
            anchor = 'sharp_odds_api' if sh else 'dabble_novig'
            book_gap = abs(sh['sharp_p'] - nv) if sh else None
            cb = None
            key = f'{selection}|{lg}'
            if key in cal.get('blend', {}):
                aa, bb, cc = cal['blend'][key]
                cb = sig(aa + bb * lgt(mp) + cc * lgt(nv))
            pe = compute_p_est(mp, fair, cb)
            m, kind, conf = se.leg_multiplier(dec)
            start = min(sdt, edt).astimezone(PT)
            x = dict(player=a['name'], team=a['team'], league=lg, stat=stat, stat_label=STAT_LABEL.get(stat, stat),
                     dabble_raw_type=r['raw_type'], line=line, side=side, selection=selection, game=r['game'], short=e['shortName'],
                     start_pt=start.strftime('%-I:%M %p PT'), start_utc=start.astimezone(UTC).isoformat(), start_ts=start.timestamp(),
                     dabble_start_utc=r['start_utc'], espn_start_utc=e['date'], espn_event=e['id'],
                     p_est=pe, cal_blend_v1_uncapped=cb,
                     probability_label='v2: min(cal_blend_v1 [live=false], max(model_p, market_fair_p), market_fair_p + 0.03); provenance: blend not live',
                     model_p=mp, model_mean=mean, model_src=model_src,
                     projection_ts=p.get('forecast_built_at') or preds[lg]['generated'],
                     market_novig_p=nv, dabble_novig_p=nv, sharp_p=(sh['sharp_p'] if sh else None),
                     sharp_detail=sh, market_fair_p=fair, anchor_source=anchor, book_disagreement=book_gap,
                     market_source=('Odds API consensus (' + sh['consensus_tier'] + ': ' + ','.join(sh['consensus_books']) + ')') if sh else 'Dabble public feed no-vig (no sharp match)',
                     gap_model_minus_market_pts=round(100 * (mp - fair), 2),
                     gap_model_minus_dabble_pts=round(100 * (mp - nv), 2),
                     dabble_decimal_at_build=dec, dabble_opp_decimal=opp, overround=round(1 / o + 1 / u, 4),
                     est_multiplier=m, multiplier_kind=kind, multiplier_confidence=conf,
                     fixture_id=r['fixture_id'], market_id=r['market_id'], selection_id=r[selection + '_sel'],
                     price_id=r[selection + '_pid'], price_updated=r.get(selection + '_upd'),
                     ts_quote=as_of.isoformat(timespec='seconds'),
                     pdf_injury_status=(oi or 'not on PDF') if lg == 'nba' else 'n/a (NHL)',
                     espn_injury_status='not on ESPN injury report' if not ii else ii[0].get('status'),
                     participation=dict(athlete_id=a['id'], team_last_game_id=lt['event_id'], team_last_game_utc=lt['date'],
                                        played_team_last=True, last_game_time=played[0]['time']),
                     leg_type=f'{lg} {stat} {side} {line:g}', app_availability='feed-only, unverified in app',
                     app_offer_verified=False, flags=['feed-only, unverified'])
            if lg == 'nba':
                x['projected_minutes'] = p.get('projected_minutes_adjusted', p.get('projected_minutes'))
            no = not_offered(x, entries, date)
            reason = no and ('app_not_offered:' + no)
            if not reason:
                reason = apply_probability_gates(x)
            x['leak_market'] = leak_market(x)
            if reason:
                skip[reason] += 1
                rejected.append(dict(player=x['player'], leg=desc(x), reason=reason, model_p=round(mp, 4),
                                     market_fair_p=round(fair, 4), sharp_p=x['sharp_p'], mult=m))
                continue
            if abs(mp - fair) <= 0.003:
                x['flags'].append('no meaningful model-vs-market edge')
            cands.append(x)
    # probability floor (autopsy rule 1): market_fair_p >= 0.70 unless fewer than 16 distinct players clear it.
    # v2.1: when relaxed, fill only from legs >= FILL_MIN (0.65) if 16 players exist there; never pad with ~55% legs
    # while 65%+ legs remain. v2.0 relaxed to the whole eligible pool, which is how 52-56% legs got in.
    above = [x for x in cands if x['market_fair_p'] >= PROB_FLOOR - 1e-12]
    players_above = {norm(x['player']) for x in above}
    floor_relaxed = len(players_above) < N_LEGS
    fill_tier = 'floor_0.70'
    if not floor_relaxed:
        pool = above
        skip['below_prob_floor_0.70'] += len(cands) - len(above)
    else:
        fill = [x for x in cands if x['market_fair_p'] >= FILL_MIN - 1e-12]
        if len({norm(x['player']) for x in fill}) >= N_LEGS:
            pool = fill
            fill_tier = 'fill_0.65'
            skip['below_fill_min_0.65'] += len(cands) - len(fill)
        else:
            pool = cands
            fill_tier = 'fill_any'
    stats = dict(rows=len(rows), sides_considered=considered, sharp_matched_sides=sharp_matched,
                 eligible_after_gates=len(cands), eligible_players=len({norm(x['player']) for x in cands}),
                 pool_after_floor=len(pool), pool_players=len({norm(x['player']) for x in pool}),
                 prob_floor_relaxed=floor_relaxed, fill_tier=fill_tier,
                 players_market_ge_70=len(players_above),
                 players_market_ge_75=len({norm(x['player']) for x in cands if x['market_fair_p'] >= 0.75}),
                 players_market_ge_80=len({norm(x['player']) for x in cands if x['market_fair_p'] >= 0.80}),
                 skip=dict(skip), notes=notes, injury_pdf=pdf_url)
    return pool, cands, rejected, stats


def joint_probs(legs):
    ps = [x['p_est'] for x in legs]
    joint = math.prod(ps)
    p15 = sum(math.prod(ps[j] if j != i else (1 - ps[j]) for j in range(len(ps))) for i in range(len(ps)))
    return joint, p15


def hit_distribution(ps):
    """Poisson-binomial distribution of the number of legs hit (independence assumption)."""
    dist = [1.0]
    for p in ps:
        nd = [0.0] * (len(dist) + 1)
        for k, v in enumerate(dist):
            nd[k] += v * (1 - p)
            nd[k + 1] += v * p
        dist = nd
    return dist


def diagnostic_report(legs, gstats, info):
    """Expected leg hit rate, hit-count distribution, and payout multiple for the slip."""
    ps = [x['market_fair_p'] for x in legs]
    dist = hit_distribution(ps)
    n = len(ps)
    est = payout_all16(legs)
    tail = lambda k: sum(dist[k:]) if n >= k else 0.0
    games = Counter(x.get('espn_event') or x['short'] for x in legs)
    return dict(
        assumption='independent legs (Poisson-binomial); same-game legs are correlated, so treat tails as guides',
        legs=n,
        expected_legs_hit=round(sum(ps), 3),
        avg_leg_market_fair=round(sum(ps) / n, 4),
        min_leg_market_fair=round(min(ps), 4),
        legs_market_ge_80=sum(p >= 0.80 for p in ps),
        legs_market_ge_75=sum(p >= 0.75 for p in ps),
        legs_market_ge_70=sum(p >= 0.70 for p in ps),
        legs_market_below_65=sum(p < 0.65 for p in ps),
        legs_sharp_anchored=sum(1 for x in legs if x['anchor_source'] == 'sharp_odds_api'),
        rare_event_less_legs=sum(1 for x in legs if x['stat'] in RARE_STATS and x['side'] == 'less'),
        p_16_of_16=tail(16), p_15_of_16_exact=dist[15] if n >= 15 else 0.0, p_14_of_16_exact=dist[14] if n >= 14 else 0.0,
        p_at_least_15=tail(15), p_at_least_14=tail(14), p_at_least_13=tail(13),
        hit_count_distribution={str(k): dist[k] for k in range(n + 1)},
        payout_all_16_est=est['estimate'], payout_all_16_high_bracket=est.get('high'),
        payout_15_of_16_est=round(est['estimate'] * 0.025, 3),
        multipliers=dict(Counter(str(x['est_multiplier']) for x in legs)),
        max_legs_in_one_game=max(games.values()),
        sides=dict(Counter(x['side'] for x in legs)),
        fill_tier=gstats.get('fill_tier'),
        players_market_ge_70=gstats.get('players_market_ge_70'),
        players_market_ge_75=gstats.get('players_market_ge_75'),
        players_market_ge_80=gstats.get('players_market_ge_80'),
        probability_first_avg_market=info.get('probability_first_avg_market'),
        probability_first_payout=info.get('probability_first_payout'),
    )


def validate_slip_output(doc):
    legs = doc.get('legs') or []
    if not legs and doc.get('no_slip_reason'):
        return
    if len(legs) != 16:
        raise ValueError('Dabble slips must contain exactly 16 legs; got %d' % len(legs))
    players = [norm(x['player']) for x in legs + list(doc.get('backups') or [])]
    if len(players) != len(set(players)):
        raise ValueError('Dabble picks must use distinct players across the slip and backups')


_INTERNAL_LEG_KEYS = ('_pk', '_tk', '_gk', '_shield', '_nba_less_other', '_nba_rare_less',
                      '_t3half', '_pts', '_teamk', '_lp', '_lmv')

def write_outputs(out_dir, slip_id, doc, md):
    validate_slip_output(doc)
    doc = dict(doc)
    for field in ('legs', 'backups', 'reference_legs_not_a_slip'):
        if isinstance(doc.get(field), list):
            doc[field] = [{k: v for k, v in x.items() if k not in _INTERNAL_LEG_KEYS}
                          if isinstance(x, dict) else x for x in doc[field]]
    os.makedirs(out_dir, exist_ok=True)
    jp = os.path.join(out_dir, slip_id + '.json')
    mp = os.path.join(out_dir, slip_id + '.md')
    json.dump(doc, open(jp, 'w'), indent=1, default=str)
    open(mp, 'w').write(md)
    return jp, mp


def render_md(doc):
    L = doc.get('legs', [])
    lines = [f"# {doc['title']}", '',
             f"Held for review; not delivered; not placed; exclude_from_grading. {doc['provenance_label']}. "
             f"Board fetched {doc['board_fetched_at']}. Selector {VERSION}.", '']
    if not L:
        lines += [f"**{doc.get('status', 'No slip')}:** {doc.get('no_slip_reason')}", '']
        if doc.get('status') == 'NO_QUALIFYING_SLIP':
            lines += [f"Best achievable conservative all-16 payout: {doc.get('best_achievable_payout')}x "
                      f"(floor {doc.get('rules', {}).get('payout_floor')}x).", '']
            ref = doc.get('best_probability_reference')
            if ref:
                lines += [f"Best-probability valid 16 (reference only, NOT a slip): joint p_est {ref['joint_p_est']:.3e}, "
                          f"payout {ref['payout']}x, shield-cluster legs {ref['shield_cluster_legs']}.", '']
                lines += [f"- {d}" for d in ref['legs']] + ['']
    else:
        s = doc['summary']
        lines += [f"Joint p_est (indep) {doc['joint_p_est_independent']:.3e}; P(15/16) {doc['p_15_of_16_independent']:.4f}; "
                  f"all-16 est {doc['payout_all_16_est']:.3f}x; 15/16 est {doc['payout_15_of_16_est']:.3f}x.",
                  f"Anchors {s['anchors']} / medium {s['medium']} / other {16 - s['anchors'] - s['medium']}; "
                  f"legs market_fair >= 80%: {s['legs_market_ge_80']}; sharp-anchored legs {s['legs_sharp_anchored']}/16; "
                  f"avg market_fair {s['avg_market_fair']:.3f}; avg p_est {s['avg_p_est']:.3f}.", '']
        if doc.get('flags'):
            lines += ['Flags: ' + '; '.join(doc['flags']), '']
        dg = doc.get('diagnostic')
        if dg:
            lines += ['## Diagnostic', '',
                      f"Expected legs hit: **{dg['expected_legs_hit']:.2f} / 16** (avg leg market probability {dg['avg_leg_market_fair']:.3f}, min {dg['min_leg_market_fair']:.3f}).",
                      f"P(16/16) {100 * dg['p_16_of_16']:.2f}%; P(15/16) {100 * dg['p_15_of_16_exact']:.2f}%; P(14/16) {100 * dg['p_14_of_16_exact']:.2f}%; "
                      f"P(>=15) {100 * dg['p_at_least_15']:.2f}%; P(>=14) {100 * dg['p_at_least_14']:.2f}%; P(>=13) {100 * dg['p_at_least_13']:.2f}%.",
                      f"Legs >= 80%: {dg['legs_market_ge_80']}; >= 75%: {dg['legs_market_ge_75']}; >= 70%: {dg['legs_market_ge_70']}; < 65%: {dg['legs_market_below_65']}; "
                      f"rare-event Less legs: {dg['rare_event_less_legs']}; sharp-anchored: {dg['legs_sharp_anchored']}/16.",
                      f"Payout multiple: all-16 est {dg['payout_all_16_est']:.2f}x (high bracket {dg['payout_all_16_high_bracket']}x); 15/16 est {dg['payout_15_of_16_est']:.2f}x. Multipliers {dg['multipliers']}.",
                      f"Board supply: players >= 80% {dg['players_market_ge_80']}, >= 75% {dg['players_market_ge_75']}, >= 70% {dg['players_market_ge_70']}; fill tier {dg['fill_tier']}.",
                      f"Assumption: {dg['assumption']}.", '']
        lines += ['| Lg | Tip | Game | Player | Stat | Pick | p_est | model | market_fair | anchor | sharp | Dabble nv | gap | dec | mult |',
                  '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
        for x in L + []:
            lines.append(row_md(x))
        lines += ['', 'Backups:', '']
        for b in doc.get('backups', []):
            sw = f" (swapped slip {b['swapped_slip_payout']:.3f}x)" if b.get('swapped_slip_payout') is not None else ''
            lines.append(row_md(b) + f" replaces {b['replaces']}{sw} |")
        lines += ['', f"Estimated payout: {doc['payout_all_16_est']:.3f}x for 16/16; {doc['payout_15_of_16_est']:.3f}x for 15/16. "
                  'Shield payouts are not strictly multiplicative; the actual app betslip payout controls.',
                  'All legs and backups are feed-only, unverified in the app.']
    g = doc.get('gate_stats', {})
    lines += ['', f"Gate stats: {json.dumps({k: v for k, v in g.items() if k != 'notes'})}", '']
    return '\n'.join(lines)


def row_md(x):
    sh = 'n/a' if x.get('sharp_p') is None else f"{100 * x['sharp_p']:.1f}%"
    return (f"| {x['league'].upper()} | {x['start_pt']} | {x['short']} | {x['player']} ({x['team']}) | {x['stat_label']} | "
            f"{x['side'].capitalize()} {float(x['line']):g} | {100 * x['p_est']:.1f}% | {100 * x['model_p']:.1f}% | "
            f"{100 * x['market_fair_p']:.1f}% | {'sharp' if x['anchor_source'] == 'sharp_odds_api' else 'dabble'} | {sh} | "
            f"{100 * x['dabble_novig_p']:.1f}% | {x['gap_model_minus_market_pts']:+.1f} | {x['dabble_decimal_at_build']} | {x['est_multiplier']}x |")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--date', default=now_pt().date().isoformat())
    ap.add_argument('--output-dir', default=None, help='where slip .json/.md go (required with --dry-run)')
    ap.add_argument('--work-dir', default=None, help='scratch dir for raw feeds (default /tmp/dabble16_v2_<date>_<HHMM>)')
    ap.add_argument('--feed-dir', default=None, help='reuse already-fetched raw_*.json/sb/inj/rosters/last_games/official from this dir')
    ap.add_argument('--dry-run', action='store_true', help='never write into research/dabble_tracking/slips')
    ap.add_argument('--slip-id', default=None)
    ap.add_argument('--as-of', default=None, help='ISO time treated as now for started-game exclusion (testing)')
    ap.add_argument('--no-odds-api', action='store_true', help='skip sharp books (anchor falls back to Dabble no-vig)')
    ap.add_argument('--offline-odds', action='store_true', help='use cached Odds API payloads only')
    ap.add_argument('--beam-width', type=int, default=400)
    ap.add_argument('--payout-floor', type=float, default=PAYOUT_FLOOR,
                    help='hard floor on the conservative estimated all-16 payout (default 25x)')
    ap.add_argument('--shield-cap', type=int, default=SHIELD_CLUSTER_CAP,
                    help='max NBA double-double Less + triple-double Less legs combined per slip (default 3)')
    ap.add_argument('--time-budget', type=float, default=OPTIMIZE_TIME_BUDGET,
                    help='wall-clock budget in seconds for the selector (default 45)')
    a = ap.parse_args(argv)
    if not math.isfinite(a.payout_floor) or a.payout_floor <= 0:
        ap.error('--payout-floor must be a positive finite number')
    if a.shield_cap < 0:
        ap.error('--shield-cap must be >= 0')
    if not math.isfinite(a.time_budget) or a.time_budget <= 0:
        ap.error('--time-budget must be a positive finite number')

    slips_dir = os.path.join(HERE, 'slips')
    out_dir = a.output_dir or ('/tmp/dab_v2_test' if a.dry_run else slips_dir)
    if a.dry_run and os.path.abspath(out_dir).startswith(os.path.abspath(os.path.join(ROOT, 'research'))):
        raise SystemExit('--dry-run must write outside research/ (use /tmp/...)')
    stamp = now_pt()
    as_of = dt(a.as_of).astimezone(PT) if a.as_of else stamp
    work = a.work_dir or f"/tmp/dabble16_v2_{a.date}_{stamp.strftime('%H%M%S')}"
    os.makedirs(work, exist_ok=True)
    slip_id = a.slip_id or f"{a.date}_dabble16_v2_{stamp.strftime('%H%M')}"
    fetch_status = {}
    src_dir = a.feed_dir
    if not src_dir:
        fetch_status = fetch_dabble(work)
        fetch_espn(work, a.date)
        fetch_official_pdf(work, a.date)
        src_dir = work
    elif os.path.abspath(src_dir) != os.path.abspath(work):
        # read snapshot from feed dir; keep scratch writes in work
        for f in glob.glob(os.path.join(src_dir, '*')):
            b = os.path.basename(f)
            if os.path.isfile(f) and (b.startswith(('raw_', 'sb_', 'inj_', 'roster', 'last_games', 'official'))):
                dst = os.path.join(work, b)
                if not os.path.exists(dst):
                    os.symlink(os.path.abspath(f), dst)
        fetch_status = {'feed_dir': src_dir}
    board_fetched_at = datetime.fromtimestamp(os.path.getmtime(os.path.join(work, 'raw_nba.json')), PT).isoformat(timespec='seconds')

    # which ESPN events correspond to unstarted Dabble fixtures on the date
    rows = parse_rows(work)
    games = {}
    for r in rows:
        sdt = dt(r['start_utc'])
        if sdt.astimezone(PT).date().isoformat() != a.date or sdt.timestamp() <= as_of.timestamp() + 600:
            continue
        parts = [t.strip() for t in r['game'].split(' @ ')]
        if len(parts) == 2:
            games[(r['league'], parts[0], parts[1])] = sdt
    event_ids = set()
    for lg in ('nba', 'nhl'):
        for e in json.load(open(os.path.join(work, f'sb_{lg}.json')))['events']:
            cs = e['competitions'][0]['competitors']
            names = frozenset(c['team']['displayName'] for c in cs)
            for (l2, aw, hm) in games:
                if l2 == lg and frozenset([aw, hm]) == names:
                    event_ids.add((lg, e['id']))
    if not os.path.exists(os.path.join(work, 'rosters.json')):
        fetch_context(work, a.date, event_ids)

    if a.no_odds_api:
        payloads, odds_stats = {}, dict(skipped=True)
    else:
        payloads, odds_stats = fetch_odds_api(work, [(lg, aw, hm, st) for (lg, aw, hm), st in games.items()], offline=a.offline_odds)
    sharp_idx = build_sharp_index(payloads)
    pool, cands, rejected, gstats = build_candidates(work, a.date, as_of, sharp_idx)
    gstats['unstarted_games'] = sorted(f'{lg} {aw} @ {hm}' for (lg, aw, hm) in games)
    gstats['odds_api'] = odds_stats
    gstats['fetch'] = fetch_status
    gstats['sharp_index_keys'] = len(sharp_idx)

    # v2.2: select over ALL eligible legs (after gates + model-side rule). The v2.1 market-probability
    # fill tiers (>= 0.70, then >= 0.65) are not applied: the >= 25x floor may need lower-probability,
    # higher-multiplier legs, and maximizing joint p_est under the floor already prefers likely legs.
    sel_pool = list(cands)
    global _ACTIVE_SHIELD_CAP
    _ACTIVE_SHIELD_CAP = a.shield_cap   # backups and validation use the same shield cap
    gstats['selector_pool'] = 'all_eligible_after_gates'
    gstats['selector_pool_legs'] = len(sel_pool)
    legs, info = select_payout_floor(sel_pool, payout_floor=a.payout_floor, shield_cap=a.shield_cap, time_budget=a.time_budget)
    pool = sel_pool
    base_doc = dict(slip_id=slip_id, date=a.date, size=16, mode='hedge', sport='mixed', cohort='held_for_review',
                    status='held_for_review', held_for_review=True, delivered=False, placed=False, placed_status='NOT placed',
                    exclude_from_grading=True, provenance_label='provenance: blend not live', selector=VERSION,
                    dry_run=bool(a.dry_run), source=f'{work} (api.dabble.com via curl default UA; ESPN; Odds API sharp consensus)',
                    built_at=stamp.isoformat(timespec='seconds'), board_fetched_at=board_fetched_at,
                    injury_report_pdf=gstats.get('injury_pdf'), gate_stats=gstats,
                    rules=dict(disagree_cap=DISAGREE_CAP, market_headroom=MARKET_HEADROOM, leak_sharp_min=LEAK_SHARP_MIN,
                               prob_floor=PROB_FLOOR, payout_floor=a.payout_floor, payout_floor_hard=True,
                               payout_floor_bracket='conservative estimate (7000 x product of leg multipliers), not shield high bracket',
                               shield_cluster_cap=a.shield_cap, model_side_rule='model_p > 0.5',
                               ideal_band=[IDEAL_LO, IDEAL_HI],
                               anchor_range=[ANCHOR_MIN, ANCHOR_MAX], medium_range=[MEDIUM_MIN, MEDIUM_MAX]))
    title = f"{a.date} Dabble 16 slip v2 (HELD FOR REVIEW)"
    if legs is None:
        info = dict(info)
        ref_legs = info.pop('_best_probability_legs', None)
        info.pop('_max_payout_legs', None)
        info.setdefault('status', 'NO_QUALIFYING_SLIP')
        doc = dict(base_doc, title=f"{a.date} Dabble 16 NO_QUALIFYING_SLIP (HELD, no slip)", legs=[], backups=[],
                   status='NO_QUALIFYING_SLIP', no_slip_reason=info.get('reason'),
                   best_achievable_payout=info.get('best_achievable_payout'),
                   best_probability_reference=info.get('best_probability_reference'),
                   reference_legs_not_a_slip=ref_legs or [], optimizer=info)
        jp, mp = write_outputs(out_dir, slip_id, doc, render_md(doc))
        print(json.dumps(dict(slip_id=slip_id, status='NO_QUALIFYING_SLIP', reason=info.get('reason'),
                              best_achievable_payout=info.get('best_achievable_payout'),
                              best_probability_reference=info.get('best_probability_reference'),
                              json=jp, md=mp), indent=1, default=str))
        return 0
    legs = order_legs(legs)
    backups = make_backups_floor(legs, pool, payout_floor=a.payout_floor)
    est = payout_all16(legs)
    joint, p15 = joint_probs(legs)
    an, me = mix_counts(legs)
    flags = []
    if len(backups) < 4:
        flags.append(f'PICK_BUFFER_SHORT: {len(legs) + len(backups)} eligible picks available; target is about 20')
    if est['estimate'] < a.payout_floor - 1e-6:
        raise SystemExit(f"internal error: selected slip {est['estimate']:.3f}x is under the {a.payout_floor:g}x floor")
    if not (IDEAL_LO <= est['estimate'] <= IDEAL_HI):
        flags.append(f"payout {est['estimate']:.2f}x outside ideal {IDEAL_LO:.0f}x-{IDEAL_HI:.0f}x band")
    if not (ANCHOR_MIN <= an <= ANCHOR_MAX):
        flags.append(f'anchor count {an} outside {ANCHOR_MIN}-{ANCHOR_MAX} (board-limited or constraint-limited)')
    if not (MEDIUM_MIN <= me <= MEDIUM_MAX):
        flags.append(f'medium count {me} outside {MEDIUM_MIN}-{MEDIUM_MAX}')
    nbelow = sum(1 for x in legs if x['market_fair_p'] < PROB_FLOOR - 1e-12)
    if nbelow:
        flags.append(f'{nbelow} legs below the 0.70 market floor (board-limited)')
    if info.get('time_budget_reached'):
        flags.append('SELECTOR_TIME_BUDGET: stopped at the time budget; kept the best qualifying slip found')
    viol = constraint_violations(legs)
    summary = dict(anchors=an, medium=me, legs_market_ge_80=sum(1 for x in legs if x['market_fair_p'] >= 0.80),
                   legs_sharp_anchored=sum(1 for x in legs if x['anchor_source'] == 'sharp_odds_api'),
                   avg_market_fair=sum(x['market_fair_p'] for x in legs) / 16, avg_p_est=sum(x['p_est'] for x in legs) / 16,
                   multipliers=dict(Counter(str(x['est_multiplier']) for x in legs)),
                   max_model_minus_market_pp=max(x['gap_model_minus_market_pts'] for x in legs),
                   constraint_violations=viol)
    diag = diagnostic_report(legs, gstats, info)
    doc = dict(base_doc, title=title, legs=legs, backups=backups, optimizer=info, flags=flags, summary=summary,
               diagnostic=diag,
               selection_method=('v2.2 payout-floor-first: only 16-leg slips with conservative all-hit est >= payout floor qualify; '
                                 'among them maximize joint p_est (Lagrangian relaxation + 1/2-leg swap local search); '
                                 'shield cluster (NBA DD/TD Less) cap; model_p > 0.5 per leg; '
                                 'all 0.5x-1.0x offered sides; '
                                 'v2.1 ranking: p_est = market anchor; '
                                 'p_est = min(cal_blend_v1, max(model_p, market_fair_p), market_fair_p + 0.03); '
                                 'market_fair_p = sharp consensus (Odds API) else Dabble no-vig; 7pp disagreement cap; '
                                 'leak markets need sharp >= 75%; market floor 0.70; payout floor 25x; anchor/medium mix 6-10'),
               joint_p_est_independent=joint, p_15_of_16_independent=p15, payout_brackets=est,
               payout_all_16_est=est['estimate'], payout_15_of_16_est=round(est['estimate'] * 0.025, 3),
               count_p_est_ge_80=sum(1 for x in legs if x['p_est'] >= 0.80),
               count_market_fair_ge_80=summary['legs_market_ge_80'])
    jp, mp = write_outputs(out_dir, slip_id, doc, render_md(doc))
    json.dump(rejected, open(os.path.join(work, 'rejected_v2.json'), 'w'), indent=1, default=str)
    print(f'slip {slip_id}: 16 legs, anchors {an}, medium {me}, all-16 est {est["estimate"]:.3f}x, joint {joint:.3e}')
    for x in legs:
        print('  ' + row_md(x))
    print('flags:', flags, 'violations:', viol)
    print('diagnostic:', json.dumps({k: v for k, v in diag.items() if k != 'hit_count_distribution'}, default=str))
    print('gate stats:', json.dumps({k: gstats[k] for k in ('sides_considered', 'sharp_matched_sides', 'eligible_after_gates', 'pool_after_floor', 'prob_floor_relaxed', 'skip')}, default=str))
    print('odds api:', json.dumps(odds_stats, default=str))
    print('wrote', jp, mp)
    return 0


if __name__ == '__main__':
    sys.exit(main())
