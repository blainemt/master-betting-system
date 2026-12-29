"""Exp 183 Part 0: Exp 180 Part B recheck with 'scalar' (voided) legs excluded from the SIMULATED expectation. Spec exp183_SPEC_exploratory.md (hashed first). Runs exp180_partB_misses.py source up to the splits marker with one patch."""
import json
SD = '/workspace/master-betting/research/strategy_lab'
src = open(f'{SD}/exp180_partB_misses.py').read()
patched = src[:src.index('# ---- splits by floor and family')]
old = "{t['key']: (~hits[:, [ix[l] for l in t['legs'] if l in ix]]).sum(1) for t in S}"
assert old in patched
patched = patched.replace(old, "{t['key']: (~hits[:, [ix[l] for l in t['legs'] if l in ix and miss(l) is not None]]).sum(1) for t in S}")
ns = {'__name__': 'e180b'}; exec(compile(patched, 'e180b_patched', 'exec'), ns)
new = ns['out']
orig = json.load(open(f'{SD}/exp180_partB_misses_results.json'))
cmp_ = {}
for grp in ('all_54', 'dec3_20_39_legs'):
    cmp_[grp] = {}
    for k, v in new['prediction_vs_observed'][grp].items():
        o = orig['prediction_vs_observed'][grp][k]; cmp_[grp][k] = dict(old={a: o[a] for a in ('expected_mean_misses', 'pred_mean_misses_90', 'exactly1_count_pred_mean', 'P_total_misses_ge_obs', 'P_exactly1_count_le_obs', 'obs_total', 'obs_exactly1')}, new={a: v[a] for a in ('expected_mean_misses', 'pred_mean_misses_90', 'exactly1_count_pred_mean', 'P_total_misses_ge_obs', 'P_exactly1_count_le_obs', 'obs_total', 'obs_exactly1')})
res = dict(spec_sha256=open(f'{SD}/exp183_SHA256_spec.txt').read().split()[0], validation=new['validation'], observed_new=new['observed'], observed_orig=orig['observed'],
           observed_identical=all(json.loads(json.dumps(new['observed'][k])) == orig['observed'][k] for k in new['observed']), old_vs_new_prediction=cmp_,
           voided_tickets=[(t['tag'], t['night'], t['n'], t['unk']) for t in ns['tix'] if t['unk']])
json.dump(res, open(f'{SD}/exp183_part0_results.json', 'w'), indent=1, default=str)
print(json.dumps({k: res[k] for k in ('validation', 'observed_identical', 'voided_tickets')}, indent=1, default=str))
for g in ('all_54', 'dec3_20_39_legs'):
    print(g, json.dumps(new['observed'][g]))
    for k, v in cmp_[g].items(): print('  ', k, 'OLD', v['old'], '\n      NEW', v['new'])
