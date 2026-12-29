import os, subprocess, time
from pathlib import Path
os.chdir('/workspace/master-betting')
r='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_87/'
s='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
entry='''\n\n### Off-feed round 87 — quote custody prototype\n\n| Sport / market | Model vs market loss and calibration | Paper ROI at saved ask / +1¢ |\n|---|---|---|\n| NFL wind late under | 2/2; saved ask LL .7057 and average 49.50%; no model forecast. | +95.16% / +91.42%; only 2 games. |\n| CFB wind late under | 9/13; saved ask LL .6954 and average 50.38%; no model forecast. | +32.80% [−12.88%, +78.12%] / +30.30%; 13 games. |\n| NBA scorekeeper | S1L model/mid LL .460480/.460415, actual/model/mid 42.05%/41.82%/41.94%, 2,611 rungs / 25 games; S1P model/saved ask LL .61848/.60004, 23 picks. | S1P −10.70% [−38.67%, +25.30%] / −12.57%. |\n| NHL goalie or scorer props | No independently custodied forecast, valid ask and settlement. | Unknown. |\n\nAll numbers above are reused previously exposed forward-receipt proxies, not verified fills; wind ROI uses fee-inclusive-cost denominator, S1P old ask-only denominator. Full over controls and wind-rung rows in [round scoreboard](lanes/offfeed_edges/round_87/SCOREBOARD_ENTRY.md). Preregistered quote prototype passed 11 synthetic checks; 0 new goalie signals, statistical tests or price-to-settlement chains. All forward verdicts NEEDS_FORWARD_DATA. Round ≥750x built / priced / verified +EV / settled / hits 0/0/0/0/0; day totals, joint chance and haircut unknown. Gross before-fee break-even at 750x/1000x is .133333%/.100000%. [Report](lanes/offfeed_edges/round_87/REPORT.md), prereg `8f8e5c9c1`.\n'''
fd=os.open(s,os.O_WRONLY|os.O_APPEND)
try: os.write(fd,entry.encode())
finally: os.close(fd)
e=os.environ.copy(); e['GIT_INDEX_FILE']='/tmp/offfeed87-final-unique.index'
def g(*a,input=None): return subprocess.run(['git',*a],env=e,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
names=['quote_receipt.py','test_quote_receipt.py','commit_prereg.py','commit_round.py','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md']
for i in range(30):
 if Path('.git/index.lock').exists(): time.sleep(20);continue
 head=g('rev-parse','HEAD').decode().strip();g('read-tree',head);g('add','-f','--',*[r+x for x in names])
 old=g('show',head+':'+s)
 if '### Off-feed round 87 — quote custody prototype'.encode() in old: raise SystemExit('scoreboard entry already committed')
 blob=g('hash-object','-w','--stdin',input=old+entry.encode()).decode().strip();g('update-index','--add','--cacheinfo','100644',blob,s)
 tree=g('write-tree').decode().strip();new=g('commit-tree',tree,'-p',head,'-m','offfeed r87: build receipt-timed quote research prototype').decode().strip()
 try: g('update-ref','HEAD',new,head);print(new,flush=True);break
 except subprocess.CalledProcessError:time.sleep(1)
else:raise SystemExit('HEAD contention; local files remain intact')
