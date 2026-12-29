"""Frozen-source joint ticket burn: python3 -m research.cal89.wave20_joint_backtest."""
import hashlib
import itertools
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from engine import parlay_rules as rules
from research.cal89.wave10_backtest import ROOT, numeric

DEST = ROOT/'research/loop_runs/confident_picks_wave20_2026-10-28'
SOURCE = ROOT/'research/loop_runs/confident_picks_wave19_2026-10-28/W2_reliability.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def structural_reasons(legs):
    # Numeric-only diagnostics retain player/game caps without inventing role evidence.
    players = [str(r['player']).casefold().strip() for r in legs if r.get('player')]
    games = Counter(r.get('event_id') or r.get('game') for r in legs)
    reasons = []
    if len(set(players)) != len(players): reasons.append('At most one leg per player')
    if None in games or '' in games: reasons.append('Game identity required for correlation cap')
    if max(games.values()) > 2: reasons.append('At most two legs per game')
    return reasons


def stats(tickets):
    graded = [t for t in tickets if t['realized'] is not None]
    n = len(graded)
    avg = lambda field: sum(t[field] for t in graded)/n if n else None
    return dict(tickets=len(tickets),graded=n,ungraded=len(tickets)-n,
                wins=sum(t['realized'] for t in graded),realized_hit_rate=avg('realized'),
                mean_independent_model_product=avg('independent_model_product'),
                mean_ask_product=avg('ask_product'),
                realized_minus_independent=avg('residual'),
                brier=avg('squared_error'),
                nights=sorted({t['date'] for t in tickets}),
                same_game_tickets=sum(t['shared_game'] for t in tickets))


