#!/usr/bin/env python3
"""
GB-219 Stage 1B: Deep Miss Forensics — Player Ticker Matching, Strict Pre-Tip Line Movement,
Side-First Alignment, B2B x Side, High-Confidence (93%+) Miss Case Studies, and Calibration Audit.
Strict Pre-Holdout (< 2026-12-28) ONLY. All DBs read-only.
"""
import collections
import datetime
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path("/workspace/master-betting")

def extract_player_token(tk: str):
    """Extract (team_prefix, first_initial, lastname) from Kalshi prop ticker e.g. KXNBA3PT-26NOV20SACLAL-SACZLAVINE8-1"""
    parts = (tk or "").split("-")
    if len(parts) < 4:
        return None
    p = parts[2].upper()
    # Strip trailing jersey digits
    p_nodig = re.sub(r"\d+$", "", p)
    # Usually 3-letter team + first initial + lastname (or 2-letter team like NE/SF/NO/NY/TB/KC/GB/LA/NJ)
    if len(p_nodig) < 6:
        return None
    return p_nodig

def norm_lastname(name: str):
    if not name:
        return ""
    s = re.sub(r"[^a-zA-Z ]", "", name).strip().upper()
    parts = s.split()
    if not parts:
        return ""
    # drop Jr, Sr, II, III, IV
    while len(parts) > 1 and parts[-1] in ("JR", "SR", "II", "III", "IV", "V"):
        parts.pop()
    return parts[-1]

