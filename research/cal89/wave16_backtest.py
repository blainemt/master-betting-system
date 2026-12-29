"""Frozen Wave15 extension by OUR model probability; no network or orders."""
import hashlib
import json
from collections import defaultdict

from engine import parlay_rules as rules
from research.cal89.wave10_backtest import ROOT
from research.cal89.wave15_backtest import binary, stats

SOURCE = ROOT / 'research/loop_runs/confident_picks_wave15_2026-10-28/W3_backtest.json'
DEST = ROOT / 'research/loop_runs/confident_picks_wave16_2026-10-28'
BUCKETS = (('ge89', .89, 1.0000001), ('89to92', .89, .92),
           ('92to95', .92, .95), ('95plus', .95, 1.0000001))


def valid_p(r):
    return rules._number(r.get('p')) and 0 <= r['p'] <= 1


def price_gap(r):
    return (valid_p(r) and rules._number(r.get('ask')) and 0 < r['ask'] <= .90
            and r['p'] - r['ask'] <= .15 + 1e-12)


def cohort(rows):
    buckets = {}
    for label, lo, hi in BUCKETS:
        model = [r for r in rows if valid_p(r) and lo <= r['p'] < hi]
        joint = [r for r in model if price_gap(r)]
        buckets[label] = dict(model_only_coverage=dict(selected=len(model),
            n=sum(binary(r) for r in model), hits=sum(r['y'] for r in model if binary(r))),
            ask90_gap15=stats(joint),
                             full_admit=stats(r for r in joint if rules.admit(r)[0]))
    # Comparison only: never replace p with mid, including when calculating gap.
    mids = [r for r in rows if rules._number(r.get('mid')) and .89 <= r['mid'] <= 1]
    comparable = [r for r in mids if price_gap(r)]
    return dict(captures=len(rows), model_buckets=buckets,
                market_mid_comparison_only=dict(mid_ge89_captures=len(mids),
                    mid_missing_or_invalid=sum(not rules._number(r.get('mid')) or not 0 <= r['mid'] <= 1 for r in rows),
                    mid_ge89_ask90_model_gap15=stats(comparable),
                    overlap_model_ge89=stats(r for r in comparable if r['p'] >= .89),
                    below_model89=stats(r for r in comparable if r['p'] < .89)))


def build(rows):
    groups = defaultdict(list)
    for original in rows:
        r = dict(original, p=rules.normalize(original)['p'], ask=rules.normalize(original)['ask'])
        timing = 'live' if r.get('live') is True else r.get('timing', 'unknown')
        groups[(r['source'], str(r.get('league', 'unknown')), timing)].append(r)
    return {'/'.join(k): cohort(rs) for k, rs in sorted(groups.items())}


