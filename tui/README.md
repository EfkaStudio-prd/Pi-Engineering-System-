# EES terminal layout

Referensi: `pi-harness-tui.html` (isi) + `pi-harness-tui ref.pdf` (pembagian).

## Pembagian panel

```
┌ PI/HARNESS · CONTROL PLANE ───────────────────────────── gate · sandbox · jam ┐  ← tmux status line
├ WORKSPACE (34) ┬ LIVE EXECUTION · pi (sisa) ┬ INFRA SUPPORT (42) ┤
│ tree agent /   │ sesi pi yang sebenarnya    ├ CHAT / SESSIONS   ┤
│ skills/memory  │                             │ 10 sesi terakhir   │
│ /mcp           │                             │                    │
├───────────────┴─────────────────────────────┴────────────────────┤
│ METRICS — LOAD · RAM · DISK · GW · GATE · LOCAL INDEX READY (3)   │  ← pane bawah, lebar penuh
└───────────────────────────────────────────────────────────────────┘
```

## Jalankan

```bash
"/mnt/c/Efka Engineering System/tui/launch.sh"
# atau alias: ees-tui
```

Panel non-pi berjalan sebagai loop `panel.py <nama>` tiap 6–30 detik.
Semua angka berasal dari data nyata (`free`, `df`, `/api/health`, `logs/verify-*.json`,
`~/.pi/agent/sessions`) — tidak ada nilai mock.

| Panel | Sumber | Interval |
|---|---|---|
| `workspace` | `pi --version`, MCP `mcp.json`, jumlah skill, status vault | 20s |
| `infra` | 9router health, podman alpine, yara, receipt gate terakhir | 12s |
| `sessions` | `~/.pi/agent/sessions/**/*.jsonl` (mtime + umur) | 30s |
| `metrics` | `/proc/loadavg`, `free`, `df`, latency health, gate | 6s |
| `topbar` | sama dengan `metrics` versi chip untuk status line | tiap render |

## Keluar

`Ctrl-b` lalu `d` (detach). Sesi tmux bernama `ees` tetap hidup; `launch.sh` attach ulang.
Bunuh: `tmux kill-session -t ees`.
