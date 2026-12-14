"""Tests for feature_walk.py's choice of the user per role, on made-up candidates (no browser, no DB).

    cd .claude/skills/verify/bin && <root>/.crm-walk/venv/bin/python -m unittest test_feature_walk
"""

import os
import unittest
from unittest import mock

from feature_walk import override_for, pick_user


def cand(user, own_companies=0, projects=0, tasks=0):
    return {"user": user, "own_companies": own_companies, "projects": projects, "tasks": tasks}


class PickSales(unittest.TestCase):
    def test_it_picks_the_sales_user_who_owns_the_most_companies_and_sees_projects(self):
        rows = [cand("qa.sales@nirmaan.test"), cand("ranjan@x", 85, 362), cand("harshitha@x", 107, 257),
                cand("geetanjali@x", 73, 5)]
        self.assertEqual(pick_user("Sales", rows), "harshitha@x")

    def test_a_sales_user_with_companies_but_no_projects_is_skipped(self):
        rows = [cand("a@x", 200, 0), cand("b@x", 10, 3)]
        self.assertEqual(pick_user("Sales", rows), "b@x")

    def test_ties_break_on_projects_then_name(self):
        rows = [cand("b@x", 10, 3), cand("a@x", 10, 3), cand("c@x", 10, 9)]
        self.assertEqual(pick_user("Sales", rows), "c@x")
        self.assertEqual(pick_user("Sales", rows[:2]), "a@x")

    def test_the_seeded_qa_sales_logins_alone_are_a_clear_failure(self):
        with self.assertRaisesRegex(SystemExit, "no Sales user owns companies"):
            pick_user("Sales", [cand("qa.sales@nirmaan.test"), cand("qa.sales2@nirmaan.test")])


class PickOtherRoles(unittest.TestCase):
    def test_the_seeded_qa_login_is_preferred(self):
        rows = [cand("abhishek@x"), cand("qa.admin@nirmaan.test"), cand("divyansh@x", 40)]
        self.assertEqual(pick_user("Admin", rows), "qa.admin@nirmaan.test")

    def test_without_a_seeded_login_the_first_by_name_is_used(self):
        self.assertEqual(pick_user("Estimations User", [cand("pranav@x"), cand("ankita@x")]), "ankita@x")

    def test_no_candidate_is_a_clear_failure_naming_the_role(self):
        with self.assertRaisesRegex(SystemExit, "no enabled Estimations Lead user"):
            pick_user("Estimations Lead", [])


class Override(unittest.TestCase):
    def test_an_override_that_is_a_candidate_wins(self):
        rows = [cand("harshitha@x", 107, 257), cand("ranjan@x", 85, 362)]
        self.assertEqual(pick_user("Sales", rows, "ranjan@x"), "ranjan@x")

    def test_an_override_that_is_not_a_candidate_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "not an enabled Sales user"):
            pick_user("Sales", [cand("harshitha@x", 107, 257)], "someone@else")

    def test_the_override_is_read_from_crm_walk_user_role(self):
        with mock.patch.dict(os.environ, {"CRM_WALK_USER_ESTIMATIONS_LEAD": "vanshika@x"}):
            self.assertEqual(override_for("Estimations Lead"), "vanshika@x")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(override_for("Sales"))


if __name__ == "__main__":
    unittest.main()
