"""Attach a verified preview to its source project, with a separate cache key."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile


def cache(project, source, video):
    project_hash = hashlib.sha256(project.read_bytes()).hexdigest()
    if project_hash != hashlib.sha256(source.read_bytes()).hexdigest():
        raise ValueError("Dự án đã thay đổi")
    report = json.loads(video.with_suffix(".qa.json").read_text(encoding="utf8"))
    with video.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if report["status"] != "passed" or digest != report["video_sha256"]:
        raise ValueError("Video chưa đạt QA hoặc đã thay đổi")
    folder = project.parent / ".build_tmp" / "commercial"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{digest}.mp4"
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        stage = Path(temp)
        if not target.exists():
            shutil.copyfile(video,stage/"preview.mp4")
            (stage/"preview.mp4").replace(target)
        (stage/"preview.json").write_text(json.dumps({"project_sha256": project_hash,
                                                      "video_sha256": digest}),encoding="utf8")
        (stage/"preview.json").replace(folder/"preview.json")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ["project","source","video"]:
        parser.add_argument(name,type=Path)
    print(cache(**vars(parser.parse_args())))
