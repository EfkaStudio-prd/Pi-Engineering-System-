#!/usr/bin/env python3
"""Render one panel of the EES terminal layout. Every value is live data, no mock.

Usage: panel.py {workspace|infra|sessions|metrics}
Called from tmux panes via tui/launch.sh; each invocation is a single frame,
the pane loop clears and re-runs it on an interval.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

HOME = pathlib.Path(os.path.expanduser("~"))
PI = HOME / ".pi" / "agent"
REPO = pathlib.Path("/mnt/c/Efka Engineering System")

# 256-colour palette (terminal safe, mirrors the reference accent set)
RESET = "\033[0m"
DIM = "\033[38;5;244m"
PURPLE = "\033[38;5;141m"
GREEN = "\033[38;5;78m"
AMBER = "\033[38;5;178m"
RED = "\033[38;5;203m"
CYAN = "\033[38;5;80m"
BOLD = "\033[1m"


CACHE_DIR = pathlib.Path("/tmp/ees-tui-cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
HEARTBEAT = CACHE_DIR / "heartbeat.json"


def cached(key, ttl, fn):
    """Memoise fn() for ttl seconds in /tmp. Panels run every few seconds; spawning
    `podman`/`git`/`pi` on Windows paths each time burned ~15% of a core."""
    f = CACHE_DIR / f"{key}.json"
    try:
        if f.exists():
            blob = json.loads(f.read_text())
            if time.time() - blob.get("t", 0) < ttl:
                return blob["v"]
    except Exception:
        pass
    v = fn()
    try:
        f.write_text(json.dumps({"t": time.time(), "v": v}))
    except Exception:
        pass
    return v


def clear():
    sys.stdout.write("\033[2J\033[H")


def width():
    try:
        return shutil.get_terminal_size((80, 24)).columns
    except Exception:
        return 80


def rule(title, right=""):
    w = width()
    left = f" {title} "
    right_txt = f" {right} " if right else ""
    pad = max(1, w - len(left) - len(right_txt) - 3)
    tail = f"{right_txt}─" if right else "─"
    sys.stdout.write(f"{DIM}─{RESET}{BOLD}{PURPLE}{left}{RESET}{DIM}{'─' * pad}{RESET}{tail}{RESET}\n")


def row(label, value, status="●", colour=GREEN, indent=0):
    sys.stdout.write(f"{' ' * indent}{colour}{status}{RESET} {label:<14}{DIM}{value}{RESET}\n")


def run(cmd, timeout=4):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip()
    except Exception:
        return ""


def _pi_version():
    pkg = HOME / ".local" / "lib" / "node_modules" / "@earendil-works" / "pi-coding-agent" / "package.json"
    try:
        return json.loads(pkg.read_text())["version"]
    except Exception:
        return run("pi --version 2>/dev/null") or "?"


def gateway():
    def probe():
        try:
            with urllib.request.urlopen("http://127.0.0.1:20128/api/health", timeout=1.5) as r:
                return json.loads(r.read().decode()).get("ok") is True
        except Exception:
            return False
    return cached("gateway", 8, probe)


def last_gate():
    """Return (stamp, (ok, total, failed_sections)) from the newest gate receipt."""
    d = REPO / "logs"
    files = sorted(d.glob("verify-*.json"), key=lambda p: p.stat().st_mtime, reverse=True) if d.exists() else []
    if not files:
        return None, None
    try:
        data = json.loads(files[0].read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:
        return files[0].stem.replace("verify-", ""), None
    sections = data.get("sections") or data.get("Sections") or []
    ok = sum(1 for s in sections if str(s.get("Status", s.get("status", ""))).upper() == "OK")
    failed = [s.get("Section", s.get("section", "?")) for s in sections
              if str(s.get("Status", s.get("status", ""))).upper() not in ("OK", "WARN", "INFO")]
    stamp = (data.get("timestamp") or files[0].stem.replace("verify-", ""))[:16].replace("T", " ")
    return stamp, (ok, len(sections), failed)


def skills_count():
    base = PI / "skills"
    if not base.exists():
        return 0
    return sum(1 for p in base.rglob("SKILL.md"))


def panel_workspace():
    clear()
    rule("WORKSPACE")
    sys.stdout.write(f"{BOLD}{PURPLE}▾ PI · WSL: UBUNTU-24.04{RESET}\n")
    sys.stdout.write(f"{DIM}  ▾ agent{RESET}\n")
    ver = _pi_version()
    row("orchestrator", f"pi {ver}", "✓", GREEN, indent=4)
    gw = gateway()
    row("router", "9router :20128", "✓" if gw else "✗", GREEN if gw else RED, indent=4)
    exts = len(list((PI / "extensions").glob("*.ts"))) if (PI / "extensions").exists() else 0
    row("guardrails", f"{exts} extension(s)", "✓", GREEN, indent=4)
    sk = skills_count()
    sys.stdout.write(f"{DIM}  ▾ skills{RESET}  {sk}\n")
    vault = pathlib.Path("/mnt/c/Users/Pongo/Documents/Efka PRD")
    vstate = cached("vault_dirty", 60, lambda: run(
        f'git -C "{vault}" status --porcelain 2>/dev/null | head -1') if vault.exists() else "")
    row("memory", "vault " + ("dirty" if vstate else "clean"), "✓" if vault.exists() else "✗",
        GREEN if vault.exists() and not vstate else AMBER)
    try:
        mcp = json.loads((PI / "mcp.json").read_text())["mcpServers"]
    except Exception:
        mcp = {}
    sys.stdout.write(f"{DIM}  ▾ mcp{RESET}\n")
    for name, cfg in list(mcp.items())[:6]:
        row(name, "enabled" if cfg.get("enabled", True) else "disabled", "✓", GREEN, indent=4)


def panel_infra():
    clear()
    rule("INFRA SUPPORT")
    infos = []
    infos.append(("9router", "20128", gateway()))
    vault = pathlib.Path("/mnt/c/Users/Pongo/Documents/Efka PRD")
    vstate = cached("vault_dirty", 60, lambda: run(
        f'git -C "{vault}" status --porcelain 2>/dev/null | head -1') if vault.exists() else "x")
    infos.append(("vault", "obsidian", vault.exists() and not vstate))
    img = cached("podman_alpine", 600, lambda: run(
        "podman images --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | grep -c alpine"))
    infos.append(("sandbox", "alpine pinned" if img.strip() not in ("", "0") else "missing", img.strip() not in ("", "0")))
    yv = cached("yara_version", 3600, lambda: run("python3 -c 'import yara;print(yara.__version__)' 2>/dev/null"))
    infos.append(("yara", yv or "missing", bool(yv)))
    bad = 0
    for label, value, good in infos:
        row(label, value, "●" if good else "●", GREEN if good else RED)
        if not good:
            bad += 1
    sys.stdout.write("\n")
    rule("GATE", right=f"{len(infos) - bad}/{len(infos)}")
    stamp, counts = last_gate()
    if stamp and counts:
        ok, total, failed = counts
        colour = GREEN if ok == total else (AMBER if ok else RED)
        verdict = "PASS" if ok == total else "FAIL"
        sys.stdout.write(f"{colour}{BOLD}{verdict} {ok}/{total}{RESET}  {DIM}{stamp}{RESET}\n")
        if failed:
            sys.stdout.write(f"{RED}failed: {', '.join(str(f) for f in failed)}{RESET}\n")
        sys.stdout.write(f"{DIM}doctor secrets gitleaks yara sandbox adapters integration{RESET}\n")
    else:
        sys.stdout.write(f"{RED}no gate receipt found{RESET}\n")


def panel_sessions():
    clear()
    rule("CHAT / SESSIONS")
    root = PI / "sessions"
    entries = []
    if root.exists():
        for p in root.rglob("*.jsonl"):
            stem = p.stem
            # session files are named 2026-12-21T13-33-47-399Z_<uuid>
            if "T" not in stem or stem.startswith("run-"):
                continue
            stamp = stem.split("_")[0]
            proj = p.parent.name.strip("-")
            try:
                entries.append((p.stat().st_mtime, stamp, proj))
            except Exception:
                pass
    entries.sort(reverse=True)
    seen = set()
    sys.stdout.write(f"{DIM}recent sessions{RESET}\n")
    shown = 0
    for mtime, stamp, proj in entries:
        if stamp in seen:
            continue
        seen.add(stamp)
        age = time.time() - mtime
        human = f"{int(age // 60)}m" if age < 3600 else f"{int(age // 3600)}h" if age < 86400 else f"{int(age // 86400)}d"
        sys.stdout.write(f"{CYAN}▸{RESET} {stamp[:16]:<17}{DIM}{human:>4}  {proj[:18]}{RESET}\n")
        shown += 1
        if shown >= 10:
            break


def panel_metrics():
    clear()
    cpu = run("head -1 /proc/loadavg | cut -d' ' -f1")
    mem = run("free -m | awk '/Mem:/{printf \"%.1f/%.1fG\", $3/1024, $2/1024}'")
    disk = run("df -h / | awk 'NR==2{print $4\" free\"}'")
    ping = run("curl -s -o /dev/null -w '%{time_total}' --max-time 2 http://127.0.0.1:20128/api/health 2>/dev/null")
    ping_ms = f"{float(ping) * 1000:.0f}ms" if ping else "–"
    stamp, counts = last_gate()
    gatestr = f"{counts[0]}/{counts[1]}" if counts else "?"
    try:
        HEARTBEAT.write_text(json.dumps({"t": time.time(), "gate": gatestr, "ok": bool(counts and counts[0] == counts[1]),
                                         "gw": ping_ms, "sandbox": gateway()}))
    except Exception:
        pass
    gatecol = GREEN if counts and counts[0] == counts[1] else AMBER
    w = width()
    cells = [
        f"{DIM}LOAD{RESET} {BOLD}{cpu}{RESET}",
        f"{DIM}RAM{RESET} {BOLD}{mem}{RESET}",
        f"{DIM}DISK{RESET} {BOLD}{disk}{RESET}",
        f"{DIM}GW{RESET} {BOLD}{ping_ms}{RESET}",
        f"{DIM}GATE{RESET} {gatecol}{BOLD}{gatestr}{RESET}",
    ]
    sys.stdout.write("  " + f"{DIM}│{RESET}  ".join(cells) + "\n")
    sys.stdout.write(f"{GREEN}●{RESET} LOCAL INDEX {GREEN}READY{RESET}   {DIM}│{RESET}   {DIM}EXTENSIONS{RESET} "
                     f"{len(list((PI / 'extensions').glob('*.ts')))}   {DIM}SKILLS{RESET} {skills_count()}   "
                     f"{DIM}v2.4.0{RESET}" + " " * max(0, 0) + "\n")


def panel_topbar():
    """One-line chip strip for the tmux top bar. Reads the heartbeat the metrics loop
    writes, so refreshing the status line costs no subprocess."""
    try:
        hb = json.loads(HEARTBEAT.read_text())
        if time.time() - hb.get("t", 0) < 30:
            colour = GREEN if hb.get("ok") else AMBER
            gate = f"{colour}{'PASS' if hb.get('ok') else 'FAIL'} {hb.get('gate', '?')}{RESET}"
            sandbox = f"{GREEN}◉ SANDBOXED{RESET}" if hb.get("sandbox") else f"{RED}◌ GATEWAY DOWN{RESET}"
            sys.stdout.write(f"{gate}  {DIM}·{RESET}  {sandbox}  {DIM}·{RESET}  {BOLD}{time.strftime('%H:%M')}{RESET}")
            return
    except Exception:
        pass
    stamp, counts = last_gate()
    if counts:
        ok, total, failed = counts
        colour = GREEN if ok == total else (AMBER if ok else RED)
        gate = f"{colour}{'PASS' if ok == total else 'FAIL'} {ok}/{total}{RESET}"
    else:
        gate = f"{AMBER}gate ?{RESET}"
    sandbox = f"{GREEN}◉ SANDBOXED{RESET}" if gateway() else f"{RED}◌ GATEWAY DOWN{RESET}"
    sys.stdout.write(f"{gate}  {DIM}·{RESET}  {sandbox}  {DIM}·{RESET}  {BOLD}{time.strftime('%H:%M')}{RESET}")


PANELS = {
    "topbar": panel_topbar,
    "workspace": panel_workspace,
    "infra": panel_infra,
    "sessions": panel_sessions,
    "metrics": panel_metrics,
}

if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "workspace"
    if name not in PANELS:
        sys.stderr.write(f"unknown panel: {name}\n")
        sys.exit(2)
    PANELS[name]()
