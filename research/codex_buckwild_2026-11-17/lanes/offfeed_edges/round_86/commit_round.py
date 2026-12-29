"""Append our scoreboard entry and commit only our files using a private index."""
import os, subprocess, time
from pathlib import Path
os.chdir('/workspace/master-betting')
r='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_86/'
s='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
entry='\n\n### Off-feed round 86 — frozen wind paper audit\n\nNFL windy under 2/2 and over 0/2; CFB under 9/13 and over 4/13. Fee-inclusive-cost ROI for CFB under +32.80% [−12.88%, +78.12%], +1¢ +30.30%; over −41.32% [−85.42%, +4.52%], +1¢ −42.42%. Quote snapshots match but response receipt, execution, game identity and settlement value remain unverified; original 40-game gates unmet. Model vs market and NBA scoreboard details in [round scoreboard](lanes/offfeed_edges/round_86/SCOREBOARD_ENTRY.md). 750x+ built / priced / settled / hits 0/0/0/0; model joint and whole-day count unknown. [Report](lanes/offfeed_edges/round_86/REPORT.md); prereg `67f7edd079fd4eb9b436abbf64f33656f0bb0232`.\n'
fd=os.open(s,os.O_WRONLY|os.O_APPEND)
try:os.write(fd,entry.encode())
finally:os.close(fd)
e=os.environ.copy();e['GIT_INDEX_FILE']='/tmp/offfeed_round86_final_unique.index'
def git(*a,input=None):return subprocess.run(['git',*a],env=e,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
names=('audit.py','audit_results.json','audit_stdout.json','verify.py','verification.json','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','fc_balance_cache.json','commit_round.py')
paths=[r+x for x in names]
for i in range(30):
 if Path('.git/index.lock').exists():time.sleep(20);continue
 head=git('rev-parse','HEAD').decode().strip();git('read-tree',head);git('add','-f','--',*paths)
 old=git('show',head+':'+s); blob=git('hash-object','-w','--stdin',input=old+entry.encode()).decode().strip()
 git('update-index','--add','--cacheinfo','100644',blob,s)
 tree=git('write-tree').decode().strip(); new=git('commit-tree',tree,'-p',head,'-m','offfeed round 86: audit frozen wind paper quotes').decode().strip()
 try:git('update-ref','HEAD',new,head);print(new);break
 except subprocess.CalledProcessError:time.sleep(1)
else:raise SystemExit('HEAD contention prevented commit; files remain intact')
