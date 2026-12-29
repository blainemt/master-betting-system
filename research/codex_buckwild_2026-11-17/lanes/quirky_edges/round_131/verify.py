import hashlib, json, subprocess
from pathlib import Path
from scipy.stats import false_discovery_control
P=Path(__file__).resolve().parent
r=json.loads((P/'results.json').read_text()); rel=str((P/'PREREG.md').relative_to(Path.cwd()))
checks={}
checks['prereg_commit_matches']=subprocess.check_output(['git','show',r['prereg_commit']+':'+rel])==(P/'PREREG.md').read_bytes()
checks['all_source_hashes_match']=all(hashlib.sha256(Path(f).read_bytes()).hexdigest()==h for f,h in r['source_sha256'].items())
tests=list(r['comparisons'].values()); ps=[x['splits']['pooled']['p'] for x in tests]+[1.]*5
checks['multiplicity_matches']=all(abs(x['q_bh']-b)<1e-12 and abs(x['q_by']-y)<1e-12 for x,b,y in zip(tests,false_discovery_control(ps,method='bh'),false_discovery_control(ps,method='by')))
checks['weighted_split_gains_match']=all(abs((x['splits']['2024-25']['n']*x['splits']['2024-25']['gain']+x['splits']['2025-26']['n']*x['splits']['2025-26']['gain'])/x['splits']['pooled']['n']-x['splits']['pooled']['gain'])<1e-12 for x in tests)
checks['gate_matches']=all(x['lead']==(all(x['splits'][k]['players']>=100 and x['splits'][k]['dates']>=30 and x['splits'][k]['gain']>0 for k in ['2024-25','2025-26']) and x['splits']['pooled']['ci95'][0]>0 and x['q_by']<.1) for x in tests)
checks['no_sealed_files_in_sources']=all('2026-27' not in f and 'H_SPREAD' not in f and 'PREREG_R18F_NFL_QBREC' not in f for f in r['source_sha256'])
assert all(checks.values()),checks
(P/'verification.json').write_text(json.dumps({'checks':checks,'scope':'Hashes and result arithmetic only; not independent reconstruction, roster, quote, settlement or execution verification.'},indent=2)+'\n')
print(checks)
