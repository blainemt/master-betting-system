
# Fixed domain priors; no statistic below is fitted on future games.
PRIOR_O=-1.0
PRIOR_D=-0.5

def box_components(r):
    """Additive offensive and defensive box value, approximately points above replacement-adjusted average."""
    o=(0.70*r["pts"] - 0.72*r["fga"] - 0.28*r["fta"] + 0.55*r["ast"]
       + 0.40*r["oreb"] - 0.80*r["tov"] + 0.10*r["tpm"])
    d=0.85*r["stl"] + 0.75*r["blk"] + 0.20*r["dreb"] - 0.22*r["pf"]
    return o,d

# Center per-48-minute contributions around typical NBA production.
CENTER_O=14.0
CENTER_D=3.0

def rates(v):
    # v = [minutes, offensive contribution, defensive contribution]
    den=v[0]+120.0
    o=(48.0*(v[1]-CENTER_O*v[0]/48.0)+120.0*PRIOR_O)/den
    d=(48.0*(v[2]-CENTER_D*v[0]/48.0)+120.0*PRIOR_D)/den
    return o,d

def new_player():
    return dict(long=np.zeros(3),season_v=np.zeros(3),season=None,season_prior=np.array([PRIOR_O,PRIOR_D]),
                recent=deque(maxlen=30),minutes=15.0,n=0,last_date="",team="",
                ng=np.zeros(11),team_ng=np.zeros(3),ng_games=0.0,ng_prod=np.zeros(2))

def player_view(s):
    if s is None:
        s=new_player()
    o,d=rates(s["long"])
    sv=s["season_v"]
    den=sv[0]+300.0
    so=(48.0*(sv[1]-CENTER_O*sv[0]/48.0)+300.0*s["season_prior"][0])/den
    sd=(48.0*(sv[2]-CENTER_D*sv[0]/48.0)+300.0*s["season_prior"][1])/den

    def window(n):
        v=np.zeros(3)
        for z in list(s["recent"])[-n:]: v+=z
        a,b=rates(v)
        return a+b
    trend=window(10)-window(30)

    ng=s["ng"]; tn=s["team_ng"]
    on=ng[0]; total=tn[0]
    off=max(total-on,0.0)
    # Approximate 100 possessions per 48 minutes = 2880 seconds.
    on_rate=(ng[1]-ng[2])*2880.0/(on+3600.0)
    off_rate=((tn[1]-tn[2])-(ng[1]-ng[2]))*2880.0/(off+3600.0)
    raw_onoff=on_rate-off_rate
    reliability=min(on,off)/(min(on,off)+18000.0)
    onoff=raw_onoff*reliability

    rim=(2.0*(ng[4]-0.64*ng[3])/(ng[3]+40.0)
         -2.0*(ng[6]-0.64*ng[5])/(ng[5]+40.0))
    three=(3.0*(ng[8]-0.36*ng[7])/(ng[7]+40.0)
           -3.0*(ng[10]-0.36*ng[9])/(ng[9]+40.0))
    prod=s["ng_prod"]
    ng_pts=(36.0*prod[1]+120.0*12.0)/(prod[0]+120.0)
    return dict(
        imp_nba_obpm_ewm=o,imp_nba_dbpm_ewm=d,imp_nba_bpm_ewm=o+d,
        imp_nba_bpm_season_shrunk=so+sd,imp_nba_bpm_trend=trend,
        imp_nba_min_ewm=s["minutes"],
        imp_nba_ng_net_rtg_prior=on_rate,imp_nba_ng_on_off_shrunk=onoff,
        imp_nba_ng_rim_diff_prior=rim,imp_nba_ng_3pt_diff_prior=three,
        imp_nba_ng_min_share_prior=(on/total if total>0 else 0.0),
        imp_nba_ng_pts36_prior=ng_pts,
        imp_nba_ng_games_prior=s["ng_games"],
    )

def composite(v):
    return 0.8*v["imp_nba_bpm_ewm"]+0.2*float(np.clip(v["imp_nba_ng_on_off_shrunk"],-15,15))

