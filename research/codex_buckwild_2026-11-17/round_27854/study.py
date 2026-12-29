"""One-shot exploratory WNBA joint-scoring study, on immutable historical files."""
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
import gzip, hashlib, importlib.util, json, subprocess
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'WNBA_R27854_JOINT_LOOK.jsonl'
SCORED = LEDGER / 'WNBA_R27854_JOINT_SCORED.jsonl'
ABORT = LEDGER / 'WNBA_R27854_JOINT_ABORT.jsonl'
FAMILY = 'wnba|both_teams_80_points|shrunk_global_covariance'
SAMPLE = 'WNBA-GAME-2024-2025-ESPN'
REGISTER = '4b715cda7'
HELPER = ROOT / 'research/codex_buckwild_2026-11-17/round_27841/study.py'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def check():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists():
        raise ValueError('look already disposed')
    for p in (HERE/'PREREG.md', HERE/'inputs.sha256', LOOK):
        if subprocess.check_output(['git','show',f'{REGISTER}:{p.relative_to(ROOT)}'],cwd=ROOT) != p.read_bytes():
            raise ValueError('registration differs from commit')
    if not (LEDGER/'WNBA_R27841_TOTAL_RESIDUAL_SCORED.jsonl').exists():
        raise ValueError('missing prior overlapping look')
    for p in LEDGER.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            if not line.strip(): continue
            row=json.loads(line)
            if row.get('family_id')==FAMILY or row.get('sample_id')==SAMPLE:
                raise ValueError('unexpected prior family/sample result')
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        digest,path=line.split(maxsplit=1)
        if sha(ROOT/path)!=digest: raise ValueError('source hash changed')

def parse(payloads):
    games, seen, stats = [], {}, {}
    for year, expected, expected_neutral in [(2022,216,0),(2023,240,0),(2024,240,1),(2025,286,1)]:
        events=payloads[year].get('events')
        if not isinstance(events,list) or len(events)>=1000: raise ValueError('invalid archive')
        std=neutral=0
        for e in events:
            if e.get('season',{}).get('year')!=year or e.get('season',{}).get('type')!=2: continue
            competitions=e.get('competitions')
            if not isinstance(competitions,list) or len(competitions)!=1: raise ValueError('ambiguous competition')
            c=competitions[0]; typ=c.get('type',{})
            pair=(typ.get('id'),typ.get('abbreviation'))
            if pair in [('4','ALLSTAR'),('39','CC')]: continue
            if pair != ('1','STD'): raise ValueError('unexpected competition type')
            if c.get('status',{}).get('type',{}).get('completed') is not True: continue
            if not isinstance(c.get('neutralSite'),bool): raise ValueError('unknown neutral status')
            try:
                dt=datetime.fromisoformat(e['date'].replace('Z','+00:00'))
                if dt.tzinfo is None or dt.astimezone(timezone.utc).year != year: raise ValueError('bad date')
                day=dt.astimezone(timezone.utc).date().isoformat()
                cs=c['competitors']; sides={x['homeAway']:x for x in cs}
                if len(cs)!=2 or set(sides)!={'home','away'}: raise ValueError('bad sides')
                hid,aid=(str(sides[s]['team']['id']) for s in ('home','away'))
                hs,as_=(sides[s]['score'] for s in ('home','away'))
                if not hid or not aid or hid==aid or not isinstance(hs,str) or not hs.isdigit() or not isinstance(as_,str) or not as_.isdigit() or int(hs)==int(as_): raise ValueError('invalid scores or teams')
                gid=str(e['id'])
                if not gid or gid in seen: raise ValueError('duplicate or absent ID')
                seen[gid]=True
            except (KeyError,TypeError) as exc: raise ValueError('malformed standard game') from exc
            std+=1
            if c['neutralSite']:
                neutral+=1
                continue
            games.append((gid,year,day,hid,aid,int(hs)>=80,int(as_)>=80))
        if (std,neutral)!=(expected,expected_neutral): raise ValueError(f'coverage mismatch {year}: {std} / {neutral}')
        stats[str(year)]={'standard_finals':std,'neutral_excluded':neutral}
    return games,stats

def predictions(games):
    days=defaultdict(list)
    for g in games: days[g[2]].append(g)
    histories=defaultdict(lambda:deque(maxlen=10)); previous=deque(maxlen=200); out=[]
    for day in sorted(days):
        for gid,year,_,home,away,h,a in days[day]:
            hh,aa=histories[home],histories[away]
            if year>=2024 and min(len(hh),len(aa))>=5 and len(previous)>=100:
                ph=(1+sum(hh))/(2+len(hh)); pa=(1+sum(aa))/(2+len(aa))
                x=np.asarray(previous,dtype=float); n=len(x)
                cov=(np.mean(x[:,0]*x[:,1])-np.mean(x[:,0])*np.mean(x[:,1]))*n/(n+100)
                baseline=ph*pa; candidate=float(np.clip(baseline+cov,max(0,ph+pa-1),min(ph,pa)))
                out.append((gid,year,day,int(h and a),baseline,candidate))
        for gid,year,_,home,away,h,a in days[day]:
            histories[home].append(int(h)); histories[away].append(int(a)); previous.append((int(h),int(a)))
    return out

def score(rows):
    spec=importlib.util.spec_from_file_location('prior_score',HELPER)
    helper=importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
    return helper.score(rows,draws=5000,seed=27854)

def main():
    check()
    try:
        files=[ROOT/l.split(maxsplit=1)[1] for l in (HERE/'inputs.sha256').read_text().splitlines()]
        payloads={int(p.name[5:9]):json.loads(gzip.decompress(p.read_bytes())) for p in files}
        games,counts=parse(payloads); rows=predictions(games); result=score(rows)
        check()
        result.update(source_counts=counts,prereg_commit=REGISTER,source_hashes={str(p.relative_to(ROOT)):sha(p) for p in files},status='SCORED_EXPLORATORY')
        with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
        entry=dict(record_type='scored_look',status='SCORED_EXPLORATORY',round=27854,family_id=FAMILY,family_look_index=1,sample_id=SAMPLE,sample_look_index=2,max_scored_looks=3,counts_toward_family_cap=True,prereg_commit=REGISTER,n_games=result['n_games'],holm_p=[m['holm_p'] for m in result['metrics']],results_path=str((HERE/'results.json').relative_to(ROOT)),note='Second overlapping broad match-sample look after R27841 invalid cohort; exposed, unpriced.')
        with SCORED.open('x') as f: f.write(json.dumps(entry,sort_keys=True)+'\n')
        print(json.dumps(result,indent=2))
    except Exception as exc:
        with ABORT.open('x') as f: f.write(json.dumps(dict(record_type='aborted_look',status='ABORTED',round=27854,family_id=FAMILY,sample_id=SAMPLE,reason=str(exc)))+'\n')
        raise
if __name__=='__main__': main()
