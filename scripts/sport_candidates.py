#!/usr/bin/env python3
"""Offline NHL/NFL/CFB paper candidates. No operational files are written."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from models.sport_priors.candidates import generate,RUN


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sport',required=True,choices=['nhl','nfl','cfb'])
    p.add_argument('--date',required=True)
    p.add_argument('--input',type=Path,help='Optional JSON array of player offers; otherwise use read-only recorded boards.')
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    rows=json.loads(args.input.read_text()) if args.input else None
    result=generate(args.sport,args.date,input_rows=rows)
    output=args.output or RUN/f'candidates_{args.sport}_{args.date}.json'
    # This entry point is deliberately constrained to research output paths.
    research=RUN.parents[0].resolve()
    if not output.resolve().is_relative_to(research):
        raise SystemExit('Candidate output must be inside research/; operational paths are not allowed')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(f"{args.sport} {args.date}: {result['n_candidates']} paper probabilities; {result['n_flagged']} flagged -> {output}")


if __name__=='__main__':main()
