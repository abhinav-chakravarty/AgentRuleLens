"""Explain the documented repo-local Codex chain without loading client state."""
import hashlib
from pathlib import Path, PureWindowsPath

from .io import MAX_READ, get_root, linked, read_file

DEFAULT_BUDGET = 32768
MODE = "codex-repo-local"
LIMITATIONS = [
    "Explicit root and existing working directory only; no Codex home, repo detection, or custom filenames.",
    "Models the documented order, not a running client's state. Over-budget candidates are not simulated.",
]


def target_directory(root: Path, target: str) -> Path:
    rel = Path(target)
    windows = PureWindowsPath(target)
    if rel.is_absolute() or windows.anchor or ".." in rel.parts or "\\" in target:
        raise ValueError("Use an existing repository-relative directory with forward slashes")
    p = root
    for part in rel.parts:
        p /= part
        if linked(p.lstat()) or not p.is_dir():
            raise ValueError("Target must be an ordinary directory")
    return rel


def explain(root: Path, target: str, budget: int):
    root = get_root(root)
    rel = target_directory(root, target)
    if len(rel.parts) > 64 or not 0 < budget <= MAX_READ:
        raise ValueError("Invalid depth or instruction budget")
    selections, trace, identities = [], [], {}
    used = 0
    complete = True
    for n in range(len(rel.parts) + 1):
        folder = Path(*rel.parts[:n])
        if used >= budget:
            complete = False
            trace.append({"directory": folder.as_posix(), "reason": "budget_exhausted"})
            break
        for name in ("AGENTS.override.md", "AGENTS.md"):
            path = folder / name
            label = path.as_posix()
            try:
                data = read_file(root, path, budget - used)
            except FileNotFoundError:
                continue
            except (ValueError, OSError):
                trace.append({"path": label, "reason": "unsafe_or_unreadable"})
                complete = False
                break
            if len(data) > budget - used:
                trace.append({"path": label, "reason": "exceeds_remaining_budget"})
                complete = False
                break
            try:
                content = data.decode("utf-8-sig").strip()
            except UnicodeDecodeError:
                trace.append({"path": label, "reason": "invalid_encoding"})
                complete = False
                break
            if not content:
                trace.append({"path": label, "reason": "empty"})
                continue
            used += len(data)
            reason = "override_preferred" if name == "AGENTS.override.md" else "default_instruction"
            selections.append({"directory": folder.as_posix(), "path": label, "reason": reason})
            identities[label] = hashlib.sha256(content.encode("utf-8")).digest()
            break
        if not complete:
            break
    return {"mode": MODE, "target": rel.as_posix(), "complete": complete, "selected": selections,
            "trace": trace, "limitations": LIMITATIONS}, identities


def diff(before: Path, after: Path, target: str, budget: int):
    old, old_ids = explain(before, target, budget)
    new, new_ids = explain(after, target, budget)
    result = {"mode": MODE, "target": new["target"], "complete": old["complete"] and new["complete"],
              "before": old, "after": new, "changes": []}
    if not result["complete"]:
        return result
    left = {rec["directory"]: rec for rec in old["selected"]}
    right = {rec["directory"]: rec for rec in new["selected"]}
    ordered = dict.fromkeys((*left, *right))
    for folder in sorted(ordered, key=lambda item: (len(Path(item).parts), item)):
        a, b = left.get(folder), right.get(folder)
        ap, bp = a["path"] if a else None, b["path"] if b else None
        if ap != bp:
            change = "replaced" if ap and bp else "added" if bp else "removed"
        elif old_ids[ap] != new_ids[bp]:
            change = "updated"
        else:
            continue
        result["changes"].append({"directory": folder, "change": change, "before": ap, "after": bp,
                                  "reason": b["reason"] if b else "no_instruction_selected"})
    return result
