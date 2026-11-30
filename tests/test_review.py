import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".agents/skills/xenon-taskflow/scripts/review.py"


class GitReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Test Reviewer")
        self.git("config", "user.email", "review@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.file = self.repo / "example.txt"
        self.file.write_text("before\n")
        self.git("add", "example.txt")
        self.git("commit", "-qm", "Base")
        self.file.write_text("after\n")
        self.git("commit", "-qam", "Candidate")
        self.scope_path = self.root / "scope.json"
        self.receipt_path = self.root / "receipt.json"
        prepared = self.prepare()
        self.assertEqual(prepared.returncode, 0, prepared.stderr)
        self.scope = json.loads(prepared.stdout)
        self.save_scope()
        self.receipt = {
            "schema": 1,
            "base": self.scope["base"],
            "head": self.scope["head"],
            "checks": {
                "Tests passed": {"status": "pass", "evidence": "All 14 tests passed."},
                "Rollback verified": {"status": "pass", "evidence": "Revert restored the previous output."},
            },
        }

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def run_tool(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], cwd=self.repo, text=True, capture_output=True
        )

    def prepare(self):
        return self.run_tool("prepare", "--base", "HEAD^", "--check", "Tests passed",
                             "--check", "Rollback verified")

    def save_scope(self):
        self.scope_path.write_text(json.dumps(self.scope), encoding="utf-8")

    def verify(self):
        self.receipt_path.write_text(json.dumps(self.receipt), encoding="utf-8")
        return self.run_tool("verify", self.scope_path, self.receipt_path)

    def test_accepts_only_the_current_reviewed_commits(self):
        self.assertEqual(self.scope["base"], self.git("rev-parse", "HEAD^"))
        self.assertEqual(self.scope["head"], self.git("rev-parse", "HEAD"))
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS: 2 recorded checks", result.stdout)
        self.file.write_text("changed after review\n")
        self.git("commit", "-qam", "Change after review")
        result = self.verify()
        self.assertEqual(result.returncode, 2)
        self.assertIn("stale review scope", result.stderr)
        self.scope["head"] = self.git("rev-parse", "HEAD")
        self.save_scope()
        self.assertIn("receipt covers a different base or head", self.verify().stderr)

    def test_fail_and_unverified_keep_release_pending(self):
        self.receipt["checks"]["Tests passed"]["status"] = "fail"
        self.receipt["checks"]["Rollback verified"]["status"] = "unverified"
        result = self.verify()
        self.assertEqual(result.returncode, 1)
        self.assertIn("HOLD (fail): Tests passed", result.stdout)
        self.assertIn("HOLD (unverified): Rollback verified", result.stdout)
        self.assertNotIn("PASS:", result.stdout)

    def test_blocks_receipt_after_requirements_change_or_evidence_goes_missing(self):
        self.scope["checks"].append("Forward migration tested")
        self.save_scope()
        result = self.verify()
        self.assertEqual(result.returncode, 2)
        self.assertIn("Forward migration tested", result.stderr)
        self.scope["checks"].pop()
        self.save_scope()
        self.receipt["checks"]["Tests passed"]["evidence"] = "  "
        self.assertIn("missing evidence", self.verify().stderr)

    def test_requires_a_clean_checkout_to_prepare_or_verify(self):
        for dirty in ("untracked", "unstaged", "staged"):
            with self.subTest(dirty=dirty):
                if dirty == "untracked":
                    (self.repo / "new.txt").touch()
                else:
                    self.file.write_text(f"{dirty}\n")
                if dirty == "staged":
                    self.git("add", "example.txt")
                for result in (self.prepare(), self.verify()):
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("clean Git checkout", result.stderr)
                if dirty == "untracked":
                    (self.repo / "new.txt").unlink()

    def test_rejects_tracked_paths_hidden_from_status(self):
        for flag in ("assume-unchanged", "skip-worktree"):
            with self.subTest(flag=flag):
                self.git("update-index", f"--{flag}", "example.txt")
                self.file.write_text("hidden local edit\n")
                self.assertEqual(self.git("status", "--porcelain"), "")
                for result in (self.prepare(), self.verify()):
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("assume-unchanged or skip-worktree", result.stderr)
                self.file.write_text("after\n")
                self.git("update-index", f"--no-{flag}", "example.txt")

    def test_rejects_hidden_local_edit_in_checked_out_submodules(self):
        dependency = self.root / "dependency"
        self.git("clone", "-q", str(self.repo), str(dependency))
        self.git("-c", "protocol.file.allow=always", "submodule", "add", "-q", str(dependency), "dep")
        self.git("commit", "-qm", "Add dependency")
        prepared = self.prepare()
        self.assertEqual(prepared.returncode, 0, prepared.stderr)
        self.scope = json.loads(prepared.stdout)
        self.save_scope()
        self.receipt.update(head=self.scope["head"], base=self.scope["base"])
        self.assertEqual(self.verify().returncode, 0)

        self.git("-C", "dep", "update-index", "--assume-unchanged", "example.txt")
        (self.repo / "dep/example.txt").write_text("hidden local edit\n")
        self.assertEqual(self.git("status", "--porcelain", "--ignore-submodules=none"), "")
        for active in ("true", "false"):
            with self.subTest(active=active):
                self.git("config", "submodule.dep.active", active)
                for result in (self.prepare(), self.verify()):
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("assume-unchanged or skip-worktree", result.stderr)

    def test_rejects_duplicate_checks_and_json_keys(self):
        result = self.run_tool("prepare", "--base", "HEAD^", "--check", "Same", "--check", "Same")
        self.assertEqual(result.returncode, 2)
        self.assertIn("distinct", result.stderr)
        self.receipt_path.write_text('{"schema": 1, "schema": 2}', encoding="utf-8")
        result = self.run_tool("verify", self.scope_path, self.receipt_path)
        self.assertEqual(result.returncode, 2)
        self.assertIn("duplicate JSON field", result.stderr)
