import json, glob, os, re, sys
sys.path.insert(0, '/workspace/master-betting')
from models.harness import norm_name
HERE = os.path.dirname(os.path.abspath(__file__))
NBA = {'MIN': 'min', 'PTS': 'points', 'REB': 'rebounds', 'AST': 'assists', '3PT': 'threes'}

def games():
    out = {}
    for fp in glob.glob(os.path.join(HERE, 'box', '*.json')):
        d = json.load(open(fp)); eid = os.path.basename(fp)[:-5]
        comp = d['header']['competitions'][0]; sc = {c['team']['abbreviation']: int(c.get('score') or 0) for c in comp['competitors']}
        g = dict(eid=eid, margin=abs(max(sc.values()) - min(sc.values())), status=comp['status']['type']['detail'], players={})
        for t in d['boxscore'].get('players', []):
            for s in t['statistics']:
                labels = s.get('labels') or []
                for a in s.get('athletes', []):
                    v = dict(zip(labels, a.get('stats') or []))
                    n = norm_name(a['athlete']['displayName']); rec = g['players'].setdefault(n, dict(team=t['team']['abbreviation'], starter=a.get('starter'), dnp=a.get('didNotPlay')))
                    if 'MIN' in v:
                        try: rec['min'] = float(v['MIN'])
                        except: rec['min'] = 0.0
                        rec['points'] = float(v.get('PTS') or 0); rec['rebounds'] = float(v.get('REB') or 0); rec['assists'] = float(v.get('AST') or 0)
                        rec['threes'] = float((v.get('3PT') or '0-0').split('-')[0] or 0); rec['to'] = v.get('TO')
                    if 'TOI' in v:
                        m, s_ = (v['TOI'] or '0:0').split(':'); rec['toi'] = int(m) + int(s_) / 60
                        rec['shots_on_goal'] = float(v.get('SOG') or v.get('S') or 0); rec['goals'] = float(v.get('G') or 0); rec['assists_h'] = float(v.get('A') or 0)
                        rec['ppToi'] = v.get('PPTOI')
        out[eid] = g
    return out

def nba_expected(name, eids_tonight):
    from models import nba
    if not hasattr(nba_expected, 'rt'):
        nba_expected.rt = nba.Runtime()
    rt = nba_expected.rt; h = rt.by.get(norm_name(name)) or []
    h = [x for x in h if x['gid'] not in eids_tonight and x['date'] < '2026-10-29T23']
    if len(h) < 1: return None
    h10 = h[-10:]
    return dict(n=len(h10), emin=sum(x['minutes'] for x in h10) / len(h10), sd_min=(sum((x['minutes'] - sum(y['minutes'] for y in h10) / len(h10)) ** 2 for x in h10) / len(h10)) ** .5,
                last=[(x['date'][5:10], x['minutes']) for x in h10[-5:]], season_games=sum(1 for x in h if x['date'] >= '2026-10-01'))
