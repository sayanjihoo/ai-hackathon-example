"""Nearest neighbours over numeric-masked character n-grams; no runtime ML dependency."""

import math
import re
from collections import Counter, defaultdict
from app.firewall import quantity, clean


def grams(text):
    task = re.sub(r"[\d₀-₉]+(?:[.,]\d+)?", "#", clean(text))
    return {task[i : i + n] for n in (3, 4, 5) for i in range(len(task) - n + 1)}


def relations(row):
    a, b = (quantity(row[k]) for k in ("student_answer", "correct_answer"))
    if not a or not b or a[0] != b[0]:
        return set()
    a, b = a[1], b[1]
    tags = set()
    if a == -b:
        tags.add("sign")
    if abs(a - b) == 1:
        tags.add("one")
    if b and a / b in {2, 8, 10, 100, 1000}:
        tags.add("scale" + str(a / b))
    if a and b / a in {2, 8, 10, 100, 1000}:
        tags.add("inverse" + str(b / a))
    if any(
        quantity(x) == ("scalar", a)
        for x in re.findall(r"-?\d+(?:[.,]\d+)?", row["task"])
    ):
        tags.add("copies_input")
    return tags


class Index:
    def __init__(self, rows):
        self.rows = rows
        self.postings = defaultdict(list)
        self.weights = {}
        self.norms = []
        self.tags = []
        self.signatures = []
        cache = {}
        for i, row in enumerate(rows):
            key = (row["subject"], row["language"])
            signature = (key, frozenset(grams(row["task"])))
            if signature not in cache:
                cache[signature] = len(self.signatures)
                self.signatures.append(signature)
            self.tags.append(relations(row))
            self.postings[cache[signature]].append(i)
        counts = Counter(g for _, gs in self.signatures for g in gs)
        self.weights = {
            g: (1 + math.log((1 + len(self.signatures)) / (1 + n))) ** 2
            for g, n in counts.items()
        }
        self.norms = [sum(self.weights[g] for g in gs) for _, gs in self.signatures]
        self.unseen = (1 + math.log(1 + len(self.signatures))) ** 2

    def predict(self, row):
        gs = grams(row["task"])
        norm = sum(self.weights.get(g, self.unseen) for g in gs)
        tags = relations(row)
        key = (row["subject"], row["language"])
        nearest = []
        for i, (bucket, other) in enumerate(self.signatures):
            if bucket != key:
                continue
            sim = sum(self.weights[g] for g in (gs & other)) / max(
                1, math.sqrt(norm * self.norms[i])
            )
            if sim < 0.65:
                continue
            for j in self.postings[i]:
                union = tags | self.tags[j]
                similarity = len(tags & self.tags[j]) / len(union) if union else 0.5
                nearest.append((sim * (0.8 + 0.2 * similarity), j))
        if not nearest:
            return None
        nearest.sort(reverse=True)
        votes = Counter()
        for score, j in nearest[:5]:
            votes[self.rows[j]["error_type"]] += score
        label, weight = votes.most_common(1)[0]
        if weight / sum(votes.values()) < 0.8:
            return None
        return label


from functools import lru_cache
from pathlib import Path
import csv
import json


@lru_cache(maxsize=1)
def resources():
    root = Path(__file__).resolve().parents[1]
    with (root / "data/train.csv").open(encoding="utf-8") as source:
        rows = [
            r
            for r in csv.DictReader(source)
            if r["is_correct"] == "false" and r["error_type"]
        ]
    return (
        Index(rows),
        json.loads((root / "assets/misconceptions.json").read_text()),
        {r["id"]: r for r in rows},
    )


@lru_cache(maxsize=128)
def guidance(subject, language, task, student, correct):
    from app.firewall import equivalent, unsafe

    if equivalent(student, correct):
        return None
    row = dict(
        subject=subject,
        language=language,
        task=task,
        student_answer=student,
        correct_answer=correct,
    )
    return guidance_from(row, *resources())


def guidance_from(row, index, library, examples):
    from app.firewall import unsafe
    language = row["language"]
    label = index.predict(row)
    if label is None:
        return None
    entry = library[label][language]
    description = entry["description"]
    if not description or unsafe(description, row) or re.search(r"\d", description):
        return None
    # Exemplars are teaching actions only. Copy no task, pupil answer, or numeric correction.
    for id_ in entry["train_example_ids"]:
        example = examples[id_]
        steps = tuple(s.strip() for s in example["ref_hints"].split("|"))
        question = example["ref_check"].strip()
        if (
            2 <= len(steps) <= 4
            and question.endswith("?")
            and all(
                s and not unsafe(s, row) and not re.search(r"\d", s)
                for s in (*steps, question)
            )
        ):
            return description, steps, question
    return description, (), ""


def guidance_for(row):
    return guidance(
        *(
            row[key]
            for key in (
                "subject",
                "language",
                "task",
                "student_answer",
                "correct_answer",
            )
        )
    )
