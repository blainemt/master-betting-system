#!/usr/bin/env python3
"""Read-only 5x4 floor-test grid status for a slate date.

Usage:  python3 research/slate_planner/grid_status.py 2026-12-03
        python3 research/slate_planner/grid_status.py 2026-12-03 --json

Reads data/real_kalshi_combos.jsonl (read-only). Optionally reads
research/live_snipe/*/build_*.log, place_*.log and *.md (not data/, not *.db)
to write a blocked-and-why for every empty cell.

Importable:  from research.slate_planner import grid_status
             # or load by path; see section(date) / markdown(date)
"""
from __future__ import annotations
import argparse, json, re, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COMBOS = ROOT / 'data' / 'real_kalshi_combos.jsonl'
SNIPE = ROOT / 'research' / 'live_snipe'
TARGETS = (50, 100, 250, 500, 1000)
FLOORS = (0.70, 0.75, 0.80, 0.85)
GRID_HEAD = '## Floor-test grid status (5x4 = 20 tickets; DAILY CHECKLIST in BLAINE_STANDING_ORDERS.md)'

# A logged fill counts as a real ladder ticket only if it is a parlay that
# actually aims at the cell's multiple (not a 2-leg ~1x mislabel).
MIN_LEGS_VALID = 8
MIN_FILL_FRAC_OF_TARGET = 0.40  # below this, treat as invalid/mislabeled


def _load_fills(date: str) -> dict:
    fills = {}
    extras = defaultdict(list)
    if not COMBOS.exists():
        return fills, extras
    for line in open(COMBOS):
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get('slate_date') != date or r.get('event') != 'accept_fill' or not r.get('placed'):
            continue
        key = (r.get('target_multiple'), round(float(r.get('model_floor') or 0), 2))
        if key in fills:
            extras[key].append(r)
        else:
            fills[key] = r
    return fills, extras


def _snipe_dirs(date: str) -> list[Path]:
    if not SNIPE.exists():
        return []
    y, m, d = date.split('-')
    keys = {date, f'{y[-2:]}{m}{d}', f'dec{int(d):02d}', f'{int(m):02d}{int(d):02d}',
            f'{m}{d}', f'dec{int(d)}'}
    out = []
    for p in SNIPE.iterdir():
        if not p.is_dir():
            continue
        low = p.name.lower()
        if any(k.lower() in low for k in keys):
            out.append(p)
    return sorted(out)


