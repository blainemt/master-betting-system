"""Compact scoreboard from retained reports and measured local coverage."""
import json,sqlite3
from models.angles.harness import ROOT
from models.v2.runtime import shipped

def fmt(x):return f'{x:.4f}' if isinstance(x,(float,int)) else '—'
def interval(x):
 if not x:return 'CI unavailable'
 return f"[{fmt(x.get('lo'))}, {fmt(x.get('hi'))}]"
def run():
 angles=json.loads((ROOT/'models/angles/angles_results.json').read_text());cor=json.loads((ROOT/'data/correlations.json').read_text());games=json.loads((ROOT/'models/v2/games/results.json').read_text());lines=['# Model scoreboard','','Losses are retrospective, lower is better. Positive delta = baseline loss minus chosen.','CV columns: v1 / v2 chosen / current chosen (v3 or v4). WR6 uses clean season-2024 audit scores.','Holdout seasons: NBA 2025–26, NHL 2025–26, NFL 2025. All were examined in earlier model work.','Shipped means the existing prop runtime promotion rule; it does not establish wagering profit.','— means unavailable, never zero. Props use pseudo lines; games use archived closing thresholds.','']
 for lg in ['nba','nhl','nfl']:
  r=json.loads((ROOT/'models/v2'/lg/'results.json').read_text());old=json.loads((ROOT/'models/v2'/lg/'results_v2.json').read_text());lines += [f'## {lg.upper()} props','','| Market | Chosen family/version | CV LL v1 / v2 / chosen | Holdout LL v1 / chosen | Delta (95% CI) | Brier | Shipped |','|---|---|---|---|---|---|---|']
  for mk,e in r['markets'].items():
   base='v1' if lg=='nfl' else 'v1_baseline';b=e['families'][base];c=e['families'][e['chosen']];v=old['markets'][mk]['families'][old['markets'][mk]['chosen']];h=c.get('holdout') or {};bh=b.get('holdout') or {};delta=bh.get('logloss',0)-h.get('logloss',0);ci=c.get('holdout_ci_vs_baseline');diff=fmt(delta)+' '+interval(ci)
   if e['chosen']=='v4_angle_tilt':diff+='; prev '+fmt(c['holdout_ci_vs_previous']['diff'])+' '+interval(c['holdout_ci_vs_previous'])
   cvb,cvv,cvc=b['cv']['logloss'],v['cv']['logloss'],c['cv']['logloss']
   if mk=='targets6':
    clean=e['selection_audit']['correct_2024_scores'];cvb,cvv,cvc=clean['v1'],clean['ensemble'],clean[e['chosen']]
   lines.append(f"| {mk} | {e['chosen']} | {fmt(cvb)} / {fmt(cvv)} / {fmt(cvc)} | {fmt(bh.get('logloss'))} / {fmt(h.get('logloss'))} | {diff} | {fmt(h.get('brier'))} | {'yes' if mk in shipped(lg) else 'no'} |")
  lines += ['',f'### {lg.upper()} game lines versus closing market','','| Market | Chosen | CV LL | Holdout LL | Closing LL | Blend gain (95% CI) | Brier | Shipped |','|---|---|---|---|---|---|---|---|']
  for mk,e in games['leagues'][lg]['markets'].items():
   f=e['families'][e['chosen']];h=f.get('holdout') or {};blend=e.get('blend_analysis') or {};mh=(blend.get('holdout') or {}).get('market') or {};ci=(blend.get('holdout') or {}).get('logloss_improvement');gain=(fmt(ci.get('diff'))+' '+interval(ci)) if isinstance(ci,dict) else 'unavailable'
   lines.append(f"| {mk} | {e['chosen']} | {fmt(f['cv']['logloss'])} | {fmt(h.get('logloss'))} | {fmt(mh.get('logloss'))} | {gain} | {fmt(h.get('brier'))} | no (market edge unproven) |")
  rows=[x for x in angles['rows'] if x['league']==lg];kept=sum(x['verdict']=='kept' for x in rows);rejected=sum(x['verdict']=='rejected' for x in rows);un=sum(x['verdict']=='untestable' for x in rows);unc=sum(x['verdict']=='unconfirmed' for x in rows)
  with sqlite3.connect(ROOT/'data/master.db') as c:
   counts=c.execute("SELECT CASE WHEN market LIKE 'PROP:%' THEN 'prop' ELSE 'game' END,count(*),min(fetched_at),max(fetched_at) FROM quotes WHERE league=? GROUP BY 1",(lg,)).fetchall()
  lines+=['',f'Angles (test rows): {kept} kept; {rejected} rejected; {un} untestable; {unc} unconfirmed.']
  lines.append('Captured odds: '+('; '.join(f'{kind} {n:,} rows ({first[:10]} to {last[:10]})' for kind,n,first,last in counts) if counts else 'none')+'. No prop closing-price backtest coverage for CV/holdout.')
  highlights=[]
  for kind in ['points_threes','same_player','receptions_rec_yds','qb_wr','teammates_same_stat','prop_total','prop_team_ml']:
   v=cor['leagues'][lg].get(kind,{}).get('outcome',{})
   if v.get('value') is not None:highlights.append(f"{kind} r={v['value']:.3f}, n={v['n']:,} [{v['ci_lo']:.3f}, {v['ci_hi']:.3f}]")
  lines.append('Outcome correlations: '+'; '.join(highlights)+'.')
  pit=sum(v.get('pit') is not None and v['pit'].get('value') is not None for v in cor['leagues'][lg].values());lines.append(f'PIT correlations available for {pit} pair types; missing pairs retain runtime defaults.')
  lines.append('')
 lines += ['## Interpretation','','NFL game blends show no established improvement over closing prices. NBA/NHL archives lack a matched final-season closing-market test.','The four kept NFL level-feature probes produced two v4 CDF tilts; receiving/rushing holdout gains versus the previous chosen models are reported above.','V4 coefficients and features were frozen before one-look confirmation; base models were then refit through 2026-10-19. Composite CV is exploratory after feature selection.','Air-yard share, snap trend and role delta were not evaluated in the frozen search. Forecast weather, crews and confirmed absence/starter inputs lack archived pregame evidence.','Correlations use historical pre-angle chosen OOF forecasts. Binary residuals and normal-score PIT are separately labelled; missing game-model PIT remains unavailable.','Correlation CIs resample dates; these depend on the historical population and pseudo thresholds, not current executable prices.']
 assert len(lines)<120
 text='\n'.join(lines)+'\n';(ROOT/'research/MODEL_SCOREBOARD.md').write_text(text);print(text)
if __name__=='__main__':run()
