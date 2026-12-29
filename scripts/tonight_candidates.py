"""Offline exhaustive candidate evidence; no feed refresh, orders or DB writes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import parlay_rules as rules
from models.serve_cap import serve_p_or_none
from scripts.confident_picks_rebuild import rebuild
from recorder.storage import path as recorder_path


def classify(row):
    p, ask = rules.model_probability(row), row.get('ask')
    if not rules._number(p) or not rules._number(ask) or not 0 < ask <= 1:
        return 'OTHER'
    reasons = rules.admit(row)[1]
    if (.89 <= p <= 1 and ask <= .90 and p - ask <= .15 + 1e-12
            and reasons == ['Prop requires a starter in the confirmed lineup']
            and all(row.get(k) is not False for k in ('starter', 'pregame_starter', 'in_lineup'))):
        return 'A'
    if .89 <= p <= 1 and ask > .90:
        return 'B'
    if 0 <= p < .89 and ask <= .90:
        return 'C'
    return 'ADMITTED' if not reasons else 'OTHER'


def candidates(report):
    out = []
    for i, row in enumerate(report['placeable']['candidate_rows'], 1):
        r = dict(row)
        p = rules.model_probability(r)
        field = next((k for k in ('p_model', 'model_prob', 'hit_prob', 'p') if r.get(k) is not None), None)
        raw = p
        try: p = serve_p_or_none(p) if p is not None else None
        except (ValueError, TypeError): p = None
        saturated = raw is not None and p is None
        r.update(candidate_id=i, model_p=p, model_p_raw=raw, model_p_saturated=saturated, model_percent_source=field,
                 gap=p-r['ask'] if rules._number(p) and rules._number(r.get('ask')) else None,
                 confirmed=r.get('in_lineup'), section='OTHER' if saturated else classify(r))
        out.append(r)
    return out


def markdown(data):
    lines = ['# Wave19 W4 — tonight candidates', '',
             f"Slate: {data['date']} PT. Evaluated: {data['generated_at']}. Status: **{data['status']}**.", '',
             'PAPER / cached evidence only. No orders. Each row is a source observation; repeated contracts from different freezes are retained. Unknown flags remain null.', '',
             'Model % = OUR model_p, selected by engine.parlay_rules.model_probability (p_model → model_prob → hit_prob → p). Mid, implied and blended prices are never candidates for this field. Cached scoring uses top_lists.model_prob → _row.hit_prob → p_model. JSON retains original fields, source snapshot, capture times and rejection reasons.', '',
             f"Coverage: {len(data['candidates'])} scored frozen/cached legs; {data['live_count']} marked live. No tonight live scan file exists; October 21 live scans are excluded. Unsupported cached models are counted separately, never replaced with mid: {json.dumps(data['model_excluded'], sort_keys=True)}.", '',
             'Admission unchanged: model≥89%, 0<ask≤90¢, model−ask≤15pp plus all shared role, NBA and risk gates. A requires the sole failure to be missing confirmation; explicit OUT/bench is excluded from A. Static status applies only at evaluation time.', '']
    labels = {'A':'A — would admit if confirmed; missing only starter/confirmed lineup', 'B':'B — ask >90¢ despite model ≥89%', 'C':'C — model <89% at ask ≤90¢', 'ADMITTED':'Admitted', 'OTHER':'Other blockers / missing evidence'}
    def fmt(x): return 'null' if x is None else f'{100*x:.4f}'
    for section, title in labels.items():
        rows = [r for r in data['candidates'] if r['section'] == section]
        lines += [f'## {title} ({len(rows)})', '', '| ID | Game / player | Market / selection / line | OUR Model % | Ask ¢ | Gap pp | Starter | Confirmed | Failures |', '|---|---|---|---:|---:|---:|---|---|---|']
        for r in rows:
            cells = [r['candidate_id'], str(r.get('game') or r.get('event_id'))+' / '+str(r.get('player')), ' / '.join(str(r.get(k)) for k in ('market','selection','line')), fmt(r['model_p']), fmt(r.get('ask')), fmt(r['gap']), r.get('starter', r.get('pregame_starter')), r['confirmed'], '; '.join(r['combo_rejection_reasons'])]
            lines.append('| '+' | '.join(str(x).replace('|','/') for x in cells)+' |')
        if not rows: lines += ['','None.']
        lines += ['']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date', default='2026-10-28')
    parser.add_argument('--output-dir', type=Path, default=ROOT/'research/loop_runs/confident_picks_wave19_2026-10-28')
    args = parser.parse_args()
    report = rebuild(args.date, ROOT/'data/master.db', recorder_path(), dry_run=True)
    rows = candidates(report)
    data = dict(date=args.date, generated_at=report['generated_at'], status=report['readiness']['status'],
                paper=True, offline=True, orders_placed=False, model_field='model_p',
                sources=report['sources'], counts=dict(Counter(r['section'] for r in rows)),
                live_count=sum(bool(r.get('live')) for r in rows),
                model_excluded=report['failure_counters']['cached_model'], candidates=rows)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir/'W4_CANDIDATES.json').write_text(json.dumps(data, indent=2, default=str)+'\n')
    (args.output_dir/'W4_CANDIDATES.md').write_text(markdown(data).rstrip()+'\n')
    # This schema is the read-only evidence consumed by /placeable latest_rebuild.
    (args.output_dir/f'confident_board_{args.date}.json').write_text(json.dumps(report, separators=(',', ':'), default=str)+'\n')
    print(json.dumps({k:v for k,v in data.items() if k not in ('sources','candidates')}, indent=2))


if __name__ == '__main__':
    main()
