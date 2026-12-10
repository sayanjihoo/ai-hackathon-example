"""Run from repository root: python -m tools.build_library"""

import csv
import json
import random
import statistics
import time
from collections import defaultdict
from pathlib import Path
from app.misconceptions import Index
from app.firewall import unsafe


def rows(path):
    with Path(path).open(encoding="utf-8") as f:
        return [
            r
            for r in csv.DictReader(f)
            if r["error_type"] and r["is_correct"] == "false"
        ]


def evaluate(train, test):
    index = Index(train)
    accepted = correct = 0
    times = []
    for row in test:
        start = time.perf_counter()
        choice = index.predict(row)
        times.append(1000 * (time.perf_counter() - start))
        accepted += choice is not None
        correct += choice == row["error_type"]
    return [len(test), accepted, correct, statistics.median(times)]


def library_from(train):
    library = defaultdict(lambda: defaultdict(list))
    for row in train:
        if not unsafe(row["ref_diagnosis"], row):
            library[row["error_type"]][row["language"]].append(row)
    curated = json.loads(Path("tools/descriptions.json").read_text())
    out = {}
    for label in sorted({r["error_type"] for r in train}):
        record = {
            "topics": sorted({r["topic"] for r in train if r["error_type"] == label}),
            "subjects": sorted(
                {r["subject"] for r in train if r["error_type"] == label}
            ),
        }
        for lang in ["ru", "kk"]:
            candidates = library[label][lang]
            by_diagnosis = defaultdict(list)
            for r in candidates:
                by_diagnosis[r["ref_diagnosis"]].append(r)
            ordered = sorted(
                by_diagnosis, key=lambda d: (-len(by_diagnosis[d]), len(d), d)
            )
            record[lang] = {
                "description": ordered[0] if ordered else curated.get(label, {}).get(lang),
                "train_example_ids": [
                    r["id"]
                    for r in train
                    if r["error_type"] == label and r["language"] == lang
                ][:3],
            }
        out[label] = record
    return out


def main():
    train = rows("data/train.csv")
    random.Random(26).shuffle(train)
    out=library_from(train)
    Path("assets").mkdir(exist_ok=True)
    Path("assets/misconceptions.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    )
    folds = [
        evaluate([r for j, r in enumerate(train) if j % 5 != i], train[i::5])
        for i in range(5)
    ]
    topics = sorted({r["topic"] for r in train})
    random.Random(26).shuffle(topics)
    unseen = set(topics[::5])
    result = {
        "classes": len(out),
        "folds": folds,
        "topic_holdout": evaluate(
            [r for r in train if r["topic"] not in unseen],
            [r for r in train if r["topic"] in unseen],
        ),
        "check": evaluate(train, rows("data/check.csv")),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
