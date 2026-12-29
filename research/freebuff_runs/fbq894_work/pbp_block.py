# ===========================================================================
# 1. PBP parsing: Q1 personal fouls, substitutions, two-foul bench events
# ===========================================================================
def clock_secs(c) -> float:
    try:
        s = str(c or "").strip()
        if not s:
            return np.nan
        if ":" in s:
            m, ss = s.split(":")[:2]
            return float(m) * 60.0 + float(ss)
        return float(s)
    except Exception:
        return np.nan


def is_personal_foul_type(ty) -> bool:
    t = str(ty or "").lower()
    if "foul" not in t:
        return False
    if ("technical" in t) or ("no foul" in t) or ("clear path" in t):
        return False
    return True


class GameFoulAcc:
    """Tracks Q1 personal fouls + Q1 substitutions for one game.

    A starter is 'benched for rest of Q1 after 2nd foul' when:
    - the starter commits a 2nd personal foul in Q1 at event time t2, and
    - is subbed out at a later Q1 event t_out < Q1 end, and
    - does not re-enter Q1 after t_out.
    """

    def __init__(self, gid, season, date_et, home, away, starters):
        self.gid = gid
        self.season = season
        self.date_et = date_et
        self.home = home
        self.away = away
        self.starters = starters
        self.valid = all(len(starters.get(t, set())) == 5 for t in (home, away)) and bool(home) and bool(away) and home != away
        self.events = []  # (elapsed_q1, order, kind, team, pid, out_pid, in_pid)
        self.q3_margin = {home: np.nan, away: np.nan} if (home and away) else {}

    def add_sub(self, el, order, team, out_pid, in_pid):
        if not self.valid or not np.isfinite(el):
            return
        self.events.append((float(el), float(order), "sub", team, None, out_pid, in_pid))

    def add_foul(self, el, order, team, pid):
        if not self.valid or not np.isfinite(el) or not pid:
            return
        self.events.append((float(el), float(order), "foul", team, str(pid), None, None))

    def finish(self):
        if not self.valid:
            return None, None
        ev = sorted(self.events, key=lambda x: (x[0], x[1]))
        teams = (self.home, self.away)
        fouls_by_team = {t: 0 for t in teams}
        for e in ev:
            if e[2] == "foul" and e[3] in fouls_by_team:
                fouls_by_team[e[3]] += 1

        # per-team / per-player Q1 state
        team_state = {}
        player_state = {}
        for t in teams:
            st = set(self.starters.get(t, set()))
            t_ev = [e for e in ev if e[3] == t]
            foul_times = {}
            foul_events = {}
            for e in t_ev:
                if e[2] == "foul":
                    pid = e[4]
                    el = e[0]
                    arr = foul_times.setdefault(pid, [])
                    # dedupe duplicate representations at the same clock
                    if not arr or abs(el - arr[-1]) > 0.25:
                        arr.append(el)
                    foul_events.setdefault(pid, []).append((el, e[1]))
            second = {}
            for pid, arr in foul_times.items():
                if len(arr) >= 2:
                    second[pid] = (arr[1], foul_events[pid][1][1])
            # oncourt minute tracking + after-2nd-foul minutes
            oncourt = set(st)
            cur = 0.0
            q1_min = {}
            after2 = {}
            for (el, order, kind, tm, pid, out_pid, in_pid) in t_ev:
                el_c = min(max(el, 0.0), 720.0)
                dt = el_c - cur
                if dt > 0:
                    for p in oncourt:
                        q1_min[p] = q1_min.get(p, 0.0) + dt
                        se = second.get(p)
                        if se is not None and cur >= se[0] - 1e-9:
                            after2[p] = after2.get(p, 0.0) + dt
                    cur = el_c
                if kind == "sub":
                    if out_pid:
                        oncourt.discard(out_pid)
                    if in_pid:
                        oncourt.add(in_pid)
            dt = 720.0 - cur
            if dt > 0:
                for p in oncourt:
                    q1_min[p] = q1_min.get(p, 0.0) + dt
                    se = second.get(p)
                    if se is not None and cur >= se[0] - 1e-9:
                        after2[p] = after2.get(p, 0.0) + dt
            # bench decision after 2nd foul
            bench2 = {}
            for pid, (el2, ord2) in second.items():
                benched = 0
                out_ev = None
                for e in t_ev:
                    if e[2] == "sub" and e[5] == pid and (e[0] > el2 + 1e-9 or (abs(e[0] - el2) <= 1e-9 and e[1] > ord2)):
                        out_ev = (e[0], e[1])
                        break
                if out_ev is not None and out_ev[0] < 720.0 - 1e-6:
                    re_in = any(e[2] == "sub" and e[6] == pid and (e[0] > out_ev[0] + 1e-9 or (abs(e[0] - out_ev[0]) <= 1e-9 and e[1] > out_ev[1])) for e in t_ev)
                    if not re_in:
                        benched = 1
                bench2[pid] = benched
            f_els = []
            for pid in st:
                if pid in foul_times and len(foul_times[pid]):
                    f_els.append(foul_times[pid][0])
            bench_els = []
            for pid, (el2, _) in second.items():
                if pid in st and bench2.get(pid, 0) == 1:
                    bench_els.append(el2)
            opp = self.away if t == self.home else self.home
            starter_min = sum(q1_min.get(p, 0.0) for p in st) / 60.0
            starter_fouls = sum(len(foul_times.get(p, [])) for p in st)
            opp_fouls = fouls_by_team.get(opp, 0)
            team_state[t] = dict(
                gid=str(self.gid), season=self.season, date_et=self.date_et,
                team=t, opp=opp, is_home=int(t == self.home),
                n_starters=len(st),
                margin_q3=float(self.q3_margin.get(t, np.nan)),
                q1_starter_min_total=float(starter_min),
                q1_starter_fouls=int(starter_fouls),
                q1_starter_foul_rate36=float(starter_fouls / starter_min * 36.0) if starter_min > 0 else np.nan,
                q1_starter_reach2=int(sum(1 for p in st if len(foul_times.get(p, [])) >= 2)),
                q1_starter_bench2=int(sum(1 for p in st if bench2.get(p, 0) == 1)),
                q1_two_foul_bench_rate_raw=(float(sum(1 for p in st if bench2.get(p, 0) == 1) / max(1, sum(1 for p in st if len(foul_times.get(p, [])) >= 2)))
                                           if any(len(foul_times.get(p, [])) >= 2 for p in st) else np.nan),
                q1_first_foul_elapsed_min=float(np.mean(f_els) / 60.0) if f_els else np.nan,
                q1_bench2_elapsed_min=float(np.mean(bench_els) / 60.0) if bench_els else np.nan,
                q1_opp_fouls=int(opp_fouls),
                any_q1_foul=int(len([e for e in t_ev if e[2] == "foul"]) > 0),
            )
            pids = set(st)
            for e in t_ev:
                if e[5]:
                    pids.add(e[5])
                if e[6]:
                    pids.add(e[6])
            for pid in pids:
                fl = len(foul_times.get(pid, []))
                r2 = int(fl >= 2)
                b2 = int(bench2.get(pid, 0) == 1)
                player_state[(t, pid)] = dict(
                    gid=str(self.gid), season=self.season, date_et=self.date_et,
                    team=t, opp=opp, pid=str(pid), starter=int(pid in st),
                    q1_min=float(q1_min.get(pid, 0.0) / 60.0),
                    q1_fouls=int(fl), q1_reach2=r2, q1_bench2=b2,
                    q1_after2_min=float(after2.get(pid, 0.0) / 60.0) if r2 else 0.0,
                    margin_q3=float(self.q3_margin.get(t, np.nan)),
                )
        team_rows = [team_state[t] for t in teams]
        player_rows = list(player_state.values())
        return team_rows, player_rows


