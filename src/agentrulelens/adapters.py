"""Repository inventory patterns: hints, not client resolution rules."""

PLATFORMS = ("codex", "copilot", "claude", "gemini", "cursor", "opencode", "ollama")


def classify(path: str) -> tuple[str, ...]:
    name = path.rsplit("/", 1)[-1]
    hits = set()
    if name == "AGENTS.md":
        hits.update(("codex", "copilot", "cursor", "opencode"))
    if name == "AGENTS.override.md" or path == ".codex/config.toml":
        hits.add("codex")
    if name == "CLAUDE.md" or path in (".claude/settings.json", ".claude/settings.local.json") or (
        path.startswith(".claude/rules/") and name.endswith(".md")
    ):
        hits.add("claude")
    if name == "GEMINI.md" or path == ".gemini/settings.json":
        hits.add("gemini")
    if path == ".github/copilot-instructions.md" or (
        path.startswith(".github/instructions/") and name.endswith(".instructions.md")
    ):
        hits.add("copilot")
    if path == ".cursorrules" or (
        path.startswith(".cursor/rules/") and name.endswith((".md", ".mdc"))
    ):
        hits.add("cursor")
    if path in ("opencode.json", "opencode.jsonc"):
        hits.add("opencode")
    if name == "Modelfile":
        hits.add("ollama")
    return tuple(p for p in PLATFORMS if p in hits)
