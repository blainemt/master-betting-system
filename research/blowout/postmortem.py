"""Fetch only ESPN scores/boxes through recorder robots/backoff transport."""
import json
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from recorder.http import Client
from recorder.storage import connect
from recorder.sources import Sources

ROOT = Path(__file__).resolve().parents[2]
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s).lower() if c.isalnum())
def run():
    at = datetime.now(timezone.utc)
    c = connect()
    source = Sources(c, Client(limit=10, backoff=c), at, 'blowout-postmortem')
    base = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
    games, errors = {}, []
    try:
        board = source.get('ESPN scoreboard', 'nba', base+'scoreboard?dates=20261021')
        for e in board.get('events', []):
            comp = e['competitions'][0]
            sides = {v['homeAway']:v for v in comp['competitors']}
            game = sides['away']['team']['displayName']+' @ '+sides['home']['team']['displayName']
            if game not in {x['game'] for x in json.loads((ROOT/'data/real_bets/kalshi_combo_2026-10-21_legs.json').read_text())}: continue
            status = comp.get('status', e.get('status', {})).get('type', {})
            scores = {k:v.get('score') for k,v in sides.items()}
            margin = abs(float(scores['home'])-float(scores['away'])) if all(v is not None for v in scores.values()) else None
            g = dict(event_id=e['id'], status=status.get('description'), final=status.get('completed', False), margin=margin, scores=scores, players={}, source=base+'summary?event='+e['id'])
            try:
                box = source.get('ESPN boxscore', 'nba', g['source'])
                for team in box.get('boxscore', {}).get('players', []):
                    for group in team.get('statistics', []):
                        for a in group.get('athletes', []):
                            vals = dict(zip(group.get('keys') or group.get('labels', []), a.get('stats', [])))
                            g['players'][norm(a['athlete']['displayName'])] = vals
            except Exception as exc: errors.append(type(exc).__name__+' fetching box '+e['id'])
            games[game] = g
    except Exception as exc: errors.append(type(exc).__name__+' fetching scoreboard')
    c.commit(); c.close()
    rows=[]
    keys={'Rebounds':('rebounds','REB'), 'Assists':('assists','AST'), 'Threes':('threePointFieldGoalsMade-threePointFieldGoalsAttempted','3PT'), 'Points':('points','PTS')}
    for leg in json.loads((ROOT/'data/real_bets/kalshi_combo_2026-10-21_legs.json').read_text()):
        line, stat = leg['strike'].split('+ '); g=games.get(leg['game'], {}); v=g.get('players', {}).get(norm(leg['who']), {})
        actual=next((v[k] for k in keys[stat] if k in v), None)
        try: actual=float(str(actual).split('-')[0]) if actual is not None else None
        except ValueError: actual=None
        minutes=v.get('minutes', v.get('MIN'))
        result=('hit' if actual>=int(line) else 'miss') if g.get('final') and actual is not None else 'pending'
        rows.append(dict(player=leg['who'],stat=stat,line=int(line),actual=actual,minutes=minutes,result=result,game=leg['game'],margin=g.get('margin'),status=g.get('status','unavailable'),final=g.get('final',False)))
    out=dict(as_of=at.isoformat(),errors=errors,games=games,legs=rows)
    dest=ROOT/'research/blowout/postmortem_2026-10-21'
    dest.with_suffix('.json').write_text(json.dumps(out,indent=2))
    lines=['# Kalshi combo postmortem · 2026-10-21','',f'As of {at.isoformat()}. ESPN scoreboard and summary via recorder robots/backoff helper. Nonfinal or unavailable legs remain pending. Missing players are not inferred to be DNPs. Margin is absolute home/away score difference.','',*errors,'','| Player | Stat | Line (at least) | Actual | Minutes | Result | Game | Margin | Status |','|---|---|---|---|---|---|---|---|---|']
    lines += ['| '+' | '.join(str(r[k]) if r[k] is not None else 'unknown' for k in ('player','stat','line','actual','minutes','result','game','margin','status'))+' |' for r in rows]
    dest.with_suffix('.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(legs=len(rows),results={k:sum(r['result']==k for r in rows) for k in ('hit','miss','pending')},errors=errors)))
if __name__=='__main__': run()
