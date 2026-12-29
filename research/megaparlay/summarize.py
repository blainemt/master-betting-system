"""Generate machine-readable coverage and reference evidence for the handoff."""
from collections import Counter
import csv
import io
from pathlib import Path
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT,HERE,digest,read,write,now,wilson


def run():
    cap=HERE/'capture_sports';score=read(HERE/'scoring_final/summary.json')
    rows=read(HERE/'scoring_final/scored.json.gz');unresolved=score['unsupported']
    # A CSV makes every sport/series gap reviewable without opening 33k rows.
    text=io.StringIO();writer=csv.DictWriter(text,fieldnames=['sport','series','reason','markets'])
    writer.writeheader();writer.writerows(unresolved)
    path=HERE/'unsupported_models.csv'
    with path.open('x') as f:f.write(text.getvalue())
    captured=read(cap/'markets.json.gz');original=HERE/'capture_nov4_5'
    for name in ('event_inventory.json.gz','event_audit.json.gz','receipts.json.gz'):
        write(cap/name,read(original/name))
    audit=dict(created_at=now(),sports_contracts=len(captured),unique_tickers=len({m['ticker'] for m in captured}),
        events_with_slate_contracts=len({m['event_ticker'] for m in captured}),
        series_with_slate_contracts=len({m['ticker'].split('-')[0] for m in captured}),
        scored=sum(r['p'] is not None for r in rows),unscored=sum(r['p'] is None for r in rows),
        by_day={d:dict(captured=sum(m['_slate_day']==d for m in captured),
                    scored=sum(r['day']==d and r['p'] is not None for r in rows),
                    numeric85=sum(r['day']==d and (r['p'] or 0)>=.85 for r in rows),
                    numeric90=sum(r['day']==d and (r['p'] or 0)>=.90 for r in rows)) for d in ('2026-11-04','2026-11-05')},
        unsupported_models_file='unsupported_models.csv',
        unknown_date_events=read(original/'event_inventory.json.gz')['undated'],
        source_hashes={str(p.relative_to(ROOT)):digest(p) for p in [cap/'markets.json.gz',cap/'series.json.gz',cap/'event_inventory.json.gz',cap/'event_audit.json.gz',cap/'receipts.json.gz']},
        scope='All enumerated public Sports events in the two-day date/milestone window. All undated events inspected; unresolved dates retained explicitly. No future-listing completeness claim.')
    write(HERE/'coverage_audit.json',audit)
    write(HERE/'live_rebounds_reference.json',dict(status='historical_test_Wilson_pass_only',mode='live',sport='nba',stat='rebounds',
        wins=160,independent_test_games=165,wilson95=wilson(160,165),supports_floor=.90,
        separate_rule_validation_games=56,required_validation_games=100,deployable=False,
        familywise_adjusted=False,price_validation=False,
        source='research/codex_live_2026-11-03/safe_rules_test.json',
        source_sha256=digest(ROOT/'research/codex_live_2026-11-03/safe_rules_test.json'),
        scope='First qualifying rebound at eight fixed live clocks; p92-97; starter on court, <4 fouls, >=5 prior games, <15 margin, >=3 teammates designated starters still on court, 1-2 needed, >=4 minutes remaining. Never a pregame certificate.'))
    print({k:v for k,v in audit.items() if k not in ('unknown_date_events','source_hashes')},flush=True)


if __name__=='__main__':run()
