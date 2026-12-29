"""Polite, resumable fetch of NHL gamecenter right-rail (officials, head coaches,
scratches, team game stats) for every cached regular-season game.
api-web.nhle.com robots.txt allows '/'; >=0.6 s between requests; honest UA.
Stores trimmed gzip JSON under data/raw/nhl_rightrail/<gameId>.json.gz.
Usage: python3 -m models.nhl_situ.fetch [--limit N]"""
import glob, gzip, json, os, sys, time, urllib.request, urllib.error
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'raw')
UA = {'User-Agent': 'master-betting-research/0.2 (personal analytics; polite)'}
GAP = 0.6
_last = [0.0]

def get(url, tries=5):
    for k in range(tries):
        wait = _last[0] + GAP - time.time()
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            if e.code == 403: raise SystemExit('403 from NHL API: stopping (no evasion)')
            time.sleep(min(300, 10 * 2 ** k) if e.code in (429, 500, 502, 503, 504) else 2)
        except Exception:
            time.sleep(3 * (k + 1))
    return None

def game_ids():
    return sorted(os.path.basename(p)[:10] for p in glob.glob(os.path.join(ROOT, 'nhl_pbp', '*.json.gz')))

def fetch(gid):
    fp = os.path.join(ROOT, 'nhl_rightrail', gid + '.json.gz')
    if os.path.exists(fp): return 'cached'
    d = get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/right-rail')
    if not d: return 'skip'
    keep = {k: d.get(k) for k in ('gameInfo', 'teamGameStats', 'linescore', 'shotsByPeriod', 'seasonSeries')}
    keep['fetched_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    tmp = fp + '.tmp'
    with gzip.open(tmp, 'wt') as f: json.dump(keep, f)
    os.replace(tmp, fp); return 'ok'

if __name__ == '__main__':
    from collections import Counter
    limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else None
    ids = game_ids()[:limit]; c = Counter()
    for i, g in enumerate(ids):
        c[fetch(g)] += 1
        if i % 250 == 0: print(i, len(ids), dict(c), flush=True)
    print('done', dict(c), flush=True)
