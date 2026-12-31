cd /workspace/master-betting
cat >> research/bettor_society/round3/ROUND3_RESULTS.md <<'EOF'
- Proposal file pools both sides. Side splits worth noting (round3/alt_legtype_scorecard.csv): NBA spread neg side (away spread) +2.44% at 35%, +2.88% at 20%, +5.87% at 10%; NBA total Over +1.76% at 20%, +6.18% at 10% (Wilson low 90.22%), while NBA total Under is negative at every tier; NCAAB spread home side +1.42% at 50%, +2.00% at 35%, while the away side is negative except at 10%. None of the side splits except NBA total Over at 10% has a Wilson interval clear of the ask. A side-aware version of the proposal would be a follow-up if the pooled proposal is accepted.
EOF
git add -N research/bettor_society/round3 research/live_snipe/alt_legtype_edge.json
git commit --only -m "GB-210 Round 3: preregistered fresh-era promotion tests, real-alt leg-type scorecard proposal, LLM injury-text senate" -- research/bettor_society/round3 research/bettor_society/multiple_testing_ledger.jsonl research/live_snipe/alt_legtype_edge.json
git log --oneline -3
git show --stat HEAD | tail -30
git status -s research/bettor_society research/live_snipe/alt_legtype_edge.json | grep -v '^??'
