#!/usr/bin/env python3
"""Generate the Pi Engineering System architecture diagram (n8n-style nodes).

Output: /mnt/c/Users/Pongo/Desktop/pi-system-diagram.png via headless Chromium.
Deterministic: every node/edge is declared below, no layout solver.
"""
import html
import pathlib
import subprocess
import sys

W, H = 2600, 1512
CHROME = "/home/efka/.cache/ms-playwright/chromium-1259/chrome-linux64/chrome"
OUT_HTML = pathlib.Path("/tmp/pi-diagram.html")
OUT_PNG = pathlib.Path("/mnt/c/Users/Pongo/Desktop/pi-system-diagram.png")

INK = "#23222b"
MUTED = "#6b6a７a".replace("７", "7")
PAPER = "#f6f6f8"
EDGE = "#8f8fa3"
ACCENTS = {
    "kontrak": "#6b5bd2",
    "konteks": "#2f8f83",
    "eksekusi": "#b8452a",
    "batas": "#2f6fb8",
    "gerbang": "#a8761f",
    "bukti": "#4a4a55",
}
NODE_W, NODE_H = 252, 80


def esc(s):
    return html.escape(str(s), quote=True)


class Diagram:
    def __init__(self):
        self.parts = []
        self.nodes = {}

    def zone(self, x, y, w, h, label, accent):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="#ffffff" '
            f'fill-opacity="0.62" stroke="{accent}" stroke-opacity="0.30" stroke-width="1.4" '
            f'stroke-dasharray="7,5"/>'
        )
        chip_w = 14 + len(label) * 9.7
        # opaque mask first so the dashed boundary never runs through the label text
        self.parts.append(
            f'<rect x="{x + 14}" y="{y - 15}" width="{chip_w + 8:.0f}" height="30" rx="8" fill="{PAPER}"/>'
        )
        self.parts.append(
            f'<rect x="{x + 18}" y="{y - 12}" width="{chip_w:.0f}" height="24" rx="6" '
            f'fill="{accent}" fill-opacity="0.13"/>'
        )
        self.parts.append(
            f'<text x="{x + 26}" y="{y + 5}" font-size="13" font-weight="700" fill="{accent}" '
            f'letter-spacing="0.6">{esc(label)}</text>'
        )

    def node(self, nid, x, y, title, sub, cat, kind="node"):
        accent = ACCENTS[cat]
        w, h = NODE_W, NODE_H
        self.nodes[nid] = (x, y, w, h, cat)
        # shadow + body
        self.parts.append(
            f'<rect x="{x + 2}" y="{y + 3}" width="{w}" height="{h}" rx="12" fill="{INK}" opacity="0.07"/>'
        )
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" stroke="#d8d8e2" stroke-width="1.2"/>'
        )
        # n8n left icon rail
        self.parts.append(
            f'<path d="M {x} {y + 12} a 12 12 0 0 1 12 -12 h 14 v {h} h -14 a 12 12 0 0 1 -12 -12 z" fill="{accent}"/>'
        )
        glyph = {"kontrak": "◆", "konteks": "▣", "eksekusi": "▶", "batas": "⛨", "gerbang": "✓", "bukti": "▤"}[cat]
        self.parts.append(
            f'<text x="{x + 13}" y="{y + h / 2 + 7}" font-size="19" fill="#ffffff" '
            f'text-anchor="middle">{glyph}</text>'
        )
        self.parts.append(
            f'<text x="{x + 36}" y="{y + 32}" font-size="15.5" font-weight="700" fill="{INK}">{esc(title)}</text>'
        )
        # wrap subtitle at ~30 chars
        words, lines, cur = str(sub).split(), [], ""
        for wd in words:
            if len(cur) + len(wd) + 1 > 27:
                lines.append(cur)
                cur = wd
            else:
                cur = f"{cur} {wd}".strip()
        if cur:
            lines.append(cur)
        for i, ln in enumerate(lines[:2]):
            self.parts.append(
                f'<text x="{x + 36}" y="{y + 52 + i * 15}" font-size="11.5" fill="{MUTED}">{esc(ln)}</text>'
            )
        # ports
        for px in (x, x + w):
            self.parts.append(
                f'<circle cx="{px}" cy="{y + h / 2}" r="5" fill="#ffffff" stroke="{accent}" stroke-width="2"/>'
            )

    def route(self, pts, label="", label_at=None):
        """Explicit orthogonal polyline with rounded corners; pts = [(x,y), ...]."""
        d = f"M {pts[0][0]},{pts[0][1]}"
        for i in range(1, len(pts) - 1):
            x0, y0 = pts[i - 1]
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            r = 10
            # shorten incoming and outgoing segments by r, join with a quadratic
            ix = x1 - r if x1 > x0 else (x1 + r if x1 < x0 else x1)
            iy = y1 - r if y1 > y0 else (y1 + r if y1 < y0 else y1)
            ox = x1 + r if x2 > x1 else (x1 - r if x2 < x1 else x1)
            oy = y1 + r if y2 > y1 else (y1 - r if y2 < y1 else y1)
            d += f" L {ix},{iy} Q {x1},{y1} {ox},{oy}"
        d += f" L {pts[-1][0]},{pts[-1][1]}"
        self.parts.append(
            f'<path d="{d}" fill="none" stroke="{EDGE}" stroke-width="1.7" marker-end="url(#arrow)"/>'
        )
        if label:
            lx, ly = label_at if label_at else (pts[len(pts) // 2][0] + 10, pts[len(pts) // 2][1] - 8)
            self.parts.append(
                f'<text x="{lx}" y="{ly}" font-size="11.5" fill="{ACCENTS["kontrak"]}" font-weight="700" '
                f'font-style="italic">{esc(label)}</text>'
            )

    def edge(self, a, b, side="v", label="", dashed=False, hop=False):
        ax, ay, aw, ah, _ = self.nodes[a]
        bx, by, bw, bh, _ = self.nodes[b]
        dash = ' stroke-dasharray="5,4"' if dashed else ""
        if side == "v":  # a bottom -> b top
            x1, y1 = ax + aw / 2, ay + ah
            x2, y2 = bx + bw / 2, by
            mid = (y1 + y2) / 2
            d = f"M {x1},{y1} V {mid - 8} Q {x1},{mid} {x1 + 8 if x2 > x1 else x1 - 8},{mid} H {x2 - 8 if x2 > x1 else x2 + 8} Q {x2},{mid} {x2},{mid + 8} V {y2}"
        elif side == "h":  # a right -> b left
            x1, y1 = ax + aw, ay + ah / 2
            x2, y2 = bx, by + bh / 2
            mid = (x1 + x2) / 2
            d = f"M {x1},{y1} H {mid - 8} Q {mid},{y1} {mid},{y1 + 8 if y2 > y1 else y1 - 8} V {y2 - 8 if y2 > y1 else y2 + 8} Q {mid},{y2} {mid + 8},{y2} H {x2}"
        else:  # a bottom -> b right (elbow up into side)
            x1, y1 = ax + aw / 2, ay + ah
            x2, y2 = bx + bw, by + bh / 2
            d = f"M {x1},{y1} V {y1 + 22} Q {x1},{y1 + 30} {x1 + 8},{y1 + 30} H {x2 + 26} Q {x2 + 34},{y1 + 30} {x2 + 34},{y1 + 22} V {y2 + 10} Q {x2 + 34},{y2} {x2 + 26},{y2} H {x2}"
            if y2 < y1:
                d = f"M {x1},{y1} V {y1 + 22} Q {x1},{y1 + 30} {x1 + 8},{y1 + 30} H {x2 + 26} Q {x2 + 34},{y1 + 30} {x2 + 34},{y1 + 38}"
        self.parts.append(
            f'<path d="{d}" fill="none" stroke="{EDGE}" stroke-width="1.7"{dash} marker-end="url(#arrow)"/>'
        )
        if label:
            lx = (x1 + x2) / 2 if side == "h" else x1 + 14
            ly = y1 - 12 if side == "h" else (y1 + y2) / 2 - 8
            self.parts.append(
                f'<text x="{lx:.0f}" y="{ly:.0f}" font-size="11" fill="{MUTED}" font-style="italic" '
                f'text-anchor="{"middle" if side == "h" else "start"}">{esc(label)}</text>'
            )


def build():
    d = Diagram()
    # ---------- defs / canvas ----------
    head = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <pattern id="dots" width="26" height="26" patternUnits="userSpaceOnUse">
    <circle cx="1.4" cy="1.4" r="1.4" fill="#c9c9d6" opacity="0.55"/>
  </pattern>
  <marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{EDGE}"/>
  </marker>
</defs>
<rect width="{W}" height="{H}" fill="{PAPER}"/>
<rect width="{W}" height="{H}" fill="url(#dots)"/>
'''

    # ---------- header ----------
    body = [head]
    body.append('<rect x="0" y="0" width="2600" height="188" fill="#ffffff"/>')
    body.append(f'<rect x="0" y="185" width="2600" height="3" fill="{ACCENTS["eksekusi"]}"/>')
    body.append(
        f'<text x="72" y="92" font-size="58" font-weight="800" fill="{INK}" letter-spacing="-1.2">'
        f'Pi Engineering System</text>'
    )
    body.append(
        f'<text x="74" y="136" font-size="20" fill="{MUTED}">'
        f'Lapisan kontrol engineering: satu harness (pi) · 6 kategori · 5 gerbang · bukti di setiap langkah</text>'
    )
    chips = [
        ("EES 2.4.0", ACCENTS["kontrak"]),
        ("pi 1.12.0", ACCENTS["eksekusi"]),
        ("gate 7/7 PASS", ACCENTS["gerbang"]),
        ("repo private · CI hijau", ACCENTS["bukti"]),
    ]
    cx = 2010
    for txt, col in chips:
        wch = 14 + len(txt) * 8.6
        body.append(
            f'<rect x="{cx - wch}" y="46" width="{wch:.0f}" height="34" rx="17" fill="{col}" fill-opacity="0.12" '
            f'stroke="{col}" stroke-opacity="0.35"/>'
        )
        body.append(
            f'<text x="{cx - wch / 2:.0f}" y="68" font-size="13.5" font-weight="700" fill="{col}" '
            f'text-anchor="middle">{esc(txt)}</text>'
        )
        cx -= wch + 12
    d.parts = body

    # ---------- ZONA 1: masuk & kontrak ----------
    d.zone(60, 236, 1420, 196, "1 · MASUK & KONTRAK", ACCENTS["kontrak"])
    d.node("dwi", 96, 292, "Dwi — Approval Gate", "manusia yang ACC: install, deploy, secret, push", "kontrak")
    d.node("brief", 400, 292, "Brief / Tugas", "masalah, ruang lingkup, non-goal", "kontrak")
    d.node("contract", 704, 292, "TASK_CONTRACT", "goal · scope · acceptance · stop_condition", "kontrak")
    d.node("admit", 1008, 292, "admit-task (G0)", "menolak kontrak lemah → BLOCKED", "kontrak")

    # ---------- ZONA 2: konteks & memori ----------
    d.zone(60, 490, 2480, 200, "2 · KONTEKS & MEMORI", ACCENTS["konteks"])
    d.node("agents", 96, 546, "AGENTS.md", "aturan global + docs/ kontrak kerja", "konteks")
    d.node("state", 400, 546, "STATE.md", "satu sumber status lintas sesi", "konteks")
    d.node("skills", 704, 546, "Skills", "ees-* (G0–G8) · RE · craft · 48 aktif", "konteks")
    d.node("plugins", 1008, 546, "Plugins & MCP", "rea 7.2 · jadx · context7 · skills", "konteks")
    d.node("memory", 1312, 546, "Memori", "Vault Obsidian · task-log harian · handoff", "konteks")
    d.node("context", 1616, 546, "Konteks Engineering", "katalog model di file · tool subset slim", "konteks")

    # ---------- ZONA 3: eksekusi ----------
    d.zone(60, 744, 1780, 204, "3 · EKSEKUSI (PI 1.12 — satu-satunya harness di WSL)", ACCENTS["eksekusi"])
    d.node("pi", 96, 800, "pi agent", "orchestrator WSL · sesi + tool call", "eksekusi")
    d.node("tools", 400, 800, "Tools", "read · write · edit · bash · grep · code_overview", "eksekusi")
    d.node("dap", 704, 800, "DAP debugger", "breakpoint · stack · vars · eval (debugpy)", "eksekusi")
    d.node("lsp", 1008, 800, "LSP", "symbols · refs · diagnostics · rename", "eksekusi")
    d.node("gateway", 1312, 800, "9Router :20128", "196 model · 8 combo peran · 1 endpoint", "eksekusi")

    # ---------- ZONA 4: batas & keamanan ----------
    d.zone(1900, 744, 640, 268, "4 · BATAS & KEAMANAN", ACCENTS["batas"])
    d.node("sandbox", 1944, 800, "Podman sandbox", "nonet · read-only · non-root · limit", "batas")
    d.node("guards", 1930, 890, "Guardrails + execpolicy", "guard-bash · protect-files · rules", "batas")

    # ---------- ZONA 5: gerbang ----------
    d.zone(60, 998, 2480, 200, "5 · GERBANG EES (verify-all — satu pintu, fail-closed)", ACCENTS["gerbang"])
    gates = [
        ("g1", "G1 · doctor", "toolchain · agen · MCP · repo"),
        ("g2", "G2 · secrets", "pola kredensial file + isi"),
        ("g3", "G3 · gitleaks", "seluruh history git"),
        ("g4", "G4 · yara + sandbox", "YARA 4.5.4 · image ter-pin"),
        ("g5", "G5 · adapters", "9router health/models · integrasi"),
    ]
    gx = 96
    for gid, t, s in gates:
        d.node(gid, gx, 1054, t, s, "gerbang")
        gx += 500

    # ---------- ZONA 6: bukti ----------
    d.zone(60, 1252, 1420, 200, "6 · BUKTI & PUBLIKASI", ACCENTS["bukti"])
    d.node("receipt", 96, 1308, "Evidence receipt", "logs/verify-*.json · retensi 60 run", "bukti")
    d.node("gate_log", 400, 1308, "daily-gate GREEN", "gateway · disk · vault · arsip", "bukti")
    d.node("twolog", 704, 1308, "Task-log Vault", "log harian berstatus + skor bukti", "bukti")
    d.node("github", 1008, 1308, "GitHub (private)", "CI hijau · tag baseline · PR review", "bukti")

    # ---------- telemetry / score panel ----------
    d.zone(1520, 1252, 1020, 200, "SKOR & BUKTI (2026-12-28)", ACCENTS["bukti"])
    body_y = 1318
    rows = [
        ("Gate & verifikasi", "100", ACCENTS["gerbang"]),
        ("Keamanan", "98", ACCENTS["batas"]),
        ("RE toolchain", "99", ACCENTS["eksekusi"]),
        ("Konteks & memori", "98", ACCENTS["konteks"]),
        ("Resiliensi", "99", ACCENTS["bukti"]),
    ]
    for i, (label, val, col) in enumerate(rows):
        yy = body_y + i * 26
        d.parts.append(f'<text x="1560" y="{yy}" font-size="13.5" fill="{INK}">{esc(label)}</text>')
        d.parts.append(f'<rect x="1760" y="{yy - 10}" width="600" height="9" rx="4.5" fill="{col}" fill-opacity="0.15"/>')
        d.parts.append(
            f'<rect x="1760" y="{yy - 10}" width="{600 * int(val) / 100:.0f}" height="9" rx="4.5" fill="{col}"/>'
        )
        d.parts.append(f'<text x="2390" y="{yy}" font-size="13" font-weight="700" fill="{col}">{val}</text>')

    # ---------- edges ----------
    d.edge("dwi", "brief", "h")
    d.edge("brief", "contract", "h")
    d.edge("contract", "admit", "h")
    d.route([(1134, 372), (1134, 460), (44, 460), (44, 880), (96, 880)],
            label="ADMIT / BLOCKED", label_at=(52, 672))
    d.edge("agents", "pi", "v")
    d.edge("state", "pi", "v")
    d.edge("skills", "pi", "v")
    d.edge("plugins", "pi", "v")
    d.edge("memory", "pi", "v")
    d.edge("context", "pi", "v")
    d.edge("pi", "tools", "h")
    d.edge("tools", "dap", "h")
    d.edge("dap", "lsp", "h")
    d.edge("lsp", "gateway", "h", "model")
    d.edge("tools", "sandbox", "v")
    d.edge("sandbox", "guards", "v")
    d.edge("pi", "g1", "v", "output")
    d.edge("g1", "g2", "h")
    d.edge("g2", "g3", "h")
    d.edge("g3", "g4", "h")
    d.edge("g4", "g5", "h")
    d.edge("g5", "receipt", "v", "PASS/FAIL")
    d.edge("receipt", "gate_log", "h")
    d.edge("gate_log", "twolog", "h")
    d.edge("twolog", "github", "h")

    # ---------- footer ----------
    d.parts.append(
        f'<text x="72" y="1482" font-size="12.5" fill="{MUTED}">'
        f'Semua kotak = komponen nyata di repo · setiap panah = aliran nyata · status diambil dari run 2026-12-28, '
        f'bukan asumsi.</text>'
    )
    d.parts.append('</svg>')
    return "".join(d.parts)


svg = build()
OUT_HTML.write_text(
    f"<!doctype html><html><head><meta charset='utf-8'>"
    f"<style>html,body{{margin:0;padding:0;background:{PAPER};}}svg{{display:block}}</style>"
    f"</head><body>{svg}</body></html>",
    encoding="utf-8",
)
print("wrote", OUT_HTML, len(svg), "bytes")

cmd = [
    CHROME, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-sandbox",
    f"--screenshot={OUT_PNG}", f"--window-size={W},{H}",
    "--force-device-scale-factor=2", f"file://{OUT_HTML}",
]
r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
print("chrome exit:", r.returncode)
if r.returncode != 0:
    print(r.stderr[-1500:])
    sys.exit(1)
print("png:", OUT_PNG, OUT_PNG.stat().st_size // 1024, "KB" if OUT_PNG.exists() else "MISSING")
