"""Validate the finished sample, including events not checked by the generic media QA."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from render_short import find_binary
from quality_check import assess


def check_captions(ass):
    cues = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    if len(cues) != 22:
        raise ValueError("Sai số phụ đề")
    for line in cues:
        if r"\pos(540,1574)" not in line:
            raise ValueError("Phụ đề lệch vùng")
        words = re.sub(r"\{.*?\}", "", line.split(",",9)[-1]).split()
        if not 1 <= len(words) <= 4:
            raise ValueError("Quá nhiều từ")


def check_cups(image):
    # Search around the rim in the sample's close-up to allow for the camera push.
    if image.width != 180:
        raise ValueError("Sai kích thước")
    for y in range(100,131):
        row = [image.getpixel((x,y)) for x in (33,90,147)]
        if row[0][0]<140 and row[1][0]>170 and row[2][0]<140 and row[1][0]-row[1][2]>40:
            return
    raise ValueError("Sai trạng thái ba ly")


def check_motion(deltas):
    for start, end in [(95,155),(209,241),(242,270),(271,340),(341,490)]:
        if max(deltas[start:end])<1:
            raise ValueError(f"Không có chuyển động tại {start}")


def verify(path):
    media = assess(path,{"total_frames":492},path.with_suffix(".qa.json"))
    if media["status"]!="passed":
        raise ValueError(media["issues"])
    check_captions(path.with_suffix(".ass").read_text(encoding="utf8"))
    data = subprocess.check_output([find_binary("ffmpeg"),"-v","error","-i",str(path),
                                    "-vf","scale=180:320","-f","rawvideo","-pix_fmt","rgb24","-"])
    size=180*320*3
    if len(data)!=492*size:
        raise ValueError("Thiếu khung")
    images = [Image.frombytes("RGB",(180,320),data[i:i+size]) for i in range(0,len(data),size)]
    deltas = [0]+[sum(ImageChops.difference(a,b).convert("L").tobytes())/57600
                  for a,b in zip(images,images[1:])]
    check_motion(deltas)
    check_cups(images[360])
    result={"frames":len(images),"max_delta":round(max(deltas),2),
            "motion_frames":sum(d>.5 for d in deltas),"media":media["status"]}
    path.with_suffix(".visual.json").write_text(json.dumps(result),encoding="utf8")
    print(result)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("path",type=Path)
    verify(parser.parse_args().path)

