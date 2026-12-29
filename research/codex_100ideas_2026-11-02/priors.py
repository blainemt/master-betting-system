"""Re-audit existing frozen hierarchy challengers on this strict real-line gate.

Apply the exact calibration coefficients captured at issuance to each challenger
raw probability. This tests a projection change against the calibrated incumbent,
instead of granting it credit merely for beating an uncalibrated model.
"""
from lab import *
from collections import Counter,defaultdict
import sys
sys.path.insert(0,str(ROOT))
from scipy.special import expit,logit


def captured_map(raw, capture):
    c=capture.get('calibration') or {}
    if not c.get('live'):
        return raw
    m=capture.get('market_nv')
    if number(m) and 0<m<1 and c.get('blend'):
        a,b,d=c['blend']
        return float(expit(a+b*logit(np.clip(raw,1e-6,1-1e-6))+d*logit(m)))
    if c.get('platt'):
        a,b=c['platt']
        return float(expit(a+b*logit(np.clip(raw,1e-6,1-1e-6))))
    return raw


def run():
    save('prior_experiment_spec.json',dict(
        NBA='Existing nba_hierarchical_audit frozen position/role + previous-season + attempts challenger; no refitting here.',
        NHL_NFL='Existing sport_priors challengers fitted through 2024, replayed at exact archived lines; no synthetic rung evaluations.',
        comparator='Exact issued raw probability plus its captured incumbent calibration; same coefficients applied to challenger raw p.',
        exclusions='Require exact pick ID, same line/side/y and strictly prior features; coefficient receipt must reproduce issued cal_p.',
        primary_period='2026-10-30 through 2026-11-01',selection='No challenger tuned here; these are independent existing fixed artifacts.',
        limitation='Existing studies already saw this history; diagnostic replication, not a new untouched promotion set.'))
    cohort=read_rows('contracts.jsonl.gz')
    raw={r['id']:r for r in read_rows('pick_extract.jsonl.gz')}
    candidates={}
    nba=ROOT/'research/codex_fix_newplayers_2026-11-02/independent_audit/graded_predictions.jsonl.gz'
    snapshot=OUT/'sources/nba_fixed_challenger.jsonl.gz'
    if not snapshot.exists():
        snapshot.write_bytes(nba.read_bytes())
    nba=snapshot
    with gzip.open(nba,'rt') as f:
        for r in map(json.loads,f):
            if r.get('source')=='pick_log' and isinstance(r['id'],int):
                candidates[r['id']]=dict(p=r['after'],y=r['y'],line=r['line'],side=r['side'],method='P01_nba_hierarchy',
                    features_asof=None,cohort=r['cohort'],current_n=r['current_n'])
    other=ROOT/'research/codex_allsports_2026-11-02/replay_rows.jsonl.gz'
    snapshot=OUT/'sources/other_fixed_challengers.jsonl.gz'
    if not snapshot.exists():
        snapshot.write_bytes(other.read_bytes())
    other=snapshot
    with gzip.open(other,'rt') as f:
        for r in map(json.loads,f):
            if r.get('source')=='pick_log' and isinstance(r['raw_id'],int):
                candidates[r['raw_id']]=dict(p=r['after'],y=r['y'],line=r['line'],side=r['side'],
                    method='P02_nhl_prior' if r['sport']=='nhl' else 'P03_nfl_prior',
                    features_asof=r['features_asof'],cohort='sparse' if r['n_current']<7 else 'established',
                    current_n=r['n_current'])
    rows=[];excluded=Counter()
    for r in cohort:
        c=candidates.get(r['id'])
        if not c:
            excluded['no_exact_fixed_challenger_pick_id']+=1;continue
        if (c['y'],c['line'],c['side'])!=(r['y'],r['line'],r['side']):
            excluded['contract_or_grade_mismatch']+=1;continue
        meta=json.loads(raw[r['id']].get('entry_snapshot_json') or '{}')
        capture=meta.get('capture_probabilities') or {}
        fit=stamp((capture.get('calibration') or {}).get('fitted_at'))
        if not fit or fit>stamp(r['issued']) or not number(r.get('cal_p')):
            excluded['no_prior_captured_calibration']+=1;continue
        baseline=captured_map(r['p'],capture)
        if abs(baseline-r['cal_p'])>1e-8:
            excluded['captured_coefficients_do_not_reproduce_cal_p']+=1;continue
        if c['features_asof'] and c['features_asof']>=r['day']:
            excluded['feature_cutoff_not_prior']+=1;continue
        rows.append(dict(r,method=c['method'],baseline=baseline,challenger_raw=c['p'],
            challenger=captured_map(c['p'],capture),current_n=c['current_n'],cohort=c['cohort'],
            feature_cutoff=c['features_asof'],stage='final' if r['day']>='2026-10-30' else 'earlier_diagnostic'))
    results=[]
    for stage in ['all_diagnostic','final']:
        pools=defaultdict(list)
        for r in rows:
            if stage=='final' and r['stage']!='final':
                continue
            pools[(r['method'],'all')].append(r)
            pools[(r['method'],r['market'])].append(r)
        for (method,market),rr in sorted(pools.items()):
            p,q,y=[np.array([r[k] for r in rr]) for k in ['baseline','challenger','y']]
            b,a=metrics(p,y),metrics(q,y)
            groups=[r['sport']+':'+r['event'] for r in rr]
            dates=[r['day'] for r in rr]
            results.append(dict(id=method,market=market,stage=stage,before=b,after=a,
                brier_delta=a['brier']-b['brier'],logloss_delta=a['logloss']-b['logloss'],
                game_ci=interval(losses(q,y)-losses(p,y),groups),date_ci=interval(losses(q,y)-losses(p,y),dates),
                games=len(set(groups)),dates=len(set(dates)),
                decision='RESEARCH_REPLICATION_ONLY',
                reason='Existing challenger was not independently nominated on a new validation block; original promotion restrictions remain.'))
    save('prior_results.json',dict(rows=len(rows),exclusions=dict(excluded),results=results))
    write_rows('prior_predictions.jsonl.gz',rows)
    table_csv('prior_tests.csv',[dict(id=r['id'],market=r['market'],stage=r['stage'],n=r['after']['n'],
        brier_delta=r['brier_delta'],logloss_delta=r['logloss_delta'],decision=r['decision']) for r in results])
    print(json.dumps([r for r in results if r['market']=='all' and r['stage']=='final'],indent=2),flush=True)


if __name__=='__main__':
    run()
