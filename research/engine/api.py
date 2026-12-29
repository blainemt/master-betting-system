"""Read-only pricing API with stable seeds and a bounded simulation cache."""
from collections import OrderedDict
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import numpy as np

from .types import Game, Leg
from .sports import simulate

VERSION = 'joint-engine-r2'


def wilson(wins, n):
    if n == 0:
        return [0., 1.]
    z = 1.959963984540054
    p = wins/n; den = 1+z*z/n
    center = (p+z*z/(2*n))/den
    half = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0., center-half), min(1., center+half)]


class Simulation:
    def __init__(self, game, n, seed, parameter=True):
        self.game, self.n, self.seed = game, n, seed
        self.scores, self.players, self.active, self.opportunities, self.latents = simulate(
            game, n, np.random.default_rng(seed), parameter)
        # Callers can inspect samples for portfolio simulation but cannot corrupt the cache.
        def freeze(value):
            if isinstance(value, np.ndarray):
                value.flags.writeable = False
            elif isinstance(value, dict):
                for v in value.values():
                    freeze(v)
        for v in (self.scores, self.players, self.active, self.opportunities, self.latents):
            freeze(v)

    def masks(self, leg):
        leg = Leg(**leg) if isinstance(leg, dict) else leg
        if not isinstance(leg, Leg):
            raise TypeError('legs must be Leg objects or canonical leg dictionaries')
        home, away = self.scores.T
        void = np.zeros(self.n, bool)
        if leg.market in ('moneyline', 'spread'):
            value = (home-away if leg.side == 'home' else away-home) + leg.line
        elif leg.market == 'total':
            value = home+away-leg.line
        elif leg.market == 'team_total':
            if leg.team not in (self.game.home, self.game.away, 'home', 'away'):
                raise ValueError('team total team is not in this game')
            value = (home if leg.team in (self.game.home, 'home') else away)-leg.line
        else:
            if leg.player_id not in self.players or leg.stat not in self.players[leg.player_id]:
                raise ValueError('player/stat unavailable; no probability substituted')
            if leg.team and not any(p.player_id == leg.player_id and p.team == leg.team for p in self.game.players):
                raise ValueError('prop team does not match roster')
            value = self.players[leg.player_id][leg.stat]-leg.line
            void = ~self.active.get(leg.player_id, np.ones(self.n, bool))
        if leg.side == 'under':
            value = -value
        win = ((value >= 0) if leg.inclusive else (value > 0)) & ~void
        # Binary exchange NO is supplied explicitly as under inclusive at an integer
        # strict-YES threshold; callers must match the actual contract rules.
        push = (value == 0) & ~void & ~win & (not leg.binary) & (not leg.inclusive)
        loss = ~(win | push | void)
        return leg, win, loss, push, void

    def price(self, legs):
        legs = list(legs)
        if not legs:
            raise ValueError('at least one leg is required')
        marginals = []; wins = []; nonlosses = []
        for value in legs:
            leg, win, loss, push, void = self.masks(value)
            p = float(win.mean()); settled = int(win.sum()+loss.sum())
            marginals.append(dict(leg=asdict(leg), p=p, p_win=p, p_loss=float(loss.mean()),
                p_push=float(push.mean()), p_void=float(void.mean()),
                p_conditional=float(win.sum()/settled) if settled else None,
                mc_se=math.sqrt(p*(1-p)/self.n), mc_interval=wilson(int(win.sum()), self.n),
                certified=False))
            wins.append(win); nonlosses.append(~loss)
        all_win = np.logical_and.reduce(wins)
        p_joint = float(all_win.mean())
        return dict(game_id=self.game.game_id, sport=self.game.sport, version=VERSION,
            simulations=self.n, seed=self.seed, marginals=marginals, joint_p=p_joint,
            joint_mc_se=math.sqrt(p_joint*(1-p_joint)/self.n),
            joint_mc_interval=wilson(int(all_win.sum()), self.n),
            joint_nonloss_p=float(np.logical_and.reduce(nonlosses).mean()),
            independence_p=float(np.prod([r['p'] for r in marginals])),
            certified=False, promoted=False, research_only=True,
            screening_only=self.n < 100_000, precision_minimum=100_000,
            score_law=self.game.context.get('score_law',{}).get('version','original-r1'),
            uncertainty='MC interval measures sampling error only; calibration/model uncertainty is additional',
            features_asof=self.game.features_asof, as_of=self.game.as_of,
            roster_source=self.game.context.get('roster_source', 'caller supplied'))


