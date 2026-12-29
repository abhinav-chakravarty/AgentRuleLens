# AgentRuleLens: step-by-step user guide

**What it does:** AgentRuleLens audits files that configure AI coding agents.
It can also show which project-local Codex instructions apply to a folder and
compare them between two copies of a repository. For GitHub Copilot in VS Code,
it can also explain and compare repository instructions for a target file. It does not launch an AI agent,
call an API, send telemetry, or edit the files it scans.

## 1. Install on Windows

1. Extract `AgentRuleLens-v0.2.0.zip`.
2. Open PowerShell in the extracted folder that contains
   `agentrulelens-0.2.0-py3-none-any.whl`. The project source is in the
   `AgentRuleLens` subfolder.
3. Run these commands. The first checks for Python 3.12. If you have only
   Python 3.13, use `py -3.13` in both commands instead.

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index .\agentrulelens-0.2.0-py3-none-any.whl
.\.venv\Scripts\python.exe -m agentrulelens --version
```

You should see `0.2.0`. The wheel installs offline and has no runtime dependencies.
You do not need to activate the environment or change PowerShell execution policy.
Once installed, either `.\.venv\Scripts\agentrulelens.exe` or
`.\.venv\Scripts\python.exe -m agentrulelens` runs the same CLI.
If you installed the old AgentForge build, this fresh environment keeps it separate.

On Linux/macOS, use `python3 -m venv .venv`, then use `.venv/bin/python`
instead of the Windows Python path below. Verify that Python is 3.12 or newer.

## 2. Run your first scan and audit

From the same extracted folder:

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m agentrulelens scan --root .\AgentRuleLens\examples
& $py -m agentrulelens audit --root .\AgentRuleLens\examples --json
& $py -m agentrulelens audit --root "D:\projects\my-project" --platform codex
```

Replace the example project path with the folder you actually want to audit.
Use quotes for paths with spaces.

- **scan** lists supported config files and any findings. It does not fail merely
  because a finding exists.
- **audit** runs the same checks but returns a failure status when findings meet
  your chosen threshold. Checks cover bytes, UTF-8, empty files, JSON/TOML syntax,
  and a simple possible-secret pattern. Suspected values are never echoed.
- **explain** shows which instructions apply to a Codex directory or a Copilot file.
- **diff** compares those selections across two checkout snapshots.

The inventory recognizes familiar paths for Codex, Copilot, Claude Code, Gemini
CLI, Cursor, OpenCode, and Ollama. A recognized file is not proof that the client
loads it. See `AgentRuleLens/docs/SUPPORT.md` for exactly which paths count.

## 3. Try a worked example: what changed for Codex?

The bundled `before` and `after` trees both have a root `AGENTS.md` and a
`backend/AGENTS.md`. The only difference is that `after/backend` adds
`AGENTS.override.md`. Here, `backend` means the working directory inside
each repository, not the path to a file.

```powershell
$demo = ".\AgentRuleLens\examples\codex-diff"
& $py -m agentrulelens explain backend --root "$demo\after"
& $py -m agentrulelens diff backend --before "$demo\before" --after "$demo\after"
& $py -m agentrulelens diff sibling --before "$demo\before" --after "$demo\after"
```

Expected results:

1. **Explain:** root `AGENTS.md` still applies; the backend selects
   `backend/AGENTS.override.md` instead of its usual `AGENTS.md`.
2. **Backend diff:** reports one `replaced` file and the reason
   `override_preferred`. It shows paths and reasons, not rule contents.
3. **Sibling diff:** reports zero effective changes. The backend override does
   not apply to its sibling directory.

For your own pull request, pass two existing copies or Git worktrees to
`--before` and `--after`. Both must contain the selected directory.
AgentRuleLens does not clone, check out, or change either copy. Add
`--fail-on-change` if you want a nonzero exit when the selected chain changes.

## 4. Try a worked example: what changed for GitHub Copilot?

From the same extracted folder with `$py` set as above:

