"""Polite, cached ESPN public-API fetcher for NBA situational factors.

Single worker, >=1.1 s between requests. 403 -> stop for 6h (we just stop the run);
429 -> stop for 1h. robots.txt on site.api.espn.com / sports.core.api.espn.com returns
4xx (project policy: a 4xx robots response is treated as allowed). Never spoofs headers.

Fetches:
  athletes: sports.core.api.espn.com athlete bio (height, weight, DOB, debut) per player id
  summary:  site.api.espn.com summary?event= for 2025-26 games missing a cached summary,
            stored SLIM (plays/officials/broadcasts/injuries only) to save disk.
Run: python3 -m models.nba_situ.fetch [athletes|summary]
"""
import json, sys, time, glob, os, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'data/nba_factors'  # outside data/raw: edge_lab fingerprints every data/raw file
UA = {'User-Agent': 'nba-prop-research/2.0'}
GAP = 1.1


class Backoff(Exception):
    pass


def get(url):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 403: raise Backoff('403: back off 6h')
        if e.code == 429: raise Backoff('429: back off 1h')
        if e.code == 404: return None
        raise


def player_ids():
    ids = set()
    for f in glob.glob(str(ROOT/'data/raw/nba_v2/box/*.json')) + glob.glob(str(ROOT/'data/raw/nba_box/*.json')):
        d = json.loads(Path(f).read_text())
        for t in d.get('players', []):
            for s in t.get('statistics', [])[:1]:
                for a in s.get('athletes', []):
                    i = a.get('athlete', {}).get('id')
                    if i: ids.add(str(i))
    return sorted(ids)


def slim(obj):
    comp = obj.get('header', {}).get('competitions', [{}])[0]
    plays = [dict(p=p.get('period', {}).get('number'), c=p.get('clock', {}).get('displayValue'),
                  t=p.get('type', {}).get('text'), x=p.get('text'), h=p.get('homeScore'), a=p.get('awayScore'),
                  tm=(p.get('team') or {}).get('id'), ath=[q.get('athlete', {}).get('id') for q in p.get('participants', [])])
             for p in obj.get('plays', [])]
    return dict(id=comp.get('id'), date=comp.get('date'), broadcasts=comp.get('broadcasts'),
                competitors=[dict(id=c.get('id'), abbr=c.get('team', {}).get('abbreviation'), homeAway=c.get('homeAway'),
                                  score=c.get('score'), linescores=c.get('linescores')) for c in comp.get('competitors', [])],
                officials=obj.get('gameInfo', {}).get('officials'), venue=obj.get('gameInfo', {}).get('venue'),
                attendance=obj.get('gameInfo', {}).get('attendance'), injuries=obj.get('injuries'), plays=plays)


def run(kind):
    if kind == 'athletes':
        todo = [(i, f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/athletes/{i}', OUT/'athletes'/f'{i}.json') for i in player_ids()]
    else:
        have = {Path(f).stem for f in glob.glob(str(ROOT/'data/raw/nba_v2/summary/*.json'))}
        todo = [(Path(f).stem, f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={Path(f).stem}', OUT/'summary_slim'/f'{Path(f).stem}.json')
                for f in sorted(glob.glob(str(ROOT/'data/raw/nba_box/*.json'))) if Path(f).stem not in have]
    todo = [t for t in todo if not t[2].exists()]
    print(kind, 'todo', len(todo), flush=True)
    done = 0
    for i, url, path in todo:
        t0 = time.time()
        try:
            obj = get(url)
        except Backoff as e:
            print('STOP', e, flush=True); return 2
        except Exception as e:
            print('err', i, e, flush=True); time.sleep(5); continue
        if obj is not None:
            if kind == 'athletes':
                obj = {k: obj.get(k) for k in ('id', 'displayName', 'height', 'weight', 'dateOfBirth', 'debutYear', 'experience', 'position', 'draft')}
            else:
                obj = slim(obj)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(obj)); tmp.replace(path)
        done += 1
        if done % 100 == 0: print(kind, done, flush=True)
        time.sleep(max(0, GAP - (time.time() - t0)))
    print(kind, 'complete', done, flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(run(sys.argv[1] if len(sys.argv) > 1 else 'athletes'))
