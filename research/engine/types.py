"""Explicit, serializable inputs. Prices never enter the physical simulator."""
from dataclasses import dataclass, field, asdict
from datetime import datetime
import math


def timestamp(value):
    t = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError('timestamps must include a timezone')
    return t


@dataclass(frozen=True)
class Player:
    player_id: str
    team: str
    name: str
    opportunity: float
    rates: dict
    opportunity_sd: float = 4.
    rate_cv: float = .12
    dispersion: float = 18.
    play_probability: float = 1.
    starter: bool = False
    position: str = ''
    source: str = 'prior-only minutes/TOI/snaps x rates'

    def __post_init__(self):
        vals = [self.opportunity, self.opportunity_sd, self.rate_cv, self.dispersion,
                self.play_probability, *self.rates.values()]
        if not all(math.isfinite(float(x)) for x in vals):
            raise ValueError('nonfinite player parameters')
        if min(self.opportunity, self.opportunity_sd, self.rate_cv, *self.rates.values()) < 0:
            raise ValueError('negative player parameter')
        if self.dispersion <= 0 or not 0 <= self.play_probability <= 1:
            raise ValueError('invalid dispersion/availability')


@dataclass(frozen=True)
class Game:
    game_id: str
    sport: str
    home: str
    away: str
    start_utc: str
    as_of: str
    features_asof: str
    home_mean: float
    away_mean: float
    players: tuple = ()
    pace: float = 100.
    pace_cv: float = .035
    rating_sd: float = 3.
    score_sd: float = 11.5
    context: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.sport not in ('nba', 'nhl', 'ncaab', 'nfl', 'cfb', 'mlb'):
            raise ValueError('unsupported sport')
        if self.home == self.away or not self.home or not self.away:
            raise ValueError('two distinct teams required')
        if not timestamp(self.as_of) < timestamp(self.start_utc):
            raise ValueError('pregame input must precede start')
        if self.features_asof >= self.start_utc[:10]:
            raise ValueError('historical features must precede game date')
        vals = [self.home_mean, self.away_mean, self.pace, self.score_sd,
                self.rating_sd, self.pace_cv]
        if not all(math.isfinite(x) and x >= 0 for x in vals) or self.pace <= 0:
            raise ValueError('invalid game parameters')
        ids = [p.player_id for p in self.players]
        if len(ids) != len(set(ids)) or any(p.team not in (self.home, self.away) for p in self.players):
            raise ValueError('duplicate player ID or wrong team')
        # News, weather, goalies and exported projections must have issuance times.
        for key in ('news_asof', 'weather_asof', 'goalie_asof', 'projection_asof'):
            if self.context.get(key) and timestamp(self.context[key]) > timestamp(self.as_of):
                raise ValueError(key + ' is later than forecast issuance')

        if 'score_law' in self.context:
            from .scorelaw import validate
            validate(self.context['score_law'], self)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, value):
        d = dict(value)
        d['players'] = tuple(Player(**p) for p in d.get('players', []))
        return cls(**d)


@dataclass(frozen=True)
class Leg:
    market: str
    side: str
    line: float = 0.
    team: str | None = None
    player_id: str | None = None
    stat: str | None = None
    inclusive: bool = False
    binary: bool = False

    def __post_init__(self):
        if self.market not in ('moneyline', 'spread', 'total', 'team_total', 'prop'):
            raise ValueError('unknown market')
        allowed = ('home', 'away') if self.market in ('moneyline', 'spread') else ('over', 'under')
        if self.side not in allowed or not math.isfinite(self.line):
            raise ValueError('invalid side or line')
        if self.market == 'prop' and (not self.player_id or not self.stat):
            raise ValueError('prop requires player_id and stat')
        if self.market == 'team_total' and not self.team:
            raise ValueError('team total requires team')
        if self.inclusive and self.market in ('moneyline', 'spread'):
            raise ValueError('inclusive only applies to count/total rungs')
        if self.market == 'moneyline' and self.line != 0:
            raise ValueError('moneyline has no handicap')