def main():
    pre = []
    with open(ROOT / "research/leg_veto/pre_holdout_ge85.jsonl") as f:
        for line in f:
            pre.append(json.loads(line))

    print(f"Loaded pre-holdout ge85: n={len(pre)}, misses={sum(r['miss'] for r in pre)}")

    # 1. What is NFL:other?
    nfl_other = [r for r in pre if r["sport"] == "NFL" and r["market_cat"] == "other"]
    print("\n=== NFL:other series breakdown ===")
    c_ser = collections.Counter(r["series"] for r in nfl_other)
    for ser, cnt in c_ser.most_common():
        sub = [r for r in nfl_other if r["series"] == ser]
        m = sum(r["miss"] for r in sub)
        print(f"  {ser:<24} n={cnt:>3} miss={m:>2} hit={(cnt-m)/cnt:.2%}")

    # 2. Match player props to rw_proj_minutes & injury_snapshot using ticker player token (team+initial+lastname)
    lu_conn = sqlite3.connect(f"file:{ROOT / 'data/lineups.db'}?mode=ro", uri=True)
    # Build index: (day, lastname) -> list of (first_init, team, minutes)
    min_idx = collections.defaultdict(list)
    for day, team, name, mins in lu_conn.execute("""
        SELECT snapshot_day, UPPER(COALESCE(team,'')), name, AVG(minutes)
        FROM rw_proj_minutes
        WHERE snapshot_day < '2026-12-28' AND minutes IS NOT NULL AND name IS NOT NULL
        GROUP BY snapshot_day, UPPER(COALESCE(team,'')), name
    """).fetchall():
        ln = norm_lastname(name)
        fi = name.strip()[0].upper() if name.strip() else ""
        if ln:
            min_idx[(day, ln)].append((fi, team, mins, name))
    lu_conn.close()

    sn_conn = sqlite3.connect(f"file:{ROOT / 'data/snapshots.db'}?mode=ro", uri=True)
    inj_idx = collections.defaultdict(list)
    for day, team, player, status in sn_conn.execute("""
        SELECT substr(fetched_at,1,10), UPPER(COALESCE(team,'')), player, LOWER(status)
        FROM injury_snapshot
        WHERE fetched_at < '2026-12-28' AND player IS NOT NULL AND status IS NOT NULL
    """).fetchall():
        ln = norm_lastname(player)
        fi = player.strip()[0].upper() if player.strip() else ""
        if ln:
            inj_idx[(day, ln)].append((fi, team, status, player))
    sn_conn.close()

    # Also check master.db news_log
    m_conn = sqlite3.connect(f"file:{ROOT / 'data/master.db'}?mode=ro", uri=True)
    news_idx = collections.defaultdict(list)
    for day, team, player, status in m_conn.execute("""
        SELECT substr(first_seen,1,10), UPPER(COALESCE(team,'')), player, LOWER(COALESCE(status,''))
        FROM news_log
        WHERE first_seen < '2026-12-28' AND player IS NOT NULL
    """).fetchall():
        ln = norm_lastname(player)
        fi = player.strip()[0].upper() if player.strip() else ""
        if ln:
            news_idx[(day, ln)].append((fi, team, status, player))
    m_conn.close()

    def match_player_table(r, idx):
        tok = extract_player_token(r["ticker"])
        if not tok:
            return []
        gd = r["game_date"]
        # Try stripping 2 or 3 char team prefix + 1 char first initial
        matches = []
        for tlen in (3, 2):
            if len(tok) <= tlen + 2:
                continue
            fi = tok[tlen]
            ln = tok[tlen+1:]
            cands = idx.get((gd, ln))
            if cands:
                for c in cands:
                    if c[0] == fi:
                        matches.append(c)
                if matches:
                    return matches
        return matches

    matched_min = 0
    matched_inj = 0
    matched_news = 0
    for r in pre:
        if r["market_cat"] == "player_prop":
            mm = match_player_table(r, min_idx)
            if mm:
                matched_min += 1
                r["proj_minutes"] = sum(x[2] for x in mm) / len(mm)
            im = match_player_table(r, inj_idx)
            if im:
                matched_inj += 1
                r["inj_statuses"] = sorted(set(x[2] for x in im))
                r["had_inj_flag"] = True
            nm = match_player_table(r, news_idx)
            if nm:
                matched_news += 1
                r["had_news_flag"] = True
            else:
                r["had_news_flag"] = False
        else:
            r["had_news_flag"] = False

    print(f"\nPlayer ticker matches on pre-holdout props: proj_min={matched_min}, inj_snapshot={matched_inj}, news_log={matched_news}")

    # Analyze projected minutes vs miss rate on YES vs NO props
    pm_rows = [r for r in pre if r.get("proj_minutes") is not None]
    if pm_rows:
        print(f"\n=== PROJECTED MINUTES x SIDE (n={len(pm_rows)}) ===")
        for side in ("yes", "no"):
            for lo, hi, lbl in [(0, 22, "<22m"), (22, 28, "22-28m"), (28, 34, "28-34m"), (34, 60, "34m+")]:
                sub = [r for r in pm_rows if r["side"] == side and lo <= r["proj_minutes"] < hi]
                if len(sub) >= 5:
                    m = sum(r["miss"] for r in sub)
                    print(f"  {side}:{lbl:<8} n={len(sub):>4} miss={m:>3} hit={(len(sub)-m)/len(sub):.2%} miss%={m/len(sub):.2%}")

    # Analyze injury flag vs miss rate on props
    props = [r for r in pre if r["market_cat"] == "player_prop"]
    print(f"\n=== INJURY SNAPSHOT FLAG ON PROPS (n={len(props)}) ===")
    for side in ("yes", "no"):
        for flag in (True, False):
            sub = [r for r in props if r["side"] == side and r["had_inj_flag"] == flag]
            if sub:
                m = sum(r["miss"] for r in sub)
                print(f"  {side}:inj={str(flag):<5} n={len(sub):>4} miss={m:>3} hit={(len(sub)-m)/len(sub):.2%} miss%={m/len(sub):.2%}")

    # 3. B2B x Side and 3-in-4 x Side
    ev_sub = [r for r in pre if r.get("ev_matched")]
    print(f"\n=== B2B x SIDE (n={len(ev_sub)}) ===")
    for side in ("yes", "no"):
        for b2b in (True, False):
            sub = [r for r in ev_sub if r["side"] == side and r["any_b2b"] == b2b]
            if sub:
                m = sum(r["miss"] for r in sub)
                print(f"  {side}:b2b={str(b2b):<5} n={len(sub):>4} miss={m:>3} hit={(len(sub)-m)/len(sub):.2%} miss%={m/len(sub):.2%}")

    # 4. Side-first / distance from main line for totals & spreads
    tot_sub = [r for r in ev_sub if r["market_cat"] == "total" and r.get("main_total") is not None and r.get("line") is not None]
    print(f"\n=== TOTALS: DISTANCE FROM MAIN TOTAL (n={len(tot_sub)}) ===")
    if tot_sub:
        for lbl, fn in [
            ("YES, line >= main-5 (tight)", lambda r: r["side"]=="yes" and (r["main_total"] - r["line"]) < 5),
            ("YES, 5 <= main-line < 12", lambda r: r["side"]=="yes" and 5 <= (r["main_total"] - r["line"]) < 12),
            ("YES, main-line >= 12 (deep)", lambda r: r["side"]=="yes" and (r["main_total"] - r["line"]) >= 12),
            ("NO (under)", lambda r: r["side"]=="no"),
        ]:
            sub = [r for r in tot_sub if fn(r)]
            if sub:
                m = sum(r["miss"] for r in sub)
                print(f"  {lbl:<32} n={len(sub):>3} miss={m:>2} hit={(len(sub)-m)/len(sub):.2%}")

    # 5. Calibration gap at 95%+ by sport/market/side
    hi95 = [r for r in pre if r["model_p"] >= 0.95]
    print(f"\n=== 95%+ OVERCONFIDENCE BREAKDOWN (n={len(hi95)}, misses={sum(r['miss'] for r in hi95)}, hit={sum(r['hit'] for r in hi95)/len(hi95):.2%}, pred={sum(r['model_p'] for r in hi95)/len(hi95):.2%}) ===")
    by_sm = collections.defaultdict(list)
    for r in hi95:
        by_sm[(r["sport"], r["market_cat"], r["side"])].append(r)
    for k, sub in sorted(by_sm.items(), key=lambda x: -len(x[1]))[:12]:
        m = sum(r["miss"] for r in sub)
        pr = sum(r["model_p"] for r in sub) / len(sub)
        print(f"  {str(k):<36} n={len(sub):>3} miss={m:>2} hit={(len(sub)-m)/len(sub):.2%} pred={pr:.2%} gap={(len(sub)-m)/len(sub)-pr:+.2%}")

    # 6. Case studies of 95%+ misses (what would a sharp human have known?)
    print("\n=== ALL 21 MISSES WITH model_p >= 0.95 (PRE-HOLDOUT) ===")
    misses95 = [r for r in pre if r["model_p"] >= 0.95 and r["miss"] == 1]
    for r in sorted(misses95, key=lambda x: -x["model_p"]):
        print(f"  {r['game_date']} {r['sport']:<5} {r['series']:<18} {r['side']:<3} mp={r['model_p']:.3f} ask={r['side_ask']} edge={r['edge'] if r['edge'] is not None else 'NA'} line={r['line']} exp={r['exp_val']} prot={r['protected']} inj={r['inj_statuses']} ot={r['ot']} blow={r['blowout']} tk={r['ticker']}")

    # 7. Check strict PRE-TIP quote movement using game_date 15:00 UTC (morning) vs 23:00 UTC (pre-tip) for evening games
    nw_conn = sqlite3.connect(f"file:{ROOT / 'data/edge_watch/news_watch.db'}?mode=ro", uri=True)
    pretip_moves = []
    # Only check NBA/NHL/NCAAB games where tip is >= 22:00 UTC (5pm ET / 2pm PT) and compare quotes strictly before 22:00 UTC on game_date
    tks = list({r["ticker"] for r in pre if r["sport"] in ("NBA", "NHL", "NCAAB")})
    q_map = {}
    for i in range(0, len(tks), 400):
        ch = tks[i:i+400]
        q = ",".join("?" * len(ch))
        # Fetch quotes on game_date strictly before 21:30 UTC (1:30 PM PT / 4:30 PM ET — before almost all NBA/NHL/NCAAB evening tips)
        rows = nw_conn.execute(f"""
            SELECT ticker, fetched_at, yes_ask, no_ask
            FROM quote
            WHERE ticker IN ({q})
            ORDER BY ticker, fetched_at
        """, ch).fetchall()
        cur_tk = None
        cur_list = []
        for tk, fa, ya, na in rows:
            if tk != cur_tk:
                if cur_tk: q_map[cur_tk] = cur_list
                cur_tk = tk
                cur_list = [(fa, ya, na)]
            else:
                cur_list.append((fa, ya, na))
        if cur_tk: q_map[cur_tk] = cur_list
    nw_conn.close()

    for r in pre:
        if r["sport"] not in ("NBA", "NHL", "NCAAB"): continue
        ql = q_map.get(r["ticker"])
        if not ql: continue
        cutoff = f"{r['game_date']}T21:30:00"
        pre_q = [x for x in ql if x[0] < cutoff]
        if len(pre_q) >= 2:
            idx = 1 if r["side"] == "yes" else 2
            v1, v2 = pre_q[0][idx], pre_q[-1][idx]
            if v1 is not None and v2 is not None:
                mv = (v2 - v1) / 100.0 if max(v1, v2) > 1.5 else (v2 - v1)
                pretip_moves.append((r, mv))

    print(f"\n=== STRICT PRE-TIP (<21:30 UTC) ASK MOVEMENT (n={len(pretip_moves)}) ===")
    for lbl, lo, hi in [("dropped >= 3c (steam against)", -9, -0.03), ("dropped 1-3c", -0.03, -0.01), ("flat (-1c to +1c)", -0.01, 0.01), ("rose >= 1c (steam with)", 0.01, 9)]:
        sub = [r for r, mv in pretip_moves if lo <= mv < hi]
        if sub:
            m = sum(r["miss"] for r in sub)
            print(f"  {lbl:<32} n={len(sub):>4} miss={m:>3} hit={(len(sub)-m)/len(sub):.2%} miss%={m/len(sub):.2%}")

    # Save re-enriched dataset with player proj_minutes & inj_flags
    with open(ROOT / "research/leg_veto/pre_holdout_ge85.jsonl", "w") as f:
        for r in pre:
            f.write(json.dumps(r) + "\n")

if __name__ == "__main__":
    main()
