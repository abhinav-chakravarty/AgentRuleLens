import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from agentrulelens import copilot
from agentrulelens.cli import main


class CopilotTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.before = self.root / "before"
        self.after = self.root / "after"
        for snapshot in (self.before, self.after):
            snapshot.mkdir()
            self.put(snapshot, ".github/copilot-instructions.md", "Repo conventions\n")
            self.put(snapshot, "AGENTS.md", "Root instructions\n")
            self.put(snapshot, "src/AGENTS.md", "Source instructions\n")
            self.put(snapshot, "src/AGENTS.override.md", "Codex only\n")
            self.put(snapshot, ".github/instructions/python.instructions.md",
                     "---\napplyTo: 'src/**/*.py, tests/*.py'\n---\nUse snake case.\n")
            self.put(snapshot, ".github/instructions/frontend/tsx.instructions.md",
                     '---\napplyTo: "**/*.tsx"\n---\nUse TSX.\n')
            self.put(snapshot, ".github/instructions/manual.instructions.md",
                     "---\ndescription: Only when asked\n---\nExtra notes.\n")

    def put(self, root, name, content):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def test_combined_python_rules(self):
        report, _ = copilot.explain(self.before, "src/handlers/api.py", 32768)
        self.assertTrue(report["complete"])
        self.assertEqual([r["path"] for r in report["selected"]],
                         [".github/copilot-instructions.md", "AGENTS.md", "src/AGENTS.md",
                          ".github/instructions/python.instructions.md"])
        self.assertIn("no_apply_to", {r["reason"] for r in report["trace"]})
        self.assertNotIn("Use snake case", json.dumps(report))

    def test_glob_documented_examples(self):
        for pattern, file, match in [
            ("*.py", "app.py", True), ("*.py", "src/app.py", False),
            ("src/*.py", "src/api/app.py", False), ("src/**/*.py", "src/app.py", True),
            ("src/**/*.py", "src/api/app.py", True), ("**/*.tsx", "app.tsx", True),
            ("**/subdir/**/*.py", "a/subdir/foo.py", True), ("**", "a/b/c", True),
            ("tests/?test.py", "tests/atest.py", True),
        ]:
            with self.subTest(pattern=pattern, file=file):
                self.assertEqual(copilot._matches(pattern, tuple(file.split("/"))), match)

    def test_update_and_unaffected_sibling(self):
        path = ".github/instructions/python.instructions.md"
        self.put(self.after, path, "---\napplyTo: 'src/**/*.py, tests/*.py'\n---\nChanged.\n")
        diff = copilot.diff(self.before, self.after, "src/server.py", 32768)
        self.assertEqual([c["change"] for c in diff["changes"]], ["updated"])
        self.assertEqual(copilot.diff(self.before, self.after, "web/App.tsx", 32768)["changes"], [])

    def test_added_and_removed_scope(self):
        path = ".github/instructions/python.instructions.md"
        self.put(self.after, path, "---\napplyTo: 'scripts/**/*.py'\n---\nChanged.\n")
        for file, change in (("src/server.py", "removed"), ("scripts/dev.py", "added")):
            diff = copilot.diff(self.before, self.after, file, 32768)
            self.assertEqual([c["change"] for c in diff["changes"]], [change])

    def test_unknown_syntax_bails_out(self):
        self.put(self.after, ".github/instructions/extra.instructions.md",
                 '---\napplyTo: "src/**/*.{py,ts}"\n---\nExtra.\n')
        diff = copilot.diff(self.before, self.after, "src/server.py", 32768)
        self.assertFalse(diff["complete"])
        self.assertEqual(diff["changes"], [])
        self.assertIn("unsupported_glob", {r["reason"] for r in diff["after"]["trace"]})

    def test_target_validation_and_budget(self):
        for target in ("../out.py", r"C:\out.py", "/abs.py", "src/"):
            with self.assertRaises(ValueError):
                copilot.explain(self.before, target, 32768)
        self.assertFalse(copilot.explain(self.before, "app.py", 1)[0]["complete"])

    def test_symlink_not_followed(self):
        secret = self.root / "private.md"
        secret.write_text("unrelated content", encoding="utf-8")
        try:
            (self.before / ".github/instructions/linked.instructions.md").symlink_to(secret)
        except OSError:
            self.skipTest("Symlinks unavailable on this platform")
        report, _ = copilot.explain(self.before, "app.py", 32768)
        self.assertFalse(report["complete"])
        self.assertIn("unsafe_instruction_entry", {r["reason"] for r in report["trace"]})

    def test_cli_json_and_fail_on_change(self):
        self.put(self.after, "src/AGENTS.md", "New source rules.\n")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            ret = main(["diff", "--platform", "copilot", "--before", str(self.before),
                        "--after", str(self.after), "src/app.py", "--json", "--fail-on-change"])
        self.assertEqual(ret, 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["mode"], copilot.MODE)
        self.assertEqual(report["changes"][0]["after"], "src/AGENTS.md")