```powershell
$demo = ".\AgentRuleLens\examples\copilot-diff"
& $py -m agentrulelens explain --platform copilot backend/app.py --root "$demo\after"
& $py -m agentrulelens diff --platform copilot backend/app.py --before "$demo\before" --after "$demo\after"
& $py -m agentrulelens diff --platform copilot frontend/app.ts --before "$demo\before" --after "$demo\after"
```

Expected: **explain** lists the repository-wide Copilot file, root and backend
`AGENTS.md`, and the Python rule. **Diff** shows one updated instruction for
`backend/app.py` and **zero** for `frontend/app.ts`.

For your own repo, set `--root` to the repository folder and pass a file
path relative to it with forward slashes, for example `backend/app.py`.
You can check a proposed file path even before it exists. Each scoped rule
can use an `applyTo` header such as `'backend/**/*.py, tests/**/*.py'`.
Matching rules are combined; output order is not a priority ranking.
An absent `applyTo` is reported, not treated as a match. Complex YAML or
unsupported globs can make the result incomplete (exit 2). Use `--json`
to see the selected sources and the reasons each inspected rule was skipped.

This is a read-only model of the [VS Code Copilot repository
rules](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference)
for a repository-root session, not a trace of the live client. It does not
check personal settings, manually attached instructions, Copilot code review
or the Cloud agent. The CLI does not read or print the target file body.

## 5. Set a project policy (optional)

Create `.agentrulelens.toml` at the project root:

```toml
version = 1
budget = 32768
fail_on = "warning"
exclude = ["vendor", "generated/*"]
```

- `budget` is a per-file byte threshold, not tokens.
- `fail_on = "warning"` makes warnings and errors fail `audit`. The default
  is `"error"`, which still displays warnings.
- `exclude` uses case-sensitive patterns against repository-relative paths.
  Excluding a directory by name prunes it. This is not `.gitignore` syntax.
- `--budget` and `audit --fail-on` override the policy. Explain/diff use a
  separate default chain budget of 32 KiB and do not apply audit exclusions.
- If you made a policy file for the old private build, copy its settings to the
  new filename. The new command does not read `.agentforge.toml`.

## 6. Read reports and use them in CI

```powershell
& $py -m agentrulelens audit --root .\AgentRuleLens\examples --json
& $py -m agentrulelens audit --root .\AgentRuleLens\examples --format sarif
$LASTEXITCODE
```

JSON is useful for scripts; SARIF is a standard report format for code review
tools. Neither output is uploaded automatically. Paths may reveal project
structure, so review reports before sharing them.

| Exit | Interpretation |
| --- | --- |
| 0 | Command completed; no configured failure condition fired. |
| 1 | An audit finding met the threshold, or diff found a change with `--fail-on-change`. |
| 2 | Bad input, an inaccessible path or limit, or an incomplete instruction comparison. |

In an explain/diff JSON report, check `complete` before interpreting an empty
`changes` array. An incomplete chain is not evidence that nothing changed.

## 7. Troubleshooting and scope

- **Python not found:** install Python 3.12+ or use the interpreter executable
  you already have. If `py` is unavailable, try `python --version`.
- **Wheel not found:** make sure PowerShell is beside the wheel, not inside the
  `AgentRuleLens` source folder.
- **Zero files:** check `--root`, remove `--platform` temporarily and check
  your exclusions. The CLI ignores common dependency/build directories.
- **Incomplete Codex report:** make sure the directory exists in both copies.
  Inspect the JSON trace for byte-budget, encoding, link or file-access limits.
- **What isn't simulated:** live agent behavior, global user instructions,
  custom Codex fallback files, or non-Codex instruction precedence. JSONC
  validation, auto-fixes, and config syncing are not part of this release.
- **Testing:** the wheel was installed and tested on Linux with Python 3.12.
  Windows and macOS CI is configured, but was not run for this private release.

For source development, the `AgentRuleLens` folder contains the README,
`src`, tests, examples, and the CI workflow. From that folder, after installing
the wheel in your environment, run `python -m unittest discover -s tests -v`
with that environment's Python.
