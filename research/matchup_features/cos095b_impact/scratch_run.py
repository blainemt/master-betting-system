from build_nba_impact_priors import *
import resource
pf,gd=prepare_boxes()
print(pf.shape,gd.shape,flush=True)
print(gd.groupby("season").agg(n=("gid","size"),start=("date","min"),end=("date","max"),sp=("spread_home","count"),ml=("p_home","count")),flush=True)
P,T=extract_pbp(pf,gd)
print(P.shape,T.shape,open("pbp_audit.json").read(),flush=True)
print("rss",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
