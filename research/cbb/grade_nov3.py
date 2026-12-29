"""Grade original Nov 3 CBB bet legs without modifying any real_bets file.

Tonight's original recorded p is prospective betting evidence; the newly built
model is a retrospective reconstruction, NOT a forecast made before Nov 3 tip.
Future-dated legs on Nov 3 tickets are preserved separately as pending/future.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import pandas as pd

from evaluate import score_metrics
from score_kalshi import SERIES, contract_probability, event_markets, resolve_game
from storage import DATA, HERE, ROOT, now, save_json


def main():
    predictions = pd.read_parquet(DATA / 'current_predictions.parquet')
    originals, hashes, event_map = [], {}, {}
    for path in sorted((ROOT / 'data/real_bets').glob('kalshi_nov3_*_legs.json')):
        raw = path.read_bytes()
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(raw).hexdigest()
        content = json.loads(raw)
        legs = content if isinstance(content, list) else content['legs']
        for leg in legs:
            if leg['ticker'].split('-')[0] in SERIES:
                event = leg.get('event') or leg['ticker'].rsplit('-', 1)[0]
                originals.append(dict(ticket=path.stem, original=leg, event=event))
                if leg.get('event_id'):
                    event_map[event] = int(leg['event_id'])
    markets, errors = {}, []
    for event in sorted({r['event'] for r in originals}):
        try:
            markets[event] = event_markets(event)
        except Exception as e:
            errors.append(dict(event=event, error=str(e)))
    records = []
    for entry in originals:
        leg, event = entry['original'], entry['event']
        record = dict(ticket=entry['ticket'], ticker=leg['ticker'], event=event,
                      side=leg.get('side', 'yes'), original_recorded_p=leg.get('p'),
                      original_ask=leg.get('ask_now', leg.get('price')),
                      original_model_p=leg.get('model_p'),
                      original_probability_source=leg.get('probability_source', 'recorded p; often equals ask'),
                      status='pending', outcome=None, model_p_reconstructed=None,
                      prospective_model_test=False)
        try:
            mm = {m['ticker']: m for m in markets.get(event, [])}
            market = mm.get(leg['ticker'])
            if market is None:
                raise ValueError('Market absent in event response')
            game = resolve_game(event, markets[event], predictions, event_map)
            p, kind = contract_probability(market, game)
            record.update(kind=kind, game_id=int(game.game_id), game_day=game.game_day,
                          game_final=bool(game.final), final_home=float(game.home_score) if game.final else None,
                          final_away=float(game.away_score) if game.final else None,
                          home=game.home_name, away=game.away_name,
                          model_p_reconstructed=p if record['side'] == 'yes' else 1-p,
                          kalshi_result=market.get('result'), kalshi_status=market.get('status'))
            result = market.get('result')
            if result in ('yes', 'no') and market.get('status') in ('settled', 'finalized'):
                # Kalshi is authoritative about ties, postponements and official settlement.
                record.update(status='graded', outcome=int(result == record['side']),
                              settlement_source='Kalshi finalized/settled market result')
            if game.game_day != '2026-11-03':
                record['scope'] = 'future_dated_leg_on_nov3_ticket'
            else:
                record['scope'] = 'nov3_game'
        except ValueError as e:
            record['error'] = str(e)
            errors.append(dict(ticker=leg['ticker'], error=str(e)))
        records.append(record)
    f = pd.DataFrame(records)
    unique = f.drop_duplicates(['ticker', 'side'])
    stats = {}
    for label, subset in [('nov3_ticket_exposures', f), ('unique_nov3_contracts', unique[unique.scope == 'nov3_game']),
                          ('future_dated_unique', unique[unique.scope != 'nov3_game'])]:
        graded = subset[subset.outcome.notna()]
        stats[label] = dict(total=len(subset), graded=len(graded), pending=int(subset.outcome.isna().sum()),
                            wins=int(graded.outcome.sum()), losses=int(len(graded)-graded.outcome.sum()),
                            original_recorded_p=score_metrics(graded.original_recorded_p, graded.outcome),
                            retrospectively_reconstructed_model=score_metrics(graded.model_p_reconstructed, graded.outcome))
    save_json(HERE / 'nov3_grades.json', dict(graded_at=now(), source_file_sha256=hashes, summary=stats,
        rows=records, errors=errors,
        caveat='Our model was built after Nov 3 results. Reconstructed p is retrospective; original tickets and p predate results. Duplicate legs are not independent.'))
    f.to_csv(HERE / 'nov3_grades.csv', index=False)
    save_json(DATA / 'kalshi_event_map.json', event_map)
    print(json.dumps(stats, indent=2))
    for path, expected in hashes.items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest() == expected, 'Original bet file changed during read-only grading'


if __name__ == '__main__':
    main()
