"""Condense computed tables; run after own_research.py."""
from pathlib import Path
import re,json
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
text=(P/'OWN_DETAILS.md').read_text();sections=re.split(r'(?=## \d+\.)',text)
S={int(re.match(r'## (\d+)',s)[1]):s for s in sections if s.startswith('## ')}
def tables(s):return re.findall(r'^\|.*(?:\n\|.*)*',s,re.M)
def md(d):
 def f(v):return f'{v:.4f}' if isinstance(v,(float,np.floating)) else str(v)
 return '| '+' | '.join(map(str,d.columns))+' |\n| '+' | '.join(['---']*len(d.columns))+' |\n'+'\n'.join('| '+' | '.join(f(x) for x in r)+' |' for r in d.itertuples(index=False,name=None))
def sentence(s,p):return next(x for x in s.splitlines() if x.startswith(p))
a=['# Own quantitative findings',
'Computed from local read-only data. Reproduce with `OPENBLAS_NUM_THREADS=1 python3 own_research.py` then `python3 own_summarize.py`. All generated files stay in this directory. Full methods, every comparison and CI: [OWN_DETAILS.md](OWN_DETAILS.md). Threshold reliability: [own_reliability.csv](own_reliability.csv). No odds or real market lines were available.',
'All rolling inputs exclude the current game. Learned parameters use earlier training partitions. NHL position-prior fallback was corrected to use earlier dates rather than the existing script’s full-sample position average. CIs are normal 95% intervals clustered by game; NFL delta intervals cluster by season-week. These are observational forecasts, not causal estimates. Confidence labels below describe evidence in this sample, not betting profitability.']
a+=['## 1. NHL back-to-backs',sentence(S[1],'Skater baseline:'),sentence(S[1],'Skater evaluation')]
for label,t in zip(['Skater SOG','Team SOG','Starting goalie saves'],tables(S[1])):a += [label,t]
a += [sentence(S[1],'B2B goalie change:'),'**Conclusion: small skater effect, larger team effect; goalie starter selection matters. Confidence: moderate descriptively, low causally.** Model: include own/opponent rest flags and announced goalie identity; do not turn these raw residuals directly into causal penalties.']
a += ['## 2. NHL distributions',sentence(S[2],'Train 2024'),tables(S[2])[0],
'**Conclusion: mild overdispersion; NB improves slightly, raw L10 hit fractions are much worse. Confidence: moderate.** Model: NB2 with the fitted alpha and unchanged player mean is the probability candidate. Use `P(SOG>=k)=NB.sf(k-1,1/alpha,1/(1+alpha*mu))`; recalibrate on later seasons before pricing. The full decile table is in the linked reliability CSV and detailed report. Empirical rates of zero/one are clipped to avoid infinite scoring loss, not treated as certainty.']
a += ['## 3. NHL opponent shots allowed',sentence(S[3],'Fit 2024'),
'**Conclusion: a small held-out gain, not a major edge. Confidence: moderate.** Model candidate: `mu * (shrunk_opponent_allowed / earlier_league_mean)^0.8621`, with the exponent fitted on the earlier season only. Keep the 10-game shrinkage; require replication before deployment.']
a += ['## 4. NBA recency and hit rates',sentence(S[4],'Played means')]
n=pd.read_csv(P/'own_nba_mae.csv');pv=n.pivot(index='stat',columns='predictor',values='MAE').reset_index();a += ['MAE on the same eligible rows:',md(pv)]
a += ['EWMA uses a 10-appearance half-life. Minutes×rate uses prior cumulative production / prior cumulative minutes × prior L5 minutes. No fitted weights are needed for these forecasts.',
'Hit-rate test: synthetic line `floor(prior same-season mean)+0.5`; measure each of the prior 10 outcomes against that upcoming line. Logistic train before 2026-02-01, test from that date onward; controls prior mean, mean-minus-line and L5 minutes.',tables(S[4])[1]]
a += [x for x in S[4].splitlines() if ': test L10' in x]
a += ['**Conclusion: use EWMA for points, rebounds and PRA; minutes×rate narrowly wins assists. L10 hits add modest information beyond mean, but a 70% history is not a 70% future probability. Confidence: moderate for forecasts, low for synthetic-line betting inference.** Keep a calibrated hit-rate feature as a candidate; never use the raw fraction as a fair price. Winner selection on this evaluation still needs a new validation window.']
a += ['## 5. NBA usage redistribution',sentence(S[5],'Pregame roster proxy:'),sentence(S[5],'Absence team-events='),'Participating teammates versus their own earlier team-season averages:',tables(S[5])[0]]
u=pd.read_csv(P/'own_nba_absences.csv');events=u.groupby('event').first();v=u[u.played];af=events.absFGA.sum();ap=events.absPts.sum();starter=v[v.role=='starter'];parts=[]
for role,g in v.groupby('role'):
 parts.append([role,len(g),g.FGA.sum()/af,g.points.sum()/ap,g.FGA.sum()/v.FGA.sum(),g.points.sum()/v.points.sum()])