def team_four(own,opp):
    # own/opp are TS vectors.
    def one(a,b):
        fga=max(a[TI["fga"]],1.0)
        efg=(a[TI["fgm"]]+0.5*a[TI["tpm"]])/fga
        poss=max(a[TI["fga"]]+0.44*a[TI["fta"]]-a[TI["oreb"]]+a[TI["tov"]],1.0)
        tov=a[TI["tov"]]/poss
        orb=a[TI["oreb"]]/max(a[TI["oreb"]]+b[TI["dreb"]],1.0)
        ftr=a[TI["ftm"]]/fga
        return np.array([efg,tov,orb,ftr])
    a=one(own,opp); b=one(opp,own)
    sec=max(own[0],1.0)
    net=(own[TI["pts"]]-opp[TI["pts"]])*2880.0/sec
    rim=2*(own[TI["rimm"]]-0.64*own[TI["rima"]]-opp[TI["rimm"]]+0.64*opp[TI["rima"]])*2880.0/sec
    three=3*(own[TI["tpm"]]-0.36*own[TI["tpa"]]-opp[TI["tpm"]]+0.36*opp[TI["tpa"]])*2880.0/sec
    return np.array([net,a[0]-b[0],b[1]-a[1],a[2]-b[2],a[3]-b[3],rim,three])

TEAM_NG=["imp_nba_team_ng_net_rtg","imp_nba_team_ng_efg_diff","imp_nba_team_ng_tov_diff",
         "imp_nba_team_ng_orb_diff","imp_nba_team_ng_ft_diff","imp_nba_team_ng_rim_diff","imp_nba_team_ng_3pt_diff"]

