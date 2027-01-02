import json
from pathlib import Path
import shutil


def find_binary(name):
    path=shutil.which(name)
    if not path:
        raise FileNotFoundError(name)
    return path


def write_json(path,data):
    Path(path).write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")


def subtitle_filter(path):
    escaped=Path(path).resolve().as_posix().replace(":","\\:").replace("'","\\'")
    return f"ass='{escaped}'"
