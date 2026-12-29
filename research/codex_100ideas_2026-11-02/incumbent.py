"""Audit the captured production comparator, then test residual recalibration.

The raw-baseline run was already inspected before discovering the stronger
captured cal_p comparator. This continuation is disclosed; no pristine holdout
claim is made. Candidate selection still uses only the validation period.
"""
from lab import *
from collections import Counter
import experiments


def run():
    rows = read_rows('contracts.jsonl.gz')
    raw = {r['id']:r for r in read_rows('pick_extract.jsonl.gz')}
    audits, counts = [], Counter()
    for r in rows:
        meta = json.loads(raw[r['id']].get('entry_snapshot_json') or '{}')
        receipt = meta.get('capture_probabilities') or {}
        cal = receipt.get('calibration') or {}
        fitted, issued = stamp(cal.get('fitted_at')), stamp(r['issued'])
        valid = (number(r.get('cal_p')) and receipt.get('cal_p') == r['cal_p']
            and receipt.get('raw_model_prob') == r['p'] and fitted is not None and fitted <= issued
            and bool(cal.get('live')))
        r['raw_p'] = r['p']
        r['incumbent_valid'] = bool(valid)
        r['p'] = r['cal_p'] if valid else r['p']
        r['incumbent_kind'] = 'frozen_cal_p' if valid else 'raw_fallback'
        counts[r['incumbent_kind']] += 1
        audits.append(dict(id=r['id'],day=r['day'],valid=bool(valid),fitted_at=cal.get('fitted_at'),
            issued=r['issued'],receipt_matches_probability=receipt.get('cal_p') == r.get('cal_p')))
    write_rows('incumbent_contracts.jsonl.gz',rows)
    save('incumbent_audit.json',dict(counts=dict(counts),rows=audits,
        caveat='Receipt verifies map issuance/probability and fit time, not the entirety of the historical calibration training corpus.'))
    rows.sort(key=lambda r:(r['issued'],r['id']))
    raw_matrix = np.load(OUT/'experiment_predictions.npz')
    gate = json.loads((OUT/'promotion.json').read_text())
    final = np.flatnonzero(raw_matrix['stage']=='final')
    y = raw_matrix['y'][final]
    champion = np.array([r['p'] for r in rows])[final]
    nominee = gate.get('candidate')
    if nominee:
        challenger = raw_matrix[nominee][final]
        b,a = metrics(champion,y),metrics(challenger,y)
        gate['raw_baseline_score_gate_passed'] = gate['promote']
        gate['captured_incumbent_comparison'] = dict(before=b,after=a,
            brier_delta=a['brier']-b['brier'],logloss_delta=a['logloss']-b['logloss'],
            frozen_incumbent_rows=sum(rows[i]['incumbent_valid'] for i in final))
        if a['brier']>=b['brier'] or a['logloss']>=b['logloss']:
            gate['promote']=False
            if 'does_not_beat_captured_incumbent' not in gate['failures']:
                gate['failures'].append('does_not_beat_captured_incumbent')
        save('promotion.json',gate)
        artifact = json.loads((OUT/'candidate_artifact.json').read_text())
        artifact['promote']=gate['promote']
        artifact['promotion_limit']='Must also beat the captured calibrated incumbent.'
        save('candidate_artifact.json',artifact)
        old = json.loads((OUT/'experiment_results.json').read_text())
        for r in old:
            if r['id']==nominee and not gate['promote']:
                r['decision']='DROP'
                r['decision_reason']='Improves raw p but fails comparison with captured calibrated production p.'
        save('experiment_results.json',old)
        with (OUT/'tested_ideas.csv').open() as f:
            flat=list(__import__('csv').DictReader(f))
        for r in flat:
            if r['id']==nominee and not gate['promote']:
                r['decision']='DROP'
        table_csv('tested_ideas.csv',flat)
    experiments.SPEC = dict(experiments.SPEC,
        baseline='Captured cal_p when its exact receipt matches raw/input and fit time precedes issue; raw fallback otherwise.',
        continuation_disclosure='Original raw-baseline results were inspected before this stronger-comparator audit. Same dates are chronological diagnostics, not untouched data.',
        input_semantics='Residual map on the captured incumbent probability, not raw model probability.',
        calibrators=experiments.CALIBRATORS,filters=experiments.FILTERS)
    experiments.run(prefix='incumbent_',input_name='incumbent_contracts.jsonl.gz')


if __name__=='__main__':
    run()
