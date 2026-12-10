import unittest
from app.concept_feedback import coaching_for
from app.response_guard import suspicious_prose, usable_part
from app.spoken import states_result


class NewConceptTests(unittest.TestCase):
    def test_foreign_scripts_and_answers_in_units(self):
        for x in ('Проверь 最短 путь.', 'Салыстыр: output value.', 'Получится тридцать шесть километров в час.', 'Мәні он метр болады.', 'Ответ равен десяти.', 'Жауабы — он алты.'):
            self.assertTrue(suspicious_prose(x), x)
        for x in ('Сверь массу с величиной m.', 'Теңдеудегі cos белгісін тексер.'):
            self.assertFalse(suspicious_prose(x), x)
        self.assertFalse(usable_part('Проверь результат: 36 км/ч.', dict(language='ru', correct_answer='10 м/с')))

    def test_spoken_target_without_result_cue(self):
        for lang, phrase, target in [('ru','Запиши десять.', '10 м/с'), ('kk','Он деп жаз.', '10'),
                                     ('kk','Жиырма бес деп жаз.', '25'), ('ru','Запиши минус сорок два.', '-42')]:
            self.assertTrue(states_result(phrase,target))
            self.assertFalse(usable_part(phrase,dict(language=lang,correct_answer=target)))
        self.assertFalse(states_result('Сравни два способа.', '25'))
        self.assertFalse(states_result('Жиырма бес деп жаз.', '20'))

    def test_external_angle_does_not_get_internal_angle_card(self):
        for lang,task in [('ru','Внешний угол треугольника 120°. Найди смежный угол.'),
                          ('kk','Үшбұрыштың сыртқы бұрышы 120°. Ішкі бұрышын тап.')]:
            self.assertIsNone(coaching_for(dict(subject='math',language=lang,task=task,correct_answer='60°')))
