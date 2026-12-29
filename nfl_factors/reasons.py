"""Descriptive pick reasons (for/against) from nfl_situ features. None survived testing: label 'context, unproven'.
Usage: reasons_for_game(row_dict, side) where row is a games_table row (nfl_factors.games.build())."""
LABEL = 'context, unproven (nfl_situ 2026-10-21: 0/207 survivors)'
def reasons_for_game(g, side='home'):
    s, o = ('h', 'a') if side == 'home' else ('a', 'h'); out = []
    def add(cond, txt, pro):
        if cond: out.append(dict(text=txt, direction='neutral' if pro is None else 'for' if pro else 'against', label=LABEL))
    add(g.get(f'{s}_short') == 1, 'Short week (rest ≤5 days)', False)
    add(g.get(f'{o}_short') == 1, 'Opponent on a short week', True)
    add(g.get(f'{s}_bye') == 1, 'Coming off a bye', True)
    add(side == 'away' and (g.get('a_body_clock') or 99) <= 10.5, 'West-coast team in a 1 p.m. ET game (body clock ~10 a.m.)', False)
    add(abs(g.get(f'{s}_tz_shift') or 0) >= 2, f"Crossing {abs(g.get(f'{s}_tz_shift') or 0):.0f} time zones", False)
    add(g.get('altitude') == 1 and side == 'away', 'Playing at altitude (Denver)', False)
    add((g.get(f'{s}_inj_ol') or 0) >= 2, f"{g.get(f'{s}_inj_ol'):.0f} OL starters out/doubtful", False)
    add((g.get(f'{o}_inj_db') or 0) >= 2, f"Opponent missing {g.get(f'{o}_inj_db'):.0f} DB starters", True)
    add(g.get(f'{s}_qb_change') == 1, 'Starting QB changed from last game', False)
    add((g.get(f'{s}_go4') or 0) - (g.get(f'{o}_go4') or 0) > 0.2, 'Much more aggressive on 4th down than opponent', True)
    add((g.get('wind_x') or 0) >= 15, f"Wind {g.get('wind_x'):.0f} mph (forecast needed; realized-wind proxy)", None)
    return out
