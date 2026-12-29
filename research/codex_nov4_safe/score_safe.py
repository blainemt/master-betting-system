"""Reuse the Nov4 exact-strike scorer without changing its files or models."""
from pathlib import Path
import json
import sys

sys.dont_write_bytecode = True
ROOT = Path('/workspace/master-betting')
sys.path.insert(0, str(ROOT))
from research.codex_nov4_kalshi import score

def main():
    score.BASE = ROOT/'research/codex_nov4_safe'
    score.CAP = score.BASE/'score_input'
    score.CAP.mkdir(exist_ok=True)
    for name in ('espn_nba.json', 'espn_nhl.json', 'injuries_nba.json', 'injuries_nhl.json', 'markets.json'):
        source = score.BASE/'capture'/name
        if name=='markets.json' and (source.parent/'final_markets.json').exists():
            source=source.parent/'final_markets.json'
        value = json.loads(source.read_text())
        if name.startswith('espn_'): value = value['payload']
        (score.CAP/name).write_text(json.dumps(value))
    score.main()

if __name__ == '__main__': main()
