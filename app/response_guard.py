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


def safe_part(text, row):
    from app.leak import unsafe_feedback
    if not isinstance(text,str) or not text.strip() or unsafe_feedback(text,row):
        return False
    if re.search(r"[0-9=]|[A-Za-z]{3,}",text):
        return False
    lang = row["language"]
    other = "ru" if lang=="kk" else "kk"
    lex = markers()
    for sentence in re.split(r"[.!?;]+", text):
        if not sentence.strip():
            continue
        tokens = words(sentence)
        if not tokens & lex[lang] or tokens & lex[other]:
            return False
        if lang=="ru" and re.search(r"[әіңғүұқөһ]", sentence.lower()):
            return False
    return True
