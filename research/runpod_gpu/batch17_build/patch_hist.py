p='run_gpu_batch17.py'
s=open(p).read()
old='''    team_dates = {k: sorted(v) for k, v in team_dates.items()}\n    return H, home_map, team_dates\n'''
new='''    team_dates = {k: sorted(v) for k, v in team_dates.items()}\n    groups = {}\n    for sp, b in H.items():\n        for pid, g in b.groupby("pid"):\n            groups[(sp, str(pid))] = g\n    H["_groups"] = groups\n    return H, home_map, team_dates\n'''
assert old in s; s=s.replace(old,new)
old2='''    g = b[(b["pid"] == str(pid)) & (b["date"] < date) & (b["played"])]\n'''
new2='''    gp = H.get("_groups", {}).get((sp, str(pid)))\n    if gp is None:\n        return out\n    gp = gp[gp["date"] < date]\n    g = gp[gp["played"]]\n'''
assert old2 in s; s=s.replace(old2,new2)
old3='''    out["dnp_rate_prior"] = float(1 - b[(b["pid"] == str(pid)) & (b["date"] < date)]["played"].mean())\n'''
new3='''    out["dnp_rate_prior"] = float(1 - gp["played"].mean()) if len(gp) else np.nan\n'''
assert old3 in s; s=s.replace(old3,new3)
open(p,'w').write(s)
print("patched")
