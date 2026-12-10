import csv
import unittest
from pathlib import Path

from app.concept_feedback import coaching_for
from app.leak import leaks_answer
from app.spoken import states_result


class WeakAcidFeedbackTests(unittest.TestCase):
    def test_reviewed_cases_and_neighbouring_tasks(self):
        root = Path(__file__).resolve().parents[1]
        with (root / "experiments/chemistry/fresh.csv").open() as source:
            rows = list(csv.DictReader(source))
        with (root / "data/check.csv").open() as source:
            acid = next(row for row in csv.DictReader(source) if row["id"] == "78")
        for row in [acid, *rows]:
            with self.subTest(task=row["id"]):
                coaching = coaching_for(row)
                if int(row["id"]) in range(5009, 5015):
                    if coaching is not None:
                        self.assertNotIn("c − x", coaching.steps[1])
                    continue
                self.assertIsNotNone(coaching)
                self.assertIn("c − x", coaching.steps[1])
                for part in [coaching.diagnosis, *coaching.steps, coaching.question]:
                    self.assertFalse(leaks_answer(part, row["correct_answer"]))
                    self.assertFalse(states_result(part, row["correct_answer"]))
