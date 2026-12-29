"""Forward soft-leg ledger. Public GETs only; no database access or execution APIs."""
import argparse
from collections import Counter, defaultdict
from datetime import date as Date, datetime
import fcntl
import json
from pathlib import Path
from urllib.request import urlopen

from models.harness import norm_name

ROOT = Path(__file__).resolve().parents[1]
STACKS = ('combo', 'combo_best_ev', 'combo_max_legs', 'combo_max_hit')


def cached_json(url, path):
    path = Path(path)
    if path.exists():
        box = json.loads(path.read_text())
        # A live cached response must not prevent a later final refresh.
        if final_box(box): return box
    with urlopen(url, timeout=25) as response:
        box = json.load(response)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(box))
    return box


def final_box(box):
    if 'gameState' in box: return box['gameState'] in ('OFF', 'FINAL')
    return bool(box.get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {}).get('completed'))


def number(value):
    try: return float(str(value).replace(',', ''))
    except (ValueError, TypeError): return None


def box_outcome(leg, box):
    """Return (actual, result), or None for unfinished/unresolved (never guess DNP)."""
    if not final_box(box): return None
    name = norm_name(leg['player']); stat = leg['stat']; floor = leg['floor']
    if leg['league'] == 'nhl':
        for team in box.get('playerByGameStats', {}).values():
            for group in team.values():
                if not isinstance(group, list): continue
                for player in group:
                    n = player.get('name', {}); n = n.get('default', '') if isinstance(n, dict) else n
                    full = ' '.join(player.get(k, {}).get('default', '') for k in ('firstName','lastName'))
                    if name not in (norm_name(n), norm_name(full)): continue
                    if player.get('toi') in ('0:00', '00:00'): return None, 'void'
                    key = {'shots_on_goal':'sog'}.get(stat, stat)
                    actual = number(player.get(key))
                    if stat == 'points': actual = (number(player.get('goals')) or 0)+(number(player.get('assists')) or 0)
                    return (actual, 'win' if actual >= floor else 'loss') if actual is not None else None
        for scratch in box.get('_explicit_scratches', []):
            if norm_name(scratch) == name: return None, 'void'
        return None
    aliases = {'points':'PTS', 'rebounds':'REB', 'assists':'AST', 'threes':'3PT',
               'receptions':'REC', 'reception_yds':'YDS', 'rush_yds':'YDS', 'pass_yds':'YDS'}
    categories = {'receptions':'receiving', 'reception_yds':'receiving', 'rush_yds':'rushing', 'pass_yds':'passing'}
    for team in box.get('boxscore', {}).get('players', []):
        for group in team.get('statistics', []):
            if leg['league']=='nfl' and group.get('name') != categories.get(stat): continue
            for player in group.get('athletes', []):
                if norm_name(player['athlete']['displayName']) != name: continue
                if player.get('didNotPlay'): return None, 'void'
                values = dict(zip(group.get('labels', []), player.get('stats', [])))
                value = values.get(aliases.get(stat, stat))
                if stat == 'threes' and value is not None: value = value.split('-')[0]
                actual = number(value)
                if actual is not None: return actual, 'win' if actual >= floor else 'loss'
    return None


def plan_legs(plan):
    from scripts.daily_plan import eligible
    built = datetime.fromisoformat(plan['generated_at']) if plan.get('generated_at') else None
    legs = {}
    groups = [('list_a_soft', plan.get('list_a_soft', []))] + [(key, (plan.get(key) or {}).get('legs', [])) for key in STACKS]
    for membership, rows in groups:
        for r in rows:
            ticker = r['ticker']
            if ticker not in legs:
                legs[ticker] = dict(r, ticker=ticker, floor=r.get('k', int(r['strike'].split('+')[0])),
                                    market=r.get('market', r.get('stat')), ask=r['yes_ask'], model_raw=r.get('model_raw'),
                                    eligible=eligible(r, built),
                                    source='plan', stack_membership=[])
            legs[ticker]['stack_membership'].append(membership)
    return list(legs.values())


def real_backfill(root, date):
    if date != '2026-10-28': return []
    graded = json.loads((root/'research/loop_runs/postmortem_wave27_2026-10-28/kalshi_legs_graded.json').read_text())
    out = []
    for stem, tag in [('soft_stack','soft_stack_$122'), ('soft_pg','soft_pg_2000x'), ('live_soft','live_soft_33x')]:
        rows = json.loads((root/f'data/real_bets/kalshi_{stem}_{date}_legs.json').read_text())
        lookup = {(g['who'], g['strike']):g for g in graded if g['tag']==tag}
        for r in rows:
            g = lookup[(r['who'],r['strike'])]
            if g['result'] not in ('win','loss','void'): continue
            stat = r['strike'].split('+ ',1)[1].lower()
            out.append(dict(date=date, ticker=r.get('ticker') or r['kalshi_ticker'], player=r['who'],
                            model=g.get('p'), model_raw=r.get('model_raw'), ask=r['yes_ask'], market=r.get('market',stat),
                            floor=int(r['strike'].split('+')[0]), floor_eligible=None, eligible=None, flags=[],
                            actual=g.get('actual'), result=g['result'], source='real_stack',
                            provenance='research/loop_runs/postmortem_wave27_2026-10-28/kalshi_legs_graded.json',
                            stack_membership=[tag]))
    return out


