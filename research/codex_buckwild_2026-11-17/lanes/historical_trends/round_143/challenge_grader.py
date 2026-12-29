"""Adversarial, fabricated input checks only. Does not load real cohorts."""
import copy, importlib.util, json
from pathlib import Path
P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('grader',P.parent/'round_141'/'grade_offline.py')
g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
def fixture():
    row={'ticker':'SYNTHETIC-A','game_id':'SYNTHETIC-GAME','quote':{'yes_ask':.5,'no_ask':.52},'q':.5/1.02,'forecast_plus':.515,'forecast_minus':.465}
    evidence={'rules_authenticated':True,'all_contracts_settled':True,'contracts':{'SYNTHETIC-A':{'status':'settled','yes_payout':1,'no_payout':0,'settlement_evidence':'fabricated','rules_evidence':'fabricated'}}}
    return [row], evidence
checks={}
r,e=fixture();r[0]['q']=.99
checks['inconsistent_frozen_q_accepted']=g.score(r,e)['forecast_metrics']['normalized']['mean_forecast']==.99
r,e=fixture();e['contracts']['SYNTHETIC-A']['yes_payout']=.9;e['contracts']['SYNTHETIC-A']['no_payout']=.9
checks['inconsistent_complementary_payouts_accepted']=g.score(r,e)['nonbinary_or_void']==1
r,e=fixture();e['contracts']['SYNTHETIC-A']['status']='void';e['contracts']['SYNTHETIC-A']['yes_payout']=.5;e['contracts']['SYNTHETIC-A']['no_payout']=.52
v=g.score(r,e)
checks['void_stress_reuses_unverified_original_payout']=v['economy']['yes_stress']['n']==1 and abs(v['economy']['yes_stress']['net']-(-.03))<1e-9
r,e=fixture();checks['unverified_evidence_strings_accepted']=g.score(r,e)['n']==1
out={'synthetic_only':True,'n_scenarios':len(checks),'checks':checks,'interpretation':'These are accepted counterexamples to independent authentication, not defects established in actual cohorts. The original grader documents its reliance on external verification. Do not use its void stressed ROI without a separate payout verification.'}
(P/'grader_challenge.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
assert all(checks.values())
