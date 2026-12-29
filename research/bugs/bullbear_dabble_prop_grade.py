#!/usr/bin/env python3
"""BUG-025 sidecar: grade Edge Scout bull/bear Dabble legs by prop outcome.

bullbear_grade.py (frozen E7 test, owned by Edge Scout) matches Dabble legs only
within the logged slip_id. The Dec 8 bull/bear log scored the superseded 1:50 PM
slips (2026-12-08_dabbleA/B_1350), which no graded ledger contains, so 0 of 32
Dabble legs were graded.

This script does not modify bullbear_grade.py or its outputs. It grades each
Dabble leg from the saved ESPN box score of the leg's own game (event_id from the
slip file), using the same stat reader as the Dabble grader
(research/dabble_tracking/grade_dabble.stat_value), and cross-checks against any
graded Dabble ledger row with the same date, player, stat, line and side.
Read-only on all inputs. Writes only under research/bugs/.

Usage: python3 research/bugs/bullbear_dabble_prop_grade.py
"""
import csv, glob, json, os, sys

ROOT = '/workspace/master-betting'
sys.path.insert(0, os.path.join(ROOT, 'research/dabble_tracking'))
import grade_dabble as gd  # noqa: E402

OUT = os.path.join(ROOT, 'research/bugs/bullbear_dabble_prop_grades.csv')


def box_path(league, event_id):
    for c in (f'research/dabble_tracking/boxes/{league}_{event_id}.json',
              f'research/dabble_tracking/evidence/{league}_{event_id}.json'):
        p = os.path.join(ROOT, c)
        if os.path.exists(p):
            return p
    return None


def slip_legs(slip_id):
    p = os.path.join(ROOT, 'research/dabble_tracking/slips', slip_id + '.json')
    if not os.path.exists(p):
        return {}, {}
    j = json.load(open(p))
    return {i: l for i, l in enumerate(j.get('legs', []), 1)}, j


def outcome(value, line, side):
    if value is None:
        return None
    if float(value) == float(line):
        return 'push'
    if side == 'more':
        return 'win' if value > line else 'loss'
    if side == 'less':
        return 'win' if value < line else 'loss'
    return None


def ledger_results():
    idx = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'research/dabble_tracking/builders/*/grade_*/dabble_ledger.csv'))):
        for r in csv.DictReader(open(p)):
            try:
                k = (r['date'], r['player'].strip().lower(), r['market'], float(r['line']), r['side'].lower())
            except Exception:
                continue
            idx.setdefault(k, set()).add((r.get('result') or '').lower())
    return idx


def grade(bullbear_glob=os.path.join(ROOT, 'research/edge_scout/bullbear_*.jsonl')):
    led = ledger_results()
    cache = {}
    out = []
    for p in sorted(glob.glob(bullbear_glob)):
        for line in open(p):
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get('source') != 'dabble':
                continue
            slip = r.get('slip_id')
            n = int(r['leg_id'].rsplit('#', 1)[1])
            if slip not in cache:
                cache[slip] = slip_legs(slip)
            legs, meta = cache[slip]
            leg = legs.get(n)
            rec = dict(date=r.get('date'), slip_id=slip, leg_id=r['leg_id'], player=r.get('player'),
                       stat=None, line=r.get('line'), side=r.get('side'), event_id=None,
                       slip_exclude_from_grading=meta.get('exclude_from_grading'),
                       actual=None, result=None, graded_from=None, ledger_crosscheck=None, note=None)
            if leg is None:
                rec['note'] = 'leg not found in slip file'
                out.append(rec)
                continue
            stat = leg.get('stat') or (leg.get('market') or '').replace('PROP:player_', '')
            rec.update(stat=stat, event_id=leg.get('event_id'), line=leg.get('line'), side=leg.get('side'))
            if leg.get('player') != r.get('player'):
                rec['note'] = 'player mismatch between bull/bear log and slip leg'
                out.append(rec)
                continue
            bp = box_path(leg.get('league'), leg.get('event_id'))
            if bp is None:
                rec['note'] = 'no saved box score'
            else:
                box = json.load(open(bp))
                if not gd.final(box):
                    rec['note'] = 'box score not final'
                elif gd.explicit_dnp(box, leg.get('league'), leg.get('player')):
                    rec['note'] = 'explicit DNP: void, not graded'
                else:
                    v = gd.stat_value(box, leg.get('league'), leg.get('player'), stat, leg.get('period', 'full_game'))
                    rec['actual'] = v
                    rec['result'] = outcome(v, leg.get('line'), leg.get('side'))
                    rec['graded_from'] = os.path.relpath(bp, ROOT) if rec['result'] else None
                    if rec['result'] is None:
                        rec['note'] = 'stat not readable from box score'
            k = (r.get('date'), (r.get('player') or '').strip().lower(), stat, float(leg.get('line')), (leg.get('side') or '').lower())
            lr = led.get(k)
            if lr:
                rec['ledger_crosscheck'] = '|'.join(sorted(lr))
            out.append(rec)
    return out


def main():
    rows = grade()
    with open(OUT, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ['leg_id'])
        w.writeheader()
        w.writerows(rows)
    graded = [r for r in rows if r['result'] in ('win', 'loss')]
    checked = [r for r in graded if r['ledger_crosscheck']]
    agree = [r for r in checked if r['ledger_crosscheck'] == r['result']]
    summary = dict(dabble_logged=len(rows), graded=len(graded),
                   wins=sum(r['result'] == 'win' for r in graded), losses=sum(r['result'] == 'loss' for r in graded),
                   ungraded=len(rows) - len(graded), ledger_crosschecked=len(checked), ledger_agree=len(agree),
                   out=os.path.relpath(OUT, ROOT))
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
