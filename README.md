# AgentRuleLens

AgentRuleLens is a local, read-only tool for inspecting coding-agent rules.
For the full Windows setup and walkthrough, read [INSTRUCTIONS.md](INSTRUCTIONS.md). Requires Python 3.12 or newer; no runtime dependencies, network
calls, telemetry, or paid services. It does not launch coding agents or modify
the inspected repositories.

## Quick start

From a local clone or extracted source archive, install with Python 3.12+:

    python -m venv .venv
    # Activate the environment for your shell, then:
    python -m pip install .

If using the separately packaged v0.2.0 release wheel, install it offline instead:

    python -m pip install --no-index ./agentrulelens-0.2.0-py3-none-any.whl

Then try:

    agentrulelens --version
    agentrulelens scan --root .
    agentrulelens audit --root . --json
    agentrulelens audit --root . --format sarif
    agentrulelens explain backend --root .
    agentrulelens diff backend --before ./checkout-base --after ./checkout-head
    agentrulelens explain --platform copilot backend/app.py --root .
    agentrulelens diff --platform copilot backend/app.py --before ./checkout-base --after ./checkout-head

On Windows use `py -3.12 -m pip` in place of `python -m pip` if needed.
If the script is not available on PATH, replace `agentrulelens` with
`python -m agentrulelens`. Use a virtual environment for isolated installs.

## What the commands do

- **scan** inventories known files and reports findings without failing on them.
- **audit** reports size, encoding, empty-file, JSON/TOML syntax, and simple
  possible-secret findings. Names and relative paths may still be sensitive.
  The secret heuristic emits no matched values or excerpts and is not a
  substitute for a dedicated secret scanner. JSONC syntax is not validated.
- **explain** models the default, **project-local Codex** instruction chain
  from the explicit root to an existing directory. It reports one selected
  file per directory and gives preference to a nonempty override. It excludes
  global, per-user and custom filename settings. It is not a live agent trace.
- **Copilot mode** (`--platform copilot`) explains file-level matching for
  repository rules in VS Code. It combines applicable instructions without
  inventing a precedence order. See [the walkthrough](INSTRUCTIONS.md).
- **diff** compares the selected instructions in two local snapshots. It reports added,
  removed, replaced and content-updated files with relative paths and reasons.
  It does not expose the file text or hashes. You can use `--fail-on-change`
  to turn a detected effective change into exit code 1. If either chain is
  incomplete, it refuses to emit a verdict rather than reporting no changes.

Exit codes: **0** success, **1** audit threshold met or requested change gate
tripped, **2** invalid inputs, a resource limit, or incomplete evaluation.
`--json` uses the report format in [docs/REPORTS.md](docs/REPORTS.md).

### Repository policy

Optional `.agentrulelens.toml` at the audited root:

    version = 1
    budget = 32768
    fail_on = "warning"
    exclude = ["vendor", "fixture-data", "generated/*"]

`exclude` matches case-sensitive, forward-slash relative paths using Python's
fnmatch rules; excluded directory names prune the subtree. It is not Git ignore
syntax. `--platform` filters discovery; `--budget` and `audit --fail-on` override
policy. Explain/diff intentionally ignore audit exclusions and use a separate
32 KiB default budget (overridable with `--budget`). Over-budget chains are
reported as incomplete rather than simulating runtime truncation.

### Support and limits

See [docs/SUPPORT.md](docs/SUPPORT.md) for supported paths per platform.
Discovery is not proof a platform loaded a file. Ollama is a model runtime;
its Modelfile is inventoried, not executed. No auto-fix, config sync, agent
orchestration, full schema checks, Git ignore semantics, or client-wide
precedence simulation. Reviews use two existing snapshots, not Git commands.
Scans cap traversal to 10,000 entries, depth to 64, file reads to 256 KiB plus
one sentinel byte, and aggregate reads to roughly 16 MiB. Links, junctions and
special files are not read. Run against trusted, quiescent snapshots; these
checks do not turn the tool into a sandbox for a hostile concurrently edited
filesystem.

## Development

    python -m pip install -e .
    python -m unittest discover -s tests -v

The workflow is configured for Linux, Windows and macOS with Python 3.12 and
3.13. Local release verification ran on Linux with Python 3.12; hosted CI and
live client behavior were not verified. See the changelog and the preserved
[original roadmap](docs/PLAN.md) for deferred work. The project is not published to PyPI.