def append_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+') as f:
        fcntl.flock(f, fcntl.LOCK_EX); f.seek(0)
        old = [json.loads(line) for line in f if line.strip()]
        seen = {(r['date'],r['ticker']) for r in old}
        added = 0
        for r in rows:
            key = (r['date'],r['ticker'])
            if key in seen: continue
            f.write(json.dumps(r, sort_keys=True)+'\n'); old.append(r); seen.add(key); added+=1
        return old, added


def calibration(rows):
    buckets = defaultdict(list)
    for r in rows:
        if r['result'] == 'void' or r.get('model') is None: continue
        low = min(95, int(r['model']*20)*5)
        buckets[low].append(r)
    lines = ['| Model bucket | n | Mean model | Hit | Mean ask |', '|---|---:|---:|---:|---:|']
    for low, group in sorted(buckets.items()):
        n=len(group)
        lines.append(f"| {low}–{low+5}% | {n} | {sum(r['model'] for r in group)/n:.4f} | {sum(r['result']=='win' for r in group)/n:.4f} | {sum(r['ask'] for r in group)/n:.4f} |")
    return '\n'.join(lines)


def run(date, root=ROOT, fetch=cached_json):
    rows = real_backfill(root, date)
    path = root/f'research/plans/plan_{date}.json'
    if path.exists():
        for leg in plan_legs(json.loads(path.read_text())):
            league=leg['league']; event=leg['event_id']
            cache = root/f'data/raw/soft_leg_boxes/{league}_{event}.json'
            try:
                if league == 'nhl':
                    day = leg['start_utc'][:10]
                    schedule = fetch(f'https://api-web.nhle.com/v1/schedule/{day}', root/f'data/raw/soft_leg_boxes/nhl_schedule_{day}.json')
                    away, home = leg['game'].split('@')
                    aliases = {'SJ':'SJS', 'LA':'LAK', 'TB':'TBL', 'NJ':'NJD'}
                    matches = [g for d in schedule.get('gameWeek', []) for g in d.get('games', [])
                               if g['startTimeUTC'][:10]==day and g['awayTeam']['abbrev']==aliases.get(away,away)
                               and g['homeTeam']['abbrev']==aliases.get(home,home)]
                    if len(matches)!=1: continue
                    native = matches[0]['id']
                    box = fetch(f'https://api-web.nhle.com/v1/gamecenter/{native}/boxscore', cache)
                    if final_box(box):
                        roster = fetch(f'https://api-web.nhle.com/v1/gamecenter/{native}/play-by-play', root/f'data/raw/soft_leg_boxes/nhl_{native}_roster.json')
                        names = {p['playerId']:p for p in roster.get('rosterSpots', [])}
                        landing = fetch(f'https://api-web.nhle.com/v1/gamecenter/{native}/landing', root/f'data/raw/soft_leg_boxes/nhl_{native}_landing.json')
                        box['_explicit_scratches'] = []
                        for side in ('homeTeam','awayTeam'):
                            for scratch in landing.get('summary',{}).get('gameInfo',{}).get(side,{}).get('scratches',[]):
                                player = names.get(scratch.get('id'))
                                if player and player.get('teamId')==box.get(side,{}).get('id'):
                                    box['_explicit_scratches'].append(' '.join(player.get(k,{}).get('default','') for k in ('firstName','lastName')))
                        for team in box.get('playerByGameStats', {}).values():
                            for group in team.values():
                                if isinstance(group,list):
                                    for player in group:
                                        if player.get('playerId') in names:
                                            for k in ('firstName','lastName'): player[k]=names[player['playerId']].get(k,{})
                else:
                    url = f'https://site.api.espn.com/apis/site/v2/sports/{"basketball" if league=="nba" else "football"}/{league}/summary?event={event}'
                    box = fetch(url, cache)
                outcome = box_outcome(leg, box)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                print(f'Skip {leg["ticker"]}: {exc}'); continue
            if outcome is None: continue
            actual, result = outcome
            rows.append(dict(leg, date=date, actual=actual, result=result, box_cache=str(cache.relative_to(root))))
    # Merge memberships within this run before appending unique contracts.
    unique = {}
    for r in rows:
        key=r['ticker']
        if key in unique:
            unique[key]['observations'].append(dict(r))
            unique[key]['stack_membership'] = sorted(set(unique[key]['stack_membership']+r['stack_membership']))
        else: unique[key]=dict(r, observations=[dict(r)])
    ledger, added = append_rows(root/'data/iteration/soft_leg_ledger.jsonl', unique.values())
    print(f'{date}: appended {added}; ledger {len(ledger)} unique legs')
    memberships = sorted({m for r in rows for m in r['stack_membership']} | set(STACKS))
    for m in memberships:
        group=[r for r in ledger if r['date']==date and m in r['stack_membership']]
        counts=Counter(r['result'] for r in group)
        # A miss settles a stack; all other states require every planned leg.
        expected=sum(m in r['stack_membership'] for r in plan_legs(json.loads(path.read_text()))) if path.exists() else 0
        status='MISS' if counts['loss'] else 'HIT' if group and len(group)>=expected else 'PENDING/EMPTY'
        print(f'{m}: {status} {dict(counts)}')
    print(calibration(ledger))
    print(f'Unmodeled nonvoid rows: {sum(r.get("model") is None and r["result"]!="void" for r in ledger)} (excluded from buckets)')
    return ledger


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--date', required=True, type=lambda s: Date.fromisoformat(s).isoformat())
    run(parser.parse_args().date)


if __name__=='__main__': main()
