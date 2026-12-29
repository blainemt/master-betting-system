"""Describe a frozen panel; never changes probabilities or fits a challenger."""
import argparse
from collections import defaultdict
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import digest, now, read, write


def audit(base, out):
    base = Path(base)
    rows = read(base/'scored.json.gz')
    recipes = read(base/'recipes.json')
    groups = defaultdict(list)
    for r in rows:
        if r['kind'] == 'ML':
            groups[r['game_id']].append(r)
    pairs = []
    for gid, rr in sorted(groups.items()):
        if len(rr) != 2 or {r['score_selection']['selection'] for r in rr} != {'home', 'away'}:
            raise ValueError('Moneyline audit needs exact home/away contract pairs')
        raw = sum(r['raw_p'] for r in rr)
        calibrated = sum(r['p'] for r in rr)
        if abs(raw-1) > 1e-12:
            raise ValueError('Raw two-way final-game probabilities do not sum to one')
        pair = dict(game_id=gid, sport=rr[0]['sport'], raw_probability_sum=raw,
            calibrated_probability_sum=calibrated, calibrated_sum_minus_one=calibrated-1,
            contracts=[dict(ticker=r['ticker'], team=r['team'], direction=r['score_selection']['selection'],
                incumbent_p=r['p'], raw_p=r['raw_p'], recipe_id=r['recipe_id'],
                ml_map=recipes[r['recipe_id']]['fitted_parameters']['calibrators']['ML']) for r in rr])
        pairs.append(pair)
    result = dict(marker='megaparlay_round_5', created_at=now(),
        source_scored_sha256=digest(base/'scored.json.gz'), recipes_sha256=digest(base/'recipes.json'),
        code_sha256=digest(__file__), physical_games=len(pairs), pairs=pairs,
        min_calibrated_probability_sum=min((p['calibrated_probability_sum'] for p in pairs), default=None),
        max_calibrated_probability_sum=max((p['calibrated_probability_sum'] for p in pairs), default=None),
        max_absolute_complement_error=max((abs(p['calibrated_sum_minus_one']) for p in pairs), default=0),
        interpretation='The retained scorer applies the same non-symmetric CDF map independently to both ML directions. The original game-model calibration loop fits home ML. These are diagnostic arithmetic inconsistencies, not outcome-based performance evidence.',
        candidate_for_later_test='Apply the frozen home-ML calibration once and complement for away, then compare with current and raw probabilities on unseen matched contracts. Not implemented or promoted here.',
        probabilities_changed=False, promoted=False, certified=False, stake_dollars=0)
    write(out, result)
    print({k: result[k] for k in ('physical_games', 'min_calibrated_probability_sum',
                                 'max_calibrated_probability_sum', 'probabilities_changed')})


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--panel', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    audit(a.panel, a.out)
