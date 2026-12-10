"""Tests for crm_env.py's guards and checks, and drive.py's refusal of the dev site (no Docker, no browser, no DB).

    cd .claude/skills/verify/bin && <root>/.crm-walk/venv/bin/python -m unittest test_crm_env
"""

import datetime
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import crm_env
import drive

TODAY = datetime.date(2026, 12, 10)


class QaPassword(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.qa = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def password(self, env=None):
        with mock.patch.object(crm_env, "QA_DIR", self.qa), mock.patch.dict(os.environ, env or {}, clear=True):
            return crm_env.qa_password()

    def test_the_environment_variable_wins(self):
        (self.qa / ".env").write_text("QA_PASSWORD=from-file\n")
        self.assertEqual(self.password({"QA_PASSWORD": "from-env"}), "from-env")

    def test_else_qa_env_is_read_and_quotes_are_dropped(self):
        (self.qa / ".env").write_text("# local only\nOTHER=1\nQA_PASSWORD='from-file'\n")
        self.assertEqual(self.password(), "from-file")

    def test_no_password_anywhere_is_a_clear_failure(self):
        with self.assertRaisesRegex(SystemExit, "no qa password"):
            self.password()


class DestructiveGuards(unittest.TestCase):
    def test_destroy_without_yes_refuses_and_touches_nothing(self):
        with mock.patch.object(crm_env, "psql") as psql, mock.patch.object(crm_env, "stop") as stop:
            with self.assertRaisesRegex(SystemExit, "Ask the owner"):
                crm_env.destroy([])
            psql.assert_not_called()
            stop.assert_not_called()

    def test_destroy_refuses_a_database_that_is_not_a_walk_copy(self):
        with mock.patch.object(crm_env, "site_config", return_value={"db_name": "_ea0ff8eb836d019a"}), \
             mock.patch.object(Path, "exists", return_value=True), \
             mock.patch.object(crm_env, "psql") as psql:
            with self.assertRaisesRegex(SystemExit, "not a walk copy"):
                crm_env.destroy(["--yes"])
            psql.assert_not_called()

    def test_set_password_refuses_a_database_that_is_not_a_walk_copy(self):
        with mock.patch.object(crm_env, "site_config", return_value={"db_name": "_ea0ff8eb836d019a"}), \
             mock.patch.object(crm_env, "frappe_sh") as sh:
            with self.assertRaisesRegex(SystemExit, "not a walk copy"):
                crm_env.set_password(["someone@nirmaan.app"])
            sh.assert_not_called()


class DriveRefusesTheDevSite(unittest.TestCase):
    def test_a_served_url_on_port_8001_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "serve.json"
            state.write_text(json.dumps({"url": "http://localhost:8001"}))
            with mock.patch.object(drive, "STATE", state):
                with self.assertRaisesRegex(SystemExit, "developer's own site"):
                    drive.base_url()

    def test_nothing_served_is_a_clear_failure(self):
        with mock.patch.object(drive, "STATE", Path("/nonexistent/serve.json")):
            with self.assertRaisesRegex(SystemExit, "nothing is served"):
                drive.base_url()


class StopPatterns(unittest.TestCase):
    """pkill -f must not match the shell running it (that shell's command line contains the pattern)."""

    def test_the_pattern_matches_the_process_but_not_its_own_text(self):
        import re
        for mark in (crm_env.BACKEND_MARK, crm_env.VITE_MARK):
            pattern = crm_env.self_safe(mark)
            self.assertTrue(re.search(pattern, f"node vite --config /workspace/x{mark} > log"))
            self.assertIsNone(re.search(pattern, f"bash -c pkill -f -- '{pattern}'"))


class MapFreshness(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.features = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def feature(self, name, stamp=None):
        body = f"# {name}\n\nWhat it does.\n\n"
        if stamp:
            body += stamp + "\n\n"
        (self.features / f"{name}.md").write_text(body + "## Sub-features\n")

    def lines(self, maintained="2026-12-01"):
        (self.features / "README.md").write_text(f"# Map\n\nLast maintained: {maintained} (note).\n")
        return crm_env.map_freshness(self.features, TODAY)

    def test_a_current_map_with_passing_walks_is_all_ok(self):
        self.feature("tasks", "Last walked (walk_tasks.py): 2026-12-09 UTC at 999f7c760, passed.")
        self.assertEqual([lvl for lvl, _ in self.lines()], ["ok"])

    def test_a_map_maintained_over_30_days_ago_warns(self):
        level, text = self.lines("2026-10-01")[0]
        self.assertEqual(level, "WARN")
        self.assertIn("70 days ago", text)

    def test_a_missing_maintained_line_warns(self):
        (self.features / "README.md").write_text("# Map\n")
        self.assertEqual(crm_env.map_freshness(self.features, TODAY)[0][0], "WARN")

    def test_a_failed_an_old_and_a_missing_stamp_each_warn(self):
        self.feature("home", "Last walked (walk_home.py): 2026-12-09 UTC at abc1234, failed.")
        self.feature("team", "Last walked (walk_team.py): 2026-10-01 UTC at abc1234, passed.")
        self.feature("contacts")
        warns = [t for lvl, t in self.lines() if lvl == "WARN"]
        self.assertEqual(len(warns), 3)
        self.assertTrue(any("home.md: last walk failed" in t for t in warns))
        self.assertTrue(any("team.md: last walked 70 days ago" in t for t in warns))
        self.assertTrue(any("contacts.md: never walked" in t for t in warns))


if __name__ == "__main__":
    unittest.main()
