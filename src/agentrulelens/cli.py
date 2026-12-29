"""Command-line interface with stable structured reports."""
import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from urllib.parse import quote

from . import __version__
from . import copilot
from .adapters import PLATFORMS
from .audit import policy, scan
from .explain import DEFAULT_BUDGET, diff, explain
from .io import get_root


def parser():
    p = argparse.ArgumentParser(prog="agentrulelens")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("scan", "audit", "explain", "diff"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--budget", type=int)
        cmd.add_argument("--json", action="store_true", help="Emit a versioned JSON report")
        if name in ("scan", "audit"):
            cmd.add_argument("--root", type=Path, default=Path("."))
            cmd.add_argument("--platform", choices=PLATFORMS)
            cmd.add_argument("--format", choices=("text", "json", "sarif"), default="text")
            if name == "audit":
                cmd.add_argument("--fail-on", choices=("warning", "error"))
        else:
            cmd.add_argument("target", nargs="?", default=".", help="Codex directory or Copilot file path")
            cmd.add_argument("--platform", choices=("codex", "copilot"), default="codex")
            if name == "diff":
                cmd.add_argument("--before", type=Path, required=True)
                cmd.add_argument("--after", type=Path, required=True)
                cmd.add_argument("--fail-on-change", action="store_true")
            else:
                cmd.add_argument("--root", type=Path, default=Path("."))
    return p


def sarif(findings):
    return {"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "runs": [{"tool": {"driver": {"name": "AgentRuleLens", "version": __version__}},
                      "results": [
                          {"ruleId": f.rule, "level": "note" if f.severity == "info" else f.severity,
                           "message": {"text": f.message},
                           "locations": [{"physicalLocation":
                                          {"artifactLocation": {"uri": quote(f.path, safe="/")}}}]}
                          for f in findings]}]}


def main(argv=None):
    args = parser().parse_args(argv)
    code = 0
    try:
        if args.command in ("scan", "audit"):
            root = get_root(args.root)
            prefs = policy(root)
            files, findings = scan(root, prefs.budget if args.budget is None else args.budget,
                                   prefs.exclude, args.platform)
            report = {"files": files, "findings": [asdict(f) for f in findings]}
            threshold = getattr(args, "fail_on", None) or prefs.fail_on
            code = int(args.command == "audit" and any(
                f.severity == "error" or (f.severity == "warning" and threshold == "warning")
                for f in findings))
        else:
            budget = DEFAULT_BUDGET if args.budget is None else args.budget
            resolver, compare = (copilot.explain, copilot.diff) if args.platform == "copilot" else (explain, diff)
            if args.command == "diff":
                report = compare(args.before, args.after, args.target, budget)
                code = int(args.fail_on_change and bool(report["changes"]))
            else:
                report, _ = resolver(args.root, args.target, budget)
            if not report["complete"]:
                code = 2
    except (OSError, ValueError, RecursionError):
        if args.json or getattr(args, "format", None) == "json":
            print(json.dumps({"schema_version": 1, "command": args.command, "complete": False,
                              "error": "Invalid input, inaccessible files, malformed policy, or limit exceeded"}))
        else:
            print("AgentRuleLens: invalid input, inaccessible files, malformed policy, or limit exceeded.",
                  file=sys.stderr)
        return 2
    format_ = "json" if args.json else getattr(args, "format", "text")
    if format_ == "json":
        print(json.dumps({"schema_version": 1, "command": args.command, **report}, indent=2))
    elif format_ == "sarif":
        print(json.dumps(sarif(findings), indent=2))
    elif args.command in ("scan", "audit"):
        for file in files:
            print(ascii(file["path"]), ", ".join(file["platforms"]))
        for f in findings:
            print(f.severity, f.rule, ascii(f.path), f.message)
        print(f"{len(files)} files; {len(findings)} findings")
    else:
        kind = 'file' if args.platform == 'copilot' else 'working directory'
        print(f"{report['mode']} {kind}: {ascii(report['target'])}")
        if not report["complete"]:
            print("Incomplete: instructions could not be fully resolved; no change verdict.")
            if args.command == "diff":
                for side in ("before", "after"):
                    for t in report[side]["trace"]:
                        print(side, ascii(t.get("path", t.get("directory"))), t["reason"])
        elif args.command == "diff":
            for c in report["changes"]:
                print(c["change"], ascii(c["before"]), "->", ascii(c["after"]), c["reason"])
            print(f"{len(report['changes'])} effective changes")
        else:
            for f in report["selected"]:
                print(ascii(f["path"]), f["reason"])
        if args.platform == "copilot":
            for note in report.get("limitations", report.get("after", {}).get("limitations", [])):
                print("Scope:", note)
        for t in (report.get("trace") or []):
            print("note", ascii(t.get("path", t.get("directory"))), t["reason"])
    return code


if __name__ == "__main__":
    raise SystemExit(main())
