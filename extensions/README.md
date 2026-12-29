# Pi Extensions (EES)

| File | Purpose |
|---|---|
| `ees-dap.ts` | DAP debugging tools for pi: `dap_start`, `dap_inspect`, `dap_control`, `dap_stop`, `/dap-selftest`. TCP + debugpy; one active session; binds 127.0.0.1. |
| `ees-modes.ts` | Engineering modes + auto memory: `/mode re-sd` (rea + jadx MCP), `/mode fab` (DWI fab skills via `resources_discover` + text-to-cad `cad` MCP), `/mode off`, `/continue`, compaction handoff and session shutdown memory. |

## Install
```bash
cp extensions/ees-dap.ts ~/.pi/agent/extensions/
cp extensions/ees-modes.ts ~/.pi/agent/extensions/
# adapter (debugpy) in a persistent venv:
python3 -m venv ~/.ees/dap-venv && ~/.ees/dap-venv/bin/pip install debugpy
```

### Fab mode (WSL)
`/mode fab` registers the `cad mcp` server (`/home/efka/.local/bin/cad`) and exposes the DWI fabrication skills from `/home/efka/.pi/agent/fab-skills/` only while fab is active. Canonical bundle: `/home/efka/Fabrication-Bundle-Package` (R1.1, git `EfkaStudio-prd/Fabrication-Bundle-Package`).
Tooling: `/home/efka/.ees/fab-venv` (shapely, ezdxf, cairosvg, openpyxl, pyogrio, geopandas, opencv, scipy); poppler utilities (`pdftoppm`, `pdftotext`, `pdffonts`) unpacked at `/home/efka/.local/opt/poppler` with wrappers in `/home/efka/.local/bin`. Setup steps: `FAB Mode Build.md` in the vault.

## Verify
`pi --print --no-session '/dap-selftest'` then read `/tmp/dap-selftest.log` — expect `SELFTEST: PASS`.

## Known DAP gotcha (fixed here)
debugpy defers the `attach`/`launch` **response** until `configurationDone`. Awaiting the attach
response deadlocks: fire it, set breakpoints, then `configurationDone`, then wait for `stopped`.
