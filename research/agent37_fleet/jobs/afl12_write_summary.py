#!/usr/bin/env python3
import json
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl12_steam_maker_and_leadlag'
S=json.load(open(O/'summary.json'));C=json.load(open(O/'candidates.json'));T=S['tracks']
out=[]
def add(s=''):out.append(s)
def f(x,d=2):
 return '—' if x is None else format(float(x),'.'+str(d)+'f')
def p(x):return '—' if x is None else format(100*float(x),'+.1f')+'%'
def r(x):return '—' if x is None else format(100*float(x),'.1f')+'%'
def table(h,rows):
 add('| '+' | '.join(h)+' |');add('|'+'---|'*len(h))
 for row in rows:add('| '+' | '.join(str(x).replace('|',' / ') for x in row)+' |')
 add()
b=S['batch'];v=S['verification'];mt=S['multiple_testing']
add('# AFL-12 — Post-steam maker orders, sportsbook lead-lag, historical odds, and Dabble');add()
add('Research and paper trading only.');add()
add('- Main batch: '+b['batch_id']+'; initial success '+str(b['initial_succeeded'])+'/36. Retry batch: '+b['retry_batch_id']+'; retry success '+str(b['retry_succeeded'])+'/7. Final success: '+str(b['succeeded'])+'/36.')
add('- Deleted sandboxes across main and retry: '+str(b['deleted'])+'; cleanup errors: '+str(b['cleanup_errors'])+'.')
add('- Estimated total cost including cloud staging: USD '+f(b['total_cost_usd'],4)+'; remaining balance: USD '+f(b['balance_usd'],4)+'.')
add('- Maximum date: '+v['max_game_date']+'; rows on or after 2026-12-27: '+str(v['rows_ge_2026_12_27'])+'; protected databases staged: 0.')
add('- Chronological folds: '+str(v['walk_forward_folds'])+'; game overlap: '+str(v['fold_game_overlap'])+'.')
add('- Logged tests: '+str(mt['tests'])+'; BH passes: '+str(mt['bh_pass'])+'; Bonferroni passes: '+str(mt['bonferroni_pass'])+'; **promoted: '+str(mt['promoted'])+'**.');add()

def mr(label,x):
 m=x['maker']
 return [label,x['posted'],x['filled'],r(x['fill_rate']),f(x['adverse_selection_pp']),f(x['winner_loser_fill_ratio']),p(m.get('roi')),p(x['zero'].get('roi')),f(m.get('t_game'))+' / '+f(m.get('t_date')),p(m.get('first_half_roi'))+' / '+p(m.get('second_half_roi')),p(m.get('lodo_min'))+' to '+p(m.get('lodo_max')),p(m.get('ex_top'))]
mh=['Configuration','Posted','Fills','Fill rate','Adverse pp','W/L fill ratio','Maker ROI','Zero-fee ROI','t game / date','Half 1 / half 2','LODO','Ex top payout']
add('## Track 1 — Post-steam passive bidding and cancellation');add()
add('AFL-11 compares the earliest pregame quote with the earliest quote within 90 minutes of tipoff. The new rule posts at the first upward threshold crossing at least 30 or 60 minutes before tipoff. Fills require a later pregame ask at or below the resting limit. Primary cells require three subsequent valid pregame observations; this is a retrospective coverage filter. Pooled results exclude NCAAB shadow data. If a snapshot both crosses the limit and triggers cancellation, the primary simulation counts the fill.');add()
add('Adverse selection = mean (outcome − posting midpoint) for filled orders minus the same value for unfilled orders.');add()
add('### AFL-11 reproduction and decomposition');add()
table(mh,[mr(c['signal']+' | '+c['coverage'],c['result']) for c in T['T1']['cells'] if c['window']=='afl11' and c['placement']=='bid'])
add('### Causal first-trigger results');add()
cs=sorted(T['T1']['cells'],key=lambda c:(c['window'],c['signal'],c['placement'],c['guard'],c['coverage']))
table(mh,[mr(' | '.join([c['window']+'m',c['signal'],c['placement'],c['guard'],c['coverage']]),c['result']) for c in cs if c['scope']=='POOLED' and c['window'] in ['30','60'] and not c.get('variant') and c['rule']=='cross'])
add('### By sport');add()
cs=sorted(T['T1']['cells'],key=lambda c:(c['scope'],c['window'],c['signal']))
table(mh,[mr(' | '.join([c['scope'],c['window']+'m',c['signal']]),c['result']) for c in cs if c['scope']!='POOLED' and c['window'] in ['30','60'] and c['placement']=='bid' and c['guard']=='none' and c['rule']=='cross' and c['coverage']=='ge3'])
add('### Delayed entry');add()
table(mh,[mr(' | '.join([c['window']+'m',c['signal'],c['placement']]),c['result']) for c in T['T1']['cells'] if c.get('variant')=='delayed_one_quote'])

