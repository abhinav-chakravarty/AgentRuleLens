"""Deterministic read-only discovery and lint checks."""
import fnmatch
import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .adapters import classify
from .io import MAX_READ, get_root, linked, read_file

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}
MAX_ENTRIES = 10_000
MAX_TOTAL = 16 * 1024 * 1024
MAX_DEPTH = 64
SECRET = re.compile(
    r"""(?im)^\s*(?:[-*]\s+)?["']?(?:api[_-]?key|password|secret|(?:access[_-]?)?token)["']?\s*[:=]\s*["']?([^\s"',}]{12,})"""
)
PLACEHOLDER = re.compile(r"(?i)^(?:\$|<|\{|(?:your|placeholder|replace|dummy)[_-])")


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str
    severity: str
    message: str


@dataclass(frozen=True)
class Policy:
    budget: int = 32768
    exclude: tuple[str, ...] = ()
    fail_on: str = "error"


def policy(root: Path) -> Policy:
    try:
        raw = read_file(root, Path(".agentrulelens.toml"), 32_768)
    except FileNotFoundError:
        return Policy()
    if len(raw) > 32_768:
        raise ValueError("Policy exceeds 32 KiB")
    options = tomllib.loads(raw.decode("utf-8-sig"))
    if set(options) - {"version", "budget", "exclude", "fail_on"}:
        raise ValueError("Unknown policy field")
    version = options.get("version", 1)
    budget = options.get("budget", 32768)
    exclude = options.get("exclude", [])
    fail_on = options.get("fail_on", "error")
    if type(version) is not int or version != 1:
        raise ValueError("Unsupported policy version")
    if type(budget) is not int or not 0 < budget <= MAX_READ:
        raise ValueError("Budget must be between 1 and 262144 bytes")
    if not isinstance(exclude, list) or len(exclude) > 128 or any(
        not isinstance(x, str) or not x or len(x) > 512 for x in exclude
    ):
        raise ValueError("Invalid exclusion patterns")
    if fail_on not in ("warning", "error"):
        raise ValueError("Invalid fail_on threshold")
    return Policy(budget, tuple(exclude), fail_on)


def scan(root: Path, budget: int = 32768, exclude=(), platform=None):
    root = get_root(root)
    if not 0 < budget <= MAX_READ:
        raise ValueError("Budget must be between 1 and 262144 bytes")
    files, findings = [], []
    entries = total = 0
    pending = [(root, 0)]
    while pending:
        directory, depth = pending.pop()
        candidates = []
        for file in directory.iterdir():
            entries += 1
            if entries > MAX_ENTRIES:
                raise ValueError("Traversal limit exceeded; no partial report")
            candidates.append(file)
        for file in sorted(candidates, key=lambda f: f.name):
            rel = file.relative_to(root).as_posix()
            if any(fnmatch.fnmatchcase(rel, pattern) for pattern in exclude):
                continue
            tags = classify(rel)
            selected = bool(tags) and (platform is None or platform in tags)
            meta = file.lstat()
            if linked(meta):
                if selected:
                    findings.append(Finding("RW004", rel, "error", "Link or reparse point skipped"))
                continue
            if file.is_dir():
                if file.name not in SKIP:
                    if depth >= MAX_DEPTH:
                        raise ValueError("Directory depth limit exceeded; no partial report")
                    pending.append((file, depth + 1))
                continue
            if not selected:
                continue
            limit = min(MAX_READ, MAX_TOTAL - total)
            if limit < 0:
                raise ValueError("Total read limit exceeded; no partial report")
            try:
                data = read_file(root, Path(rel), limit)
            except ValueError:
                findings.append(Finding("RW004", rel, "error", "Unsupported or changed file skipped"))
                continue
            total += len(data)
            if total > MAX_TOTAL:
                raise ValueError("Total read limit exceeded; no partial report")
            files.append({"path": rel, "platforms": tags, "bytes_read": len(data)})
            if len(data) > budget:
                findings.append(Finding("RW001", rel, "warning", "File exceeds byte budget"))
            if len(data) > MAX_READ:
                findings.append(Finding("RW002", rel, "error", "File capped; content not audited"))
                continue
            try:
                content = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                findings.append(Finding("RW005", rel, "error", "Invalid UTF-8; content not audited"))
                continue
            if any(not PLACEHOLDER.match(m[1]) for m in SECRET.finditer(content)):
                findings.append(Finding("RW003", rel, "error", "Possible secret assignment; value redacted"))
            if not content.strip():
                findings.append(Finding("AF006", rel, "warning", "Empty configuration or instruction file"))
                continue
            if rel.endswith((".json", ".toml")):
                try:
                    value = json.loads(content) if rel.endswith(".json") else tomllib.loads(content)
                    if not isinstance(value, dict):
                        raise ValueError
                except (ValueError, RecursionError):
                    findings.append(Finding("AF007", rel, "error", "Invalid config syntax or non-object root"))
            elif rel.endswith(".jsonc"):
                findings.append(Finding("AF008", rel, "info", "JSONC syntax and schema not validated"))
    return sorted(files, key=lambda f: f["path"]), sorted(findings, key=lambda f: (f.path, f.rule))
