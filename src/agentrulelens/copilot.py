"""Offline file-level model for documented Copilot repository instructions."""
import hashlib
import os
import re
import stat
from fnmatch import fnmatchcase
from pathlib import Path, PureWindowsPath

from .io import MAX_READ, get_root, linked, read_file

MODE = "copilot-vscode-repo-local"
LIMITATIONS = [
    "VS Code repository-only model, assuming a repository-root working directory.",
    "No manual or task-based discovery, client settings, personal rules, or other Copilot surfaces.",
    "Selection is not a precedence order or proof of live Copilot behavior.",
    "Supports simple scalar frontmatter and case-sensitive, comma-separated *, ?, and ** globs.",
]
MAX_ENTRIES = 4096


def _target(value):
    path = Path(value)
    if (not path.parts or path.is_absolute() or PureWindowsPath(value).anchor
            or ".." in path.parts or "\\" in value or value.endswith("/") or len(path.parts) > 64
            or len(value) > 4096):
        raise ValueError("Expected a repository-relative file path")
    return path


def _matches(pattern, parts):
    sections = pattern.split("/")
    if (len(sections) > 64 or not all(
            s not in ("", ".", "..") and re.fullmatch(r"[a-zA-Z0-9_+@. *?\-]+", s)
            and ("**" not in s or s == "**") for s in sections)):
        raise ValueError("unsupported_glob")
    states = {0}
    for segment in sections:
        if segment == "**":
            states = set(range(min(states, default=len(parts) + 1), len(parts) + 1))
        else:
            states = {i + 1 for i in states if i < len(parts) and fnmatchcase(parts[i], segment)}
    return len(parts) in states


def _frontmatter(content):
    lines = content.splitlines()
    if not lines or lines[0].rstrip() != "---":
        return None
    fields = {}
    for line in lines[1:]:
        if line.rstrip() == "---":
            return fields.get("applyTo")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        row = re.fullmatch(r"([a-zA-Z][a-zA-Z0-9_-]*):[ \t]*(.*)", line)
        if not row or row[1] in fields:
            raise ValueError("unsupported_frontmatter")
        key, value = row[1], row[2].strip()
        fields[key] = value
        if key != "applyTo":
            continue
        if value[:1] in ("'", '"'):
            if len(value) < 2 or value[-1] != value[0] or value[0] in value[1:-1]:
                raise ValueError("unsupported_frontmatter")
            value = value[1:-1]
        elif not value or value in ("null", "true", "false", "~") or value[0] in "&|>!":
            raise ValueError("unsupported_frontmatter")
        fields[key] = value
    raise ValueError("unclosed_frontmatter")


def _discover(root):
    github = root / ".github"
    base = github / "instructions"
    for folder in (github, base):
        try:
            meta = folder.lstat()
        except FileNotFoundError:
            return [], []
        if linked(meta) or not stat.S_ISDIR(meta.st_mode):
            return [], [(folder.relative_to(root), "unsafe_instruction_directory")]
    entries, files, notes, todo = 0, [], [], [base]
    while todo:
        folder = todo.pop()
        with os.scandir(folder) as listing:
            for entry in listing:
                entries += 1
                if entries > MAX_ENTRIES:
                    return [], [(base.relative_to(root), "discovery_limit_exceeded")]
                path = Path(entry.path)
                rel = path.relative_to(root)
                meta = entry.stat(follow_symlinks=False)
                if linked(meta):
                    notes.append((rel, "unsafe_instruction_entry"))
                elif stat.S_ISDIR(meta.st_mode):
                    if len(rel.parts) > 32:
                        notes.append((rel, "discovery_depth_exceeded"))
                    else:
                        todo.append(path)
                elif entry.name.endswith(".instructions.md"):
                    files.append(rel)
    return sorted(files, key=Path.as_posix), sorted(notes, key=lambda n: n[0].as_posix())


def explain(root, target, budget):
    root = get_root(root)
    rel = _target(target)
    if not 0 < budget <= MAX_READ:
        raise ValueError("Invalid budget")
    scoped, notes = _discover(root)
    trace = [{"path": p.as_posix(), "reason": reason} for p, reason in notes]
    selected, identities = [], {}
    complete, used = not notes, 0
    overview = [(Path(".github/copilot-instructions.md"), "repository_wide"),
                (Path("AGENTS.md"), "workspace_root_agents")]
    overview.extend((Path(*rel.parts[:i], "AGENTS.md"), "file_ancestor_agents")
                    for i in range(1, len(rel.parts)))
    for path, reason in overview + [(p, "apply_to_match") for p in scoped]:
        label = path.as_posix()
        try:
            data = read_file(root, path, budget - used)
            if len(data) > budget - used:
                raise ValueError("exceeds_remaining_budget")
            used += len(data)
            content = data.decode("utf-8-sig")
            if not content.strip():
                trace.append({"path": label, "reason": "empty"})
                continue
            if reason == "apply_to_match":
                patterns = _frontmatter(content)
                if patterns is None:
                    trace.append({"path": label, "reason": "no_apply_to"})
                    continue
                matches = [_matches(pattern.strip(), rel.parts) for pattern in patterns.split(",")]
                if not any(matches):
                    trace.append({"path": label, "reason": "no_glob_match"})
                    continue
        except FileNotFoundError:
            if reason != "apply_to_match":
                continue
            error = "file_disappeared"
        except UnicodeDecodeError:
            error = "invalid_encoding"
        except OSError:
            error = "unsafe_or_unreadable"
        except ValueError as exc:
            known = {"exceeds_remaining_budget", "unsupported_glob", "unsupported_frontmatter", "unclosed_frontmatter"}
            error = str(exc) if str(exc) in known else "unsafe_or_unreadable"
        else:
            selected.append({"path": label, "reason": reason})
            identities[label] = hashlib.sha256(content.encode("utf-8")).digest()
            continue
        complete = False
        trace.append({"path": label, "reason": error})
    return {"mode": MODE, "target": rel.as_posix(), "complete": complete,
            "selected": selected, "trace": trace, "limitations": LIMITATIONS}, identities


def diff(before, after, target, budget):
    old, old_ids = explain(before, target, budget)
    new, new_ids = explain(after, target, budget)
    result = {"mode": MODE, "target": new["target"], "complete": old["complete"] and new["complete"],
              "before": old, "after": new, "changes": []}
    if not result["complete"]:
        return result
    reasons = {f["path"]: f["reason"] for f in new["selected"]}
    for path in sorted(old_ids.keys() | new_ids.keys()):
        if old_ids.get(path) == new_ids.get(path):
            continue
        a, b = path in old_ids, path in new_ids
        result["changes"].append({"change": "updated" if a and b else "added" if b else "removed",
                                  "before": path if a else None, "after": path if b else None,
                                  "reason": reasons[path] if b else "no_longer_selected"})
    return result