add('## Track 2 — Sportsbook-to-Kalshi lead-lag');add()
add('Entries occur at the first Kalshi quote at or after the sportsbook move, before the conservative contract tipoff. Sportsbook sources are kept separate. Coverage is limited because many sportsbook observations occur after the Kalshi contract tipoff, and many contracts have only one sportsbook observation. The supplemental consensus dataset excludes observations after the earlier of the two recorded start times.');add()
table(['Shard','Sportsbook rows','Matched contracts','Repeated series','Aligned events'],[[k,c.get('sportsbook_rows'),c.get('matched_contracts'),c.get('series_with_two_sportsbook_times',0),c.get('aligned_events')] for k,c in T['T2']['coverage'].items()])
rows=[]
for c in T['T2']['cells']:
 if c['scope']=='POOLED' and c['books']=='consensus2+' and c['n']:
  a=c['taker'];m=c['bid'];q=c['bid+0.01']
  rows.append([c['dataset'],c['source'],c['maxlag'],c['signal'],c['n'],p(a.get('roi')),f(a.get('t_game'))+' / '+f(a.get('t_date')),m['filled'],p(m['maker'].get('roi')),q['filled'],p(q['maker'].get('roi'))])
table(['Data','Source','Lag m','Signal','Entries','Taker ROI','Taker t game/date','Bid fills','Bid ROI','Bid+1c fills','Bid+1c ROI'],rows)
add('Empty cells remain logged in the ledger. Baseline cells that include both sides of a contract have artificially reduced variance and should not be interpreted as precise estimates.');add()

add('## Track 3 — Multi-season historical sportsbook audit');add()
add('Real sportsbook prices are primary; translated proxies and Kalshi prices are separate. Market-anchored residual logistic models train only on earlier dates. Multi-season datasets use expanding season folds; single-season datasets use chronological blocks. Edge is predicted probability minus executable implied price.');add()
table(['Sport','Dataset','Price type','Market','Rows','OOS','Games','Model Brier','Market Brier'],[[c['sport'],c['dataset'],c['price_type'],c['market'],c['rows'],c.get('oos_rows',0),c['games'],f(c.get('brier_model'),4),f(c.get('brier_market'),4)] for c in T['T3']['coverage']])
for pt in ['real_sportsbook','translated_proxy','kalshi']:
 add('### '+pt+(' — primary' if pt=='real_sportsbook' else ' — nonprimary'));add()
 rows=[]
 for c in T['T3']['cells']:
  if c['price_type']!=pt:continue
  if pt=='real_sportsbook':
   if not c['rule'].startswith('wf_edge>') or 'one_per_game' in c['rule']:continue
  elif c['rule'] not in ['baseline_all','wf_edge>0.04']:continue
  x=c['result'];bs=x.get('by_season',{})
  rows.append([c['sport'],c['dataset'],c['market'],c['rule'],x.get('n',0),x.get('games',0),p(x.get('roi')),f(x.get('t_game'))+' / '+f(x.get('t_date')),p(x.get('first_half_roi'))+' / '+p(x.get('second_half_roi')),p(x.get('ex_top')),str(sum(1 for z in bs.values() if z.get('roi') is not None and z['roi']>0))+'/'+str(len(bs))])
 table(['Sport','Dataset','Market','Rule','Bets','Games','ROI','t game/date','Half 1 / half 2','Ex top','Positive seasons'],rows)
add('### Walk-forward exports without executable prices');add()
agg={}
for c in T['T3']['unpriced']:
 a=agg.setdefault((c['sport'],c['dataset']),[0,0.,0.]);a[0]+=c['n'];a[1]+=c['n']*c['brier_base'];a[2]+=c['n']*c['brier_model']
table(['Sport','Dataset','Rows','Base Brier','Model Brier'],[[*k,a[0],f(a[1]/a[0],4),f(a[2]/a[0],4)] for k,a in sorted(agg.items())])

