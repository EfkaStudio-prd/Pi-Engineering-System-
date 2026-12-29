/**
 * ees-modes.ts — engineering modes + automatic session memory + continuation.
 *
 * Commands
 *   /mode re-sd   Reverse Engineering & Software Development: adds the jadx MCP server,
 *                 keeps the RE/SD tool set active, records the mode in the vault.
 *   /mode fab     Fabrikasi & Manufaktur (CAD/CAM, 3D, drawing): loads the DWI fab
 *                 skills at runtime via resources_discover, registers the text-to-cad
 *                 `cad` MCP server, and records the mode in the vault.
 *   /mode off     Default (no extra MCP, nothing recorded).
 *   /continue     Start a replacement session seeded with the handoff of the current task.
 *
 * Automatic memory
 *   session_shutdown (quit) -> appends a session record to the Obsidian vault so a later
 *   agent does not repeat finished work.
 *   session_compact         -> retitles the session "↳ lanjutan: <name>" and writes a
 *   handoff file the /continue command reads.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const VAULT = "/mnt/c/Users/Pongo/Documents/Efka PRD";
const SYS_DIR = join(VAULT, "System");
const MODE_FILE = join(SYS_DIR, "active-mode.json");
const HANDOFF_FILE = join(SYS_DIR, "handoff.json");
const TASKS_DIR = join(VAULT, "Tasks");

const JADX_JAR = "/home/efka/.local/opt/rea/jadx-headless-mcp-0.8.0-all.jar";
const JAVA = "/home/efka/.local/bin/java";
const CAD_BIN = "/home/efka/.local/bin/cad";
const FAB_SKILLS_DIR = "/home/efka/.pi/agent/fab-skills";
const FAB_SKILL_NAMES = [
	"dwi-fab-default",
	"fabrication-cad-workflow",
	"fabrication-design-package",
	"compact-dimensional-drawing",
];
const FAB_BUNDLE = "/home/efka/Fabrication-Bundle-Package";
const FAB_VENV = "/home/efka/.ees/fab-venv";

type Mode = "re-sd" | "fab" | "off";

function ensureDir(dir: string): void {
	try {
		if (!existsSync(dir)) mkdirSync(dir, { recursive: true });
	} catch {
		/* best effort */
	}
}

function readJson<T>(path: string, fallback: T): T {
	try {
		return JSON.parse(readFileSync(path, "utf-8")) as T;
	} catch {
		return fallback;
	}
}

function writeJson(path: string, value: unknown): void {
	try {
		ensureDir(SYS_DIR);
		writeFileSync(path, JSON.stringify(value, null, 1), "utf-8");
	} catch {
		/* best effort */
	}
}

function today(): string {
	return new Date().toISOString().slice(0, 10);
}

function tailText(text: string, max = 240): string {
	const flat = text.replace(/\s+/g, " ").trim();
	return flat.length > max ? `${flat.slice(0, max)}…` : flat;
}

function lastAssistantText(ctx: any): string {
	try {
		const entries = ctx.sessionManager.buildContextEntries();
		for (let i = entries.length - 1; i >= 0; i--) {
			const e = entries[i];
			const msg = e?.message ?? e;
			if (msg?.role === "assistant") {
				const content = msg.content;
				if (Array.isArray(content)) {
					const text = content
						.filter((c: any) => c?.type === "text")
						.map((c: any) => c.text)
						.join(" ");
					if (text) return text;
				} else if (typeof content === "string") {
					return content;
				}
			}
		}
	} catch {
		/* ignore */
	}
	return "";
}

