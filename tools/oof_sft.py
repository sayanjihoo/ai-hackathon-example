"""Build tutor training examples using only the other folds' labels and exemplars."""
import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from app.firewall import equivalent, unsafe
from app.misconceptions import Index, guidance_from
from app.tutor import SYSTEM_PROMPT, format_user, reference_json
from tools.build_library import library_from


def fold(row):
    # Identical questions stay together irrespective of pupil response.
    key = ' '.join(row['task'].casefold().split())
    return int(hashlib.sha256(key.encode()).hexdigest(),16) % 5


def build():
    with Path('data/train.csv').open() as source:
        rows=list(csv.DictReader(source))
    result=[]
    stats=Counter()
    rng=random.Random(421)
    for f in range(5):
        other=[r for r in rows if fold(r)!=f and r['is_correct']=='false']
        index=Index(other)
        library=library_from(other)
        examples={r['id']:r for r in other}
        for r in rows:
            if fold(r)!=f: continue
            target=json.loads(reference_json(r))
            parts=[target['diagnosis'],*target['hint_steps'],target['check_question']]
            if not 2<=len(target['hint_steps'])<=4 or any(not p or unsafe(p,r) for p in parts):continue
            guide=None
            if not equivalent(r['student_answer'],r['correct_answer']) and rng.random()>=0.15:
                guide=guidance_from(r,index,library,examples)
            messages=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':format_user(r,guide)}]
            result.append((messages,json.dumps(target,ensure_ascii=False,separators=(',',':'))))
            stats[(r['language'],bool(guide))]+=1
    rng.shuffle(result)
    print('OOF:',dict(stats),flush=True)
    assert all(stats[(lang,True)]>=40 for lang in ('ru','kk'))
    return result
