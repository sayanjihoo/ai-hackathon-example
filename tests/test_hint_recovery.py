import csv
import unittest
from pathlib import Path

from app.concept_feedback import coaching_for
from app.leak import leaks_answer
from app.spoken import states_result


class TransferCoachingTests(unittest.TestCase):
    def test_targeted_examples_route_without_leaking_results(self):
        root = Path(__file__).resolve().parents[1]
        with (root / "experiments/transfer/fresh.csv").open() as source:
            rows = [row for row in csv.DictReader(source) if row["id"].startswith("71")]
        self.assertEqual(len(rows), 16)
        for row in rows:
            with self.subTest(task=row["id"]):
                coaching = coaching_for(row)
                self.assertIsNotNone(coaching)
                for part in (coaching.diagnosis, *coaching.steps, coaching.question):
                    self.assertFalse(leaks_answer(part, row["correct_answer"]))
                    self.assertFalse(states_result(part, row["correct_answer"]))
