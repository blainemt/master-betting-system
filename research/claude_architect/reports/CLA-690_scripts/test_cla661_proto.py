#!/usr/bin/env python3
"""CLA-690: first execution of the CLA-661 prototype (read-only import), plus defect probes.
Each probe prints PASS/DEFECT with a one-line reason. Synthetic rows and CLA-661 post texts only."""
import importlib.util, json, re, collections, sys

P = "/workspace/master-betting/research/claude_architect/reports/CLA-661_scripts/cla661_xhandle_gate_proto.py"
spec = importlib.util.spec_from_file_location("p661", P)
m = importlib.util.module_from_spec(spec); sys.modules["p661"] = m; spec.loader.exec_module(m)
out = []

def rep(name, ok, why):
    out.append({"probe": name, "status": "PASS" if ok else "DEFECT", "why": why}); print(("PASS  " if ok else "DEFECT"), name, "-", why)

T0 = 1_798_000_000.0
def pid(t):
    return str(((int(t * 1000) - m.SNOWFLAKE_EPOCH_MS) << 22) | 1)
chans = {"live": m.Channel("live", 8.0), "scan": m.Channel("scan", 2205.0)}
def leg(player="Sam Teammate", mates=("star guard",), sport="NBA", market="player_prop", in_play=False, qa=5.0, goalies=()):
    return m.Leg("KX-TEST:yes", sport, market, "yes", player, "AAA", "BBB", mates, goalies, 93.0, 92.0, None, None, qa, in_play, T0 + 7200)

# 0. self-check equivalent
r = m.evaluate(leg(), [m.Post(pid(T0), "bw", "Star guard ruled out tonight", T0 + 60, "live", "news")], chans, now_s=T0 + 300)
rep("selfcheck_hold", r[0].decision == "HOLD_REQUOTE" and r[0].relation == "teammate", "teammate Out 5 min old -> %s/%s" % (r[0].decision, r[0].relation))

# 1. snowflake decode vs CLA-661 posts661 tc
bad = 0; n = 0; txts = []
for l in open("/workspace/master-betting/research/claude_architect/reports/CLA-661_scripts/posts661.jsonl"):
    p = json.loads(l); n += 1
    if abs(m.snowflake_to_epoch_s(p["id"]) - p["tc"]) > 1.5: bad += 1
    if p.get("txt"): txts.append(p["txt"])
rep("snowflake_vs_posts661", bad == 0, "%d of %d rows differ >1.5 s from CLA-661 tc" % (bad, n))

# 2. GLN_RE false positives on method posts (would fire if a method author were mis-tiered news)
hits = [t for t in txts if m.GLN_RE.search(t)]
terms = collections.Counter(m.GLN_RE.search(t).group(0).lower() for t in hits)
rep("gln_on_method_posts", len(hits) <= 3, "%d of %d logged texts match GLN_RE; terms %s" % (len(hits), len(txts), dict(terms.most_common(8))))

# 3. substring surname collisions in mentions()
cases = [("Lonzo Ball", "NFL football tonight: QB ruled out"), ("Kevin Love", "lovely matchup, star ruled out"),
         ("Jalen Green", "Greenland? no: Draymond ruled out"), ("Josh Hart", "Heart of the order ruled out"),
         ("Jalen Brunson", "Brunson ruled out")]
fp = [(nm, t) for nm, t in cases[:4] if m.mentions(t, nm)]
rep("mentions_substring_collision", not fp, "%d of 4 non-mentions match by substring: %s" % (len(fp), [c[0] for c in fp]))
rep("mentions_true_positive", m.mentions(cases[4][1], cases[4][0]), "plain surname match works")
# same surname, different player (two Jacksons on a slate)
rep("mentions_same_surname_other_player", not m.mentions("Jaren Jackson Jr. ruled out", "Reggie Jackson"),
    "Jaren Jackson Jr. post -> own hold on Reggie Jackson leg (and 'Jr.' surname for Jaren Jackson Jr. itself = %s)" % m.mentions("Jackson ruled out", "Jaren Jackson Jr."))