class Engine:
    def __init__(self, games=(), simulations=10_000, seed=4401, cache_size=1):
        if not isinstance(simulations, int) or simulations < 100:
            raise ValueError('at least 100 integer simulations required')
        if not isinstance(cache_size, int) or cache_size < 0:
            raise ValueError('nonnegative cache_size required')
        self.simulations, self.seed, self.cache_size = simulations, int(seed), cache_size
        self._games = {}; self._cache = OrderedDict()
        for g in games:
            self.register(g)

    def register(self, game):
        game = Game.from_dict(game) if isinstance(game, dict) else game
        if not isinstance(game, Game):
            raise TypeError('Game required')
        # Defensive serialization copy: frozen dataclasses can still contain mutable dicts.
        game = Game.from_dict(json.loads(json.dumps(game.to_dict(), allow_nan=False)))
        self._games[game.game_id] = game
        for key in list(self._cache):
            if key[0] == game.game_id:
                self._cache.pop(key)
        return game.game_id

    def simulate(self, game_id, parameter_uncertainty=True):
        game = self._games.get(str(game_id))
        if game is None:
            raise KeyError('register a timestamped Game before pricing '+str(game_id))
        fingerprint = hashlib.sha256(json.dumps(game.to_dict(), sort_keys=True).encode()).hexdigest()
        key = (str(game_id), fingerprint, parameter_uncertainty, self.simulations, self.seed)
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        seed = (self.seed+int(fingerprint[:12], 16)) % (2**63-1)
        result = Simulation(game, self.simulations, seed, parameter_uncertainty)
        if self.cache_size:
            self._cache[key] = result
            while len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)
        return result

    def price(self, game_id, legs):
        """Price on >=100k shared outcomes, retaining at most one chunk by default.

        All public prices use the same draw count, including singleton queries,
        so adding/removing duplicate or nested legs cannot change marginals.
        simulate().price() is the explicit lower-cost screening interface.
        """
        legs = list(legs)
        first = self.simulate(game_id)
        result = first.price(legs)
        minimum = max(100_000,self.simulations)
        if first.n >= minimum:
            result['batches'] = 1
            return result
        fields = ('p_win','p_loss','p_push','p_void')
        counts = np.array([[m[k]*first.n for k in fields] for m in result['marginals']])
        joint_wins = round(result['joint_p']*first.n)
        joint_nonlosses = round(result['joint_nonloss_p']*first.n)
        total, batches = first.n, 1
        while total < minimum:
            n = min(10_000,minimum-total)
            seed = (first.seed+104729*batches) % (2**63-1)
            chunk = Simulation(first.game,n,seed)
            priced = chunk.price(legs)
            counts += np.array([[m[k]*n for k in fields] for m in priced['marginals']])
            joint_wins += round(priced['joint_p']*n)
            joint_nonlosses += round(priced['joint_nonloss_p']*n)
            total += n
            batches += 1
            del chunk
        for m, row in zip(result['marginals'],counts):
            for key,count in zip(fields,row):
                m[key] = float(round(count)/total)
            wins, losses = round(row[0]), round(row[1])
            m['p'] = m['p_win']
            m['p_conditional'] = wins/(wins+losses) if wins+losses else None
            m['mc_se'] = math.sqrt(m['p']*(1-m['p'])/total)
            m['mc_interval'] = wilson(wins,total)
        p = joint_wins/total
        result.update(simulations=total,batches=batches,screening_only=False,joint_p=p,
            joint_nonloss_p=joint_nonlosses/total,independence_p=math.prod(m['p'] for m in result['marginals']),
            joint_mc_se=math.sqrt(p*(1-p)/total),joint_mc_interval=wilson(joint_wins,total))
        return result

    def market_surface(self, game_id):
        """Every integer rung in simulated support, plus a zero-tail boundary.

        Over/under arrays use strict inequalities and expose integer push mass.
        N+ probability is over+push. Any arbitrary offered threshold (including
        outside this finite support) can also be passed directly to price().
        """
        sim = self.simulate(game_id)
        def surface(values, active=None):
            low,high=int(values.min()),int(values.max())
            lines=np.arange(min(0,low)-1,high+2)
            a=np.ones(sim.n,bool) if active is None else active
            counts=np.bincount((values[a]-lines[0]).astype(int),minlength=len(lines))
            mass=counts/sim.n;cdf=np.cumsum(mass)
            return dict(lines=lines.tolist(),over=np.maximum(0,a.mean()-cdf).tolist(),
                under=np.r_[0,cdf[:-1]].tolist(),push=mass.tolist(),void=float((~a).mean()))
        home,away=sim.scores.T
        return dict(game_id=str(game_id),simulations=sim.n,certified=False,screening_only=sim.n<100_000,
            moneyline=sim.price([Leg('moneyline','home'),Leg('moneyline','away')])['marginals'],
            home_margin=surface(home-away),total=surface(home+away),
            team_total={sim.game.home:surface(home),sim.game.away:surface(away)},
            player={pid:{stat:surface(values,sim.active.get(pid)) for stat,values in stats.items()}
                    for pid,stats in sim.players.items() if not pid.startswith('__other__:')})

    @classmethod
    def from_json(cls, path, **kwargs):
        payload = json.loads(Path(path).read_text())
        return cls((Game.from_dict(g) for g in payload['games']), **kwargs)
