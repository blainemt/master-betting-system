"""Experimental adapter for the already-registered NCAAB forward plan.

Ranking uses the shortest decimal representation of the supplied predictor
output and quote values; NO is complemented in decimal before comparison.
This precision convention needs independent approval before any real score.

No file, database or network readers. All providers are supplied by a future
caller. Independent verification of every attestation and seal is mandatory.
The gate is checked before *any* provider runs. This is not a runnable scorer,
collector, registration mechanism or evidence that a quote could fill.
"""
from decimal import Decimal
from importlib.util import spec_from_file_location, module_from_spec
from math import isfinite
from pathlib import Path
from zoneinfo import ZoneInfo

_ROOT = Path(__file__).resolve().parent.parent

def _module(round_name, filename):
    spec = spec_from_file_location(round_name, _ROOT / round_name / filename)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(meta, registration, now, forecast_provider, quote_provider,
        yes_probability, settlement_provider):
    """After gate, construct pre-outcome choices, then ask for final grades.

    Providers and predictor must be independently audited and authorized: a
    caller-supplied attestation, clock or in-memory gate is not proof. The
    result is hypothetical, not a fill. No real data should be supplied until
    plan gates and every applicable seal have been independently verified.
    settlement_provider is called once with the selected ticker/game pairs and
    returns { (game_id_as_string, ticker): YES_binary_or_None }; missing/void
    grades cause a stop for independent adjudication, never an automatic
    replacement or an inference from a box score.
    """
    gate = _module('round_1482', 'ncaab_gate.py')
    gate.require_ready(meta, registration, now)
    custody = _module('round_1483', 'custody_select.py')
    math = _module('round_1481', 'ncaab_score_math.py')

    forecasts = forecast_provider()
    quotes = quote_provider()
    custody.check_no_outcomes(forecasts)
    custody.check_no_outcomes(quotes)
    groups = {}
    for forecast in forecasts:
        key = custody.game_id(forecast.get('game_id'))
        groups.setdefault(key, []).append(forecast)
    unmatched = set(custody.game_id(q.get('game_id')) for q in quotes) - set(groups)
    if unmatched:
        raise ValueError('quotes without a forecast: resolve custody before scoring')
    best = {}
    for game_id in sorted(groups):
        forecast = custody.first_forecast(groups[game_id])
        pt_date = custody.stamp(forecast['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
        game_quotes = [q for q in quotes if custody.game_id(q.get('game_id')) == game_id]
        for item in custody.last_quotes(forecast, game_quotes):
            quote = item['quote']
            p = float(yes_probability(forecast.copy(), quote.copy()))
            if not isfinite(p) or not 0 < p < 1:
                raise ValueError('invalid YES model probability')
            pd = Decimal(str(p))
            bid = Decimal(str(quote['yes_bid']))
            yes_ask = Decimal(str(quote['yes_ask']))
            yes_mid = (bid + yes_ask) / 2
            for side, model, ask, midpoint in (
                ('YES', pd, yes_ask, yes_mid),
                ('NO', 1-pd, 1-bid, 1-yes_mid),
            ):
                row = dict(game_id=game_id, family=quote['family'], ticker=quote['ticker'],
                           side=side, date_pt=pt_date, model=model, ask=ask,
                           midpoint=midpoint, forecast_known_at=forecast['known_at'],
                           quote_observed_at=quote['observed_at'], quote_id=quote['quote_id'])
                key = (game_id, quote['family'])
                rank = (-(model-ask), quote['ticker'], 0 if side == 'YES' else 1)
                if key not in best or rank < best[key][0]:
                    best[key] = (rank, row)
    selected = [best[k][1] for k in sorted(best)]
    keys = [(r['game_id'], r['ticker']) for r in selected]
    if len(keys) != len(set(keys)):
        raise ValueError('ticker maps to multiple families for same game')
    settlements = settlement_provider(tuple(keys))
    if not isinstance(settlements, dict) or set(settlements) - set(keys):
        raise ValueError('unexpected settlement keys')
    graded = []
    for row in selected:
        grade = settlements.get((row['game_id'], row['ticker']))
        if grade is None:
            raise ValueError('missing or void selected settlement: stop and adjudicate under prereg')
        if type(grade) is not int or grade not in (0, 1):
            raise ValueError('settlement must be binary or None')
        graded.append({**row, 'outcome': grade if row['side'] == 'YES' else 1-grade})
    return {'selection': selected, 'summary': math.summarize(graded)}
