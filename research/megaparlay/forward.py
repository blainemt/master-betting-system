"""Seal a zero-stake selection comparison before games, with exact provenance.

Only reads the refreshed research review. No network or execution imports.
Output is an ungraded forecast ledger, never a SAFE50/chosen ticket document.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import digest, now, read, write
from research.megaparlay.paper_scope import paper_rejection, SCOPE

POLICIES = ('maximum_probability', 'maximum_log_edge')
FIELDS = ('ticker', 'event', 'game_id', 'game', 'sport', 'kind', 'market', 'player',
          'team', 'line', 'selection', 'start_utc', 'p', 'raw_p', 'model_mean',
          'price', 'ask_size', 'captured_at', 'model_generated', 'model_version',
          'probability_source', 'probability_available_after', 'risk_features',
          'recipe_id', 'input_snapshot_sha256', 'feature_snapshot', 'input_observed_at')


def seal(rows, asof, day):
    pool, rejected = [], Counter()
    for row in rows:
        r = dict(row, certified=False, certification=None)
        reason = paper_rejection(r, asof, day)
        if reason is None:
            pool.append(r)
        else:
            rejected[reason] += 1
    forecasts = []
    for policy in POLICIES:
        groups = defaultdict(list)
        for r in pool:
            groups[r['game_id']].append(r)
        for gid, group in sorted(groups.items()):
            def rank(r):
                objective = r['p'] if policy == 'maximum_probability' else math.log(r['p']/r['price'])
                return (-objective, -r['p'], r['ticker'])
            r = min(group, key=rank)
            forecasts.append(dict({k: r.get(k) for k in FIELDS}, policy=policy,
                forecast_id=policy+'|'+gid, certified=False, paper_only=True,
                stake_dollars=0, result=None))
    return forecasts, rejected, len(pool)


def run(review, out, day):
    review = Path(review)
    source = review/'scored_review.json.gz'
    asof = datetime.now(timezone.utc)
    forecasts, rejected, candidates = seal(read(source), asof, day)
    protocol = dict(marker='megaparlay_round_2', sealed_at=now(), decision_asof=asof.isoformat(),
        date=day, policies=list(POLICIES), forecasts=len(forecasts), candidate_rows=candidates,
        independent_games=len({r['game_id'] for r in forecasts}), rejections=dict(rejected),
        certified=False, paper_only=True, stake_dollars=0, orders=0, rfqs=0,
        probability_definition='Exact existing scorer p with its recorded model and calibration provenance; raw_p kept separately. OOF props challenger is not substituted.',
        design='Same numerically admissible pool for both policies; one YES contract per physical game. Policies overlap and their trial counts must not be added.',
        grading='Use exact ticker final binary settlements. Fractional/DNP settlements remain scalar and are reported separately, never coerced into binary successes. No PnL without executable ticket quotes.',
        promotion='No promotion from this slate. At least 100 validation and 100 held-out physical games per matching model/sport/family/side, Wilson lower >= claimed p minus .02, date-cluster checks, improved log loss and prospective CLV required.',
        artifacts={str(p): digest(p) for p in (source, review/'review.json', review/'build_manifest.json')},
        code_sha256=digest(__file__), paper_eligibility_scope=SCOPE,
        paper_eligibility_code_sha256=digest(Path(__file__).with_name('paper_scope.py')))
    write(Path(out)/'protocol.json', protocol)
    write(Path(out)/'forecasts.json', forecasts)
    print(dict(forecasts=len(forecasts), independent_games=protocol['independent_games'],
               candidate_rows=candidates, real_stake=0), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--review', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--date', required=True)
    a = ap.parse_args()
    run(a.review, a.out, a.date)
