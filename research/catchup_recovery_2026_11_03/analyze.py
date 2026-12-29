"""Write explicit normal-strike scorecards and receipt-based failure diagnostics."""
from collections import Counter,defaultdict
import csv
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from research.dabble_tracking.grade_dabble import wilson

HERE=Path(__file__).resolve().parent


def save(name,value):
    with (HERE/name).open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')


def main():
    d=json.loads((HERE/'grading_v2/dabble_grades.json').read_text())
    k=json.loads((HERE/'grading_v3/kalshi_grades.json').read_text())
    benchmarks={'sportsbook_minus110':110/210,'dabble_two_pick_3x_independent':1/math.sqrt(3),
                'dabble_16_hedge_standard_independent':d['break_even']['hedge']['16']}
    rows=[]
    for cohort,source in [('delivered_unique',d['scorecard']),('standard_payout_delivered',d['standard_payout_delivered_scorecard']),
                          ('normal_board_Dabble',d['normal_line_comparisons']['Dabble']),('normal_board_Kalshi',d['normal_line_comparisons']['Kalshi'])]:
        for r in source:
            row=dict(cohort=cohort,sport=r['league'],stat=r['market'],side=r['side'],wins=r['wins'],n=r['n'],
                hit_rate=r['hit_rate'],wilson_low=r['wilson_95'][0],wilson_high=r['wilson_95'][1],unresolved=r['unresolved'],void=r['void'],push=r['push'])
            for name,be in benchmarks.items():
                row[name+'_reference']=be
                row[name+'_above_95']=bool(row['n'] and row['wilson_low']>be)
            rows.append(row)
    with (HERE/'normal_line_scorecard.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    lines=['# More / Less accuracy through November 3','','Exact normal strikes; no easy-alt hit rates substituted. Delivered picks are deduplicated by sport/event/player/stat/line/side/period. Board rows are first pregame forecasts at a saved Dabble normal strike; they are not placed bets.','',
       'Wilson 95% intervals are marginal descriptions, not game-cluster trading confidence intervals. Shared games, repeated players and opposite sides are dependent.','',
       f"Reference break-even: -110 = {benchmarks['sportsbook_minus110']:.2%}; independent two-pick 3x = {benchmarks['dabble_two_pick_3x_independent']:.2%}; saved standard 16-pick Hedge tiers = {benchmarks['dabble_16_hedge_standard_independent']:.2%}.",
       'The 16-pick reference includes partial tiers. Adjusted taps, correlated entries and Kalshi asks/fees require the actual ticket payout; these references do not certify profit.','']
    for cohort in ['delivered_unique','standard_payout_delivered','normal_board_Dabble','normal_board_Kalshi']:
        lines.extend([f'## {cohort}','','| Sport | Stat | Side | W / N | Hit rate | Wilson 95% | Lower bound > standard 16 Hedge reference |','|---|---|---|---:|---:|---|---|'])
        for r in rows:
            if r['cohort']!=cohort:continue
            rate=f"{r['hit_rate']:.1%}" if r['n'] else '—'
            ci=f"{r['wilson_low']:.1%}–{r['wilson_high']:.1%}" if r['n'] else '—'
            lines.append(f"| {r['sport']} | {r['stat']} | {r['side']} | {r['wins']}/{r['n']} | {rate} | {ci} | {r['dabble_16_hedge_standard_independent_above_95']} |")
    with (HERE/'SCORECARD.md').open('x') as f:f.write('\n'.join(lines)+'\n')
    groups=defaultdict(list);unique={}
    for t in k['tickets']:
        for r in t['legs']:
            key=(r['ticker'],r.get('side','yes'),bool(r.get('live')))
            unique.setdefault(key,r)
    for r in unique.values():
        if r['result'] in ('win','loss'):
            groups[('live' if r.get('live') else 'pregame',r['ticker'].split('-')[0])].append(r)
    forensic=[]
    for key,rs in sorted(groups.items()):
        wins=sum(r['result']=='win' for r in rs)
        forensic.append(dict(mode=key[0],series=key[1],n=len(rs),wins=wins,hit_rate=wins/len(rs),wilson_95=wilson(wins,len(rs)),
            losing_legs=[dict(player=r.get('player'),team=r.get('team'),leg=r.get('leg'),ticker=r['ticker']) for r in rs if r['result']=='loss']))
    pricing=[]
    for t in k['tickets']:
        pricing.append({name:t.get(name) for name in ['tag','unique_games','maximum_legs_same_game','posted_multiplier','actual_prefee_multiplier','actual_allin_multiplier','maker_fraction_of_posted']})
    # User's observed quote-retention range is a stress input, not a fit on
    # accepted receipts, and not an executable maker quote for a new combo.
    scenarios=[dict(posted=posted,retention=retention,executable=False,prefee_multiplier=posted*retention,break_even_before_fees=1/(posted*retention))
       for posted in [250,500,1000] for retention in [.22,.70,.80,.90]]
    totals={}
    for dateprefix in ['nov2','NOV3']:
        ts=[t for t in k['tickets'] if dateprefix.lower() in Path(t['path']).name.lower()]
        totals[dateprefix]=dict(tickets=len(ts),status=dict(Counter(t['status'] for t in ts)),saved_stake=sum(t['receipt']['stake'] for t in ts),
           confirmed_parent_settlements=sum(t['official_payout'] is not None for t in ts),official_payout=sum(t['official_payout'] or 0 for t in ts),
           pending_component_legs=sum(t['counts'].get('pending',0) for t in ts))
    save('receipt_forensics.json',dict(totals=totals,unique_leg_forensics=forensic,receipt_pricing=pricing,pricing_scenarios=scenarios,
       portfolio_note='Overlapping tickets share failures. One physical game per ticket avoids same-game stacking; separate tickets still share outcomes. No new round-robin ROI or independent joint probability is claimed without actual joint quotes.'))
    print('scorecard cells',len(rows),'unique settled leg types',len(forensic),'totals',totals)


if __name__=='__main__':main()
