"""Offline mix for the cafe sample. Input is a muted picture and the original voice."""
import argparse
import json
import math
from pathlib import Path
import random
import re
import subprocess
import sys
import wave
from array import array

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from render_short import find_binary, subtitle_filter
from quality_check import assess

FPS = 30
RATE = 48000
PAD = 150
EVENTS = [(10, 145, .15), (64, 350, .11), (221, 1040, .15),
          (256, 185, .12), (304, 260, .08), (334, 160, .12), (468, 455, .11)]


def effects(path, frames, events=EVENTS):
    samples = array("h", [0]) * (frames * RATE // FPS)
    noise = random.Random(42)
    for frame, hz, volume in events:
        start = frame * RATE // FPS + PAD * RATE // 1000
        for i in range(min(RATE // 3, len(samples) - start)):
            t = i / RATE
            attack = min(1, t * 220)
            decay = math.exp(-t * (10 if hz > 400 else 23))
            tone = math.sin(math.tau * hz * t)
            if frame == 304:
                tone = noise.uniform(-1, 1) * math.sin(t * 96) + .25 * tone
            if hz < 200:
                tone += noise.uniform(-.3, .3)
            samples[start+i] += round(32767 * volume * attack * decay * tone)
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(samples.tobytes())


def captions(original, target):
    def shift(match):
        h, m, s, cs = map(int, match.groups())
        total = ((h*60+m)*60+s)*100+cs+PAD//10
        return f"{total//360000}:{total//6000%60:02}:{total//100%60:02}.{total%100:02}"

    lines = []
    for line in original.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("Dialogue:"):
            line = re.sub(r"(\d):(\d\d):(\d\d)\.(\d\d)", shift, line)
            line = re.sub(r"\{[^}]*\}", r"{\\an2\\pos(540,1574)\\fs60}", line)
            header, words = line.rsplit("}",1)
            if words=="THẾ LÀ TÔI TRẢ 60":
                first=header.replace("0:00:07.97","0:00:07.46")
                lines.append(first+"}THẾ LÀ TÔI")
                header=header.replace("0:00:06.94","0:00:07.46")
                words="TRẢ 60"
            if words=="NGHÌN, ÔM VỀ BA LY.":
                first=header.replace("0:00:08.93","0:00:08.34")
                lines.append(first+r"}{\c&H0059E1FF&}NGHÌN,{\c&H00FFFFFF&}")
                header=header.replace("0:00:07.97","0:00:08.34")
                words="ÔM VỀ BA LY."
            words = re.sub(r"(\d[\d.]*|NGHÌN|THÊM)",r"{\\c&H0059E1FF&}\1{\\c&H00FFFFFF&}",words)
            line = header+"}"+words
        lines.append(line)
    target.write_text("\n".join(lines), encoding="utf8")


def voice_curve(source, output, frames=487):
    raw = subprocess.check_output([find_binary("ffmpeg"),"-v","error","-i",str(source / "voice_full.mp3"),
                                   "-ac","1","-ar",str(RATE),"-f","s16le","-"])
    samples = array("h",raw)
    curve = []
    for frame in range(frames):
        start = frame * RATE // FPS
        block = samples[start:start+RATE//FPS]
        rms = math.sqrt(sum(n*n for n in block) / max(1,len(block)))
        curve.append(round(min(1,rms/7400),3))
    output.write_text(json.dumps({"voice":curve}),encoding="utf8")


def mix(picture, source, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    ass = output.with_suffix(".ass")
    wav = output.with_suffix(".wav")
    frames = 492
    captions(source / "subtitles.ass", ass)
    effects(wav, frames)
    filter_video = "scale=1080:1920:flags=lanczos,tpad=start=5:start_mode=clone," + subtitle_filter(ass)
    audio = f"[1:a]adelay={PAD}:all=1,aresample={RATE}[v];[v][2:a]amix=inputs=2:normalize=0,alimiter=limit=.85:level=0,apad[a]"
    subprocess.run([find_binary("ffmpeg"),"-v","error","-y","-i",str(picture),
                    "-i",str(source / "voice_full.mp3"),"-i",str(wav),
                    "-vf",filter_video,"-filter_complex",audio,"-map","0:v","-map","[a]",
                    "-t","16.4","-c:v","libx264","-preset","veryfast","-crf","17",
                    "-c:a","aac","-b:a","192k",str(output)],check=True)
    result = assess(output,{"total_frames":frames},output.with_suffix(".qa.json"))
    print(result["status"],result["issues"],result["loudness"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ["picture", "source", "output"]:
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    if args.picture.name=="voice":
        voice_curve(args.source,args.output)
    else:
        mix(**vars(args))

