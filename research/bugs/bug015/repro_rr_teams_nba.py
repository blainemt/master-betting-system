"""BUG-015 repro (read-only, public GETs): fwpool.rr_teams splits the Kalshi game code with ESPN abbreviations.
NBA Kalshi codes use NYK/GSW/SAS/NOP/UTA/WAS, ESPN uses NY/GS/SA/NO/UTAH/WSH, so those games get no teams -> rr_p None."""
import ast, json, sys, urllib.request
SRC = open('/workspace/master-betting/research/live_snipe/dec08_hp/fwpool.py').read()
tree = ast.parse(SRC)
want = {'rr_teams', '_tn', '_TEAMNORM', '_NBA_KALSHI'}
ns = {'RRTEAM': {}}
for node in tree.body:
    names = set()
    if isinstance(node, ast.FunctionDef): names = {node.name}
    elif isinstance(node, ast.Assign): names = {t.id for t in node.targets if isinstance(t, ast.Name)}
    if names & want: exec(compile(ast.Module([node], []), 'fwpool', 'exec'), ns)
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20))
date = sys.argv[1] if len(sys.argv) > 1 else '20261210'
A = set(); esp = []
for e in J(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date}')['events']:
    ab = [x['team']['abbreviation'].upper() for x in e['competitions'][0]['competitors']]; A |= set(ab); esp.append(ab)
ns['_espn_abbr'] = lambda lg: A
tok = '26' + 'JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC'[(int(date[4:6]) - 1) * 3:int(date[4:6]) * 3] + date[6:]
codes = sorted({e['event_ticker'].split('-')[1][len(tok):] for e in J('https://api.elections.kalshi.com/trade-api/v2/events?series_ticker=KXNBAGAME&limit=200&status=open')['events'] if e['event_ticker'].split('-')[1].startswith(tok)})
miss = 0
for g in codes:
    t = ns['rr_teams']('nba', g)
    # does a player listed under each ESPN abbr match?
    ok = [ab for pair in esp for ab in pair if (ns['_tn'](ab, 'nba') if ns['_tn'].__code__.co_argcount > 1 else ns['_tn'](ab)) in {(ns['_tn'](x, 'nba') if ns['_tn'].__code__.co_argcount > 1 else ns['_tn'](x)) for x in t}]
    if len(ok) < 2: miss += 1
    print(g, 'rr_teams=', t, 'ESPN-team players matched:', ok)
print('games', len(codes), 'games with a team unmatched', miss)
sys.exit(1 if miss else 0)
