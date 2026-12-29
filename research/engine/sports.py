"""Vectorized sport processes. These are challengers, never certified forecasts.

NBA/NCAAB: possession score process and NB player proposals reconciled to score.
NHL: shared shot environment, goalie conversion, skater goals/assists and OT.
NFL/CFB: shared drives with 3/6/7/8-point scores and conserved receiving yards.
"""
import numpy as np


def positive(rng, mean, cv, size):
    if cv == 0:
        return np.full(size, mean, dtype=float)
    sigma = np.sqrt(np.log1p(cv*cv))
    return mean * np.exp(rng.normal(-.5*sigma*sigma, sigma, size))


def nb(rng, mean, dispersion=18.):
    return rng.poisson(rng.gamma(dispersion, np.maximum(mean, 0)/dispersion))


def allocate(rng, budget, weights):
    """Vectorized multinomial with row-specific counts; exact integer conservation."""
    weights = np.maximum(np.asarray(weights, float), 0)
    remaining = np.asarray(budget, int).copy()
    out = np.zeros(weights.shape, dtype=np.int32)
    total = weights.sum(1)
    if np.any((total == 0) & (remaining > 0)):
        raise ValueError('positive budget requires a residual recipient')
    for j in range(weights.shape[1]-1):
        p = np.divide(weights[:, j], total, out=np.zeros(len(total)), where=total > 0)
        out[:, j] = rng.binomial(remaining, np.clip(p, 0, 1))
        remaining -= out[:, j]
        total = np.maximum(0, total-weights[:, j])
    out[:, -1] = remaining
    return out


def roster(game, team, n, rng, script, budget, cap):
    players = [p for p in game.players if p.team == team and p.position != 'G'] if game.sport == 'nhl' else [p for p in game.players if p.team == team]
    # A named residual makes incomplete rotations explicit, never uses target participation.
    ids = [p.player_id for p in players] + ['__other__:'+team]
    mins = np.zeros((n, len(ids)))
    active = {}
    for i, p in enumerate(players):
        active[p.player_id] = rng.random(n) < p.play_probability
        # Role uncertainty is a parameter draw, followed by game-specific minutes noise.
        role = positive(rng, max(p.opportunity, .01), .08, n)
        value = rng.normal(role, p.opportunity_sd, n)
        if game.sport in ('nba', 'ncaab'):
            value -= script * (5. if p.starter else -2.)
        mins[:, i] = np.clip(value, 0, cap) * active[p.player_id]
    mins[:, -1] = max(budget-sum(p.opportunity*p.play_probability for p in players), budget*.06)
    # Capped proportional allocation, with all excess going to the residual roster.
    if game.sport in ('nba', 'ncaab', 'nhl'):
        real = mins[:, :-1]
        scale = np.minimum(1., budget/np.maximum(real.sum(1), 1))
        real *= scale[:, None]
        mins[:, -1] = budget-real.sum(1)
    return players, ids, mins, active


def weights(players, mins, stat, rng, default_rate, n, parameter=True):
    w = np.zeros(mins.shape)
    for j, p in enumerate(players):
        rate = positive(rng, p.rates.get(stat, 0.), p.rate_cv if parameter else 0, n)
        w[:, j] = mins[:, j]*rate
    w[:, -1] = mins[:, -1]*default_rate
    return w


def basketball_scores(game, n, rng, parameter=True):
    cv = game.pace_cv if parameter else 0.
    pace = positive(rng, game.pace, cv, n)
    rating = rng.normal(0, game.rating_sd if parameter else 0, (n, 2))
    if 'score_law' in game.context:
        from .scorelaw import draw_scores
        scores = draw_scores(game.context['score_law'],n,rng)
        tied = np.zeros(n,dtype=bool)  # score law already models the final, including OT
    else:
        scores = np.maximum(0, np.rint((np.array([game.home_mean, game.away_mean])+rating)*pace[:, None]/game.pace
                                     + rng.normal(0, game.score_sd, (n, 2)))).astype(np.int32)
        # Overtime, shared extra possessions; no tied basketball final.
        tied = scores[:, 0] == scores[:, 1]
        ot = rng.poisson(9 if game.sport == 'nba' else 7, (n, 2)) * tied[:, None]
        scores += ot
        tied_again = scores[:, 0] == scores[:, 1]
        winner = rng.integers(0, 2, n)
        scores[np.arange(n), winner] += tied_again
    return scores, pace, rating, tied