def _iid(x):
    try:
        if x is None or pd.isna(x):
            return None
        return int(x)
    except Exception:
        return None


def parse_espn_parquet(season_label: str, season_num: int, pf_starters: dict):
    p = ROOT / "research/matchup_features/cos095b_impact/cache" / f"play_by_play_{season_num}.parquet"
    log(f"parsing {p.name} for {season_label} ...")
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'")
    meta = con.execute(f"""
        SELECT game_id, any_value(home_team_id) home_id, any_value(home_team_abbrev) home_ab,
               any_value(away_team_id) away_id, any_value(away_team_abbrev) away_ab,
               any_value(game_date) gdate
        FROM read_parquet('{p}') WHERE season_type = 2 GROUP BY game_id
    """).fetchdf()
    q3 = con.execute(f"""
        SELECT game_id, away_score, home_score FROM (
          SELECT game_id, away_score, home_score,
                 ROW_NUMBER() OVER (PARTITION BY game_id ORDER BY sequence_number DESC) rn
          FROM read_parquet('{p}') WHERE season_type = 2 AND period_number <= 3
        ) WHERE rn = 1
    """).fetchdf()
    subs = con.execute(f"""
        SELECT game_id, sequence_number, team_id, clock_display_value,
               sub_in_player_id, sub_out_player_id
        FROM read_parquet('{p}')
        WHERE season_type = 2 AND period_number = 1 AND is_substitution
        ORDER BY game_id, sequence_number
    """).fetchdf()
    fouls_q = con.execute(f"""
        SELECT game_id, sequence_number, team_id, clock_display_value,
               athlete_id_1, type_text
        FROM read_parquet('{p}')
        WHERE season_type = 2 AND period_number = 1
          AND lower(type_text) LIKE '%foul%'
          AND lower(type_text) NOT LIKE '%technical%'
          AND lower(type_text) NOT LIKE '%no foul%'
          AND lower(type_text) NOT LIKE '%clear path%'
        ORDER BY game_id, sequence_number
    """).fetchdf()
    con.close()
    meta = meta.merge(q3.rename(columns={"away_score": "q3_away", "home_score": "q3_home"}), on="game_id", how="left")
    sub_by_game = {int(k): g for k, g in subs.groupby("game_id")}
    foul_by_game = {int(k): g for k, g in fouls_q.groupby("game_id")}

    team_rows, player_rows = [], []
    n_games = n_valid = 0
    for r in meta.itertuples(index=False):
        gid = str(int(r.game_id))
        date_et = str(r.gdate)[:10]
        home, away = norm_team(r.home_ab), norm_team(r.away_ab)
        st = pf_starters.get(gid, {})
        acc = GameFoulAcc(gid, season_label, date_et, home, away, st)
        n_games += 1
        if not acc.valid:
            continue
        if np.isfinite(r.q3_home) and np.isfinite(r.q3_away):
            acc.q3_margin[home] = float(r.q3_home - r.q3_away)
            acc.q3_margin[away] = float(r.q3_away - r.q3_home)
        hid, aid = _iid(r.home_id), _iid(r.away_id)
        gs = sub_by_game.get(int(r.game_id))
        if gs is not None:
            for s in gs.itertuples(index=False):
                tid = _iid(s.team_id)
                if tid is None:
                    continue
                team = home if tid == hid else (away if tid == aid else None)
                if team is None:
                    continue
                out_pid = str(int(s.sub_out_player_id)) if pd.notna(s.sub_out_player_id) else None
                in_pid = str(int(s.sub_in_player_id)) if pd.notna(s.sub_in_player_id) else None
                el = 720.0 - clock_secs(s.clock_display_value)
                acc.add_sub(el, int(s.sequence_number), team, out_pid, in_pid)
        gf = foul_by_game.get(int(r.game_id))
        if gf is not None:
            for s in gf.itertuples(index=False):
                tid = _iid(s.team_id)
                if tid is None:
                    continue
                team = home if tid == hid else (away if tid == aid else None)
                if team is None:
                    continue
                pid = _iid(s.athlete_id_1)
                if pid is None:
                    continue
                el = 720.0 - clock_secs(s.clock_display_value)
                if is_personal_foul_type(s.type_text):
                    acc.add_foul(el, int(s.sequence_number), team, str(pid))
        tr, pr = acc.finish()
        if tr is not None:
            n_valid += 1
            team_rows.extend(tr)
            player_rows.extend(pr)
    log(f"  {season_label}: games={n_games}, valid_starters={n_valid}, team_rows={len(team_rows)}")
    return team_rows, player_rows


