import csv,json,collections,math
def f(x):
    try:
        v=float(x); return v if v==v else None
    except: return None
PS_ALL=list(csv.DictReader(open('pair_stats.csv')))
LEG={x['key']:x for x in PS_ALL if x['grp']=='legacy'}
PS=[x for x in PS_ALL if x['grp']!='legacy']
OOS={(x['key'],x['grp']):x for x in csv.DictReader(open('oos_stats.csv'))}
RU=list(csv.DictReader(open('rollup_stats.csv')))
STRUCT={'same_player_ladder_nested','same_player_same_stat_opp_side_nested','game_total_pair','same_team_ml_spread','opposite_teams_ml_spread'}
NOTE={'same_player_ladder_nested':'two rungs of the same player stat ladder (nested)','same_player_same_stat_opp_side_nested':'YES on one rung + NO on another rung of the same player stat (window leg)',
 'game_total_pair':'two thresholds of the same game total (nested)','same_team_ml_spread':'moneyline/spread legs on the same team (logically linked)','opposite_teams_ml_spread':'moneyline/spread legs on opposing teams (logically linked)'}
rules=[]
for x in PS:
    n=int(x['n']); 
    if n<(30 if x['grp']=='kalshi' else 8): continue
    o=OOS.get((x['key'],x['grp']))
    r=dict(scope=('Bet Placer (Kalshi)' if x['grp']=='kalshi' else 'Dabble Picks'),grp=x['grp'],sport=x['sport'],relation=x['relation'],legs=x['labels'],n_pairs=n,n_games_or_dates=int(x['n_clusters']),
      joint_hit=f(x['joint']),independence_product=f(x['indep']),lift=f(x['lift']),lift_ci95=[f(x['lift_lo']),f(x['lift_hi'])],phi=f(x['phi']),phi_ci95=[f(x['phi_lo']),f(x['phi_hi'])],
      lift_vs_ask=f(x['lift_vs_ask']),lift_vs_ask_ci95=[f(x['lift_vs_ask_lo']),f(x['lift_vs_ask_hi'])],structural=x['relation'] in STRUCT)
    lg=LEG.get(x['key'])
    if lg and int(lg['n'])>=30: r['legacy_replication']=dict(n_pairs=int(lg['n']),n_games=int(lg['n_clusters']),lift=f(lg['lift']),phi=f(lg['phi']),phi_ci95=[f(lg['phi_lo']),f(lg['phi_hi'])],same_sign_as_dec=(f(lg['phi'])*f(x['phi'])>0) if f(lg['phi']) is not None and f(x['phi']) is not None else None)
    if o:
        r['oos']=dict(n_fit=int(o['n_fit']),n_test=int(o['n_test']),phi_fit=f(o['phi_fit']),phi_test=f(o['phi_test']),lift_fit=f(o['lift_fit']),lift_test=f(o['lift_test']),same_sign_phi=(o['same_sign_phi']=='True') if o['same_sign_phi']!='' else None)
    phi=r['phi']; lo,hi=r['phi_ci95']; ll,lh=r['lift_ci95']
    oosok=None
    if o and int(o['n_fit'])>=50 and int(o['n_test'])>=50: oosok=r['oos']['same_sign_phi']
    firm=(n>=100 and r['n_games_or_dates']>=10 and oosok is True and x['relation']!='unrelated_ctrl')
    rec='ok'; why='no dependence distinguishable from zero'
    if x['relation']=='unrelated_ctrl': rec='control'; why='unrelated-leg control (same date, different game): should be ~1.0'
    elif phi is not None and lo is not None and hi is not None:
        if r['structural']:
            if phi>=0.3 and lo>0: rec='avoid'; why='redundant/overlapping legs: '+NOTE[x['relation']]+' (joint is far above product only because one leg largely implies the other; do not count both as separate probability)'
            elif phi<=-0.1 and hi<0: rec='avoid'; why='partly mutually exclusive: '+NOTE[x['relation']]+' (joint below the independence product)'
            else: rec='caution'; why='logically linked legs ('+NOTE[x['relation']]+'); price the pair jointly, never as independent'
        else:
            if phi<=-0.10 and hi<0 and lh is not None and lh<0.99: rec='avoid'; why='negative overlap: joint hit rate below independence product, CI excludes 0'
            elif phi<=-0.05 and hi<0: rec='caution'; why='mild negative overlap (CI excludes 0), joint a few % below product'
            elif phi>=0.10 and lo>0:
                if r['lift_vs_ask'] is not None and r['lift_vs_ask']>1.03: rec='favor'; why='positive dependence beyond price-implied independence'
                else: rec='ok'; why='positive dependence vs realized marginals, but NOT above the price-implied independence product (no pricing edge)'
            elif phi>=0.05 and lo>0: rec='ok'; why='mild positive dependence (not a pricing edge)'
    if x['relation']=='unrelated_ctrl': firm=False
    r['recommendation']=rec; r['why']=why; r['confidence']='firm' if firm else 'tentative'
    r['tentative_reason']=None if firm else ('n_pairs<100 or <10 games' if (n<100 or r['n_games_or_dates']<10) else ('not stable out-of-sample or not testable in both halves' if oosok is not True else 'control'))
    rules.append(r)
