"""Saturday default builds the football weekend; explicit dates read legacy freezes."""
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from daily_top_bets import main as frozen_main


def main(argv=None, *, nfl=True):
    argv=list(sys.argv[1:] if argv is None else argv)
    explicit=any(a=='--date' or a.startswith('--date=') for a in argv)
    legacy=any(a in ('--db','--tag') or a.startswith(('--db=','--tag=')) for a in argv)
    if not explicit and not legacy and datetime.now(ZoneInfo('America/Los_Angeles')).weekday()==5:
        from weekend_football_slate import main as weekend_main
        return weekend_main(argv)
    return frozen_main(argv,nfl=nfl)

if __name__=='__main__': raise SystemExit(main())
