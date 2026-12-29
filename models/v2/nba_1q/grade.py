"""Grade explicitly listed Oct 30 research picks only after ESPN finals."""
import argparse,json,os,re,time,subprocess,fcntl
from functools import lru_cache
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from .data import OUT,ROOT,extract
from .refresh import get,BASE
from .predict import norm,probabilities
REPORT=ROOT/'research/nba_1q/GRADE_2026-10-30.md'
PICKS=[('Rui Hachimura','points',2.5,'over'),('Tari Eason','points',2.5,'over'),('LaMelo Ball','points',5.5,'under'),('Aaron Nesmith','points',3.5,'under'),('Giannis Antetokounmpo','points',8.5,'under'),('Kyrie Irving','points',4.5,'under'),('Zaccharie Risacher','rebounds',.5,'over'),('Pelle Larsson','rebounds',.5,'over'),('Darius Garland','rebounds',.5,'over'),('Davion Mitchell','rebounds',.5,'over'),('Luka Doncic','points',11.5,'under'),('Miles Bridges','points',4.5,'under'),('Austin Reaves','points',4.5,'over'),('Nikola Jokic','points',7.5,'under'),('Collin Gillespie','points',2.5,'under'),('DeMar DeRozan','points',2.5,'over'),('Georges Niang','rebounds',.5,'over'),('Quentin Grimes','rebounds',.5,'over')]
@lru_cache(maxsize=1)
def pick_forecasts():
    lines=[dict(player=p,stat=s,line=l,side=side) for p,s,l,side in PICKS]
    return probabilities('2026-10-30',lines)

def grade_once():
    sb=get(BASE+'scoreboard?dates=20261030&limit=100'); actuals={}; states=[]
    # Restrict to the five requested fixtures; never infer a pending outcome as zero.
    for e in sb.get('events',[]):
        if e['id'] not in ['401909282','401909283','401909284','401909285','401909286']: continue
        final=e['status']['type'].get('completed',False); states.append(dict(game=e['name'],final=final,status=e['status']['type'].get('detail')))
        if not final: continue
        path=OUT/'summary'/(e['id']+'.json'); path.parent.mkdir(exist_ok=True)
        if path.exists(): obj=json.loads(path.read_text())
        else: obj=get(BASE+'summary?event='+e['id']); path.write_text(json.dumps(obj))
        for r in extract(obj): actuals[norm(r['player'])]=r
    lines=[dict(player=p,stat=s,line=l,side=side) for p,s,l,side in PICKS]
    try: forecasts=pick_forecasts()
    except FileNotFoundError: forecasts=lines
    rows=[]
    for r in forecasts:
        a=actuals.get(norm(r['player'])); value=a[r['stat']] if a else None
        result='pending/unmatched' if value is None else 'push' if value==r['line'] else 'hit' if ((value>r['line'])==(r['side']=='over')) else 'miss'
        rows.append(dict(r,actual=value,result=result))
    now=datetime.now(timezone.utc).isoformat(); text='# Oct 30, 2026 — ad-hoc 1Q grades\n\nUpdated '+now+'\n\nFinal ESPN PBP only. Model probabilities are retrospective sanity checks, not OOS evidence. Terrence Shannon Jr. was explicitly skipped and is excluded. Niang/Grimes expanded from preliminary surnames; unmatched names remain unresolved.\n\n'
    text+='\n'.join('- '+s['game']+': '+str(s['status']) for s in states)+'\n\n| Player | Stat | Line | Side | Q1 actual | Grade | Research model p |\n|---|---|---|---|---|---|---|\n'
    for r in rows: text+='| '+ ' | '.join([r['player'],r['stat'],str(r['line']),r['side'],str(r['actual']) if r['actual'] is not None else 'pending',r['result'],f"{r['probability']:.1%}" if 'probability' in r else 'unavailable'])+' |\n'
    text+='\nSource: research/live_snipe/oct30/DABBLE_1Q_2026-10-30.md; ESPN public scoreboard/summary. Zero recorded stats are used only for an identified player in a completed game.\n'
    REPORT.write_text(text); (OUT/'grades_2026-10-30.json').write_text(json.dumps(dict(updated=now,states=states,rows=rows),indent=2)); print(now,states,flush=True)
    return len(states)==5 and all(s['final'] for s in states)
def commit_grade():
    """Commit only this worker's grade document; never include a shared staged path."""
    relative=str(REPORT.relative_to(ROOT))
    for attempt in range(30):
        if (ROOT/'.git/index.lock').exists(): time.sleep(2); continue
        try:
            subprocess.run(['git','add','--',relative],cwd=ROOT,check=True)
            staged=subprocess.run(['git','diff','--cached','--quiet','--',relative],cwd=ROOT)
            if staged.returncode==0: return
            subprocess.run(['git','commit','-m','Grade Oct 30 NBA first-quarter research picks from ESPN finals','--',relative],cwd=ROOT,check=True)
            receipt=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
            (OUT/'grade_commit.txt').write_text(receipt+'\n'); return
        except subprocess.CalledProcessError:
            time.sleep(2)
    raise RuntimeError('Could not commit own grade after waiting for git index')

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'grade.lock').open('w')
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: raise RuntimeError('A first-quarter grader is already running')
    ap=argparse.ArgumentParser(); ap.add_argument('--poll',action='store_true'); ap.add_argument('--commit-final',action='store_true'); args=ap.parse_args()
    (OUT/'grade.pid').write_text(str(os.getpid()))
    while True:
        try:
            if grade_once():
                if args.commit_final: commit_grade()
                break
        except Exception as ex: print(repr(ex),flush=True)
        now=datetime.now(ZoneInfo('America/Los_Angeles'))
        if not args.poll or now.strftime('%Y-%m-%d')>'2026-10-30' or (now.hour,now.minute)>=(23,30):
            if args.commit_final: commit_grade()
            break
        time.sleep(600)
if __name__=='__main__': main()