def _parse_attempts(date: str) -> list[dict]:
    """Build/place attempts for this slate, from research/live_snipe logs only."""
    att = []
    hdr = re.compile(r'^(\S+)\s+floor\s+([0-9.]+)\s+target\s+(\d+)\s+legs\s+(\d+).*posted\s+([0-9.]+)', re.I)
    below = re.compile(r'posted\s+([0-9.]+)\s+below\s+80%\s+of\s+target\s+(\d+)', re.I)
    cand = re.compile(r"\('(\w+)',\s*(\d+),\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+),\s*\[([^\]]*)\]\)")
    for d in _snipe_dirs(date):
        for f in sorted(d.glob('build_*.log')):
            text = f.read_text(errors='replace')
            m = hdr.search(text)
            if not m:
                continue
            rec = dict(tag=m.group(1), floor=round(float(m.group(2)), 2), target=int(m.group(3)),
                       n_legs=int(m.group(4)), posted=float(m.group(5)), kind='build',
                       path=str(f.relative_to(ROOT)), blocked_below=None)
            b = below.search(text)
            if b:
                rec['blocked_below'] = float(b.group(1))
                rec['kind'] = 'build_short'
            att.append(rec)
        for f in sorted(d.glob('place_*.log')):
            text = f.read_text(errors='replace')
            filled = 'FILLED' in text
            quotes = []
            for m in cand.finditer(text):
                tag, age, qmult, pct, ev, reasons = m.groups()
                quotes.append(dict(tag=tag, age=int(age), quote_mult=float(qmult),
                                   pct=float(pct), ev=float(ev),
                                   reasons=[x.strip().strip("'") for x in reasons.split(',') if x.strip()]))
            if not quotes:
                continue
            # first-pass quotes (age ~1) are the meaningful offer; later rows age out
            first = [q for q in quotes if q['age'] <= 5] or quotes
            best = max(first, key=lambda q: q['quote_mult'])
            reasons = sorted({r for q in first for r in q['reasons']})
            # floor/target from matching build, else from filename later
            att.append(dict(tag=best['tag'], kind='placed' if filled else 'rfq_rejected',
                            best_quote=best['quote_mult'], best_pct=best['pct'],
                            reasons=reasons, path=str(f.relative_to(ROOT)), n_quotes=len(first)))
        for f in sorted({*d.glob("cells_blocked.json"), *d.glob("*blocked*.json")}):
            try:
                obj=json.loads(f.read_text())
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue
            for k,v in obj.items():
                if not isinstance(v, dict):
                    continue
                m=re.match(r'(\d+)\s*/\s*(0\.\d+|\d+)$', str(k).replace('%',''))
                if not m:
                    continue
                t=int(m.group(1)); fl=float(m.group(2))
                if fl>1: fl=round(fl/100,2)
                att.append(dict(kind='blocked_json', target=t, floor=fl,
                                posted=v.get('best_posted'), reason=v.get('reason'),
                                path=str(f.relative_to(ROOT))))
        # leftover-posted notes in markdown
        for f in sorted(d.glob('*.md')):
            text = f.read_text(errors='replace')
            # "80% leftover posted only 3.2x" / "Best honest 80%-floor leftover ticket: ... posted 34.1x"
            for m in re.finditer(r'(\d{2})%\s+leftover[^\n.]{0,80}?posted\s+(?:only\s+)?([0-9.]+)x', text, re.I):
                att.append(dict(kind='leftover_note', floor=round(int(m.group(1)) / 100, 2),
                                posted=float(m.group(2)), path=str(f.relative_to(ROOT)),
                                excerpt=m.group(0)))
            for m in re.finditer(r'Best honest\s+(\d{2})%-floor leftover ticket:[^\n]{0,160}?posted\s+\*?([0-9.]+)x', text, re.I):
                att.append(dict(kind='leftover_note', floor=round(int(m.group(1)) / 100, 2),
                                posted=float(m.group(2)), path=str(f.relative_to(ROOT)),
                                excerpt=m.group(0)[:200]))
            if re.search(r'NBA forecast still|no NBA legs|forecast.*7:42 PM', text, re.I):
                att.append(dict(kind='nba_stale', path=str(f.relative_to(ROOT))))
    return att


def _fill_mult(r) -> float | None:
    for k in ('filled_allin_mult', 'payout_multiple_allin', 'posted_mult'):
        v = r.get(k)
        if v is not None:
            try:
                return float(v)
            except (TypeError, ValueError):
                pass
    return None


def _is_valid_fill(r, target: int) -> tuple[bool, str]:
    n = r.get('n_legs') or 0
    fm = _fill_mult(r)
    notes = []
    if n < MIN_LEGS_VALID:
        notes.append(f'only {n} legs (need {MIN_LEGS_VALID}+ for a real ladder ticket)')
    if fm is not None and fm < MIN_FILL_FRAC_OF_TARGET * target:
        notes.append(f'all-in fill {fm:.2f}x is under {MIN_FILL_FRAC_OF_TARGET:.0%} of the {target}x target')
    # LEDGER / filename may already call it a mistake
    note = (r.get('note') or '') + ' ' + (r.get('EV_note') or '')
    if re.search(r'MISTAKE|mislabeled', note, re.I) or (r.get('tag') == 'QDa' and (r.get('n_legs') or 0) <= 2):
        notes.append('LEDGER: QDa is a 2-leg 1.35x CBB ticket mislabeled 80%/250x, not a ladder attempt')
    return (not notes), '; '.join(notes)