def build_features(pf,gd,P,T):
    pf=pf.sort_values(["date","gid","team","pid"]).reset_index(drop=True)
    pmap={(r[0],r[1]):np.asarray(r[2:],dtype=float) for r in P[["gid","pid"]+PS].itertuples(index=False,name=None)}
    tmap={(r[0],r[1]):(np.asarray(r[2:2+len(TS)],dtype=float),int(r[-1]))
          for r in T[["gid","team"]+TS+["pbp_valid"]].itertuples(index=False,name=None)}

    players={}
    rosters=defaultdict(set)
    team_hist=defaultdict(lambda:deque(maxlen=10))
    team_ng=defaultdict(lambda:np.zeros(7))
    team_ng_w=defaultdict(float)
    vacated=defaultdict(float)
    vacated_opp=defaultdict(float)
    player_last_game={}
    out_rows=[]; team_rows=[]

    by_game={gid:g for gid,g in pf.groupby("gid",sort=False)}
    # Iterate dates; emit every game on a date before updating any state.
    for ds,day in gd.sort_values(["date","gid"]).groupby("date",sort=True):
        day_games=day.to_dict("records")
        # Season transition occurs before emitting the player's first game of a new season.
        for g in day_games:
            season=int(g["season"])
            for tm in (g["home"],g["away"]):
                for p in rosters[tm]:
                    s=players[p]
                    if s["season"]!=season:
                        prev=np.array(rates(s["long"]))
                        s["season_prior"]=0.75*prev+0.25*np.array([PRIOR_O,PRIOR_D])
                        s["long"]*=0.5
                        s["ng"]*=0.5
                        s["team_ng"]*=0.5
                        s["ng_prod"]*=0.5
                        s["season_v"]=np.zeros(3)
                        s["season"]=season

        cache_views={}
        def view(p):
            if p not in cache_views: cache_views[p]=player_view(players.get(p))
            return cache_views[p]

        def rotation(tm):
            recent=set()
            for played in team_hist[tm]: recent.update(played)
            cand=[p for p in rosters[tm] if p in recent and players[p]["team"]==tm]
            cand.sort(key=lambda p:(-players[p]["minutes"],p))
            return cand

        team_state={}
        for g in day_games:
            for tm in (g["home"],g["away"]):
                top=rotation(tm)[:8]
                if top:
                    w=np.array([max(view(p)["imp_nba_min_ewm"],1.0) for p in top])
                    vals=np.array([composite(view(p)) for p in top])
                    impact=float(np.dot(w,vals)/w.sum())
                    denom=float(np.sum(w*np.maximum(vals+3.0,0.1)))
                else:
                    impact=PRIOR_O+PRIOR_D; denom=1.0
                tw=team_ng_w[tm]
                ngv=team_ng[tm]/(tw+3.0)
                team_state[(g["gid"],tm)]=(impact,denom,ngv,top)

        for g in day_games:
            gid=g["gid"]
            for tm,op in ((g["home"],g["away"]),(g["away"],g["home"])):
                ti,den,tn,top=team_state[(gid,tm)]
                oi,_,on,_=team_state[(gid,op)]
                tr=dict(gid=gid,slate_date=ds,season=int(g["season"]),team=tm,opp=op,
                        is_home=int(tm==g["home"]),is_pretip=int(g["is_pretip"]),
                        imp_nba_team_top8_impact_prior=ti,imp_nba_opp_top8_impact_prior=oi,
                        imp_nba_net_impact_diff=ti-oi,
                        imp_nba_vacated_impact_prevg=float(vacated[tm]),
                        imp_nba_opp_vacated_impact_prevg=float(vacated[op]))
                for j,c in enumerate(TEAM_NG):
                    tr[c]=float(tn[j])
                    tr[c.replace("imp_nba_team_","imp_nba_diff_")]=float(tn[j]-on[j])
                team_rows.append(tr)

            frame=by_game.get(gid)
            if frame is None: continue
            for r in frame.to_dict("records"):
                p=r["pid"]; tm=r["team"]; op=r["opp"]
                v=dict(view(p))
                # If this player has not yet appeared on this date's roster transition, handle cold season change.
                s=players.get(p)
                if s is not None and s["season"]!=int(g["season"]):
                    prev=np.array(rates(s["long"]))
                    s["season_prior"]=0.75*prev+0.25*np.array([PRIOR_O,PRIOR_D])
                    s["long"]*=0.5; s["ng"]*=0.5; s["team_ng"]*=0.5; s["ng_prod"]*=0.5
                    s["season_v"]=np.zeros(3); s["season"]=int(g["season"])
                    cache_views.pop(p,None); v=dict(view(p))
                ti,den,_,_=team_state[(gid,tm)]
                oi=team_state[(gid,op)][0]
                share=max(v["imp_nba_min_ewm"],1.0)*max(composite(v)+3.0,0.1)/den if den>0 else 0.0
                row=dict(gid=gid,pid=p,slate_date=ds,season=int(g["season"]),team=tm,opp=op,
                         player_name=r["player_name"],player_norm=norm_name(r["player_name"]),
                         is_pretip=int(g["is_pretip"]),n_prior_p=int(s["n"]) if s else 0,
                         last_prior_date=s["last_date"] if s else "")
                row.update(v)
                row.update(imp_nba_team_top8_impact_prior=ti,imp_nba_opp_top8_impact_prior=oi,
                           imp_nba_net_impact_diff=ti-oi,
                           imp_nba_player_share_of_team_impact=float(min(share,1.0)),
                           imp_nba_vacated_impact_prevg=float(vacated[tm]),
                           imp_nba_opp_vacated_impact_prevg=float(vacated[op]))
                out_rows.append(row)

        # Update state only after all pregame rows for this date have been emitted.
        for g in day_games:
            if g["is_pretip"]: continue
            gid=g["gid"]; frame=by_game.get(gid)
            if frame is None: continue
            records=frame.to_dict("records")
            for tm,op in ((g["home"],g["away"]),(g["away"],g["home"])):
                trs=[r for r in records if r["team"]==tm and r["min"]>0]
                played={r["pid"] for r in trs}
                prior_rot=rotation(tm)
                lost=0.0
                for p in prior_rot:
                    if p not in played and players[p]["minutes"]>=18.0:
                        lost+=max(composite(view(p))+2.0,0.0)*players[p]["minutes"]/48.0
                vacated[tm]=lost

                own=tmap.get((gid,tm)); other=tmap.get((gid,op))
                has=own is not None and other is not None and own[0][0]>0
                if has:
                    a=0.5**(1/15)
                    fv=team_four(own[0],other[0])
                    # Downweight games with very little non-garbage time.
                    wt=min(own[0][0]/1800.0,1.0)
                    team_ng[tm]=a*team_ng[tm]+wt*np.clip(fv,-60,60)
                    team_ng_w[tm]=a*team_ng_w[tm]+wt

                for r in trs:
                    p=r["pid"]
                    if p not in players: players[p]=new_player()
                    s=players[p]
                    if s["season"] is None: s["season"]=int(g["season"])
                    old=s["team"]
                    if old and old!=tm: rosters[old].discard(p)
                    rosters[tm].add(p); s["team"]=tm
                    o,d=box_components(r)
                    v=np.array([r["min"],o,d],dtype=float)
                    alpha=0.5**(1/20)
                    s["long"]=alpha*s["long"]+v
                    s["season_v"]+=v
                    s["recent"].append(v)
                    if s["n"]==0: s["minutes"]=float(r["min"])
                    else: s["minutes"]=0.8*s["minutes"]+0.2*float(r["min"])
                    s["n"]+=1; s["last_date"]=ds
                    pv=pmap.get((gid,p))
                    if has and own[1] and pv is not None:
                        s["ng"]=alpha*s["ng"]+pv
                        tv=np.array([own[0][0],own[0][1],other[0][1]])
                        s["team_ng"]=alpha*s["team_ng"]+tv
                        s["ng_games"]+=1
                        # Non-garbage scoring proxy: box points scaled by the share of minutes outside garbage time.
                        frac=min(pv[0]/max(r["min"]*60.0,1.0),1.0)
                        s["ng_prod"]=alpha*s["ng_prod"]+np.array([pv[0]/60.0,r["pts"]*frac])
                team_hist[tm].append(played)

    out=pd.DataFrame(out_rows)
    teams=pd.DataFrame(team_rows)
    for df in (out,teams):
        for c in df.columns:
            if c.startswith("imp_nba_"):
                df[c]=df[c].astype("float64")
    return out,teams

