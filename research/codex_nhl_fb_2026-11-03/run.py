"""Daily scoring or full reproducible backtest, scoped to this research folder."""
import argparse
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
HERE=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser();p.add_argument('--date',default=datetime.now().date().isoformat())
    p.add_argument('--days',type=int,default=4);p.add_argument('--rebuild',action='store_true')
    p.add_argument('--refresh-public',action='store_true');p.add_argument('--entry-break-even',type=float)
    args=p.parse_args();env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    def call(script,*arguments):
        subprocess.run([sys.executable,str(HERE/script),*arguments],cwd=HERE.parents[1],env=env,check=True)
    if args.rebuild:
        if args.refresh_public:call('recent_cfb.py',args.date)
        for sport in ['nhl','nfl']:call('train.py','--sport',sport,'--rebuild-features')
        for sport in ['nhl','nfl','cfb']:call('games.py','--sport',sport)
        call('offer_audit.py');call('game_offer_audit.py');call('export.py')
    score_args=['--date',args.date,'--days',str(args.days)]
    if args.refresh_public:score_args+=['--refresh-public']
    if args.entry_break_even is not None:score_args+=['--entry-break-even',str(args.entry_break_even)]
    call('scorer.py',*score_args)
    # Daily export does not retrain or alter a frozen model/support artifact.
    from export import export_scores
    export_scores()
    if args.rebuild:call('report.py')


if __name__=='__main__':main()
