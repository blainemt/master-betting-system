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
import argparse, glob, hashlib, json, math, os, re, subprocess, sys, time, unicodedata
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
VERSION = 'dabble16_v2.1'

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


def optimize(pool, beam_width=None, log=print):
    """Probability-first selection (autopsy rule 1/3): build the highest-p_est valid 16,
    then, only if the all-16 payout is under 25x, swap out the lowest-value deep shields
    for higher-multiplier legs at the smallest probability cost, and finally re-optimize
    probability with 1-leg swaps while holding payout >= 25x."""
    players = {norm(x['player']) for x in pool}
    if len(players) < N_LEGS:
        return None, dict(reason=f'only {len(players)} distinct eligible players after gates')
    starts = [
        _greedy(pool, lambda x: (-x['p_est'], -x['market_fair_p'])),
        _greedy(pool, lambda x: (-(math.log(max(x['p_est'], 1e-6)) + 0.25 * math.log(x['est_multiplier'])), -x['market_fair_p'])),
        _greedy(pool, lambda x: (-x['est_multiplier'], -x['p_est'])),
    ]
    best = None
    tried = []
    for s in starts:
        if len(s) < N_LEGS:
            continue
        cur = _refine(s, pool, lambda t: True)
        prob_first = cur
        if _pay(cur) < PAYOUT_FLOOR_V21 - 1e-9:
            cur = _climb_payout_v21(cur, pool)
        if _pay(cur) >= PAYOUT_FLOOR_V21 - 1e-9:
            # refine probability while holding payout; never accept a leg below the floor
            # in place of one at/above it
            cur = _refine(cur, pool, lambda t: _pay(t) >= PAYOUT_FLOOR_V21 - 1e-9 and
                          sum(1 for x in t if x['market_fair_p'] >= PROB_FLOOR - 1e-12) >=
                          sum(1 for x in prob_first if x['market_fair_p'] >= PROB_FLOOR - 1e-12))
        tried.append(dict(payout=round(_pay(cur), 3), joint=math.exp(_lp(cur))))
        feasible = _pay(cur) >= PAYOUT_FLOOR_V21 - 1e-9
        nfloor = sum(1 for x in cur if x['market_fair_p'] >= PROB_FLOOR - 1e-12)
        key = (nfloor, feasible, _lp(cur))
        if best is None or key > best[0]:
            best = (key, cur, prob_first)
    if best is None:
        # constraints (e.g. side cap, 1 per team/stat) make 16 impossible on this board
        longest = max(len(s) for s in starts)
        return None, dict(reason=f'no valid 16-leg combination on this board under the slip constraints (best valid partial = {longest} legs)')
    legs = best[1]
    pf = best[2]
    a, m = mix_counts(legs)
    info = dict(method='probability-first greedy + payout-floor swap + 1-leg swap refinement',
                probability_first_payout=round(_pay(pf), 3), probability_first_joint=math.exp(_lp(pf)),
                probability_first_avg_market=sum(x['market_fair_p'] for x in pf) / len(pf),
                probability_first_legs=[desc(x) for x in pf],
                sum_log_p=_lp(legs), payout=_pay(legs), anchors=a, medium=m,
                payout_floor_met=_pay(legs) >= PAYOUT_FLOOR_V21 - 1e-9, payout_floor_used=PAYOUT_FLOOR_V21, starts=tried)
    return legs, info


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


