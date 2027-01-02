"""Camera motion and hardware encoder selection."""
import subprocess
from functools import lru_cache

@lru_cache(maxsize=None)
def nvenc_available(ffmpeg):
    result = subprocess.run([ffmpeg,"-v","error","-f","lavfi","-i","color=s=1080x1920:r=30",
                             "-frames:v","1","-c:v","h264_nvenc","-preset","p4","-cq","18","-f","null","-"], capture_output=True)
    return result.returncode == 0

def encode(ffmpeg, args, output, preset="veryfast"):
    from render_short import run_cmd
    if nvenc_available(ffmpeg):
        try:
            run_cmd([ffmpeg, "-y", *args, "-c:v","h264_nvenc","-preset","p4","-cq","18", str(output)], "NVENC")
            return
        except RuntimeError:
            print("[WARN] NVENC failed; using libx264")
    run_cmd([ffmpeg,"-y",*args,"-c:v","libx264","-preset",preset,"-crf","18",str(output)], "CPU encode")

_VIGNETTE_MOODS = {"dramatic_dusk", "hook_horror"}


def needs_vignette(phase: str = "tension", scene_mood_light: str = "") -> bool:
    return phase == "hook_horror" or str(scene_mood_light or "").strip().lower() in _VIGNETTE_MOODS


def static_vfx_filter(
    phase: str = "tension",
    scene_mood_light: str = "",
    color_filter: str = "",
    vignette_override=None,
    retro_scanlines: bool = False,
) -> str:
    """Return an inline FFmpeg -vf string for static color/vignette/scanline grading, or '' if none."""
    _z, _x, _y, grade, vignette = _zoompan_expr(
        1080,
        1920,
        30,
        1,
        "static",
        phase,
        scene_mood_light,
        color_filter=color_filter,
        vignette_override=vignette_override,
        retro_scanlines=retro_scanlines,
    )
    if not grade and not vignette:
        return ""
    return f"setsar=1{grade}{vignette}"


def _zoompan_expr(
    width,
    height,
    fps,
    frames,
    motion,
    phase="tension",
    scene_mood_light="",
    color_filter="",
    vignette_override=None,
    retro_scanlines=False,
    punch_frame=0,
):
    t = f"(on/{max(1,frames-1)})"
    ease = f"({t}*{t}*(3-2*{t}))"
    z, x, y = f"1+0.18*{ease}", "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"
    if motion == "zoom_out":
        z = f"1.18-0.18*{ease}"
    elif motion in {"pan_left","pan_right"}:
        z = "1.18"
        x = f"(iw-iw/zoom)*{ease}" if motion == "pan_right" else f"(iw-iw/zoom)*(1-{ease})"
    elif motion == "shake":
        z = "1.14"
        x += f"+sin(on*1.4)*22*sin(PI*{t})"
        y += f"+cos(on*1.9)*22*sin(PI*{t})"
    elif motion == "punch_shake" and not punch_frame:
        z = "if(lte(on,8),1+0.14*(on/8),1.14+0.02*(on-8)/90)"
        x += "+if(lte(on,8),sin(on*2.5)*18*(1-on/8),0)"
        y += "+if(lte(on,8),cos(on*3.1)*18*(1-on/8),0)"
    elif motion == "punch_shake":
        elapsed = f"max(0,on-{punch_frame})"
        attack = max(2, round(fps * .267))
        z = f"1+0.14*min(1,{elapsed}/{attack})+0.02*max(0,{elapsed}-{attack})/{max(1,frames-punch_frame-attack)}"
        x += f"+sin({elapsed}*2.5)*18*max(0,1-{elapsed}/{attack})"
        y += f"+cos({elapsed}*3.1)*18*max(0,1-{elapsed}/{attack})"
    elif motion == "arc_dolly_in":
        # Smooth push-in with subtle curved lateral dolly arc for non-overlay / still images
        z = f"1.02+0.14*{ease}"
        x += f"+sin(PI*{t})*34"
        y += f"-sin(PI*{t})*10"
    elif motion == "static":
        z = "1.04"
    elif motion == "slow_zoom_in":
        z = f"1+0.08*{ease}"
    elif motion == "punch_in":
        pf = max(2, int(round(fps * 0.267)))  # 8 frames at 30fps
        elapsed = f"max(0,on-{punch_frame})"
        ease_out = f"(1-pow(1-min(1,{elapsed}/{pf}),3))"
        z = f"1+0.12*{ease_out}+0.03*max(0,({elapsed}-{pf})/{max(1,frames-punch_frame-pf)})"
    elif motion == "tail_zoom":
        z = f"1+0.06*{ease}"
    x = f"clip({x},0,iw-iw/zoom)"
    y = f"clip({y},0,ih-ih/zoom)"
    grade = ",colorbalance=rs=0.25:gs=-0.12:bs=-0.15" if phase == "hook_horror" else ""
    if phase == "flashback":
        grade = ",colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131"
    elif color_filter and phase != "hook_horror":
        cf = str(color_filter).strip().lstrip(",")
        grade = f",{cf}" if cf else ""
    if vignette_override and "vignette=" not in grade:
        vignette = f",vignette={str(vignette_override).strip()}"
    elif not vignette_override and "vignette=" not in grade and needs_vignette(phase, scene_mood_light):
        vignette = ",vignette=PI/5"
    else:
        vignette = ""
    if retro_scanlines:
        # Fast CRT scanlines + slight retro desaturation in FFmpeg (zero Pillow loop overhead)
        grade += ",eq=saturation=0.84,drawgrid=w=iw:h=4:t=1:c=black@0.22"
    return z, x, y, grade, vignette


