import json
from research.live_snipe import leg_policy_v2 as v

def leg(player, r, side="no", prot=True):
 return dict(ticker=f"KXNBAREB{'PROT' if prot else ''}-26DEC30PORLAL-{player}1-{r}",
             side=side,player=player,sport="NBA",side_ask=.9,model_p=.93)

def test_prior_safer_ceiling_blocks_tighter_one(tmp_path):
 (tmp_path/"2026-12-30_a.json").write_text(json.dumps({"legs":[leg("PORCLINGAN",16)]}))
 prior=v.prior_usage(tmp_path,"2026-12-30")
 assert v.tighter_no_ceiling(leg("PORCLINGAN",14),prior)
 assert v.tighter_no_ceiling(leg("PORCLINGAN",14,prot=False),prior)
 assert not v.tighter_no_ceiling(leg("LAOTHER",14),prior)
 assert not v.tighter_no_ceiling(leg("PORCLINGAN",18),prior)

def test_builder_switches_to_another_player():
 tight=leg("PORCLINGAN",14)
 a=leg("LAOTHER",14,side="yes")
 b=leg("LAOTHER2",14,side="yes")
 c=v.load_cfg()
 used={(leg("PORCLINGAN",16)["ticker"],"no"):1}
 out=v.build([tight,a,b],2.0,c,used=used,shared_cap=2)
 assert out and all(x["ticker"]!=tight["ticker"] for x in out)
