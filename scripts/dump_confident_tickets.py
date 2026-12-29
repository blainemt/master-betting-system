"""Render cached HC paper tickets; no network, quote refresh, or orders."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def wave_dir(day):
    return ROOT / 'research/loop_runs' / f'confident_picks_wave17_{day}'


def dump_tickets(report, output_dir, *, now=None):
    from engine import parlay_rules as rules
    from engine.pregame import pregame
    from engine.quote_freshness import ticket_freshness, quote_age, MAX_QUOTE_AGE_MINUTES
    # Keep status and all displayed ages on one evaluation instant.
    now = now or datetime.now(timezone.utc)
    lines = ['# Paper HC tickets', '', f"Slate: {report['date']} | Rebuilt: {report.get('generated_at', 'unknown')}",
             '', 'Paper only. No orders. Cached asks require live revalidation.',
             'Model % is OUR model probability. Ask only: >0–90¢; model ≥89%; model − ask ≤15pp.',
             'Joint model product assumes independent legs.', '']
    tickets = [t for t in report.get('paper_tickets') or []
               if t.get('legs') and all(pregame(r, now) for r in t['legs'])]
    freshness = ticket_freshness(tickets, now)
    lines.append(f"Status: {freshness['status']} | Paper tickets: {len(tickets)}")
    lines.append(f'Ready for human review requires every ask captured within {MAX_QUOTE_AGE_MINUTES} minutes; missing, invalid or future capture times block READY.')
    lines.append(f"Freshness evaluated: {freshness['evaluated_at']}")
    for index, ticket in enumerate(tickets, 1):
        legs = ticket['legs']
        if not legs or rules.combo_reasons(legs):
            raise ValueError('Refusing to display an invalid HC ticket')
        probabilities = [rules.model_probability(leg) for leg in legs]
        lines.extend(['', f'## Ticket {index} — {len(legs)} legs', '',
                      '| Player | Game | Market | Selection | Line | model_p | Ask | Gap | Quote age |',
                      '|---|---|---|---|---|---:|---:|---:|---|'])
        def cell(value):
            return str(value if value is not None else '—').replace('|', '\\|').replace('\n', ' ')
        for leg, probability in zip(legs, probabilities):
            ask = rules.normalize(leg)['ask']
            fields = [cell(leg.get(k)) for k in ('player', 'game', 'market', 'selection', 'line')]
            fields += [f'{probability:.4%}', f'{ask * 100:.2f}¢', f'{(probability - ask) * 100:.4f}pp']
            age = quote_age(leg, now)
            fields.append((f"{age['age_minutes']:.2f} min" if age['age_minutes'] is not None else 'unknown') + ' (' + age['reason'] + ')')
            lines.append('| ' + ' | '.join(fields) + ' |')
        lines.extend(['', 'Joint model product: ' + ' × '.join(f'{p:.8g}' for p in probabilities)
                      + f' = {math.prod(probabilities):.8f} ({math.prod(probabilities):.4%})'])
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / 'TICKETS_READY.md'
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=folder, delete=False) as stream:
            name = stream.name
            stream.write('\n'.join(lines) + '\n')
        os.replace(name, target)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    print(dump_tickets(report, args.output_dir or args.report.parent))


if __name__ == '__main__':
    main()
