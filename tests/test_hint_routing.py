import unittest
from unittest.mock import patch

from app.concept_feedback import coaching_for
from app.tutor import Tutor


class HintRouting(unittest.TestCase):
    def test_unrelated_neighbours_abstain(self):
        for subject,task in [('physics','Найди удлинение пружины по закону Гука.'),
                             ('math','Сумма арифметической прогрессии.'),
                             ('physics','Серіппенің ұзаруын тап.')]:
            self.assertIsNone(coaching_for(dict(subject=subject,language='ru',task=task,correct_answer='37')))

    def test_stop_after_diagnosis(self):
        row=dict(subject='physics',language='ru',task='Найди КПД двигателя Карно.',
                 correct_answer='39%',student_answer='19%')
        with patch('app.tutor.LlamaCppBackend.generate',return_value='{"diagnosis":"Проверь шкалу температуры.",') as generate:
            answer,_=Tutor('llamacpp').answer(row)
            self.assertTrue(generate.call_args.kwargs['diagnosis_only'])
            self.assertEqual(answer.hint_steps,list(coaching_for(row).steps))
            self.assertEqual(answer.diagnosis,'Проверь шкалу температуры.')
