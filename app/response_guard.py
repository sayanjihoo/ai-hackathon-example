"""Conservative checks on generated prose, independent of competition metrics."""
import csv
import re
from functools import lru_cache
from pathlib import Path

from app.leak import leaks_answer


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


def usable(answer, row):
    if answer is None or not 2 <= len(answer.hint_steps) <= 4:
        return False
    lang = row["language"]
    other = "ru" if lang == "kk" else "kk"
    lex = markers()
    for part in (answer.diagnosis, *answer.hint_steps, answer.check_question):
        tokens = words(part)
        if not tokens & lex[lang] or tokens & lex[other]:
            return False
        if re.search(r"\d", part) or leaks_answer(part, row["correct_answer"]):
            return False
    return True
