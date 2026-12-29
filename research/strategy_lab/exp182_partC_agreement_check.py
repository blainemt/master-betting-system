"""Exp 182 Part C check: do correction-row missed_legs_final match finalized yes/no results when 'scalar' legs are treated as voided? Read-only."""
import json, ast
R='/workspace/master-betting'; SD=f'{R}/research/strategy_lab'
src=open(f'{SD}/exp177_mc_cap_v122a_v227a.py').read(); ns={'__name__':'p'}; exec(compile(src[:src.index('# ---------------- assignments')],'p','exec'),ns); TM=ns['TM']
LR=json.load(open(f'{SD}/exp180_leg_results.json'))['legs']
rows=[json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
corr={r['ticker']:r for r in rows if r.get('event')=='missed_legs_final_regrade' and r.get('graded_complete') in (True,'True')}
agree=0; dis=[]; nv=0
for x in TM:
    c=corr[x['key']]; mine=sorted(t for t,sd in x['legs'] if LR[t]['result'] in ('yes','no') and LR[t]['result']!=sd); th=c['missed_legs_final']; th=ast.literal_eval(th) if isinstance(th,str) else th
    th=sorted(m['ticker'] for m in th); agree+=(mine==th); nv+=int(c['n_voided_legs']); 
    if mine!=th: dis.append((x['tag'],mine,th))
print(dict(tickets=len(TM),identical_missed_sets_scalar_as_void=agree,disagreements=dis,total_voided_in_correction_rows=nv,scalar_legs_in_results=[t for t,v in LR.items() if v['result']=='scalar']))
