"""Read-only feasibility gate for the frozen served-path evaluation."""
import hashlib
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
def run():
    panels=[]
    required={'pregame_home_spread','projected_minutes','pregame_starter','served_pmf','earlier_calibration'}
    for p in sorted((ROOT/'data/projection_cache').glob('nba*_scored.pkl')):
        d=pd.read_pickle(p)
        panels.append(dict(path=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),rows=len(d),missing=sorted(required-set(d.columns)),dates=[str(d.date.min()),str(d.date.max())]))
    # C1/nb/etc are research forecasts, not a substitute for served distributions.
    if any(not p['missing'] for p in panels):
        raise RuntimeError('Complete panel detected: implement registered bootstrap before promotion')
    result=dict(status='NOT EVALUABLE; no promotion',prereg_sha256=hashlib.sha256((ROOT/'research/blowout/PREREG.md').read_bytes()).hexdigest(),panels=panels,cached_rows=sum(p['rows'] for p in panels),eligible_rows=0,heldout_games=0,variants=2,hypotheses=4,bootstrap_replicates_executed=0,log_loss_baseline=None,log_loss_adjusted=None,brier_baseline=None,brier_adjusted=None,bh_rejections=0,enabled=False,reason='Historical research forecasts are not served Model % replays. Required point-in-time fields absent; no valid paired cohort. Earlier audit outcomes were already examined. No synthetic scores or p-values substituted.')
    dest=ROOT/'research/blowout'
    (dest/'RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
    text=f'''# Blowout minutes results

Decision: OFF. Not evaluable, rather than evidence of no effect.

Cached graded NBA props inspected: {result['cached_rows']:,}; eligible served-path rows: 0; held-out games: 0. Two variants, four metric hypotheses registered; BH rejections: 0. Bootstrap replicates executed: 0. Log-loss and Brier (baseline and adjusted): unavailable. No p-values assigned to untestable hypotheses.

All four accuracy-audit scored panels were inspected read-only; hashes, dates and missing fields are in RESULTS.json. They contain C1/C2 research forecasts, historical opportunity and starter features but no reproducible served PMF / earlier calibration or joined pregame closing home spread and projected-minute provenance. Actual starter and opportunity cannot substitute for pregame forecasts. The existing audit documents prior exposure and incumbent calibration contamination. Normal SD remains the preregistered 12-point heuristic, not an estimated fit.

The pre-registered eligibility gate failed before outcome comparisons; no valid bootstrap or FDR promotion is possible. Recover archived point-in-time served distributions, calibration artifacts, pregame lineup/minutes and matching main closing spreads before a new frozen test. No Odds API requests were made.

Shipped independently: NBA P(15+) / High display, cached main-line provenance, and always-on high-risk parlay exclusion. Missing risk displays unknown. NHL unchanged. Minutes adjustment is wired before daily distribution export, hence before runtime calibrated probability and chance-of-playing multiplication, but remains disabled. It scales the existing stat forecast by adjusted / baseline projected minutes and requires an explicit earlier lineup role.

Reproduce: `python3 -m research.blowout.evaluate`.
'''
    (dest/'RESULTS.md').write_text(text)
    print(json.dumps({k:result[k] for k in ('cached_rows','eligible_rows','heldout_games','bh_rejections','enabled')}))
if __name__=='__main__': run()
