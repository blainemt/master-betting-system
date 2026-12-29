"""Spring input schema. No fake MLB probability before PA model validation."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PlateAppearanceInputs:
    home_pitcher: str
    away_pitcher: str
    home_lineup: tuple
    away_lineup: tuple
    # Maps batter/pitcher matchup to out/BB/HBP/1B/2B/3B/HR probabilities.
    matchup_rates: dict
    park_multiplier: float
    weather_asof: str
    bullpen_available: dict

    def validate(self):
        if len(self.home_lineup) != 9 or len(self.away_lineup) != 9:
            raise ValueError('nine confirmed hitters per lineup required')
        for rates in self.matchup_rates.values():
            if len(rates) != 7 or min(rates) < 0 or abs(sum(rates)-1) > 1e-8:
                raise ValueError('PA transition probabilities must sum to one')
        raise NotImplementedError('PA state transitions, bullpen substitution and spring OOS gate remain unvalidated')
