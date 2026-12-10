import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

repo=Path(__file__).resolve().parents[1]
work=Path(tempfile.mkdtemp(prefix="oof-"))
llama=work/"llama.cpp"
output=Path("/kaggle/working")
SHORT_RUN=False
COMMIT=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()

def run(*args, **kwargs):
    subprocess.run(list(map(str, args)), check=True, **kwargs)

run(sys.executable, '-c', "import torch; assert torch.cuda.is_available(), 'Включите GPU'; print(torch.__version__, torch.cuda.get_device_name(), flush=True)")
run('git', 'clone', '-q', '--depth', '1', '--branch', 'b13075', 'https://github.com/ggml-org/llama.cpp', llama)
environment = work / 'venv'
run(sys.executable, '-m', 'venv', '--system-site-packages', '--without-pip', environment)
python = environment / 'bin/python'
run(python, '-c', 'import torch; print(torch.__version__, torch.cuda.is_available(), flush=True)')
run(sys.executable, '-m', 'pip', '--python', python, 'install',
    'numpy==2.2.6', 'scipy==1.15.3', 'transformers>=5.3,<6',
    'peft>=0.18,<1', 'torchao>=0.17,<1', 'accelerate', 'sentencepiece', 'protobuf', llama / 'gguf-py')
run(python, '-c', "import numpy, scipy.sparse, gguf; from transformers import AutoTokenizer, AutoModelForImageTextToText; from peft import LoraConfig; print('Imports OK', numpy.__version__, flush=True)")
run(python,'-u',repo/'tools/train_oof.py',repo,work,SHORT_RUN)
meta=json.loads((work/'training.json').read_text())
merged=work/'merged'
destination = output / ('smoke-model.gguf' if SHORT_RUN else 'model.gguf')
candidate = work / 'candidate.gguf'
run(python, llama / 'convert_hf_to_gguf.py', merged, '--outfile', candidate, '--outtype', 'q8_0')
with candidate.open('rb') as f:
    assert f.read(4) == b'GGUF'
    f.seek(0)
    digest = hashlib.file_digest(f, 'sha256').hexdigest()
shutil.copyfile(candidate, destination)
print(json.dumps(dict(short_run=SHORT_RUN, samples=meta['samples'], model_revision=meta['revision'], commit=COMMIT, sha256=digest, bytes=destination.stat().st_size), indent=2))

(output/'run.json').write_text(json.dumps(dict(samples=meta['samples'],commit=COMMIT,sha256=digest)))
