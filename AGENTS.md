# Contributor instructions
- Read docs/PLAN.md before changes. Work one issue at a time.
- Never upload repository content, read home credentials, or execute instruction files.
- Audit is read-only; no automatic remediation. Never print matched secrets.
- Add tests for behavior changes. Run python -m unittest discover -s tests, Ruff and mypy; report actual results.
- Do not claim platform support beyond fixtures and documented behavior.
- Do not publish packages or change license without maintainer approval.
