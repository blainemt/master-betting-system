#!/bin/bash
cd /root/batch20
while pgrep -f '^/root/batch20/venv/bin/python -u /root/batch20/run_suite.py' >/dev/null; do sleep 3; done
/root/batch20/venv/bin/python -u /root/batch20/joint_tail_followup.py
echo $? > /root/batch20/followup_exit_code
