"""Render the compact scorecard/report from the audited, immutable ledger."""
import collections
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'research/codex_dabble_tracker/REPORT.md'


def pct(p):
    return '—' if p is None else f'{100*p:.1f}%'


def cell(r):
    if not r or not r['n']:
        return '0/0; —'
    a, b = r['wilson_95']
    return f"{r['wins']}/{r['n']}; {pct(r['hit_rate'])} [{pct(a)}, {pct(b)}]"


def table(rows):
    groups = collections.defaultdict(dict)
    for r in rows:
        groups[(r['league'], r['market'])][r['side']] = r
    lines = ['| Sport / stat | Less: hits/N; rate [Wilson 95%] | More: hits/N; rate [Wilson 95%] | Interval vs 52.92% |',
             '|---|---|---|---|']
    for (sport, stat), sides in sorted(groups.items()):
        if not any(r['n'] for r in sides.values()):
            continue
        flags = []
        for side in ('less', 'more'):
            r = sides.get(side)
            if r and r['n']:
                flags.append(side.title()+': '+('above' if r['above_break_even_at_95'] else 'below' if r['below_break_even_at_95'] else 'crosses'))
        lines.append(f"| {sport.upper()} / {stat.replace('_',' ')} | {cell(sides.get('less'))} | {cell(sides.get('more'))} | {'; '.join(flags)} |")
    return '\n'.join(lines)