def feature_cols(df):
    return [c for c in df.columns if c.startswith("imp_nba_")]

def mutation_test(pf,gd,P,T,base,base_t,target):
    """Corrupt target-date and future outcomes, rebuild, and compare all features through target date."""
    p2=pf.copy(); g2=gd.copy(); P2=P.copy(); T2=T.copy()
    bad=set(g2.loc[g2.date>=target,"gid"])
    m=p2.date>=target
    for c in BOX:
        p2.loc[m,c]=0.0 if c=="min" else 999.0
    # Keep some mutated players active so that corrupted production also enters the state.
    active=m & (p2.is_pretip==0) & (p2.pid.str[-1].isin(list("02468")))
    p2.loc[active,"min"]=48.0
    g2.loc[g2.gid.isin(bad),["hs","aws"]]=999.0
    for df,cols in ((P2,PS),(T2,TS)):
        mm=df.gid.isin(bad)
        df.loc[mm,cols]=df.loc[mm,cols]*0+777.0
    mut,mt=build_features(p2,g2,P2,T2)

    def compare(a,b,keys):
        a=a.sort_values(keys).reset_index(drop=True); b=b.sort_values(keys).reset_index(drop=True)
        if not a[keys].equals(b[keys]): raise AssertionError("Mutation changed output keys")
        cols=feature_cols(a)
        diff=np.abs(a[cols].to_numpy(float)-b[cols].to_numpy(float))
        mask=(a.slate_date<=target).to_numpy()
        future=(a.slate_date>target).to_numpy()
        return dict(rows=int(mask.sum()),max_diff=float(diff[mask].max()) if mask.any() else 0.0,
                    future_max_diff=float(diff[future].max()) if future.any() else None)
    a=compare(base,mut,["gid","pid"]); b=compare(base_t,mt,["gid","team"])
    res=dict(target_date=target,mutated_games=len(bad),player=a,team=b,
             mutation_test_max_diff=max(a["max_diff"],b["max_diff"]))
    del p2,g2,P2,T2,mut,mt; gc.collect()
    if res["mutation_test_max_diff"]!=0.0: raise AssertionError(res)
    return res

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--refresh",action="store_true")
    ap.add_argument("--skip-mutation",action="store_true")
    args=ap.parse_args()
    os.makedirs(CACHE,exist_ok=True)
    if not args.refresh and os.path.exists(f"{CACHE}/players.parquet") and os.path.exists(f"{CACHE}/games.parquet"):
        pf=pd.read_parquet(f"{CACHE}/players.parquet"); gd=pd.read_parquet(f"{CACHE}/games.parquet")
    else:
        pf,gd=prepare_boxes()
    P,T=extract_pbp(pf,gd,force=args.refresh)
    out,teams=build_features(pf,gd,P,T)
    gc.collect()

    # Add strictly prior physicality from the existing CoS-050/071 artifact.
    phys_cols=["nba_phys_size_vs_opp_fc","nba_phys_rim_x_soft_rim","nba_phys_oreb_x_opp_weak_dreb",
               "nba_phys_contact_x_soft_interior","nba_p_rim_share_prior","nba_p_fta36_prior"]
    ph=pd.read_parquet(f"{BASE}/research/matchup_features/physicality/nba_physicality.parquet",
                       columns=["gid","pid"]+phys_cols)
    ph["gid"]=ph.gid.astype(str); ph["pid"]=ph.pid.astype(str)
    out=out.merge(ph,on=["gid","pid"],how="left",validate="one_to_one")
    del ph
    available=out[phys_cols].notna().all(axis=1)
    out["imp_nba_phys_available"]=available.astype(float)
    # Fixed neutral fills only where the older physicality artifact has no row.
    fixed={"nba_phys_size_vs_opp_fc":0.0,"nba_phys_rim_x_soft_rim":0.0,"nba_phys_oreb_x_opp_weak_dreb":0.0,
           "nba_phys_contact_x_soft_interior":0.0,"nba_p_rim_share_prior":0.30,"nba_p_fta36_prior":3.0}
    for c in phys_cols:
        nc="imp_nba_"+c[4:]
        out[nc]=out[c].fillna(fixed[c]).astype(float)
    out=out.drop(columns=phys_cols)

    cols=feature_cols(out)
    assert not out.duplicated(["gid","pid"]).any()
    assert not out.duplicated(["slate_date","pid"]).any()
    assert not teams.duplicated(["gid","team"]).any()
    assert np.isfinite(out[cols].to_numpy()).all()
    assert np.isfinite(teams[feature_cols(teams)].to_numpy()).all()
    prior=out.last_prior_date!=""
    assert (out.loc[prior,"last_prior_date"]<out.loc[prior,"slate_date"]).all()

    tests=[]
    if not args.skip_mutation:
        for target in ("2026-04-12","2026-12-25"):
            tests.append(mutation_test(pf,gd,P,T,out,teams,target))
            print(json.dumps(tests[-1]),flush=True)

    out.to_parquet(f"{OUT}/nba_impact_priors.parquet",index=False)
    teams.to_parquet(f"{OUT}/nba_team_impact_priors.parquet",index=False)
    out[out.slate_date==TARGET].to_parquet(f"{OUT}/nba_impact_priors_2026-12-26.parquet",index=False)
    audit=dict(built_at=subprocess.check_output(["date","+%Y-%m-%d %H:%M:%S %Z"],text=True).strip(),
               rows=len(out),columns=len(out.columns),features=cols,
               team_rows=len(teams),team_features=feature_cols(teams),
               date_min=out.slate_date.min(),date_max=out.slate_date.max(),
               seasons={str(k):int(v) for k,v in out.season.value_counts().sort_index().items()},
               pretip_rows=int(out.is_pretip.sum()),pretip_games=int(out.loc[out.is_pretip==1,"gid"].nunique()),
               null_cells=int(out[cols].isna().sum().sum()),
               physicality_missing_rows=int((~available).sum()),
               mutation_tests=tests)
    with open(f"{OUT}/build_audit.json","w") as f: json.dump(audit,f,indent=2)
    print(json.dumps({k:v for k,v in audit.items() if k not in ("features","team_features")}),flush=True)

if __name__=="__main__":
    main()
