"""One public completion check and separate fixed-hypothesis late-game cohort."""
import json
from pathlib import Path
import shutil
import sys
import time
import urllib.request
import sqlite3
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts import matchup_N_run as run


def fetch(url,path):
    if path.exists():return json.loads(path.read_text())
    time.sleep(.5)
    req=urllib.request.Request(url,headers={'User-Agent':'matchup-nba-research/1.0'})
    with urllib.request.urlopen(req,timeout=30) as response:d=json.load(response)
    with path.open('x') as file:json.dump(d,file)
    return d


def validate_final_identity(row,event,summary):
    """A stale local completed=0 is allowed only with independently final source."""
    eid=str(event['id'])
    assert row and row['league']=='nba'
    assert str(row['event_id'])==eid==str(summary.get('header',{}).get('id'))
    assert event['competitions'][0]['status']['type'].get('completed')
    assert summary['header']['competitions'][0]['status']['type'].get('completed')
    assert run.stamp(row['start_utc'])==run.stamp(event['date'])
    teams={t['homeAway']:t['team']['displayName'] for t in event['competitions'][0]['competitors']}
    assert teams['home']==row['home'] and teams['away']==row['away']
    return True


def main():
    parent=run.OUT;late=parent/'N_LATE';late.mkdir(exist_ok=True)
    old=set(json.loads((parent/'N_INVENTORY.json').read_text())['files'])
    url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261030&limit=100'
    sb=fetch(url,run.RAW/'scoreboard_2026-10-30_late.json');new=[];pending=[]
    for e in sb.get('events',[]):
        gid=str(e['id']);complete=e['competitions'][0]['status']['type'].get('completed')
        if not complete:pending.append(gid);continue
        if gid in old:continue
        summary=fetch('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+gid,run.RAW/('summary_'+gid+'.json'))
        if summary.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed'):new.append(gid)
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row;lag=[]
    for eid in new:
        row=c.execute('select * from events where event_id=?',(eid,)).fetchone()
        event=next(e for e in sb['events'] if str(e['id'])==eid)
        summary=json.loads((run.RAW/('summary_'+eid+'.json')).read_text())
        validate_final_identity(row,event,summary)
        if not row['completed']:lag.append(eid)
    c.close()
    receipt=dict(checked_at=datetime.now(timezone.utc).isoformat(),url=url,new_final_games=new,pending=pending,original_games_preserved=len(old),database_terminal_lag=lag)
    (late/'N_LATE_RECEIPT.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt),flush=True)
    if not new:
        (late/'N_LATE_SUMMARY.md').write_text('No newly completed eligible games at the single late check. Pending: '+str(pending)+'. Original cohort unchanged.\n');return
    shutil.copyfile(parent/'N_PREREG.md',late/'N_PREREG.md')
    run.OUT=late
    if lag:
        frozen=late/'N_CONTRACTS.json'
        previous=late/'N_CONTRACTS_PRE_TERMINAL_OVERRIDE.json'
        if frozen.exists() and not previous.exists():shutil.copyfile(frozen,previous)
        run.collect_inputs(completed_override=new)
    data=run.build()
    if not any(r['event_id'] in new for r in data['pred']):
        (late/'N_LATE_SUMMARY.md').write_text('New finals'+str(new)+' but no matched completed event + pregame model receipt at extraction. Original cohort unchanged.\n');return
    # Keep earlier canonical receipts available to the earlier-date calibration
    # fit; filtering to new games BEFORE fitting would erase its training panel.
    full=run.predict(data);pred=[r for r in full if r['event_id'] in new]
    (late/'N_LATE_PREDICTIONS.json').write_text(json.dumps(pred,indent=1))
    results=run.evaluate(pred)
    text='# Separate late Oct30 cohort\n\nOriginal frozen result is unchanged. Additional public final games: '+str(new)+'. Unfinished at single check: '+str(pending)+'. Fixed original twelve candidates, no retuning,5000 paired whole-game draws; current-serving provenance remains uncertified.\n\n'
    text+='| Candidate | n/games/PT dates | Brier gain95% CI | LL gain95% CI | More ECE before→after | Less ECE before→after | Decision |\n|---|---|---|---|---|---|---|\n'
    for name,r in results.items():
        p=r['panels'].get('pick_log_raw/recipe/all');m=r['panels'].get('pick_log_raw/recipe/over');u=r['panels'].get('pick_log_raw/recipe/under')
        if not p:continue
        text+=f"| {name} | {p['n']}/{p['games']}/{len(p['dates'])} | {p['brier_gain']:+.6f} {p['brier_ci']} | {p['logloss_gain']:+.6f} {p['logloss_ci']} | {m['before']['ece'] if m else None}→{m['after']['ece'] if m else None} | {u['before']['ece'] if u else None}→{u['after']['ece'] if u else None} | OFF; sparse late cohort, full gate/current incumbent not certified |\n"
    text+='\nN_RESULTS.json contains More/Less before/after deciles, ECE, tier hit rates with n, fixed-incumbent tiers and top10 game CIs. Results are not pooled with the earlier cohort and do not authorize a promotion.\n'
    (late/'N_LATE_SUMMARY.md').write_text(text)
    print('Late cohort complete; no promotion; original results preserved.',flush=True)


if __name__=='__main__':main()
