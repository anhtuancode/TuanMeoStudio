from pathlib import Path
import subprocess

def render_subtitles(timeline, work_dir):
    from render_short import ROOT_DIR,find_binary
    remotion_dir=ROOT_DIR/"remotion"
    target=work_dir/"subtitle_overlay.mov"
    props=work_dir/"subtitle_props.json"
    import json
    props.write_text(json.dumps({"timeline":timeline}),encoding="utf-8")
    subprocess.run([find_binary("node"),str(remotion_dir/"node_modules/@remotion/cli/remotion-cli.js"),"render",
                    "src/index.ts","MediaSubtitles",str(target),"--props="+str(props),
                    "--codec=prores","--prores-profile=4444","--pixel-format=yuva444p10le","--image-format=png"],cwd=remotion_dir,check=True)
    return target