def parse_slim(pf_starters: dict):
    files = sorted(glob.glob(str(ROOT / "data/nba_factors/summary_slim/*.json")))
    log(f"parsing summary_slim ({len(files)} files) for 2025-26 ...")
    team_rows, player_rows = [], []
    n_games = n_valid = 0
    for path in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        date_et = et_date(d.get("date", ""))
        if not date_et or date_et >= "2026-06-01":
            continue
        gid = str(d.get("id") or "")
        home = away = None
        tmap = {}
        for c in d.get("competitors") or []:
            ab = norm_team(c.get("abbr"))
            cid = str(c.get("id"))
            tmap[cid] = ab
            ha = str(c.get("homeAway", "")).lower()
            if ha == "home":
                home = ab
            elif ha == "away":
                away = ab
        if not home or not away:
            continue
        st = pf_starters.get(gid, {})
        acc = GameFoulAcc(gid, "2025-26", date_et, home, away, st)
        n_games += 1
        plays = d.get("plays") or []
        if not acc.valid or not plays:
            continue
        n_valid += 1
        for j, pl in enumerate(plays):
            try:
                pn = int(pl.get("p"))
            except Exception:
                continue
            if pn != 1:
                continue
            tm = tmap.get(str(pl.get("tm")))
            if tm not in (home, away):
                continue
            t = str(pl.get("t", "")).lower()
            el = 720.0 - clock_secs(pl.get("c"))
            ath = pl.get("ath") or []
            if t == "substitution":
                in_pid = str(ath[0]) if len(ath) > 0 else None
                out_pid = str(ath[1]) if len(ath) > 1 else None
                acc.add_sub(el, j, tm, out_pid, in_pid)
            elif is_personal_foul_type(t):
                if len(ath) > 0 and ath[0]:
                    acc.add_foul(el, j, tm, str(ath[0]))
        tr, pr = acc.finish()
        if tr is not None:
            team_rows.extend(tr)
            player_rows.extend(pr)
    log(f"  summary_slim: games={n_games}, valid={n_valid}, team_rows={len(team_rows)}")
    return team_rows, player_rows


