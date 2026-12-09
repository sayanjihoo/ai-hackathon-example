"""Compare explicit physical quantities exactly, without guessing unlabelled units."""
import re
from fractions import Fraction

# Factor converting the written unit into a common unit within each dimension.
UNITS = {
    "м/с": ("speed", 1), "км/ч": ("speed", Fraction(5, 18)),
    "км/сағ": ("speed", Fraction(5, 18)), "м/с²": ("acceleration", 1),
    "м": ("length", 1), "см": ("length", Fraction(1, 100)),
    "мм": ("length", Fraction(1, 1000)), "км": ("length", 1000),
    "кг": ("mass", 1), "г": ("mass", Fraction(1, 1000)),
    "с": ("time", 1), "мин": ("time", 60), "ч": ("time", 3600), "сағ": ("time", 3600),
}
NUMBER_UNIT = re.compile(r"([+-]?\d+(?:[.,]\d+)?(?:/\d+)?)\s*([^\d\s].*)")


def parse(text):
    match = NUMBER_UNIT.fullmatch(text.strip().lower().replace("−", "-"))
    if not match or match[2] not in UNITS:
        return None
    try:
        value = Fraction(match[1].replace(",", "."))
    except (ValueError, ZeroDivisionError):
        return None
    dimension, factor = UNITS[match[2]]
    return dimension, value * factor, value, match[2]


def feedback(row):
    if row["subject"] != "physics" or row["language"] not in {"ru", "kk"}:
        return None
    student, reference = (parse(row[key]) for key in ("student_answer", "correct_answer"))
    if not student or not reference:
        return None
    kk = row["language"] == "kk"
    if student[0] != reference[0]:
        return ("Өлшем бірлігі ізделетін шаманың түріне сәйкес келмейді." if kk else
                "Единица твоего ответа относится к другой физической величине.",
                ["Шарттан ізделетін шаманы ата.", "Өрнектегі бірліктерді қысқартып, қалған бірлікті тексер."] if kk else
                ["Назови величину, которую нужно найти.", "Сократи единицы в формуле и сравни оставшуюся единицу со своей."],
                "Шыққан бірлік нені өлшейді?" if kk else "Что измеряет получившаяся единица?")
    if student[3] == reference[3]:
        return None
    if student[1] == reference[1]:
        first = ("Шаманың мәні дұрыс. Енді шартта сұралған жазылу түрін тексер." if kk else
                 "Величина верна. Проверь, в какой единице условие просит записать результат.")
    elif student[2] == reference[2]:
        first = ("Бірлікті ауыстырғанда сандық мәнді де түрлендіру қажет." if kk else
                 "При смене единицы числовое значение тоже нужно пересчитать.")
    else:
        return None
    return (first, ["Шамаларды бірдей бірлікпен жаз.", "Кері түрлендіріп, бастапқы жазбамен салыстыр."] if kk else
            ["Вырази обе записи в одной единице.", "Сделай обратный перевод и сравни с исходной записью."],
            "Бірлік кішірейгенде сандық мән қалай өзгереді?" if kk else
            "Как меняется числовое значение при переходе к более мелкой единице?")