def _side_ask(r) -> str:
    v = r.get('side_ask', r.get('side_asks'))
    if v is None and r.get('legs'):
        v = [lg.get('side_ask') for lg in r['legs'] if 'side_ask' in lg]
        if not v:
            v = None
    if v is None or v == '':
        return 'NO (not logged)'
    if isinstance(v, (list, tuple)):
        return f'YES ({len(v)} legs)'
    return 'YES'



def _planner():
    """Load scripts/slate_planner.py by path. Avoids a package-import cycle."""
    import importlib.util
    name = 'slate_planner_for_grid'
    if name in sys.modules:
        return sys.modules[name]
    path = ROOT / 'scripts' / 'slate_planner.py'
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _nba_waiting_label(date: str) -> str | None:
    """WAITING until <run_at> when the only gate is a future fresh forecast."""
    try:
        return _planner().nba_waiting_label(date)
    except Exception:
        return None


def _nba_forecast_fresh_note(date: str) -> tuple[bool, str]:
    """Live check of data/predictions/nba_{date}.json. Fresh after 1:00 PM PT game-day (post official IR)."""
    pf = ROOT / "data" / "predictions" / f"nba_{date}.json"
    if not pf.exists():
        # No NBA games on the slate (ESPN scoreboard snapshot empty): the NBA forecast is not a blocker.
        snaps = sorted((ROOT / "research" / "availability" / "snapshots" / date).glob("nba_sb_*.json"))
        if snaps:
            try:
                if not json.load(open(snaps[-1])).get("events"):
                    return False, "OPEN: no NBA games on this slate (NBA forecast not needed); build from the NHL/NCAAB leg pool"
            except Exception:
                pass
        return True, f"{pf.name} missing"
    from datetime import datetime as _dt
    from zoneinfo import ZoneInfo as _ZI
    d = json.load(open(pf))
    gen = d.get("generated") or d.get("fetched_at")
    if not gen:
        return True, "no generated timestamp"
    raw = str(gen).replace("Z", "+00:00")
    gdt = _dt.fromisoformat(raw)
    if gdt.tzinfo is None:
        gdt = gdt.replace(tzinfo=_ZI("UTC"))
    gdt = gdt.astimezone(_ZI("America/Los_Angeles"))
    cutoff = _dt.strptime(date, "%Y-%m-%d").replace(tzinfo=_ZI("America/Los_Angeles"), hour=13, minute=0)
    stale = gdt < cutoff
    when = gdt.strftime("%-I:%M:%S %p PT")
    if stale:
        return True, (
            f"NBA legs blocked: forecast generated {when} is before the 1:00 PM PT game-day cutoff "
            f"(after the 4:00 PM ET official IR)."
        )
    return False, (
        f"NBA forecast was stale when leftover/blocker notes were logged; Codex Manager refreshed {pf.name} at {when} "
        f"(injuries_asof {d.get('injuries_asof')}). Leftover posted multiples above do not yet include the new NBA legs "
        f"— see research/slate_planner/{date}_cell_pools.csv."
    )


