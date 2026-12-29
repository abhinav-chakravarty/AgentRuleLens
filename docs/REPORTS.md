# Reports and CI

Text is human-facing. JSON includes `schema_version: 1` and `command`.
Audit and scan reports contain sorted `files` and `findings`. Files have
`path`, `platforms`, and `bytes_read` (includes a sentinel for capped reads).
Findings have `rule`, `path`, `severity` and a redacted `message`.
Invocation errors that reach the command emit `complete: false` and a generic
`error` in JSON mode; invalid CLI syntax uses argparse usage and stderr.

Explain reports have `mode`, `target`, `complete`, `selected`, `trace`,
and `limitations`. Diff reports have `mode`, `target`, `complete`,
`before`, `after` and `changes`. An incomplete diff never emits a change
verdict: inspect `complete` before reading the changes array.
SARIF 2.1.0 output is available for scan and audit. Nothing is uploaded by
default. Review paths before sharing CI artifacts outside your team.

Rule IDs: RW001 file budget; RW002 read cap; RW003 possible secret; RW004
unsafe file type; RW005 invalid encoding; AF006 empty file; AF007 invalid
JSON/TOML or non-object JSON; AF008 unsupported JSONC validation.

Copilot explain and diff emit mode `copilot-vscode-repo-local`. Its target is a repo-relative file path. Selection records contain `path` and `reason` without implying precedence. Changes contain `change`, `before`, `after`, and `reason`; unlike Codex, they have no `directory` key and report renames as separate removal/addition.
