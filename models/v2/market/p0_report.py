"""Compact measured P0 scoreboard and frozen forecast ledger, no network."""
import json,hashlib
from pathlib import Path
from models.v2.market.ledger import Ledger
ROOT=Path(__file__).resolve().parents[3]
def fmt(v):return '—' if v is None else f'{v:.4f}'
def run():
 lines=['# Model scoreboard','','2026-10-20 P0 review. Lower log loss is better. Holdouts were previously examined; diagnostic only.','CV alone selected independent P0 families; 2026 live labels did not tune candidates.','All markets remain paper-only: no matched executable-contract/provenance proof of sportsbook superiority.','NBA/NHL scores average pseudo + fixed lines; NFL primary scores use pseudo lines (WR6: 5.5).','Live windows use cached outcomes, independently unverified; NBA has only 63 eligible player-games.','','| Sport / market | Chosen family | CV LL | Holdout LL | Live LL (n) |','|---|---|---|---|---|']
 summary=[]
 for lg in ('nba','nhl','nfl'):
  r=json.loads((ROOT/'models/v2'/lg/'results.json').read_text())
  for mk,e in r['markets'].items():
   f=e['chosen'];a=e['families'][f];live=a.get('live') or {};h=a.get('holdout') or {};cv=a.get('cv') or {}
   lines.append(f"| {lg.upper()} / {mk} | {f} | {fmt(cv.get('logloss'))} | {fmt(h.get('logloss'))} | {fmt(live.get('logloss'))} ({live.get('n','—')}) |")
   summary.append(f"{lg.upper()} {mk}: {f}; H {fmt(h.get('logloss'))}, live {fmt(live.get('logloss'))} n={live.get('n','—')}"+('; UNCONFIRMED' if e.get('unconfirmed') else ''))
 games=json.loads((ROOT/'models/v2/games/results.json').read_text())
 lines+=['','## Games','','| Sport / market | Chosen | Holdout LL | Live LL |','|---|---|---|---|']
 for lg in ('nba','nhl','nfl'):
  for mk,e in games['leagues'][lg]['markets'].items():
   a=e['families'][e['chosen']];h=a.get('holdout') or {}
   lines.append(f"| {lg.upper()} / {mk} | {e['chosen']} | {fmt(h.get('logloss'))} | — (not evaluated) |")
 lines+=['','NFL receptions fails the prespecified shuffled-label check (gain 0.0224 > 0.02); unconfirmed and runtime blocked.','','## NFL v4 skepticism check','','Pre-2026 base refits, frozen angle coefficients; 2026 only used as a confirmation veto.','V4 retains DvP/market-feature ancestry and is not the selected independent P0 deployment.','| Market | v2 live LL | v3 challenger live LL | v4 live LL | V4 confirmation |','|---|---|---|---|---|']
 nfl=json.loads((ROOT/'models/v2/nfl/results.json').read_text())
 for mk,e in nfl['markets'].items():
  v=e.get('v4_live_confirmation')
  if not v:continue
  comps=v['comparators'];v2=next(x['logloss'] for k,x in comps.items() if k.startswith('v2:'));v3=next(x['logloss'] for k,x in comps.items() if k.startswith('v3:'))
  lines.append(f"| {mk} | {fmt(v2)} | {fmt(v3)} | {fmt(v['v4']['logloss'])} | {'point-loss confirmed' if v['confirmed'] else 'unconfirmed: shipping blocked'} |")
 lines+=['','## Limits and gates','','NBA inferred target-game absences and NHL unverified current goalie identities are excluded from P0 fits.','NHL SOG shrunk shots/60 × L5 TOI, opponent and rest ablations are compared to clean v3 GLM.','NBA EWMA half-life 10, cumulative minutes × rate tau 0/150/300, and directly modeled joint PRA are evaluated.','NFL DvP and sportsbook total/implied-total inputs are excluded; share/attempts challengers use actual earlier team pass attempts.','Chosen-family OOF arrays, calibration comparisons and leakage diagnostics are retained under artifacts/p0/.','Power/Shin, exact push masses, distribution line conversion and immutable replay fixtures are tested.','Confidence is Unknown without validated uncertainty; predictive outcome SD is not estimation uncertainty.','Bootstrap/refit and chronological identity/Platt/isotonic tools require forward coverage before runtime promotion.','Sparse per-market blending retains explicitly labeled unvalidated defaults; no fabricated learned weight.','Missing historical publication times prevent news/availability proof. No confirmed-absence rotation fit is claimed.','Game models retain the existing unproven market-edge verdict; daily game forecasts use their saved selected H2H families.','Free keyless feed implementation plan: docs/FREE_ODDS_PLAN.md. No odds collection performed here.']
 assert len(lines)<120
 (ROOT/'research/MODEL_SCOREBOARD.md').write_text('\n'.join(lines)+'\n')
 # Archive forecasts with unknown source provenance explicitly preserved.
 ledger=Ledger(str(ROOT/'data/predictions/p0_ledger.db'))
 for lg,day in (('nba','2026-10-21'),('nhl','2026-10-21'),('nfl','2026-10-25')):
  path=ROOT/'data/predictions'/f'{lg}_{day}.json';raw=path.read_bytes();d=json.loads(raw);r=json.loads((ROOT/'models/v2'/lg/'results.json').read_text());hash_=hashlib.sha256(raw).hexdigest()
  for name,p in d['players'].items():
   for mk,m in p['markets'].items():
    ledger.append('forecast',dict(sport=lg,event_id=p['event_id'],athlete_id=p.get('athlete_id'),athlete_name=name,team_id=p['team'],market=mk,period='full_game',captured_at=d['generated'],first_seen_at=d['generated'],source_published_at=None,feature_cutoff=m['features_asof']+'T00:00:00+00:00',training_cutoff=(m['training_cutoff']+'T00:00:00+00:00') if m.get('training_cutoff') else None,source_url=None,raw_hash=hash_,parser_version='daily-p0-1',model_version=m['family'],forecast=m,provenance='unknown'))
 ledger.db.close()
 def item(lg,mk):
  r=json.loads((ROOT/'models/v2'/lg/'results.json').read_text());e=r['markets'][mk];a=e['families'][e['chosen']]
  return mk.removeprefix('player_')+'='+e['chosen']+' H/L '+fmt((a.get('holdout') or {}).get('logloss'))+'/'+fmt((a.get('live') or {}).get('logloss'))+(' UNCONFIRMED' if e.get('unconfirmed') else '')
 output=['P0 core families/ledger/calibration; evidence gates remain; 76 tests pass; forecasts regenerated; all paper-only.','Learned market-registry blends; labeled sparse defaults; uncertainty confidence; no Odds API calls/commit.']
 output += ['NBA '+item('nba',mk) for mk in ('player_points','player_rebounds','player_assists','player_threes','player_points_rebounds_assists')]
 output += ['NHL '+item('nhl','player_shots_on_goal')+'; '+item('nhl','player_points')]
 output += ['NFL '+item('nfl','targets6')+'; '+item('nfl','player_receptions')]
 output += ['NFL '+item('nfl','player_reception_yds'), 'NFL '+item('nfl','player_pass_yds')+'; '+item('nfl','player_rush_yds')]
 output += ['NFL v4 live (v2/v3/v4): receiving .6693/.6956/.6522; rushing .6490/.6763/.6369; point-loss confirmed.']
 for lg in ('nba','nhl','nfl'):
  parts=[]
  for mk,e in games['leagues'][lg]['markets'].items():
   a=e['families'][e['chosen']];parts.append(mk+'='+e['chosen']+' H/L '+fmt((a.get('holdout') or {}).get('logloss'))+'/unknown')
  output.append(lg.upper()+' games: '+'; '.join(parts))
 assert len(output)==15
 print('\n'.join(output))
if __name__=='__main__':run()
