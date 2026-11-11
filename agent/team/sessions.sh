#!/usr/bin/env bash
# Bring the team's Claude Code sessions back after a reboot or a dropped terminal, each in its own tmux window on this
# node with Remote Control on, so they outlive any laptop or PC that goes to sleep. Run on the node: bash agent/team/sessions.sh
# Session ids are the transcript names under ~/.claude/projects/<this folder>/; add a line per role.
set -euo pipefail
TMUX_SESSION=pa
declare -A IDS=(
  [frontend]=f06fca77-4084-5af4-939e-4b33d71a6188     # "261109 PA construction front end"
  [games]=29745707-cb80-5b17-8029-bde58498cb27        # "Minesweeper game on agent home"
  [construction]=c800c142-5215-59f5-b8a4-1e014ec1d07e # "261110 feedback review manager"
  [wiki]=133ff409-ee35-5e4f-ad14-2ba5ac85e91b         # "261110 wiki manager"
)
tmux has-session -t "$TMUX_SESSION" 2>/dev/null || tmux new-session -d -s "$TMUX_SESSION" -c "$PWD"
# the Remote Control bridge: makes this node an environment on claude.ai/code, so new sessions can be spawned from the
# phone and live here in tmux instead of in whatever terminal happened to be open
if tmux list-windows -t "$TMUX_SESSION" -F '#W' | grep -qx rc; then echo "rc: bridge already running"; else
  tmux new-window -d -t "$TMUX_SESSION" -n rc -c "$PWD" 'claude remote-control --name "pa-node-1"'; echo "rc: bridge started"; fi
for role in "${!IDS[@]}"; do
  if tmux list-windows -t "$TMUX_SESSION" -F '#W' | grep -qx "$role"; then echo "$role: already running"; continue; fi
  tmux new-window -d -t "$TMUX_SESSION" -n "$role" -c "$PWD" "claude --resume ${IDS[$role]}"
  echo "$role: resumed"
done
sleep 20
for role in "${!IDS[@]}"; do
  tmux capture-pane -p -t "$TMUX_SESSION:$role" | grep -q 'remote-control is active' && continue
  tmux send-keys -t "$TMUX_SESSION:$role" '/remote-control' Enter
done
sleep 12
for role in "${!IDS[@]}"; do
  printf '%-13s %s\n' "$role" "$(tmux capture-pane -p -t "$TMUX_SESSION:$role" | grep -o 'https://claude.ai/code/session_[A-Za-z0-9]*' | tail -1)"
done
