#!/bin/bash
D=/workspace/master-betting/research/loop_runs/fix_2026-10-29
W=$1
cat $D/prompts/COMMON.md $D/prompts/$W.md $D/prompts/_cont_$W.txt 2>/dev/null | timeout ${TO:-14400} codex exec -m gpt-6.1-sol -s danger-full-access --skip-git-repo-check -C /workspace/master-betting > $D/logs/$W.log 2>&1
echo "exit $?" >> $D/logs/$W.log
