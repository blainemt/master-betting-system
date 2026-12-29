"""Recover dated daily-list exports through the existing read-only CLI.

No old slate substitution, quotes, predictions, freezes, model mutation or bets.
"""
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from engine.recovery_calibration import apply

HERE=Path(__file__).resolve().parent


def main():
    maps=json.loads((HERE/'calibration_artifacts.json').read_text());runs=[]
    for tag in ['list:daily_top50','list:top100_all:nba','list:top100_all:nhl','list:top100_all:nfl','list:top100_all:cfb']:
        proc=subprocess.run([sys.executable,str(ROOT/'scripts/daily_top_bets.py'),'--date','2026-11-04','--tag',tag,'--dry-run'],cwd=ROOT,text=True,capture_output=True)
        result=json.loads(proc.stdout);result['exit_code']=proc.returncode
        for r in result.get('rows',[]):
            p=r.get('model_prob');chosen=None
            if p is not None:
                for a in maps:
                    q=apply(p,a,asof='2026-11-04',sport=r.get('league'),market=str(r.get('market','')).removeprefix('PROP:'),
                            side=r.get('selection'),venue=r.get('venue'),model_version=r.get('model_version'))
                    if q is not None:chosen=q;break
            r['recovery_calibrated_p']=chosen
            r['recovery_calibration_status']='matching historical OOS map' if chosen is not None else 'no validated matching current-version map; original forecast retained'
        runs.append(result)
    value=dict(date='2026-11-04',generated_at=datetime.now(timezone.utc).isoformat(),runs=runs,
       notice='Frozen PAPER export, no refreshed quotes/injuries/lineups. These are ranked forecasts and may fail existing admission or value rules. Missing/empty sports remain explicit. No fallback slate.')
    with (HERE/'nov4_daily_top_bets.json').open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
    lines=['# November 4 daily list recovery','','Read-only replay of saved forecasts. No refreshed prices or lineups; no bets placed.','',
           '| List | Result | Rows | Snapshot version |','|---|---|---:|---:|']
    for r in runs:lines.append(f"| {r['tag']} | {r['status']} | {len(r.get('rows',[]))} | {r.get('version','—')} |")
    for result in runs:
        if not result.get('rows'):continue
        lines.extend(['',f"## {result['tag']}",'','Top ten saved forecasts, including value and eligibility failures. Full list is in the JSON.','',
          '| Game (PT) | Player / line | Model | Break-even | Combo eligible |','|---|---|---:|---:|---|'])
        for r in result['rows'][:10]:
            p=r.get('model_prob');be=r.get('break_even')
            pct=lambda x:f'{100*x:.1f}%' if isinstance(x,(int,float)) else '—'
            lines.append(f"| {r.get('game')} ({r.get('start_pt','')}) | {r.get('player') or r.get('who')} {r.get('market_label',r.get('market'))} {r.get('selection')} {r.get('line')} | {pct(p)} | {pct(be)} | {r.get('combo_eligible')} |")
    with (HERE/'nov4_daily_top_bets.md').open('x') as f:f.write('\n'.join(lines)+'\n')
    print([(r['tag'],r['status'],len(r.get('rows',[]))) for r in runs])


if __name__=='__main__':main()
