
import json, subprocess, sys, gc
from pathlib import Path
import pandas as pd
sys.dont_write_bytecode=True
B=Path("/workspace/master-betting/research/matchup_features")
O=B/"cos095b_impact"; P=B/"cos100_paid_feeds"
sys.path.insert(0,str(P))
from validate_paid_snapshots import ROOT,SOURCES,validate_partition,load_table,sha256
from normalize_paid_snapshots import normalize_file
now=subprocess.check_output(["date","+%Y-%m-%d %H:%M %Z"],text=True).strip()
r=json.loads((O/"results.json").read_text())
a=json.loads((O/"build_audit.json").read_text())
pbp=json.loads((O/"pbp_audit.json").read_text())
src=json.loads((O/"source_audit.json").read_text())
d=pd.read_parquet(O/"nba_impact_priors.parquet")
t=pd.read_parquet(O/"nba_team_impact_priors.parquet")
assert len(d)==a["rows"] and int(d.isna().sum().sum())==0 and int(t.isna().sum().sum())==0
assert not d.duplicated(["gid","pid"]).any()
prior=d.last_prior_date!=""
assert (d.loc[prior,"last_prior_date"]<d.loc[prior,"slate_date"]).all()
tg=t[(t.slate_date=="2026-12-26")&(t.is_home==1)]
slate=", ".join(f"{x.opp}@{x.team}" for x in tg.itertuples())
print("verified",d.shape,t.shape,slate)
del d,t; gc.collect()

def season(s):
 s=int(s); return f"{s}-{str(s+1)[-2:]}"
def money(x): return ("-$" if x<0 else "$")+f"{abs(x):,.2f}"
def ci(x,pct=False):
 if x is None: return "—"
 if pct: return f"{100*x['estimate']:+.2f}% [{100*x['ci95'][0]:+.2f}%, {100*x['ci95'][1]:+.2f}%]"
 return f"{x['estimate']:+.5f} [{x['ci95'][0]:+.5f}, {x['ci95'][1]:+.5f}]"
def table(head,rows):
 return "\n".join(["| "+" | ".join(head)+" |","|"+"---| "*len(head)]+["| "+" | ".join(map(str,row))+" |" for row in rows])
T={}
for name,prefix in [("GAMES","games/"),("PROPS","props/")]:
 rows=[]
 for k,v in r["results"].items():
  if k.startswith(prefix) and v.get("n"):
   rows.append([k,f"{v['n']:,}",f"{v['games']:,}",f"{v['brier_base']:.5f} → {v['brier_model']:.5f}",ci(v["delta_brier"]),f"{v['delta_brier']['bh_q']:.3f}",ci(v["delta_logloss"]),f"{v['delta_logloss']['bh_q']:.3f}",f"{v['calibration_base']['ece']:.4f} → {v['calibration_model']['ece']:.4f}"])
 T[name]=table(["Cohort","N","Games","Brier B1 → impact","Δ Brier [95% CI]","BH q","Δ log loss [95% CI]","BH q","ECE B1 → impact"],rows)
rows=[]
for k,v in r["results"].items():
 z=v.get("roi_selected")
 if z is None: continue
 q=z.get("roi")
 rows.append([k,f"{z['n']:,}",money(z["cost_dollars"]),money(z["profit_dollars"]),ci(q,True),f"{q['bh_q']:.3f}" if q else "—",f"{q['holm_p']:.3f}" if q else "—",ci(v["roi_base_selected"].get("roi"),True),ci(v["roi_all_real_asks"].get("roi"),True)])
