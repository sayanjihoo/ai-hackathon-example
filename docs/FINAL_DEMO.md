# Живое демо офлайн-репетитора

Подготовьте образ с `models/model.gguf` из релиза на компьютере для выступления. Сборка требует доступа к интернету для загрузки базового образа и зависимостей. Для показа подключение можно отключить.

```bash
make docker-build
docker run -d --name tutor-demo --network none --cpus=4 --memory=8g ai-tutor:dev
docker exec tutor-demo curl -fsS http://127.0.0.1:8000/health
```

Дождитесь ответа проверки готовности и запустите две демонстрационные задачи. Скрипт читает их из открытой проверки. На экране появляются ответы работающего контейнера.

```bash
python3 - <<'PY'
import csv
import json
import subprocess

fields = ("subject", "language", "task", "correct_answer", "student_answer")
with open("data/check.csv", encoding="utf-8") as source:
    rows = {row["id"]: row for row in csv.DictReader(source)}

for row_id in ("78", "20"):
    row = rows[row_id]
    print(row["task"], flush=True)
    print("→", row["student_answer"], flush=True)
    request = json.dumps({key: row[key] for key in fields}, ensure_ascii=False)
    response = subprocess.check_output(
        ["docker", "exec", "-i", "tutor-demo", "curl", "-fsS",
         "http://127.0.0.1:8000/tutor", "-H", "Content-Type: application/json",
         "--data-binary", "@-"],
        input=request.encode(),
    )
    result = json.loads(response)
    print(result["diagnosis"])
    for step in result["hint_steps"]:
        print("  •", step)
    print(result["check_question"], "\n")
PY
```

| Время | Что сказать и сделать |
| --- | --- |
| 0:00–0:25 | «Когда у школьника нет устойчивого интернета, он всё равно может получить подсказку по задаче. Репетитор работает на CPU и отвечает на языке задания». |
| 0:25–1:20 | Покажите живые ответы на казахском и русском. В казахской задаче укажите первый шаг: отличить исходную концентрацию кислоты от концентрации ионов водорода. Покажите проверочный вопрос, на который может ответить сам ученик. |
| 1:20–2:10 | Объясните архитектуру: локальная дообученная Qwen, предметные подсказки для распознанных задач и проверка текста перед выдачей. Покажите запуск с `--network none`. |
| 2:10–3:00 | Назовите метрики из отчёта релиза, который сдан. Уточните, что тест проводился на 4 CPU и 8 ГБ и что главный следующий шаг внедрения — замер на компьютере сельской школы. |

В запросе API эталон поступает от системы заданий. Ученик видит только диагноз, подсказки и вопрос для самопроверки. На вопрос о качестве приведите конкретные результаты открытого прогона и внутренней проверки новых задач.
