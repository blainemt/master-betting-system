"""Append only this round's scoreboard entry and atomically commit this round's files."""
import os,subprocess,time
from pathlib import Path
os.chdir('/workspace/master-betting')
r='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_84/'
s='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
entry='''\n\n### Off-feed round 84 — NHL shot-recording baseline drift\n\n| Sport / market | Model vs native ask, log loss / calibration | Paper ROI at ask / +1¢ |\n|---|---|---|\n| NHL shot/miss diagnostic | Native ask unknown. Previously exposed 2025–26 1,269 games / 53,030 away attempts: stale baseline / recent league correction LL .652530 / .646802; observed / baseline / adjusted 65.17% / 70.18% / 66.01%. Postgame attempts: not a pregame forecast. | Unknown; no matched ask, size or settlement. |\n| NBA scorekeeper props, reused round 80 | S1L 2,611 rungs: model / midpoint LL .460480 / .460415; observed / model / midpoint 42.05% / 41.82% / 41.94%; eligibility unresolved. S1P 23 picks: model / ask LL .61848 / .60004. | S1P fee-proxy −10.70% [−38.67%, +25.30%] / −12.57%, saved prices not verified fills. |\n| NFL / CFB windy totals, reused round 80 | W1 late 2/2 NFL and 9/13 CFB, game/quote/settlement custody unresolved. | Saved-ask ROI +98.50% / +94.57% NFL; +33.94% / +31.33% CFB; CFB 95% game interval −13.32% to +80.84%. |\n\n2025–26 adjusted diagnostic gain +.005728 [+.004886,+.006562], local BY q=.000833 for 4 planned tests. Developmental lead only; no native economic test or promotion. Round 750x+ built / maker-priced / newly settled / hits 0/0/0/0, whole-day totals and joint probability unknown; before-fee break-even at 750x/1000x .133333%/.100000%. Independently graded new 75–85% / 85–95% legs 0/0. [Report](lanes/offfeed_edges/round_84/REPORT.md); prereg `a76d11b0`.\n'''
fd=os.open(s,os.O_WRONLY|os.O_APPEND)
try:os.write(fd,entry.encode())
finally:os.close(fd)
e=os.environ.copy();e['GIT_INDEX_FILE']='/tmp/offfeed_r84_final_unique.index'
def git(*a,input=None):return subprocess.run(['git',*a],env=e,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
paths=[r+x for x in ('study.py','verify.py','verification.json','results.json','REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','commit_round.py')]
for i in range(30):
 if Path('.git/index.lock').exists():time.sleep(20);continue
 head=git('rev-parse','HEAD').decode().strip();git('read-tree',head)
 git('add','--',*paths)
 original=git('show',head+':'+s)
 blob=git('hash-object','-w','--stdin',input=original+entry.encode()).decode().strip()
 git('update-index','--add','--cacheinfo','100644',blob,s)
 tree=git('write-tree').decode().strip();new=git('commit-tree',tree,'-p',head,'-m','offfeed round 84: evaluate NHL measurement drift').decode().strip()
 try:git('update-ref','HEAD',new,head);print(new);break
 except subprocess.CalledProcessError:time.sleep(1)
else:raise SystemExit('Unable to commit; working files preserved')
