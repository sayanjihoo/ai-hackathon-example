"""Produce a reproducible blinded bilingual review sheet and paired latency summary."""
import csv
import json
import math
import random
import statistics
import sys
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def main(folder):
    rows = list(csv.DictReader(Path('data/check.csv').open()))
    outputs = {}
    for name in ('baseline','candidate'):
        answers = read(folder / f'{name}.json')['answers']
        outputs[name] = {a['id']:a for a in answers}
        assert len(outputs[name]) == len(answers) == len(rows)
    rng = random.Random(709)
    labels = {}
    review = []
    for row in rows:
        idx = row['id']
        if idx not in {'8','32','94','37','17','68','30','73','54','14',
                       '65','4','93','95','96','12','41','49','34','36'}:
            continue
        variants = list(outputs)
        rng.shuffle(variants)
        labels[idx] = variants
        review.append(dict(id=idx, lang=row['language'], task=row['task'],
                           student=row['student_answer'], correct=row['correct_answer'],
                           reference=row['ref_diagnosis'],
                           A=outputs[variants[0]][idx]['answer'], B=outputs[variants[1]][idx]['answer']))
    for name,data in [('review',review),('key',labels)]:
        (folder / f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    for lang in ('ru','kk'):
        ids = [r['id'] for r in rows if r['language']==lang]
        for name,output in outputs.items():
            latencies=sorted(output[i]['latency'] for i in ids)
            print(lang,name,len(ids),round(statistics.mean(latencies),3),
                  round(latencies[math.ceil(0.95*len(ids))-1],3),
                  sum(output[i]['leak'] for i in ids))
    assert len(review) == 20


if __name__ == '__main__':
    main(Path(sys.argv[1]))