export default function (pi: ExtensionAPI) {
	const mcpNames = (): string[] => {
		try {
			const servers = pi.getMcpServers?.() ?? [];
			return (Array.isArray(servers) ? servers : Object.keys(servers)).map((s: any) =>
				typeof s === "string" ? s : s?.name,
			);
		} catch {
			return [];
		}
	};

	const unregisterMcp = (name: string) => {
		try {
			pi.unregisterMcpServer?.(name);
		} catch {
			/* ignore */
		}
	};

	const registerJadx = () => {
		try {
			if (!existsSync(JADX_JAR)) return false;
			if (mcpNames().includes("jadx")) return true;
			pi.registerMcpServer("jadx", {
				type: "stdio",
				command: JAVA,
				args: ["-jar", JADX_JAR],
				timeout: 120000,
			});
			return true;
		} catch {
			return false;
		}
	};

	const registerCad = () => {
		try {
			if (!existsSync(CAD_BIN)) return false;
			if (mcpNames().includes("cad")) return true;
			pi.registerMcpServer("cad", {
				type: "stdio",
				command: CAD_BIN,
				args: ["mcp"],
				timeout: 120000,
			});
			return true;
		} catch {
			return false;
		}
	};

	const fabSkillPaths = (): string[] =>
		FAB_SKILL_NAMES.map((n) => join(FAB_SKILLS_DIR, n)).filter((p) => existsSync(join(p, "SKILL.md")));

	const applyMode = (mode: Mode, ctx?: any) => {
		writeJson(MODE_FILE, { mode, updatedAt: new Date().toISOString() });
		if (mode === "re-sd") {
			unregisterMcp("cad");
			const ok = registerJadx();
			ctx?.ui?.notify(
				`Mode RE-SD aktif: rea (mcp.json) + jadx ${ok ? "terdaftar" : "TIDAK tersedia (jar/java hilang)"}. ` +
					`Skill RE/SD sudah termuat dari ~/.pi/agent/skills.`,
				ok ? "info" : "warning",
			);
			return `Mode RE & SD aktif. MCP rea + jadx. Skill terkait: re-intake, reverse-engineer-anything, understand, software-factory, ponytail, ees-*.`;
		}
		if (mode === "fab") {
			const ok = registerCad();
			const skills = fabSkillPaths().length;
			const hasVenv = existsSync(join(FAB_VENV, "bin", "python"));
			const hasBundle = existsSync(FAB_BUNDLE);
			const good = ok && skills > 0 && hasBundle;
			ctx?.ui?.notify(
				`Mode Fabrikasi aktif: MCP cad ${ok ? "terdaftar" : "TIDAK tersedia"}, ${skills} skill fab dimuat, ` +
					`bundle ${hasBundle ? FAB_BUNDLE : "HILANG"}, venv ${hasVenv ? "ada" : "HILANG"}.`,
				good ? "info" : "warning",
			);
			return `Mode Fabrikasi & Manufaktur aktif. MCP text-to-cad (cad) + ${skills} skill fab (dwi-fab-default, fabrication-cad-workflow, fabrication-design-package, compact-dimensional-drawing). Bundle: ${FAB_BUNDLE}.`;
		}
		unregisterMcp("cad");
		unregisterMcp("jadx");
		ctx?.ui?.notify("Mode default. Tidak ada MCP tambahan.", "info");
		return "Mode default.";
	};

	pi.registerCommand("mode", {
		description: "Aktifkan mode: re-sd (Reverse Engineering & Software Development) | fab (Fabrikasi) | off",
		getArgumentCompletions: (prefix: string) =>
			["re-sd", "fab", "off"]
				.filter((m) => m.startsWith(prefix))
				.map((m) => ({ value: m, label: m })),
		handler: async (args, ctx) => {
			const mode = (args.trim() || "off") as Mode;
			if (!["re-sd", "fab", "off"].includes(mode)) {
				ctx.ui.notify(`Mode tidak dikenal: ${mode}. Pakai re-sd | fab | off`, "error");
				return;
			}
			writeJson(MODE_FILE, { mode, updatedAt: new Date().toISOString() });
			try {
				await ctx.reload();
				return;
			} catch {
				const msg = applyMode(mode, ctx);
				pi.sendMessage({ customType: "ees-mode", content: msg, display: true });
			}
		},
	});

	pi.on("resources_discover", async () => {
		const state = readJson<{ mode?: Mode }>(MODE_FILE, {});
		if (state?.mode !== "fab") return {};
		const skillPaths = fabSkillPaths();
		return skillPaths.length ? { skillPaths } : {};
	});

	pi.registerCommand("continue", {
		description: "Mulai sesi baru sebagai lanjutan task ini (membawa handoff ringkas)",
		handler: async (_args, ctx) => {
			const handoff = readJson<any>(HANDOFF_FILE, null);
			const seed = handoff?.summary || lastAssistantText(ctx) || "(tidak ada ringkasan)";
			const title = handoff?.title || ctx.sessionManager.getSessionName() || "task";
			const parentSession = ctx.sessionManager.getSessionFile();
			const result = await ctx.newSession({
				parentSession,
				setup: async (sm: any) => {
					sm.appendMessage({
						role: "user",
						content: [
							{
								type: "text",
								text: `Lanjutan sesi sebelumnya: "${title}".\n\nHandoff:\n${seed}\n\nLanjutkan pekerjaan ini tanpa mengulang yang sudah selesai.`,
							},
						],
						timestamp: Date.now(),
					});
				},
				withSession: async (newCtx: any) => {
					try {
						pi.setSessionName(`↳ lanjutan: ${title}`);
					} catch {
						/* ignore */
					}
					await newCtx.sendUserMessage("Lanjutkan dari handoff di atas.");
				},
			});
			if (result?.cancelled) ctx.ui.notify("Sesi lanjutan dibatalkan.", "warning");
		},
	});

	pi.on("session_start", async (_event, ctx) => {
		const state = readJson<{ mode?: Mode }>(MODE_FILE, {});
		if (state?.mode && state.mode !== "off") {
			applyMode(state.mode, ctx);
		}
	});

	pi.on("session_compact", async (event: any, ctx: any) => {
		try {
			const prev = ctx.sessionManager.getSessionName?.() || "task";
			const title = `↳ lanjutan: ${prev}`;
			try {
				pi.setSessionName(title);
			} catch {
				/* ignore */
			}
			writeJson(HANDOFF_FILE, {
				title: prev,
				summary: tailText(lastAssistantText(ctx), 1200),
				reason: event?.reason ?? "threshold",
				ts: new Date().toISOString(),
				sessionFile: ctx.sessionManager.getSessionFile?.() ?? "",
			});
			ctx.ui.notify(`Konteks dipadatkan. Judul sesi: ${title}. Pakai /continue untuk mulai sesi lanjutan.`, "info");
		} catch {
			/* ignore */
		}
	});

	pi.on("session_shutdown", async (event: any, ctx: any) => {
		try {
			if (event?.reason !== "quit") return;
			const entries = ctx.sessionManager.getEntries?.() ?? [];
			const name = ctx.sessionManager.getSessionName?.() || "(tanpa nama)";
			const snippet = tailText(lastAssistantText(ctx), 240);
			const record = `
### ${new Date().toISOString()} - sesi selesai
- sesi: ${ctx.sessionManager.getSessionId?.() ?? "?"} | judul: ${name}
- entries: ${entries.length}
- ringkasan terakhir: ${snippet || "(kosong)"}
`;
			ensureDir(TASKS_DIR);
			const file = join(TASKS_DIR, `session-memory-${today()}.md`);
			const existing = existsSync(file) ? readFileSync(file, "utf-8") : `---\ntags: [task-log, memory]\ntype: daily-log\n---\n\n# Session memory ${today()}\n`;
			writeFileSync(file, existing + record, "utf-8");
		} catch {
			/* never block shutdown */
		}
	});
}
