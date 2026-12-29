#!/usr/bin/env python3
"""H12 interim count-only check (prereg_2026-12-02_H12_nfl_altspread_forward.md).

STRICTLY COUNT-ONLY: NO outcomes, NO scores, NO settlement fetches, NO ROI.
Allowed by prereg after Monday, December 21, 2026 PT.
Reads data/master.db in mode=ro (PRAGMA query_only=ON) via indexed queries on events + quotes_snapshot.
"""
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

DB = "data/master.db"
PT = timezone(timedelta(hours=-8))


def pdt(s):
    if not s:
        return None
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only = ON")

    # Strictly do NOT select home_score, away_score, completed, or status
    evs = con.execute(
        """
        SELECT event_id, league, start_utc, home, away
        FROM events
        WHERE lower(league) = 'nfl'
          AND start_utc >= '2026-12-03T00:00:00'
        ORDER BY start_utc
        """
    ).fetchall()

    cutoff_utc = datetime(2026, 12, 23, 18, 0, 0, tzinfo=timezone.utc)  # now (Dec 23 10:00 AM PT)
    past_evs = []
    future_evs = []
    for eid, lg, su, home, away in evs:
        dt = pdt(su)
        if dt < cutoff_utc:
            past_evs.append((eid, su, dt, home, away))
        else:
            future_evs.append((eid, su, dt, home, away))

    per_game = []
    totals = Counter()
    week_stats = defaultdict(lambda: Counter())

    for eid, su, kickoff, home, away in past_evs:
        pre_cut = (kickoff - timedelta(minutes=2)).isoformat()
        # Index-led read on quotes_snapshot(event_id, book, market, receipt_id)
        k_rows = con.execute(
            """
            SELECT selection, line, ask, spread, fetched_at
            FROM quotes
            WHERE event_id = ?
              AND book = 'Kalshi'
              AND market = 'SPREAD'
              AND ask IS NOT NULL
            """,
            (eid,),
        ).fetchall()

        # Keep last pregame quote >= 2 min before kickoff per (selection, line)
        last_k = {}
        for sel, line, ask, spr, fat in k_rows:
            if line is None or ask is None:
                continue
            dt_f = pdt(fat)
            if dt_f is None or dt_f > kickoff - timedelta(minutes=2):
                continue
            key = (sel, float(line))
            prev = last_k.get(key)
            if prev is None or dt_f > prev[0]:
                last_k[key] = (dt_f, float(ask), spr)

        # Non-Kalshi spread quotes for this event
        b_rows = con.execute(
            """
            SELECT book, selection, line, price, fetched_at
            FROM quotes
            WHERE event_id = ?
              AND book != 'Kalshi'
              AND market = 'SPREAD'
              AND line IS NOT NULL
            """,
            (eid,),
        ).fetchall()

        # Organize non-Kalshi quotes by selection -> list of (dt_f, book, float(line), price)
        b_by_sel = defaultdict(list)
        for bk, sel, line, price, fat in b_rows:
            dt_f = pdt(fat)
            if dt_f is None or dt_f > kickoff:
                continue
            b_by_sel[sel].append((dt_f, bk, float(line), price))

        mid_all = 0
        f1_all = 0
        mid_neg = 0
        f1_neg = 0
        main_known_sides = 0
        main_unknown_sides = 0
        main_sides = 0
        alt_sides = 0
        books_seen = set()

        for (sel, line), (dt_k, ask, spr) in last_k.items():
            # Non-Kalshi quotes within +/- 15 min of dt_k
            lo = dt_k - timedelta(minutes=15)
            hi = dt_k + timedelta(minutes=15)
            # For each book, pick closest quote to dt_k within +/-15m
            per_book = {}
            for dt_b, bk, bline, bprice in b_by_sel.get(sel, ()):
                if lo <= dt_b <= hi:
                    diff = abs((dt_b - dt_k).total_seconds())
                    prev = per_book.get(bk)
                    if prev is None or diff < prev[0]:
                        per_book[bk] = (diff, bline, bprice)
            if not per_book:
                main_unknown_sides += 1
                continue
            main_known_sides += 1
            books_seen.update(per_book.keys())
            # Main line = line quoted by most non-Kalshi books; tie -> closest to 50/50 (price closest to -110 / abs(price))
            counts = Counter(v[1] for v in per_book.values())
            max_c = max(counts.values())
            tied = [ln for ln, c in counts.items() if c == max_c]
            if len(tied) == 1:
                main_line = tied[0]
            else:
                def closeness(ln):
                    ps = [abs(v[2]) for v in per_book.values() if v[1] == ln and v[2] is not None]
                    return min(ps) if ps else 9999
                main_line = min(tied, key=closeness)

            if abs(line - main_line) < 1e-6:
                main_sides += 1
                continue
            alt_sides += 1
            if 0.40 <= ask < 0.60:
                mid_all += 1
                if line < 0:
                    mid_neg += 1
            elif 0.60 <= ask < 0.80:
                f1_all += 1
                if line < 0:
                    f1_neg += 1

        pooled = mid_all + f1_all
        # NFL week bucket by PT date
        pt_date = kickoff.astimezone(PT).date().isoformat()
        if pt_date <= "2026-12-08":
            wk = "W14 (Dec 3-8)"
        elif pt_date <= "2026-12-15":
            wk = "W15 (Dec 9-15)"
        else:
            wk = "W16 (Dec 16-22)"

        rec = dict(
            event_id=eid,
            kickoff_pt=kickoff.astimezone(PT).isoformat(timespec="minutes"),
            week=wk,
            matchup=f"{away} @ {home}",
            kalshi_pregame_sides=len(last_k),
            main_known_sides=main_known_sides,
            main_unknown_sides=main_unknown_sides,
            main_sides=main_sides,
            alt_sides=alt_sides,
            mid_sides=mid_all,
            f1_sides=f1_all,
            pooled_sides=pooled,
            mid_neg_line=mid_neg,
            f1_neg_line=f1_neg,
            non_kalshi_books=sorted(books_seen),
        )
        per_game.append(rec)

        totals["games_total"] += 1
        week_stats[wk]["games_total"] += 1
        if len(last_k) > 0:
            totals["games_with_kalshi_spread"] += 1
            week_stats[wk]["games_with_kalshi_spread"] += 1
        if main_known_sides > 0:
            totals["games_with_main_known"] += 1
            week_stats[wk]["games_with_main_known"] += 1
        if pooled > 0:
            totals["games_with_pooled_alt"] += 1
            week_stats[wk]["games_with_pooled_alt"] += 1
        totals["mid_sides"] += mid_all
        totals["f1_sides"] += f1_all
        totals["pooled_sides"] += pooled
        totals["mid_neg_line"] += mid_neg
        totals["f1_neg_line"] += f1_neg
        totals["main_unknown_sides"] += main_unknown_sides
        week_stats[wk]["mid_sides"] += mid_all
        week_stats[wk]["f1_sides"] += f1_all
        week_stats[wk]["pooled_sides"] += pooled

    out = dict(
        generated_pt=datetime.now(PT).isoformat(timespec="seconds"),
        note="STRICTLY COUNT-ONLY interim check per prereg_2026-12-02_H12_nfl_altspread_forward.md. Zero outcomes/scores/ROI.",
        window_past="2026-12-03 to 2026-12-22 PT",
        totals=dict(totals),
        by_week={k: dict(v) for k, v in sorted(week_stats.items())},
        future_events_in_master_db=len(future_evs),
        future_date_range=(
            future_evs[0][2].astimezone(PT).isoformat(timespec="minutes") if future_evs else None,
            future_evs[-1][2].astimezone(PT).isoformat(timespec="minutes") if future_evs else None,
        ),
        per_game=per_game,
    )
    with open("research/market_scout/H12_interim_count_2026-12-23.json", "w") as f:
        json.dump(out, f, indent=2)

    print("TOTALS:", json.dumps(out["totals"], indent=2))
    print("BY WEEK:")
    for wk, st in out["by_week"].items():
        print(f"  {wk}: {st}")
    print(f"FUTURE NFL EVENTS IN master.db: {len(future_evs)} ({out['future_date_range']})")
    con.close()


if __name__ == "__main__":
    main()
