"""Append only this round to the shared scoreboard and commit via private index/CAS."""
import os, subprocess, time
from pathlib import Path
os.chdir('/workspace/master-betting')
base='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_73/'
shared='research/codex_buckwild_2026-11-17/SCOREBOARD.md'
block='''\n\n### Off-feed lane round 73 — NHL shots and paper settlement refresh\n\n| Sport / market | Model vs market log loss and calibration | Paper ROI at saved ask / +1¢ |\n|---|---|---|\n| NBA scorekeeper picks, 23 / 12 games | Model/ask LL .61848/.60004; hit/model/ask 43.48%/51.51%/46.87%. | −10.70% [−38.67%, +25.30%]; −12.57%. |\n| NBA scorekeeper all-rung S1L, 2,611 / 25 games | Model/midpoint LL .460480/.460415; hit/model/midpoint 42.05%/41.82%/41.94%; 74 nonbinary excluded. | Unavailable; midpoint is not ask. |\n| CFB total W1m, 212 rungs / 13 games | Model/ask LL .53475/.54293; hit/model/ask 54.25%/52.84%/48.37%. | +9.29% [−25.00%, +44.06%]; +7.08%. |\n| NFL total W1m, 32 rungs / 2 games | Model/ask LL .49823/.58325; hit/model/ask 84.38%/57.51%/52.31%; only two games. | +58.82%; +55.85%. |\n| NHL visitor 2+ shots, 1,621 appearances / 97 games, exposed 2025–26 | Native ask unavailable; baseline/rink LL .64021/.64183; hit/baseline/rink 43.12%/49.90%/49.82%. | Unavailable. |\n\nHistorical predictive NEEDS_DATA: validation missed the preregistered 100-game minimum. Forward tests NEEDS_FORWARD_DATA; asks and depth are not verified at decision time, and nonbinary settlements and game identity remain unresolved. New independently calibrated 75–<85% / 85–<95% legs 0/0. Round-built ≥750x paper tickets 0; maker-priced 0; positive EV 0; settled 0/0; day totals, joint chance and actual payout unknown. Gross 750x/1000x breakeven .133333%/.100000%. [Detailed scoreboard](lanes/offfeed_edges/round_73/SCOREBOARD_ENTRY.md); [report](lanes/offfeed_edges/round_73/REPORT.md); prereg `18c981ce4`.\n'''
marker='### Off-feed lane round 73 — NHL shots and paper settlement refresh'
paths=[base+p for p in ['REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','collect_players.py','collection.json','players.csv.gz','score.py','results.json','verify.py','verification.json','verify_baseline.py','baseline_verification.json','refresh_status.py','status_fast.py','status_fast.json','results/STATUS.md','credit_balance.py','credit_balance.json','reconcile.py','reconciliation.json','settlement_receipts_previous.json','settlement_receipts.json','ask_scores.py','ask_scores.json','verify_forward.py','forward_verification.json','commit_final.py']]
assert all(Path(p).is_file() for p in paths)
# O_APPEND writes the round's block once without replacing other lanes' edits.
with open(shared,'a+',encoding='utf-8') as f:
 f.seek(0)
 if marker not in f.read():f.write(block)
env=os.environ.copy();env['GIT_INDEX_FILE']=f'/tmp/offfeed_r73_final_{os.getpid()}.index'
def out(*a,**kw):return subprocess.check_output(['git',*a],env=env,**kw)
for _ in range(30):
 if Path('.git/index.lock').exists():time.sleep(20);continue
 head=out('rev-parse','HEAD',text=True).strip()
 out('read-tree',head);out('add','--',*paths)
 original=out('show',f'{head}:{shared}')
 addition=b'' if marker.encode() in original else block.encode()
 blob=out('hash-object','-w','--stdin',input=original+addition).decode().strip()
 out('update-index','--add','--cacheinfo','100644',blob,shared)
 tree=out('write-tree',text=True).strip()
 changed=set(out('diff','--name-only',head,tree,text=True).splitlines())
 if not changed.issubset(set(paths+[shared])):raise RuntimeError(f'unexpected paths {changed-set(paths+[shared])}')
 commit=out('commit-tree',tree,'-p',head,'-m','offfeed round 73: player-shot replay and paper grades',text=True).strip()
 r=subprocess.run(['git','update-ref','HEAD',commit,head],env=env,capture_output=True,text=True)
 if r.returncode==0:print(commit);break
else:raise RuntimeError('HEAD changed repeatedly or index locked')
