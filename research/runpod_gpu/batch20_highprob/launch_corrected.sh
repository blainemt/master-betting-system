#!/bin/bash
cd /root/batch20
rm -f /root/batch20/exit_code
if [ -d /root/batch20/artifacts ]; then mv /root/batch20/artifacts /root/batch20/artifacts_invalid_fee; fi
/root/batch20/venv/bin/python -u /root/batch20/run_suite.py
echo $? > /root/batch20/exit_code
