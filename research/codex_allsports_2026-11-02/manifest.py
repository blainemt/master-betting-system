"""Record reproducibility hashes and concurrent-state differences; never revert."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from models.sport_priors.data import ROOT
OUT=Path(__file__).resolve().parent

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def run():
 before=json.loads((OUT/'protected_before.json').read_text())
 differences=[p for p,h in before.items() if not (ROOT/p).exists() or sha(ROOT/p)!=h]
 current={str(p.relative_to(ROOT)) for folder in ('data/real_bets','data/lists') for p in (ROOT/folder).rglob('*') if p.is_file()}
 new=sorted(current-set(before))
 own=[*sorted((ROOT/'models/sport_priors').glob('*.py')),ROOT/'scripts/sport_candidates.py',ROOT/'tests/test_sport_priors.py',ROOT/'REPORT.md']
 own += sorted(p for p in OUT.rglob('*') if p.is_file() and (p.suffix in ('.py','.json','.md','.csv') or p.name.endswith('.json.gz'))
               and p.name not in ('audit_manifest.json','PROMPT.md') and not p.name.startswith('candidates_') and '__pycache__' not in str(p))
 own += sorted(OUT.glob('candidates_*.json.gz'))
 # Hash original football panels and official NHL boxscore source inputs.
 inputs=sorted((ROOT/'data/raw').glob('nfl_week_*.csv'))+[ROOT/'data/raw/nfl_games.csv',ROOT/'data/raw/cfb/games.jsonl',ROOT/'data/raw/cfb/players.jsonl']
 inputs+=sorted((ROOT/'data/raw/nfl_v2').glob('snap_counts_*.csv'))
 inputs+=sorted((ROOT/'data/raw/nhl_box').glob('*.json'))+sorted((ROOT/'data/raw/nhl_v2/box').glob('*.json'))
 inputs+=sorted((ROOT/'data/raw/nhl_v2/rosters').glob('*.json'))
 roster=ROOT/'data/raw/nfl_v4/roster_weekly_2026.csv'
 if roster.exists():inputs.append(roster)
 result=dict(generated=datetime.now(timezone.utc).isoformat(),head_at_audit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
  artifacts={str(p.relative_to(ROOT)):sha(p) for p in own},inputs={str(p.relative_to(ROOT)):sha(p) for p in inputs},
  protection=dict(initial_files=len(before),preexisting_real_bet_files_changed=[p for p in differences if p.startswith('data/real_bets/')],
                  list_files_with_concurrent_differences=[p for p in differences if p.startswith('data/lists/')],new_paths_during_run=new,
                  note='This run writes no real-bet/list paths. Shared workspace services and separate runs remain active; differences are recorded, not reverted.'),
  own_write_scope=['models/sport_priors/','scripts/sport_candidates.py','tests/test_sport_priors.py','REPORT.md','research/codex_allsports_2026-11-02/'])
 (OUT/'audit_manifest.json').write_text(json.dumps(result,indent=2))
 print('manifest recorded',len(result['artifacts']),'artifacts;',len(inputs),'inputs;',len(differences),'concurrent protection differences')

if __name__=='__main__':run()