add('## Track 4 — Dabble multipliers and realized adjustments');add()
D=T['T4'];inv=D['35']
add('Inventoried '+str(inv['inventory_files'])+' files; staged '+str(inv['meta'].get('legs'))+' leg records, '+str(inv['meta'].get('slips'))+' saved slips, and '+str(D['30']['entries'])+' actual entries.');add()
rows=[]
for source,hs in [('actual entries',D['30']['haircuts']),('saved slips',D['31']['haircuts'])]:
 for h in hs:
  if h.get('measure','displayed')!='displayed':continue
  rows.append([source,h['mode'],h['k'],h['ratio']['n'],f(h['ratio'].get('median'),3),r(h.get('median_haircut')),r(h.get('standard_break_even')),r(h.get('adjusted_break_even'))])
table(['Source','Mode','Legs','N','Median displayed/standard','Median haircut','Standard p*','Adjusted p*'],rows)
add('Break-even p* assumes independent, equal-probability legs. Adjusted hedge tiers are scaled by the displayed-to-standard top-multiplier ratio.');add()
table(['Actual entries','Settled','Stake USD','Returned USD','ROI','Ex top payout'],[[x['group'],x['result'].get('n',0),f(x['result'].get('stake')),f(x['result'].get('returned')),p(x['result'].get('roi')),p(x['result'].get('ex_top'))] for x in D['30']['roi']])
add('Most actual partial payouts are estimated or reconstructed. All settled actual entries are 16-leg Hedge slips. The two recorded All-In entries are 12-leg and unsettled. No settled actual 2–6 leg All-In slips were available.');add()
table(['Saved slips','Size','Pricing','N','Flat ROI','Ex top payout'],[[x['cohort'],x['band'],x['pricing'],x['result']['n'],p(x['result'].get('roi')),p(x['result'].get('ex_top'))] for x in D['31']['roi'] if x['result'].get('n',0)])
add('Saved-slip standard returns are counterfactual. The paper cohort includes a 16/16 paper winner, and at least one saved paper slip was delivered after some games had started. Adjusted saved-slip returns use displayed multipliers when available and otherwise the product of logged or estimated leg multipliers. Two saved slips have a suspicious 1x multiplier parsed from their titles. Prefer actual-entry results.');add()
table(['Leg source','Kind','Rows','With multiplier','Median','Mean','Below 1','Graded','Hit rate'],[[x['origin'],x['kind'],x['rows'],x['multiplier']['n'],f(x['multiplier'].get('median')),f(x['multiplier'].get('mean')),r(x.get('fraction_below_one')),x['graded'],r(x.get('hit_rate'))] for x in D['32']['legs'] if x['sport']=='ALL'])
add('### Standard and illustrative adjusted break-even probabilities');add()
table(['Mode','Legs','Standard x','Standard p*','75% of standard','50%','25%','10%'],[[x['mode'],x['k'],f(x['standard'],1),r(x['standard_break_even']),r(x['scenarios']['0.75']),r(x['scenarios']['0.5']),r(x['scenarios']['0.25']),r(x['scenarios']['0.1'])] for x in D['33']['break_even']])
add('## Promotion');add()
if C['promoted_count']:
 for c in C['promoted']:add('- PROMOTED: '+c['track']+' '+c['hypothesis']+' — ROI '+p(c['level_effect']))
else:add('No hypothesis cleared the full promotion bar.')
add();add('Top paper-watch candidates:');add()
table(['Track','Hypothesis','N','Games','ROI','t game/date','BH q','Bonferroni'],[[c['track'],c['hypothesis'],c['n'],c['games'],p(c['level_effect']),f(c.get('t_game'))+' / '+f(c.get('t_date')),f(c.get('bh_q'),4),f(c.get('bonferroni_p'),4)] for c in C['paper_watch'][:15]])
add('## Recommendation for AFL-13');add()
add('Build a synchronized, denser pregame panel of sharp sportsbook and Kalshi quotes, reconciling the two recorded start times without using post-start information. Freeze any candidate rules before evaluating future paper data. Separately audit why the small, retrospectively selected AFL-11 subset with repeated quotes contains all of the original steam profit. Do not promote the current steam or lead-lag rules.')
(O/'summary.md').write_text('\n'.join(out)+'\n')
print('wrote summary.md')
