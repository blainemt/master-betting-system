"""Parse target-date ESPN boxes and summarize date-bounded NBA history."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from models.harness import norm_name

def games(boxes):
    out = {}
    for eid, d in boxes.items():
        comp = d['header']['competitions'][0]; sc = {c['team']['abbreviation']: int(c.get('score') or 0) for c in comp['competitors']}
        g = dict(eid=eid, margin=abs(max(sc.values()) - min(sc.values())), status=(comp.get('status') or {}).get('type',{}).get('detail'), players={})
        for t in d['boxscore'].get('players', []):
            for s in t['statistics']:
                labels = s.get('labels') or []
                for a in s.get('athletes', []):
                    v = dict(zip(labels, a.get('stats') or []))
                    n = norm_name(a['athlete']['displayName']); rec = g['players'].setdefault(n, dict(team=t['team']['abbreviation'], starter=a.get('starter'), dnp=a.get('didNotPlay'), dnp_reason=a.get('reason') if a.get('didNotPlay') else None))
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

def nba_expected(name, eids_tonight, target_date):
    from models import nba
    if not hasattr(nba_expected, 'rt'):
        nba_expected.rt = nba.Runtime()
    rt = nba_expected.rt; h = rt.by.get(norm_name(name)) or []
    cutoff = datetime.fromisoformat(target_date).replace(tzinfo=ZoneInfo('America/Los_Angeles'))
    def earlier(x):
        start = datetime.fromisoformat(x.get('start') or x['date'])
        if start.tzinfo is None: start = start.replace(tzinfo=timezone.utc)
        return start < cutoff
    h = [x for x in h if x['gid'] not in eids_tonight and earlier(x)]
    if len(h) < 1: return None
    h10 = h[-10:]
    return dict(n=len(h10), emin=sum(x['minutes'] for x in h10) / len(h10), sd_min=(sum((x['minutes'] - sum(y['minutes'] for y in h10) / len(h10)) ** 2 for x in h10) / len(h10)) ** .5,
                last=[(x['date'][5:10], x['minutes']) for x in h10[-5:]], season_games=sum(1 for x in h if x['date'] >= '2026-10-01'))
