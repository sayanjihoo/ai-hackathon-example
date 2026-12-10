"""ИИ-репетитор: промпт -> модель -> JSON-ответ.

Бэкенды (переменная окружения TUTOR_BACKEND):
  rule      — шаблонный ответ без модели; базовая линия и проверка, что всё работает.
  hf        — transformers (локально, для отладки). Модель: MODEL_ID (имя на HF или локальная папка).
  llamacpp  — llama-server (OpenAI-совместимый API) по адресу LLAMA_URL; так работает Docker-образ.

Это КАРКАС с базовой моделью без дообучения. Дообучение, сборку GGUF, промпт и постобработку
команды делают сами в рамках правил ТЗ.
"""

from __future__ import annotations

import csv
import json
import os
import time
import re
from dataclasses import dataclass, field
from pathlib import Path

from app.concept_feedback import coaching_for
from app.misconceptions import guidance_for
from app.response_guard import safe_part
from app.leak import same_student_answer as is_same_answer, unsafe_feedback

ROOT = Path(__file__).resolve().parent.parent
SYSTEM_PROMPT = (ROOT / "prompts" / "system.txt").read_text(encoding="utf-8")
DEFAULT_MODEL_ID = "Qwen/Qwen3.5-0.8B"


@dataclass
class TutorAnswer:
    diagnosis: str
    hint_steps: list[str] = field(default_factory=list)
    check_question: str = ""

    def to_dict(self) -> dict:
        return {
            "diagnosis": self.diagnosis,
            "hint_steps": self.hint_steps,
            "check_question": self.check_question,
        }

    def text(self) -> str:
        return " ".join([self.diagnosis, *self.hint_steps, self.check_question])


# ---------------------------------------------------------------- промпт


def load_fewshot(path: Path | None = None, k: int = 2) -> list[dict]:
    """Берёт k примеров с эталонными ответами из открытого CSV для few-shot."""
    path = path or ROOT / "data" / "train.csv"
    if k <= 0 or not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("ref_diagnosis") and row.get("is_correct", "false") == "false":
                rows.append(row)
    # по одному примеру на язык, чтобы модель видела оба
    picked, seen = [], set()
    for row in rows:
        if row["language"] not in seen:
            picked.append(row)
            seen.add(row["language"])
        if len(picked) >= k:
            break
    return picked


def user_message(row: dict) -> str:
    return format_user(row, guidance_for(row))


def format_user(row, guide):
    context = ""
    if guide:
        context = "\nГипотеза для проверки: " + guide[0]
        if guide[1]:
            context += "\nВозможный шаг: " + guide[1][0]
    return (
        f"Язык: {row['language']}\nПредмет: {row['subject']}\n"
        f"Задача: {row['task']}\nВерный ответ: {row['correct_answer']}\n"
        f"Ответ ученика: {row['student_answer']}\n"
        f"Вердикт: {'верно' if is_same_answer(row['student_answer'],row['correct_answer']) else 'есть расхождение'}{context}"
    )


def reference_json(row: dict) -> str:
    return json.dumps(
        {
            "diagnosis": row["ref_diagnosis"],
            "hint_steps": [s.strip() for s in row["ref_hints"].split("|") if s.strip()],
            "check_question": row["ref_check"],
        },
        ensure_ascii=False,
    )


def build_messages(row: dict, fewshot: list[dict]) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for ex in fewshot:
        messages.append({"role": "user", "content": user_message(ex)})
        messages.append({"role": "assistant", "content": reference_json(ex)})
    messages.append({"role": "user", "content": user_message(row)})
    return messages


# ---------------------------------------------------------------- разбор ответа