def extract_raw_starters(d):
    starters = {}
    bx = d.get("boxscore") or {}
    for tb in bx.get("players") or []:
        ab = norm_team((tb.get("team") or {}).get("abbreviation") or "")
        if not ab:
            continue
        st = (tb.get("statistics") or [{}])[0]
        ss = set()
        for a in st.get("athletes") or []:
            if a.get("starter") and not a.get("didNotPlay"):
                pid = str(((a.get("athlete") or {}).get("id")) or "")
                if pid:
                    ss.add(pid)
        if len(ss) == 5:
            starters[ab] = ss
    return starters


def parse_raw():
    paths = []
    for pat in ["data/raw/nba_v2/summary/*.json", "research/nba_specialist/blowout_mixture/cache/summary/*.json"]:
        paths.extend(sorted(glob.glob(str(ROOT / pat))))
    by_gid = {}
    for p in paths:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        hdr = d.get("header") or {}
        gid = str(hdr.get("id") or "")
        comps = hdr.get("competitions") or [{}]
        dt_raw = str(comps[0].get("date", "") if comps else "")
        date_et = et_date(dt_raw)
        if not gid or date_et < "2026-10-01" or date_et > "2026-12-27":
            continue
        if gid not in by_gid:
            by_gid[gid] = (date_et, comps[0], d)
    log(f"parsing raw summaries ({len(by_gid)} games) for 2026-27 ...")
    team_rows, player_rows = [], []
    n_valid = 0
    for gid, (date_et, comp, d) in by_gid.items():
        home = away = None
        tmap = {}
        for c in comp.get("competitors") or []:
            cid = str(c.get("id"))
            ab = norm_team((c.get("team") or {}).get("abbreviation") or c.get("abbreviation") or "")
            if not ab:
                continue
            tmap[cid] = ab
            ha = str(c.get("homeAway", "")).lower()
            if ha == "home":
                home = ab
            elif ha == "away":
                away = ab
        if not home or not away:
            continue
        st = extract_raw_starters(d)
        if not st:
            continue
        acc = GameFoulAcc(gid, "2026-27", date_et, home, away, st)
        plays = d.get("plays") or []
        if not acc.valid or not plays:
            continue
        n_valid += 1
        for j, pl in enumerate(plays):
            per = (pl.get("period") or {}).get("number")
            try:
                pn = int(per)
            except Exception:
                continue
            if pn != 1:
                continue
            tid = str(((pl.get("team") or {}).get("id")) or "")
            tm = tmap.get(tid)
            if tm not in (home, away):
                continue
            ty = str(((pl.get("type") or {}).get("text")) or "")
            clk = (pl.get("clock") or {}).get("displayValue")
            el = 720.0 - clock_secs(clk)
            parts = pl.get("participants") or []
            if ty.lower() == "substitution":
                in_pid = str(((parts[0].get("athlete") or {}).get("id")) or "") if len(parts) > 0 else None
                out_pid = str(((parts[1].get("athlete") or {}).get("id")) or "") if len(parts) > 1 else None
                acc.add_sub(el, j, tm, out_pid or None, in_pid or None)
            elif is_personal_foul_type(ty):
                if len(parts) > 0:
                    pid = str(((parts[0].get("athlete") or {}).get("id")) or "")
                    if pid:
                        acc.add_foul(el, j, tm, pid)
        tr, pr = acc.finish()
        if tr is not None:
            team_rows.extend(tr)
            player_rows.extend(pr)
    log(f"  raw 2026-27: unique={len(by_gid)}, valid={n_valid}, team_rows={len(team_rows)}")
    return team_rows, player_rows


