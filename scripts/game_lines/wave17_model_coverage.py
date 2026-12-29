"""Offline before/after audit of game scorer wiring; never submits orders."""
import json
from unittest.mock import patch
from pathlib import Path
from scripts.game_lines.wave16_placeable_expansion import build
from models.v2.games import runtime

OUT = Path(__file__).resolve().parents[2] / 'research/loop_runs/confident_picks_wave17_2026-10-28'


def main():
    after = build()
    # Use the identical captured cutoff for the counterfactual inventory.
    from datetime import datetime
    with patch.object(runtime, 'probability', return_value=None):
        before = build(datetime.fromisoformat(after['captured_at']))
    report = dict(captured_at=after['captured_at'],
        causes=['NBA/NHL artifacts retired for SBR provenance; guard retained.',
                'Daily exporter writes ML only, and available games cache is dated October 21.',
                'Old adapter rejected TOTAL before consulting frozen NFL total estimator.',
                'Frozen NFL spread and total estimators were not connected to top_lists.model_prob.'],
        changes='Existing frozen selected NFL estimators, exact-side/strike, prior-only cached nfldata features. No fitting, market probability, new model, NBA softening, orders or network.',
        odds_api_calls=0, odds_api_credits_used=0,
        limitations=['Cached asks are not live quote validation.', 'NBA has no supported non-retired estimator found.',
                     'Integer spread/total classifiers exclude pushes; not served by the new adapter.'],
        before={d: r['totals'] for d, r in before['dates'].items()}, after=after)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'W2_model_coverage.json').write_text(json.dumps(report, indent=2, default=str)+'\n')
    print(json.dumps(dict(before=report['before'], after={d:r['totals'] for d,r in after['dates'].items()}),indent=2))


if __name__ == '__main__':
    main()
