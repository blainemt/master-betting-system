"""Team-label helpers for CLA-762 pass 2b (replaces the first-3-letters rule in pair_coupling)."""

NHL = {"ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM", "FLA", "LA", "LAK", "MIN", "MTL",
       "NJ", "NJD", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT", "SEA", "SJ", "SJS", "STL", "TB", "TBL", "TOR", "UTA",
       "VAN", "VGK", "WPG", "WSH"}
NBA = {"ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GSW", "HOU", "IND", "LAC", "LAL", "MEM", "MIA",
       "MIL", "MIN", "NOP", "NYK", "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SAS", "TOR", "UTA", "WAS"}
NFL = {"ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU", "IND", "JAC", "KC",
       "LAC", "LAR", "LV", "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS"}
KNOWN = NHL | NBA | NFL


def split_game(tok, ents):
    """'26DEC20NJTB' + entity list -> ('NJ', 'TB'): the split of the team string that covers the most
    entities by prefix, ties broken by known NHL codes."""
    teams = tok[7:]
    best = None
    for i in range(2, len(teams) - 1):
        a, h = teams[:i], teams[i:]
        cov = sum(1 for e in ents if e.startswith(a) or e.startswith(h))
        score = (cov, (a in KNOWN) + (h in KNOWN), -abs(len(a) - len(h)))
        if best is None or score > best[0]:
            best = (score, a, h)
    return (best[1], best[2]) if best else (None, None)


def team_of(e, a, h):
    if a is None:
        return None
    ma, mh = e.startswith(a), e.startswith(h)
    if ma and mh:
        return a if len(a) >= len(h) else h
    return a if ma else (h if mh else None)