def load_pbp(pf: pd.DataFrame):
    if PBP_TEAM_CACHE.exists() and PBP_PLAYER_CACHE.exists() and os.environ.get("FBQ894_USE_CACHE", "1") == "1":
        team = pd.read_parquet(PBP_TEAM_CACHE)
        player = pd.read_parquet(PBP_PLAYER_CACHE)
        log(f"loaded PBP cache: team={team.shape}, player={player.shape}")
        return team, player
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team_n"] = pf["team"].map(norm_team)
    pfs = pf[pf["starter"] == 1][["gid", "team_n", "pid"]].drop_duplicates()
    starters = {}
    for gid, g in pfs.groupby("gid"):
        dd = {}
        for tm, gg in g.groupby("team_n"):
            s = set(gg["pid"].astype(str))
            if len(s) == 5:
                dd[tm] = s
        if dd:
            starters[gid] = dd
    all_t, all_p = [], []
    tr, pr = parse_espn_parquet("2023-24", 2024, starters)
    all_t += tr; all_p += pr
    tr, pr = parse_espn_parquet("2024-25", 2025, starters)
    all_t += tr; all_p += pr
    tr, pr = parse_slim(starters)
    all_t += tr; all_p += pr
    tr, pr = parse_raw()
    all_t += tr; all_p += pr
    team = pd.DataFrame(all_t)
    player = pd.DataFrame(all_p)
    WORK.mkdir(parents=True, exist_ok=True)
    team.to_parquet(PBP_TEAM_CACHE, index=False)
    player.to_parquet(PBP_PLAYER_CACHE, index=False)
    log(f"wrote PBP caches: team={team.shape}, player={player.shape}")
    return team, player


# ===========================================================================
# 2. Foul feature maps (EB shrinkage, strictly training seasons)
# ===========================================================================
TEAM_F_KEYS = [
    "f_bench_rate_eb", "f_reach2_pg_eb", "f_bench2_pg_eb",
    "f_starter_foul_rate_eb", "f_first_foul_early_eb",
    "f_bench_elapsed_eb", "f_draw_fouls_eb",
]


