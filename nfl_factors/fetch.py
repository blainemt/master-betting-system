"""Free nflverse release downloads (same public channel nflreadr uses). Cached; manifest with sha256.
Run: python3 -m nfl_factors.fetch"""
import hashlib, json, time, urllib.request, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT/'data/raw/nfl_factors'
BASE = 'https://github.com/nflverse/nflverse-data/releases/download'

def want():
    out = []
    for y in range(2006, 2020):
        out.append((f'{BASE}/pbp/play_by_play_{y}.csv.gz', f'pbp_{y}.csv.gz'))
    for y in range(2016, 2027):
        out.append((f'{BASE}/weekly_rosters/roster_weekly_{y}.csv', f'roster_weekly_{y}.csv'))
    for y in range(2016, 2027):
        out.append((f'{BASE}/injuries/injuries_{y}.csv', f'injuries_{y}.csv'))
    for y in range(2016, 2025):
        out.append((f'{BASE}/pbp_participation/pbp_participation_{y}.csv', f'participation_{y}.csv'))
    return out

def main():
    RAW.mkdir(parents=True, exist_ok=True)
    mf = RAW/'manifest.json'
    man = json.loads(mf.read_text()) if mf.exists() else {}
    for url, name in want():
        p = RAW/name
        if p.exists() and name in man and man[name].get('status') == 200:
            continue
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'master-betting-research/1.0 (personal, nflreadr-equivalent)'})
            with urllib.request.urlopen(req, timeout=120) as r:
                b = r.read(); st = r.status
            p.write_bytes(b)
            man[name] = dict(url=url, status=st, bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), retrieved=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
        except Exception as e:
            man[name] = dict(url=url, status=getattr(e, 'code', None), error=str(e)[:200], retrieved=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
        print(name, man[name].get('status'), man[name].get('bytes'), flush=True)
        mf.write_text(json.dumps(man, indent=1))
        time.sleep(1.0)

if __name__ == '__main__':
    main()
