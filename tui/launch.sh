#!/usr/bin/env bash
# ees-tui — the EES terminal layout (reference: pi-harness-tui.html + ref.pdf).
#
# Pane division, top to bottom / left to right:
#   top bar      : brand · repo · gate chip · sandbox chip · clock      (tmux status line)
#   left 34 cols : WORKSPACE   — agent / skills / memory / mcp         (live)
#   centre       : pi          — the real agent session
#   right 42 cols: INFRA SUPPORT + GATE                                (live)
#                  CHAT / SESSIONS                                     (live, split below)
#   bottom 3 rows: METRICS — LOAD / RAM / DISK / GW / GATE + status    (live)
#
# Everything except the pi pane is a loop of `tui/panel.py <name>`; no mock data.
set -uo pipefail

REPO="${EES_REPO:-/mnt/c/Efka Engineering System}"
SESSION="${EES_TUI_SESSION:-ees}"
PANEL_PY="$REPO/tui/panel.py"

if tmux has-session -t "$SESSION" 2>/dev/null; then
  exec tmux attach -t "$SESSION"
fi

loop() { # $1 = panel name, $2 = interval seconds
  printf 'while :; do python3 "%s" %s; sleep %s; done' "$PANEL_PY" "$1" "$2"
}

# 1) bottom metrics pane first, so it spans the full width
METRICS_ID=$(tmux new-session -d -s "$SESSION" -x 220 -y 55 -n main -P -F '#{pane_id}' -c "$HOME" "$(loop metrics 10)")

# 2) options AFTER the session exists (a server with no session exits and drops -g options)
tmux set-option -g default-terminal "tmux-256color"
tmux set-option -g status-position top
tmux set-option -g status-style "bg=#17151f,fg=#c9c4e0"
tmux set-option -g status-left-length 48
tmux set-option -g status-right-length 70
tmux set-option -g status-left " #[fg=#8b6cff,bold]PI/HARNESS#[fg=#6f6a86] · CONTROL PLANE  #[fg=#c9c4e0]#[default]~/efka/engineering-system "
tmux set-option -g status-right " #(python3 \"$PANEL_PY\" topbar) "
tmux set-option -g window-status-format ""
tmux set-option -g window-status-current-format ""
tmux set-option -g pane-border-status top
tmux set-option -g pane-border-format " #[fg=#8b6cff,bold]#{pane_title}#[default] "
tmux set-option -g pane-border-style "fg=#322d45"
tmux set-option -g pane-active-border-style "fg=#8b6cff"
tmux set-option -g history-limit 50000

# 3) top area (becomes centre + left + right)
TOP_ID=$(tmux split-window -v -b -t "$METRICS_ID" -P -F '#{pane_id}' -c "$HOME" "$(loop workspace 45)")

# 4) left column
LEFT_ID=$(tmux split-window -hb -t "$TOP_ID" -l 34 -P -F '#{pane_id}' -c "$HOME" "$(loop workspace 45)")

# 5) right column, then split it: INFRA over CHAT
RIGHT_ID=$(tmux split-window -h -t "$TOP_ID" -l 42 -P -F '#{pane_id}' -c "$HOME" "$(loop infra 25)")
SESSIONS_ID=$(tmux split-window -v -t "$RIGHT_ID" -l 50% -P -F '#{pane_id}' -c "$HOME" "$(loop sessions 60)")

# 6) centre = pi
tmux respawn-pane -k -t "$TOP_ID" -c "$HOME" "pi"

# 7) titles + sizes
tmux select-pane -t "$LEFT_ID" -T "WORKSPACE"
tmux select-pane -t "$TOP_ID" -T "LIVE EXECUTION · pi"
tmux select-pane -t "$RIGHT_ID" -T "INFRA SUPPORT"
tmux select-pane -t "$SESSIONS_ID" -T "CHAT / SESSIONS"
tmux select-pane -t "$METRICS_ID" -T "METRICS"
tmux resize-pane -t "$METRICS_ID" -y 3
tmux select-pane -t "$TOP_ID"

exec tmux attach -t "$SESSION"
