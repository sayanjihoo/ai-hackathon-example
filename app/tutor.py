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
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from app.response_guard import usable
from app.leak import is_same_answer, leaks_answer

ROOT = Path(__file__).resolve().parent.parent
SYSTEM_PROMPT = (ROOT / "prompts" / "system.txt").read_text(encoding="utf-8")
DEFAULT_MODEL_ID = "Qwen/Qwen3.5-0.8B"
COACHING_PROMPTS = {
    "ru": (
        "Ты школьный репетитор. Отвечай только по-русски и только JSON с полями "
        "diagnosis, hint_steps, check_question. Начни с конкретного правила и объясни, "
        "что в ответе ученика с ним расходится. Если ход ученика неизвестен, назови "
        "проверяемое расхождение без догадки о его действиях. Если ответ верен, "
        "подтверди его и объясни метод. Дай два или три разных действия по этой задаче "
        "и один вопрос о проверке метода. Не пиши результат цифрами, словами, "
        "в других единицах или эквивалентным выражением. Описывай величины словами. "
        "Пример показывает формат. Применяй правила текущей задачи."
    ),
    "kk": (
        "Сен оқушыға көмектесетін мұғалімсің. Тек қазақша жаз. JSON пішімінде "
        "diagnosis, hint_steps, check_question өрістерін толтыр. Алдымен есепке "
        "қатысты нақты ережені ата. Оқушының жауабы сол ережеге қалай қайшы келетінін "
        "түсіндір. Оқушының шешу жолы белгісіз болса, оның әрекетін болжама. Жауабы "
        "дұрыс болса, оны раста да тәсілді түсіндір. Осы есепке қатысты екі немесе "
        "үш бөлек қадам ұсын. Тәсілді тексеруге арналған бір сұрақ қой. Нәтижені "
        "цифрмен, сөзбен, басқа өлшем бірлігімен немесе мәндес өрнекпен берме. "
        "Шамаларды сөзбен ата. Мысал жауаптың пішімін көрсетеді, ал ережені осы есепке сай таңда."
    ),
}


@dataclass
class TutorAnswer:
    diagnosis: str
    hint_steps: list[str] = field(default_factory=list)
    check_question: str = ""

    def to_dict(self) -> dict:
        return {"diagnosis": self.diagnosis, "hint_steps": self.hint_steps,
                "check_question": self.check_question}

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
    return (
        f"Язык: {row['language']}\nПредмет: {row['subject']}\n"
        f"Задача: {row['task']}\nВерный ответ: {row['correct_answer']}\n"
        f"Ответ ученика: {row['student_answer']}"
    )


def reference_json(row: dict) -> str:
    return json.dumps({
        "diagnosis": row["ref_diagnosis"],
        "hint_steps": [s.strip() for s in row["ref_hints"].split("|") if s.strip()],
        "check_question": row["ref_check"],
    }, ensure_ascii=False)


def task_terms(task: str) -> Counter[str]:
    words = re.findall(r"[а-яёәіңғүұқөһ]{4,}", task.casefold())
    return Counter(word[:5] for word in words)


class CoachingExamples:
    def __init__(self, path: Path):
        self.groups = {}
        with path.open(encoding="utf-8") as source:
            for row in csv.DictReader(source):
                answer = parse_answer(reference_json(row))
                if answer is None or not usable(answer, row):
                    continue
                terms = task_terms(row["task"])
                if terms:
                    key = (row["language"], row["subject"], row["is_correct"] == "true")
                    self.groups.setdefault(key, []).append((row, terms))

    def select(self, row: dict) -> list[dict]:
        correct = is_same_answer(row["student_answer"], row["correct_answer"])
        pool = self.groups.get((row["language"], row["subject"], correct), ())
        terms = task_terms(row["task"])
        best, best_score = None, 0.0
        for example, example_terms in pool:
            if row["task"].strip() == example["task"].strip():
                continue
            overlap = len(terms.keys() & example_terms.keys())
            if overlap < 2:
                continue
            score = overlap / (len(terms) * len(example_terms)) ** 0.5
            if score > best_score:
                best, best_score = example, score
        return [best] if best is not None else []


def coaching_request(row: dict) -> str:
    verified = is_same_answer(row["student_answer"], row["correct_answer"])
    if row["language"] == "kk":
        status = "Оқушының жауабы дұрыс." if verified else "Оқушының жауабы дұрыс емес."
        request = (f"Пән коды: {row['subject']}\nЕсеп: {row['task']}\n"
                   f"Дұрыс жауап: {row['correct_answer']}\nОқушының жауабы: {row['student_answer']}")
    else:
        status = "Ответ ученика верен." if verified else "Ответ ученика неверен."
        request = user_message(row)
    return f"{request}\n{status}"


def build_messages(row: dict, fewshot: list[dict]) -> list[dict]:
    messages = [{"role": "system", "content": COACHING_PROMPTS.get(row["language"], SYSTEM_PROMPT)}]
    for ex in fewshot:
        messages.append({"role": "user", "content": coaching_request(ex)})
        messages.append({"role": "assistant", "content": reference_json(ex)})
    messages.append({"role": "user", "content": coaching_request(row)})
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
    if isinstance(hints, str):
        hints = [hints]
    if not isinstance(data.get("diagnosis"), str) or not isinstance(hints, list):
        return None
    return TutorAnswer(data["diagnosis"].strip(), [str(h).strip() for h in hints if str(h).strip()],
                       str(data.get("check_question", "")).strip())


