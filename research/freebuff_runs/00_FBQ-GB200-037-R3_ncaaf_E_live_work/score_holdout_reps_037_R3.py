#!/usr/bin/env python3
"""Score a frozen reporting set of top discovery variants once on holdout (no tuning).
Also prints feature sanity statistics. Research only; read-only inputs."""
import json, math, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gb200_037_r3_live_state as M

OUT = M.OUT
led = pd.read_csv(os.path.join(OUT, "ledger_new_037_R3.csv"))
# frozen selection using discovery columns only: top 12 by primary_p + best per family
top = led[led.n_states > 0].sort_values(["primary_p", "n_games", "n_states"], ascending=[True, False, False]).head(12)
fam_best = []
for fam, g in led[led.n_states > 0].groupby("family"):
    g2 = g.sort_values(["primary_p", "n_games", "n_states"], ascending=[True, False, False])
    fam_best.append(g2.iloc[0])
sel_names = []
for nm in list(top["name"]) + [r["name"] for r in fam_best]:
    if nm not in sel_names:
        sel_names.append(nm)

games_meta = M.load_games_meta()
rows, game_meta, val, live_snaps = M.build_states(games_meta)
df = pd.DataFrame(rows)
A = {c: df[c].to_numpy() for c in df.columns}
gid_codes, _ = pd.factorize(df["gid"], sort=False)
date_codes, _ = pd.factorize(df["date_et"], sort=True)
A["gid_code"] = gid_codes
A["gid_str"] = df["gid"].astype(str).to_numpy()
A["date_code"] = date_codes
hold_idx = (df["date_et"] >= M.HOLDOUT_START).to_numpy()
disc_idx = ~hold_idx

sanity = dict(
    games=len(game_meta), states=len(df),
    missing_halftime=val.get("missing_halftime", 0),
    next_scrim_frac=float((df["next_scrim"] == 1).mean()),
    lead_age_nan_frac=float(np.isnan(df["lead_age_sec"]).mean()),
    field_yte_range=[float(np.nanmin(df.loc[df.next_scrim == 1, "next_yte"])),
                     float(np.nanmax(df.loc[df.next_scrim == 1, "next_yte"]))],
    led_at_half_counts={str(k): int(v) for k, v in df["led_at_half"].value_counts().items()},
    abs_spread_missing=int(df["abs_spread"].isna().sum()),
    pregame_total_missing=int(df["pregame_total"].isna().sum()),
    ydiff_range=[float(df["ydiff"].min()), float(df["ydiff"].max())],
)
print("sanity", json.dumps(sanity))

name_func = {v["name"]: v["func"] for v in M.make_new_variants()}
out = []
for nm in sel_names:
    mask = name_func[nm](A)
    dmet = M.eval_disc(mask, A, disc_idx, np.where(df["date_et"].to_numpy() <= M.FOLD1_END, 1,
                     np.where(df["date_et"].to_numpy() <= M.FOLD2_END, 2, 3)))
    hmet = M.eval_hold(mask, A, hold_idx)
    conc = M.concentration(mask, A, disc_idx)
    base = led[led.name == nm].iloc[0].to_dict()
    rec = dict(base)
    rec.update(dmet); rec.update(hmet); rec.update(conc)
    # verdict in report: NOT CONFIRMED because discovery BH gate failed
    rec["report_verdict"] = "NOT CONFIRMED"
    rec["report_reason"] = "discovery BH q>0.10 and/or fold/gate fail; holdout shown for reference only"
    out.append(rec)

# update ledger CSV/JSONL with holdout fields for scored rules
led2 = led.copy()
upd_cols = ("hold_n_states", "hold_hits", "hold_state_hit", "hold_n_games", "hold_game_hits",
            "hold_game_hit", "verdict", "reason", "lodo_min_hit", "logo_min_hit", "max_game_share", "n_dates")
for c in upd_cols:
    if c not in led2.columns:
        led2[c] = None
    led2[c] = led2[c].astype(object)
if "report_verdict" not in led2.columns:
    led2["report_verdict"] = None
led2["report_verdict"] = led2["report_verdict"].astype(object)
for r in out:
    idx = led2.index[led2.name == r["name"]]
    for k in upd_cols:
        if k in r:
            for j in idx:
                led2.at[j, k] = r[k]
    for j in idx:
        led2.at[j, "report_verdict"] = r["report_verdict"]
led2.to_csv(os.path.join(OUT, "ledger_new_037_R3.csv"), index=False)

summ_path = os.path.join(OUT, "summary_037_R3.json")
summary = json.load(open(summ_path))
summary["feature_sanity"] = sanity
summary["report_table_new"] = [
    {k: (None if (isinstance(v, float) and math.isnan(v)) else v)
     for k, v in r.items() if k not in ("hold_events",)} for r in out
]
json.dump(summary, open(summ_path, "w"), indent=1, default=str)

# rewrite jsonl with updated new ledger then redteam
with open(os.path.join(OUT, "ledger_037_R3.jsonl"), "w") as fh:
    for _, r in led2.iterrows():
        d = {k: (None if (isinstance(v, float) and math.isnan(v)) else v) for k, v in r.to_dict().items()}
        fh.write(json.dumps(d, default=str) + "\n")
    rt = pd.read_csv(os.path.join(OUT, "redteam_prior_037_R3.csv"))
    for _, r in rt.iterrows():
        d = {k: (None if (isinstance(v, float) and math.isnan(v)) else v) for k, v in r.to_dict().items()}
        d["kind"] = "redteam"
        fh.write(json.dumps(d, default=str) + "\n")

print("scored", len(out))
for r in out:
    print(r["name"], "disc", r["n_states"], r["n_games"], round(r["hit"], 4), round(r["game_hit"], 4),
          "hold", r["hold_n_states"], r["hold_n_games"], r.get("hold_state_hit"), r.get("hold_game_hit"))
