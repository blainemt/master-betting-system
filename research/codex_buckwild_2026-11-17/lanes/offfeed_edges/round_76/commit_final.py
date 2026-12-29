"""Commit only round-owned files using a private index; never push."""
import os, subprocess, time
from pathlib import Path
os.chdir('/workspace/master-betting')
base='research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_76/'
paths=[base+p for p in ['REPORT.md','IDEAS_AND_CLAIM.md','SCOREBOARD_ENTRY.md','arena_identity_seed.csv','score.py','results.json','verify.py','verification.json','refresh_status.py','results/STATUS.md','credit_balance.py','credit_balance.json','reconcile.py','reconciliation.json','settlement_receipts.json','commit_final.py']]
assert all(Path(p).is_file() for p in paths)
env=os.environ.copy();env['GIT_INDEX_FILE']=f'/tmp/offfeed_r76_final_{os.getpid()}.index'
def out(*a,**kw):return subprocess.check_output(['git',*a],env=env,**kw)
for _ in range(30):
 if Path('.git/index.lock').exists():time.sleep(20);continue
 head=out('rev-parse','HEAD',text=True).strip()
 out('read-tree',head);out('add','--',*paths)
 tree=out('write-tree',text=True).strip()
 changed=set(out('diff','--name-only',head,tree,text=True).splitlines())
 if not changed.issubset(set(paths)):raise RuntimeError(f'unexpected paths {changed-set(paths)}')
 if not changed:print('Round files already committed');break
 commit=out('commit-tree',tree,'-p',head,'-m','offfeed round 76: shot-volume replay and forward reconciliation',text=True).strip()
 r=subprocess.run(['git','update-ref','HEAD',commit,head],env=env,capture_output=True,text=True)
 if r.returncode==0:print(commit);break
else:raise RuntimeError('HEAD changed repeatedly or index locked')
