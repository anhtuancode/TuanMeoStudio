"""30fps 2.5D parallax & reactive animation renderer for stickman_2d_on_3d ($0 local, Pillow + FFmpeg pipe)."""
from __future__ import annotations

import math
from array import array
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

from camera_motion import nvenc_available, render_image
from stickman_compositor import (
    INK,
    SHOT_LAYOUT_RULES,
    WHITE,
    actor_placements,
    crop_close_reaction_sprite,
    scene_lighting,
    _sample_ground_shadow_color,
    avoid_subtitle_overlap,
    clamp_box_to_safe_zone,
    fit_cover_rgba,
    render_stickman_rgba,
    resolve_scene_characters,
)

Z_BG_DEFAULT = 1850.0
Z_ACTOR_DEFAULT = 1000.0
Z_FG_DEFAULT = 650.0
REACTION_ICONS = ("none", "question", "exclamation", "bulb", "bolt", "cross", "check")
FOREGROUND_LAYERS = ("none", "desk_fg", "peeking_frame_fg", "crime_tape_fg", "god_rays_dust_fg", "crowd_silhouette_fg")

_OPENING_EXPR_MAP = {
    "shocked": "neutral",
    "angry_purple": "thinking",
    "happy": "neutral",
    "smug": "neutral",
    "sweating": "thinking",
    "wink": "happy",
}

_OPENING_POSE_MAP = {
    "shrug": "standing",
    "panicking": "standing",
    "celebrating": "standing",
    "pointing_up": "standing",
    "pointing_side": "standing",
    "pushing": "leaning",
    "faceplant": "panicking",
}


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def ease_in_out_cubic(u: float) -> float:
    t = clamp01(u)
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_out_back(u: float, s: float = 1.35) -> float:
    t = clamp01(u) - 1.0
    return 1.0 + t * t * ((s + 1.0) * t + s)


class StageCamera25D:
    """Hyperbolic Z-plane parallax camera separating background (Z=1850) and actor (Z=1000)."""

    def __init__(
        self,
        cam_x: float = 0.0,
        cam_y: float = 0.0,
        actor_zoom: float = 1.0,
        out_w: int = 1080,
        out_h: int = 1920,
        z_actor: float = Z_ACTOR_DEFAULT,
        z_bg: float = Z_BG_DEFAULT,
    ) -> None:
        self.cam_x = float(cam_x)
        self.cam_y = float(cam_y)
        self.actor_zoom = max(0.88, float(actor_zoom))
        self.out_w = int(out_w)
        self.out_h = int(out_h)
        self.z_actor = float(z_actor)
        self.z_bg = float(z_bg)
        self.cam_z = self.z_actor * (1.0 - 1.0 / self.actor_zoom)

    def plane_zoom(self, z_plane: float) -> float:
        return float(z_plane) / max(80.0, float(z_plane) - self.cam_z)

    def render_bg(
        self,
        overscan_bg: Image.Image,
        base_fit: float = 0.86,
        bg_zoom_override: float | None = None,
        bg_offset_x: float | None = None,
    ) -> Image.Image:
        sw, sh = overscan_bg.size
        bg_z = float(bg_zoom_override) if bg_zoom_override is not None else self.plane_zoom(self.z_bg)
        vw = min(float(sw), (sw * base_fit) / max(0.6, bg_z))
        vh = vw * (self.out_h / float(self.out_w))
        if vh > sh:
            vh = float(sh)
            vw = vh * (self.out_w / float(self.out_h))
        ps = (sw / float(self.out_w)) * (self.z_actor / self.z_bg)
        eff_x = float(bg_offset_x) if bg_offset_x is not None else (self.cam_x * ps)
        x0 = max(0.0, min(sw - vw, sw * 0.5 + eff_x - vw * 0.5))
        y0 = max(0.0, min(sh - vh, sh * 0.50 + self.cam_y * ps - vh * 0.5))
        return overscan_bg.resize(
            (self.out_w, self.out_h),
            Image.Resampling.BILINEAR,
            box=(x0, y0, x0 + vw, y0 + vh),
        )

    def project_actor(self, world_x: float, world_y: float) -> tuple[float, float, float]:
        pz = self.plane_zoom(self.z_actor)
        sx = self.out_w * 0.5 + world_x * pz - self.cam_x * pz
        sy = self.out_h * 0.50 + world_y * pz - self.cam_y * pz
        return sx, sy, pz


