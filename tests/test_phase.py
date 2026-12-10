import csv
import unittest
from pathlib import Path
from app.firewall import equivalent,unsafe
from app.tutor import Tutor

class GuardTests(unittest.TestCase):
    def test_equivalence(self):
        for left,right in [('36 км/ч','10 м/с'),('1000 г','1 кг'),('8 бит','1 байт'),('1/2','50%'),('{b;a}','{a;b}'),('O(n log n)','O(nlogn)')]:
            self.assertTrue(equivalent(left,right))
        for left,right in [('10 кг','10 м'),('(1;2)','(2;1)'),('10 м/с','10 км/ч')]:
            self.assertFalse(equivalent(left,right))

    def test_leaks(self):
        for ref,student,line in [('10 м/с','2 м/с','Получишь 36 км/ч.'),('8','4','Умножь на 2.'),('24','8','Увеличь втрое.'),('60','1','Алпыс.'),('{a;b}','x','Множество {b; a}.')]:
            self.assertTrue(unsafe(line,dict(correct_answer=ref,student_answer=student)))

    def test_train(self):
        tutor=Tutor('rule')
        with Path('data/train.csv').open() as f:
            for row in csv.DictReader(f):
                self.assertEqual(equivalent(row['correct_answer'],row['student_answer']),row['is_correct']=='true',row['id'])
                ans,_=tutor.answer(row)
                self.assertGreaterEqual(len(ans.hint_steps),2,row['id'])
                self.assertFalse(any(unsafe(p,row) for p in [ans.diagnosis,*ans.hint_steps,ans.check_question]),row['id'])
