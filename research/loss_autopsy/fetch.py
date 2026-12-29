"""Public box-score / game-log fetch with an on-disk cache (research/loss_autopsy/cache).
Read-only GETs to ESPN public site API and api-web.nhle.com. No auth, no live DBs.
Local read-only fallbacks: data/raw/nhl_box/<id>.json, research/dabble_tracking/evidence/nba_<id>.json."""
import json, os, re, time, urllib.request, hashlib
ROOT = '/workspace/master-betting/'
CACHE = ROOT + 'research/loss_autopsy/cache/'
os.makedirs(CACHE, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (loss-autopsy research; read-only)'}

def get(url, ttl_ok=True, tries=4):
    fn = CACHE + hashlib.sha1(url.encode()).hexdigest()[:20] + '.json'
    if ttl_ok and os.path.exists(fn):
        try:
            return json.load(open(fn))
        except Exception:
            pass
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(fn, 'w'))
            time.sleep(0.15)
            return d
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    print('FETCH FAIL', url, last)
    return None

ESPN = 'https://site.api.espn.com/apis/site/v2/sports/'
SPORT_PATH = {'nba': 'basketball/nba', 'cbb': 'basketball/mens-college-basketball', 'nfl': 'football/nfl'}

def espn_scoreboard(sport, ymd):
    extra = '&groups=50&limit=400' if sport == 'cbb' else ''
    return get(f"{ESPN}{SPORT_PATH[sport]}/scoreboard?dates={ymd}{extra}")

def espn_summary(sport, eid):
    if sport == 'nba':
        loc = ROOT + f'research/dabble_tracking/evidence/nba_{eid}.json'
        if os.path.exists(loc):
            try:
                d = json.load(open(loc))
                if 'boxscore' in d:
                    return d
            except Exception:
                pass
    return get(f"{ESPN}{SPORT_PATH[sport]}/summary?event={eid}")

def nhl_score(date):
    return get(f"https://api-web.nhle.com/v1/score/{date}")

def nhl_box(gid):
    loc = ROOT + f'data/raw/nhl_box/{gid}.json'
    if os.path.exists(loc):
        try:
            d = json.load(open(loc))
            pg = d.get('playerByGameStats') or {}
            if d.get('gameState') in ('OFF', 'FINAL') and pg.get('homeTeam', {}).get('forwards') and pg.get('awayTeam', {}).get('forwards'):
                return d
        except Exception:
            pass
    return get(f"https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore")

def nhl_gamelog(pid, season='20262027'):
    return get(f"https://api-web.nhle.com/v1/player/{pid}/game-log/{season}/2")

def nba_gamelog(aid):
    return get(f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{aid}/gamelog")
