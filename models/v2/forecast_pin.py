"""Explicit forecast-file pins so a named issuance can be served without
overwriting the canonical data/predictions/<league>_<date>.json path.

Pins are loaded from data/iteration/forecast_pins.json (committed) and
optionally data/predictions/active_pins.json (local override). A missing
or unreadable pin file is ignored. Never writes forecasts.
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PRED = os.path.join(ROOT, 'data', 'predictions')
PIN_FILES = (
    os.path.join(ROOT, 'data', 'iteration', 'forecast_pins.json'),
    os.path.join(PRED, 'active_pins.json'),
)


def load(path=None):
    paths = (path,) if path else PIN_FILES
    merged = {}
    for candidate in paths:
        try:
            with open(candidate) as stream:
                data = json.load(stream)
        except (OSError, ValueError, TypeError):
            continue
        merged.update({k: v for k, v in data.items() if not str(k).startswith('_') and isinstance(v, str)})
    return merged


def resolve(league, date, default_path, pin_path=None):
    """Return the pinned forecast path when it exists, else default_path."""
    name = load(pin_path).get(f'{league}:{date}')
    if not name:
        return default_path
    pinned = name if os.path.isabs(name) else os.path.join(os.path.dirname(default_path) or PRED, os.path.basename(name))
    return pinned if os.path.exists(pinned) else default_path
