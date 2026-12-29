
def extract_pbp(pf,gd,force=False):
    pp_path=os.path.join(CACHE,"pbp_players.parquet")
    tp_path=os.path.join(CACHE,"pbp_teams.parquet")
    if not force and os.path.exists(pp_path) and os.path.exists(tp_path):
        return pd.read_parquet(pp_path),pd.read_parquet(tp_path)

    gmeta={r["gid"]:r for r in gd.to_dict("records") if not r["is_pretip"]}
    box={}
    for r in pf.loc[pf.is_pretip==0,["gid","pid","team","starter","min"]].itertuples(index=False):
        box.setdefault(r.gid,{})[r.pid]=(r.team,bool(r.starter),float(r.min))

    prows=[]; trows=[]; done=set()
    audit=defaultdict(Counter)

    def process(gid,teams,tidmap,players,plays,source):
        if gid in done or gid not in gmeta or not plays: return
        g=gmeta[gid]
        if teams!=[g["home"],g["away"]]:
            # Keep the same orientation as game metadata.
            if teams==[g["away"],g["home"]]:
                teams=teams[::-1]
                tidmap={k:1-v for k,v in tidmap.items()}
                plays=[(p[0],p[1],p[2],p[3],p[5],p[4],*p[6:]) for p in plays]
            else:
                audit[str(g["season"])]["team_mismatch"]+=1
                return
        b=box.get(gid,{})
        for p,(tm,st,mn) in b.items():
            if p not in players: players[p]=(tm,st)
        team,pp,valid,gs,allsec,score=reconstruct(players,teams,tidmap,plays)
        within=sum(abs(allsec.get(p,0)/60-v[2])<=1.5 for p,v in b.items())
        frac=within/max(len(b),1)
        if frac<0.90: valid=False
        done.add(gid)
        a=audit[str(g["season"])]
        a["games"]+=1; a[source]+=1; a["valid_lineups"]+=int(valid)
        a["player_games"]+=len(b); a["minutes_within_1_5"]+=int(within)
        a["garbage_seconds"]+=int(gs)
        a["final_score_match"]+=int(score==[g["hs"],g["aws"]])
        for k in (0,1):
            row={"gid":gid,"team":teams[k],"pbp_valid":int(valid),"garbage_sec":float(gs)}
            row.update({c:float(team[k,j]) for j,c in enumerate(TS)})
            trows.append(row)
        if valid:
            for p in b:
                v=pp.get(p)
                if v is not None:
                    row={"gid":gid,"pid":p}
                    row.update({c:float(v[j]) for j,c in enumerate(PS)})
                    prows.append(row)

    files=summary_files()
    for gid,fp in sorted(files.items()):
        if gid not in gmeta or gmeta[gid]["season"]!=2026: continue
        with open(fp) as f: d=json.load(f)
        teams,tidmap,players,plays=full_game(d)
        process(gid,teams,tidmap,players,plays,"full_espn")
        del d,plays
    gc.collect()

    for fp in sorted(glob.glob(f"{BASE}/data/nba_factors/summary_slim/*.json")):
        gid=os.path.basename(fp)[:-5]
        if gid in done or gid not in gmeta: continue
        with open(fp) as f: d=json.load(f)
        cs={c["homeAway"]:c for c in d.get("competitors",[])}
        if "home" not in cs or "away" not in cs: continue
        teams=[nt(cs[s].get("abbr")) for s in ("home","away")]
        tidmap={str(cs[s]["id"]):i for i,s in enumerate(("home","away"))}
        players={p:(v[0],v[1]) for p,v in box.get(gid,{}).items()}
        plays=[(p.get("p"),p.get("c"),p.get("t"),p.get("x"),p.get("h"),p.get("a"),p.get("tm"),
                p.get("ath") or [],None,None,None,None,None) for p in d.get("plays",[])]
        process(gid,teams,tidmap,players,plays,"slim_espn")
        del d,plays
    gc.collect()

    cols=["game_id","game_play_number","period_number","clock_display_value","type_text","text",
          "home_score","away_score","team_id","athlete_id_1","athlete_id_2","shooting_play","scoring_play",
          "points_attempted","coordinate_x_raw","coordinate_y_raw","home_team_id","away_team_id",
          "home_team_abbrev","away_team_abbrev"]

    def sid(v):
        if v is None: return None
        return str(int(v))

    for year in (2024,2025):
        fp=os.path.join(CACHE,f"play_by_play_{year}.parquet")
        fetch(f"https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_{year}.parquet",fp)
        f=pq.ParquetFile(fp)
        # The public archive is not necessarily ordered by game; store only compact needed columns
        # grouped through a disk-backed approach: read game ids first, then process by row group if grouped.
        ids=f.read(columns=["game_id"]).column(0).to_numpy()
        # Determine whether each game occurs in one contiguous block.
        changes=np.flatnonzero(ids[1:]!=ids[:-1])+1
        starts=np.r_[0,changes]
        blocks=ids[starts]
        contiguous=len(blocks)==len(np.unique(blocks))
        del ids
        if not contiguous:
            # Group game ids by sorting; use filters per chunk to bound memory.
            order=sorted(set(int(x) for x in blocks))
        else:
            order=None

        def bulk_process(gid,rows):
            if not rows: return
            rows.sort(key=lambda r:r[0] if r[0] is not None else 0)
            r0=rows[0][1]
            teams=[nt(r0[0]),nt(r0[1])]
            tidmap={r0[2]:0,r0[3]:1}
            players={p:(v[0],v[1]) for p,v in box.get(gid,{}).items()}
            process(gid,teams,tidmap,players,[r[2] for r in rows],"sportsdataverse_espn")

        def consume(batches):
            current=None; rows=[]
            for batch in batches:
                dd=batch.to_pydict()
                n=batch.num_rows
                for i in range(n):
                    gid=str(dd["game_id"][i])
                    if gid not in gmeta or gid in done: continue
                    if gid!=current:
                        if current is not None: bulk_process(current,rows)
                        current=gid; rows=[]
                    ath=[sid(dd[c][i]) for c in ("athlete_id_1","athlete_id_2") if dd[c][i] is not None]
                    pl=(dd["period_number"][i],dd["clock_display_value"][i],dd["type_text"][i],dd["text"][i],
                        dd["home_score"][i],dd["away_score"][i],sid(dd["team_id"][i]),ath,
                        dd["shooting_play"][i],dd["scoring_play"][i],dd["points_attempted"][i],
                        dd["coordinate_x_raw"][i],dd["coordinate_y_raw"][i])
                    meta=(dd["home_team_abbrev"][i],dd["away_team_abbrev"][i],sid(dd["home_team_id"][i]),sid(dd["away_team_id"][i]))
                    rows.append((dd["game_play_number"][i],meta,pl))
            if current is not None: bulk_process(current,rows)

        if contiguous:
            consume(f.iter_batches(batch_size=5000,columns=cols,use_threads=False))
        else:
            # Read one row group at a time and accumulate? Could be large.
            # Use pandas categorical storage grouped by game across the whole file is too heavy.
            # Instead, scan and write compact per-game temporary files.
            import pickle
            tmp=os.path.join(CACHE,f"tmp_{year}")
            os.makedirs(tmp,exist_ok=True)
            # Append serialized chunks per game.
            for batch in f.iter_batches(batch_size=5000,columns=cols,use_threads=False):
                df=batch.to_pandas()
                for gid,sub in df.groupby("game_id",sort=False):
                    gs=str(int(gid))
                    if gs not in gmeta or gs in done: continue
                    with open(os.path.join(tmp,gs+".pkl"),"ab") as out:
                        pickle.dump(sub.to_dict("list"),out,protocol=4)
                del df
            for name in sorted(os.listdir(tmp)):
                path=os.path.join(tmp,name); parts=[]
                with open(path,"rb") as inp:
                    while True:
                        try: parts.append(pd.DataFrame(pickle.load(inp)))
                        except EOFError: break
                df=pd.concat(parts,ignore_index=True)
                df=df.astype(object).where(pd.notna(df),None)
                consume([pa.RecordBatch.from_pandas(df,preserve_index=False)])
                os.remove(path)
            os.rmdir(tmp)
        del f; gc.collect()
        print("PBP extracted",year,"games so far",len(done),flush=True)

    P=pd.DataFrame(prows); T=pd.DataFrame(trows)
    for c in PS:
        if c in P: P[c]=P[c].astype("float32")
    P.to_parquet(pp_path,index=False); T.to_parquet(tp_path,index=False)
    for season,g in gd[gd.is_pretip==0].groupby("season"):
        audit[str(int(season))]["expected_games"]=int(len(g))
        audit[str(int(season))]["missing_pbp"]=int((~g.gid.isin(done)).sum())
    with open(os.path.join(OUT,"pbp_audit.json"),"w") as f:
        json.dump({k:dict(v) for k,v in sorted(audit.items())},f,indent=2)
    return P,T