def write_outputs(out_dir, slip_id, doc, md):
    validate_slip_output(doc)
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
        lines += [f"**No slip:** {doc.get('no_slip_reason')}", '']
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
            lines.append(row_md(b) + f" replaces {b['replaces']} |")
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
    a = ap.parse_args(argv)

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

    legs, info = optimize(pool, beam_width=a.beam_width) if len({norm(x['player']) for x in pool}) >= N_LEGS else (None, dict(reason=f"only {len({norm(x['player']) for x in pool})} distinct eligible players"))
    base_doc = dict(slip_id=slip_id, date=a.date, size=16, mode='hedge', sport='mixed', cohort='held_for_review',
                    status='held_for_review', held_for_review=True, delivered=False, placed=False, placed_status='NOT placed',
                    exclude_from_grading=True, provenance_label='provenance: blend not live', selector=VERSION,
                    dry_run=bool(a.dry_run), source=f'{work} (api.dabble.com via curl default UA; ESPN; Odds API sharp consensus)',
                    built_at=stamp.isoformat(timespec='seconds'), board_fetched_at=board_fetched_at,
                    injury_report_pdf=gstats.get('injury_pdf'), gate_stats=gstats,
                    rules=dict(disagree_cap=DISAGREE_CAP, market_headroom=MARKET_HEADROOM, leak_sharp_min=LEAK_SHARP_MIN,
                               prob_floor=PROB_FLOOR, payout_floor=PAYOUT_FLOOR_V21, payout_floor_v20=PAYOUT_FLOOR, ideal_band=[IDEAL_LO, IDEAL_HI],
                               anchor_range=[ANCHOR_MIN, ANCHOR_MAX], medium_range=[MEDIUM_MIN, MEDIUM_MAX]))
    # Dec 28 2026 edge case: the >= 0.65 fill tier can hold 16+ distinct players yet no valid 16
    # under the slip constraints (1 per team per stat, per-game caps). v2.1 report: fill from
    # >= 65% first, "and only then from lower legs". Expand to all eligible legs only when the
    # current pool cannot form a valid 16; probability-first ranking still prefers the higher legs.
    if legs is None and gstats.get('fill_tier') != 'fill_any' and len({norm(x['player']) for x in cands}) >= N_LEGS:
        legs2, info2 = optimize(cands, beam_width=a.beam_width)
        if legs2 is not None:
            legs, info = legs2, info2
            pool = cands
            gstats['fill_tier_before_expansion'] = gstats.get('fill_tier')
            gstats['fill_tier'] = 'fill_any_constraint_limited'
            gstats['prob_floor_relaxed'] = True
            gstats['pool_after_floor'] = len(pool)
            gstats['pool_players'] = len({norm(x['player']) for x in pool})
            gstats['fill_expansion_reason'] = ('pool fill tier could not form a valid 16 under the slip constraints; '
                                              'expanded to all eligible legs (v2.1: fill from >= 65% first, then lower legs)')
            info['fill_expansion'] = gstats['fill_expansion_reason']
    title = f"{a.date} Dabble 16 slip v2 (HELD FOR REVIEW)"
    if legs is None:
        doc = dict(base_doc, title=title, legs=[], backups=[], no_slip_reason=info.get('reason'), optimizer=info)
        jp, mp = write_outputs(out_dir, slip_id, doc, render_md(doc))
        print(json.dumps(dict(slip_id=slip_id, no_slip=info.get('reason'), json=jp, md=mp, gate_stats={k: gstats[k] for k in ('eligible_after_gates', 'pool_after_floor', 'sharp_matched_sides', 'sides_considered')}), indent=1, default=str))
        return 2
    legs = order_legs(legs)
    backups = make_backups(legs, pool)
    backups = ensure_pick_buffer(legs, backups, list(pool) + list(cands))
    est = payout_all16(legs)
    joint, p15 = joint_probs(legs)
    an, me = mix_counts(legs)
    flags = []
    if len(backups) < 4:
        flags.append(f'PICK_BUFFER_SHORT: {len(legs) + len(backups)} eligible picks available; target is about 20')
    if est['estimate'] < PAYOUT_FLOOR_V21:
        flags.append(f"PAYOUT_BELOW_FLOOR: all-16 est {est['estimate']:.2f}x < {PAYOUT_FLOOR_V21}x; kept higher-probability legs (never swap an 80% shield for a 55% 0.8x leg)")
    elif est['estimate'] < PAYOUT_FLOOR:
        flags.append(f"payout {est['estimate']:.2f}x under the old 25x marker but >= {PAYOUT_FLOOR_V21:.0f}x")
    elif not (IDEAL_LO <= est['estimate'] <= IDEAL_HI):
        flags.append(f"payout {est['estimate']:.2f}x outside ideal {IDEAL_LO:.0f}x-{IDEAL_HI:.0f}x band")
    if not (ANCHOR_MIN <= an <= ANCHOR_MAX):
        flags.append(f'anchor count {an} outside {ANCHOR_MIN}-{ANCHOR_MAX} (board-limited or constraint-limited)')
    if not (MEDIUM_MIN <= me <= MEDIUM_MAX):
        flags.append(f'medium count {me} outside {MEDIUM_MIN}-{MEDIUM_MAX}')
    if gstats['prob_floor_relaxed']:
        flags.append(f"BELOW_PROB_FLOOR: only {gstats.get('players_market_ge_70')} players cleared market_fair_p >= 0.70; fill tier {gstats.get('fill_tier')}")
    nbelow = sum(1 for x in legs if x['market_fair_p'] < PROB_FLOOR - 1e-12)
    if nbelow:
        flags.append(f'{nbelow} legs below the 0.70 market floor (board-limited)')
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
               selection_method=('v2 probability-first beam search + swap refinement over all 0.5x-1.0x offered sides; '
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
