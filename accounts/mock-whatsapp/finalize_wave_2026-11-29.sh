#!/usr/bin/env bash
# Finalize the 29 Nov wave after the send window has had time to produce replies.
set -u
cd /home/sumit/AgentWork/eval-dashboard/accounts/mock-whatsapp
python3 grade_wave_2026-11-29.py > runs/grade-2026-11-29.txt 2>&1
latest=$(ls -t runs/eval-*wave-2026-11-29.json 2>/dev/null | head -1)
{
  echo "# Wave status — 29 Nov 2026"
  echo
  echo "Generated: $(TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M IST')"
  echo "Capture: ${latest:-none}"
  echo
  echo '```'
  cat runs/grade-2026-11-29.txt 2>/dev/null || echo "grader produced no output"
  echo '```'
} > runs/STATUS-2026-11-29.md
