import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from agentrulelens.adapters import classify
from agentrulelens.audit import scan
from agentrulelens.cli import main
from agentrulelens.explain import diff, explain


class AgentRuleLensTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, path, value, root=None):
        p = (root or self.root) / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(value if isinstance(value, bytes) else value.encode())
        return p

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_discovery(self):
        self.write("AGENTS.md", "Use tests.")
        self.assertEqual(scan(self.root)[0][0]["path"], "AGENTS.md")
        self.assertFalse(scan(self.root)[1])

    def test_all_adapters(self):
        targets = {"codex": "nested/AGENTS.override.md", "claude": ".claude/rules/sub/x.md",
                   "copilot": ".github/instructions/sub/x.instructions.md", "cursor": ".cursor/rules/x.mdc",
                   "gemini": ".gemini/settings.json", "opencode": "opencode.jsonc",
                   "ollama": "models/Modelfile"}
        for platform, path in targets.items():
            self.assertIn(platform, classify(path))
            self.write(path, "{}")
        self.assertEqual(len(scan(self.root)[0]), 7)
        self.assertEqual(len(scan(self.root, platform="cursor")[0]), 1)

    def test_redaction(self):
        value = "example-secret-123456"
        self.write("CLAUDE.md", "api_key = " + value)
        code, out, err = self.run_cli("audit", "--root", str(self.root), "--json")
        self.assertEqual(code, 1)
        self.assertNotIn(value, out + err)
        self.assertEqual(json.loads(out)["findings"][0]["rule"], "RW003")

    def test_budget(self):
        self.write("GEMINI.md", "x" * 20)
        self.assertEqual(scan(self.root, 10)[1][0].rule, "RW001")

    def test_invalid_root(self):
        code, out, _ = self.run_cli("audit", "--root", str(self.root / "missing"), "--json")
        self.assertEqual(code, 2)
        self.assertFalse(json.loads(out)["complete"])

    def test_invalid_encoding(self):
        self.write("AGENTS.md", b"\xff")
        self.assertEqual(scan(self.root)[1][0].rule, "RW005")

    def test_skip_dependency(self):
        self.write("node_modules/AGENTS.md", "ignored")
        self.assertEqual(scan(self.root), ([], []))

    def test_excluded_through_policy_and_fail_on_warning(self):
        self.write(".agentrulelens.toml", 'version=1\nbudget=3\nexclude=["foo"]\nfail_on="warning"')
        self.write("foo/AGENTS.md", "ignored")
        self.write("AGENTS.md", "long")
        code, out, _ = self.run_cli("audit", "--root", str(self.root), "--json")
        self.assertEqual(code, 1)
        self.assertEqual([f["path"] for f in json.loads(out)["files"]], ["AGENTS.md"])

    def test_bad_policy_does_not_echo_private_contents(self):
        self.write(".agentrulelens.toml", 'version=1\nunknown="do not print me"')
        code, out, err = self.run_cli("audit", "--root", str(self.root), "--json")
        self.assertEqual(code, 2)
        self.assertNotIn("do not print me", out + err)

    def test_jsonc_limitation_and_json_validation(self):
        self.write("opencode.jsonc", "// comment")
        self.write(".gemini/settings.json", "[]")
        files, findings = scan(self.root)
        self.assertEqual(len(files), 2)
        self.assertEqual({f.rule for f in findings}, {"AF007", "AF008"})

    def test_symlinks_are_not_read(self):
        self.write("target.md", "api_key = example-secret-123456")
        try:
            (self.root / "AGENTS.md").symlink_to(self.root / "target.md")
        except (OSError, NotImplementedError):
            self.skipTest("Host does not allow symlinks")
        files, findings = scan(self.root)
        self.assertFalse(files)
        self.assertEqual([f.rule for f in findings], ["RW004"])
        self.assertFalse(explain(self.root, ".", 32768)[0]["complete"])

    def test_oversize_is_bounded(self):
        self.write("AGENTS.md", b"a" * (300 * 1024))
        files, findings = scan(self.root)
        self.assertEqual(files[0]["bytes_read"], 262145)
        self.assertIn("RW002", {f.rule for f in findings})

    def test_global_budget(self):
        self.write("AGENTS.md", "long")
        with patch("agentrulelens.audit.MAX_TOTAL", 3), self.assertRaises(ValueError):
            scan(self.root)

    def test_global_entry_cap(self):
        self.write("one", "1")
        self.write("two", "2")
        with patch("agentrulelens.audit.MAX_ENTRIES", 1), self.assertRaises(ValueError):
            scan(self.root)

    def test_deterministic_order_and_sarif_uri(self):
        self.write("z/AGENTS.md", "")
        self.write("a space/AGENTS.md", "")
        code, out, _ = self.run_cli("audit", "--root", str(self.root), "--format", "sarif")
        self.assertEqual(code, 0)
        uri = json.loads(out)["runs"][0]["results"][0]["locations"][0]["physicalLocation"]
        self.assertEqual(uri["artifactLocation"]["uri"], "a%20space/AGENTS.md")

    def test_empty_override_falls_back(self):
        self.write("AGENTS.override.md", "  ")
        self.write("AGENTS.md", "base")
        self.write("backend/AGENTS.md", "nested")
        result, _ = explain(self.root, "backend", 32768)
        self.assertEqual([f["path"] for f in result["selected"]], ["AGENTS.md", "backend/AGENTS.md"])
        self.assertEqual(result["trace"][0]["reason"], "empty")

    def test_diff_override_replaces_only_target(self):
        before, after = self.root / "before", self.root / "after"
        for root in (before, after):
            self.write("AGENTS.md", "root", root)
            self.write("svc/AGENTS.md", "nested", root)
            self.write("other/AGENTS.md", "sibling", root)
        self.write("svc/AGENTS.override.md", "private override wording", after)
        result = diff(before, after, "svc", 32768)
        self.assertEqual([x["change"] for x in result["changes"]], ["replaced"])
        self.assertEqual(result["changes"][0]["before"], "svc/AGENTS.md")
        self.assertEqual(result["changes"][0]["after"], "svc/AGENTS.override.md")
        self.assertFalse(diff(before, after, "other", 32768)["changes"])
        self.assertNotIn("private override wording", json.dumps(result))
        code, _, _ = self.run_cli("diff", "svc", "--before", str(before), "--after", str(after),
                                  "--fail-on-change")
        self.assertEqual(code, 1)

    def test_diff_same_path_content_change(self):
        before, after = self.root / "before", self.root / "after"
        self.write("AGENTS.md", "first", before)
        self.write("AGENTS.md", "second", after)
        self.assertEqual(diff(before, after, ".", 32768)["changes"][0]["change"], "updated")

    def test_diff_budget_incomplete(self):
        before, after = self.root / "before", self.root / "after"
        self.write("AGENTS.md", "a", before)
        self.write("AGENTS.md", "long", after)
        result = diff(before, after, ".", 3)
        self.assertFalse(result["complete"])
        self.assertEqual(result["changes"], [])

    def test_traversal_bad_directory(self):
        for target in ("../", "/tmp", "C:/", r"a\b"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                explain(self.root, target, 32768)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires POSIX fifo")
    def test_fifo_is_not_opened(self):
        os.mkfifo(self.root / "AGENTS.md")
        self.assertEqual(scan(self.root)[1][0].rule, "RW004")
