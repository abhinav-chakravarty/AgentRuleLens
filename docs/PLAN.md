> Historical planning document. See the README for currently supported features.

# Product and engineering plan

## Vision
A local-first, deterministic audit and change-planning tool for coding-agent configuration. Users are developers and maintainers with multiple clients. Success means fewer unintended configuration changes, reproducible reports and genuine repeat usage, not stars alone. No paid service required for the core CLI.

## Research and naming (2026-12-16)
RuleWard is provisional. AgentForge is crowded. Search GitHub, PyPI, npm, domains and relevant trademarks before publication. Competitors: https://github.com/dyoshikawa/rulesync (generation/import), https://github.com/intellectronica/ruler (rules and MCP), https://github.com/resuaico/agentsync (lint and drift), https://github.com/chasepd/AgentSync (safe sync), https://github.com/MaxonT/aisync (coordination), https://github.com/0xmariowu/agentlint (harness linting). The last two make clear that even governance is competitive; validate demand for explainable, version-specific precedence and auditable change plans before expanding.

## Architecture and SRS
CLI -> application services -> discovery/adapters -> immutable findings -> renderer. Later compiler -> plan manifest -> explicit apply. Use AGENTS.md as portable baseline. Use TOML for optional policy, with schema version and explicit thresholds. No database, network, LLM, daemon or shell execution in v0.1. Python 3.12+, initially stdlib argparse/dataclasses; consider Typer/Rich only if UX warrants dependencies.

Requirements: deterministic sorted inventory of recognized files; bounded reads; encoding checks; heuristic redacted secret checks; stable JSON schema and exit 0/1/2; report unsupported constructs rather than silently ignoring; no writes on scan/audit; repository-relative paths; no symlink following. The starter does not yet handle hostile concurrent filesystem changes, Git ignore semantics, complete platform precedence, all JSON formats, or robust secret detection. Treat paths as potentially sensitive; CI reports stay local unless explicitly uploaded.

Adapter contract: identify candidate files, describe supported capabilities, parse into typed records, report limitations and provenance. A file match is not proof that a client loads it. Version matrix and fixtures per supported platform. See Codex https://developers.openai.com/cookbook/examples/gpt-5/codex_prompting_guide ; Copilot https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions ; Claude https://code.claude.com/docs/en/overview ; Gemini https://geminicli.com/docs/cli/gemini-md/ ; OpenCode https://opencode.ai/docs/instructions/ ; Cursor https://cursor.com/docs ; Ollama https://docs.ollama.com/ . Ollama is a runtime, not a coding-agent client.

## Milestones (5–7 hours/week)
- Weeks 1–2 (10–14h): interview five developers, confirm name and employer permissions, write ADRs, validate file discovery and unsupported cases. Gate: evidence of user pain and approved naming.
- Weeks 3–5 (15–21h): implement adapter registry, schema, config parsing, deterministic lint rules, Git ignore handling, tests on three OSes. Gate: golden fixtures and CI pass; no secret values in reports.
- Weeks 6–8 (15–21h): harden path handling, enforce total byte/file caps, benchmark, package, document support matrix and publish v0.1 only after review. Gate: clean install, 85% core coverage target, no known high-severity flaws, five external testers if attainable.
- Weeks 9–12: v0.2 policy validation and safe plan/apply. Plan holds hashes of sources and destinations; refuse stale changes; reject escapes and symlinks; only write managed targets after explicit consent; atomic per-file replacement, rollback journal and recovery tests. Never claim multi-file atomicity.
- Months 4–5: v0.3 explain precedence for selected versions, SARIF, adapter SDK, optional Ollama runtime integration. Gate: real client fixtures and explicit unknowns.
- Month 6+: evaluate orchestration demand. Require permission model, explicit subprocess arguments, timeout, cancellation, restricted environment and no default tool execution. Defer memory/MCP/IDE until adoption justifies complexity.

## Release and community
Use semantic versioning, changelog, issue templates, signed/pinned CI dependencies, branch protection where available, PyPI trusted publishing, private vulnerability reporting and code of conduct. Test clean installation on Windows/Linux/macOS; test wheel and sdist; review license and third-party dependencies. Document supported versions. Request feedback with reproducible examples, respond weekly, publish fixes and transparent roadmap. Track repeat users, external issue reporters, successful installs (only voluntary reports, no telemetry), external contributors and turnaround time. Apply for OSS programme only with truthful evidence; no guaranteed approval. https://developers.openai.com/community/codex-for-oss