def camera_filter(
    width,
    height,
    fps,
    frames,
    motion,
    phase="tension",
    scene_mood_light="",
    color_filter="",
    vignette_override=None,
    retro_scanlines=False,
    punch_frame=0,
):
    z, x, y, grade, vignette = _zoompan_expr(
        width, height, fps, frames, motion, phase, scene_mood_light,
        color_filter=color_filter, vignette_override=vignette_override,
        retro_scanlines=retro_scanlines, punch_frame=punch_frame,
    )
    return (f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
            f"crop={width*2}:{height*2}:(iw-{width*2})/2:(ih-{height*2})/2,setsar=1,"
            f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={width}x{height}:fps={fps},setsar=1{grade}{vignette},format=yuv420p")


def render_image(
    ffmpeg,
    path,
    output,
    frames,
    motion,
    phase,
    width=1080,
    height=1920,
    fps=30,
    scene_mood_light="",
    color_filter="",
    vignette_override=None,
    retro_scanlines=False,
    punch_frame=0,
):
    encode(
        ffmpeg,
        ["-i", str(path), "-vf", camera_filter(
            width, height, fps, frames, motion, phase, scene_mood_light,
            color_filter=color_filter, vignette_override=vignette_override,
            retro_scanlines=retro_scanlines, punch_frame=punch_frame,
        ), "-frames:v", str(frames), "-an"],
        output,
    )


def post_process_clip_vfx(
    ffmpeg,
    clip_path,
    frames,
    motion,
    phase="tension",
    scene_mood_light="",
    width=1080,
    height=1920,
    fps=30,
    color_filter="",
    vignette_override=None,
    retro_scanlines=False,
    punch_frame=0,
):
    """Apply FFmpeg zoompan/punch_shake/arc_dolly_in/color/vignette/scanline post-pass without slowing Pillow."""
    eff_motion = str(motion or "static").strip().lower()
    apply_vignette = bool(vignette_override) or needs_vignette(phase, scene_mood_light)
    has_color = bool(str(color_filter or "").strip())
    if eff_motion == "static" and not apply_vignette and not has_color and not retro_scanlines:
        return clip_path
    from phase2_common import safe_replace_file

    z, x, y, grade, vignette = _zoompan_expr(
        width, height, fps, frames, eff_motion, phase, scene_mood_light,
        color_filter=color_filter, vignette_override=vignette_override,
        retro_scanlines=retro_scanlines, punch_frame=punch_frame,
    )
    if eff_motion == "static":
        vf = f"setsar=1{grade}{vignette},format=yuv420p"
    else:
        vf = (
            f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
            f"crop={width*2}:{height*2}:(iw-{width*2})/2:(ih-{height*2})/2,setsar=1,"
            f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={width}x{height}:fps={fps},setsar=1{grade}{vignette},format=yuv420p"
        )
    tmp_out = clip_path.with_suffix(".vfx.mp4")
    encode(ffmpeg, ["-i", str(clip_path), "-vf", vf, "-frames:v", str(frames), "-an"], tmp_out)
    safe_replace_file(tmp_out, clip_path)
    return clip_path


def render_layered_image(
    ffmpeg,
    bg_path,
    fg_path,
    output,
    frames,
    motion,
    phase,
    width=1080,
    height=1920,
    fps=30,
    scene_mood_light="",
    color_filter="",
    vignette_override=None,
    retro_scanlines=False,
    punch_frame=0,
):
    """Render 3D background with smooth zoompan while 2D stickman cutout gently bobs vertically."""
    bg_vf = camera_filter(
        width, height, fps, frames, motion, phase, scene_mood_light,
        color_filter=color_filter, vignette_override=vignette_override,
        retro_scanlines=retro_scanlines, punch_frame=punch_frame,
    )
    filter_complex = (
        f"[0:v]{bg_vf}[bg];"
        f"[1:v]scale={width}:{height},format=rgba[fg];"
        f"[bg][fg]overlay=x=0:y='round(sin(2*PI*t*1.6)*7)':shortest=1,format=yuv420p"
    )
    encode(
        ffmpeg,
        [
            "-i",
            str(bg_path),
            "-loop",
            "1",
            "-framerate",
            str(fps),
            "-i",
            str(fg_path),
            "-filter_complex",
            filter_complex,
            "-frames:v",
            str(frames),
            "-an",
        ],
        output,
    )
