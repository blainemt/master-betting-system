"""BUG-015: fwpool rr_teams/_tn must match Kalshi NBA codes (NYK/GSW/SAS/NOP/UTA/WAS) to ESPN abbreviations,
and keep the NHL normalisation (NJ/SJ/LA/TB) unchanged. Offline: functions are extracted from fwpool.py by AST."""
import ast
SRC = '/workspace/master-betting/research/live_snipe/dec08_hp/fwpool.py'

def _ns(espn):
    ns = {'RRTEAM': {}, '_espn_abbr': lambda lg: espn[lg]}
    for node in ast.parse(open(SRC).read()).body:
        names = {node.name} if isinstance(node, ast.FunctionDef) else ({t.id for t in node.targets if isinstance(t, ast.Name)} if isinstance(node, ast.Assign) else set())
        if names & {'rr_teams', '_tn', '_TEAMNORM', '_NBA_KALSHI'}:
            exec(compile(ast.Module([node], []), 'fwpool', 'exec'), ns)
    return ns

def _match(ns, lg, g, team):
    return ns['_tn'](team, lg) in {ns['_tn'](t, lg) for t in ns['rr_teams'](lg, g)}

def test_nba_kalshi_codes_split_and_match():
    ns = _ns({'nba': {'CHA', 'NY', 'GS', 'DEN', 'LAL', 'UTAH', 'BKN', 'NO', 'WSH', 'IND', 'SA', 'MEM', 'CHI', 'ORL'}, 'nhl': set()})
    for g, teams in {'NYKCHA': ('NY', 'CHA'), 'DENGSW': ('DEN', 'GS'), 'UTALAL': ('UTAH', 'LAL'), 'NOPBKN': ('NO', 'BKN'),
                     'INDWAS': ('IND', 'WSH'), 'SASMEM': ('SA', 'MEM'), 'CHIORL': ('CHI', 'ORL')}.items():
        for t in teams:
            assert _match(ns, 'nba', g, t), (g, t, ns['rr_teams']('nba', g))
    assert not _match(ns, 'nba', 'NYKCHA', 'DEN')

def test_nhl_unchanged():
    ns = _ns({'nba': set(), 'nhl': {'DET', 'NJ', 'SJ', 'LA', 'SEA', 'WSH', 'UTA', 'STL', 'TB', 'BOS'}})
    assert _match(ns, 'nhl', 'DETNJ', 'NJD') and _match(ns, 'nhl', 'SJLA', 'LAK') and _match(ns, 'nhl', 'SJLA', 'SJS')
    assert _match(ns, 'nhl', 'WSHSEA', 'WSH') and _match(ns, 'nhl', 'STLUTA', 'UTA') and _match(ns, 'nhl', 'BOSTB', 'TBL')
    assert not _match(ns, 'nhl', 'DETNJ', 'TOR')
