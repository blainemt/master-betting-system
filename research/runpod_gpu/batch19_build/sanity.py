
import sys, os, json, time
sys.argv = ["x"]
sys.path.insert(0, "/workspace/master-betting/research/runpod_gpu")
import run_gpu_batch19 as b
dd = "/workspace/master-betting/research/runpod_gpu/batch19_build/data"
t=time.time()
cov = {}
W, info = b.load_quote_panel(dd); print("panel", round(time.time()-t,1), info["paired_quotes"], info["tickers"])
boxes = b.load_boxes(dd); boxidx = b.BoxIndex(boxes)
scores = b.load_nfl_scores(dd, b.load_scores(dd)); graded = b.load_graded(dd)
T = W.drop_duplicates("ticker")[["ticker", "series", "sport", "kind", "date", "teams", "subj", "thr", "sel_team"]]
G = b.grade_tickers(T, dd, boxes, boxidx, scores, graded); print("graded", int(G.yes_hit.notna().sum()), len(G), round(time.time()-t,1))
P = b.build_player_hist(boxes); mapper = b.PropMapper(boxes)
FI = b.injury_flips(dd, W, P, cov); print("inj flips", len(FI), round(time.time()-t,1))
FB, BS, ev2book = b.book_shocks(dd, W, cov); print("book", len(FB), round(time.time()-t,1))
EI = b.build_events(W, FI, G, mapper, BS, ev2book, cov, "injury"); print("EI", len(EI), round(time.time()-t,1))
EB = b.build_events(W, FB, G, mapper, BS, ev2book, cov, "book"); print("EB", len(EB), round(time.time()-t,1))
print(json.dumps(cov, default=str, indent=0)[:3000])
if len(EI):
    print(EI[EI.is_first_post==1].groupby(["role","side"]).agg(n=("ticker","size"), settled=("graded","sum"), hit=("hit","mean"), ask=("entry_ask","mean"), clv=("clv","mean"), mv=("kalshi_move_since_pre","mean")).round(3).to_string())
    print(EI[EI.is_first_post==1][["ticker","role","side","prev_status","new_status","imp_rank","latency_min","entry_ask","pre_mid","entry_mid","final_mid","hit"]].head(12).to_string())
if len(EB):
    print(EB[EB.is_first_post==1].groupby(["sport","kind","side"]).agg(n=("ticker","size"), settled=("graded","sum"), hit=("hit","mean"), ask=("entry_ask","mean"), clv=("clv","mean"), mv=("kalshi_move_since_pre","mean")).round(3).to_string())