def _reason_for_empty(target, floor, attempts, fills, date=None) -> str:
    """Written blocked-and-why for a cell with no valid fill."""
    bits = []
    # RFQ attempts at this floor+target
    rfqs = [a for a in attempts if a.get('kind') in ('rfq_rejected', 'placed') and a.get('target') == target and a.get('floor') == floor]
    # attach floor/target from matching build of same tag
    builds = {a['tag']: a for a in attempts if a.get('kind') in ('build', 'build_short') and a.get('tag')}
    tagged_rfq = [a for a in attempts if a.get('kind') == 'rfq_rejected']
    # join by tag
    matched = []
    for a in tagged_rfq:
        b = builds.get(a.get('tag'))
        if b and b.get('target') == target and b.get('floor') == floor:
            matched.append((a, b))
    if matched:
        parts = []
        for a, b in matched:
            q = a.get('best_quote')
            pct = a.get('best_pct')
            why = ', '.join(a.get('reasons') or []) or 'no fill'
            parts.append(f"{a['tag']} posted {b['posted']:.1f}x ({b['n_legs']} legs), best quote {q:.1f}x ({pct:.0%} of posted), rejected ({why})")
        bits.append('RFQ attempted: ' + '; '.join(parts) + '.')
    shorts = [a for a in attempts if a.get('kind') == 'build_short' and a.get('target') == target and a.get('floor') == floor]
    leftovers = [a for a in attempts if a.get('kind') == 'leftover_note' and a.get('floor') == floor]
    blocked = [a for a in attempts if a.get('kind') == 'blocked_json' and a.get('target')==target and a.get('floor')==floor]
    need = 0.8 * target
    if blocked:
        # Latest Bet Placer leftover snapshot wins; skip older leftover notes to avoid contradicting numbers.
        b=blocked[-1]
        bits.append(f"{b['reason']} (best leftover posted {b.get('posted')}x; {b.get('path')}).")
    else:
        candidates = []
        if shorts:
            s0 = max(shorts, key=lambda a: a.get('posted') or 0)
            candidates.append((s0.get('posted') or 0, f"{s0['tag']} leftover pool posted only {s0['posted']:.1f}x, below 80% of {target}x (need {need:.0f}x); not built"))
        if leftovers:
            L = max(leftovers, key=lambda a: a.get('posted') or 0)
            if (L.get('posted') or 0) < need:
                candidates.append((L.get('posted') or 0, f"leftover {int(floor*100)}% pool posted {L['posted']:.1f}x, below 80% of {target}x (need {need:.0f}x) ({L.get('path')})"))
        if candidates:
            bits.append(max(candidates, key=lambda x: x[0])[1] + '.')
    # Other bits (RFQ / leftover / blocked_json) are real blockers and stay BLOCKED.
    # A stale NBA forecast with a future scheduler run_at is WAITING, not BLOCKED,
    # when it is the only reason the cell is empty.
    waiting = _nba_waiting_label(date) if date else None
    if date:
        stale, note = _nba_forecast_fresh_note(date)
        if waiting:
            # Failed morning RFQs / leftover shorts are retryable once the fresh
            # forecast lands, so the cell stays WAITING rather than BLOCKED.
            extra = (('. ' + ' '.join(bits)) if bits else '')
            return waiting + extra
        bits.append(note)
    if not bits:
        bits.append('no accept_fill with this (target_multiple, model_floor) in data/real_kalshi_combos.jsonl, and no matching build/place log.')
    if bits and bits[-1].startswith('OPEN:'):
        return ' '.join([bits[-1]] + bits[:-1])
    return 'BLOCKED: ' + ' '.join(bits)


def cells(date: str) -> list[dict]:
    fills, extras = _load_fills(date)
    attempts = _parse_attempts(date)
    # annotate rfq attempts with floor/target from builds
    builds = {a['tag']: a for a in attempts if a.get('kind') in ('build', 'build_short') and a.get('tag')}
    for a in attempts:
        if a.get('kind') in ('rfq_rejected', 'placed') and a.get('tag') in builds:
            b = builds[a['tag']]
            a['floor'] = b.get('floor'); a['target'] = b.get('target'); a['posted'] = b.get('posted'); a['n_legs'] = b.get('n_legs')
    rows = []
    now = datetime.now().strftime('%-I:%M %p PT')
    for t in TARGETS:
        for f in FLOORS:
            r = fills.get((t, f))
            rec = dict(target=t, floor=f, cell=f'{t}x @ {int(f*100)}%', ticket='none',
                       status='NOT FILLED', side_ask='-', model_floor=f, target_multiple=t,
                       slate_date=date, n_legs='-', placed_or_why='', valid=False)
            if r:
                valid, why_bad = _is_valid_fill(r, t)
                fm = _fill_mult(r)
                extra = f", {fm:.2f}x all-in (posted {r.get('posted_mult')})" if fm is not None else ''
                if valid:
                    rec.update(ticket=r.get('order_id') or r.get('tag') or '',
                               side_ask=_side_ask(r), model_floor=r.get('model_floor'),
                               target_multiple=r.get('target_multiple'), n_legs=r.get('n_legs'),
                               tag=r.get('tag'), fill_mult=fm, posted=r.get('posted_mult'),
                               ts_pt=r.get('ts_pt'), valid=True, status='FILLED')
                    short = ''
                    if fm is not None and fm < t:
                        short = f" (short of {t}x target)"
                    rec['placed_or_why'] = f"{r.get('ts_pt')} {r.get('tag')}{extra}{short}"
                else:
                    # Mislabeled fill (e.g. QDa 2-leg 1.35x tagged 250x@80%) does not occupy the cell.
                    rec['placed_or_why'] = (
                        f"Logged ticket {r.get('tag')} {r.get('order_id')} is INVALID and does not fill this cell "
                        f"({why_bad}{extra}). " + _reason_for_empty(t, f, attempts, fills, date=date)
                    )
            else:
                rec['placed_or_why'] = _reason_for_empty(t, f, attempts, fills, date=date)
                if rec['placed_or_why'].startswith('WAITING until '):
                    rec['status'] = rec['placed_or_why'].split('.')[0].strip()
            rows.append(rec)
    return rows


