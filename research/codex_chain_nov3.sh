cd /workspace/master-betting
for d in codex_catchup_2026-11-03 codex_cbb_model_2026-11-03; do
 timeout 3h codex exec --dangerously-bypass-approvals-and-sandbox -C /workspace/master-betting -c model_reasoning_effort=xhigh "$(cat research/$d/PROMPT.md)" > research/$d/codex.log 2>&1 < /dev/null
done
