"""Research-only Layer 2: one outcome table, every market, arbitrary joint legs."""
from .types import Game, Player, Leg
from .api import Engine

engine = Engine()
price = engine.price
register = engine.register

__all__ = ['Engine', 'Game', 'Player', 'Leg', 'engine', 'price', 'register']
