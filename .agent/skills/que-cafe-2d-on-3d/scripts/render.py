from pathlib import Path
import argparse
import subprocess
from mix_cafe import voice_curve, mix
from verify_cafe import verify

ROOT=Path(__file__).resolve().parents[1]


def render(source, folder):
    source,folder=source.resolve(),folder.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    props=folder/"voice.json"
    picture=folder/"picture.mp4"
    video=folder/"cafe.mp4"
    voice_curve(source,props)
    subprocess.run(["node","node_modules/@remotion/cli/remotion-cli.js","render","src/index.tsx",
                    "CafeStory",str(picture),f"--props={props}","--muted","--gl=angle","--log=error"],
                   cwd=ROOT,check=True)
    mix(picture,source,video)
    verify(video)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("folder",type=Path)
    render(**vars(parser.parse_args()))