def build_foul_team_map(team_df: pd.DataFrame, seasons: list[str]):
    tr = team_df[team_df["season"].isin(seasons)].copy()
    sum_reach = float(tr["q1_starter_reach2"].sum())
    sum_bench = float(tr["q1_starter_bench2"].sum())
    lg_bench_rate = float(sum_bench / sum_reach) if sum_reach > 0 else 0.5
    lg_reach_pg = float(tr["q1_starter_reach2"].mean()) if len(tr) else 0.3
    lg_bench2_pg = float(tr["q1_starter_bench2"].mean()) if len(tr) else 0.1
    m_sf = pd.to_numeric(tr["q1_starter_foul_rate36"], errors="coerce")
    lg_sf = float(m_sf.mean()) if m_sf.notna().any() else 8.0
    m_ff = pd.to_numeric(tr["q1_first_foul_elapsed_min"], errors="coerce")
    lg_ff = float(m_ff.mean()) if m_ff.notna().any() else 6.0
    m_be = pd.to_numeric(tr["q1_bench2_elapsed_min"], errors="coerce")
    lg_be = float(m_be.mean()) if m_be.notna().any() else 7.0
    lg_df = float(tr["q1_opp_fouls"].mean()) if len(tr) else 10.0
    league = {
        "f_bench_rate_eb": lg_bench_rate, "f_reach2_pg_eb": lg_reach_pg,
        "f_bench2_pg_eb": lg_bench2_pg, "f_starter_foul_rate_eb": lg_sf,
        "f_first_foul_early_eb": lg_ff, "f_bench_elapsed_eb": lg_be,
        "f_draw_fouls_eb": lg_df,
        "league_bench_rate": lg_bench_rate,
    }
    K_BR, K_R, K_SF, K_FF, K_BE, K_DF = 10.0, 8.0, 8.0, 8.0, 8.0, 8.0
    team_map = {}
    raw_rows = []
    for tm, g in tr.groupby("team"):
        n = len(g)
        sr = float(g["q1_starter_reach2"].sum())
        sb = float(g["q1_starter_bench2"].sum())
        f_bench = float((sb + K_BR * lg_bench_rate) / (sr + K_BR))
        f_reach = float((sr + K_R * lg_reach_pg) / (n + K_R))
        f_bench2 = float((sb + K_R * lg_bench2_pg) / (n + K_R))
        x = pd.to_numeric(g["q1_starter_foul_rate36"], errors="coerce")
        f_sf = float((x.sum() + K_SF * lg_sf) / (x.notna().sum() + K_SF)) if x.notna().any() else lg_sf
        x = pd.to_numeric(g["q1_first_foul_elapsed_min"], errors="coerce")
        f_ff = float((x.sum() + K_FF * lg_ff) / (x.notna().sum() + K_FF)) if x.notna().any() else lg_ff
        x = pd.to_numeric(g["q1_bench2_elapsed_min"], errors="coerce")
        f_be = float((x.sum() + K_BE * lg_be) / (x.notna().sum() + K_BE)) if x.notna().any() else lg_be
        x = pd.to_numeric(g["q1_opp_fouls"], errors="coerce")
        f_df = float((x.sum() + K_DF * lg_df) / (x.notna().sum() + K_DF)) if x.notna().any() else lg_df
        team_map[tm] = dict(
            f_bench_rate_eb=f_bench, f_reach2_pg_eb=f_reach, f_bench2_pg_eb=f_bench2,
            f_starter_foul_rate_eb=f_sf, f_first_foul_early_eb=f_ff,
            f_bench_elapsed_eb=f_be, f_draw_fouls_eb=f_df,
            n_games=int(n), n_reach2=int(sr), n_bench2=int(sb),
        )
        raw_rows.append(dict(
            team=tm, n_games=n,
            raw_two_foul_bench_rate=(sb / sr) if sr > 0 else np.nan,
            raw_reach2_pg=float(g["q1_starter_reach2"].mean()),
            raw_bench2_pg=float(g["q1_starter_bench2"].mean()),
            raw_starter_foul_rate=float(pd.to_numeric(g["q1_starter_foul_rate36"], errors="coerce").mean()),
            raw_first_foul_elapsed=float(pd.to_numeric(g["q1_first_foul_elapsed_min"], errors="coerce").mean()),
            raw_draw_fouls_pg=float(g["q1_opp_fouls"].mean()),
            **{k: team_map[tm][k] for k in TEAM_F_KEYS},
        ))
    return {"team": team_map, "league": league, "raw": pd.DataFrame(raw_rows)}


def build_foul_player_map(player_df: pd.DataFrame, seasons: list[str], kappa: float = 10.0):
    tr = player_df[player_df["season"].isin(seasons)].copy()
    lg_fouls = float(tr["q1_fouls"].mean()) if len(tr) else 0.4
    lg_reach = float(tr["q1_reach2"].mean()) if len(tr) else 0.03
    lg_bench = float(tr["q1_bench2"].mean()) if len(tr) else 0.01
    lg_min = float(tr["q1_min"].mean()) if len(tr) else 5.5
    after = tr[tr["q1_reach2"] == 1]
    lg_after2 = float(after["q1_after2_min"].mean()) if len(after) else 2.0
    league = dict(
        p_q1_fouls_pg_eb=lg_fouls, p_q1_reach2_rate_eb=lg_reach,
        p_q1_bench2_rate_eb=lg_bench, p_q1_min_eb=lg_min,
        p_q1_after2_min_eb=lg_after2,
    )
    out = {}
    for pid, g in tr.groupby("pid"):
        n = len(g)
        n_r2 = int(g["q1_reach2"].sum())
        out[str(pid)] = dict(
            p_q1_fouls_pg_eb=float((g["q1_fouls"].sum() + kappa * lg_fouls) / (n + kappa)),
            p_q1_reach2_rate_eb=float((n_r2 + kappa * lg_reach) / (n + kappa)),
            p_q1_bench2_rate_eb=float((g["q1_bench2"].sum() + kappa * lg_bench) / (n + kappa)),
            p_q1_min_eb=float((g["q1_min"].sum() + kappa * lg_min) / (n + kappa)),
            p_q1_after2_min_eb=float((g.loc[g["q1_reach2"] == 1, "q1_after2_min"].sum() + kappa * lg_after2) / (n_r2 + kappa)),
            n_games=int(n), n_reach2=n_r2,
        )
    return {"player": out, "league": league}


