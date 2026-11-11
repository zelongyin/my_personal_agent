#!/usr/bin/env bash
# Keep the team's Claude Code sessions reachable: run the Remote Control bridge in tmux on this node.
# The bridge makes this folder an environment on claude.ai/code and the Claude app; the app starts, finds and
# reconnects the role sessions through it, and they live inside the bridge's window, so a laptop or PC going to
# sleep does not kill them. A session started in an SSH terminal dies with that terminal: start sessions here.
# After a reboot: bash agent/team/sessions.sh   (then open the app; the sessions come back by themselves)
set -euo pipefail
TMUX_SESSION=pa
tmux has-session -t "$TMUX_SESSION" 2>/dev/null || tmux new-session -d -s "$TMUX_SESSION" -c "$PWD"
if tmux list-windows -t "$TMUX_SESSION" -F '#W' | grep -qx rc; then
  echo "rc: bridge already running"
else
  tmux new-window -d -t "$TMUX_SESSION" -n rc -c "$PWD" 'claude remote-control --name "pa-node-1"'
  echo "rc: bridge started"
fi
sleep 8
tmux capture-pane -p -t "$TMUX_SESSION:rc" | grep -E 'Connected|Capacity|environment=' || echo "rc: not connected yet; tmux attach -t pa, window rc"
