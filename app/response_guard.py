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


def usable_part(part, row):
    lang = row["language"]
    other = "ru" if lang == "kk" else "kk"
    tokens = words(part)
    lex = markers()
    return bool(tokens & lex[lang] and not tokens & lex[other]
                and not re.search(r"\d", part) and not leaks_answer(part, row["correct_answer"]))


def usable(answer, row):
    if answer is None or not 2 <= len(answer.hint_steps) <= 4:
        return False
    return all(usable_part(part, row) for part in
               (answer.diagnosis, *answer.hint_steps, answer.check_question))