def attach_features(df: pd.DataFrame, team_map: dict, player_map: dict) -> pd.DataFrame:
    out = df.copy()
    cmap = team_map["team"]
    lg = team_map["league"]
    tm = out["team_n"].astype(str)
    for k in TEAM_F_KEYS:
        out[k] = tm.map(lambda t, k=k: cmap.get(t, {}).get(k, lg[k])).astype(float)
    out["f_bench_rate_dev"] = out["f_bench_rate_eb"] - lg["league_bench_rate"]
    out["f_reach2_dev"] = out["f_reach2_pg_eb"] - lg["f_reach2_pg_eb"]
    out["f_bench2_dev"] = out["f_bench2_pg_eb"] - lg["f_bench2_pg_eb"]
    out["f_starter_foul_rate_dev"] = out["f_starter_foul_rate_eb"] - lg["f_starter_foul_rate_eb"]
    # early = earlier first foul (positive = earlier than league average)
    out["f_first_foul_early_dev"] = lg["f_first_foul_early_eb"] - out["f_first_foul_early_eb"]
    out["f_bench_elapsed_dev"] = out["f_bench_elapsed_eb"] - lg["f_bench_elapsed_eb"]
    out["f_draw_fouls_dev"] = out["f_draw_fouls_eb"] - lg["f_draw_fouls_eb"]

    pmap = player_map["player"]
    plg = player_map["league"]
    pids = out["pid"].astype(str)
    for k in ["p_q1_fouls_pg_eb", "p_q1_reach2_rate_eb", "p_q1_bench2_rate_eb", "p_q1_min_eb", "p_q1_after2_min_eb"]:
        out[k] = pids.map(lambda p, k=k: pmap.get(p, {}).get(k, plg[k])).astype(float)
    out["p_q1_fouls_dev"] = out["p_q1_fouls_pg_eb"] - plg["p_q1_fouls_pg_eb"]
    out["p_q1_reach2_dev"] = out["p_q1_reach2_rate_eb"] - plg["p_q1_reach2_rate_eb"]
    out["p_q1_bench2_dev"] = out["p_q1_bench2_rate_eb"] - plg["p_q1_bench2_rate_eb"]
    out["p_q1_min_dev"] = out["p_q1_min_eb"] - plg["p_q1_min_eb"]

    abs_sp = pd.to_numeric(out["abs_spread"], errors="coerce").fillna(8.0)
    out["blow_cont"] = np.clip(abs_sp, 0.0, 20.0) / 10.0
    out["close_cont"] = np.clip(1.0 - abs_sp / 10.0, 0.0, 1.0)

    # core interactions (team two-foul bench tendency x player Q1 foul rate)
    out["f_bench_x_pfoul"] = out["f_bench_rate_dev"] * out["p_q1_fouls_dev"]
    out["f_bench_x_preach"] = out["f_bench_rate_dev"] * out["p_q1_reach2_dev"]
    out["f_bench_x_pfoul_x_blow"] = out["f_bench_x_pfoul"] * out["blow_cont"]
    out["f_reach_x_pfoul"] = out["f_reach2_dev"] * out["p_q1_fouls_dev"]
    out["f_firstfoul_x_pfoul"] = out["f_first_foul_early_dev"] * out["p_q1_fouls_dev"]
    out["f_bench_x_pfoul_x_close"] = out["f_bench_x_pfoul"] * out["close_cont"]
    out["f_bench_x_pbench2"] = out["f_bench_rate_dev"] * out["p_q1_bench2_dev"]
    out["f_draw_x_pfoul"] = out["f_draw_fouls_dev"] * out["p_q1_fouls_dev"]
    out["b2b_x_blow"] = pd.to_numeric(out["b2b"], errors="coerce").fillna(0.0) * out["blow_cont"]
    out["blowout_sens_x_blow"] = pd.to_numeric(out["blowout_sens"], errors="coerce").fillna(0.0) * out["blow_cont"]
    return out


