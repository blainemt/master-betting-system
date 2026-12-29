
p = "batch10_build/assembled.py"
s = open(p).read()
s = s.replace("    scored_parts = []; fold_reports = []; model_info = {}", "    scored_parts = []; fold_reports = []; model_info = {}; sim_store = {}", 1)
old = """                rec["sim_play_prob"] = float(played.mean())
"""
assert s.count(old) == 1
s = s.replace(old, old + """                sim_store[(fd["name"], r.leg_key)] = (np.asarray(hitv, dtype=bool), np.asarray(played, dtype=bool))
""", 1)
old2 = """    scored.to_parquet(os.path.join(args.out_dir, "scored_prop_legs.parquet"), index=False)
"""
assert s.count(old2) == 1
s = s.replace(old2, """    scored.attrs["sim_store"] = sim_store
""" + old2, 1)
open(p, "w").write(s)
print("patched")
