"""Summarize an unmodified BENCH_REPORT.md using a local Qwen tokenizer.json."""

import argparse
import json
import re
import statistics
from pathlib import Path

from tokenizers import Tokenizer


def read_answers(report):
    blocks = re.split(r"^### \[(\d+)\] ([a-z]+), (ru|kk)$", report, flags=re.M)
    for i in range(1, len(blocks), 4):
        identifier, subject, lang, body = blocks[i : i + 4]
        match = re.search(
            r"Проверки: JSON: (да|нет), утечка: (да|нет), язык: (да|нет), ([\d.]+) с",
            body,
        )
        if not match:
            continue
        dt = float(match[4])
        diagnosis = re.search(r"^- Диагноз: (.+)$", body, re.M)
        steps = re.findall(r"^- Шаг \d+: (.+)$", body, re.M)
        question = re.search(r"^- Проверочный вопрос: (.+)$", body, re.M)
        if not (diagnosis and steps and question):
            continue
        yield identifier, subject, lang, dt, match.groups()[:3], dict(
            diagnosis=diagnosis[1], hint_steps=steps, check_question=question[1]
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("tokenizer", type=Path)
    args = parser.parse_args()
    tok = Tokenizer.from_file(str(args.tokenizer))
    rates = []
    slow = 0
    for _, _, _, elapsed, checks, answer in read_answers(args.report.read_text()):
        slow += elapsed > 30
        if checks == ("да", "нет", "да") and elapsed > 0 and elapsed <= 30:
            # Fix serialization across candidates; GUI formatting must not affect comparison.
            text = json.dumps(answer, ensure_ascii=False, separators=(",", ":"))
            rates.append(len(tok.encode(text, add_special_tokens=False).ids) / elapsed)
    print(
        json.dumps(
            dict(
                included=len(rates),
                over_30s=slow,
                local_median_tokens_per_second=(
                    statistics.median(rates) if rates else None
                ),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
