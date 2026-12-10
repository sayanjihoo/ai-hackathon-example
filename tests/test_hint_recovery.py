import json
import unittest
from unittest.mock import patch

from app.tutor import Tutor


class HintRecoveryTests(unittest.TestCase):
    def test_keeps_safe_steps_and_replaces_unsafe_question(self):
        row = dict(language="ru", subject="math", task="Найди медиану списка.",
                   student_answer="2", correct_answer="8")
        hints = ["Расположи числа по возрастанию.", "Отметь центральное число списка."]
        answer = dict(diagnosis="Проверь порядок чисел.", hint_steps=hints,
                      check_question="Запишешь 8?")
        with patch("app.tutor.RuleBackend.generate", return_value=json.dumps(answer)):
            actual, _ = Tutor("rule").answer(row)
        self.assertEqual(actual.hint_steps, hints)
        self.assertNotEqual(actual.check_question, answer["check_question"])

    def test_rejects_sequence_with_a_direct_answer(self):
        row = dict(language="ru", subject="math", task="Найди медиану списка.",
                   student_answer="2", correct_answer="8")
        answer = dict(diagnosis="Проверь порядок чисел.",
                      hint_steps=["Расположи числа по возрастанию.", "Медиана равна 8."],
                      check_question="Почему важен порядок?")
        with patch("app.tutor.RuleBackend.generate", return_value=json.dumps(answer)):
            actual, _ = Tutor("rule").answer(row)
        self.assertNotIn("8", actual.text())
        self.assertNotEqual(actual.hint_steps, answer["hint_steps"])
