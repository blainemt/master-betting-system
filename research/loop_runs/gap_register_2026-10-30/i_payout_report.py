import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from parlay_lab.payout_math import *
OUT=Path(__file__).parent

def main():
    rows=[]
    for mode,ns in [('all_in',range(2,17)),('hedge',range(2,17))]:
        for n in ns:
            table=dabble_schedule(n,mode)
            be=symmetric_break_even(n,table) if table else None
            variants={}
            for mult in [.9,.7,.6,1.1,1.2]:
                adjusted=dabble_adjusted_schedule(n,mode,[mult]+[1.]*(n-1))
                partners=[be]*(n-1) if be is not None else None
                variants[str(mult)]={'schedule':adjusted,'stake_break_even':conditional_break_even(partners,adjusted) if adjusted and partners else None,'swap_match_standard_ev':swap_break_even(partners,be,table,adjusted) if adjusted and partners else None,'status':'existing observed payout or multiplicative boost assumption' if adjusted else 'UNKNOWN; final adjusted-slip schedule required'}
            rows.append(dict(n=n,mode=mode,source='cached Help Center reference',payouts=table,per_leg_break_even=be,variants=variants))
    owner=symmetric_break_even(16,OWNER_HEDGE_16)
    report={'assumption':'independent legs, gross payout includes stake; unknown adjustments never inferred','dabble':rows,'owner_hedge_16':{'payouts':OWNER_HEDGE_16,'per_leg_break_even':owner,'adjusted_variants':'unknown without complete adjusted schedule'},'dk_predictions':{'profit_boost_20pct_50cent_ticket':dk_predictions_break_even(.5,legs=8,nba_boost=True,leagues=['nba']*8),'return_boost_alternative':dk_predictions_break_even(.5,legs=8,nba_boost=True,leagues=['nba']*8,boost_basis='return'),'terms':'user supplied 20% boost; profit basis assumed, actual offer governs; price is whole-ticket cost for $1 win, max8 Yes N+ legs, fees explicit'},'prizepicks_power_reference':[{'n':n,'payout':v,'per_leg_break_even':symmetric_break_even(n,{n:v})} for n,v in PRIZEPICKS_POWER_REFERENCE.items()],'prizepicks_flex_reference':[{'n':n,'payouts':t,'per_leg_break_even':symmetric_break_even(n,t)} for n,t in PRIZEPICKS_FLEX_REFERENCE.items()], 'prizepicks_goblin_demon':'no complete adjusted payout tables captured; actual final schedule required'}
    (OUT/'I_PAYOUT_RESULTS.json').write_text(json.dumps(report,indent=2)+'\n')
    lines=['# Wave I paper payout math','', 'Equal per-leg break-even assumes independent legs. Gross returns include stake. The displayed complete slip schedule overrides historical tables.','', '| Dabble mode | Picks | Equal-leg break-even |','|---|---:|---:|']
    for r in rows:lines.append(f"| {r['mode']} | {r['n']} | {r['per_leg_break_even']:.4%} |" if r['per_leg_break_even'] is not None else f"| {r['mode']} | {r['n']} | unknown |")
    lines += ['',f'Owner-supplied 16-pick Hedge ladder: **{owner:.4%}** per leg. Cached 16-pick table is different; do not mix them.','', 'A safer/boosted leg has no universal break-even: hold the other probabilities fixed and solve A+Bp=1 using the complete adjusted payout schedule. Swap break-even instead sets A+Bp equal to the old slip EV. More and Less use their respective win probability at the exact offered strike.','', '| Two-pick All-In variant | Final gross return | Variant p with standard break-even partner |','|---|---:|---:|']
    be=symmetric_break_even(2,{2:3})
    for m in [.9,.7,.6,1.1,1.2]:
        t=dabble_adjusted_schedule(2,'all_in',[m,1]);p=conditional_break_even([be],t)
        lines.append(f'| {m}x | {t[2]:g}x | {p:.4%} |')
    lines += ['', 'These two-pick shield thresholds use saved observed payouts (0.7x and 0.6x both returned2.1x); simple division by the named multiplier is wrong. Hedge adjusted schedules are unknown. A probability over100% means unattainable, returned as None rather than clipped to100%.', '', 'DK example: a50¢ ticket needs45.4545% joint hit probability with a20% profit boost; a20% total-return boost would need41.6667%. At8 equal independent legs these are90.6152% and89.6341%, respectively. These conventions are alternatives, not confirmation of offer terms. Fees increase break-even.','', 'PrizePicks Power references (minimum guarantees from research/library/PARLAY_MATH_DEEP.md):2=3x,3=6x,4=10x,5=20x,6=37.5x. Standard Flex minimum-guarantee references (hits descending) are 2:2/.5, 3:3/1, 4:6/1.5, 5:10/2/.4, 6:25/2/.4; omitted tiers zero. Goblin/Demon adjusted schedules remain unknown until supplied. No leaderboard return is treated as a guaranteed payout.','', 'API: `parlay_lab.payout_math.gross_ev`, `symmetric_break_even`, `conditional_break_even`, `swap_break_even`, `qualify_leg`; `dabble_payouts.exact_leg_qualification` delegates to exact schedule math. Legacy Hedge approximations remain backward-compatible and are not the qualification API. Proposed paper display hook is I_SHARED_HOOK.diff.']
    lines += ['', '| PrizePicks standard reference | Picks | Equal-leg break-even |', '|---|---:|---:|']
    for mode in ['power','flex']:
        for n in range(2,7):
            lines.append(f'| {mode} | {n} | {symmetric_break_even(n,prizepicks_schedule(n,mode)):.4%} |')
    # Render DK thresholds from calculation rather than hard-coded prose.
    for i,line in enumerate(lines):
        if line.startswith('DK example:'):
            a=report['dk_predictions']['profit_boost_20pct_50cent_ticket'];b=report['dk_predictions']['return_boost_alternative']
            lines[i]=f"DK example: a 50¢ ticket needs {a['joint_break_even']:.4%} joint hit with a 20% profit boost, or {b['joint_break_even']:.4%} with a total-return boost. At 8 equal independent legs: {a['symmetric_leg_break_even']:.4%} or {b['symmetric_leg_break_even']:.4%}. These are alternative conventions, not verified offer terms. Fees increase break-even."
    (OUT/'I_PAYOUT_MATH.md').write_text('\n'.join(lines)+'\n')
    print('Payout math complete; owner Hedge16 break-even',f'{owner:.4%}',flush=True)
if __name__=='__main__':main()
