import csv
import json
import random
import sys
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForImageTextToText, AutoTokenizer, set_seed

repo, work = map(Path, sys.argv[1:3])
short_run = sys.argv[3] == 'True'
sys.path.insert(0, str(repo))
from app.leak import leaks_answer
from app.tutor import reference_json, user_message

set_seed(42)
model_id = 'Qwen/Qwen3.5-0.8B'
revision = '2fc06364715b967f1860aea9cf38778875588b17'
tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
base = AutoModelForImageTextToText.from_pretrained(model_id, revision=revision, dtype=torch.float16).to('cuda')
targets = [name for name, _ in base.named_modules() if 'visual' not in name and name.endswith(('.q_proj', '.v_proj', '.o_proj'))]
assert targets, 'Не найдены языковые слои'
model = get_peft_model(base, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, target_modules=targets))
model.print_trainable_parameters()
model.train()
from tools.oof_sft import build
samples=[]
for messages, reference in build():
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    prefix = tokenizer.encode(prompt, add_special_tokens=False)
    response = tokenizer.encode(reference, add_special_tokens=False) + [tokenizer.eos_token_id]
    if len(prefix)+len(response)<=1024:
        samples.append((prefix+response, [-100]*len(prefix)+response))
    if short_run and len(samples)==16:
        break
assert samples, 'Нет примеров для обучения'
print('Примеры:', len(samples))
optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=1e-4)
scaler = torch.amp.GradScaler('cuda')
for start in range(0, len(samples), 4):
    group = samples[start:start + 4]
    optimizer.zero_grad(set_to_none=True)
    for ids, labels in group:
        with torch.autocast('cuda', dtype=torch.float16):
            loss = model(input_ids=torch.tensor([ids], device='cuda'), labels=torch.tensor([labels], device='cuda'), use_cache=False).loss
        if not torch.isfinite(loss):
            raise ValueError('Нечисловой loss')
        scaler.scale(loss / len(group)).backward()
    scaler.step(optimizer)
    scaler.update()
    if short_run or start % 64 == 0:
        print(start, float(loss.detach()))
merged = work / 'merged'
model.merge_and_unload().save_pretrained(merged)
tokenizer.save_pretrained(merged)
(work / 'training.json').write_text(json.dumps(dict(samples=len(samples), revision=revision)))