def render_reaction_badge(icon_name: str, size: int = 116) -> Image.Image | None:
    """Render a crisp flat-2D comic reaction badge (?, !, bulb, bolt, cross, check) with 4x supersampling."""
    key = str(icon_name or "none").strip().lower()
    if key not in REACTION_ICONS or key == "none":
        return None
    ss = 3
    s = max(48, int(size)) * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = int(s * 0.08)
    stroke = max(6, int(s * 0.055))

    bg_colors = {
        "question": (250, 204, 21, 255),
        "exclamation": (239, 68, 68, 255),
        "bulb": (253, 224, 71, 255),
        "bolt": (249, 115, 22, 255),
        "cross": (239, 68, 68, 255),
        "check": (34, 197, 94, 255),
    }
    fill = bg_colors[key]
    d.ellipse((pad, pad, s - pad, s - pad), fill=fill, outline=INK, width=stroke)

    cx, cy = s / 2, s / 2
    if key == "exclamation":
        d.rounded_rectangle((cx - s * 0.065, s * 0.24, cx + s * 0.065, s * 0.58), radius=s * 0.04, fill=WHITE, outline=INK, width=max(3, stroke // 2))
        d.ellipse((cx - s * 0.075, s * 0.65, cx + s * 0.075, s * 0.79), fill=WHITE, outline=INK, width=max(3, stroke // 2))
    elif key == "question":
        d.arc((cx - s * 0.17, s * 0.23, cx + s * 0.17, s * 0.52), 185, 35, fill=INK, width=int(s * 0.085))
        d.line((cx + s * 0.14, s * 0.42, cx, s * 0.56), fill=INK, width=int(s * 0.085))
        d.line((cx, s * 0.54, cx, s * 0.61), fill=INK, width=int(s * 0.085))
        d.ellipse((cx - s * 0.065, s * 0.67, cx + s * 0.065, s * 0.80), fill=INK)
    elif key == "check":
        d.line([(s * 0.27, s * 0.53), (s * 0.44, s * 0.70), (s * 0.74, s * 0.32)], fill=WHITE, width=int(s * 0.11), joint="curve")
    elif key == "cross":
        d.line([(s * 0.31, s * 0.31), (s * 0.69, s * 0.69)], fill=WHITE, width=int(s * 0.11))
        d.line([(s * 0.69, s * 0.31), (s * 0.31, s * 0.69)], fill=WHITE, width=int(s * 0.11))
    elif key == "bolt":
        d.polygon(
            [(s * 0.56, s * 0.20), (s * 0.30, s * 0.54), (s * 0.48, s * 0.54), (s * 0.43, s * 0.82), (s * 0.72, s * 0.45), (s * 0.52, s * 0.45)],
            fill=WHITE,
            outline=INK,
            width=max(3, stroke // 2),
        )
    elif key == "bulb":
        d.ellipse((cx - s * 0.19, s * 0.22, cx + s * 0.19, s * 0.60), fill=WHITE, outline=INK, width=max(4, stroke // 2))
        d.rounded_rectangle((cx - s * 0.11, s * 0.58, cx + s * 0.11, s * 0.74), radius=s * 0.04, fill=(148, 163, 184, 255), outline=INK, width=max(3, stroke // 2))
        d.line((cx - s * 0.08, s * 0.78, cx + s * 0.08, s * 0.78), fill=INK, width=max(4, stroke // 2))

    return img.resize((size, size), Image.Resampling.LANCZOS)


def _find_reaction_frame(
    frames: int,
    fps: int,
    highlight_words: Any,
    word_timestamps: list[dict[str, Any]] | None,
    *, scene_relative: bool = False,
) -> int:
    if frames <= 8:
        return max(1, frames // 2)
    if word_timestamps:
        from edit_styles import speech_anchors

        offset = 0.0 if scene_relative else float(word_timestamps[0].get("startSec") or 0.0)
        matches = speech_anchors(word_timestamps, highlight_words)
        if matches:
            return max(0, min(frames - 1, round((matches[0] - offset) * fps)))
    return max(4, min(frames - 4, int(round(frames * 0.34))))


def _is_hook_scene(scene: dict[str, Any], project: dict[str, Any], phase: str) -> bool:
    """Return True when the scene is the opening hook (disable neutral warm-up on frame 0)."""
    if str(phase or "").strip().lower() in ("hook", "hook_horror"):
        return True
    if str(scene.get("phase") or "").strip().lower() in ("hook", "hook_horror"):
        return True
    sid = str(scene.get("id") or "").strip().lower()
    if sid == "scene_01":
        return True
    if sid:
        scenes = project.get("scenes")
        if isinstance(scenes, list) and scenes and isinstance(scenes[0], dict):
            if sid == str(scenes[0].get("id") or "").strip().lower():
                return True
    return False


def _plan_virtual_subshots(
    frames: int,
    fps: int,
    shot_type: str | None,
    reaction_frame: int,
    lead_world_x: float,
    lead_world_y: float,
    allow: bool = True,
    cuts: list[int] | None = None,
) -> list[dict[str, Any]]:
    """Split long scenes (>= 3.6s) into virtual sub-shots on the same background ($0 extra AI images)."""
    base = [{"start": 0, "end": frames, "mode": "base", "zoom_mult": 1.0, "focus_x": 0.0, "focus_y": 0.0, "bokeh": False}]
    if not allow or shot_type in ("close_reaction", "macro_object_only") or frames < int(round(fps * 3.6)):
        return base

    lo = int(frames * 0.30)
    hi = int(frames * 0.68)
    if lo <= reaction_frame <= hi:
        cut1 = reaction_frame
    elif cuts is not None:
        choices = [f for f in cuts if lo <= f <= hi]
        if not choices:
            return base
        cut1 = min(choices, key=lambda f: abs(f - frames * .48))
    else:
        cut1 = round(frames * .48)
    closeup = {
        "mode": "closeup",
        "zoom_mult": 1.30,
        "focus_x": lead_world_x * 0.55,
        "focus_y": lead_world_y * 0.25 - 90.0,
        "bokeh": True,
    }
    if frames >= int(round(fps * 6.0)):
        cut2 = int(round(frames * 0.78))
        if cuts is not None:
            cut2 = min((f for f in cuts if cut1 + fps < f <= frames - fps),
                       key=lambda f: abs(f - cut2), default=0)
        if cut2 > cut1 + fps and cut2 < frames:
            return [
                {"start": 0, "end": cut1, "mode": "base", "zoom_mult": 1.0, "focus_x": 0.0, "focus_y": 0.0, "bokeh": False},
                {"start": cut1, "end": cut2, **closeup},
                {"start": cut2, "end": frames, "mode": "base", "zoom_mult": 1.0, "focus_x": 0.0, "focus_y": 0.0, "bokeh": False},
            ]
    return [
        {"start": 0, "end": cut1, "mode": "base", "zoom_mult": 1.0, "focus_x": 0.0, "focus_y": 0.0, "bokeh": False},
        {"start": cut1, "end": frames, **closeup},
    ]


def _find_snap_frames(
    frames: int,
    fps: int,
    highlight_words: Any,
    word_timestamps: list[dict[str, Any]] | None,
    *,
    scene_relative: bool = False,
    reaction_frame: int | None = None,
) -> list[int]:
    """Return up to 2 highlight-synced snap-zoom frames spaced at least 1.2s apart."""
    from edit_styles import speech_anchors

    if not highlight_words or frames < 12:
        return []
    hi = frames - 6
    min_gap = max(1, round(fps * 1.2))
    snaps: list[int] = []
    if word_timestamps:
        t0 = 0.0 if scene_relative else float(word_timestamps[0].get("startSec") or 0.0)
        for anchor in speech_anchors(word_timestamps, highlight_words):
            f = max(2, min(hi, round((anchor - t0) * fps)))
            if not snaps or f - snaps[-1] >= min_gap:
                snaps.append(f)
                if len(snaps) >= 2:
                    break
    if not snaps and reaction_frame is not None:
        snaps.append(max(2, min(hi, reaction_frame)))
    return snaps


def _snap_zoom_impulse(frame_idx: int, snap_frames: list[int], fps: int = 30) -> tuple[float, float]:
    """Compute (zoom_delta, bg_dim_alpha) for a smooth 8-frame attack + 16-frame decay emphasis zoom."""
    if not snap_frames:
        return 0.0, 0.0
    attack = max(4, int(round(fps * 0.267)))
    decay = max(8, int(round(fps * 0.533)))
    zoom_delta = 0.0
    bg_dim_alpha = 0.0
    for sf in snap_frames:
        dt = frame_idx - sf
        if 0 <= dt < attack:
            u = clamp01((dt + 1) / float(attack))
            smooth = u * u * (3.0 - 2.0 * u)
            zoom_delta = max(zoom_delta, 0.045 * smooth)
            bg_dim_alpha = max(bg_dim_alpha, 0.04 * smooth)
        elif attack <= dt < attack + decay:
            v = clamp01((dt - attack) / float(decay))
            fall = (1.0 - v) ** 2
            zoom_delta = max(zoom_delta, 0.045 * fall)
            bg_dim_alpha = max(bg_dim_alpha, 0.04 * fall)
    return zoom_delta, bg_dim_alpha


def _squash_stretch(elapsed: int) -> tuple[float, float]:
    """Return elastic (scale_x, scale_y) envelope right after reaction/pose transition."""
    if 0 <= elapsed <= 1:
        return 1.06, 0.94
    if 2 <= elapsed <= 3:
        return 0.96, 1.05
    if 4 <= elapsed <= 5:
        return 1.02, 0.99
    return 1.0, 1.0


def _resolve_foreground_layer(scene: dict[str, Any], camera_angle: str, mood_light: str | None) -> str:
    explicit = str(scene.get("foreground_layer") or "").strip().lower()
    if explicit in FOREGROUND_LAYERS:
        return explicit
    if camera_angle == "window_frame":
        return "peeking_frame_fg"
    if mood_light in ("dramatic_dusk", "night_blue"):
        return "god_rays_dust_fg"
    return "none"


def _render_foreground_layer(fg_type: str, width: int, height: int) -> Image.Image | None:
    """Render procedural overscan foreground overlay (Z=650, $0 Pillow) for 2.5D parallax."""
    key = str(fg_type or "none").strip().lower()
    if key == "none" or key not in FOREGROUND_LAYERS:
        return None
    fw = int(round(width * 1.16))
    fh = int(round(height * 1.16))
    img = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if key == "desk_fg":
        desk_top = int(fh * 0.89)
        d.rectangle((0, desk_top, fw, fh), fill=(15, 23, 42, 165))
        d.rectangle((0, desk_top, fw, desk_top + 10), fill=(51, 65, 85, 190))
        # Subtle blurred coffee mug silhouette at bottom right edge
        mx0, my0 = int(fw * 0.78), desk_top - int(fh * 0.055)
        d.rounded_rectangle((mx0, my0, mx0 + int(fw * 0.085), desk_top + 8), radius=14, fill=(30, 41, 59, 175))
        return img.filter(ImageFilter.GaussianBlur(radius=4))

    if key == "peeking_frame_fg":
        edge_w = int(fw * 0.115)
        top_h = int(fh * 0.085)
        col = (15, 23, 42, 200)
        d.rectangle((0, 0, edge_w, fh), fill=col)
        d.rectangle((fw - edge_w, 0, fw, fh), fill=col)
        d.rectangle((0, 0, fw, top_h), fill=col)
        return img.filter(ImageFilter.GaussianBlur(radius=5))

    if key == "crime_tape_fg":
        tape = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        td = ImageDraw.Draw(tape)
        band_y = int(fh * 0.16)
        band_h = max(36, int(fh * 0.032))
        td.rectangle((int(fw * 0.35), band_y, fw + 120, band_y + band_h), fill=(250, 204, 21, 185))
        stripe_w = max(22, int(fw * 0.03))
        for sx in range(int(fw * 0.35), fw + 120, stripe_w * 2):
            td.polygon(
                [(sx, band_y), (sx + stripe_w, band_y), (sx + stripe_w - 18, band_y + band_h), (sx - 18, band_y + band_h)],
                fill=(15, 23, 42, 185),
            )
        rotated = tape.rotate(-14, resample=Image.Resampling.BILINEAR, center=(fw * 0.78, band_y))
        return rotated.filter(ImageFilter.GaussianBlur(radius=2))

    if key == "god_rays_dust_fg":
        d.polygon(
            [(int(fw * 0.05), 0), (int(fw * 0.34), 0), (int(fw * 0.76), fh), (int(fw * 0.32), fh)],
            fill=(254, 240, 138, 30),
        )
        d.polygon(
            [(int(fw * 0.42), 0), (int(fw * 0.62), 0), (fw, int(fh * 0.88)), (int(fw * 0.78), fh)],
            fill=(253, 224, 71, 22),
        )
        for idx in range(16):
            px = int((fw * ((idx * 37 + 13) % 100)) / 100.0)
            py = int((fh * ((idx * 53 + 7) % 88)) / 100.0)
            # Keep motes out of center-lower character shoulder zone (y >= 0.34 and x in 0.16..0.84)
            if py >= int(fh * 0.34) and int(fw * 0.16) <= px <= int(fw * 0.84):
                py = int(fh * (0.06 + (idx % 5) * 0.05))
            rad = 3 + (idx % 4)
            alpha = 26 + (idx % 5) * 6
            d.ellipse((px - rad, py - rad, px + rad, py + rad), fill=(254, 249, 195, alpha))
        return img.filter(ImageFilter.GaussianBlur(radius=2))

    if key == "crowd_silhouette_fg":
        col = (15, 23, 42, 150)
        for cx, rx, head_r, top_y in (
            (int(fw * 0.12), int(fw * 0.15), int(fw * 0.075), int(fh * 0.77)),
            (int(fw * 0.89), int(fw * 0.16), int(fw * 0.080), int(fh * 0.76)),
        ):
            d.ellipse((cx - head_r, top_y - head_r, cx + head_r, top_y + head_r), fill=col)
            d.ellipse((cx - rx, top_y + head_r - 12, cx + rx, fh + int(fh * 0.12)), fill=col)
        return img.filter(ImageFilter.GaussianBlur(radius=6))

    return None


def _render_over_shoulder_fg(width: int, height: int, side: str = "left") -> Image.Image:
    """Render soft blurred foreground shoulder + head silhouette for true over-the-shoulder blocking."""
    fw = int(round(width * 1.16))
    fh = int(round(height * 1.16))
    img = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col = (15, 23, 42, 215)
    cx = int(fw * (0.14 if side == "left" else 0.86))
    head_r = int(fw * 0.165)
    head_cy = int(fh * 0.62)
    shoulder_rx = int(fw * 0.30)
    d.ellipse((cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r), fill=col)
    d.ellipse((cx - shoulder_rx, head_cy + int(head_r * 0.65), cx + shoulder_rx, fh + int(fh * 0.25)), fill=col)
    return img.filter(ImageFilter.GaussianBlur(radius=7))


def _speech_levels(ffmpeg: str, voice: Path | None, frames: int, fps: int, words: list[dict], offset: float, voice_offset: float = 0.0):
    """Estimate mouth opening from the isolated voice, excluding music and effects."""
    if voice is not None and voice.is_file():
        samples_per_frame = 400
        try:
            pcm = subprocess.run(
                [ffmpeg, "-v", "error", "-ss", str(voice_offset), "-i", str(voice), "-t", str(frames / fps), "-ac", "1",
                 "-ar", str(samples_per_frame * fps), "-f", "s16le", "pipe:1"],
                capture_output=True, check=True,
            ).stdout
            samples = array("h", pcm)
            levels = []
            for i in range(frames):
                chunk = samples[i * samples_per_frame:(i + 1) * samples_per_frame]
                levels.append(math.sqrt(sum(s * s for s in chunk) / samples_per_frame))
            peak = max(levels, default=0)
            if peak:
                # Adaptive RMS threshold via compute_rms_mouth_levels-style 80th percentile so lip-sync stays lively
                nz = sorted(v for v in levels if v > peak * 0.04)
                ref = nz[int(len(nz) * 0.80)] if nz else peak
                return [min(1.0, max(0.0, (v / max(1.0, ref) - 0.14) * 1.45)) for v in levels]
            return levels
        except (OSError, subprocess.CalledProcessError, ValueError):
            pass
    # shortcut: With no audio, use a single opening per word until audio is available.
    levels = [0.0] * frames
    for word in words:
        start = max(0, round((word["startSec"] - offset) * fps))
        end = min(frames, max(start + 1, round((word["endSec"] - offset) * fps)))
        for i in range(start, end):
            levels[i] = math.sin(math.pi * (i - start + .5) / (end - start))
    return levels


def _reaction_timing(frame: int, frames: int, fps: int, listener: bool) -> int:
    return min(frames - 1, frame + (round(.18 * fps) if listener else 0))


def _make_shadow_patch(
    bg_img: Image.Image,
    foot_cx: int,
    foot_y: int,
    sw: int,
    sh: int,
) -> Image.Image:
    outer_col, core_col = _sample_ground_shadow_color(bg_img, foot_cx, foot_y, sw, sh)
    pw = int(sw * 1.9)
    ph = max(28, int(sh * 2.8))
    patch = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    cx, cy = pw // 2, ph // 2
    ImageDraw.Draw(patch).ellipse((cx - sw // 2, cy - sh // 2, cx + sw // 2, cy + sh // 2), fill=outer_col)
    patch = patch.filter(ImageFilter.GaussianBlur(radius=max(6, sh // 2)))
    core = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    cw_s = max(10, int(sw * 0.62))
    ch_s = max(6, int(sh * 0.50))
    ImageDraw.Draw(core).ellipse((cx - cw_s // 2, cy - ch_s // 2, cx + cw_s // 2, cy + ch_s // 2), fill=core_col)
    core = core.filter(ImageFilter.GaussianBlur(radius=max(3, sh // 5)))
    return Image.alpha_composite(patch, core)


def _open_ffmpeg_pipe(
    ffmpeg_bin: str,
    out_mp4: Path,
    width: int,
    height: int,
    fps: int,
    vf_filter: str = "",
) -> tuple[subprocess.Popen, bool]:
    use_nvenc = nvenc_available(ffmpeg_bin)
    codec_args = (
        ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "18"]
        if use_nvenc
        else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"]
    )
    vf_args = ["-vf", vf_filter] if vf_filter else []
    cmd = [
        ffmpeg_bin,
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        *vf_args,
        *codec_args,
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return proc, use_nvenc


def compute_rms_mouth_states(
    samples,
    *,
    sample_rate: int = 16000,
    fps: int = 30,
    window_ms: int = 90,
    threshold: float = 0.04,
) -> list[bool]:
    """Compute per-frame open/closed mouth booleans from audio RMS (80–100ms windows), independent of pose."""
    import numpy as np

    arr = np.asarray(samples, dtype=np.float32).reshape(-1)
    if arr.size == 0 or sample_rate <= 0 or fps <= 0:
        return []
    # Auto-normalize PCM int16 samples ([-32768, 32767]) to [-1.0, 1.0]
    if float(np.max(np.abs(arr))) > 2.0:
        arr = arr / 32768.0
    win = max(1, int(round(sample_rate * max(80, min(100, window_ms)) / 1000.0)))
    total_frames = max(1, int(round(arr.size / float(sample_rate) * fps)))
    states: list[bool] = []
    for fi in range(total_frames):
        center = int(round((fi + 0.5) * sample_rate / float(fps)))
        lo = max(0, center - win // 2)
        hi = min(arr.size, lo + win)
        seg = arr[lo:hi]
        rms = float(np.sqrt(np.mean(seg * seg))) if seg.size else 0.0
        states.append(rms >= threshold)
    return states


def compute_rms_mouth_levels(
    samples,
    *,
    sample_rate: int = 16000,
    fps: int = 24,
    window_ms: int = 80,
) -> list[int]:
    """Compute 3-state mouth levels (0=closed, 1=mid, 2=open) from adaptive audio RMS (80ms windows)."""
    import numpy as np

    arr = np.asarray(samples, dtype=np.float32).reshape(-1)
    if arr.size == 0 or sample_rate <= 0 or fps <= 0:
        return []
    if float(np.max(np.abs(arr))) > 2.0:
        arr = arr / 32768.0
    win = max(1, int(round(sample_rate * max(80, min(100, window_ms)) / 1000.0)))
    total_frames = max(1, int(round(arr.size / float(sample_rate) * fps)))
    rms_vals: list[float] = []
    for fi in range(total_frames):
        center = int(round((fi + 0.5) * sample_rate / float(fps)))
        lo = max(0, center - win // 2)
        hi = min(arr.size, lo + win)
        seg = arr[lo:hi]
        rms_vals.append(float(np.sqrt(np.mean(seg * seg))) if seg.size else 0.0)
    nz = [v for v in rms_vals if v > 0.005]
    if not nz:
        return [0] * len(rms_vals)
    hi_ref = float(np.percentile(nz, 80))
    th_mid = max(0.014, hi_ref * 0.28)
    th_open = max(th_mid * 1.45, hi_ref * 0.62)
    return [2 if v >= th_open else (1 if v >= th_mid else 0) for v in rms_vals]


def _resolve_auto_reaction_icon(scene: dict[str, Any], chars: list[dict[str, Any]]) -> str:
    explicit = str(scene.get("reaction_icon") or "").strip().lower()
    has_bulb_prop = any(str(c.get("prop") or "").strip().lower() == "bulb" for c in (chars or []))
    if explicit and explicit != "none" and explicit in REACTION_ICONS:
        if explicit == "bulb" and has_bulb_prop:
            return "none"
        return explicit
    if not chars:
        return "none"
    lead = chars[0]
    expr = str(lead.get("expression") or "").lower()
    pose = str(lead.get("pose") or "").lower()
    prop = str(lead.get("prop") or "none").lower()
    if expr == "happy" and pose == "pointing_up" and prop != "bulb":
        return "bulb"
    if expr in ("shocked", "grit_teeth"):
        return "exclamation"
    if expr == "suspicious":
        return "question"
    if expr == "angry_purple":
        return "bolt"
    return "none"


def _render_shock_burst(size: int = 380) -> Image.Image:
    """Comic radial shock/energy burst drawn behind head crown/sides (excludes lower shoulder cone)."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = size / 2, size / 2
    for idx in range(12):
        deg = idx * 30 + (6 if idx % 2 else 0)
        # Exclude lower shoulder/torso cone (Pillow +Y down: 35°..145° points downward onto shoulders)
        if 35 <= deg <= 145:
            continue
        ang = math.radians(deg)
        r0 = size * (0.28 if idx % 2 == 0 else 0.34)
        r1 = size * (0.48 if idx % 2 == 0 else 0.44)
        w = max(4, int(size * (0.018 if idx % 2 == 0 else 0.012)))
        col = (250, 204, 21, 235) if idx % 2 == 0 else (249, 115, 22, 220)
        d.line((cx + math.cos(ang) * r0, cy + math.sin(ang) * r0, cx + math.cos(ang) * r1, cy + math.sin(ang) * r1), fill=col, width=w)
    return img


def draw_counter_badge_pill(
    frame: Image.Image,
    counter_cfg: Any,
    progress: float = 1.0,
    width: int = 1080,
    height: int = 1920,
    counter_font: Any = None,
    counter_label_font: Any = None,
) -> Image.Image:
    """Draw a rounded top pill (y ~= 13%) supporting both numeric jump counters and label-only text pills."""
    from edit_styles import normalize_counter_badge_spec

    spec = normalize_counter_badge_spec(counter_cfg)
    if not spec:
        return frame
    from PIL import ImageFont

    font_path = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"
    if counter_font is None or counter_label_font is None:
        if font_path.is_file():
            counter_font = counter_font or ImageFont.truetype(str(font_path), 54)
            counter_label_font = counter_label_font or ImageFont.truetype(str(font_path), 34 if spec["end_value"] <= 0 else 24)
        else:
            counter_font = counter_font or ImageFont.load_default()
            counter_label_font = counter_label_font or ImageFont.load_default()

    label = spec["label"]
    start_val = spec["start_value"]
    end_val = spec["end_value"]
    raw_suffix = spec["suffix"]
    accent = spec["color"] or "#FACC15"
    has_num = end_val > 0

    if has_num:
        suffix = (f" {raw_suffix}" if raw_suffix and not raw_suffix[0].isspace() and raw_suffix[0] not in "+%" else raw_suffix)
        cur_val = int(round(start_val + (end_val - start_val) * clamp01(progress)))
        val_str = f"{cur_val:,}".replace(",", ".") + (suffix if progress >= 0.99 else suffix.rstrip("+"))
        pill_w, pill_h = 540, 128
    else:
        val_str = label
        pill_w = max(360, min(int(width * 0.72), 48 + len(label) * 26))
        pill_h = 84

    px0 = (width - pill_w) // 2
    py0 = int(height * 0.13)
    overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(overlay)
    cd.rounded_rectangle(
        (px0, py0, px0 + pill_w, py0 + pill_h),
        radius=pill_h // 2 if not has_num else 28,
        fill=(15, 23, 42, 224),  # rgba(15,23,42,0.88)
        outline=accent,
        width=4,
    )
    if has_num:
        if label:
            cd.text((width // 2, py0 + 28), label, fill=(226, 232, 240, 255), font=counter_label_font, anchor="mm")
        cd.text((width // 2, py0 + (78 if label else 64)), val_str, fill=accent, font=counter_font, anchor="mm")
    else:
        cd.text((width // 2, py0 + pill_h // 2), val_str, fill=accent, font=counter_label_font, anchor="mm")

    if frame.mode == "RGB":
        frame.paste(overlay, (0, 0), overlay)
        return frame
    if frame.mode != "RGBA":
        return Image.alpha_composite(frame.convert("RGBA"), overlay).convert(frame.mode)
    frame.alpha_composite(overlay)
    return frame


def _load_animator_font(size: int, bold: bool = True) -> Any:
    from PIL import ImageFont

    font_dir = Path(__file__).resolve().parent.parent / "assets" / "fonts"
    candidates = [
        font_dir / ("BeVietnamPro-ExtraBold.ttf" if bold else "BeVietnamPro-Regular.ttf"),
        font_dir / "BeVietnamPro-Bold.ttf",
        Path(r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf"),
    ]
    for fp in candidates:
        if fp.is_file():
            try:
                return ImageFont.truetype(str(fp), max(12, int(size)))
            except OSError:
                continue
    return ImageFont.load_default()


def draw_survival_hud(
    frame: Image.Image,
    hud_cfg: Any,
    width: int = 1920,
    height: int = 1080,
    *,
    day_font: Any = None,
    res_font: Any = None,
) -> Image.Image:
    """Draw a sleek translucent dark-slate survival HUD (top-left day badge + top-right resource chips)."""
    if not isinstance(hud_cfg, dict) or not hud_cfg:
        return frame
    day_text = str(hud_cfg.get("day") or hud_cfg.get("day_label") or "").strip()
    resources = hud_cfg.get("resources") if isinstance(hud_cfg.get("resources"), list) else []
    resources = [str(r).strip() for r in resources if str(r).strip()][:4]
    if not day_text and not resources:
        return frame

    overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    scale = min(width / 1920.0, height / 1080.0) if width > height else width / 1080.0
    d_font = day_font or _load_animator_font(max(20, int(round(30 * scale))), bold=True)
    r_font = res_font or _load_animator_font(max(18, int(round(24 * scale))), bold=True)
    pad_y = max(24, int(round(height * 0.045)))
    edge_x = max(28, int(round(width * 0.04)))
    pill_h = max(44, int(round(56 * scale)))

    if day_text:
        tw = int(d.textlength(day_text, font=d_font))
        pw = tw + max(36, int(round(48 * scale)))
        d.rounded_rectangle(
            (edge_x, pad_y, edge_x + pw, pad_y + pill_h),
            radius=pill_h // 2,
            fill=(15, 23, 42, 215),
            outline=(249, 115, 22, 240),
            width=max(2, int(round(3 * scale))),
        )
        d.text((edge_x + pw // 2, pad_y + pill_h // 2), day_text, fill=(254, 240, 138, 255), font=d_font, anchor="mm")

    if resources:
        cur_r = width - edge_x
        gap = max(10, int(round(14 * scale)))
        for item in reversed(resources):
            tw = int(d.textlength(item, font=r_font))
            cw = tw + max(28, int(round(36 * scale)))
            x0 = cur_r - cw
            if x0 < edge_x + 120:
                break
            d.rounded_rectangle(
                (x0, pad_y + 2, cur_r, pad_y + pill_h - 2),
                radius=(pill_h - 4) // 2,
                fill=(15, 23, 42, 205),
                outline=(56, 189, 248, 220),
                width=max(2, int(round(2.5 * scale))),
            )
            d.text((x0 + cw // 2, pad_y + pill_h // 2), item, fill=(241, 245, 249, 255), font=r_font, anchor="mm")
            cur_r = x0 - gap

    if frame.mode == "RGB":
        frame.paste(overlay, (0, 0), overlay)
        return frame
    if frame.mode != "RGBA":
        return Image.alpha_composite(frame.convert("RGBA"), overlay).convert(frame.mode)
    frame.alpha_composite(overlay)
    return frame


def render_chapter_card_clip(
    ffmpeg_bin: str,
    card_cfg: dict[str, Any],
    out_mp4: Path,
    frames: int,
    *,
    width: int = 1920,
    height: int = 1080,
    fps: int = 30,
    bg_path: Path | None = None,
) -> Path:
    """Render a 30fps chapter transition card on rich slate-navy (never pure black for blackdetect/cropdetect safety)."""
    eyebrow = str(card_cfg.get("eyebrow") or card_cfg.get("label") or "CHƯƠNG").strip().upper()
    title = str(card_cfg.get("title") or "").strip()
    subtitle = str(card_cfg.get("subtitle") or "").strip()
    accent_hex = str(card_cfg.get("accent") or "#F97316").strip()

    # Non-black deep slate-navy base (22, 33, 56) with subtle edge-to-edge architectural grid
    if bg_path is not None and bg_path.is_file():
        base = fit_cover_rgba(Image.open(bg_path), width, height).filter(ImageFilter.GaussianBlur(radius=10))
        base = Image.alpha_composite(base, Image.new("RGBA", (width, height), (18, 28, 48, 195))).convert("RGB")
    else:
        base = Image.new("RGB", (width, height), (22, 33, 56))
    gd = ImageDraw.Draw(base)
    grid_col = (38, 56, 88)
    step = 96 if width > height else 72
    for gx in range(0, width, step):
        gd.line((gx, 0, gx, height), fill=grid_col, width=1)
    for gy in range(0, height, step):
        gd.line((0, gy, width, gy), fill=grid_col, width=1)
    # Crisp edge-to-edge inset frame so cropdetect always sees full target resolution
    gd.rectangle((16, 16, width - 17, height - 17), outline=(51, 74, 114), width=3)

    scale = min(width / 1920.0, height / 1080.0) if width > height else width / 1080.0
    eyebrow_font = _load_animator_font(max(22, int(round(32 * scale))), bold=True)
    title_font = _load_animator_font(max(44, int(round(78 * scale))), bold=True)
    sub_font = _load_animator_font(max(26, int(round(36 * scale))), bold=False)

    # Pre-render static text layers
    cx, cy = width // 2, int(round(height * 0.48))
    td = ImageDraw.Draw(base)
    if eyebrow:
        etw = int(td.textlength(eyebrow, font=eyebrow_font))
        epw, eph = etw + int(round(56 * scale)), int(round(56 * scale))
        ey0 = cy - int(round(160 * scale))
        td.rounded_rectangle(
            (cx - epw // 2, ey0, cx + epw // 2, ey0 + eph),
            radius=eph // 2,
            fill=(30, 46, 76),
            outline=accent_hex,
            width=3,
        )
        td.text((cx, ey0 + eph // 2), eyebrow, fill=accent_hex, font=eyebrow_font, anchor="mm")
    if title:
        td.text((cx, cy - int(round(18 * scale))), title, fill=(248, 250, 252), font=title_font, anchor="mm")
    if subtitle:
        td.text((cx, cy + int(round(115 * scale))), subtitle, fill=(148, 163, 184), font=sub_font, anchor="mm")

    bar_w = int(round(min(width * 0.46, 720 * scale)))
    bar_h = max(6, int(round(8 * scale)))
    bar_x0 = cx - bar_w // 2
    bar_y0 = cy + int(round(52 * scale))
    td.rounded_rectangle((bar_x0, bar_y0, bar_x0 + bar_w, bar_y0 + bar_h), radius=bar_h // 2, fill=(44, 64, 98))

    def _encode(force_cpu: bool = False) -> tuple[int, bytes]:
        if force_cpu:
            cmd = [
                ffmpeg_bin, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p", "-an", str(out_mp4),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        else:
            proc, _ = _open_ffmpeg_pipe(ffmpeg_bin, out_mp4, width, height, fps)
        stderr = b""
        try:
            assert proc.stdin is not None
            anim_frames = max(1, min(frames, int(round(fps * 1.1))))
            static_bytes: bytes | None = None
            for i in range(frames):
                if i >= anim_frames:
                    if static_bytes is None:
                        done_im = base.copy()
                        ImageDraw.Draw(done_im).rounded_rectangle(
                            (bar_x0, bar_y0, bar_x0 + bar_w, bar_y0 + bar_h), radius=bar_h // 2, fill=accent_hex
                        )
                        static_bytes = done_im.tobytes()
                    raw = static_bytes
                else:
                    u = ease_in_out_cubic((i + 1) / float(anim_frames))
                    cur_w = max(bar_h, int(round(bar_w * u)))
                    im = base.copy()
                    ImageDraw.Draw(im).rounded_rectangle(
                        (bar_x0, bar_y0, bar_x0 + cur_w, bar_y0 + bar_h), radius=bar_h // 2, fill=accent_hex
                    )
                    raw = im.tobytes()
                try:
                    proc.stdin.write(raw)
                except BrokenPipeError:
                    break
        except BaseException:
            proc.kill()
            raise
        finally:
            if proc.stdin is not None:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            if proc.stderr is not None:
                stderr = proc.stderr.read()
                proc.stderr.close()
            rc = proc.wait()
        return rc, stderr

    rc, stderr = _encode(force_cpu=False)
    if rc != 0:
        rc, stderr = _encode(force_cpu=True)
    if rc != 0:
        raise RuntimeError(f"Chapter card encode failed: {stderr.decode('utf-8', errors='replace')[-600:]}")
    return out_mp4


def render_animated_stickman_clip(
    ffmpeg_bin: str,
    bg_path: Path,
    scene: dict[str, Any],
    project: dict[str, Any],
    out_mp4: Path,
    frames: int,
    motion: str = "zoom_in",
    phase: str = "tension",
    word_timestamps: list[dict[str, Any]] | None = None,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    speech_words: list[dict[str, Any]] | None = None,
    voice_path: Path | None = None,
    voice_offset: float = 0.0,
    vf_filter: str = "",
) -> Path:
    """Render true 30fps animated stickman (blink, expression pop, speech bounce, 2.5D parallax) over 3D bg."""
    chars = resolve_scene_characters(project, scene)
    if not chars:
        render_image(ffmpeg_bin, bg_path, out_mp4, frames, motion, phase, width, height, fps)
        return out_mp4

    raw_shot = str(scene.get("shot_type") or "").strip().lower()
    eff_shot = raw_shot if raw_shot in SHOT_LAYOUT_RULES else None
    eff_mood = str(scene.get("scene_mood_light") or "").strip().lower() or None
    eff_angle = str(scene.get("camera_angle") or "").strip().lower()
    if eff_angle == "close_up":
        eff_shot = "close_reaction"
    ground_ratio = scene.get("ground_level_ratio")

    base_bg = fit_cover_rgba(Image.open(bg_path), width, height)
    from vision_qa import sanitize_bg_top_strip
    base_bg = sanitize_bg_top_strip(base_bg)
    overscan_w = int(round(width * 1.24))
    overscan_h = int(round(height * 1.24))
    overscan_bg = fit_cover_rgba(base_bg, overscan_w, overscan_h)
    if eff_angle == "dutch_tilt":
        overscan_bg = overscan_bg.rotate(4.0, resample=Image.Resampling.BILINEAR, expand=False)
    # Ricks Clips bokeh depth-of-field separation on close-up reactions
    if eff_shot == "close_reaction":
        overscan_bg = overscan_bg.filter(ImageFilter.GaussianBlur(radius=6))
    overscan_bg = overscan_bg.convert("RGB")

    from stage_2d import layers, position_actor, rig_frame, validate_tracks, effects
    tracks = scene.get("action_tracks") or []
    validate_tracks(tracks)
    use_stage = bool(tracks or any(scene.get(k) for k in ("anchors","mask","window","vehicle","effect","transfer")))
    stage_bg = base_bg.convert("RGB") if use_stage else None
    lighting = scene_lighting(base_bg, chars)
    is_hook = _is_hook_scene(scene, project, phase)
    raw_loc = str(scene.get("location_key") or scene.get("location_id") or "").strip().lower()
    skip_ground_shadow = any(tok in raw_loc for tok in ("ocean", "underwater", "sea", "water", "void", "sky", "space"))

    from director_skill_router import direct_scene

    words = speech_words if speech_words is not None else word_timestamps or []
    offset = 0.0 if speech_words is not None or not words else float(words[0]["startSec"])
    local_words = [{**w, "startSec": w["startSec"] - offset, "endSec": w.get("endSec", w["startSec"]) - offset}
                   for w in words] if offset else words
    direction = direct_scene(scene, local_words, frames, fps)
    kind = direction["kind"]
    marks = direction["marks"]
    reaction_frame = marks[0] if marks else _find_reaction_frame(frames, fps, [], None)
    # Anchor twist / comedy_silence reaction strictly to explicit anchor_word when provided
    explicit_anchor = str(scene.get("comedy_silence_anchor_word") or scene.get("twist_anchor_word") or "").strip()
    if explicit_anchor and local_words:
        from edit_styles import speech_anchors
        found_anc = speech_anchors(local_words, [explicit_anchor])
        if found_anc:
            reaction_frame = max(0, min(frames - 1, round(found_anc[0] * fps)))
            marks = [reaction_frame] + [m for m in marks if m != reaction_frame]
    meta_pacing = str((project.get("meta") or {}).get("pacing") or "").strip().lower()
    explicit_calm = scene.get("calm_story")
    calm_story = bool(explicit_calm) if explicit_calm is not None else (meta_pacing == "storytelling" or width > height)
    quiet = calm_story or kind == "hold"
    lead_index = next((i for i, c in enumerate(chars) if c["is_speaking"]),
                      next((i for i, c in enumerate(chars) if not c["crowd"]), 0))
    lead = chars[lead_index]
    if not quiet and words and not lead["crowd"] and lead["expression"] == "neutral":
        if kind == "question":
            lead["expression"] = "suspicious"
            if lead["pose"] == "standing" and lead["prop"] == "none":
                lead["pose"] = "shrug"
        elif kind == "reveal" and marks:
            lead["expression"] = "happy" if lead["is_speaking"] and sum(not c["crowd"] for c in chars) > 1 else "shocked"
    for char in chars:
        if char is not lead and not char["crowd"] and lead["is_speaking"] and not quiet:
            if char["expression"] == "neutral" and kind == "reveal" and marks:
                char["expression"] = "shocked"
    actors: list[dict[str, Any]] = []
    beat_for_expr = str(scene.get("beat") or scene.get("phase") or "").strip().lower()
    if beat_for_expr:
        from expressions_2d import enforce_beat_expression_and_icon
        for _c in chars:
            if not _c.get("crowd"):
                _new_e, _ = enforce_beat_expression_and_icon(beat_for_expr, _c.get("expression"), "none", _c.get("pose"))
                _c["expression"] = _new_e
    for spec, placement in zip(chars, actor_placements(chars, eff_shot, ground_ratio, width, height, camera_angle=eff_angle)):
        char_h = placement.height
        foot_cx, foot_y = position_actor(scene, spec, placement, width, height) if use_stage else (placement.x, placement.foot_y)
        peak_expr = str(spec.get("expression") or "neutral")
        immediate = is_hook and (not marks or reaction_frame < fps * .3)
        start_expr = peak_expr if immediate else _OPENING_EXPR_MAP.get(peak_expr, peak_expr)
        peak_pose = str(spec.get("pose") or "standing")
        explicit_open_pose = str(spec.get("opening_pose") or spec.get("setup_pose") or "").strip()
        start_pose = explicit_open_pose or (peak_pose if immediate else _OPENING_POSE_MAP.get(peak_pose, peak_pose))
        start_spec = {**spec, "expression": start_expr, "pose": start_pose}
        actor_mood = eff_mood or spec.get("scene_mood_light")

        def variants(state):
            def sprite(**options):
                # Z-order lock: NEVER apply ambient mood tint/lighting directly to mascot sprite
                sp_raw = render_stickman_rgba(state, target_height=char_h, supersample=3,
                                              mood_light=None, lighting=None, **options)
                if placement.close_up:
                    sp_raw = crop_close_reaction_sprite(sp_raw, waist_ratio=0.68, soft_bottom_fade=True)
                return sp_raw
            normal = sprite()
            blink = sprite(blink=True) if not spec["crowd"] else normal
            talk = sprite(talk_open=True) if spec["is_speaking"] else normal
            return normal, blink, talk

        rigged = bool(scene.get("vehicle") or scene.get("transfer")) or any(t["actor"] == spec["id"] for t in tracks)
        if rigged and not tracks:
            scene = {**scene, "action_tracks": []}
        if scene.get("vehicle"):
            char_h = round(min(width,height)*.45)
        if rigged:
            body = {**spec, "pose":"standing", "prop":"none", "_rig_body":True, "_profile":scene.get("_view") == "side"}
            if scene.get("_view") == "front" and not scene.get("acting"):
                body["facing"] = "front"
            peak_open, peak_blink, peak_talk = variants(body)
            shock_sprite = render_stickman_rgba(
                {**body, "expression": "shocked"},
                target_height=char_h, supersample=3, draw_legs=not placement.close_up,
            )
        else:
            peak_open, peak_blink, peak_talk = variants(spec)
        if scene.get("acting"):
            start_open, start_blink, start_talk = variants({**(body if rigged else spec), "expression": scene["acting"]["from"]})
        elif start_expr == peak_expr and start_pose == peak_pose:
            start_open, start_blink, start_talk = peak_open, peak_blink, peak_talk
        else:
            start_open, start_blink, start_talk = variants(start_spec)
        sw = int(round(peak_open.height * 0.38))
        sh = max(14, int(round(peak_open.height * 0.045)))
        shadow_patch = _make_shadow_patch(base_bg, foot_cx, foot_y, sw, sh)
        actors.append(
            {
                "id": spec["id"],
                "rigged": rigged,
                "shock_sprite": shock_sprite if rigged else None,
                "world_x": foot_cx - width * 0.5,
                "world_y": foot_y - height * 0.5,
                "char_h": char_h,
                "placement": placement,
                "is_speaking": spec["is_speaking"],
                "crowd": spec["crowd"],
                "start_open": start_open,
                "start_blink": start_blink,
                "start_talk": start_talk,
                "peak_open": peak_open,
                "peak_blink": peak_blink,
                "peak_talk": peak_talk,
                "shadow": shadow_patch,
                "facing": str(spec.get("facing") or "right"),
                "prop": str(spec.get("prop") or "none"),
                "pose": str(spec.get("pose") or "standing"),
                "blink_offset": len(actors) * 19,
            }
        )

    burst_start = 0 if is_hook and not marks else reaction_frame
    if is_hook:
        badge_start = max(1, int(round(fps * 0.15)))
    else:
        badge_start = burst_start
    subshots = _plan_virtual_subshots(
        frames,
        fps,
        eff_shot,
        reaction_frame if marks or not words else -1,
        actors[lead_index]["world_x"],
        actors[lead_index]["world_y"],
        allow=not quiet and not scene.get("disable_virtual_subshots") and motion not in ("punch_in", "shake", "static"),
        cuts=direction["cuts"] if words else None,
    )
    bokeh_overscan_bg = (
        overscan_bg.filter(ImageFilter.GaussianBlur(radius=5))
        if any(s["bokeh"] for s in subshots) and eff_shot != "close_reaction"
        else overscan_bg
    )
    snap_frames = [] if quiet or motion in ("punch_in", "shake", "static") or eff_shot == "close_reaction" else _find_snap_frames(
        frames,
        fps,
        scene.get("speech_highlights") or scene.get("highlight_words"),
        words,
        scene_relative=(speech_words is not None),
        reaction_frame=None,
    )
    snap_frames = [f for f in snap_frames if all(abs(f - s["start"]) >= .6 * fps for s in subshots[1:])]
    dim_black = Image.new("RGB", (width, height), (0, 0, 0)) if snap_frames else None
    if eff_angle == "over_shoulder":
        fg_side = "left" if str(chars[lead_index].get("facing") or "right") == "left" else "right"
        fg_layer_img: Image.Image | None = _render_over_shoulder_fg(width, height, side=fg_side)
        fg_behind_mascot = False
    else:
        fg_type = _resolve_foreground_layer(scene, eff_angle, eff_mood)
        fg_layer_img = _render_foreground_layer(fg_type, width, height)
        # Keep light beams / god rays / dust strictly BEHIND cards & mascot sprite (Z-order lock!)
        fg_behind_mascot = fg_type == "god_rays_dust_fg"

    from card_animator_2d import infer_card_template_from_scene, render_card_overlay_rgba, validate_scene_card_binding
    card_tpl = infer_card_template_from_scene(scene)
    if card_tpl and not scene.get("card_template"):
        scene = {**scene, "card_template": card_tpl}
    validate_scene_card_binding(scene, strict=False)
    has_card_overlay = card_tpl not in {"", "none"}
    if has_card_overlay and height > width:
        from stickman_layout import graphic_safe_box
        gx0, gy0, gx1, gy1 = graphic_safe_box(width, height)
        # Guarantee overlap(card_bbox, cast_bbox) == 0px for ALL actors (host + secondary cast!)
        cast_head_tops: list[int] = []
        for _a in actors:
            _sp = _a["peak_open"]
            _bb = _sp.getbbox()
            _py = _a["placement"].top(_sp.height, height, waist_cropped=_a["placement"].close_up)
            _top_y = _py + (_bb[1] if _bb else int(round(_sp.height * 0.16)))
            cast_head_tops.append(_top_y)
        min_head_top = min(cast_head_tops) if cast_head_tops else int(round(height * 0.45))
        safe_card_bottom = max(gy0 + int(round(height * 0.14)), min(int(round(height * 0.42)), min_head_top - 35))
        if eff_shot == "close_reaction":
            # Strictly ABOVE close_reaction bust head
            card_target_box = (gx0, gy0, gx1, safe_card_bottom)
        elif len(actors) >= 2:
            # Dual-cast scenes: center card cleanly ABOVE both characters (never over seller's head!)
            card_target_box = (gx0, gy0, gx1, safe_card_bottom)
        else:
            card_target_box = (gx0, gy0, gx1, min(safe_card_bottom, int(round(height * 0.36))))
    else:
        card_target_box = None
    levels = _speech_levels(ffmpeg_bin, voice_path, frames, fps, words, offset, voice_offset)
    for actor in actors:
        listener = not actor["is_speaking"] and not actor["crowd"] and chars[lead_index]["is_speaking"]
        actor["listener"] = listener
        actor["reaction"] = _reaction_timing(reaction_frame, frames, fps, listener)
        if scene.get("acting"):
            actor["reaction"] = round(frames * scene["acting"]["at"])
        elif is_hook and not explicit_anchor:
            actor["reaction"] = 0

    dialogue = any(a["listener"] for a in actors)
    auto_icon = "none" if quiet or lead["crowd"] or (dialogue and not scene.get("reaction_icon")) else _resolve_auto_reaction_icon(scene, [lead])
    beat_name = str(scene.get("beat") or scene.get("phase") or "").strip().lower()
    if beat_name in {"tip", "payoff", "outro", "loop_ending", "setup", "question", "rising_tension"}:
        from expressions_2d import enforce_beat_expression_and_icon
        _, auto_icon = enforce_beat_expression_and_icon(beat_name, chars[lead_index].get("expression"), auto_icon, chars[lead_index].get("pose"))
    badge_img = render_reaction_badge(auto_icon, size=max(52, int(round(actors[lead_index]["char_h"] * 0.19))))
    from edit_styles import normalize_counter_badge_spec

    counter_cfg = normalize_counter_badge_spec(scene.get("counter_badge"))
    hud_cfg = scene.get("survival_hud") if isinstance(scene.get("survival_hud"), dict) else None
    hud_scale = min(width / 1920.0, height / 1080.0) if width > height else width / 1080.0
    hud_day_font = _load_animator_font(max(20, int(round(30 * hud_scale))), bold=True) if hud_cfg else None
    hud_res_font = _load_animator_font(max(18, int(round(24 * hud_scale))), bold=True) if hud_cfg else None
    counter_font = None
    counter_label_font = None
    if counter_cfg:
        from PIL import ImageFont

        font_path = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"
        if font_path.is_file():
            counter_font = ImageFont.truetype(str(font_path), 54)
            counter_label_font = ImageFont.truetype(str(font_path), 34 if counter_cfg["end_value"] <= 0 else 24)
        else:
            counter_font = ImageFont.load_default()
            counter_label_font = ImageFont.load_default()
    lead_expr_str = str((chars[lead_index].get("expression")) or "").lower()
    burst_img = (
        None
        if quiet
        else (
            _render_shock_burst(size=max(260, int(round(actors[lead_index]["char_h"] * 0.62))))
            if lead_expr_str in ("shocked", "grit_teeth", "angry_purple")
            else None
        )
    )

    hud_layer = None
    if hud_cfg and project.get("meta", {}).get("preset") == "survival":
        hud_layer = draw_survival_hud(Image.new("RGBA", (width, height)), hud_cfg, width, height,
                                      day_font=hud_day_font, res_font=hud_res_font)
        hud_layer = [(box, hud_layer.crop(box)) for box in (
            (0, 0, width//2, height//6), (width//2, 0, width, height//6))]

    def _encode_frames(force_cpu: bool = False) -> tuple[int, bytes]:
        if force_cpu:
            vf_args = ["-vf", vf_filter] if vf_filter else []
            cmd = [
                ffmpeg_bin, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
                *vf_args,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p", "-an", str(out_mp4),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        else:
            proc, _ = _open_ffmpeg_pipe(ffmpeg_bin, out_mp4, width, height, fps, vf_filter=vf_filter)

        stderr = b""
        static_frame_cache: dict[tuple, bytes] = {}
        use_static_cache = not use_stage and calm_story and motion == "static" and not (counter_cfg and counter_font is not None)
        try:
            assert proc.stdin is not None
            denom = max(1, frames - 1)
            for i in range(frames):
                u = i / denom
                e = ease_in_out_cubic(u)
                t_rel = i / float(fps)
                if hud_layer and motion != 'static' and i % 2:
                    proc.stdin.write(raw_bytes)
                    continue

                if use_static_cache:
                    level = levels[i]
                    state_key = tuple(
                        (
                            (i - a["reaction"]) >= 0,
                            44 <= ((i + a["blink_offset"]) % 78) <= 47,
                            a["is_speaking"] and level >= .22 and not (44 <= ((i + a["blink_offset"]) % 78) <= 47),
                        )
                        for a in actors
                    )
                    cached_bytes = static_frame_cache.get(state_key)
                    if cached_bytes is not None:
                        try:
                            proc.stdin.write(cached_bytes)
                        except BrokenPipeError:
                            break
                        continue

                actor_zoom = 1.0
                cam_x = 0.0
                cam_y = 0.0
                bg_zoom_override: float | None = None
                bg_offset_x: float | None = None
                if quiet:
                    if motion == "static":
                        actor_zoom = 1.0
                    elif motion in ("slow_zoom_in", "zoom_in"):
                        actor_zoom = 1.0 + 0.035 * e
                    elif motion == "zoom_out":
                        actor_zoom = 1.04 - 0.04 * e
                    elif motion == "pan_right":
                        actor_zoom = 1.03
                        cam_x = -24.0 + 48.0 * e
                    elif motion == "pan_left":
                        actor_zoom = 1.03
                        cam_x = 24.0 - 48.0 * e
                    else:  # clamp arc_dolly_in / shake / punch_in to calm gentle drift
                        actor_zoom = 1.0 + 0.04 * e
                elif motion == "zoom_in":
                    actor_zoom = 1.0 + 0.12 * e
                    if i >= reaction_frame:
                        actor_zoom += 0.03 * ease_out_back((i - reaction_frame) / 14.0, s=0.9)
                elif motion == "slow_zoom_in":
                    actor_zoom = 1.0 + 0.08 * e
                elif motion == "punch_in":
                    # Dynamic hook punch-in starts IMMEDIATELY at frame 0.0 (7% over 0.40s)
                    pf = max(2, round(fps * (0.40 if is_hook else 0.267)))
                    start = 0 if is_hook else min(max(0, frames - pf), reaction_frame if marks else 0)
                    gain = 0.07 if is_hook else 0.12
                    actor_zoom = 1.0 + gain * (1 - (1 - clamp01((i - start) / pf)) ** 3)
                elif motion == "zoom_out":
                    actor_zoom = 1.13 - 0.13 * e
                elif motion == "arc_dolly_in":
                    # True 2.5D curved orbit dolly: FG pushes 1.0->1.16 (+sin*30px), BG glides slower 1.04->1.10 (-sin*75px)
                    arc = math.sin(u * math.pi)
                    actor_zoom = 1.0 + 0.16 * e
                    cam_x = -arc * 30.0  # subtract cam_x shifts FG +30px right
                    bg_zoom_override = 1.04 + 0.06 * e
                    bg_offset_x = arc * 75.0  # +x0 shifts visible BG left (-75px counter-phase)
                elif motion == "pan_right":
                    actor_zoom = 1.06
                    cam_x = -46.0 + 92.0 * e
                elif motion == "pan_left":
                    actor_zoom = 1.06
                    cam_x = 46.0 - 92.0 * e
                elif motion == "shake":
                    actor_zoom = 1.08
                    dist = abs(i - reaction_frame)
                    if dist < 16:
                        amp = (1.0 - dist / 16.0) * 14.0
                        cam_x = math.sin(i * 1.9) * amp
                        cam_y = math.cos(i * 2.3) * amp * 0.7
                else:  # continuous gentle zoompan drift (3.5%) so no frame stays static > 1.2s
                    actor_zoom = 1.0 + 0.035 * e

                # Trigger subtle twist camera shake right at reaction_frame on angry_purple / shake twists
                if (not quiet) and lead_expr_str == "angry_purple" and motion != "shake":
                    dist_tw = i - reaction_frame
                    if 0 <= dist_tw < 14:
                        amp_tw = (1.0 - dist_tw / 14.0) * 11.0
                        cam_x += math.sin(i * 2.1) * amp_tw
                        cam_y += math.cos(i * 2.5) * amp_tw * 0.65

                if is_hook and not quiet and motion != "punch_in":
                    actor_zoom += 0.07 * (1.0 - (1.0 - clamp01(i / max(1.0, fps * 0.40))) ** 3)

                if eff_angle == "low_angle":
                    cam_y -= 48.0

                seg = next((s for s in subshots if s["start"] <= i < s["end"]), subshots[-1])
                actor_zoom *= seg["zoom_mult"]
                cam_x += seg["focus_x"]
                cam_y += seg["focus_y"]
                active_bg = bokeh_overscan_bg if seg["bokeh"] else overscan_bg

                snap_dz, bg_dim = _snap_zoom_impulse(i, snap_frames, fps=fps)
                actor_zoom = min(1.17 if dialogue else 1.38, actor_zoom + snap_dz)
                if dialogue:
                    cam_x += actors[lead_index]["world_x"] * (1 - 1 / actor_zoom) * .55
                if seg["mode"] == "closeup" or eff_shot == "close_reaction":
                    # Keep the speaker's face inside the frame on off-centre shots.
                    lead_x = actors[lead_index]["world_x"]
                    cam_x = lead_x * (1 - 1 / actor_zoom)
                if seg["mode"] == "closeup":
                    cam_y += height * .06

                cam = StageCamera25D(cam_x=cam_x, cam_y=cam_y, actor_zoom=actor_zoom, out_w=width, out_h=height)
                frame = cam.render_bg(
                    active_bg,
                    base_fit=0.86,
                    bg_zoom_override=bg_zoom_override,
                    bg_offset_x=bg_offset_x,
                )
                if use_stage:
                    frame, stage_front = layers(stage_bg, scene, t_rel + scene.get("_shot_offset", 0) / fps)
                if dim_black is not None and bg_dim > 0.005:
                    frame = Image.blend(frame, dim_black, bg_dim)
                # Z-order stage 2: atmospheric light beams/dust BEHIND cards and mascot sprite
                if fg_layer_img is not None and fg_behind_mascot:
                    fw, fh = fg_layer_img.size
                    fg_dx = int(round(-cam_x * 1.45))
                    x0 = max(0, min(fw - width, (fw - width) // 2 + fg_dx))
                    y0 = max(0, min(fh - height, (fh - height) // 2))
                    fg_crop = fg_layer_img.crop((x0, y0, x0 + width, y0 + height))
                    frame.paste(fg_crop, (0, 0), fg_crop)
                # Z-order stage 3: animated UI/infographic card inside GRAPHIC_SAFE_BOX BEHIND mascot sprite
                if has_card_overlay:
                    # Punch-in scales card slightly on hook scenes too (0.0s..0.40s)
                    card_fi = i
                    card_rgba = render_card_overlay_rgba(
                        scene, None, width, height, card_fi, frames, fps=fps, target_box=card_target_box,
                    )
                    if card_rgba is not None:
                        if is_hook and i <= round(fps * 0.40):
                            c_zoom = 1.0 + 0.07 * (1.0 - (1.0 - clamp01(i / max(1.0, fps * 0.40))) ** 3)
                            cw_z, ch_z = max(width, round(width * c_zoom)), max(height, round(height * c_zoom))
                            card_rgba = card_rgba.resize((cw_z, ch_z), Image.Resampling.BILINEAR).crop(
                                ((cw_z - width) // 2, (ch_z - height) // 2, (cw_z - width) // 2 + width, (ch_z - height) // 2 + height)
                            )
                        frame.paste(card_rgba, (0, 0), card_rgba)
                level = levels[i]

                for idx_a, a in enumerate(actors):
                    sx, sy, pz = cam.project_actor(a["world_x"], a["world_y"])
                    if use_stage:
                        sx, sy, pz = width / 2 + a["world_x"], height / 2 + a["world_y"], 1.0
                    elapsed = i - a["reaction"]
                    is_peak = elapsed >= 0
                    blink_phase = (i + a["blink_offset"]) % 78
                    is_blink = 44 <= blink_phase <= 47
                    is_talk = a["is_speaking"] and level >= .22 and not is_blink
                    if is_peak:
                        sp = a["peak_blink"] if is_blink else (a["peak_talk"] if is_talk else a["peak_open"])
                    else:
                        sp = a["start_blink"] if is_blink else (a["start_talk"] if is_talk else a["start_open"])

                    if a["rigged"]:
                        from stage_2d import action_state
                        seconds = t_rel + scene.get("_shot_offset", 0) / fps
                        action = action_state(tracks, a["id"], seconds)["action"]
                        if scene.get("acting"):
                            sprite = sp
                        else:
                            sprite = a["shock_sprite"] if action == "shock" else a["peak_blink"] if is_blink else a["peak_talk"] if is_talk else a["peak_open"]
                        rig_frame(frame, sprite, a, scene, seconds)
                        continue
                    pop_scale = 1.0
                    if not quiet and not a["crowd"] and 0 <= elapsed < 10:
                        pop_scale += (.025 if a["listener"] or dialogue else .06) * math.sin(elapsed / 9 * math.pi)
                    sq_x, sq_y = (1.0, 1.0) if (quiet or a["crowd"]) else _squash_stretch(elapsed)
                    if not quiet and not a["crowd"] and -6 <= elapsed < 0:
                        # Anticipation with feet planted before the change of pose.
                        sq_y -= .035 * math.sin((elapsed + 6) / 6 * math.pi)
                    # Subtle organic breathing sway so body/hands never look frozen solid
                    breath_phase = t_rel * 2.9 + idx_a * 1.1
                    breath_scale = 1.0 if a["crowd"] else (1.0 + 0.008 * math.sin(breath_phase))
                    breath_y = 0.0 if a["crowd"] else (2.5 * math.sin(breath_phase))
                    total_scale_x = pz * pop_scale * sq_x * breath_scale
                    total_scale_y = pz * pop_scale * sq_y * (1.0 + (breath_scale - 1.0) * 1.2)
                    if abs(total_scale_x - 1.0) > 0.008 or abs(total_scale_y - 1.0) > 0.008:
                        nw = max(16, int(round(sp.width * total_scale_x)))
                        nh = max(16, int(round(sp.height * total_scale_y)))
                        sp_draw = sp.resize((nw, nh), Image.Resampling.BILINEAR)
                    else:
                        sp_draw = sp
                    if eff_angle == "dutch_tilt":
                        sp_draw = sp_draw.rotate(3.0, resample=Image.Resampling.BILINEAR, expand=True)

                    sh_img = a["shadow"]
                    if abs(pz - 1.0) > 0.015:
                        sh_w = max(16, int(round(sh_img.width * pz)))
                        sh_h = max(12, int(round(sh_img.height * pz)))
                        sh_draw = sh_img.resize((sh_w, sh_h), Image.Resampling.BILINEAR)
                    else:
                        sh_draw = sh_img
                    if not a["placement"].close_up and not a["crowd"] and not skip_ground_shadow and not (use_stage and a["pose"] == "sitting"):
                        frame.paste(sh_draw, (int(round(sx - sh_draw.width / 2)), int(round(sy - sh_draw.height / 2))), sh_draw)

                    bounce = (((level * 1.0 if calm_story else level * 3.5) if a["is_speaking"] else 0.0) + breath_y)
                    if not quiet and a["listener"] and 0 <= elapsed < 10:
                        bounce -= 4.0 * math.sin(elapsed / 9 * math.pi)
                    paste_x = int(round(sx - sp_draw.width / 2))
                    if a["placement"].close_up:
                        # Clean waist-cropped bust resting strictly above SUBTITLE_SAFE_ZONE (0px alpha overlap)
                        from stickman_layout import subtitle_safe_box
                        _sub_top = subtitle_safe_box(width, height)[1] if height > width else height
                        _target_top = a["placement"].top(sp_draw.height, height, waist_cropped=True)
                        _bb_sp = sp_draw.getbbox()
                        _bot_alpha = _target_top + (_bb_sp[3] if _bb_sp else sp_draw.height)
                        if height > width and _bot_alpha > _sub_top - 12:
                            _target_top -= (_bot_alpha - (_sub_top - 12))
                        paste_y = max(0, round(_target_top - min(2.0, max(-2.0, bounce))))
                    else:
                        paste_y = round(sy - sp_draw.height * .94 - bounce)
                    if burst_img is not None and idx_a == lead_index and burst_start <= i < burst_start + 18:
                        if abs(pz - 1.0) > 0.015:
                            bw_z = max(24, int(round(burst_img.width * pz)))
                            bh_z = max(24, int(round(burst_img.height * pz)))
                            b_cur = burst_img.resize((bw_z, bh_z), Image.Resampling.BILINEAR)
                        else:
                            b_cur = burst_img
                        bx_b = int(round(sx - b_cur.width / 2))
                        by_b = int(round(paste_y + sp_draw.height * 0.345 - b_cur.height / 2))
                        frame.paste(b_cur, (bx_b, by_b), b_cur)
                    frame.paste(sp_draw, (paste_x, paste_y), sp_draw)

                if use_stage:
                    frame.paste(stage_front, (0, 0), stage_front)
                    if scene.get("effect") != "steam" or not any(a["rigged"] for a in actors):
                        effects(frame, scene, t_rel + scene.get("_shot_offset", 0) / fps)
                    if motion != "static":
                        frame = cam.render_bg(frame, base_fit=.92)
                if badge_img is not None and i >= badge_start:
                    lead = actors[lead_index]
                    sx, sy, pz = cam.project_actor(lead["world_x"], lead["world_y"])
                    bu = clamp01((i - badge_start) / 8.0)
                    b_scale = max(0.05, ease_out_back(bu, s=1.8)) * pz
                    bw = max(10, int(round(badge_img.width * b_scale)))
                    bh = max(10, int(round(badge_img.height * b_scale)))
                    b_draw = badge_img.resize((bw, bh), Image.Resampling.BILINEAR)
                    side = -1 if lead["facing"] == "left" else 1
                    has_raised_prop = lead["prop"] != "none" and lead["pose"] in ("pointing_up", "panicking")
                    # Shift badge above/opposite raised hand prop (phone, etc.) so they never overlap
                    b_x_off = -0.38 if has_raised_prop else 0.34
                    b_y_off = 0.68 if lead["placement"].close_up else (0.94 if has_raised_prop else 0.88)
                    bx = int(round(sx + side * lead["char_h"] * b_x_off * pz - bw / 2))
                    by = int(round(sy - lead["char_h"] * b_y_off * pz - bh / 2))
                    # Icon & Badge Collision Guard: clamp below UI card & >= 60px above SUBTITLE_SAFE_ZONE
                    from stickman_layout import REACTION_ICON_SUBTITLE_GAP_PX, subtitle_safe_box
                    if height > width:
                        sub_box = subtitle_safe_box(width, height)
                        min_gap = max(24, round(REACTION_ICON_SUBTITLE_GAP_PX * height / 1920.0))
                        if lead["placement"].close_up:
                            bx = max(int(width * 0.06), min(int(width * 0.94) - bw, int(round(sx + (-0.36 if has_raised_prop else 0.30) * lead["char_h"] - bw / 2))))
                            min_top = (card_target_box[3] + 12) if card_target_box else int(height * 0.14)
                            max_bot = sub_box[1] - min_gap
                            if max_bot - bh >= min_top:
                                by = max(min_top, min(max_bot - bh, int(round(height * 0.45))))
                            else:
                                by = max(int(height * 0.14), min(max_bot - bh, by))
                        else:
                            bx, by = avoid_subtitle_overlap(bx, by, bw, bh, sub_box, width, height, min_gap_px=min_gap)
                    else:
                        sub_box = None
                        min_gap = 24
                        bx, by = avoid_subtitle_overlap(bx, by, bw, bh, sub_box, width, height, min_gap_px=min_gap)
                    frame.paste(b_draw, (bx, by), b_draw)

                if fg_layer_img is not None and not fg_behind_mascot:
                    fw, fh = fg_layer_img.size
                    fg_dx = int(round(-cam_x * 1.45))
                    x0 = max(0, min(fw - width, (fw - width) // 2 + fg_dx))
                    y0 = max(0, min(fh - height, (fh - height) // 2))
                    fg_crop = fg_layer_img.crop((x0, y0, x0 + width, y0 + height))
                    frame.paste(fg_crop, (0, 0), fg_crop)

                # Optional animated Counter Badge / Top Pill (y ~= 13%)
                if counter_cfg and counter_font is not None:
                    prog = 1.0 - (1.0 - clamp01(i / max(1.0, fps * 1.05))) ** 3
                    frame = draw_counter_badge_pill(
                        frame, counter_cfg, progress=prog, width=width, height=height,
                        counter_font=counter_font, counter_label_font=counter_label_font,
                    )
                if hud_layer:
                    for box, layer in hud_layer:
                        frame.paste(layer, box, layer)
                elif hud_cfg:
                    frame = draw_survival_hud(
                        frame, hud_cfg, width=width, height=height,
                        day_font=hud_day_font, res_font=hud_res_font,
                    )

                raw_bytes = frame.tobytes()
                if use_static_cache:
                    static_frame_cache[state_key] = raw_bytes
                try:
                    proc.stdin.write(raw_bytes)
                except BrokenPipeError:
                    break
        except BaseException:
            proc.kill()
            raise
        finally:
            if proc.stdin is not None:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            if proc.stderr is not None:
                stderr = proc.stderr.read()
                proc.stderr.close()
            rc = proc.wait()
        return rc, stderr

    rc, stderr = _encode_frames(force_cpu=False)
    if rc != 0:
        rc, stderr = _encode_frames(force_cpu=True)
    if rc != 0:
        raise RuntimeError(f"Animated stickman encode failed: {stderr.decode('utf-8', errors='replace')[-800:]}")
    return out_mp4
