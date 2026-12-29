"""Re-evaluate the already-fit cal_blend_v1-refit-2026-11-10 with the
minimum-sample every-night rule. Does not refit coefficients. Enables
live only if every evaluable night passes.

Run: python3 scripts/apply_cal_blend_minsample_gate.py
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.fit_cal_blend import GATE_RULE, MIN_NIGHT_N, PARAMS, evaluate_live

VERSION = 'cal_blend_v1-refit-2026-11-10'
GATE_OUT = ROOT / 'data/iteration/cal_blend_gate_2026-11-10.json'
REPORT = ROOT / 'research/grok_work/cal_blend_minsample_2026-11-10/gate.json'


def apply(params_path=PARAMS, gate_path=GATE_OUT):
    P = json.loads(Path(params_path).read_text())
    raw_wf = [{k: w[k] for k in w if k not in ('gate', 'min_n')} for w in P.get('walk_forward') or []]
    ok, nights = evaluate_live(raw_wf)
    P.update(
        live=ok,
        walk_forward=nights,
        min_night_n=MIN_NIGHT_N,
        insufficient_sample_nights=[w['holdout'] for w in nights if w['gate'] == 'insufficient sample'],
        evaluable_nights=[w['holdout'] for w in nights if w['gate'] != 'insufficient sample'],
        failed_nights=[w['holdout'] for w in nights if w['gate'] == 'fail'],
        gate=GATE_RULE,
        min_sample_applied_at=datetime.now(timezone.utc).isoformat(),
        min_sample_applied_to=VERSION,
    )
    Path(params_path).write_text(json.dumps(P, indent=1))

    gate = {}
    if Path(gate_path).exists():
        gate = json.loads(Path(gate_path).read_text())
    nights_doc = [dict(holdout=w['holdout'], n=w['n'], events=w['events'],
                       brier_raw=w['brier_raw'], brier_cal=w['brier_cal'],
                       ll_raw=w['ll_raw'], ll_cal=w['ll_cal'], gate=w['gate']) for w in nights]
    gate.update(
        version=VERSION,
        min_night_n=MIN_NIGHT_N,
        gate=GATE_RULE,
        every_forward_night_passed=ok,
        live=ok,
        insufficient_sample_nights=P['insufficient_sample_nights'],
        evaluable_nights=P['evaluable_nights'],
        failed_nights=P['failed_nights'],
        nights=nights_doc,
        min_sample_applied_at=P['min_sample_applied_at'],
        note=('Minimum-sample exception: nights with n < '
              f'{MIN_NIGHT_N} are excluded from the every-night pass gate and '
              'recorded as insufficient sample. Coefficients are the existing '
              f'{VERSION} fit; they were not refit.'),
    )
    Path(gate_path).write_text(json.dumps(gate, indent=2) + '\n')
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(gate, indent=2) + '\n')
    return gate


def main():
    gate = apply()
    print(json.dumps({k: gate[k] for k in (
        'version', 'min_night_n', 'every_forward_night_passed', 'live',
        'insufficient_sample_nights', 'evaluable_nights', 'failed_nights')}, indent=2))


if __name__ == '__main__':
    main()