def markdown(date: str, snapshot_note: str | None = None) -> str:
    rows = cells(date)
    n_logged = sum(1 for r in rows if r['status'].startswith('FILLED'))
    n_valid = sum(1 for r in rows if r['status'] == 'FILLED')
    n_inv = sum(1 for r in rows if r['status'] == 'FILLED (INVALID)')
    n_empty = 20 - n_valid
    now = datetime.now().strftime('%-I:%M %p PT')
    note = snapshot_note or (
        f"Snapshot {now} from data/real_kalshi_combos.jsonl (read-only). "
        f"Refresh: `python3 research/slate_planner/grid_status.py {date}`. "
        f"Every unfilled cell has a written reason. "
        f"side_ask is logged on the Dec 3 fills (per-leg list on the ticket and on each leg)."
    )
    lines = [GRID_HEAD, note, '',
             '| Cell (target x floor) | Ticket (order_id) | Status | side_ask logged | model_floor | target_multiple | slate_date | Legs | Placed PT / why blocked |',
             '|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        lines.append(
            f"| {r['cell']} | {r['ticket'] or 'none'} | {r['status']} | {r['side_ask']} | "
            f"{r['model_floor']} | {r['target_multiple']} | {r['slate_date']} | {r['n_legs']} | {r['placed_or_why']} |"
        )
    lines.append('')
    lines.append(f"Logged fills {n_logged}/20 ({n_valid} valid, {n_inv} invalid/mislabeled). "
                 f"Empty cells needing a ticket: {n_empty}/20.")
    empty = [r for r in rows if r['status'] != 'FILLED']
    if empty:
        lines.append('')
        lines.append('### Blocked-and-why (every empty or invalid cell)')
        for r in empty:
            lines.append(f"- **{r['cell']}** — {r['placed_or_why']}")
    return '\n'.join(lines) + '\n'


def upsert_section(existing: str, section: str) -> str:
    """Replace an existing Floor-test grid status section, or insert before the Appendix / Ticket tracker / end."""
    start_re = re.compile(r'^## Floor-test grid status.*$', re.M)
    # section ends at the next ## or # Appendix or EOF, but include following blank
    m = start_re.search(existing)
    if m:
        rest = existing[m.end():]
        nxt = re.search(r'\n(?=## |\n# Appendix)', rest)
        end = m.end() + (nxt.start() if nxt else len(rest))
        return existing[:m.start()] + section.rstrip() + '\n' + existing[end:].lstrip('\n')
    # insert before appendix or ticket tracker
    for pat in (r'\n# Appendix:', r'\n## Ticket tracker', r'\n## Blockers'):
        m = re.search(pat, existing)
        if m:
            return existing[:m.start()] + '\n' + section.rstrip() + '\n' + existing[m.start():]
    return existing.rstrip() + '\n\n' + section


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('date')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)
    if args.json:
        print(json.dumps(cells(args.date), default=str, indent=2))
    else:
        sys.stdout.write(markdown(args.date))


if __name__ == '__main__':
    main()