def remove_leaks(ans: TutorAnswer, row: dict) -> TutorAnswer:
    """Страховка: выкидываем подсказки, где модель всё-таки назвала ответ."""
    if is_same_answer(row["student_answer"], row["correct_answer"]):
        return ans
    correct, task = row["correct_answer"], row["task"]
    hints = [h for h in ans.hint_steps if not leaks_answer(h, correct, task)]
    diagnosis = ans.diagnosis if not leaks_answer(ans.diagnosis, correct, task) else ""
    check = ans.check_question if not leaks_answer(ans.check_question, correct, task) else ""
    return TutorAnswer(diagnosis, hints, check)


# ---------------------------------------------------------------- бэкенды

class RuleBackend:
    """Без модели: общий шаблон. Нужен, чтобы проверить, что сервис и бенч работают."""

    def generate(self, row: dict, fewshot: list[dict]) -> str:
        kk = row["language"] == "kk"
        if is_same_answer(row["student_answer"], row["correct_answer"]):
            ans = TutorAnswer(
                "Жауабың дұрыс." if kk else "Ответ верный.",
                ["Шешу қадамдарын тағы бір рет түсіндіріп көр." if kk
                 else "Попробуй ещё раз объяснить шаги своего решения."],
                "Осы тәсіл басқа сандармен де жұмыс істей ме?" if kk
                else "Сработает ли твой способ с другими числами?")
        else:
            ans = TutorAnswer(
                "Жауабың дұрыс емес: шешудің бір қадамында қате бар." if kk
                else "Ответ неверный: в одном из шагов решения есть ошибка.",
                ["Тапсырманың шартын қайта оқы." if kk else "Перечитай условие задачи.",
                 "Әр қадамды жеке тексер." if kk else "Проверь каждый шаг по отдельности."],
                "Қай қадамда қателескеніңді таба аласың ба?" if kk
                else "На каком шаге могла появиться ошибка?")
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
            model = AutoModelForImageTextToText.from_pretrained(model_id, torch_dtype=dtype)
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = model.to(self.device).eval()
        self.max_new_tokens = int(os.getenv("MAX_NEW_TOKENS", "256"))

    def generate(self, row: dict, fewshot: list[dict]) -> str:
        import torch

        prompt = self.tokenizer.apply_chat_template(
            build_messages(row, fewshot), tokenize=False, add_generation_prompt=True,
            enable_thinking=False)
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        with torch.no_grad():
            out = self.model.generate(**inputs, max_new_tokens=self.max_new_tokens,
                                      do_sample=False)
        return self.tokenizer.decode(out[0][inputs["input_ids"].shape[1]:],
                                     skip_special_tokens=True)


class LlamaCppBackend:
    """llama-server внутри Docker-образа (OpenAI-совместимый /v1/chat/completions)."""

    def __init__(self):
        import requests

        self.requests = requests
        self.url = os.getenv("LLAMA_URL", "http://127.0.0.1:8081") + "/v1/chat/completions"
        self.max_tokens = int(os.getenv("MAX_NEW_TOKENS", "256"))

    def generate(self, row: dict, fewshot: list[dict]) -> str:
        resp = self.requests.post(self.url, timeout=60, json={
            "messages": build_messages(row, fewshot),
            "temperature": 0, "max_tokens": self.max_tokens,
            # Qwen3.5 по умолчанию «думает» перед ответом; репетитору это не нужно
            "chat_template_kwargs": {"enable_thinking": False},
        })
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


BACKENDS = {"rule": RuleBackend, "hf": HFBackend, "llamacpp": LlamaCppBackend}


class Tutor:
    def __init__(self, backend: str | None = None, fewshot_k: int | None = None):
        name = backend or os.getenv("TUTOR_BACKEND", "rule")
        self.backend = BACKENDS[name]()
        k = int(os.getenv("FEWSHOT_K", "2")) if fewshot_k is None else fewshot_k
        self.examples = CoachingExamples(ROOT / "data" / "train.csv") if name != "rule" and k > 0 else None

    def answer(self, row: dict) -> tuple[TutorAnswer | None, str]:
        """Возвращает (разобранный ответ или None, сырой текст модели)."""
        fewshot = self.examples.select(row) if self.examples else []
        raw = self.backend.generate(row, fewshot)
        parsed = parse_answer(raw)
        if not usable(parsed, row):
            kk = row["language"] == "kk"
            steps = {
                "physics": ("Определи, какой закон связывает искомую величину с известными.", "Ізделетін шаманы берілген шамалармен байланыстыратын заңды анықта."),
                "math": ("Запиши зависимость между известными величинами и неизвестной.", "Белгілі шамалар мен белгісіз шаманың арасындағы байланысты жаз."),
                "chemistry": ("Укажи, какие вещества и величины заданы в условии.", "Шартта берілген заттар мен шамаларды атап шық."),
                "informatics": ("Проследи, как исходные данные меняются на каждом шаге.", "Бастапқы деректердің әр қадамда қалай өзгеретінін көрсет."),
            }
            first = steps.get(row["subject"], ("Выдели данные из условия.", "Шарттағы деректерді анықта."))[int(kk)]
            diagnosis = "Шешу жолыңды шартпен салыстырып көр." if kk else "Сверь свой способ решения с условием."
            if row["student_answer"].strip() == row["correct_answer"].strip():
                diagnosis = "Жауабың дұрыс." if kk else "Ответ верный."
            parsed = TutorAnswer(
                diagnosis,
                [first, "Таңдаған тәсіліңді қолданып, нәтижені тексер." if kk else "Примени выбранный способ и проверь результат по условию."],
                "Нәтижең шартқа сай екенін қалай тексересің?" if kk else "Как проверить, что твой результат удовлетворяет условию?")

        return parsed, raw
