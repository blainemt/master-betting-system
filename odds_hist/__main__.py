import argparse
from .pull import pull


def main():
    p = argparse.ArgumentParser(description='Cached historical props and honest real-line evaluation')
    sub = p.add_subparsers(dest='command', required=True)
    for name in ('pull','eval'):
        s = sub.add_parser(name)
        s.add_argument('--sport',required=True)
        s.add_argument('--season',required=True)
        s.add_argument('--markets',required=True)
        s.add_argument('--start-date')
        s.add_argument('--end-date')
        if name == 'pull':
            s.add_argument('--max-spend',type=int,required=True)
            s.add_argument('--floor',type=int,default=35)
            s.add_argument('--sample-games',type=int)
            s.add_argument('--limit-games',type=int,help='Stop after K selected games; preserve sample grid for pilot cost probe')
            s.add_argument('--dry-run',action='store_true')
            s.add_argument('--refresh-listings',action='store_true',help='Use each selected day listing instead of older future IDs; automatic for NFL/NHL')
            s.add_argument('--schedule-dates',action='store_true',help='Use cached regular-season schedule dates to avoid off-days')
            s.add_argument('--run-set',help='Persistent budget group for resumable multi-season runs')
            s.add_argument('--sport-cap',type=int)
            s.add_argument('--set-cap',type=int)
            s.add_argument('--key-file',help='Optional dotenv override; never logged')
        else:
            s.add_argument('--event-ids-file',help='Restrict evaluation to a frozen pilot event manifest')
            s.add_argument('--output',default='odds_hist_pilot')
    args = p.parse_args()
    if args.command == 'pull':
        pull(args)
    else:
        if args.sport=='all':
            if args.season!='all' or args.markets!='all':
                p.error('Use --sport all --season all --markets all for the combined report')
            from .report import main as report
            import sys
            sys.argv=[sys.argv[0]]
            report()
        else:
            from .eval import evaluate
            evaluate(args)


if __name__ == '__main__':
    main()
