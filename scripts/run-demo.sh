#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

if ! command -v docker >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
  printf '%s\n' 'Запустите Docker Desktop и повторите команду.' >&2
  exit 1
fi

model='models/model.gguf'
model_sha='a40a8d67da47f002a6537e1d392d566f3d7f7260da2de74e13faeebae82feb43'
model_url='https://github.com/sayanjihoo/ai-hackathon-example/releases/download/hackathon-v2/model.gguf'
verify_model() {
  printf '%s  %s\n' "$model_sha" "$1" | shasum -a 256 -c - >/dev/null
}
if [[ ! -f "$model" ]]; then
  printf '%s\n' 'Загружаю модель. Объём файла — около 812 МБ.'
  mkdir -p models
  temporary_model="$(mktemp models/.model-download.XXXXXX)"
  trap 'rm -f "$temporary_model"' EXIT
  curl -fL --retry 2 "$model_url" -o "$temporary_model"
  verify_model "$temporary_model"
  mv "$temporary_model" "$model"
  trap - EXIT
fi
verify_model "$model"

docker build --platform linux/amd64 -t qadam-tutor-demo .
printf '%s\n' 'После загрузки модели откройте http://localhost:8000'
exec docker run --rm --platform linux/amd64 --cpus=4 --memory=8g --memory-swap=8g \
  -p 127.0.0.1:8000:8000 qadam-tutor-demo