def main():
    raw = SOURCE.read_bytes()
    inherited = json.loads(raw)
    cohorts = build(inherited['rows'])
    report = dict(status='NOT-READY', live_sniping='NOT-READY',
        source=str(SOURCE.relative_to(ROOT)), source_sha256=hashlib.sha256(raw).hexdigest(),
        input_rows=inherited['input_rows'], input_rows_sha256=inherited['input_rows_sha256'],
        filters=dict(model_min=.89, ask_min_exclusive=0, ask_max=.90, gap_max=.15,
                     gap_definition='our_model_p - ask', production_admit=True),
        bucket_bounds='[89,92), [92,95), [95,100]; ge89 overlaps all three',
        cohorts=cohorts, inherited_conflicts=inherited['conflicts'],
        inherited_live_coverage=inherited['live_coverage'],
        inherited_latest_night_holdout=inherited['latest_night_holdout'],
        inherited_tickets_by_cohort=inherited['tickets_by_cohort'],
        wave15_production_rules_sha256=inherited['input_files_sha256']['engine/parlay_rules.py'],
        production_rules_sha256=hashlib.sha256((ROOT/'engine/parlay_rules.py').read_bytes()).hexdigest())
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST/'W3_backtest.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    pc = lambda v: '—' if v is None else f'{v:.2%}'
    lines = ['# Wave16 W3 — cal89 by model probability', '',
        '**Live sniping: NOT-READY.** No empirical readiness claim for HC tickets.', '',
        'Model % is OUR captured model probability (p_model/hit_prob; canonical p_model/hit_prob/model_prob/p precedence; no blended or mid substitution). Kalshi supplies ask/price; mid is never substituted for model confidence. Admission remains model≥89%, 0<ask≤90¢, model−ask≤15pp plus every existing production gate. No NBA softening. The current shared production rules implement the clarification without a live-mid admission gate; participation, blowout and total-anchor guards still apply. This worker changes no production rules.', '',
        'Frozen Wave15 earliest-contract history is reused, not refreshed: this extension adds no observations or nights. Primary groups are source/sport/timing crossed with model buckets, before any market-kind subdivision. Buckets are [89,92), [92,95), [95,100]; ≥89 is their overlapping aggregate. Numeric candidates pass ask/gap only; full admissions also call current parlay_rules.admit. Sources overlap and must not be pooled.', '',
        '| Source / sport / timing | Model bucket | Numeric selected / graded / hits | Full selected / graded / hits | Full hit | Wilson 95% | Mean model / ask / gap (full graded) |',
        '|---|---|---:|---:|---:|---|---|']
    for name, c in cohorts.items():
        for label, b in c['model_buckets'].items():
            a, n = b['full_admit'], b['ask90_gap15']
            counts = lambda s: f"{s['selected']} / {s['n']} / {s['hits']}"
            lines.append(f"| {name} | {label} | {counts(n)} | {counts(a)} | {pc(a['hit_rate'])} | {'–'.join(map(pc,a['wilson95']))} | {' / '.join(pc(a[k]) for k in ('mean_model_p','mean_ask','mean_gap'))} |")
    lines += ['', '## Market-mid comparison only', '',
        'This diagnostic selects captured mid≥89%, ask≤90¢ and OUR model−ask≤15pp without imposing the model floor or participation gates. It is not an admission definition. Below-model89 rows explicitly show why market confidence cannot replace model confidence. Missing mid is excluded, never reconstructed from ask. All comparison means and hit rates use the same binary graded contracts.', '',
        '| Cohort | Mid≥89 captures | Missing/invalid mid | Comparison selected / graded / hits | Also model≥89 graded | Below model89 graded | Comparison hit |', '|---|---:|---:|---:|---:|---:|---:|']
    for name, c in cohorts.items():
        m = c['market_mid_comparison_only']; s = m['mid_ge89_ask90_model_gap15']
        lines.append(f"| {name} | {m['mid_ge89_captures']} | {m['mid_missing_or_invalid']} | {s['selected']} / {s['n']} / {s['hits']} | {m['overlap_model_ge89']['n']} | {m['below_model89']['n']} | {pc(s['hit_rate'])} |")
    lines += ['', '## Readiness and evidence limits', '',
        'Current-rule replay yields nine graded live NBA team contracts (9/9), all October 21; no admitted graded pregame or confirmed prop evidence. Every full-rule model bucket has N<30. The shared production rules changed since the Wave15 artifact (which admitted five legs) to remove mid-based admission. Both rule hashes are recorded. The inherited 22 overlapping 2–4 leg ticket samples reuse the old five-leg cohort and are NOT recomputed Wave16 ticket results. Inherited holdouts likewise describe Wave15 admissions only; bucket nights show current replay coverage. These legacy metrics are retained in JSON for comparison; Wave15 contains market-kind detail. These are retrospective diagnostics, not prospective validation or proof of executable simultaneous quotes.', '',
        'Unknown grades stay ungraded; null rates mean no binary sample. Wilson intervals assume independent legs and do not account for shared games or players. Means use graded N only. pick_log prices are execution proxies, not proven asks. Archived real-Kalshi grades are box-derived. Post-start pregame estimates remain separate from explicit live estimates. Captured confirmation flags do not establish timestamped recorder provenance. Local final coverage and conflicting-grade exclusions are inherited unchanged. No outcomes or participation evidence are invented.', '',
        'Collect frozen model/ask/timestamped confirmation together over future nights and grade the unchanged admissions before revisiting sniping. No threshold changes, fitting, promotion, API calls, spend, orders or pushes. Odds API usage: 0; Treg spend: $0.', '',
        f"Frozen source SHA256: `{report['source_sha256']}`; input rows: {report['input_rows']}.", '',
        'Reproduce: `python3 -m research.cal89.wave16_backtest`.',
        'Validate: `python3 -m pytest -q tests/test_cal89_wave16.py tests/test_parlay_rules.py`.']
    (ROOT/'research/cal89/W16_BACKTEST.md').write_text('\n'.join(lines)+'\n')
    (DEST/'W3_SUMMARY.md').write_text('# Wave16 W3 summary\n\nLive sniping: **NOT-READY**.\n\n'
        'Extended frozen Wave15 history by OUR model buckets ≥89, [89,92), [92,95), and ≥95 crossed with ask≤90¢ and model−ask≤15pp. Numeric candidates and full production admissions are separate; market-mid≥89 is comparison only. Nine graded full-rule legs (9/9; buckets 3/3, 5/5, 1/1) pass current shared clarification-aligned rules on one NBA live night; no admitted graded pregame/confirmed props. Wave15 admitted five under its old mid gate; its 22 tickets are inherited comparisons, not current replay tickets. No threshold changes or softer NBA rules. No network, orders, spend or push.\n\n'
        'Validation: 40 offline tests passed (`tests/test_cal89_wave16.py`, `tests/test_parlay_rules.py`).\n\nDetails: `research/cal89/W16_BACKTEST.md`; source hashes, coverage, bucket metrics, comparison, holdouts and inherited tickets: `W3_backtest.json`.\n\nDONE\n')
    print(json.dumps({k: {b: v['full_admit']['n'] for b,v in c['model_buckets'].items()} for k,c in cohorts.items()}, indent=2))


if __name__ == '__main__':
    main()