def parse_answer(raw: str) -> TutorAnswer | None:
    match = re.search(r"\{.*\}", raw, flags=re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    hints = data.get("hint_steps", [])
    if not isinstance(data.get("check_question"), str):
        return None
    if not isinstance(data.get("diagnosis"), str) or not isinstance(hints, list):
        return None
    return TutorAnswer(
        data["diagnosis"].strip(),
        [h.strip() for h in hints if isinstance(h, str) and h.strip()],
        str(data.get("check_question", "")).strip(),
    )


# ---------------------------------------------------------------- бэкенды


class RuleBackend:
    """Без модели: общий шаблон. Нужен, чтобы проверить, что сервис и бенч работают."""

    def generate(self, row: dict, fewshot: list[dict]) -> str:
        kk = row["language"] == "kk"
        if is_same_answer(row["student_answer"], row["correct_answer"]):
            ans = TutorAnswer(
                "Жауабың дұрыс." if kk else "Ответ верный.",
                [
                    (
                        "Шешу қадамдарын тағы бір рет түсіндіріп көр."
                        if kk
                        else "Попробуй ещё раз объяснить шаги своего решения."
                    )
                ],
                (
                    "Осы тәсіл басқа сандармен де жұмыс істей ме?"
                    if kk
                    else "Сработает ли твой способ с другими числами?"
                ),
            )
        else:
            ans = TutorAnswer(
                (
                    "Жауабың дұрыс емес: шешудің бір қадамында қате бар."
                    if kk
                    else "Ответ неверный: в одном из шагов решения есть ошибка."
                ),
                [
                    (
                        "Тапсырманың шартын қайта оқы."
                        if kk
                        else "Перечитай условие задачи."
                    ),
                    (
                        "Әр қадамды жеке тексер."
                        if kk
                        else "Проверь каждый шаг по отдельности."
                    ),
                ],
                (
                    "Қай қадамда қателескеніңді таба аласың ба?"
                    if kk
                    else "На каком шаге могла появиться ошибка?"
                ),
            )
        return json.dumps(ans.to_dict(), ensure_ascii=False)


class HFBackend:
    """transformers. На CPU медленно — для отладки; метрики считайте через llamacpp."""

    def __init__(self):
        import torch
        from transformers import AutoTokenizer

        model_id = os.getenv("MODEL_ID", DEFAULT_MODEL_ID)
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        try:
            from transformers import AutoModelForCausalLM

            model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=dtype)
        except (ValueError, KeyError):
            # Qwen3.5 опубликована как image-text-to-text; текстовую часть грузим так
            from transformers import AutoModelForImageTextToText

            model = AutoModelForImageTextToText.from_pretrained(
                model_id, torch_dtype=dtype
            )
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = model.to(self.device).eval()
        self.max_new_tokens = int(os.getenv("MAX_NEW_TOKENS", "256"))

    def generate(self, row: dict, fewshot: list[dict]) -> str:
        import torch

        prompt = self.tokenizer.apply_chat_template(
            build_messages(row, fewshot),
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        with torch.no_grad():
            out = self.model.generate(
                **inputs, max_new_tokens=self.max_new_tokens, do_sample=False
            )
        return self.tokenizer.decode(
            out[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True
        )


SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["diagnosis", "hint_steps", "check_question"],
    "properties": {
        "diagnosis": {"type": "string"},
        "check_question": {"type": "string"},
        "hint_steps": {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {"type": "string"},
        },
    },
}


class LlamaCppBackend:
    def __init__(self):
        import requests

        self.requests = requests
        self.url = (
            os.getenv("LLAMA_URL", "http://127.0.0.1:8081") + "/v1/chat/completions"
        )
        self.max_tokens = int(os.getenv("MAX_NEW_TOKENS", "220"))

    def generate(self, row, fewshot, *, timeout=7.5, retry=False):
        try:
            response = self.requests.post(
                self.url,
                timeout=timeout,
                json={
                    "messages": build_messages(row, fewshot),
                    "cache_prompt": True,
                    "temperature": 0.3 if retry else 0,
                    "seed": 43 if retry else 42,
                    "max_tokens": self.max_tokens,
                    "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": "tutor", "schema": SCHEMA},
                    },
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except self.requests.exceptions.Timeout:
            return ""


BACKENDS = {"rule": RuleBackend, "hf": HFBackend, "llamacpp": LlamaCppBackend}


class Tutor:
    def __init__(self, backend: str | None = None, fewshot_k: int | None = None):
        name = backend or os.getenv("TUTOR_BACKEND", "rule")
        self.backend = BACKENDS[name]()
        k = int(os.getenv("FEWSHOT_K", "0")) if fewshot_k is None else fewshot_k
        self.fewshot = load_fewshot(k=k)

    def answer(self, row: dict) -> tuple[TutorAnswer | None, str]:
        """Возвращает (разобранный ответ или None, сырой текст модели)."""
        deadline = time.monotonic() + 7.8
        raw = self.backend.generate(row, self.fewshot)
        answer = parse_answer(raw)
        if isinstance(self.backend, LlamaCppBackend) and (
            answer is None
            or any(
                not safe_part(p, row)
                for p in [answer.diagnosis, *answer.hint_steps, answer.check_question]
            )
        ):
            remaining = deadline - time.monotonic()
            if remaining > 2:
                revised = self.backend.generate(
                    row, self.fewshot, timeout=remaining, retry=True
                )
                replacement = parse_answer(revised)
                if replacement:
                    answer, raw = replacement, revised
        kk = row["language"] == "kk"
        coaching = coaching_for(row)
        generic = (
            (
                "Шешу тәсіліңді есептің шартымен салыстыр.",
                [
                    "Берілген және ізделетін шамаларды ажырат.",
                    "Таңдаған ережеңнің қолданылу шартын тексер.",
                ],
                "Нәтиженің шартқа сай екенін қалай тексересің?",
            )
            if kk
            else (
                "Сверь выбранный способ с условием задачи.",
                [
                    "Выдели известные данные и то, что нужно найти.",
                    "Проверь условия применения выбранного правила.",
                ],
                "Как проверить результат по исходному условию?",
            )
        )
        diagnosis, steps, question = generic
        if coaching:
            if not unsafe_feedback(coaching.diagnosis, row):
                diagnosis = coaching.diagnosis
            steps = [p for p in coaching.steps if not unsafe_feedback(p, row)] + list(
                steps
            )
            if not unsafe_feedback(coaching.question, row):
                question = coaching.question
        guide = guidance_for(row)
        if guide and guide[1]:
            diagnosis = guide[0]
            steps = list(guide[1]) + steps
            question = guide[2]
        correct = is_same_answer(row["student_answer"], row["correct_answer"])
        if answer and safe_part(answer.diagnosis, row):
            # A model's speculative diagnosis cannot override an independently correct verdict.
            if not correct and not re.search(
                r"ответ верный|ответ правильный|жауабың дұрыс[.!]",
                answer.diagnosis,
                re.I,
            ):
                diagnosis = answer.diagnosis
        if correct:
            diagnosis = ("Жауабың дұрыс. " if kk else "Ответ верный. ") + diagnosis
        kept = []
        for part in (answer.hint_steps if answer else []):
            if safe_part(part, row) and part not in kept:
                kept.append(part)
        for step in steps:
            if len(kept) >= 2:
                break
            if step not in kept and not unsafe_feedback(step, row):
                kept.append(step)
        if (
            answer
            and answer.check_question.endswith("?")
            and safe_part(answer.check_question, row)
        ):
            question = answer.check_question
        return TutorAnswer(diagnosis, kept[:4], question), raw
