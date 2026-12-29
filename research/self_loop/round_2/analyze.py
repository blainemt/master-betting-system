#!/usr/bin/env python3
"""Offline assessment of the sealed, prospective acquisition experiment."""
from collections import Counter
import json
import math
from pathlib import Path

import bridge as b


def proportion(k,n):
    if not n:
        return dict(k=k,n=n,rate=None,wilson95=None)
    z=1.959963984540054
    p=k/n
    center=(p+z*z/(2*n))/(1+z*z/n)
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return dict(k=k,n=n,rate=p,wilson95=[center-half,center+half])


def dump(name,value):
    # Analysis may be rerun from sealed captures; it never modifies those captures.
    (b.HERE/name).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def mean(values):
    return sum(values)/len(values) if values else None


def main():
    b.verify()
    follow_lock=b.load('follow_lock.json')
    if b.sha(b.HERE/'entry_lock.json')!=follow_lock['entry_lock_sha256']:
        raise RuntimeError('Changed entry lock')
    for name,digest in follow_lock['hashes'].items():
        if b.sha(b.HERE/name)!=digest:
            raise RuntimeError('Changed prospective outcome: '+name)
    cohort=b.load('cohort.json')
    entries=b.load('entry.json')
    follow=b.load('follow.json')
    mapping={r['slot_id']:r for r in follow}
    baseline=b.load('passive_baseline.json')
    fixtures=cohort['fixtures']
    ids={f['fixture_id'] for f in fixtures}
    if len(ids)!=len(fixtures) or len(entries)!=4*len(fixtures):
        raise RuntimeError('Fixture denominator or family coverage changed')
    complete=[r for r in entries if r['complete']]
    probes=[r for r in entries if r['ticker']]
    complete_fixture_ids={r['fixture']['fixture_id'] for r in complete}
    passive_ids={r['fixture_id'] for r in baseline['rows']}
    passive_slots={r['fixture_id']+':'+r['family'] for r in baseline['rows']}
    repeats=[r for r in complete if mapping[r['slot_id']]['complete']]
    repeated_probes=[r for r in probes if mapping[r['slot_id']]['complete']]
    discovery=b.load('discovery.json')
    receipts=[]
    for p in (b.HERE/'raw').rglob('*.receipt.json'):
        rec=json.loads(p.read_text())
        if rec['body_path'] and b.sha(b.HERE/rec['body_path'])!=rec['sha256']:
            raise RuntimeError('Body/receipt mismatch')
        receipts.append(rec)
    violations=[]
    markouts=[]
    discrepancies=[]
    for r in probes:
        f=r['fixture']
        forecast=r['forecast']
        if forecast:
            if max(forecast['features_asof'],forecast['train_cutoff'],forecast['residual_cutoff'])>=f['date']:
                violations.append(r['slot_id']+':future_forecast_input')
            if abs(forecast['yes_p']+forecast['no_p']-1)>1e-12:
                violations.append(r['slot_id']+':noncomplementary_forecast')
            if b.stamp(forecast['generated_at'])>b.stamp(r['book_receipt']['received_at']):
                violations.append(r['slot_id']+':forecast_after_entry_book')
        z=mapping[r['slot_id']]
        if z.get('book_receipt'):
            target=b.stamp(r['follow_target'])
            for rec in (z['metadata_receipt'],z['book_receipt']):
                if b.stamp(rec['request_start'])<target or b.stamp(rec['received_at'])>target+b.timedelta(seconds=120):
                    violations.append(r['slot_id']+':follow_window')
                if b.stamp(rec['received_at'])>=b.stamp(f['start']):
                    violations.append(r['slot_id']+':follow_not_prestart')
        if r.get('book'):
            for side in ('yes','no'):
                discrepancies.append(dict(slot_id=r['slot_id'],side=side,
                    summary_ask=b.price(r['market'],side+'_ask'),book_ask=r['book'][side+'_ask'],
                    delta=r['book'][side+'_ask']-b.price(r['market'],side+'_ask')))
        if not r['complete'] or not z['complete']:
            continue
        e,q=r['book'],z['book']
        for side in ('yes','no'):
            cost=b.fee_cost(e[side+'_ask'],r['fee'])
            exit_fee_cost=b.fee_cost(q[side+'_bid'],r['fee'])
            entry_fair=e[side+'_ask']/(e['yes_ask']+e['no_ask'])
            future_fair=q[side+'_ask']/(q['yes_ask']+q['no_ask'])
            markouts.append(dict(slot_id=r['slot_id'],sport=f['sport'],family=r['family'],
                ticker=r['ticker'],side=side,model_p=r['forecast'][side+'_p'],
                entry_ask=e[side+'_ask'],entry_cost=cost,future_bid=q[side+'_bid'],
                future_ask=q[side+'_ask'],entry_fair=entry_fair,future_fair=future_fair,
                fair_movement=future_fair-entry_fair,
                round_trip_markout=q[side+'_bid']-(exit_fee_cost-q[side+'_bid'])-cost,
                fair_future_minus_entry_cost=future_fair-cost,
                meaning='Five-minute price diagnostic per $1 face, not settlement profit or a fill. Both complementary sides included.'))
    schedule_ok=all(rec['status']==200 and rec['error'] is None for rec in cohort['receipts'].values())
    gates=dict(all_four_schedule_responses_successful=schedule_ok,
        discovery_not_truncated=not any(x['truncated'] for x in discovery.values()),
        fixture_entry_coverage_95pct=bool(fixtures) and len(complete_fixture_ids)/len(fixtures)>=.95,
        exceeds_passive_evidence_complete_coverage=bool(complete_fixture_ids),
        repeat_complete_90pct=bool(complete) and len(repeats)/len(complete)>=.90,
        all_requested_family_slots_90pct=bool(entries) and len(complete)/len(entries)>=.90,
        zero_temporal_identity_lock_violations=not violations and not any('identity_or_rules_changed' in r['reasons'] or 'semantics_changed' in r['reasons'] for r in follow))
    engineering_fixture_pilot=all(gates[k] for k in gates if k!='all_requested_family_slots_90pct')
    summary=dict(assessment='prospective_acquisition_pilot_not_financial_edge_test',
        entry_frozen_at=cohort['frozen_at'],entry_sealed_at=b.load('entry_lock.json')['sealed_at'],
        readout_sealed_at=follow_lock['sealed_at'],
        fixture_entry=proportion(len(complete_fixture_ids),len(fixtures)),
        all_family_slot_entry=proportion(len(complete),len(entries)),
        passive_fresh_fixture=proportion(len(passive_ids),len(fixtures)),
        passive_fresh_slots=proportion(len(passive_slots),len(entries)),
        passive_evidence_complete_fixture=proportion(0,len(fixtures)),
        repeat_of_initial_complete=proportion(len(repeats),len(complete)),
        repeat_of_all_ticker_probes=proportion(len(repeated_probes),len(probes)),
        exclusions=cohort['excluded'],
        entry_reasons=dict(Counter(reason for r in entries for reason in r['reasons'])),
        follow_reasons=dict(Counter(reason for r in follow for reason in r['reasons'])),
        acquisition_failures=[dict(slot_id=r['slot_id'],ticker=r['ticker'],reasons=r['reasons']) for r in entries if not r['complete']],
        by_sport={sp:dict(fixtures=sum(f['sport']==sp for f in fixtures),
             entry=proportion(sum(r['complete'] for r in entries if r['fixture']['sport']==sp),sum(r['fixture']['sport']==sp for r in entries))) for sp in b.PATHS},
        by_family={fam:proportion(sum(r['complete'] for r in entries if r['family']==fam),sum(r['family']==fam for r in entries)) for fam in b.FAMILIES},
        by_sport_family={sp+':'+fam:proportion(sum(r['complete'] for r in entries if r['family']==fam and r['fixture']['sport']==sp),sum(r['family']==fam and r['fixture']['sport']==sp for r in entries)) for sp in b.PATHS for fam in b.FAMILIES},
        requests=dict(total=len(receipts),http_statuses=dict(Counter(str(r['status']) for r in receipts)),
                      errors=dict(Counter(r['error'] for r in receipts if r['error'])),methods=dict(Counter(r['method'] for r in receipts)),
                      max_elapsed_seconds=max(r['elapsed_seconds'] for r in receipts)),
        follow_timing=dict(requests_started_in_window=sum(bool(r.get('metadata_receipt')) and
                0 <= (b.stamp(r['metadata_receipt']['request_start'])-b.stamp(next(x['follow_target'] for x in entries if x['slot_id']==r['slot_id']))).total_seconds() <= 120 for r in follow),
                all_book_responses_late=all('missed_follow_window' in r['reasons'] for r in follow if r['ticker']),
                late_seconds_min=min((r['seconds_after_target'] for r in follow if r['ticker']),default=None),
                late_seconds_max=max((r['seconds_after_target'] for r in follow if r['ticker']),default=None),
                follow_book_transport_failures=sum(r.get('book_receipt',{}).get('error') is not None for r in follow if r['ticker'])),
        summary_book_discrepancy=dict(side_observations=len(discrepancies),nonzero=sum(abs(r['delta'])>1e-9 for r in discrepancies),
                                      max_absolute=max((abs(r['delta']) for r in discrepancies),default=None)),
        markouts=dict(exact_contracts=len(markouts)//2,complementary_side_observations=len(markouts),
             mean_abs_fair_movement=mean([abs(r['fair_movement']) for r in markouts]),
             mean_round_trip_dollars_per_1_face=mean([r['round_trip_markout'] for r in markouts]),
             mean_fair_future_minus_entry_cost=mean([r['fair_future_minus_entry_cost'] for r in markouts]),
             warning='Paired-side means are spread/fee arithmetic, not an investable policy or an alpha estimate.'),
        violations=violations,gates=gates,fixture_pilot_passed=engineering_fixture_pilot,
        all_family_pilot_passed=all(gates.values()),
        long_run_operational_readiness=False,financial_edge_identified=False,
        expected_roi=None,settled_trades=0,real_task_spend=0)
    dump('metrics.json',summary)
    dump('markouts.json',markouts)
    dump('summary_book_discrepancies.json',discrepancies)
    dump('promotion.json',dict(promote_model=False,promote_builder=False,promote_allocation=False,
          enable_recorder_or_daemon=False,fixture_pilot_passed=engineering_fixture_pilot,
          all_family_pilot_passed=all(gates.values()),
          engineering_note='Research utility only; ten consecutive slates and exact prestart closes remain untested.',
          financial_failures=['zero_settled_trades','zero_settlement_ROI_or_CLV_evidence',
            'unvalidated_original_research_model','no_prospective_settlement_confirmation',
            'no_joint_probability_validation','no_exact_combo_RFQ_prices','no_execution_or_capacity_validation'],
          actual_spend=0,expected_trading_edge=None))
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