order={'avoid':0,'caution':1,'favor':2,'ok':3,'control':4}
rules.sort(key=lambda r:(r['grp'],order[r['recommendation']],0 if r['confidence']=='firm' else 1,-r['n_pairs']))
ru=[dict(level=x['level'],grp=x['grp'],sport=x['sport'],relation=x['relation'],legs=x['labels'],n_pairs=int(x['n']),n_clusters=int(x['n_clusters']),lift_vs_class_marginals=f(x['lift_vs_class']),ci95=[f(x['lo']),f(x['hi'])],lift_vs_ask=f(x['lift_vs_ask'])) for x in RU if x['level']=='ALL_LABELS']
T=list(csv.DictReader(open('ticket_joint.csv')))
doc=dict(generated='2026-12-09 PT',status='DRAFT v2 - refreshed through Dec 8 slate; paper analysis only',
 method=dict(unit='pairs of graded legs in the same game (props, game lines); one rung per player/stat/side except nested-ladder groups',
   joint='actual both-hit rate; independence = mean(A)*mean(B) over the group; lift=joint/independence; phi=correlation; lift_vs_ask = joint / mean(ask_a*ask_b) (Kalshi only, includes the market vig/miscalibration)',
   ci='95% percentile bootstrap resampling games (clusters); controls cluster by date',
   oos='fit/test split by date: Kalshi fit<=2026-12-05, test 2026-12-06..08; Dabble fit<=2026-10-30, test later; legacy Oct-Nov real-ticket legs used as an extra replication set (legacy_replication field)',
   confidence='firm = n>=100 pairs, >=10 games, and same-sign phi in both halves; else tentative',
   caveats=['Same-game legs share a game state, so many pairs per game are not independent samples; CIs resample whole games.','Kalshi data is Dec 1-7 2026 only (about 6 slates); Dabble data is Oct 21-Nov 29 2026, mostly UNDER-type legs, with no market prices.','Leg selection is biased (Forward Tracker keeps model p>=0.70; real tickets are builder-selected).','Controls show lift_vs_class baseline up to ~1.02-1.08 from price heterogeneity; use lift_vs_ask for Kalshi and compare to controls.']),
 rules=rules,dabble_rollups=ru)

doc['pairing_rules']=dict(
 bet_placer_kalshi=[
  dict(id='BP1',rule='Never combine two rungs of the same player stat, YES+NO on rungs of one stat, two thresholds of one game total, two spreads on one team, ML+spread on same team, or ML+opposing-team spread: treat as one leg.',evidence='structural; OOS held; phi +0.37..+0.81 or -0.18..-0.23',confidence='firm'),
  dict(id='BP2',rule='NBA same player, different stats: do not mix conflicting directions (points YES+threes NO, points NO+threes YES, points YES+rebounds NO, rebounds YES+threes NO).',evidence='joint 3-5% below product, phi -0.17..-0.22, OOS same sign',confidence='firm'),
  dict(id='BP3',rule='NBA same player aligned pairs allowed and mildly favored (points YES+threes YES strongest, assists YES+rebounds YES, points YES+rebounds YES, points NO+threes NO); price jointly, not as independent.',evidence='lift 1.03-1.12; ~20-26 games each',confidence='firm by criteria, few games'),
  dict(id='BP4',rule='NBA teammates: at most 2 assists-NO legs per team per ticket; avoid teammate assists YES+points NO and rebounds NO+rebounds NO co-legs; other NBA teammate/opponent prop pairs are independent.',evidence='phi -0.11/-0.08/-0.06; OOS same sign',confidence='firm (small effect)'),
  dict(id='BP5',rule='NHL points NO on teammates: allowed, no negative overlap (phi +0.14, lift vs ask 0.99): no extra credit. Do not pair a teammate points YES against points NO. Opposing-team points NO independent.',evidence='n=3125 pairs/39 games; YES-vs-NO cell n=157/11 games phi -0.21',confidence='NO+NO firm; YES-vs-NO tentative'),
  dict(id='BP6',rule='NCAAB spread NO + total YES/NO same game: independent within error (phi -0.03/-0.05); no ban needed.',evidence='n 7763/7300 pairs, ~199 games',confidence='firm'),
  dict(id='BP7',rule='For tickets with 25+ same-game pairs take no positive correlation credit; apply only negative-pair penalties.',evidence='pairwise approximation unreliable at 100+ pairs',confidence='method caveat')],
 dabble_picks=[
  dict(id='DP1',rule='One leg per player; never two rungs/sides of the same stat.',evidence='structural rule imported from Kalshi data',confidence='firm (logic)'),
  dict(id='DP2',rule='NBA "less" legs in the same game (teammates or opponents): cap at 2 per game per slip; spread across games.',evidence='roll-up lift 0.89 (0.64-1.24) teammates n=329, 0.77 (0.57-1.03) opponents n=418; CI includes 1',confidence='tentative'),
  dict(id='DP3',rule='NHL teammates points/assists "less": no penalty needed (lift 0.99, 0.79-1.16); do not combine "less" and "more" on teammates points.',evidence='Dabble n=109 pairs; Kalshi NHL analogue phi -0.21 n=157',confidence='tentative'),
  dict(id='DP4',rule='Need ~300 pairs and 30 games per cell for firm Dabble rules; log game/team ids, opening prices and both sides.',evidence='cells have 1-35 pairs',confidence='n/a')])

json.dump(doc,open('correlation_rules.json','w'),indent=1)
print(len(rules),collections.Counter((r['grp'],r['recommendation'],r['confidence']) for r in rules))
