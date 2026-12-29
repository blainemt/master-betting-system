"""Registered, single-run historical soccer margin distribution comparison."""
from collections import defaultdict, deque
from pathlib import Path
import hashlib, importlib.util, json, subprocess
import numpy as np
from scipy.special import ndtr

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT/'research/codex_manager/look_ledger'
FAMILY = 'soccer|home_win_by_2plus|empirical_margin_residual_vs_normal'
SAMPLE = 'GERMANY-BUNDESLIGA-2023-2025-OPENFOOTBALL'
LOOK = LEDGER/'SOCCER_R27869_MARGIN_LOOK.jsonl'
SCORED = LEDGER/'SOCCER_R27869_MARGIN_SCORED.jsonl'
ABORT = LEDGER/'SOCCER_R27869_MARGIN_ABORT.jsonl'
SEASONS = ('2021-22','2022-23','2023-24','2024-25')
parser_spec = importlib.util.spec_from_file_location('prior_parser',HERE.parent/'round_27860/study.py')
parser = importlib.util.module_from_spec(parser_spec); parser_spec.loader.exec_module(parser)


def forecasts(games):
    days=defaultdict(list)
    for game in games: days[game[0]].append(game)
    history=defaultdict(lambda:deque(maxlen=10)); residuals=deque(maxlen=300); out=[]
    for day in sorted(days):
        pending=[]
        for _,season,home,away,hg,ag in days[day]:
            a,b=history[home],history[away]
            if min(len(a),len(b))>=5:
                loc=(sum(a)/len(a)-sum(b)/len(b))/2
                if season in ('2324','2425') and len(residuals)>=100:
                    values=np.asarray(residuals)
                    sd=max(float(np.std(values)),1.)
                    normal=float(1-ndtr((1.5-loc)/sd))
                    empirical=float((1+np.count_nonzero(values>=2-loc))/(2+len(values)))
                    out.append((str(day),season,int(hg-ag>=2),normal,empirical))
                pending.append(hg-ag-loc)
        residuals.extend(pending)
        for _,_,home,away,hg,ag in days[day]:
            history[home].append(hg-ag); history[away].append(ag-hg)
    return out


def score(rows):
    if len(rows)<2 or len({r[2] for r in rows})<2: raise ValueError('insufficient outcomes')
    n=len(rows); rng=np.random.default_rng(27869)
    weights=rng.multinomial(n,np.full(n,1/n),size=5000)
    y=np.array([r[2] for r in rows]); base=np.array([r[3] for r in rows]); cand=np.array([r[4] for r in rows]); results=[]; raw=[]
    for metric in ('brier','log_loss'):
        if metric=='brier': a=(base-y)**2; b=(cand-y)**2
        else:
            aa=np.clip(base,.001,.999); bb=np.clip(cand,.001,.999)
            a=-(y*np.log(aa)+(1-y)*np.log1p(-aa)); b=-(y*np.log(bb)+(1-y)*np.log1p(-bb))
        diff=b-a; point=float(np.mean(diff)); boot=weights@diff/n
        raw.append((1+int(np.count_nonzero(np.abs(boot-point)>=abs(point))))/5001)
        results.append(dict(metric=metric,baseline=float(a.mean()),candidate=float(b.mean()),difference=point,ci95=np.quantile(boot,[.025,.975]).tolist()))
    adjusted=[0.,0.]; last=0.
    for rank,i in enumerate(np.argsort(raw)):
        last=max(last,min(1.,(2-rank)*raw[i])); adjusted[i]=last
    for r,p in zip(results,adjusted): r['holm_p']=p
    band=(cand>=.7)&(cand<=.9)
    return dict(n=n,by_season={s:sum(r[1]==s for r in rows) for s in ('2324','2425')},baseline_mean=float(base.mean()),candidate_mean=float(cand.mean()),hits=int(y.sum()),band_n=int(band.sum()),band_mean=float(cand[band].mean()) if band.any() else None,band_hits=int(y[band].sum()),metrics=results)


def check():
    if any(p.exists() for p in (SCORED,ABORT,HERE/'results.json')): raise RuntimeError('already resolved')
    for p in (HERE/'PREREG.md',LOOK,HERE/'study.py',HERE/'test_study.py',HERE.parent/'round_27860/study.py'):
        if subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT)!=p.read_bytes(): raise RuntimeError('uncommitted or changed: '+str(p))
    for p in LEDGER.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            try: r=json.loads(line)
            except json.JSONDecodeError: continue
            if r.get('family_id')==FAMILY or r.get('sample_id')==SAMPLE: raise RuntimeError('family/sample already scored')
    for ident in (FAMILY,SAMPLE):
        if ident in (ROOT/'research/model_continuous/look_ledger/ledger.json').read_text(): raise RuntimeError('older ledger match')


def main():
    check(); hashes={}; games=[]
    try:
        for season in SEASONS:
            url=f'https://raw.githubusercontent.com/openfootball/football.json/master/{season}/de.1.json'
            raw=subprocess.check_output(['curl','-fsSL','--max-time','30','--max-filesize','2000000',url],timeout=35)
            if len(raw)>2000000: raise ValueError('oversize')
            p=HERE/f'germany_{season}.json'; p.write_bytes(raw)
            hashes[p.name]=hashlib.sha256(raw).hexdigest(); games.extend(parser.parse(raw,season,306))
        check()
        for name,digest in hashes.items():
            if hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=digest: raise ValueError('source changed')
        result=score(forecasts(games)); result['source_sha256']=hashes
        (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
        SCORED.write_text(json.dumps(dict(record_type='scored_look',status='SCORED_EXPLORATORY',round=27869,family_id=FAMILY,sample_id=SAMPLE,family_look_index=1,sample_look_index=1,n_games=result['n'],holm_p=[m['holm_p'] for m in result['metrics']],results_path=str((HERE/'results.json').relative_to(ROOT)),note='Retrospective data, unpriced, no promotion.'))+'\n')
        print(json.dumps(result,indent=2))
    except Exception as exc:
        ABORT.write_text(json.dumps(dict(record_type='aborted_look',status='ABORTED_UNSCORED',round=27869,family_id=FAMILY,sample_id=SAMPLE,reason=str(exc),source_sha256=hashes))+'\n')
        raise

if __name__=='__main__': main()