def basketball(game, n, rng, parameter=True):
    scores, pace, rating, tied = basketball_scores(game,n,rng,parameter)
    outputs, active, opportunities, residual = {}, {}, {}, {}
    duration = 48 if game.sport == 'nba' else 40
    script = np.clip((abs(scores[:, 0]-scores[:, 1])-15)/20, 0, 1)
    for k, team in enumerate((game.home, game.away)):
        players, ids, mins, aa = roster(game, team, n, rng, script, 5*duration, duration)
        # NB proposals preserve extra-Poisson variation; reconciliation conserves points.
        w = weights(players, mins, 'points', rng, .46, n, parameter)
        proposals = np.column_stack([nb(rng, w[:, j], p.dispersion) for j, p in enumerate(players)]
                                    + [nb(rng, w[:, -1], 40)])
        proposals[:, -1] += 1
        # Integer score reconciliation without an additional multinomial variance layer.
        exact = proposals / proposals.sum(1)[:, None] * scores[:, k, None]
        pts = np.floor(exact).astype(np.int32)
        remainder = scores[:, k]-pts.sum(1)
        order = np.argsort(-(exact-pts), axis=1)
        for j in range(pts.shape[1]):
            pts[np.arange(n), order[:, j]] += remainder > j
        three_w = weights(players, mins, 'threes', rng, .05, n, parameter)
        threes = np.minimum(nb(rng, three_w, 25), pts//3)
        twos = (pts-3*threes)//2
        free_throws = pts-3*threes-2*twos
        fg = (twos+threes).sum(1)
        ast_w = weights(players, mins, 'assists', rng, .11, n, parameter)
        ast = allocate(rng, np.minimum(nb(rng, ast_w.sum(1), 45), fg), ast_w+1e-12*(mins>0))
        reb_w = weights(players, mins, 'rebounds', rng, .18, n, parameter)
        rebounds = allocate(rng, nb(rng, reb_w.sum(1)*pace/game.pace, 80), reb_w+1e-12*(mins>0))
        stats = dict(points=pts, threes=threes, rebounds=rebounds, assists=ast,
                     twos=twos, free_throws=free_throws, pra=pts+rebounds+ast,
                     points_rebounds=pts+rebounds, points_assists=pts+ast, rebounds_assists=rebounds+ast)
        for stat, rate in [('steals', .025), ('blocks', .02), ('turnovers', .055)]:
            stats[stat] = nb(rng, weights(players, mins, stat, rng, rate, n, parameter))
        for j, pid in enumerate(ids):
            outputs[pid] = {s: v[:, j] for s, v in stats.items()}
            opportunities[pid] = mins[:, j]
        active.update(aa)
        residual[team] = ids[-1]
    return scores, outputs, active, opportunities, dict(pace=pace, rating=rating, residual=residual, overtime=tied)


def hockey(game, n, rng, parameter=True):
    pace = positive(rng, 1., game.pace_cv if parameter else 0, n)
    scores = np.zeros((n, 2), dtype=np.int32)
    outputs, active, opportunities, residual = {}, {}, {}, {}
    goalies = {}
    for k, team in enumerate((game.home, game.away)):
        players, ids, toi, aa = roster(game, team, n, rng, np.zeros(n), 300., 60.)
        w = weights(players, toi, 'sog', rng, .10, n, parameter)
        expected = game.context.get(team+'_shots', 30.)
        w *= expected/np.maximum(w.sum(1), .01)[:, None] * pace[:, None]
        shots = np.column_stack([nb(rng, w[:, j], p.dispersion) for j, p in enumerate(players)]
                                + [nb(rng, w[:, -1], 30)])
        # Goalie adjustment is explicit and independent of all market prices.
        opponent = game.away if k == 0 else game.home
        adjustment = game.context.get(opponent+'_goalie_multiplier', 1.)
        mean = (game.home_mean if k == 0 else game.away_mean)*adjustment
        attack_cv = np.hypot(.10, game.rating_sd/max(mean,.2))
        conversion = positive(rng, mean/expected, attack_cv if parameter else 0, n)
        goals = rng.binomial(shots, np.clip(conversion[:, None], 0, .5))
        scores[:, k] = goals.sum(1)
        for j, pid in enumerate(ids):
            outputs[pid] = dict(sog=shots[:, j], goals=goals[:, j], assists=np.zeros(n, dtype=np.int32))
            opportunities[pid] = toi[:, j]
        active.update(aa); residual[team] = ids[-1]
        goalies[team] = [p for p in game.players if p.team == team and p.position == 'G']
    tie = scores[:, 0] == scores[:, 1]
    # Shootout decisive goal belongs to team score, never a skater's stat line.
    home_p = game.home_mean/max(game.home_mean+game.away_mean, .01)
    winner = (rng.random(n) >= home_p).astype(int)
    scores[np.arange(n), winner] += tie
    for k, team in enumerate((game.home, game.away)):
        ids = [pid for pid in outputs if pid in {p.player_id for p in game.players if p.team == team} or pid == residual[team]]
        ot_goal = tie & (winner == k) & (rng.random(n) < .8)
        w = np.column_stack([outputs[p]['sog']+.01*(opportunities[p]>0) for p in ids])
        w[:, -1] += .01
        extra = allocate(rng, ot_goal.astype(int), w)
        for j, pid in enumerate(ids):
            outputs[pid]['goals'] += extra[:, j]; outputs[pid]['sog'] += extra[:, j]
        # At most two distinct helpers per credited goal, excluding its scorer.
        for scorer in ids:
            goals = outputs[scorer]['goals']
            for goal in range(int(goals.max(initial=0))):
                used = {scorer}
                helper_w = np.column_stack([opportunities[p] if p not in used else np.zeros(n) for p in ids])
                helper_w[:, -1] += 1e-12
                eligible = goals > goal
                chosen1 = allocate(rng, (eligible & (rng.random(n)<.85)).astype(int), helper_w)
                helper_w[chosen1.astype(bool)] = 0
                helper_w[:, -1] += 1e-12
                chosen2 = allocate(rng, (eligible & (chosen1.sum(1)>0) & (rng.random(n)<.75)).astype(int), helper_w)
                for j, pid in enumerate(ids):
                    outputs[pid]['assists'] += chosen1[:, j]+chosen2[:, j]
        for pid in ids:
            outputs[pid]['points'] = outputs[pid]['goals']+outputs[pid]['assists']
    for k, team in enumerate((game.home, game.away)):
        opponent = game.away if k == 0 else game.home
        opp_ids = [p.player_id for p in game.players if p.team == opponent and p.position != 'G']+[residual[opponent]]
        saves = sum(outputs[p]['sog']-outputs[p]['goals'] for p in opp_ids)
        for p in goalies[team]:
            outputs[p.player_id] = dict(saves=saves.copy())
            active[p.player_id] = np.ones(n, bool)
            opportunities[p.player_id] = np.full(n, 60.)
    return scores, outputs, active, opportunities, dict(pace=pace, residual=residual, overtime=tie)


def football(game, n, rng, parameter=True):
    pace = positive(rng, game.pace, game.pace_cv if parameter else 0, n)
    drives = np.clip(np.rint(pace/5.8 + rng.normal(0, 1., n)), 6, 20).astype(int)
    scores = np.zeros((n, 2), dtype=np.int32)
    outputs, active, opportunities, residual, drive_data = {}, {}, {}, {}, {}
    wind = max(0, game.context.get('wind_mph', 0))
    weather = max(.75, 1-max(0, wind-12)*.007-game.context.get('precipitation', 0)*.04)
    for k, team in enumerate((game.home, game.away)):
        mean = game.home_mean if k == 0 else game.away_mean
        rating_cv = np.hypot(.08, game.rating_sd/max(mean,1.))
        efficiency = positive(rng, 1., rating_cv if parameter else 0, n)
        td_p = np.clip((mean/max(game.pace/5.8, 1)-.45)/6.9*efficiency*weather, .02, .82)
        touchdowns = np.zeros(n, dtype=int); field_goals = np.zeros(n, dtype=int)
        for drive in range(int(drives.max())):
            u = rng.random(n); exists = drives > drive
            td = exists & (u < td_p)
            fg = exists & (u >= td_p) & (u < td_p+.15)
            touchdowns += td; field_goals += fg
            scores[:, k] += td*(6+rng.binomial(1, .94, n)+rng.binomial(1, .015, n))+3*fg
        safety = rng.binomial(1, .025, n)
        scores[:, k] += 2*safety
        drive_data[team] = dict(drives=drives, touchdowns=touchdowns, field_goals=field_goals, safety=safety)
    # NFL regular-season ties stay ties (moneyline pushes); CFB requires a winner.
    if game.sport == 'cfb' or game.context.get('postseason', False):
        tie = scores[:, 0] == scores[:, 1]
        scores[np.arange(n), rng.integers(0, 2, n)] += 3*tie
    for k, team in enumerate((game.home, game.away)):
        script = (scores[:, k]-scores[:, 1-k])/21
        players, ids, snaps, aa = roster(game, team, n, rng, script, game.pace*11, game.pace*1.5)
        # Trailing increases pass volume and reduces rushing; yards share drives/TDs.
        passing_script = np.clip(1-.12*script, .65, 1.4)*weather
        pass_w = weights(players, snaps, 'pass_yds', rng, 0., n, parameter)
        rec_w = weights(players, snaps, 'reception_yds', rng, .4, n, parameter)
        pass_mu = np.maximum(pass_w.sum(1), rec_w.sum(1))
        activity = drives/np.maximum(game.pace/5.8, 1)*passing_script
        passing = nb(rng, pass_mu*activity*(.8+.2*drive_data[team]['touchdowns']/max((game.home_mean if k==0 else game.away_mean)/7,1)), 14)
        pass_w[:, -1] += .01
        pass_td = rng.binomial(drive_data[team]['touchdowns'], .65)
        passing = np.maximum(passing,pass_td)
        rec_td = allocate(rng, pass_td, rec_w+1e-12*(snaps>0))
        qb_td = allocate(rng, pass_td, pass_w)
        catches_w = weights(players, snaps, 'receptions', rng, .035, n, parameter)
        completions = np.minimum(passing, nb(rng, np.maximum(catches_w.sum(1), 15)*activity, 30))
        completions = np.maximum(completions,np.maximum(pass_td,(passing>0).astype(int)))
        catches = rec_td+allocate(rng, completions-pass_td, catches_w+1e-12*(snaps>0))
        qb_completions = qb_td+allocate(rng, completions-pass_td, pass_w)
        rec_yards = rec_td+allocate(rng,passing-pass_td,(rec_w+1e-12*(snaps>0))*(catches>0))
        qb_yards = qb_td+allocate(rng,passing-pass_td,pass_w*(qb_completions>0))
        rush_w = weights(players, snaps, 'rush_yds', rng, .3, n, parameter)
        rush_yards = nb(rng, rush_w*drives[:, None]/max(game.pace/5.8, 1)*np.clip(1+.1*script[:, None], .6, 1.4), 12)
        rush_td = allocate(rng, drive_data[team]['touchdowns']-pass_td, rush_w+1e-12*(snaps>0))
        rush_yards = np.maximum(rush_yards,rush_td)
        attempts = completions + nb(rng, np.maximum(8., completions*.5), 25)
        targets = catches+allocate(rng, attempts-completions, catches_w+1e-12*(snaps>0))
        qb_attempts = qb_completions+allocate(rng,attempts-completions,pass_w)
        rush_attempts = np.maximum(rush_td.sum(1),np.rint(pace-attempts).astype(int))
        carries = rush_td+allocate(rng,rush_attempts-rush_td.sum(1),rush_w+1e-12*(snaps>0))
        stats = dict(pass_yds=qb_yards, reception_yds=rec_yards, receptions=catches,
                     pass_completions=qb_completions, rush_yds=rush_yards,
                     pass_tds=qb_td, reception_tds=rec_td, rush_tds=rush_td,
                     touchdowns=rec_td+rush_td, pass_attempts=qb_attempts,
                     targets=targets, rush_attempts=carries)
        for j, pid in enumerate(ids):
            outputs[pid] = {s: v[:, j] for s, v in stats.items()}
            opportunities[pid] = snaps[:, j]
        active.update(aa); residual[team] = ids[-1]
    return scores, outputs, active, opportunities, dict(pace=pace, residual=residual, drives=drive_data)


def simulate(game, n, rng, parameter=True):
    if game.sport == 'mlb':
        raise NotImplementedError('MLB requires confirmed pitcher, lineup and PA transition inputs; scaffold only')
    return {'nba': basketball, 'ncaab': basketball, 'nhl': hockey,
            'nfl': football, 'cfb': football}[game.sport](game, n, rng, parameter)