def main():
    frozen = json.loads(SOURCE.read_text())
    rows = frozen['numeric_candidates']
    scans = ROOT/'data/live_snipe/scans_2026-10-21.jsonl'
    first = {}
    for raw in sorted((json.loads(l) for l in scans.read_text().splitlines() if l.strip()),key=lambda r:r['scan_ts']):
        first.setdefault(raw['ticker'],raw)
    for r in rows:
        assert numeric(r)
        r['leg_id'] = f"{r['source']}:{r['source_id']}"
        if r['source']=='live_scans_v1':
            raw=first[r['source_id']]
            r['captured_at']=datetime.fromtimestamp(raw['scan_ts'],timezone.utc).isoformat()
            assert raw['est']==r['p'] and raw['ask']==r['ask']
        r['full_admitted'],r['exclusion_reasons']=rules.admit(r)
    tickets=[]; cohorts={}; rejects={}
    for scope in ('same_capture','night_inventory'):
        groups=defaultdict(list)
        for r in rows:
            gate='full_admission' if r['full_admitted'] else 'numeric_only_unconfirmed_props' if r.get('player') and not (r.get('starter') is True and r.get('in_lineup') is True) else 'numeric_only_other'
            key=(r['source'],r['timing'],r['date'],gate,r['captured_at'] if scope=='same_capture' else 'all_captures')
            groups[key].append(r)
        for key,legs in sorted(groups.items()):
            for size in (2,3,4):
                label='/'.join((scope,*key,str(size)))
                accepted=[]; rejected=Counter()
                for combo in itertools.combinations(sorted(legs,key=lambda r:r['leg_id']),size):
                    reasons=rules.combo_reasons(combo) if key[3]=='full_admission' else structural_reasons(combo)
                    if reasons:
                        rejected.update(set(reasons)); continue
                    p=math.prod(r['p'] for r in combo); ask=math.prod(r['ask'] for r in combo)
                    # Eligibility never depends on outcomes; unknown legs leave joint result unknown.
                    y=math.prod(r['y'] for r in combo) if all(type(r.get('y')) is int and r['y'] in (0,1) for r in combo) else None
                    t=dict(cohort=label,date=key[2],leg_ids=[r['leg_id'] for r in combo],n_legs=size,
                           independent_model_product=p,ask_product=ask,realized=y,
                           residual=y-p if y is not None else None,squared_error=(y-p)**2 if y is not None else None,
                           shared_game=len({r.get('event_id') or r.get('game') for r in combo})<size)
                    accepted.append(t)
                cohorts[label]=stats(accepted);rejects[label]=dict(rejected);tickets.extend(accepted)
    report=dict(status='NOT-READY',generated_at=datetime.now(timezone.utc).isoformat(),
        rules=dict(our_model_p_min=.89,ask_min_exclusive=0,ask_max=.90,model_minus_ask_max=.15,production_rules_unchanged=True),
        provenance=dict(source=str(SOURCE.relative_to(ROOT)),source_sha256=digest(SOURCE),scan_sha256=digest(scans),script_sha256=digest(Path(__file__)),rules_sha256=digest(ROOT/'engine/parlay_rules.py')),
        source_inventory=frozen['inventory'],source_conflicts=frozen['conflicts'],source_live_coverage=frozen['live_coverage'],
        methodology=[
            'Use frozen Wave19 historical candidates, earliest exact-contract capture before admission/outcome filtering; no model refit or market-mid substitution.',
            'Enumerate every unordered 2–4 leg combination, without outcome-based selection. Sources, timing, dates and admission classes remain separate.',
            'Primary same_capture cohort requires identical freeze timestamp or scan_ts; night_inventory is a sensitivity diagnostic with no claim quotes coexisted. Never pool scopes or overlapping source cohorts.',
            'Full-admission tickets call unchanged combo_reasons, including player uniqueness, two legs/game, model floor and estimated EV. Numeric-only unconfirmed props retain structural caps but are never admitted tickets.',
            'Independent model product compared with all-legs-win binary result; missing/nonbinary grades remain unknown. Ask product is only a price benchmark, not an actual combo/RFQ quote. No profit or executable EV is inferred.',
            'Combinations reuse legs and games, and alternate lines share outcomes. Ticket count is not independent sample size; no binomial confidence interval or significance claim is valid here.',
            'Only one graded night; no established historical fit cutoff or untouched holdout. Observational paper burn cannot validate independence or justify promotion.'],
        legs=rows,cohorts=cohorts,rejection_reason_counts=rejects,tickets=tickets,
        network_calls=0,odds_api_calls=0,orders=0,production_writes=0,model_promotion=False)
    DEST.mkdir(exist_ok=True)
    (DEST/'W2_joint_backtest.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    lines=['# Wave20 W2 joint ticket backtest burn','','**NOT-READY. Rules unchanged; paper analysis only.**','',
        f"Frozen historical inventory: {frozen['input_rows']:,} records; {len(rows)} numeric qualifying legs, {sum(r['full_admitted'] for r in rows)} fully admitted. No confirmed-prop sample.",'',
        '| Scope / source / timing / class / capture / legs | Wins / graded | Mean independent product | Realized | Realized − product | Brier |',
        '|---|---:|---:|---:|---:|---:|']
    for label,m in cohorts.items():
        if not m['tickets']: continue
        fields=label.split('/');display='/'.join([fields[0],fields[1],fields[2],fields[4],fields[5],fields[-1]])
        pc=lambda x:'—' if x is None else f'{x:.2%}'
        lines.append(f"| {display} | {m['wins']}/{m['graded']} | {pc(m['mean_independent_model_product'])} | {pc(m['realized_hit_rate'])} | {pc(m['realized_minus_independent'])} | {m['brier']:.4f} |")
    lines+=['',*report['methodology'],'',
        'Same-capture rows may represent multiple separate captures: exact groups, rejected-combination counts, leg identifiers, timestamps and every ticket are in W2_joint_backtest.json. All admitted live legs won, but they cover just two games on October 21. A high combinatorial win count adds no independent nights. Numeric-only prop outcomes provide diagnostics without evidence of confirmed lineup admission.','',
        'Reproduce: `python3 -m research.cal89.wave20_joint_backtest`. Frozen Wave19 inputs and original local scans only; zero network/API calls, orders or production writes.']
    (DEST/'W2_SUMMARY.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(legs=len(rows),ticket_records=len(tickets),nonempty_cohorts=sum(bool(m['tickets']) for m in cohorts.values()))))

if __name__=='__main__': main()
