"""Historical NBA official injury reports (ak-static.cms.nba.com/referee/injury/, robots: allowed, Crawl-Delay 1) -> P(play | status).
One report per game day at 5 PM ET (two filename conventions). Cached under data/raw/nba_injury_pdf/. Polite: >=1.2 s between requests."""
import json, re, subprocess, sys, time, urllib.request
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/raw/nba_injury_pdf'
SEASONS = [('2024-10-22', '2025-04-13'), ('2025-10-21', '2026-04-12')]
STATUSES = ('Out', 'Doubtful', 'Questionable', 'Probable', 'Available')


def fetch_all():
    RAW.mkdir(parents=True, exist_ok=True)
    for a, b in SEASONS:
        d = date.fromisoformat(a)
        while d <= date.fromisoformat(b):
            fp = RAW / f'{d}.pdf'; miss = RAW / f'{d}.missing'
            if not fp.exists() and not miss.exists():
                got = False
                for name in (f'{d}_05_00PM', f'{d}_05PM'):
                    url = f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{name}.pdf'
                    time.sleep(1.2)
                    try:
                        body = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'master-betting research (personal)'}), timeout=30).read()
                        if body[:4] == b'%PDF': fp.write_bytes(body); got = True; break
                    except Exception:
                        pass
                if not got: miss.write_text('')
            d += timedelta(days=1)


def parse(fp):
    text = subprocess.run(['pdftotext', '-layout', str(fp), '-'], capture_output=True, text=True, timeout=60).stdout
    rows = []; team = ''
    for line in text.splitlines():
        f = re.split(r'\s{2,}', line.strip())
        idx = next((i for i, x in enumerate(f) if x in STATUSES), None)
        if idx is None or idx < 1: continue
        player = f[idx - 1]
        if idx >= 2: team = f[idx - 2]
        if ',' not in player: continue
        last, first = player.split(',', 1)
        rows.append(dict(date=fp.stem, team=team, player=(first.strip() + ' ' + last.strip()), status=f[idx], reason=' '.join(f[idx + 1:])))
    return rows


def _box_games():
    """(ET date, team displayName) -> set of normalized names with minutes > 0 (ESPN box, data/raw/nba_v2/box + nba_box)."""
    sys.path.insert(0, str(ROOT))
    from odds_hist.eval import norm, local_date
    games, seen = {}, set()
    for folder in ('nba_v2/box', 'nba_box'):
        for path in sorted((ROOT / 'data/raw' / folder).glob('*.json')):
            d = json.loads(path.read_text()); gid = str(d['id'])
            if gid in seen or not d.get('date'): continue
            seen.add(gid); day = local_date(d['date'])
            for team in d.get('players', []):
                tn = (team.get('team') or {}).get('displayName'); played = set()
                for st in team.get('statistics', [])[:1]:
                    for a in st.get('athletes', []):
                        v = dict(zip(st.get('keys', []), a.get('stats', [])))
                        mins = str(v.get('minutes', '0') or '0').split(':')[0]
                        if not a.get('didNotPlay') and mins.replace('.', '').isdigit() and float(mins) > 0:
                            played.add(norm(a.get('athlete', {}).get('displayName', '')))
                if tn: games[(day, tn)] = played
    return games, norm


def play_table():
    """5 PM ET official-report status vs appearing (minutes > 0) in that night's ESPN box; only teams whose game is in the box cache."""
    games, norm = _box_games()
    rows = {}
    for fp in sorted(RAW.glob('*.pdf')):
        for r in parse(fp):
            g = games.get((r['date'], r['team']))
            if g is None: continue
            r['played'] = int(norm(r['player']) in g); r['g_league'] = 'G League' in r['reason']
            rows[(r['date'], norm(r['player']))] = r
    rows = list(rows.values())
    out = {}
    for s in STATUSES:
        for tag, z in ((s, [r for r in rows if r['status'] == s and not r['g_league']]), (s + ' (G League)', [r for r in rows if r['status'] == s and r['g_league']])):
            if z: out[tag] = dict(n=len(z), played=sum(r['played'] for r in z), p_play=round(sum(r['played'] for r in z) / len(z), 4),
                                  by_season={k: dict(n=len(v), p_play=round(sum(r['played'] for r in v) / len(v), 4)) for k in ('2024-25', '2025-26')
                                             for v in [[r for r in z if (r['date'] < '2025-07-01') == (k == '2024-25')]] if v})
    return dict(table=out, reports=len(list(RAW.glob('*.pdf'))), missing=len(list(RAW.glob('*.missing'))), rows=len(rows),
                source='NBA official injury report PDFs (ak-static.cms.nba.com/referee/injury/), 5 PM ET; ESPN box scores',
                note='Injury statuses exclude G League/two-way assignments (separate rows). Name matching is normalized full name; a small mismatch rate biases p_play down slightly.')


if __name__ == '__main__':
    if 'fetch' in sys.argv: fetch_all()
    res = play_table(); (ROOT / 'data/engine/play_prob.json').write_text(json.dumps(res, indent=1)); print(json.dumps(res['table'], indent=1), res['reports'], res['missing'])
