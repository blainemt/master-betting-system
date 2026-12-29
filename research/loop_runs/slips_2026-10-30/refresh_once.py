"""One scheduled public refresh. No cron, no live writes, exits before 12:25 PT."""
import sys
sys.dont_write_bytecode=True
import os,json,time,subprocess,shutil
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];PT=ZoneInfo('America/Los_Angeles')
TARGET=datetime(2026,10,30,12,0,tzinfo=PT);STOP=datetime(2026,10,30,12,25,tzinfo=PT)
OUTPUTS=['PRIZEPICKS_FLEX.md','prizepicks_flex.json','SLIPS.md','slips.json','STATUS.md','validation.json']
def state(status,**kw):
 p=HERE/'refresh_state.json';tmp=HERE/'refresh_state.tmp';tmp.write_text(json.dumps(dict(status=status,pid=os.getpid(),updated_at=datetime.now(PT).isoformat(),target=TARGET.isoformat(),hard_stop=STOP.isoformat(),**kw),indent=2)+'\n');tmp.replace(p)
def run(script,*args):
 now=datetime.now(PT)
 if now>=STOP:raise RuntimeError('12:25 worker cutoff reached')
 timeout=min(180,max(1,int((STOP-now).total_seconds())-5))
 result=subprocess.run([sys.executable,'-B',str(HERE/script),*args],cwd=ROOT,timeout=timeout,check=False)
 if result.returncode:raise RuntimeError(f'{script} exited {result.returncode}')
def main():
 state('scheduled')
 while datetime.now(PT)<TARGET:
  time.sleep(min(30,max(.01,(TARGET-datetime.now(PT)).total_seconds())));state('scheduled')
 if datetime.now(PT)>=STOP:state('missed hard stop');return
 backup=HERE/'raw/before_noon_refresh';backup.mkdir(exist_ok=True)
 for n in OUTPUTS:
  if (HERE/n).exists():shutil.copyfile(HERE/n,backup/n)
 state('running',step='public inputs')
 try:
  run('refresh_inputs.py','noon')
  run('fetch_public.py','noon')
  # A newly reachable board needs parsing/review; never mislabel it as a 403 fallback.
  reachable=[]
  for lg in ['nba','nhl']:
   p=HERE/f'raw/prizepicks_{lg}_noon.meta.json'
   if p.exists() and json.loads(p.read_text()).get('status')==200:reachable.append(lg)
  if reachable:raise RuntimeError('PrizePicks public API became reachable for '+','.join(reachable)+'; raw data cached, new board needs exact-line parsing/review rather than claiming blocked fallback')
  state('running',step='rebuild proposals')
  run('check_regular_evidence.py');run('build_flex.py');run('build_slips.py');run('fetch_public.py','noon_selected','--quotes-only');run('build_slips.py');run('verify_deliverables.py')
  d=json.loads((HERE/'slips.json').read_text());t=datetime.now(PT).strftime('%-I:%M:%S %p PT');d['refresh']=dict(status='DONE',at=datetime.now(PT).isoformat(),public_input_label='noon',source_reports_read=d['parallel_reports_read']);(HERE/'slips.json').write_text(json.dumps(d,indent=2,default=str)+'\n')
  p=HERE/'SLIPS.md';text=p.read_text().replace('first full draft ','refreshed ');text=text.replace('Final public quotes, injury checks and parallel outputs are scheduled for ~12:00 PM PT, with a 12:25 PM PT worker cutoff before the 12:30 hard stop.',f'Public inputs, strict injury checks, copied parallel outputs and proposal arithmetic refreshed at {t}; the worker exits before 12:25 PM PT.');p.write_text(text)
  with (HERE/'PRIZEPICKS_FLEX.md').open('a') as f:f.write(f'\nNoon public refresh and exact-line/Poisson-binomial validation completed {t}. PrizePicks remains publicly blocked; all PP offers and Goblin tiers still need in-app confirmation.\n')
  reports=[x['job']+'/'+x['file'] for x in d['parallel_reports_read']]
  (HERE/'STATUS.md').write_text(f'PARTIAL — noon refresh completed {t}. Confirmed: current public Dabble fallback lines and refreshed Kalshi asks; unconfirmed: every PrizePicks offer/standard status, hypothetical Goblin availability/tiers, account promo terms, and DK availability/combo quotes.\n\nResearch deliverables and validation complete; no entries/orders/logins/authenticated calls. Regular ticket remains paper-only, $0 stake; ALT remains conditional on a better in-app price.\n\nReports read: '+', '.join(reports)+'\n')
  state('DONE',completed_at=datetime.now(PT).isoformat(),validation='PASS',deliverable_status='PARTIAL: external offer confirmations unresolved',reports_read=reports)
 except Exception as exc:
  for n in OUTPUTS:
   if (backup/n).exists():shutil.copyfile(backup/n,HERE/n)
  state('PARTIAL',error=str(exc),retained='prior validated draft; no fresh-status claim')
  p=HERE/'STATUS.md';p.write_text('PARTIAL — noon refresh failed; prior validated draft retained. Offers require in-app confirmation.\n\n'+str(exc)+'\n'+p.read_text())
  with (HERE/'SLIPS.md').open('a') as f:f.write('\nNoon refresh did not complete: '+str(exc)+'. Prior draft timestamps apply; do not treat it as a fresh quote.\n')
if __name__=='__main__':main()
