"""GB-228 / N-20261230-01: trace the Dec 30 Auburn 22.0-point projection. Read-only (ESPN GETs, no cache writes)."""
import json, sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import numpy as np
from research.live_snipe import game_line_model as glm
from models.sport_priors.team_scores import panel, means
arts = json.loads(glm.ARTS.read_text()); a = arts['cfb']
print('artifact', a.get('version'), 'training_cutoff', a.get('training_cutoff'), 'n_train', a.get('n_train'))
base = 'https://site.api.espn.com/apis/site/v2/sports/football/college-football'
day = '2026-12-30'
teams = {'AUB': '2', 'LOU': '97'}
hist = {}
for ab, tid in teams.items():
    for season in (2025, 2026):
        for st in (2, 3):
            try:
                d = glm._get(base + '/teams/%s/schedule?season=%d&seasontype=%d' % (tid, season, st))
            except Exception as ex:
                print('fetch fail', ab, season, st, ex); continue
            for e in d.get('events', []):
                c = e['competitions'][0]
                stt = (c.get('status') or e.get('status') or {}).get('type', {})
                if not stt.get('completed'): continue
                gday = datetime.fromisoformat(e['date'].replace('Z', '+00:00')).astimezone(ZoneInfo('America/New_York')).date().isoformat()
                if gday >= day: continue
                cs = {r['homeAway']: r for r in c['competitors']}
                rec = dict(gid=str(e['id']), date=gday, season=season, st=st, home=str(cs['home']['team']['id']), away=str(cs['away']['team']['id']),
                           home_score=glm._score(cs['home']['score']), away_score=glm._score(cs['away']['score']),
                           opp=(cs['away'] if cs['home']['team']['id'] == tid else cs['home'])['team'].get('abbreviation'))
                hist.setdefault(rec['gid'], rec)
for ab, tid in teams.items():
    rows = sorted([h for h in hist.values() if tid in (h['home'], h['away']) and h['st'] == 2], key=lambda h: h['date'])
    cur = [h for h in rows if h['season'] == 2026]
    sc = [h['home_score'] if h['home'] == tid else h['away_score'] for h in cur]
    al = [h['away_score'] if h['home'] == tid else h['home_score'] for h in cur]
    print(ab, '2026 reg-season games', len(cur), 'avg scored %.1f allowed %.1f' % (np.mean(sc), np.mean(al)) if cur else '')
    print('   ', [(h['date'], h['opp'], s, x) for h, s, x in zip(cur, sc, al)])
hs = [dict(h) for h in hist.values() if h['st'] == 2]
target = dict(gid='T', date=day, season=2026, home='2', away='97', home_score=None, away_score=None)
row = next(r for r in panel(hs + [target], 'cfb') if r['gid'] == 'T')
names = ['home_scored', 'home_allowed', 'home_rest', 'home_n', 'away_scored', 'away_allowed', 'away_rest', 'away_n']
x = np.array(row['x']); z = (x - np.array(a['center'])) / np.array(a['scale'])
coef = np.array(a['coef'])
mu = means(row, a)
print('projection home(AUB)=%.2f away(LOU)=%.2f; intercepts %.2f/%.2f' % (mu[0], mu[1], coef[0][0], coef[0][1]))
for n, xv, zv, c in zip(names, x, z, coef[1:]):
    print('  %-13s x=%7.2f z=%6.2f contrib_home=%6.2f contrib_away=%6.2f' % (n, xv, zv, zv * c[0], zv * c[1]))
