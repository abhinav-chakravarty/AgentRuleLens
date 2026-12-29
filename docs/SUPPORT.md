# Inventory scope

| Target | Recognized repository paths | Resolution |
| --- | --- | --- |
| Codex | `AGENTS.md`, `AGENTS.override.md`, root `.codex/config.toml` | Project-local default-name explain and diff only; config not applied |
| GitHub Copilot | `AGENTS.md`, `.github/copilot-instructions.md`, `.github/instructions/**/*.instructions.md` | VS Code repo-local file explain and diff: project rules, ancestor AGENTS.md, common applyTo globs |
| Claude Code | `CLAUDE.md`, `.claude/rules/**/*.md`, `.claude/settings[.local].json` | Inventory only; no imports or activation evaluation |
| Gemini CLI | `GEMINI.md`, `.gemini/settings.json` | Inventory only; no custom context names |
| Cursor | `AGENTS.md`, `.cursor/rules/**/*.{md,mdc}`, root legacy `.cursorrules` | Inventory only; no glob/frontmatter evaluation |
| OpenCode | `AGENTS.md`, root `opencode.json` and `opencode.jsonc` | Inventory only; no imports or JSONC validation |
| Ollama | `Modelfile` | Runtime config inventory only |

Directory patterns describe file discovery, not behavior for all versions or
surfaces. Unlisted patterns are not checked. No user home directories are
inspected. See the [Codex project instruction guide](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
for the behavior modeled by the CLI.

Copilot resolution targets a repository-root VS Code session. It models case-sensitive `*`, `?`, and `**` with comma-separated patterns and simple scalar headers, not all YAML or glob syntax. It does not model user settings, other Copilot clients, manual rules or task-based context. See the [VS Code reference](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference).