def main():
    data = json.loads((ROOT/'data/real_bets/dabble_slips_summary.json').read_text())
    ledger = list(csv.DictReader((ROOT/'data/real_bets/dabble_ledger.csv').open()))
    slips = data['slips']
    primary = [s for s in slips if s['cohort'] == 'delivered' and s['date'] >= '2026-10-25']
    n = data['overall_pick_exposures']; u = data['unique_normal_line_picks']
    text = f"""# Dabble results tracker — Oct 25–Nov 2, 2026

**No full-ticket wins can be verified.** All {len(primary)} reconstructed primary tickets have at least one losing leg. Blaine's statement that every delivered ticket was placed is the placement basis; missing platform receipts do not cause us to discard delivered slips. His recollection that two won cannot be reconciled to two all-leg wins from this archive.

The best reconstructed tickets are Oct 31 **13/16**, Nov 1 TD-safe **14/16**, and Nov 2 **14/16**. These qualify for partial Hedge returns under the standard table, not full wins. Actual shielded/boosted payouts and most stakes were not saved, so **cash profit and dollar ROI remain unknown**. The Oct 31 source explicitly estimates only **0.081x at 13/16** after shields, despite the unadjusted table paying 8x. Nov 1 TD-safe contains low-payout, heavily favored Less TDs; its 20x unadjusted scenario is not an estimate of its actual return. The two reported wins may refer to partial payouts or a submitted variant that differs from the saved delivery; this is an inference, not a verified reconciliation.

The search covered `research/`, `data/lists/`, `data/dabble_board/`, `data/iteration/` and available `codex_*` paths. The initial `rg -il dabble` inventory has 981 paths in [discovery_paths.txt](discovery_paths.txt). There are 24 retained manifests: 15 primary tickets, two morning revisions, one optional Kahuna variant, one ambiguous 20-candidate delivery, two ungrouped candidate sets, and three Oct 21 tickets outside the window. No separate Oct 25–27 delivery was recoverable. Board captures are quotes, not extra tickets. Empty/unavailable plan builders (including W35) and the Nov 3 policy-only `tomorrow_plan.json` contribute no slips.

**Overall accuracy:** primary ticket exposures **{n['wins']}/{n['n']} = {pct(n['hit_rate'])}**, Wilson 95% **[{pct(n['wilson_95'][0])}, {pct(n['wilson_95'][1])}]**, plus {n['void']} void. Removing repeated exposure gives **{u['wins']}/{u['n']} = {pct(u['hit_rate'])}**, Wilson **[{pct(u['wilson_95'][0])}, {pct(u['wilson_95'][1])}]**, plus {u['void']} void. Every primary pick has a result. The sole remaining unresolved pick is in the ambiguous Oct 29 candidate pool.

The W/L column means all active legs hit (W) or at least one lost (L). It does not mean cash profit. Hit/total drops DNPs and pushes. Payout columns below are **gross standard-table scenarios per $1**, with shields, boosts and correlation adjustments unknown. The local [payout JSON](../../data/dabble_payouts.json) agrees with the checked [Dabble payout-adjustment help page](https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks). Removed legs reduce the ticket size; a ticket below two active legs refunds.

| Delivery date | Slip | Hits/active | W/L | Voids | Standard gross return/$1 | Source |
|---|---|---:|---|---:|---:|---|
"""
    for s in primary:
        v = s['standard_table_return_x']
        source = s['source'].split('#')[0]
        text += f"| {s['date']} | {s['slip_id']} | {s['hits']}/{s['active_legs']} | {s['status']} | {s['counts'].get('void',0)} | {'unknown' if v is None else f'{v:g}x'} | [{Path(source).name}](../../{source}) |\n"
    text += """
**The full-win list is empty.** To make the strongest tickets reviewable, their misses were:

"""
    for ident in ('2026-10-31_d16', '2026-11-01_td_safe', '2026-11-02_d16'):
        s = next(s for s in slips if s['slip_id'] == ident)
        text += f"- **{ident}:** " + '; '.join(s['losing_picks']) + '.\n'
    text += """
**More vs Less, unique delivered normal lines.** A normal line is the exact saved Dabble strike; a shield or boost on the same strike remains a normal line for accuracy. Duplicate tickets do not multiply N. Optional variants, replaced drafts, candidate pools and 1Q picks do not enter this primary full-game scorecard. TDs are shown explicitly because their hit rates and payout adjustments differ greatly from ordinary props.

The reference is **52.92% per leg for a standard 16-leg Hedge**, found by solving the full payout-weighted expected return, including all partial tiers. Standard All-In alternatives require **57.74% (2 legs)**, **55.03% (3)** and **54.07% (6)**. The summary JSON contains every size/mode. These benchmarks assume equal independent leg probabilities. A marginal hit rate above the benchmark does not prove the actual ticket was profitable, especially with shields or same-game correlation. “Above/below” means the entire marginal Wilson interval clears/falls below the 16-Hedge reference; “crosses” means it does not.

"""
    text += table(data['more_less_scorecard']) + '\n'
    byside = {r['side']:r for r in data['non_td_scorecard'] if r['league'] == 'ALL'}
    text += f"\n**Without TDs:** Less **{cell(byside['less'])}**; More **{cell(byside['more'])}**. The More sample is too small for a reliable side comparison.\n"
    text += """
**Best/worst delivered stat types:** among side/stat cells with N≥10, Less anytime TD is 9/10 (90%), and Less NBA points is 8/10 (80%); their Wilson lower bounds are 59.6% and 49.0%. The weakest N≥10 cells are NBA threes Less 24/45 (53.3%) and NBA PRA Less 7/13 (53.8%). Rebounds Less is only 2/5 (40%), too small for the ranked comparison. Removing legacy Less-TD picks materially lowers overall Less accuracy; no policy change follows from these small samples.

**Broader pick_log normal-line comparison.** These are archived displayed forecasts, not extra placed tickets. The first pregame capture is retained per venue/event/player/stat/strike/side, in the same Oct 25–Nov 2 event-date window. A Dabble record must have `line == dabble_line`. A Kalshi record must exactly match a Dabble normal-strike event/player/stat/line; integer alt floors or nearby lines are not substituted. Both directions may exist on the same underlying stat; they remain dependent observations. Grouped audit rows retain original pick-log IDs in the compressed file linked from the summary JSON.

"""
    for venue, c in data['comparisons'].items():
        cov = c['coverage']
        text += f"**{venue}:** {cov['wins']}/{cov['n']} settled; {cov['void']} void and {cov['unresolved']} unresolved; {c['game_count']} distinct events represented. Unresolved observations are excluded from hit-rate denominators, and their absence can bias accuracy.\n\n"
        text += table(c['scorecard']) + '\n\n'
    text += """In the larger Dabble display cohort, NBA assists Less **489/718 (68.1%; 64.6–71.4%)** and NHL goals Less **272/374 (72.7%; 68.0–77.0%)** have high descriptive rates. NBA points+assists More **142/318 (44.7%; 39.3–50.1%)** and NBA points More **215/471 (45.6%; 41.2–50.2%)** are among the weakest N≥100 cells. These are selected displayed cohorts over a few slates, not an out-of-sample proof of an exploitable betting edge. The Kalshi exact-normal sample is only 60 settled picks; its large NHL no-goal component cannot be generalized to normal NBA overs/unders or to all Kalshi wagers.

Wilson 95% intervals are the requested binomial intervals, not game-cluster or portfolio uncertainty. Same-game outcomes, opposite sides and shared players violate independence. Neither all displayed rows nor their positive-looking confidence bounds establish realized ROI. The report does not pool the delivered-ticket and displayed-forecast populations.

**Retained revisions, variants, candidate pools and earlier entries:**

| Date | Artifact | Cohort | Hits/active | Void | Unresolved | Ticket reconstruction |
|---|---|---|---:|---:|---:|---|
"""
    for s in slips:
        if s in primary:
            continue
        text += f"| {s['date']} | {s['slip_id']} | {s['cohort']} | {s['hits']}/{s['active_legs']} | {s['counts'].get('void',0)} | {s['counts'].get('unresolved',0)} | {s['reconstruction']} |\n"
    text += """
The Oct 29 slip-2 final JSON has **20 ranked candidates**, while Dabble's saved maximum is 16. The old postmortem calls all 20 “played”; it cannot establish the submitted subset. All 20 are retained and graded as a candidate pool, rather than silently discarding four. **Dejounte Murray (NO), Less 1.5 threes**, is absent from the exact final box and game roster; the summary injury status is Day-To-Day, which does not prove DNP. This pick remains unresolved. A known losing subset means any submitted 16 of these 20 would still contain losses, but exact ticket payout cannot be reconstructed. The earlier live-board check refers to a different revision; its stale Rantanen/Zion changes are not applied to the final JSON.

The Oct 29 original top20 is a distinct candidate pool, not another 20-leg entry. The Oct 30 morning slips and fewer-boosts Kahuna variant are preserved separately; their delivery as alternatives does not prove separate submissions or backup swaps. The 1Q file has **18 individual picks, 5/18 hit**; it gives no exact ticket grouping. Terrence Shannon was explicitly skipped. 1Q outcomes were recomputed from final play-by-play, including a full-game scoring reconciliation, and were excluded from full-game normal-line accuracy.

The Nov 1 TD-safe and TD-scorer versions include **George Holani** and **Jaxon Smith-Njigba** from CHI@SEA, actually played **Nov 2**. Both original delivery dates and true event dates remain in the ledger. This was a historical violation of the today-only instruction, not a void. The delivered Less-TD version also predates the current More-only TD policy. Devontez Walker, Brock Wright and Cody White have no summary box row; exact ESPN event rosters/statistics prove `gamesPlayed=1` and zero TDs. They are wins for Less, not inferred DNPs.

Three Oct 21 entries were retained as a pre-window appendix (12/16, 11/16, 12/16), because they have actual recorded stakes. None is a full win. Their moved-line/adjustment uncertainty prevents treating standard-table scenarios as real profit.

**Files and validation:**

- [Per-pick ledger](../../data/real_bets/dabble_ledger.csv): player/team/stat/line/More-Less, delivery/event dates, source, grade and evidence URL; revisions and candidate pools are labeled.
- [Slip summary and scorecards](../../data/real_bets/dabble_slips_summary.json): all slip results, empty full-winner list, partial-return scenarios, Wilson intervals, exact normal-line comparison and break-even tables.
- [Reusable grader](../dabble_tracking/grade_dabble.py), [usage](../dabble_tracking/README.md), [manifests](../dabble_tracking/slips/), [source hashes](source_manifest.json), and [final evidence manifest](../dabble_tracking/evidence/manifest.json).
- Nine settlement regression tests passed: missing players, nonfinals, explicit DNP, pushes/leg-count reduction, partial wins, unresolved payout suppression, refunds, quarter evidence, and payout benchmarks. `grade_dabble.py --check` reproduces both task-created output files without rewriting them.

The database was read only; no app/recorder restart, bets, push or deletions. Existing real-bet files and historical frozen lists were not edited. The two requested Dabble output paths were absent at task start and finalized as new task artifacts. Current-day Nov 3 list files changed concurrently outside this work and were not staged or reverted. Local commits contain only tracker files and their audit evidence. Actual Dabble submission IDs, final in-app payout ladders and backup swaps are the missing inputs needed to reconcile the two reported cash wins.
"""
    OUT.write_text(text)
    print(OUT)


if __name__ == '__main__':
    main()
