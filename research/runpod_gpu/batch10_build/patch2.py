
p = "run_gpu_batch10.py"
s = open(p).read()
reps = [
 ("qm = TorchMLP(device, len(TAUS), epochs=3 if smoke else 15, loss=\"quantile\")", "qm = TorchMLP(device, len(TAUS), epochs=60 if smoke else 80, loss=\"quantile\")"),
 ("TorchMLP(device, 1, epochs=2 if smoke else 8, loss=\"bce\")", "TorchMLP(device, 1, epochs=20 if smoke else 30, loss=\"bce\")"),
 ("    scored.attrs[\"sim_store\"] = sim_store\n", ""),
 ('store = scored.attrs.get("sim_store", {})', "store = sim_store"),
 ("def run_parlays_and_combos(dd, raw, legs, scored, pm, device, gpu, args, trials_per_game):", "def run_parlays_and_combos(dd, raw, legs, scored, pm, device, gpu, args, trials_per_game, sim_store):"),
 ("parlay = run_parlays_and_combos(dd, raw, legs, scored, pm, device, gpu, args, trials_per_game)", "parlay = run_parlays_and_combos(dd, raw, legs, scored, pm, device, gpu, args, trials_per_game, sim_store)"),
]
for a, b in reps:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(p, "w").write(s)
print("patched")
