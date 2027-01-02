"""Offline narration cache. Never dispatch to a remote voice provider."""
import os
import re
import subprocess
from pathlib import Path

from render_short import find_binary, fingerprint, synthesize_vieneu


def speak(folder, lines, names=None, cache=None):
    os.environ["HF_HUB_OFFLINE"] = "1"
    voice = "vieneu:Thanh Bình"
    cache = cache or folder / ".build_tmp" / "voice"
    cache.mkdir(parents=True, exist_ok=True)
    files = []
    for n, line in enumerate(lines):
        spoken = line
        for key, value in (names or {}).items():
            spoken = re.sub(r"\b"+re.escape(key)+r"\b",lambda _:value,spoken)
        path = cache / (fingerprint([voice, spoken])+".mp3")
        if not path.exists():
            tmp = path.with_suffix(f".{os.getpid()}.mp3")
            synthesize_vieneu(spoken,voice,"+0%",tmp)
            tmp.replace(path)
        files.append(path)
        print(f"Voice {n+1}/{len(lines)}",flush=True)
    return files


def read_sections(script):
    chapter = ""
    for row in script.splitlines():
        row = row.strip()
        if row.startswith("#"):
            chapter = row[1:].strip()
        elif row:
            if "|" not in row:
                raise ValueError("Kịch bản thiếu dấu | giữa chỉ dẫn và lời kể.")
            cue, line = row.split("|",1)
            yield chapter,cue.split(),line.strip()


if __name__ == "__main__":
    import sys
    speak(Path(sys.argv[1]),[x[2] for x in read_sections(Path(sys.argv[2]).read_text(encoding="utf-8-sig"))])
