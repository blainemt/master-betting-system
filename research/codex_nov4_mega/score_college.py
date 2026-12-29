"""Exact YES college audit from existing calibrated models; no market fallback."""
from pathlib import Path
from collections import Counter,defaultdict
from datetime import datetime,timezone,timedelta
import sys,json,math
import numpy as np
sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting');BASE=ROOT/'research/codex_nov4_mega'
sys.path.insert(0,str(ROOT/'research/overnight_nov3/cbb_round_4'))
from cbb4_common import ROUND3,HERE
from absence_experiment import incumbent,apply_absence
from score_kalshi import resolve_game,contract_probability
import pandas as pd
sys.path.insert(0,str(ROOT))
from models.gamelines_certified import admit as certified_admit

def save(name,d):(BASE/name).write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
def main():
 now=datetime.now(timezone.utc);markets=json.loads((BASE/('fresh_markets.json' if (BASE/'fresh_markets.json').exists() else 'capture/markets.json')).read_text())
 cal=json.loads((HERE/'evaluation/paper_calibration.json').read_text())
 rotation=pd.read_parquet(HERE/'features/rotation.parquet')
 frames={name:pd.read_parquet(ROUND3/f'features_final/{name}.parquet',filters=[('season','==',2027),('game_day','==','2026-11-04')]).merge(rotation,on='game_id',validate='one_to_one') for name in ['equal_weight','decay_60d']}
 pred=apply_absence(incumbent(frames['equal_weight'],frames['decay_60d'],cal['incumbent_calibrations']),cal['absence_calibration'])
 pred.to_json(BASE/'cbb_predictions.json',orient='records',date_format='iso',indent=2)
 groups=defaultdict(list)
 for m in markets:
  if m['ticker'].startswith('KXNCAAMB'):groups[m['event_ticker']].append(m)
 rows=[];errors=[]
 for event,mm in groups.items():
  try:g=resolve_game(event,mm,pred)
  except ValueError as e:errors.append({'event':event,'error':str(e)});continue
  for m in mm:
   try:p,kind=contract_probability(m,g)
   except ValueError as e:errors.append({'ticker':m['ticker'],'error':str(e)});continue
   ask=float(m.get('yes_ask_dollars') or 0);start=g.start_utc.to_pydatetime()
   reasons=[]
   certificate=certified_admit('cbb',{'moneyline':'ML','spread':'SPREAD','total':'TOTAL','first_half_winner':'FIRST_HALF_ML'}[kind],
    'over' if kind=='total' else 'home',p,model_version='cbb_round_4_retained_paper',date=str(g.game_day),injury_context='unknown')
   if not certificate['eligible']:reasons.append('game_line_certification:'+certificate['reason'])
   if p<.92:reasons.append('below_92pct')
   if not 0<ask<=p:reasons.append('ask_above_model_or_missing')
   if p-ask>.15:reasons.append('market_disagreement_over15pp')
   if m['status']!='active':reasons.append('inactive')
   if start<now+timedelta(minutes=20):reasons.append('time')
   if float(m.get('yes_ask_size_fp') or 0)<1:reasons.append('no_size')
   rows.append(dict(ticker=m['ticker'],event=event,price=ask,ask_now=ask,p=p,model_p=p,raw_p=p,
    player='Game total' if kind=='total' else m.get('yes_sub_title',m['title']),team=g.away_abbr+'/'+g.home_abbr,
    leg=m.get('yes_sub_title') or m['title'],game=g.away_abbr+' @ '+g.home_abbr,start_utc=start.isoformat(),sport='cbb',
    event_id=str(g.game_id),series=m['ticker'].split('-')[0],line=m.get('floor_strike'),captured_at=m['_capture_utc'],
    event_size_max=m['_combo_rules'].get('size_max'),kind={'moneyline':'ML','spread':'SPREAD','total':'TOTAL','first_half_winner':'1H_ML'}[kind],
    market=kind,injury_status=None,ask_size=float(m.get('yes_ask_size_fp') or 0),selection='yes',
    probability_source='cbb_round_4_retained_paper; prior-season calibrated; no odds inputs',
    calibration_status='paper_only; opening_week and selected-tail edge unproven',paper_only=True,
    rejection_reasons=reasons,home_team=g.home_abbr,away_team=g.away_abbr,home_name=g.home_display,away_name=g.away_display))
 save('cbb_audit.json',dict(rows=rows,errors=errors,source='retained round4 prior-season calibration'))
 save('college_candidates.json',[r for r in rows if not r['rejection_reasons']])
 # CFB exact-score forecasts and frozen residual CDF calibration, no fitting.
 d=json.loads((ROOT/'research/codex_allsports_2026-11-02/candidates_cfb_2026-11-04.json').read_text())
 art=json.loads((ROOT/'research/codex_allsports_2026-11-02/cfb_game_artifacts.json').read_text())
 scheduled=d['scheduled_games'];means={(r['event_id'],r['market']):r['mean'] for r in d['game_candidates']}
 esp=json.loads((BASE/'capture/espn_cfb.json').read_text())['payload']['events'];cfb=[]
 for m in markets:
  if m['ticker'].split('-')[0] not in ('KXNCAAFSPREAD','KXNCAAFTOTAL'):continue
  fixture=m['event_ticker'].split('-')[1][7:]
  matches=[]
  for e in esp:
   c=e['competitions'][0];tt={r['homeAway']:r['team'] for r in c['competitors']}
   if tt['away']['abbreviation']+tt['home']['abbreviation']==fixture:matches.append((e,tt))
  if len(matches)!=1:continue
  e,tt=matches[0];market='TOTAL' if 'TOTAL' in m['ticker'].split('-')[0] else 'SPREAD';mu=means.get((e['id'],market))
  if mu is None:continue
  a=art['total' if market=='TOTAL' else 'margin'];team=''.join(x for x in m['ticker'].split('-')[-1] if not x.isdigit());line=float(m['floor_strike']);boundary=math.floor(line)+.5
  if market=='SPREAD' and team!=tt['home']['abbreviation']:mu=-mu;res=-np.array(a['residuals'][::-1])
  else:res=np.array(a['residuals'])
  raw=float(1-np.interp(boundary-mu,res,(np.arange(len(res))+.5)/len(res),left=0,right=1));raw=max(1e-6,min(1-1e-6,raw))
  slope,intercept=a['calibration'];p=1/(1+math.exp(-(slope*math.log(raw/(1-raw))+intercept)));ask=float(m.get('yes_ask_dollars') or 0)
  cfb.append(dict(ticker=m['ticker'],model_p=p,raw_p=raw,ask=ask,passes=p>=.85 and 0<ask<=p,source='sport_priors CFB frozen residual CDF; exact YES'))
 save('cfb_audit.json',cfb)
 print('CBB',len(rows),'pass',sum(not r['rejection_reasons'] for r in rows),'errors',len(errors),'CFB',len(cfb),'pass',sum(r['passes'] for r in cfb),flush=True)
if __name__=='__main__':main()