a += ['Conditional-on-participation net gains, divided by missing top-player baseline production (not a causal conserved allocation):',md(pd.DataFrame(parts,columns=['historical role','rows','FGA / missing FGA','points / missing points','share of participant FGA gain','share of participant points gain']))]
# Compare proportional allocation among participants, keeping all-roster pregame denominator.
slope=(v.expectedFGA*v.FGA).sum()/(v.expectedFGA**2).sum()
a += [f'Among participants, usage-proportional model slope={slope:.4f}; MAE={np.mean(abs(v.FGA-v.expectedFGA)):.4f}, versus zero-change MAE={np.mean(abs(v.FGA)):.4f}. This is a descriptive test conditioned on actual participation. Including all proxy-roster nonparticipants as zero changes the net FGA/missing-FGA ratio to {u.FGA.sum()/af:.4f} and points ratio to {u.points.sum()/ap:.4f}; concurrent absences and roster inference dominate that accounting.',
'**Conclusion: participating bench players gain more minutes and production than remaining historical starters; simple proportional redistribution is not a reliable allocation rule here. Confidence: low.** Model: require timestamped confirmed absences and a reliable active roster, then model minutes and usage separately. Do not deploy a fixed absorption percentage from these boxscores. Other absent teammates and new/low-history players prevent a full-team production conservation estimate.']
a += ['## 6. NBA back-to-backs',sentence(S[6],'Prior own'), 'Minutes:',tables(S[6])[0],'Points:',tables(S[6])[1],
'**Conclusion: participating players show positive residuals, not a blanket fatigue penalty. Confidence: moderate descriptively, low causally.** Model: estimate availability separately from minutes given participation; test rest flags there. The positive result can reflect selection, season trend, opponent mix or schedule composition.']
a += ['## 7. NFL usage versus production',sentence(S[7],'REG only.')]
f=pd.read_json(P/'own_nfl_metrics.json');keep=[]
for pos in ['WR','TE','RB']:
 for target in ['targets','receiving_yards']:
  z=f[(f.position==pos)&(f.outcome==target)]
  best=z.loc[z.MAE.idxmin()];keep.append(best)
a += ['Lowest MAE single-feature affine-calibrated forecasts (full L1/L3/STD comparisons, uncalibrated baselines and slopes are in the detailed report):',md(pd.DataFrame(keep)[['position','outcome','feature','test n','MAE','R2']])]
z=f[(f.outcome=='receiving_yards')&f.feature.isin(['targets_l3','receiving_yards_l3','targets_std','receiving_yards_std'])]
a += ['Direct usage-versus-production comparison for future receiving yards:',md(z[['position','feature','test n','MAE','R2']]),
'**Conclusion: L3 targets beat L3 yards for receiving yards in every position, but season-to-date yards slightly beat season-to-date targets for WR/TE; RB favors usage. Confidence: moderate.** “Usage beats production” is not universal. Model: prior target share × prior team attempts for targets; retain both volume and production for yards, with position-specific coefficients. These affine conversions are learned on train only, so targets and yards are compared in matching outcome units.']
a += ['## 8. NFL defense versus position',sentence(S[8],'Opponent prior'),tables(S[8])[0],
'**Conclusion: no convincing incremental DvP benefit; all delta-MAE CIs include zero. Confidence: moderate for this specification.** Model: default these receiving-yard DvP coefficients to zero. Do not use a full-season position ranking as a pregame adjustment. The baseline already includes L3 targets, STD targets, STD yards, and STD share × earlier team attempts.']
(P/'OWN_FINDINGS.md').write_text('\n\n'.join(a)+'\n')
print('Wrote OWN_FINDINGS.md; participant absorption and proportion checks computed from saved event rows.')