T["ROI"]=table(["Cohort","Selected contracts","Cost","Net P&L","Selected ROI [95% CI]","BH q","Holm p","B1-selected ROI","All recorded asks ROI"],rows)
T["FOLDS"]=table(["Test","Season","Train rows","Train end","Test rows","Test dates"],[[f["test"],season(f["season"]),f"{f['train_rows']:,}",f["train_end"],f"{f['test_rows']:,}",f["test_start"]+" to "+f["test_end"]] for f in r["folds"]])
T["PBP"]=table(["Season","Games with PBP","Source","Valid lineups","PBP final score matches"],[[season(s),f"{v['games']:,}/{v['expected_games']:,}",", ".join(k for k in ("sportsdataverse_espn","slim_espn","full_espn") if v.get(k)),f"{v['valid_lineups']:,}",f"{v['final_score_match']:,}"] for s,v in pbp.items()])
T["MUT"]=table(["Mutated from","Player rows through date","Team rows through date","Max difference","Later player rows changed?"],[[m["target_date"],f"{m['player']['rows']:,}",f"{m['team']['rows']:,}",f"{m['mutation_test_max_diff']:.1f}","yes" if m["player"]["future_max_diff"] else "no"] for m in a["mutation_tests"]])
T["SOURCES"]=table(["Source","Result"],[[s["source"],s["status"] if s["status"] is not None else "timeout"] for s in src["sources"]])
rows=[]; totals=[0,0,0]
for s in SOURCES:
 day="2026-12-26"; folder=ROOT/s/day
 fs=sorted(folder.glob("*.csv")) if folder.is_dir() else []
 raw=norm=0
 for f in fs:
  raw+=len(load_table(f))
  e=dict(absolute_path=str(f),path=f.name,dataset=f.stem,filters={},season="2026-27",captured_at_utc="offline-format-check",vendor_asof=None,sha256=sha256(f),model_version=None)
  norm+=len(normalize_file(s,day,e,[]))
 v=validate_partition(ROOT,s,day)
 rows.append([s,len(fs),f"{raw:,}",f"{norm:,}","present" if (folder/"manifest.json").exists() else "absent",v["status"]])
 totals=[totals[0]+len(fs),totals[1]+raw,totals[2]+norm]
T["PAID"]=table(["Source","CSV files","Raw rows","Normalized metric rows (offline parse)","Manifest","Validator"],rows)
T["PAIDTOTAL"]=f"{totals[0]} available CSV files ({totals[1]:,} raw rows, {totals[2]:,} numeric metric rows)"
print(T["PAID"]); print(T["PAIDTOTAL"])
keys=["props/historical/35_70/after_mr80","props/fbq015/35_70/after_mr80","props/f3_kalshi/35_70/after_mr80","props/f3_kalshi/ge80/after_mr80","props/real_combos/35_70/after_mr80","games/cushion/pooled","games/f3_kalshi_fav_cushion","games/f3_kalshi_fav_cushion/35_70"]
rows=[]
for k in keys:
 v=r["results"][k]; z=v.get("roi_selected")
 rows.append([k,f"{v['n']:,}",ci(v["delta_brier"]),ci(v["delta_logloss"]),f"{z['n']:,}" if z else "—",ci(z.get("roi"),True) if z else "—",money(z["profit_dollars"]) if z else "—"])
T["HANDOFF"]=table(["Cohort","N","Δ Brier vs B1 [95% CI]","Δ log loss [95% CI]","Selected contracts","After-fee ROI [95% CI]","Net P&L, one contract each"],rows)
c=r["coverage"]
T["COVERAGE"]=f"Coverage: historical fs_nba_base.parquet {c['historical_props']['matched']:,}/{c['historical_props']['input']:,}; fbq015_legs.parquet {c['fbq015']['matched_oos']:,} matched out-of-sample rows from {c['fbq015']['input']:,} input rows; full F3 Kalshi panel {c['f3_kalshi_props']['matched']:,}/{c['f3_kalshi_props']['input']:,} across {c['f3_kalshi_props']['dates']} dates ({c['f3_kalshi_props']['date_min']} to {c['f3_kalshi_props']['date_max']}); real_kalshi_combos.jsonl {c['real_kalshi_combos_props']['matched']:,}/{c['real_kalshi_combos_props']['input']:,} across {c['real_kalshi_combos_props']['dates']} dates."
T["NOW"]=now; T["SLATE"]=slate
(O/"scratch_tables.json").write_text(json.dumps(T,ensure_ascii=False))
for path in [O/"REPORT.md",O/"HANDOFF_AP0021.md",P/"SNAPSHOT_SCHEMA.md"]:
 if path.exists():
  s=path.read_text()
  for k,v in T.items(): s=s.replace("@@"+k+"@@",v)
  path.write_text(s)
