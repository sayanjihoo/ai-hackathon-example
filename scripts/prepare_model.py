"""Fetch and verify the published weights before building the offline image."""
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

URL = "https://github.com/sayanjihoo/ai-hackathon-example/releases/download/hackathon-v7/model.gguf"
SHA256 = "a40a8d67da47f002a6537e1d392d566f3d7f7260da2de74e13faeebae82feb43"
MODEL = Path(__file__).resolve().parents[1] / "models/model.gguf"


def digest(path):
    with path.open("rb") as stream:
        checksum = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
        return checksum.hexdigest()


def prepare():
    if MODEL.exists():
        if digest(MODEL) != SHA256:
            raise SystemExit(f"Existing {MODEL} has a different SHA-256. Move it before retrying.")
        print("Verified existing model", SHA256)
        return
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=MODEL.parent, delete=False) as temp:
        path = Path(temp.name)
    try:
        with urlopen(URL, timeout=90) as source, path.open("wb") as out:
            shutil.copyfileobj(source, out)
        if digest(path) != SHA256:
            raise SystemExit("Downloaded GGUF failed SHA-256 verification")
        # Install only verified bytes and preserve an existing file in a concurrent run.
        try:
            os.link(path, MODEL)
        except FileExistsError:
            if digest(MODEL) != SHA256:
                raise SystemExit("Concurrent file has a different SHA-256")
        print("Verified model", SHA256)
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    prepare()
