# STATE — Efka Engineering System Hub

> Satu sumber status sesi-antar-sesi. Perbarui setiap kali gate berubah. (G8 / ees-memory)

## Status Terakhir (2026-12-27)

- **Versi:** EES 2.4.0 (tag baseline tertinggi: 2.4.0, belum di-tag `baseline-*`)
- **Gate `verify-all.ps1`:** OK=4 FAIL=1 (exit 1). FAIL = `adapter:9router-local`
  POST `/v1/responses` timeout 30s — health + models + module verifier PASS.
  Hang upstream transien; adapter kini retry 1x.
- **Gate `daily-gate.sh` (WSL):** GREEN.
- **Skor sistem (audit Codex 2026-12-27):** 87/100; evidence 96/100.

## Gap Terbuka

Tidak ada gap terbuka (2026-12-28). Tiga item terakhir ditutup:

| Item | Status |
|---|---|
| `yara-python` | **CLOSED** — 4.5.4 di WSL python3.12; wrapper Windows `scripts/yara-scan.ps1`; seksi `yara` di `verify-all` |
| 9Router 0.6.5 | **CLOSED** — `/api/version` reports `currentVersion 0.6.5`, `hasUpdate false` |
| Remote `9Router_Backup` | **CLOSED** — repo privat `EfkaStudio-prd/9Router_Backup`, push OK |

Sudah tertutup 2026-12-27: gitleaks 8.30.1 (Win+WSL, masuk gate), osv-scanner 2.8.1, rea-agents 7.2.0, rules `allow` ad-hoc bersih, tag `baseline-20261227`.

## Selesai

- 2026-12-27: katalog 196 model 9Router → Codex (`models-9router.json`), commit adapter probes, retry probe responses, STATE.md dibuat.
- 2026-12-24: EES 2.2.0–2.4.0 (execution boundary, admission control, Understand-Anything).


## Harness policy (2026-12-29)

- **WSL**: pi 1.12.0 saja (satu-satunya harness). Windows pi dihapus (337 MB -> `C:\Users\Pongo\_removed-pi-20261229`, PATH user entry dibersihkan).
- **Windows**: Codex CLI 0.180.0 saja. Skill Codex tetap di `C:\Users\Pongo\.agents\skills`.
- Warning pi Windows (jadx 0.7.1 hilang, rea path node lama, fff home-dir) tidak relevan lagi.

## Pi automation (2026-12-29)

- **Guardrail dialog** (`~/.pi/agent/extensions/efka-guardrails.ts`): deny -> pilih Allow in this section / Allow for this task / Auto allow / Deny. Allowlist di vault `System/guardrail-allowlist.json` (scope task|auto). Tanpa UI tetap block.
- **Modes**: `/mode re-sd` (rea + jadx MCP), `/mode fab` (kerangka; CAD belum dirakit), `/mode off`, `/continue` (sesi lanjutan dari handoff). State: `System/active-mode.json`, dipulihkan saat `session_start`.
- **Auto memory**: `session_shutdown(quit)` -> `Tasks/session-memory-YYYY-MM-DD.md`.
- **Auto compact**: settings.json `compaction{enabled, reserveTokens 16384, keepRecentTokens 20000}`; `session_compact` -> judul `↳ lanjutan: <nama>` + `System/handoff.json`.
- Detail: vault `Pi Agent Automation.md`.