# 4. look-ahead: post captured after now_s
post_future = m.Post(pid(T0), "bw", "Star guard ruled out tonight", T0 + 3600, "live", "news")
r = m.evaluate(leg(), [post_future], chans, now_s=T0 + 300)
rep("capture_after_now_ignored", r[0].decision == "PASS" and r[0].post_id is None, "post captured 55 min after now -> %s (replay look-ahead)" % r[0].decision)

# 5. post created after now (negative age)
post_neg = m.Post(pid(T0 + 600), "bw", "Star guard ruled out tonight", T0 + 660, "live", "news")
r = m.evaluate(leg(), [post_neg], chans, now_s=T0 + 300)
rep("negative_age_ignored", r[0].post_id is None, "post created 5 min after now -> %s age %s" % (r[0].decision, r[0].post_age_min))

# 6. channel at 15 min p90 vs 20 min absorb: effective hold window
post16 = m.Post(pid(T0), "bw", "Star guard ruled out tonight", T0 + 16 * 60, "live", "news")
r = m.evaluate(leg(), [post16], chans, now_s=T0 + 16 * 60)
rep("hold_window_after_capture", True, "captured at 16 min -> %s; hold lasts only %d min after capture (20 - lag); any lag >= 20 min gives zero holds by construction" % (r[0].decision, 20 - 16))

# 7. quote-age rule holds a leg 6 h after the post if quote is stale, but only when a relevant post exists
r = m.evaluate(leg(qa=120.0), [m.Post(pid(T0), "bw", "Star guard ruled out tonight", T0 + 60, "live", "news")], chans, now_s=T0 + 5 * 3600)
r2 = m.evaluate(leg(qa=120.0), [], chans, now_s=T0 + 5 * 3600)
rep("quote_age_rule_consistent", r[0].decision == r2[0].decision, "stale quote with relevant 5h post -> %s; same quote with no post -> %s" % (r[0].decision, r2[0].decision))

# 8. unconfirmed 20-30 min: passes as 're-quoted' though unconfirmed
r = m.evaluate(leg(), [m.Post(pid(T0), "bw", "Star guard ruled out tonight", T0 + 60, "live", "news")], chans, now_s=T0 + 25 * 60)
rep("unconfirmed_20_30_reason", "re-quoted" not in r[0].reason, "25 min, unconfirmed -> %s '%s'" % (r[0].decision, r[0].reason))

# 9. ignored_channel route never emitted as a row
r = m.evaluate(leg(), [m.Post(pid(T0), "bw", "Star guard ruled out tonight", T0 + 60, "scan", "news")], chans, now_s=T0 + 300)
rep("ignored_channel_logged", r[0].route == "ignored_channel", "news post on slow channel -> route %s, post_id %s (schema says ignored_channel)" % (r[0].route, r[0].post_id))

# 10. NHL goalie hold on game total
r = m.evaluate(leg(player=None, mates=(), sport="NHL", market="game_total", goalies=("ilya sorokin",)),
               [m.Post(pid(T0), "gw", "Sorokin confirmed starter in net tonight", T0 + 60, "live", "news")], chans, now_s=T0 + 300)
rep("nhl_goalie_hold", r[0].decision == "HOLD_REQUOTE" and r[0].relation == "goalie", "goalie post -> %s/%s" % (r[0].decision, r[0].relation))

# 11. non-core sport returns empty list (no row logged)
r = m.evaluate(leg(sport="SOCCER"), [], chans, now_s=T0)
rep("non_core_logged", len(r) > 0, "non-core leg -> %d rows (silent drop leaves no audit trail)" % len(r))

json.dump(out, open("/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts/proto_probe_results.json", "w"), indent=1)
print(sum(o["status"] == "DEFECT" for o in out), "defects of", len(out))
