"""Conservative checks on generated prose, independent of competition metrics."""
import csv
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from app.leak import leaks_answer
from app.spoken import states_result


def words(text):
    return set(re.findall(r"[а-яёәіңғүұқөһ]+", text.lower()))


@lru_cache(maxsize=1)
def markers():
    vocab = {"kk": set(), "ru": set()}
    path = Path(__file__).resolve().parents[1] / "data/train.csv"
    with path.open(encoding="utf-8") as source:
        for row in csv.DictReader(source):
            vocab[row["language"]].update(words(" ".join(row[key] for key in
                ("ref_diagnosis", "ref_hints", "ref_check"))))
    return {lang: vocab[lang] - vocab[other] for lang, other in (("kk","ru"),("ru","kk"))}


# Inspect generated prose before accepting it. Short Latin variables, common
# formula functions and chemical symbols are legitimate in bilingual STEM tasks.
LATIN_WORD = re.compile(r"[A-Za-z]{3,}")
FORMULA_WORDS = {"sin", "cos", "tan", "log", "exp", "sqrt", "min", "max", "mol"}
NUMBER_PHRASE = re.compile(
    r"\b(?:ноль|нул[ьюя]|один|одна|два|две|три|четыре|пять|шесть|семь|восемь|девять|десять|"
    r"двадцать|тридцать|сорок|пятьдесят|шестьдесят|семьдесят|восемьдесят|девяносто|сто|"
    r"нөл|бір|екі|үш|төрт|бес|алты|жеті|сегіз|тоғыз|он|жиырма|отыз|қырық|елу|алпыс|жетпіс|сексен|тоқсан|жүз)"
    r"\s+(?:км/ч|км/сағ|м/с|км|см|кг|метр|сантиметр|километр|килограмм|грамм|секунд|сағат|минут|процент|пайыз|байт|бит|градус|моль)\w*\b", re.I
)

SPOKEN_RESULT = re.compile(
    r"\b(?:рав(?:ен|на|но)|составляет|получится|ответ\s*[:—-]?|жауап\s*[:—-]?|жауабы\s*[:—-]?|мәні\s*[:—-]?)\s+"
    r"(?:минус\s+|плюс\s+)?(?:нул|нол|один|одн|дв[ауе]|двух|тр[иеё]|четыр|пят|шес|сем|вос|девя|деся|"
    r"двадц|тридц|сорок|пятьдесят|сто|сот|тысяч|нөл|бір|екі|үш|төрт|бес|алты|жеті|сегіз|тоғыз|он|жиырма|отыз|қырық|елу|алпыс|жетпіс|сексен|тоқсан|жүз|мың)\w*\b", re.I
)


def suspicious_prose(part):
    if SPOKEN_RESULT.search(part) or NUMBER_PHRASE.search(part) or any(w.lower() not in FORMULA_WORDS for w in LATIN_WORD.findall(part)):
        return True
    return any(ch.isalpha() and not unicodedata.name(ch, "").startswith(
        ("CYRILLIC", "LATIN", "GREEK", "MATHEMATICAL")
    ) for ch in part)


def usable_part(part, row):
    lang = row["language"]
    other = "ru" if lang == "kk" else "kk"
    tokens = words(part)
    lex = markers()
    return bool(tokens & lex[lang] and not tokens & lex[other]
                and not suspicious_prose(part) and not states_result(part, row["correct_answer"])
                and not re.search(r"\d", part) and not leaks_answer(part, row["correct_answer"]))


def usable(answer, row):
    if answer is None or not 2 <= len(answer.hint_steps) <= 4:
        return False
    return all(usable_part(part, row) for part in
               (answer.diagnosis, *answer.hint_steps, answer.check_question))
