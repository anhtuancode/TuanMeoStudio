"""
render_short.py â€” Automated AI Image/Clip + Edge TTS + FFmpeg Short Video Renderer.

Usage:
    python engine/render_short.py projects/<project_name>/project.json
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import math
import os
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from contextlib import ExitStack, contextmanager
from typing import Any

import edge_tts

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_AUDIO_DIR = ROOT_DIR / "assets" / "audio"
ASSETS_FONTS_DIR = ROOT_DIR / "assets" / "fonts"


def _subtitle_font_name() -> str:
    if ASSETS_FONTS_DIR.is_dir() and any(ASSETS_FONTS_DIR.glob("*.ttf")):
        return "Be Vietnam Pro"
    return "Arial Black"

WIDTH = 1080
HEIGHT = 1920
FPS = 30


def resolve_project_dimensions(project: dict[str, Any] | None) -> tuple[int, int]:
    """Return (width, height): explicit meta.width/height, 1920x1080 for 16:9, or default 1080x1920."""
    meta = (project or {}).get("meta") if isinstance(project, dict) else None
    if isinstance(meta, dict):
        mw, mh = meta.get("width"), meta.get("height")
        if (
            isinstance(mw, int) and not isinstance(mw, bool) and mw > 0
            and isinstance(mh, int) and not isinstance(mh, bool) and mh > 0
        ):
            return int(mw), int(mh)
        fmt = str(meta.get("aspect_ratio") or meta.get("format") or "").strip().lower()
        if fmt in {"16:9", "16x9", "landscape", "long_16_9"}:
            return 1920, 1080
    return WIDTH, HEIGHT


_BINARY_CACHE: dict[str, str] = {}


def find_binary(name: str) -> str:
    exe = shutil.which(name)
    if exe:
        return exe
    cached = _BINARY_CACHE.get(name)
    if cached and Path(cached).exists():
        return cached
    winget_root = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet"
    winget_bin = winget_root / "Links" / f"{name}.exe"
    if winget_bin.exists():
        _BINARY_CACHE[name] = str(winget_bin)
        return str(winget_bin)
    packages_dir = winget_root / "Packages"
    if packages_dir.is_dir():
        for pattern in (f"Gyan.FFmpeg*/*/bin/{name}.exe", f"*/**/bin/{name}.exe"):
            for match in packages_dir.glob(pattern):
                if match.is_file():
                    _BINARY_CACHE[name] = str(match)
                    return str(match)
    raise FileNotFoundError(f"Required binary '{name}' not found in PATH or WinGet.")


def fingerprint(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def media_signature(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def write_json(path: Path, value: Any) -> None:
    from phase2_common import safe_replace_file

    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    safe_replace_file(pending, path)


def cached_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def run_cmd(cmd: list[str], desc: str = "") -> None:
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({desc}):\n{' '.join(cmd)}\n{res.stderr[-1500:]}")


def get_duration(ffprobe_bin: str, media_path: Path) -> float:
    res = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


_VIENEU_TTS_CACHE: Any = None
DEFAULT_VIENEU_VOICE = "Hải Đăng"


def _get_vieneu_tts() -> Any:
    global _VIENEU_TTS_CACHE
    if _VIENEU_TTS_CACHE is None:
        from vieneu import Vieneu

        _VIENEU_TTS_CACHE = Vieneu()
    return _VIENEU_TTS_CACHE


def _rate_to_atempo(rate: str) -> float:
    raw = (rate or "").strip().replace("%", "")
    try:
        pct = float(raw)
    except ValueError:
        return 1.0
    return max(0.8, min(1.5, 1.0 + pct / 100.0))


def split_storytelling_clauses(text: str) -> list[tuple[str, int]]:
    """Split long Vietnamese narration into natural clauses with calm pause_ms (< 500ms for silencedetect safety)."""
    raw = str(text or "").strip()
    if not raw:
        return []
    # Split keeping delimiter type so ellipsis / em-dash / newline get longer dramatic pause (440ms)
    parts = re.split(r"(\.{3,}|…|—|\n|[.?!]+(?:\s+|$))", raw)
    chunks: list[tuple[str, int]] = []
    i = 0
    while i < len(parts):
        seg = " ".join(parts[i].split()).strip()
        delim = parts[i + 1] if i + 1 < len(parts) else ""
        i += 2
        if not seg:
            continue
        is_dramatic = any(tok in delim for tok in ("...", "…", "—", "\n"))
        pause_ms = 440 if is_dramatic else (320 if any(c in delim for c in ".?!") else 0)
        chunks.append((seg, pause_ms))
    if not chunks:
        return [(raw, 0)]
    # Merge tiny fragments (< 4 words) with adjacent clause for natural VieNeu prosody
    merged: list[tuple[str, int]] = []
    for txt, pms in chunks:
        if merged and len(txt.split()) < 4:
            prev_t, _ = merged[-1]
            merged[-1] = (f"{prev_t} {txt}".strip(), pms)
        else:
            merged.append((txt, pms))
    if len(merged) >= 2 and len(merged[0][0].split()) < 4:
        first_t, _ = merged[0]
        second_t, second_p = merged[1]
        merged[1] = (f"{first_t} {second_t}".strip(), second_p)
        merged.pop(0)
    return merged


def synthesize_vieneu(
    text: str,
    voice: str,
    rate: str,
    out_mp3: Path,
    storytelling: bool = False,
    sentences: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Offline $0 Vietnamese TTS via VieNeu-TTS v3 Turbo (cached singleton, optional sentence-level nhấn nhá)."""
    from localization import apply_tts_phonetics

    raw_text = (text or "").strip()
    if not raw_text:
        raise RuntimeError("Empty text for VieNeu-TTS")
    preset_name = voice.split(":", 1)[1].strip() if ":" in voice else DEFAULT_VIENEU_VOICE
    if not preset_name:
        preset_name = DEFAULT_VIENEU_VOICE

    tts = _get_vieneu_tts()
    preset = tts.get_preset_voice(preset_name)
    if preset is None:
        preset = tts.get_preset_voice(DEFAULT_VIENEU_VOICE)
    ffmpeg_bin = find_binary("ffmpeg")
    tempo = _rate_to_atempo(rate)
    af_parts = []
    if abs(tempo - 1.0) >= 0.02:
        af_parts.append(f"atempo={tempo:.3f}")
    af_parts.extend([
        "highpass=f=80",
        "equalizer=f=125:t=q:w=1.0:g=2.2",
        "equalizer=f=3500:t=q:w=1.2:g=1.4",
        "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2dB",
    ])
    eq_filter = ",".join(af_parts)

    clauses = split_storytelling_clauses(raw_text) if storytelling else [(s, 0) for s in sentences or []]
    if len(clauses) >= 2:
        from audio_pipeline import _proportional_word_timings
        ffprobe_bin = find_binary("ffprobe")
        seg_files: list[Path] = []
        unpadded: list[Path] = []
        words: list[dict[str, Any]] = []
        cursor = 0.0
        try:
            for ci, (clause_txt, pause_ms) in enumerate(clauses):
                spoken = apply_tts_phonetics(clause_txt)
                audio = tts.infer(text=spoken, voice=preset)
                tmp_wav = out_mp3.with_suffix(f".c{ci}.wav")
                seg_mp3 = out_mp3.with_suffix(f".c{ci}.mp3")
                try:
                    tts.save(audio, str(tmp_wav))
                    run_cmd(
                        [ffmpeg_bin, "-y", "-i", str(tmp_wav), "-filter:a", eq_filter,
                         "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(seg_mp3)],
                        desc=f"vieneu clause {ci}",
                    )
                finally:
                    tmp_wav.unlink(missing_ok=True)
                seg_dur = get_duration(ffprobe_bin, seg_mp3)
                for word in _proportional_word_timings(clause_txt, seg_dur):
                    words.append({**word, "estimated": True, "startSec": cursor + word["startSec"],
                                  "endSec": cursor + word["endSec"]})
                is_last_c = ci == len(clauses) - 1
                if not is_last_c and pause_ms > 0:
                    pad_mp3 = out_mp3.with_suffix(f".c{ci}_pad.mp3")
                    run_cmd(
                        [ffmpeg_bin, "-y", "-i", str(seg_mp3), "-af", f"apad=pad_dur={pause_ms / 1000.0:.3f}",
                         "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(pad_mp3)],
                        desc=f"vieneu pause {ci}",
                    )
                    unpadded.append(seg_mp3)
                    seg_mp3 = pad_mp3
                    cursor += seg_dur + (pause_ms / 1000.0)
                else:
                    cursor += seg_dur
                seg_files.append(seg_mp3)
            concatenate_voice(ffmpeg_bin, seg_files, out_mp3.parent, out_mp3, has_narration=False)
        finally:
            for sf in seg_files + unpadded:
                try:
                    sf.unlink(missing_ok=True)
                except PermissionError:
                    # Windows may briefly hold a completed segment after FFmpeg exits.
                    if not out_mp3.is_file():
                        raise
                    print(f'[WARN] Chưa dọn được đoạn âm thanh tạm {sf.name}', flush=True)
        if not out_mp3.is_file() or out_mp3.stat().st_size == 0:
            raise RuntimeError("VieNeu-TTS returned empty storytelling audio")
        return words

    clean_text = apply_tts_phonetics(" ".join(raw_text.split()))
    audio = tts.infer(text=clean_text, voice=preset)

    tmp_wav = out_mp3.with_suffix(".vieneu_tmp.wav")
    try:
        tts.save(audio, str(tmp_wav))
        cmd = [ffmpeg_bin, "-y", "-i", str(tmp_wav), "-filter:a", eq_filter, "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3)]
        run_cmd(cmd, desc="vieneu wav->mp3")
    finally:
        tmp_wav.unlink(missing_ok=True)
    if not out_mp3.is_file() or out_mp3.stat().st_size == 0:
        raise RuntimeError("VieNeu-TTS returned empty audio")
    return []


async def synthesize_tts(
    text: str,
    voice: str,
    rate: str,
    out_mp3: Path,
    max_retries: int = 3,
    storytelling: bool = False,
    sentences: list[str] | None = None,
) -> list[dict[str, Any]]:
    from localization import apply_tts_phonetics

    if (voice or "").lower().startswith("vieneu:"):
        return synthesize_vieneu(text, voice, rate, out_mp3, storytelling=storytelling, sentences=sentences)
    text = apply_tts_phonetics(text)
    last_exc: Exception | None = None
    backoff_secs = (1.5, 3.5, 6.0)
    for attempt in range(max_retries):
        try:
            # edge-tts 7.4+ retries internally (default max_retries=2), multiplying outer retries and worsening rate-limits.
            try:
                communicate = edge_tts.Communicate(
                    text,
                    voice,
                    rate=rate,
                    boundary="WordBoundary",
                    max_retries=0,
                )
            except TypeError:
                communicate = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
            words: list[dict[str, Any]] = []
            with open(out_mp3, "wb") as f:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        start_sec = chunk["offset"] / 10_000_000.0
                        dur_sec = chunk["duration"] / 10_000_000.0
                        words.append(
                            {
                                "text": chunk["text"],
                                "startSec": start_sec,
                                "endSec": start_sec + dur_sec,
                            }
                        )
            if not out_mp3.is_file() or out_mp3.stat().st_size == 0:
                raise RuntimeError("Edge TTS returned empty audio stream")
            await asyncio.sleep(0.8)
            return words
        except Exception as exc:
            last_exc = exc
            out_mp3.unlink(missing_ok=True)
            if attempt + 1 >= max_retries:
                raise
            delay = backoff_secs[min(attempt, len(backoff_secs) - 1)]
            print(f"[WARN] Edge TTS retry {attempt + 1}/{max_retries - 1} after {delay:.1f}s ({type(exc).__name__})", flush=True)
            await asyncio.sleep(delay)
    assert last_exc is not None
    raise last_exc


def resolve_scene_media(scenes_dir: Path, scene: dict[str, Any], index: int) -> Path:
    explicit = scene.get("media")
    if explicit:
        p = scenes_dir / explicit
        if p.exists():
            return p

    stem = scene.get("id", f"scene_{index + 1:02d}")
    for candidate_stem in (stem, f"scene_{index + 1:02d}"):
        for ext in (".mp4", ".mov", ".webm", ".png", ".jpg", ".jpeg", ".webp"):
            p = scenes_dir / f"{candidate_stem}{ext}"
            if p.exists():
                return p
    raise FileNotFoundError(
        f"Missing media for scene '{stem}' in {scenes_dir}. Expected .png/.jpg/.mp4."
    )


def build_comedy_silence_filter(
    comedy_silence_windows: list[tuple[float, float]],
    input_label: str = "[bgm_ducked_pre]",
    output_label: str = "[bgm_ducked]",
) -> str:
    """Build FFmpeg filter dipping BGM to -60 dB (volume=0.001) during exact 0.35–0.40s silence vacuum windows."""
    if not comedy_silence_windows:
        return f"{input_label}anull{output_label}"
    chain = ",".join(
        f"volume=enable='between(t,{s:.3f},{e:.3f})':volume=0.001"
        for s, e in comedy_silence_windows
    )
    return f"{input_label}{chain}{output_label}"


def build_audio_filter_graph_summary(
    comedy_silence_windows: list[tuple[float, float]],
    *,
    is_loop_ending: bool = True,
    total_dur: float = 15.0,
    bgm_volume_db: float = -23.5,
) -> str:
    """Return the exact deterministic FFmpeg BGM/ducking/comedy_silence filter graph segment for inspection."""
    bgm_rel_db = max(-18.0, min(6.0, float(bgm_volume_db) + 16.0))
    parts = [
        f"[1:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,loudnorm=I=-16:TP=-1.5:LRA=11,volume={bgm_rel_db:.1f}dB[bgm_raw_pre]",
        "[bgm_raw_pre]anull[bgm_raw]" if is_loop_ending else f"[bgm_raw_pre]afade=t=out:st={max(0.0, total_dur - 0.45):.3f}:d=0.45[bgm_raw]",
        "[bgm_raw][vo_sc]sidechaincompress=threshold=0.06:ratio=2.5:attack=12:release=320[bgm_ducked_pre]",
        build_comedy_silence_filter(comedy_silence_windows),
    ]
    return ";".join(parts)


def verify_subtitle_invariant(subtitle_text: str, chunks: list[dict[str, Any]]) -> bool:
    """Assert that joining rendered chunk words loses zero characters vs subtitle_text (ignoring '|' and whitespace)."""
    expected = re.sub(r"[\s|\\n]+", "", str(subtitle_text or "")).casefold()
    actual = re.sub(r"[\s|\\n]+", "", "".join(str(w.get("text") or "") for c in chunks for w in c.get("words") or [])).casefold()
    return actual == expected


def _normalize_for_parity(text: str) -> str:
    """Normalize Vietnamese numbers <-> digits (e.g. 'không phần trăm' <-> '0%', 'ba triệu' <-> '3tr')."""
    from quality_check import normalize_vietnamese_numbers_for_subtitle

    t = normalize_vietnamese_numbers_for_subtitle(str(text or ""))
    t = t.replace("|", " ")
    t = re.sub(r"\bkhông\s+phần\s+trăm\b", "0%", t, flags=re.IGNORECASE)
    # Collapse thousand dots repeatedly ("3.000.000" -> "3000000")
    while re.search(r"(\d+)\.(\d{3})(?!\d)", t):
        t = re.sub(r"(\d+)\.(\d{3})(?!\d)", lambda m: m.group(1) + m.group(2), t)
    t = re.sub(r"(\d+)\s*[kK]\b", lambda m: str(int(m.group(1)) * 1000), t)
    t = re.sub(r"(\d+)\s*(?:tr|triệu)\b", lambda m: str(int(m.group(1)) * 1_000_000), t, flags=re.IGNORECASE)
    return t


def check_subtitle_narration_parity(
    narration: str,
    subtitle_text: str,
    *,
    max_drop_ratio: float = 0.15,
) -> dict[str, Any]:
    """Compare normalized content tokens & key numbers between narration and subtitle_text.

    Fails if subtitle drops > ``max_drop_ratio`` (default 15%) of narration keywords/numbers
    or drops any key number completely.
    """
    nar_norm = _normalize_for_parity(narration)
    sub_norm = _normalize_for_parity(subtitle_text)
    nar_nums = set(re.findall(r"\d+%?", nar_norm))
    sub_nums = set(re.findall(r"\d+%?", sub_norm))
    # Normalize trailing % for numeric parity comparison
    nar_digits = {n.rstrip("%") for n in nar_nums}
    sub_digits = {n.rstrip("%") for n in sub_nums}
    missing_nums = sorted(nar_digits - sub_digits)

    def _tokens(s: str) -> list[str]:
        return [tok for tok in re.findall(r"[0-9a-zàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]+", s.casefold()) if len(tok) >= 1]

    nar_toks = _tokens(nar_norm)
    sub_toks = _tokens(sub_norm)
    if not nar_toks:
        return {"passed": True, "drop_ratio": 0.0, "missing_nums": [], "missing_tokens": []}
    nar_set = set(nar_toks)
    sub_set = set(sub_toks)
    missing_toks = [t for t in nar_set if t not in sub_set]
    drop_ratio = len(missing_toks) / float(max(1, len(nar_set)))
    passed = (not missing_nums) and (drop_ratio <= max_drop_ratio)
    return {
        "passed": passed,
        "drop_ratio": round(drop_ratio, 4),
        "missing_nums": missing_nums,
        "missing_tokens": sorted(missing_toks),
    }


def assert_subtitle_invariant(
    subtitle_text: str,
    chunks: list[dict[str, Any]],
    *,
    narration: str | None = None,
    audio_duration_sec: float | None = None,
    scene_start: float = 0.0,
    scene_end: float | None = None,
    is_loop_ending: bool = False,
    max_drop_ratio: float = 0.15,
) -> None:
    """Fail-fast invariant checking 100% character preservation, zero '|', narration parity, and ffprobe timing."""
    joined_raw = " ".join(str(w.get("text") or "") for c in chunks for w in c.get("words") or [])
    if "|" in joined_raw:
        raise ValueError(f"Subtitle invariant violated: leftover '|' delimiter in chunks: {joined_raw!r}")
    if not verify_subtitle_invariant(subtitle_text, chunks):
        raise ValueError(f"Subtitle invariant violated: chunk text dropped characters vs subtitle_text={subtitle_text!r}")
    if narration:
        parity = check_subtitle_narration_parity(narration, subtitle_text, max_drop_ratio=max_drop_ratio)
        if parity["missing_nums"]:
            raise ValueError(f"Subtitle invariant violated: dropped key numbers {parity['missing_nums']} from narration")
        if not parity["passed"]:
            raise ValueError(
                f"Subtitle invariant violated: dropped {parity['drop_ratio'] * 100:.1f}% of narration tokens "
                f"(max {max_drop_ratio * 100:.0f}%), missing={parity['missing_tokens'][:8]}"
            )
    if chunks:
        if chunks[0]["start_sec"] < scene_start - 1e-3:
            raise ValueError(f"Subtitle chunk starts before scene_start ({chunks[0]['start_sec']} < {scene_start})")
        if audio_duration_sec is not None and audio_duration_sec > 0.15:
            expected_end = scene_start + audio_duration_sec
            if scene_end is not None and not is_loop_ending:
                max_allowed = scene_end - 0.02
                if chunks[-1]["end_sec"] > max_allowed + 1e-3:
                    raise ValueError(f"Subtitle chunk exceeds scene_end - 0.02 ({chunks[-1]['end_sec']} > {max_allowed})")
            elif is_loop_ending and chunks[-1]["end_sec"] < expected_end - 0.55:
                raise ValueError(f"Loop ending subtitle turns off too early ({chunks[-1]['end_sec']} vs {expected_end})")


def build_scene_clip(
    ffmpeg_bin: str,
    media_path: Path | None,
    out_mp4: Path,
    duration: float,
    motion: str,
    phase: str,
    warning_seconds: float = 2.5,
    scene: dict[str, Any] | None = None,
    project: dict[str, Any] | None = None,
    word_timestamps: list[dict[str, Any]] | None = None,
    speech_words: list[dict[str, Any]] | None = None,
    voice_path: Path | None = None,
    voice_offset: float = 0.0,
    width: int = WIDTH,
    height: int = HEIGHT,
) -> None:
    from camera_motion import post_process_clip_vfx, render_image, render_layered_image
    from director_skill_router import (
        direct_scene,
        normalize_layout_type,
        render_animated_split_screen_clip,
        render_animated_whiteboard_side_clip,
        render_desk_scan_beam_clip,
        render_split_screen_image,
        render_whiteboard_side_image,
        resolve_active_skill,
        scene_needs_retro_scanlines,
    )
    from duration_matcher import match_video
    from edit_styles import normalize_counter_badge_spec
    from stickman_compositor import extract_whiteboard_content, has_valid_whiteboard_content

    frames = max(1, round(duration * FPS))
    direction = direct_scene(scene or {}, speech_words or [], frames, FPS)
    punch_frame = min(max(0, frames - 6), next(iter(direction["marks"]), 0))
    if phase in ("hook", "hook_horror") and motion == "punch_shake":
        punch_frame = 0
    mood_light = str((scene or {}).get("scene_mood_light") or "").strip()
    active_skill = resolve_active_skill(project, scene)
    color_filter = str(active_skill.get("ffmpeg_color_vfx") or "")
    vignette_override = active_skill.get("vignette")
    retro_scanlines = scene_needs_retro_scanlines(project, scene, phase)
    layout_type = normalize_layout_type((scene or {}).get("layout_type"))
    if layout_type == "whiteboard_side" and not has_valid_whiteboard_content(scene):
        sid_lbl = str((scene or {}).get("id") or "scene")
        print(f"[WARN] {sid_lbl}: whiteboard_side thiếu nội dung (< 2 mục) -> fallback sang standard", flush=True)
        layout_type = "standard"
    if isinstance((scene or {}).get("chapter_card"), dict):
        from stickman_animator import render_chapter_card_clip

        bg_opt = media_path if (media_path is not None and media_path.is_file() and media_path.suffix.lower() not in {".mp4", ".mov", ".webm"}) else None
        render_chapter_card_clip(
            ffmpeg_bin, scene["chapter_card"], out_mp4, frames,
            width=width, height=height, fps=FPS, bg_path=bg_opt,
        )
        return
    if media_path is None:
        raise FileNotFoundError("Missing scene media path")
    if (project or {}).get('meta', {}).get('preset') == 'survival':
        from survival_motion import render_scene
        render_scene(ffmpeg_bin, media_path, out_mp4, project, scene, speech_words or [], voice_path, frames, FPS)
        return
    if media_path.suffix.lower() in {".mp4", ".mov", ".webm"}:
        vis = (scene or {}).get("visual") if isinstance((scene or {}).get("visual"), dict) else {}
        t_start = float(vis.get("clip_trim_start") or 0.0)
        raw_end = vis.get("clip_trim_end")
        t_end = float(raw_end) if raw_end not in (None, "", 0) else None
        match_video(
            ffmpeg_bin, find_binary("ffprobe"), media_path, out_mp4, frames,
            width, height, FPS, warning_seconds, phase,
            trim_start=t_start, trim_end=t_end,
        )
        clip_motion = str(vis.get("motion") or "").strip().lower()
        if vis.get("apply_motion") is True or (clip_motion and clip_motion != "static"):
            eff_clip_motion = clip_motion or str(motion or "slow_zoom_in").strip().lower()
            post_process_clip_vfx(
                ffmpeg_bin, out_mp4, frames, eff_clip_motion, phase,
                scene_mood_light=mood_light, width=width, height=height, fps=FPS,
                color_filter=color_filter, vignette_override=vignette_override,
                retro_scanlines=retro_scanlines, punch_frame=punch_frame,
            )
        if scene and normalize_counter_badge_spec(scene.get("counter_badge")):
            from PIL import Image
            from phase2_common import safe_replace_file
            from stickman_animator import draw_counter_badge_pill

            ov_png = out_mp4.with_suffix(".badge_ov.png")
            cb_out = out_mp4.with_suffix(".cb.mp4")
            try:
                blank = Image.new("RGBA", (width, height), (0, 0, 0, 0))
                blank = draw_counter_badge_pill(blank, scene.get("counter_badge"), progress=1.0, width=width, height=height)
                blank.save(ov_png, "PNG")
                run_cmd(
                    [
                        ffmpeg_bin, "-y", "-i", str(out_mp4), "-i", str(ov_png),
                        "-filter_complex", "[0:v][1:v]overlay=0:0,format=yuv420p",
                        "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-an",
                        str(cb_out),
                    ],
                    desc="web_dropin counter_badge overlay",
                )
                safe_replace_file(cb_out, out_mp4)
            finally:
                ov_png.unlink(missing_ok=True)
    else:
        out_mp4.with_suffix(".duration.json").unlink(missing_ok=True)
        card_anim = (scene or {}).get("card_anim")
        if isinstance(card_anim, dict) and card_anim.get("kind"):
            from card_animator_2d import render_animated_card_clip
            render_animated_card_clip(ffmpeg_bin, card_anim, out_mp4, frames, width=width, height=height, fps=FPS)
            return
        card_tpl = str((scene or {}).get("card_template") or "").strip().lower()
        has_stickman_actors = bool((scene or {}).get("stickman_overlay")) or (
            "stickman_overlay" not in (scene or {}) and bool((scene or {}).get("character_ids"))
        )
        bg_cand = media_path if (media_path is not None and media_path.stem.endswith("_bg")) else (media_path.with_name(f"{media_path.stem}_bg.png") if media_path is not None else None)
        if card_tpl and card_tpl != "none" and not (has_stickman_actors and bg_cand is not None and bg_cand.is_file()):
            from card_animator_2d import _parse_card_cfg_from_scene, render_animated_card_clip
            parsed_tpl, tpl_cfg = _parse_card_cfg_from_scene(scene or {})
            tpl_cfg.setdefault("kind", parsed_tpl or card_tpl)
            tpl_cfg.setdefault("location", str((scene or {}).get("location_key") or "office_open"))
            render_animated_card_clip(ffmpeg_bin, tpl_cfg, out_mp4, frames, width=width, height=height, fps=FPS)
            return
        info_anim = str((scene or {}).get("infographic_anim") or "").strip().lower()
        if info_anim:
            from infographic_animator import render_animated_infographic_clip
            if render_animated_infographic_clip(ffmpeg_bin, info_anim, out_mp4, frames, width=width, height=height, fps=FPS):
                return
        root_style = str((project or {}).get("style_ref") or "").strip()
        eff_style = str((scene or {}).get("scene_style") or root_style).strip()
        if eff_style == "whiteboard_sketch" and scene is not None and root_style != "stickman_2d_on_3d":
            from whiteboard_renderer import render_whiteboard_clip

            render_whiteboard_clip(ffmpeg_bin, scene, out_mp4, frames, word_timestamps=word_timestamps, width=width, height=height, fps=FPS)
            return
        is_integrated = str((project or {}).get("render_mode") or "").strip().lower() == "integrated_ai"
        bg_path = bg_cand if bg_cand is not None else media_path.with_name(f"{media_path.stem}_bg.png")
        fg_path = media_path.with_name(f"{media_path.stem}_fg.png")
        if layout_type in {"split_screen", "whiteboard_side"} and scene is not None and project is not None:
            layout_src = bg_path if bg_path.is_file() else media_path
            if layout_type == "split_screen" and scene.get("split_animate"):
                div_px = int((active_skill.get("layout_rules") or {}).get("divider_px") or 8)
                render_animated_split_screen_clip(
                    ffmpeg_bin, layout_src, out_mp4, scene, project, frames,
                    width=width, height=height, fps=FPS, divider_px=div_px,
                )
                post_process_clip_vfx(
                    ffmpeg_bin, out_mp4, frames, "static", phase,
                    scene_mood_light=mood_light, width=width, height=height, fps=FPS,
                    color_filter=color_filter, vignette_override=vignette_override,
                    retro_scanlines=retro_scanlines,
                )
            elif layout_type == "whiteboard_side" and len(extract_whiteboard_content(scene)[0]) >= 2:
                render_animated_whiteboard_side_clip(
                    ffmpeg_bin, layout_src, out_mp4, scene, project, frames,
                    width=width, height=height, fps=FPS,
                )
                post_process_clip_vfx(
                    ffmpeg_bin, out_mp4, frames, "static", phase,
                    scene_mood_light=mood_light, width=width, height=height, fps=FPS,
                    color_filter=color_filter, vignette_override=vignette_override,
                    retro_scanlines=retro_scanlines,
                )
            else:
                layout_tmp = out_mp4.with_suffix(".layout.png")
                try:
                    if layout_type == "split_screen":
                        div_px = int((active_skill.get("layout_rules") or {}).get("divider_px") or 8)
                        render_split_screen_image(layout_src, layout_tmp, scene, project, width=width, height=height, divider_px=div_px)
                    else:
                        render_whiteboard_side_image(layout_src, layout_tmp, scene, project, width=width, height=height)
                    render_image(
                        ffmpeg_bin, layout_tmp, out_mp4, frames, motion, phase,
                        width, height, FPS, scene_mood_light=mood_light,
                        color_filter=color_filter, vignette_override=vignette_override,
                        retro_scanlines=retro_scanlines, punch_frame=punch_frame,
                    )
                finally:
                    layout_tmp.unlink(missing_ok=True)
        elif scene and scene.get("desk_scan_effect"):
            raw_kxy = scene.get("key_xy_ratio")
            kxy = (float(raw_kxy[0]), float(raw_kxy[1])) if isinstance(raw_kxy, list) and len(raw_kxy) >= 2 else (0.905, 0.545)
            render_desk_scan_beam_clip(
                ffmpeg_bin, media_path, out_mp4, frames,
                key_xy_ratio=kxy, width=width, height=height, fps=FPS,
            )
            post_process_clip_vfx(
                ffmpeg_bin, out_mp4, frames, "static", phase,
                scene_mood_light=mood_light, width=width, height=height, fps=FPS,
                color_filter=color_filter, vignette_override=vignette_override,
                retro_scanlines=retro_scanlines,
            )
        elif scene and scene.get("_slide"):
            from camera_motion import encode

            slide = scene["_slide"]
            layer = media_path.with_name(slide["image"])
            # Ease into the final pose and hold it for the last third of the shot.
            progress = f"min(1,n/{max(1, round(frames * .65))})"
            x, y = [f"({start} + ({end - start})*{progress})*{size}"
                    for start, end, size in zip(slide["from"], slide["to"], (width, height))]
            vf = (f"[0:v]scale={width}:{height}[bg];[1:v]scale={width}:{height},format=rgba[fg];"
                  f"[bg][fg]overlay=x='{x}':y='{y}':format=auto,format=yuv420p")
            encode(ffmpeg_bin, ["-loop", "1", "-framerate", str(FPS), "-i", str(media_path),
                                "-i", str(layer), "-filter_complex", vf, "-frames:v", str(frames), "-an"], out_mp4)
        elif scene and scene.get("_shot_layered"):
            from stickman_animator import render_animated_stickman_clip
            render_animated_stickman_clip(ffmpeg_bin, media_path, scene, project, out_mp4, frames,
                                          motion=motion, phase=phase, speech_words=speech_words,
                                          voice_path=voice_path, voice_offset=voice_offset,
                                          width=width, height=height, fps=FPS)
        elif (not is_integrated) and bg_path.is_file() and fg_path.is_file() and not (scene or {}).get("_shot_flat"):
            if scene is not None and project is not None and (eff_style == "stickman_2d_on_3d" or not str(scene.get("scene_style") or "").strip()):
                from stickman_animator import render_animated_stickman_clip

                has_actors = bool(scene.get("stickman_overlay")) or (
                    "stickman_overlay" not in scene and bool(scene.get("character_ids"))
                )
                if has_actors:
                    _native_motions = {
                        "zoom_in", "slow_zoom_in", "punch_in", "zoom_out",
                        "arc_dolly_in", "pan_right", "pan_left", "shake", "static",
                    }
                    if motion in _native_motions:
                        # Z-order lock: NEVER apply post-composite tint/vignette filter over the vibrant orange mascot!
                        render_animated_stickman_clip(
                            ffmpeg_bin, bg_path, scene, project, out_mp4, frames,
                            motion=motion, phase=phase, word_timestamps=word_timestamps,
                            speech_words=speech_words, voice_path=voice_path, voice_offset=voice_offset,
                            width=width, height=height, fps=FPS, vf_filter="",
                        )
                    else:
                        render_animated_stickman_clip(
                            ffmpeg_bin, bg_path, scene, project, out_mp4, frames,
                            motion="static", phase=phase, word_timestamps=word_timestamps,
                            speech_words=speech_words, voice_path=voice_path, voice_offset=voice_offset,
                            width=width, height=height, fps=FPS,
                        )
                        post_process_clip_vfx(
                            ffmpeg_bin, out_mp4, frames, motion, phase,
                            scene_mood_light=mood_light, width=width, height=height, fps=FPS,
                            color_filter=color_filter, vignette_override=vignette_override,
                            retro_scanlines=retro_scanlines, punch_frame=punch_frame,
                        )
                else:
                    if (
                        str(scene.get("shot_type") or "").strip().lower() == "macro_object_only"
                        and eff_style == "stickman_2d_on_3d"
                        and scene.get("macro_spotlight") is not False
                    ):
                        from infographic_animator import render_macro_spotlight_clip

                        raw_fxy = scene.get("focal_xy_ratio")
                        fxy = (
                            (float(raw_fxy[0]), float(raw_fxy[1]))
                            if isinstance(raw_fxy, list) and len(raw_fxy) >= 2
                            else (0.50, 0.44)
                        )
                        render_macro_spotlight_clip(
                            ffmpeg_bin, bg_path, out_mp4, frames,
                            focal_xy_ratio=fxy, counter_badge=scene.get("counter_badge"),
                            width=width, height=height, fps=FPS,
                        )
                        post_process_clip_vfx(
                            ffmpeg_bin, out_mp4, frames, "static", phase,
                            scene_mood_light=mood_light, width=width, height=height, fps=FPS,
                            color_filter=color_filter, vignette_override=vignette_override,
                            retro_scanlines=retro_scanlines,
                        )
                    else:
                        src_img = bg_path
                        badge_tmp: Path | None = None
                        if normalize_counter_badge_spec(scene.get("counter_badge")):
                            from PIL import Image
                            from stickman_animator import draw_counter_badge_pill
                            badge_tmp = out_mp4.with_suffix(".badge.png")
                            im_b = Image.open(bg_path).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
                            im_b = draw_counter_badge_pill(im_b, scene.get("counter_badge"), progress=1.0, width=width, height=height)
                            im_b.convert("RGB").save(badge_tmp, "PNG")
                            src_img = badge_tmp
                        try:
                            render_image(
                                ffmpeg_bin, src_img, out_mp4, frames, motion, phase,
                                width, height, FPS, scene_mood_light=mood_light,
                                color_filter=color_filter, vignette_override=vignette_override,
                                retro_scanlines=retro_scanlines, punch_frame=punch_frame,
                            )
                        finally:
                            if badge_tmp is not None:
                                badge_tmp.unlink(missing_ok=True)
            else:
                render_layered_image(
                    ffmpeg_bin, bg_path, fg_path, out_mp4, frames, motion, phase,
                    width, height, FPS, scene_mood_light=mood_light,
                    color_filter=color_filter, vignette_override=vignette_override,
                    retro_scanlines=retro_scanlines, punch_frame=punch_frame,
                )
        else:
            if (
                scene
                and str(scene.get("shot_type") or "").strip().lower() == "macro_object_only"
                and eff_style == "stickman_2d_on_3d"
                and scene.get("macro_spotlight") is not False
            ):
                from infographic_animator import render_macro_spotlight_clip

                raw_fxy = scene.get("focal_xy_ratio")
                fxy = (
                    (float(raw_fxy[0]), float(raw_fxy[1]))
                    if isinstance(raw_fxy, list) and len(raw_fxy) >= 2
                    else (0.50, 0.44)
                )
                render_macro_spotlight_clip(
                    ffmpeg_bin, media_path, out_mp4, frames,
                    focal_xy_ratio=fxy, counter_badge=scene.get("counter_badge"),
                    pin_frame=punch_frame if scene.get("drop_pin") else None,
                    width=width, height=height, fps=FPS,
                )
                post_process_clip_vfx(
                    ffmpeg_bin, out_mp4, frames, "static", phase,
                    scene_mood_light=mood_light, width=width, height=height, fps=FPS,
                    color_filter=color_filter, vignette_override=vignette_override,
                    retro_scanlines=retro_scanlines,
                )
            else:
                src_img = media_path
                badge_tmp = None
                if scene and normalize_counter_badge_spec(scene.get("counter_badge")):
                    from PIL import Image
                    from stickman_animator import draw_counter_badge_pill
                    badge_tmp = out_mp4.with_suffix(".badge.png")
                    im_b = Image.open(media_path).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
                    im_b = draw_counter_badge_pill(im_b, scene.get("counter_badge"), progress=1.0, width=width, height=height)
                    im_b.convert("RGB").save(badge_tmp, "PNG")
                    src_img = badge_tmp
                try:
                    render_image(
                        ffmpeg_bin, src_img, out_mp4, frames, motion, phase,
                        width, height, FPS, scene_mood_light=mood_light,
                        color_filter=color_filter, vignette_override=vignette_override,
                        retro_scanlines=retro_scanlines, punch_frame=punch_frame,
                    )
                finally:
                    if badge_tmp is not None:
                        badge_tmp.unlink(missing_ok=True)
        # Subtle 12fps stop-motion cadence for paper diorama / skill_paper_thriller scenes
        sc_style_blob = f"{eff_style} {(scene or {}).get('style_hint', '')} {(scene or {}).get('image_prompt', '')}".lower()
        wants_stop_motion = bool(active_skill.get("use_paper_stop_motion")) or (
            "paper_stop_motion" in sc_style_blob or "cardstock" in sc_style_blob or "paper diorama" in sc_style_blob
        )
        if wants_stop_motion:
            sm_tmp = out_mp4.with_suffix(".sm.mp4")
            run_cmd(
                [
                    ffmpeg_bin, "-y", "-i", str(out_mp4),
                    "-vf", f"tpad=stop_mode=clone:stop_duration=0.25,fps=12,fps={FPS},format=yuv420p",
                    "-frames:v", str(frames),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-an", str(sm_tmp),
                ],
                desc="paper_stop_motion 12fps",
            )
            from phase2_common import safe_replace_file

            safe_replace_file(sm_tmp, out_mp4)
        # Optional 0.10s white flash cut entering a reveal/twist scene
        if scene and scene.get("flash_in") is True:
            fl_tmp = out_mp4.with_suffix(".flash.mp4")
            run_cmd(
                [
                    ffmpeg_bin, "-y", "-i", str(out_mp4),
                    "-vf", "fade=t=in:st=0:d=0.10:color=white,format=yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-an", str(fl_tmp),
                ],
                desc="white flash_in 0.1s",
            )
            from phase2_common import safe_replace_file

            safe_replace_file(fl_tmp, out_mp4)


def hex_to_ass_bgr(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return "&H0020D0FF&"
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H00{b.upper()}{g.upper()}{r.upper()}&"


def format_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def clean_token(text: str) -> str:
    return re.sub(r"[^\w\u00C0-\u024F\u1E00-\u1EFF]", "", text).lower()


def _speech_anchor(words, phrase):
    """Find the first complete phrase in scene-relative speech, ignoring punctuation."""
    from edit_styles import speech_anchors

    return next(iter(speech_anchors(words, [phrase])), None)


def _sub_image_frames(timing, count, total_frames, shots=None):
    """Cut on spoken phrases, then word starts. Keep any transition tail on the last image."""
    duration = timing["end_frame"] - timing["start_frame"]
    if count > duration:
        raise ValueError(f"Too many sub-images for {timing['id']}")
    words = timing["speech_words"]
    from edit_styles import phrase_boundaries

    breaks = set(phrase_boundaries(words, FPS))
    boundaries = [(round(w["startSec"] * FPS), round(w["startSec"] * FPS) in breaks) for w in words[1:]]
    cuts = [0]
    if shots:
        timing["missing_shot_phrases"] = []
        tokens = [re.findall(r"\w+", word["text"].casefold()) for word in words]
    for i in range(1, count):
        target = round(i * duration / count)
        # shortcut: keep each shot near its equal share until per-image anchors are available.
        radius = duration / (count * 3)
        nearby = [(frame, phrase) for frame, phrase in boundaries if abs(frame - target) <= radius]
        frame, _ = min(nearby, key=lambda item: (not item[1], abs(item[0] - target)), default=(target, False))
        if shots:
            phrase = re.findall(r"\w+", shots[i].get("cut_before", {}).get("phrase", "").casefold())
            if phrase:
                matches = [round(w["startSec"] * FPS) for j, w in enumerate(words)
                           if tokens[j:j+len(phrase)] == [[token] for token in phrase]
                           and cuts[-1] < round(w["startSec"] * FPS) <= duration - count + i]
                if matches:
                    frame = min(matches, key=lambda f: abs(f - target))
                else:
                    timing["missing_shot_phrases"].append(shots[i]["id"])
        cuts.append(max(cuts[-1] + 1, min(duration - count + i, frame)))
    if shots and all(s["id"].startswith("view_") and not s.get("locked") for s in shots):
        minimum = min(round(.8 * FPS), duration // count)
        for i in range(1, count):
            cuts[i] = max(cuts[i-1] + minimum, min(cuts[i], duration - (count-i)*minimum))
    cuts.append(total_frames)
    return [end - start for start, end in zip(cuts, cuts[1:])]


def format_srt_time(sec: float) -> str:
    sec = max(0.0, sec)
    ms_total = int(round(sec * 1000))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _annotate_highlight_words(
    words: list[dict[str, Any]],
    hl_raw: Any,
    phase: str | None,
) -> list[dict[str, Any]]:
    """Annotate each word with matched single-word or multi-word highlight color and phrase group."""
    default_hl = "&H002020FF&" if phase == "hook_horror" else "&H0020D0FF&"
    phrases: list[tuple[list[str], str]] = []
    singles: dict[str, str] = {}

    if isinstance(hl_raw, dict):
        items = [(str(k), hex_to_ass_bgr(str(v))) for k, v in hl_raw.items()]
    elif isinstance(hl_raw, list):
        items = [(str(x), default_hl) for x in hl_raw]
    else:
        items = []

    for raw_key, color in items:
        toks = [clean_token(t) or (t.strip() if t.strip() in {"$", "%", "₫", "€", "£"} else "") for t in raw_key.split()]
        toks = [t for t in toks if t]
        if len(toks) > 1:
            phrases.append((toks, color))
        elif len(toks) == 1:
            singles[toks[0]] = color

    # Longest phrases match first so e.g. "bước đầu tiên" matches before shorter words
    phrases.sort(key=lambda pair: len(pair[0]), reverse=True)
    word_toks = [clean_token(w["text"]) or (w["text"].strip() if w["text"].strip() in {"$", "%", "₫", "€", "£"} else "") for w in words]
    annotated: list[dict[str, Any]] = [
        {**w, "hl_color": None, "phrase_group": None} for w in words
    ]

    group_id = 0
    i = 0
    n = len(words)
    while i < n:
        matched = False
        for toks, color in phrases:
            plen = len(toks)
            if i + plen <= n and word_toks[i : i + plen] == toks:
                group_id += 1
                for j in range(i, i + plen):
                    annotated[j]["hl_color"] = color
                    annotated[j]["phrase_group"] = group_id
                i += plen
                matched = True
                break
        if matched:
            continue
        tok = word_toks[i]
        if tok in singles:
            annotated[i]["hl_color"] = singles[tok]
        i += 1
    return annotated


_LOCKED_VI_COMPOUNDS: frozenset[tuple[str, str]] = frozenset({
    ("hóa", "đơn"), ("chuyển", "đổi"), ("trả", "thẳng"), ("trả", "góp"),
    ("ưu", "đãi"), ("gật", "đầu"), ("quẹt", "thẻ"), ("phí", "ẩn"),
    ("tiền", "oan"), ("túi", "tiền"), ("mồi", "nhử"), ("câu", "hỏi"),
    ("lớn", "nhất"), ("phần", "trăm"), ("điện", "thoại"), ("cửa", "hàng"),
    ("so", "sánh"), ("trực", "tiếp"), ("tổng", "tiền"), ("kiểm", "tra"),
    ("chốt", "ngay"), ("mẹo", "né"), ("né", "bẫy"), ("giảm", "giá"),
    ("không", "lãi"), ("bởi", "vì"), ("vẫn", "là"), ("trong", "khi"),
})
_VI_UNITS_AFTER_NUM: frozenset[str] = frozenset({
    "triệu", "tr", "k", "nghìn", "ngàn", "đồng", "đ", "tỷ",
    "giây", "phút", "giờ", "ngày", "tháng", "năm", "lần", "máy", "món",
})


def _is_locked_vi_pair(prev_txt: str, next_txt: str) -> bool:
    """Return True if two adjacent Vietnamese tokens form a locked compound word or [number + unit]."""
    def _clean(s: str) -> str:
        return re.sub(r"[^\w\u00C0-\u024F\u1E00-\u1EFF%]+", "", str(s or "").strip().casefold())
    a, b = _clean(prev_txt), _clean(next_txt)
    if not a or not b:
        return False
    if (a, b) in _LOCKED_VI_COMPOUNDS:
        return True
    if re.fullmatch(r"\d+(?:[.,]\d+)?", a) and b in _VI_UNITS_AFTER_NUM:
        return True
    return False


def _build_subtitle_chunks(
    scenes_meta: list[dict[str, Any]],
    chunk_size: int = 3,
    min_chunk_ms: int = 450,
) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    punct_set = {".", ",", "!", "?", ";", ":", "—", "..."}

    for sc in scenes_meta:
        if "subtitle_text" in sc and (sc["subtitle_text"] is None or not str(sc["subtitle_text"]).strip()):
            continue
        if sc.get("suppress_subtitle") is True:
            continue
        suppressed_windows = sc.get("suppress_subtitle_windows") or []
        raw_words = sc["words"]
        if suppressed_windows:
            raw_words = [
                w for w in raw_words
                if not any(float(ws) <= float(w.get("startSec", 0.0)) < float(we) for ws, we in suppressed_windows)
            ]
        if not raw_words:
            continue
        annotated = _annotate_highlight_words(raw_words, sc.get("highlight_words", []), sc.get("phase"))
        scene_start = float(sc.get("startSec", 0.0) or 0.0)
        scene_end = float(sc.get("endSec", float("inf")))
        audio_dur = sc.get("audio_duration_sec")
        is_loop_or_last = bool(sc.get("is_last_scene")) or bool(sc.get("loop_ending")) or str(sc.get("phase") or "").strip().lower() == "loop_ending"
        if is_loop_or_last:
            hard_scene_end = scene_end
        elif scene_end < float("inf"):
            hard_scene_end = max(scene_start + 0.04, scene_end - 0.03)
            if audio_dur is not None:
                hard_scene_end = round(min(scene_end - 0.02, max(scene_start + 0.04, scene_start + float(audio_dur))), 3)
        else:
            hard_scene_end = scene_end

        # Smart chunking: when explicit `|` phrase breaks exist, preserve each COMPLETE phrase
        # (never drop trailing words like "ĐÀM" in "THỦ PHẠM: TÒA NHÀ BỘ ĐÀM"),
        # while still splitting overly long unpiped phrases (> 38 chars and >= 5 words) so lines stay compact.
        has_explicit_breaks = any(
            w.get("chunk_break") or "|" in str(w.get("text") or "") for w in annotated
        )
        eff_chunk_size = 99 if has_explicit_breaks else chunk_size
        grouped_words: list[list[dict[str, Any]]] = []
        cur: list[dict[str, Any]] = []
        max_chunk = max(eff_chunk_size, 4)

        for idx, w in enumerate(annotated):
            raw_txt = str(w["text"] or "").strip()
            if not raw_txt:
                continue
            # Treat standalone pipe '|' (e.g., from legacy cached timelines) as a clean phrase break — never render it.
            if raw_txt == "|":
                if cur:
                    grouped_words.append(cur)
                    cur = []
                continue
            has_inline_pipe_break = raw_txt.endswith("|")
            txt = raw_txt.replace("|", "").strip()
            if not txt:
                if cur:
                    grouped_words.append(cur)
                    cur = []
                continue
            if txt != raw_txt:
                w = {**w, "text": txt}
            if txt in punct_set and cur:
                cur.append(w)
                if len([x for x in cur if x["text"].strip() not in punct_set]) >= 2:
                    grouped_words.append(cur)
                    cur = []
                continue

            word_count = len([x for x in cur if x["text"].strip() not in punct_set])
            # Never split a locked Vietnamese compound word or [number + unit] pair across chunks
            pair_locked = bool(cur) and _is_locked_vi_pair(cur[-1]["text"], txt)
            # Before closing a chunk at target size, avoid splitting inside a multi-word highlight phrase or locked pair
            if word_count >= eff_chunk_size and not (pair_locked and word_count < max_chunk + 1):
                prev_group = cur[-1].get("phrase_group") if cur else None
                cur_group = w.get("phrase_group")
                in_same_phrase = prev_group is not None and prev_group == cur_group
                if not in_same_phrase or word_count >= max_chunk:
                    # If previous words started a phrase that is still continuing and fits in next chunk, push phrase start to next chunk
                    if in_same_phrase and word_count >= max_chunk:
                        move_idx = len(cur)
                        while move_idx > 0 and cur[move_idx - 1].get("phrase_group") == cur_group:
                            move_idx -= 1
                        if 0 < move_idx < len(cur):
                            grouped_words.append(cur[:move_idx])
                            cur = cur[move_idx:]
                        else:
                            grouped_words.append(cur)
                            cur = []
                    else:
                        grouped_words.append(cur)
                        cur = []
            # If adding this word starts a new phrase that would be split at chunk_size, start fresh now
            elif word_count >= 1 and w.get("phrase_group") is not None:
                g = w["phrase_group"]
                prev_g = cur[-1].get("phrase_group") if cur else None
                if prev_g != g:
                    plen = 1
                    k = idx + 1
                    while k < len(annotated) and annotated[k].get("phrase_group") == g:
                        plen += 1
                        k += 1
                    if plen >= 2 and word_count + plen > max_chunk:
                        grouped_words.append(cur)
                        cur = []

            cur.append(w)
            # Honor explicit `|` phrase boundary so phrases like "QUEN TÊN ĐỐI TÁC | DUYỆT CÁI RỤP!" stay intact.
            if (w.get("chunk_break") or has_inline_pipe_break) and cur:
                grouped_words.append(cur)
                cur = []

        if cur:
            grouped_words.append(cur)

        # Split any single chunk that exceeds 38 chars and has >= 5 words so captions never wrap > 2 lines,
        # nudging split points off VI_COMPOUND_PHRASES and avoiding 1-word trailing orphans.
        split_groups: list[list[dict[str, Any]]] = []
        for g_words in grouped_words:
            content_words = [x for x in g_words if x["text"].strip() not in punct_set]
            joined_len = len(" ".join(x["text"].strip() for x in g_words))
            if joined_len > 38 and len(content_words) >= 5:
                plain_g = [str(x["text"] or "").strip() for x in g_words]
                step = 4 if len(content_words) >= 7 else max(2, (len(g_words) + 1) // 2)
                pos = 0
                while pos < len(g_words):
                    rem = len(g_words) - pos
                    if rem <= step + 1 and rem <= 5:
                        split_groups.append(g_words[pos:])
                        break
                    cut = pos + step
                    # Avoid splitting inside a Vietnamese compound phrase
                    if cut < len(g_words) and _splits_compound_phrase(plain_g, cut):
                        if cut - 1 >= pos + 2 and not _splits_compound_phrase(plain_g, cut - 1):
                            cut -= 1
                        elif cut + 1 <= len(g_words) - 2 and not _splits_compound_phrase(plain_g, cut + 1):
                            cut += 1
                    # Never leave a 1-word orphan tail
                    if len(g_words) - cut == 1:
                        cut = max(pos + 2, cut - 1)
                    split_groups.append(g_words[pos:cut])
                    pos = cut
            else:
                split_groups.append(g_words)
        grouped_words = split_groups

        # Merge tiny trailing orphan chunk (1 word or < 0.12s) into previous chunk if combined <= 5 words
        scene_chunks: list[dict[str, Any]] = []
        for g_idx, g_words in enumerate(grouped_words):
            start_sec = max(scene_start, g_words[0]["startSec"])
            end_sec = min(g_words[-1]["endSec"] + 0.05, hard_scene_end)
            if g_idx + 1 < len(grouped_words):
                end_sec = min(end_sec, grouped_words[g_idx + 1][0]["startSec"])
            if end_sec <= start_sec:
                if scene_chunks:
                    scene_chunks[-1]["words"].extend(g_words)
                    scene_chunks[-1]["end_sec"] = max(scene_chunks[-1]["end_sec"], min(g_words[-1]["endSec"], hard_scene_end))
                continue
            scene_chunks.append({
                "start_sec": start_sec,
                "end_sec": end_sec,
                "words": g_words,
                "y_ratio": sc.get("subtitle_y_ratio"),
                "subtitle_y_ratio": sc.get("subtitle_y_ratio"),
                "is_infographic": bool(sc.get("is_infographic")),
                "scene_start_sec": scene_start,
                "scene_end_sec": scene_end if scene_end < float("inf") else None,
                "is_last_scene": bool(sc.get("is_last_scene")),
                "subtitle_force_caps": sc.get("subtitle_force_caps"),
                "layout_type": sc.get("layout_type"),
                "shot_type": sc.get("shot_type"),
                "camera_angle": sc.get("camera_angle"),
                "phase": sc.get("phase"),
                "beat": sc.get("beat"),
                "pose": sc.get("pose"),
                "has_counter_badge": bool(sc.get("has_counter_badge")),
                "has_characters": sc.get("has_characters"),
                "char_y_ratio": sc.get("char_y_ratio"),
                "subtitle_pop_ms": sc.get("subtitle_pop_ms"),
                "subtitle_highlight_bgr": sc.get("subtitle_highlight_bgr"),
                "subtitle_highlight_scale": sc.get("subtitle_highlight_scale"),
            })

        # Post-pass: NEVER leave a 1-word orphan chunk anywhere (even when chunk_break flags exist).
        if len(scene_chunks) >= 2:
            i_c = 1
            while i_c < len(scene_chunks):
                cur_c = scene_chunks[i_c]
                prev_c = scene_chunks[i_c - 1]
                cur_words = [x for x in cur_c["words"] if x["text"].strip() not in punct_set]
                prev_words = [x for x in prev_c["words"] if x["text"].strip() not in punct_set]
                if len(cur_words) == 1:
                    combined_txt = " ".join(x["text"].strip() for x in (prev_c["words"] + cur_c["words"]))
                    if len(prev_words) >= 3 and len(combined_txt) > 28:
                        # Pull last word from previous chunk (or 2 if locked pair) to form >= 2-word chunk
                        pull = 2 if (len(prev_words) >= 4 and _is_locked_vi_pair(prev_c["words"][-2]["text"], prev_c["words"][-1]["text"])) else 1
                        moved = prev_c["words"][-pull:]
                        prev_c["words"] = prev_c["words"][:-pull]
                        cur_c["words"] = moved + cur_c["words"]
                        cur_c["start_sec"] = max(scene_start, moved[0]["startSec"])
                        prev_c["end_sec"] = min(prev_c["end_sec"], cur_c["start_sec"])
                        i_c += 1
                    else:
                        prev_c["words"].extend(cur_c["words"])
                        prev_c["end_sec"] = max(prev_c["end_sec"], cur_c["end_sec"])
                        scene_chunks.pop(i_c)
                else:
                    i_c += 1
        # Anchor first chunk of every scene to scene_start (prevents blank subtitle gap at scene entry)
        if scene_chunks and scene_chunks[0]["start_sec"] > scene_start:
            scene_chunks[0]["start_sec"] = scene_start

        # Enforce minimum display duration (min_chunk_ms >= 450ms) on normal-length scenes
        # without dropping words, overlapping chunks, or breaking short synthetic fixtures.
        min_chunk_sec = max(0.0, float(min_chunk_ms) / 1000.0)
        if min_chunk_sec > 0.0 and len(scene_chunks) >= 2:
            total_span = scene_chunks[-1]["end_sec"] - scene_chunks[0]["start_sec"]
            if total_span >= 2.0 * min_chunk_sec:
                # Pass A: merge short unpiped chunks with shorter neighbor when still compact (<=6 words, <=38 chars)
                while not has_explicit_breaks and len(scene_chunks) >= 2:
                    short_idx = min(
                        (i for i, c in enumerate(scene_chunks) if (c["end_sec"] - c["start_sec"]) < min_chunk_sec),
                        key=lambda i: scene_chunks[i]["end_sec"] - scene_chunks[i]["start_sec"],
                        default=-1,
                    )
                    if short_idx < 0:
                        break
                    cands: list[tuple[float, int, int]] = []
                    for nb in (short_idx - 1, short_idx + 1):
                        if 0 <= nb < len(scene_chunks):
                            lo, hi = (nb, short_idx) if nb < short_idx else (short_idx, nb)
                            merged_w = scene_chunks[lo]["words"] + scene_chunks[hi]["words"]
                            w_cnt = len([x for x in merged_w if x["text"].strip() not in punct_set])
                            txt_len = len(" ".join(x["text"].strip() for x in merged_w))
                            if w_cnt <= 6 and txt_len <= 38:
                                cands.append((scene_chunks[nb]["end_sec"] - scene_chunks[nb]["start_sec"], lo, hi))
                    if not cands:
                        break
                    _, lo, hi = min(cands, key=lambda t: t[0])
                    scene_chunks[lo]["words"].extend(scene_chunks[hi]["words"])
                    scene_chunks[lo]["end_sec"] = max(scene_chunks[lo]["end_sec"], scene_chunks[hi]["end_sec"])
                    scene_chunks.pop(hi)

                # Pass B: borrow spare duration from adjacent chunks / trailing gap so every chunk >= min_chunk_sec
                for i in range(len(scene_chunks)):
                    cur = scene_chunks[i]
                    cur_dur = cur["end_sec"] - cur["start_sec"]
                    if cur_dur >= min_chunk_sec:
                        continue
                    need = min_chunk_sec - cur_dur
                    # Fill trailing gap first (without overlapping next chunk or exceeding hard_scene_end)
                    next_limit = scene_chunks[i + 1]["start_sec"] if i + 1 < len(scene_chunks) else hard_scene_end
                    if next_limit > cur["end_sec"]:
                        gain = min(need, next_limit - cur["end_sec"])
                        cur["end_sec"] += gain
                        need -= gain
                    # Borrow from next chunk's spare duration
                    if need > 1e-6 and i + 1 < len(scene_chunks):
                        nxt = scene_chunks[i + 1]
                        nxt_spare = max(0.0, (nxt["end_sec"] - nxt["start_sec"]) - min_chunk_sec)
                        take = min(need, nxt_spare)
                        if take > 0.0:
                            nxt["start_sec"] += take
                            cur["end_sec"] = nxt["start_sec"]
                            need -= take
                    # Borrow from previous chunk's spare duration
                    if need > 1e-6 and i > 0:
                        prv = scene_chunks[i - 1]
                        prv_spare = max(0.0, (prv["end_sec"] - prv["start_sec"]) - min_chunk_sec)
                        take = min(need, prv_spare)
                        if take > 0.0:
                            prv["end_sec"] -= take
                            cur["start_sec"] = prv["end_sec"]
                            need -= take

                # Pass C: last-resort merge if any chunk is still < min_chunk_sec and combined <= 42 chars
                while len(scene_chunks) >= 2:
                    short_idx = min(
                        (i for i, c in enumerate(scene_chunks) if (c["end_sec"] - c["start_sec"]) < min_chunk_sec - 1e-4),
                        key=lambda i: scene_chunks[i]["end_sec"] - scene_chunks[i]["start_sec"],
                        default=-1,
                    )
                    if short_idx < 0:
                        break
                    cands = []
                    for nb in (short_idx - 1, short_idx + 1):
                        if 0 <= nb < len(scene_chunks):
                            lo, hi = (nb, short_idx) if nb < short_idx else (short_idx, nb)
                            merged_w = scene_chunks[lo]["words"] + scene_chunks[hi]["words"]
                            txt_len = len(" ".join(x["text"].strip() for x in merged_w))
                            if txt_len <= 42:
                                cands.append((scene_chunks[nb]["end_sec"] - scene_chunks[nb]["start_sec"], lo, hi))
                    if not cands:
                        break
                    _, lo, hi = min(cands, key=lambda t: t[0])
                    scene_chunks[lo]["words"].extend(scene_chunks[hi]["words"])
                    scene_chunks[lo]["end_sec"] = max(scene_chunks[lo]["end_sec"], scene_chunks[hi]["end_sec"])
                    scene_chunks.pop(hi)

        chunks.extend(scene_chunks)
    return chunks


SUBTITLE_SAFE_MARGIN_X_RATIO = 0.09
SUBTITLE_MAX_TEXT_WIDTH = int(1080 * (1.0 - 2 * SUBTITLE_SAFE_MARGIN_X_RATIO))  # 885px (<= 82% of 1080px)
SUBTITLE_BASE_FONT_SIZE = 82  # +13.9% over 72, strictly clamped inside 885px
SUBTITLE_MAX_LINE_CHARS = 20
VI_COMPOUND_PHRASES: tuple[str, ...] = (
    "MIỄN PHÍ", "TIỀN SHIP", "PHÍ SHIP", "ĐỒ VÔ DỤNG", "GIÁ 0 ĐỒNG",
    "KÈO HỜI", "BẢO TOÀN", "MẤT TRẮNG", "ĐAU VÍ", "LỖ 85K", "LÃI 85K",
    "LỖ 85.000Đ", "TÍNH SAI", "SAO MÌNH", "THỰC RA", "NHÌN LẠI",
    "SỮA TRỨNG", "MÊ CUNG", "BÁNH KẸO", "XE ĐẨY", "GIỎ XÁCH", "MÉP TƯỜNG",
    "TRỐNG HOÁC", "KHÔNG HỀ", "TẦM MẮT", "ĐỊNH MUA", "ÁP DỤNG",
    "ĐỒNG HỒ", "NĂM PHÚT", "MỘT DÒNG", "ĐẶT LỊCH", "LỊCH HỌP", "CẢ TIẾNG",
    "MƯỜI HAI", "SÁU MƯƠI", "VẬN CHUYỂN", "GIỎ HÀNG", "HÓA ĐƠN", "ĐƠN HÀNG",
    "MUA THÊM", "TIẾT KIỆM", "VÔ DỤNG", "CỬA HÀNG", "NHÂN VIÊN", "KHÁCH HÀNG",
    "GIÁ TRỊ", "TÂM LÝ", "CHỐT ĐƠN", "MỎ NEO", "GIẢM SỐC", "LỊCH SỬ",
    "NGÃ NGỬA", "NỬA GIÁ", "PHẦN TRĂM", "VÍ TIỀN", "AN TOÀN", "GIÁ GỐC",
    "BIỂU ĐỒ", "THỰC CHẤT", "HIỆU ỨNG", "CỰC DỄ", "LÝ TRÍ", "CUỐI CÙNG",
    "GIẢM GIÁ", "CẢM GIÁC", "THÔNG MINH", "CHIM MỒI", "LY LỚN", "LY NHỎ",
    "LY VỪA", "SO SÁNH", "CẢNH BÁO", "TIỀN BẠC", "ĐỒ ĂN", "NƯỚC UỐNG",
    "ĐÔNG NGƯỜI", "ĐÓNG CỬA", "CỐ TÌNH", "ĐỘNG CƠ", "BÊN TRONG",
    "HOÀN TOÀN", "GÕ PHÍM", "PHÍM ẢO", "GIẬT MÌNH",
)
_VI_NUMERIC_UNITS = frozenset({
    "NGHÌN", "NGÀN", "TRĂM", "TRIỆU", "TỶ", "ĐỒNG", "Đ", "K",
    "PHÚT", "GIỜ", "GIÂY", "NGÀY", "THÁNG", "NĂM", "%", "SHOP", "CẢNH", "NGƯỜI",
})


def _splits_compound_phrase(plain_words: list[str], split_idx: int) -> bool:
    if split_idx <= 0 or split_idx >= len(plain_words):
        return False
    prev_tok = plain_words[split_idx - 1].upper().strip(".,!?;:")
    next_tok = plain_words[split_idx].upper().strip(".,!?;:")
    # Atomic number + unit guard (e.g. "300 NGHÌN", "50 %", "2 SHOP")
    if re.fullmatch(r"[\d.,]+", prev_tok) and next_tok in _VI_NUMERIC_UNITS:
        return True
    pair = f"{prev_tok} {next_tok}"
    if pair in VI_COMPOUND_PHRASES:
        return True
    tri_left = f"{plain_words[split_idx - 2]} {pair}".upper().strip(".,!?;:") if split_idx >= 2 else ""
    tri_right = f"{pair} {plain_words[split_idx + 1]}".upper().strip(".,!?;:") if split_idx + 1 < len(plain_words) else ""
    return tri_left in VI_COMPOUND_PHRASES or tri_right in VI_COMPOUND_PHRASES


def resolve_subtitle_y_ratio(scene_meta: dict[str, Any] | None) -> float | None:
    """Return single fixed subtitle Y axis (SUBTITLE_Y_RATIO = 0.735) unless explicit legacy override is set."""
    from stickman_layout import SUBTITLE_Y_RATIO

    if not isinstance(scene_meta, dict):
        return SUBTITLE_Y_RATIO
    for key in ("subtitle_y_ratio", "y_ratio"):
        explicit = scene_meta.get(key)
        if explicit is not None and explicit != "":
            try:
                return max(0.12, min(0.88, float(explicit)))
            except (TypeError, ValueError):
                pass
    return SUBTITLE_Y_RATIO


def _measure_ass_text_px(text: str, font_size: int, font_path: Path | None = None) -> int:
    fp = font_path or (ASSETS_FONTS_DIR / "BeVietnamPro-ExtraBold.ttf")
    try:
        if fp.is_file():
            from PIL import Image, ImageDraw, ImageFont
            fnt = ImageFont.truetype(str(fp), max(12, int(font_size)))
            bbox = ImageDraw.Draw(Image.new("RGB", (8, 8))).textbbox((0, 0), text, font=fnt)
            return int(bbox[2] - bbox[0])
    except Exception:
        pass
    return int(round(len(text) * font_size * 0.62))


def fit_subtitle_lines(
    plain_words: list[str],
    styled_parts: list[str],
    target_font_size: int = SUBTITLE_BASE_FONT_SIZE,
    hl_flags: list[bool] | None = None,
    hl_scale: float = 1.22,
    max_width_px: int = SUBTITLE_MAX_TEXT_WIDTH,
    max_line_chars: int = SUBTITLE_MAX_LINE_CHARS,
) -> tuple[str, int]:
    """Measure real pixel width, wrap to balanced 2 short lines (<=20 chars preferred), and shrink font if still wide."""
    if not styled_parts:
        return "", target_font_size
    flags = hl_flags or [False] * len(plain_words)

    def _line_px(idx_range: range, fsz: int) -> int:
        # Conservative estimate counting highlighted words at hl_scale + outline padding
        total = 0
        for i in idx_range:
            w_txt = plain_words[i]
            eff_fsz = int(round(fsz * hl_scale)) if (i < len(flags) and flags[i]) else fsz
            total += _measure_ass_text_px(w_txt.upper() if (i < len(flags) and flags[i]) else w_txt, eff_fsz)
            if i != idx_range.stop - 1:
                total += max(8, int(round(fsz * 0.28)))
        return total + 16  # 6px outline on both sides

    full_chars = len(" ".join(plain_words))
    full_w = _line_px(range(len(plain_words)), target_font_size)
    if (full_w <= max_width_px and full_chars <= max_line_chars) or len(styled_parts) < 2:
        eff_fsz = target_font_size
        if full_w > max_width_px and full_w > 0:
            eff_fsz = max(42, int(target_font_size * (max_width_px / float(full_w))))
        return " ".join(styled_parts), eff_fsz

    # Find balanced 2-line split keeping each line within max_width_px, no orphan single word, no dangling conjunction
    conj_tokens = {"KẺO", "NHƯNG", "VÌ", "NAY", "HOẶC", "MÀ", "NÊN", "HAY"}
    best_split = max(1, len(styled_parts) // 2)
    best_key = (1, 1, 1, 1, 1, 1, 10**9)
    best_w = 10**9
    for k in range(1, len(styled_parts)):
        wl = _line_px(range(0, k), target_font_size)
        wr = _line_px(range(k, len(styled_parts)), target_font_size)
        cand_w = max(wl, wr)
        cl = len(" ".join(plain_words[:k]))
        cr = len(" ".join(plain_words[k:]))
        cand_c = max(cl, cr)
        imbalance = abs(cl - cr)
        breaks_compound = 1 if _splits_compound_phrase(plain_words, k) else 0
        # Penalize stranding a single word/value alone on line 1 ("ĐI / NHANH CHÓNG?") OR line 2 ("... / 50%")
        orphan_trailing = 1 if (len(plain_words) >= 3 and len(plain_words) - k == 1) else 0
        orphan_any = 1 if (len(plain_words) >= 3 and (k == 1 or len(plain_words) - k == 1)) else 0
        prev_raw = plain_words[k - 1].upper()
        prev_clean = prev_raw.strip(".,!?;:")
        next_clean = plain_words[k].upper().strip(".,!?;:")
        # Penalize leaving conjunction at END of line 1 ("..., NAY / KÊ...", "...KẺO / LẠI...")
        dangling_conj = 1 if prev_clean in conj_tokens else 0
        # Reward natural breaks right after comma/colon OR right before a conjunction
        natural_break = 0 if (prev_raw.endswith((",", ":", ";")) or next_clean in conj_tokens) else 1
        cand_key = (1 if cand_w > max_width_px else 0, orphan_trailing, breaks_compound, orphan_any, dangling_conj, natural_break, imbalance * 10 + cand_c)
        if cand_key < best_key:
            best_key = cand_key
            best_w = cand_w
            best_split = k
    eff_fsz = target_font_size
    if best_w > max_width_px and best_w > 0:
        eff_fsz = max(42, int(target_font_size * (max_width_px / float(best_w))))
    return " ".join(styled_parts[:best_split]) + r"\N" + " ".join(styled_parts[best_split:]), eff_fsz


def generate_ass_subtitles(
    scenes_meta: list[dict[str, Any]],
    ass_path: Path,
    width: int = WIDTH,
    height: int = HEIGHT,
) -> list[tuple[float, float]]:
    from director_skill_router import check_hook_subtitle_gaps, normalize_arrow_text
    from quality_check import normalize_vietnamese_numbers_for_subtitle
    is_landscape = width > height
    # ASS scales the design canvas to the encoded size, including the outline and minimum font.
    if not is_landscape and width < WIDTH:
        height = round(height * WIDTH / width)
        width = WIDTH
    font_name = _subtitle_font_name()
    base_fs = 50 if is_landscape else SUBTITLE_BASE_FONT_SIZE
    margin_x = int(round(width * (0.08 if is_landscape else SUBTITLE_SAFE_MARGIN_X_RATIO)))
    max_text_w = width - 2 * margin_x
    max_chars = 46 if is_landscape else SUBTITLE_MAX_LINE_CHARS
    margin_v = 56 if is_landscape else 360
    header = f"""[Script Info]
Title: TuanMeoStudio Subtitles
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{base_fs},&H00FFFFFF,&H000000FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,1,{3 if is_landscape else 6},{1.5 if is_landscape else 3},2,{margin_x},{margin_x},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    chunks = _build_subtitle_chunks(scenes_meta, chunk_size=10 if is_landscape else 3)
    original_ranges = [(chunk["start_sec"], chunk["end_sec"]) for chunk in chunks]
    # Subtitle Timing Clamp: keep chunks strictly within [scene_start, scene_end - 0.03s]
    # for non-loop scenes; keep loop_ending / is_last_scene displaying cleanly to the end.
    if not is_landscape and chunks:
        max_scene_end = max((float(s.get("endSec") or 0.0) for s in scenes_meta), default=0.0)
        for ci, ch in enumerate(chunks):
            sc_start = ch.get("scene_start_sec")
            sc_end = ch.get("scene_end_sec")
            if sc_start is not None and float(ch["start_sec"]) < float(sc_start):
                ch["start_sec"] = round(float(sc_start), 3)
            is_tail_hold = bool(ch.get("is_last_scene")) or str(ch.get("phase") or "").strip().lower() == "loop_ending"
            clamp_end = float(sc_end) if (sc_end is not None and is_tail_hold) else (float(sc_end) - 0.03 if sc_end is not None else None)
            if ci + 1 < len(chunks):
                nxt_start = float(chunks[ci + 1]["start_sec"])
                same_scene = sc_end is not None and float(chunks[ci + 1].get("scene_end_sec") or -1) == float(sc_end)
                if same_scene and float(ch["end_sec"]) < nxt_start - 0.03:
                    ch["end_sec"] = min(nxt_start, clamp_end) if clamp_end is not None else nxt_start
                elif not same_scene and clamp_end is not None:
                    # Keep last chunk of scene visible cleanly until just before hard cut (0 bleed, 0 dead flash)
                    ch["end_sec"] = round(min(nxt_start - 0.01, clamp_end), 3)
                elif clamp_end is not None and float(ch["end_sec"]) > clamp_end:
                    ch["end_sec"] = round(clamp_end, 3)
            elif sc_end is not None:
                target_end = max(float(ch["end_sec"]), clamp_end, max_scene_end) if is_tail_hold else min(float(ch["end_sec"]), clamp_end)
                ch["end_sec"] = round(target_end, 3)
            if float(ch["end_sec"]) < float(ch["start_sec"]):
                ch["end_sec"] = float(ch["start_sec"])
    hook_gaps = [] if is_landscape else check_hook_subtitle_gaps(chunks, hook_end_sec=3.5, max_gap_sec=0.30)
    if hook_gaps:
        print(f"[WARN] [HOOK_SUB_GUARD] Detected Hook subtitle gap > 0.3s: {hook_gaps}", flush=True)
    events: list[str] = []
    overflow = []
    for item, original_range in zip(chunks, original_ranges):
        start_t = format_ass_time(item["start_sec"])
        end_t = format_ass_time(item["end_sec"])
        if end_t == start_t:
            continue
        styled_parts: list[str] = []
        plain_words: list[str] = []
        hl_flags: list[bool] = []
        force_caps = bool(item.get("subtitle_force_caps")) if item.get("subtitle_force_caps") is not None else (not is_landscape)
        style_hl_bgr = item.get("subtitle_highlight_bgr")
        try:
            hl_scale = 104 if is_landscape else max(105, min(140, int(item.get("subtitle_highlight_scale") or 122)))
        except (TypeError, ValueError):
            hl_scale = 104 if is_landscape else 122
        raw_chunk_joined = " ".join(str(w["text"] or "").replace("|", "").strip() for w in item["words"] if str(w["text"] or "").replace("|", "").strip())
        num_norm_joined = normalize_vietnamese_numbers_for_subtitle(raw_chunk_joined)
        norm_chunk_tokens = normalize_arrow_text(num_norm_joined).split()
        orig_tokens = [w for w in item["words"] if str(w["text"] or "").replace("|", "").strip()]
        for ti, raw_txt in enumerate(norm_chunk_tokens):
            if ti < len(orig_tokens) and len(norm_chunk_tokens) == len(orig_tokens):
                w = orig_tokens[ti]
            else:
                # When spoken numbers collapsed (e.g. "bảy mươi phần trăm" -> "70%"), preserve highlight if any word was highlighted
                w = next((ow for ow in orig_tokens if ow.get("hl_color") and (clean_token(ow["text"]) in clean_token(raw_txt) or any(ch.isdigit() for ch in raw_txt))), {"hl_color": None})
            if raw_txt in {".", ",", "!", "?", ";", ":"} and styled_parts:
                styled_parts[-1] = styled_parts[-1] + raw_txt
                plain_words[-1] = plain_words[-1] + raw_txt
                continue
            disp_txt = raw_txt.upper() if force_caps else raw_txt
            col = style_hl_bgr if (w.get("hl_color") and style_hl_bgr) else w.get("hl_color")
            if col:
                styled_parts.append(f"{{\\c{col}\\fscx{hl_scale}\\fscy{hl_scale}}}{disp_txt}{{\\c&H00FFFFFF&\\fscx100\\fscy100}}")
                plain_words.append(disp_txt)
                hl_flags.append(True)
            else:
                styled_parts.append(disp_txt)
                plain_words.append(disp_txt)
                hl_flags.append(False)

        is_info = bool(item.get("is_infographic"))
        target_fs = (48 if is_landscape else 63) if is_info else base_fs
        line_text, eff_fs = fit_subtitle_lines(
            plain_words, styled_parts, target_font_size=target_fs, hl_flags=hl_flags,
            hl_scale=hl_scale / 100.0, max_width_px=max_text_w, max_line_chars=max_chars,
        )
        if eff_fs == 42:
            for line in line_text.split(r"\N"):
                plain = re.sub(r"\{[^}]*\}", "", line)
                if _measure_ass_text_px(plain, eff_fs) + 16 > max_text_w:
                    overflow.append(original_range)
                    break
        try:
            pop_ms = max(60, min(320, int(item.get("subtitle_pop_ms") or 140)))
        except (TypeError, ValueError):
            pop_ms = 140
        pop_mid = max(30, pop_ms // 2)
        pop_in_tags = "" if is_landscape else f"\\fscx85\\fscy85\\t(0,{pop_mid},\\fscx108\\fscy108)\\t({pop_mid},{pop_ms},\\fscx100\\fscy100)"
        raw_yr = item.get("subtitle_y_ratio") if is_landscape else resolve_subtitle_y_ratio(item)
        if is_landscape and raw_yr is None:
            raw_yr = item.get("y_ratio")
        pos_inner = ""
        if raw_yr is not None:
            try:
                yr = max(0.12, min(0.92, float(raw_yr)))
                pos_inner = f"\\an5\\pos({width // 2},{int(round(height * yr))})"
            except (TypeError, ValueError):
                pos_inner = ""
        size_inner = f"\\fs{eff_fs}" if (is_info or eff_fs != base_fs) else ""
        lead_tag = f"{{{pos_inner}{size_inner}{pop_in_tags}}}" if (pos_inner or size_inner or pop_in_tags) else ""
        events.append(f"Dialogue: 0,{start_t},{end_t},Default,,0,0,0,,{lead_tag}{line_text}")

    with open(ass_path, "w", encoding="utf-8-sig") as f:
        f.write(header + "\n".join(events) + "\n")
    return overflow


def generate_srt_subtitles(scenes_meta: list[dict[str, Any]], srt_path: Path) -> None:
    blocks: list[str] = []
    for idx, item in enumerate(_build_subtitle_chunks(scenes_meta), 1):
        start_t = format_srt_time(item["start_sec"])
        end_t = format_srt_time(item["end_sec"])
        if end_t == start_t:
            continue
        parts: list[str] = []
        for w in item["words"]:
            raw_txt = str(w["text"] or "").replace("|", "").strip()
            if not raw_txt:
                continue
            if raw_txt in {".", ",", "!", "?", ";", ":"} and parts:
                parts[-1] = parts[-1] + raw_txt
            else:
                parts.append(raw_txt)
        if not parts:
            continue
        blocks.append(f"{idx}\n{start_t} --> {end_t}\n{' '.join(parts)}")
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(blocks) + ("\n" if blocks else ""))


def escape_ffmpeg_ass_path(path: Path) -> str:
    # Escape backslashes and Windows drive colon for FFmpeg libass filter
    s = path.resolve().as_posix()
    return s.replace(":", "\\:")


def resolve_audio_file(project_dir: Path, filename: str | None) -> Path | None:
    if not filename:
        return None
    raw = str(filename).strip()
    if not raw or raw.lower() in {"none", "silent", "silence", "off", "null"}:
        return None
    candidates = [raw]
    lower = raw.lower()
    if not any(lower.endswith(ext) for ext in (".mp3", ".wav", ".ogg", ".m4a")):
        candidates.extend([f"{raw}.mp3", f"sfx_{raw}.mp3", f"{raw}.wav", f"sfx_{raw}.wav", f"{raw}.ogg"])
    for base in (project_dir / "audio", ASSETS_AUDIO_DIR, ASSETS_AUDIO_DIR / "bgm", ASSETS_AUDIO_DIR / "sfx", ASSETS_AUDIO_DIR / "sfx_cc0"):
        for cand in candidates:
            p = base / cand
            if p.is_file():
                return p
    if any(lower.endswith(ext) for ext in (".mp3", ".wav", ".ogg", ".m4a")):
        return None
    from sfx_catalog import resolve_sfx_cue

    return resolve_sfx_cue(raw)


def probe_stream(ffprobe_bin: str, path: Path, stream_type: str) -> None:
    result = subprocess.run([ffprobe_bin, "-v", "error", "-select_streams", stream_type,
                             "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(path)],
                            capture_output=True, text=True)
    if result.returncode or not result.stdout.strip():
        raise ValueError(f"Invalid {stream_type} media: {path}")


def inspect_video_clip_error(path: Path) -> str | None:
    """Return a clear Vietnamese error message if a clip cannot be read, or None when valid."""
    try:
        ffprobe = find_binary("ffprobe")
        ffmpeg = find_binary("ffmpeg")
    except FileNotFoundError:
        return "Không tìm thấy ffmpeg/ffprobe trên máy — hãy khởi động lại Studio (start_studio.bat)."
    try:
        probe_stream(ffprobe, path, "v")
        duration = get_duration(ffprobe, path)
        if not math.isfinite(duration) or duration <= 0:
            return "File video bị lỗi hoặc không đọc được"
        result = subprocess.run(
            [ffmpeg, "-v", "error", "-i", str(path), "-map", "0:v:0", "-an", "-f", "null", "-"],
            capture_output=True,
        )
        return None if result.returncode == 0 else "File video bị lỗi hoặc không đọc được"
    except (ValueError, OSError, subprocess.CalledProcessError):
        return "File video bị lỗi hoặc không đọc được"


def valid_video_clip(path: Path) -> bool:
    return inspect_video_clip_error(path) is None


def scene_media(scenes_dir: Path, scene: dict, index: int, missing_policy="camera_fallback",
                *, check_video: bool = True) -> list[Path]:
    scene_id = scene.get("id", f"scene_{index + 1:02d}")
    visual = scene.get("visual", {})
    wants_i2v = scene.get("animate") or visual.get("mode") == "i2v"
    source = visual.get("source", "auto")
    if source == "image" and scene.get("shots"):
        from shots import shot_paths
        return shot_paths(scenes_dir, scene["shots"])
    if source == "image":
        names = [visual.get("image"), scene.get("media")]
        names.extend(f"{scene_id}{ext}" for ext in (".png", ".jpg", ".jpeg", ".webp"))
        for name in names:
            if name and Path(name).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                candidate = scenes_dir / name
                if candidate.is_file():
                    return [candidate]
        raise FileNotFoundError(f"Thiếu ảnh cho cảnh {scene_id}. Chọn lại nguồn hoặc bổ sung ảnh.")
    explicit_clip = visual.get("clip")
    if source == "clip" and not explicit_clip and str(scene.get("media") or "").lower().endswith((".mp4", ".mov", ".webm")):
        explicit_clip = scene["media"]
    candidates = (
        [scenes_dir / explicit_clip]
        if explicit_clip
        else [scenes_dir / f"{scene_id}{ext}" for ext in (".mp4", ".mov", ".webm")]
    )
    override = next((c for c in candidates if c.is_file()), None)
    if source == "clip":
        if not override:
            raise FileNotFoundError(f"Thiếu clip cho cảnh {scene_id}. Chọn lại nguồn hoặc bổ sung clip.")
        if override.suffix.lower() not in (".mp4", ".mov", ".webm") or (check_video and not valid_video_clip(override)):
            raise ValueError(f"Clip không hợp lệ cho cảnh {scene_id}.")
        return [override]
    if override is not None:
        if not wants_i2v or not check_video:
            return [override]
        if valid_video_clip(override):
            return [override]
        if missing_policy != "camera_fallback":
            raise ValueError(f"Invalid I2V clip: {override}")
    if scene.get("shots") and (not wants_i2v or missing_policy == "camera_fallback"):
        from shots import shot_paths
        return shot_paths(scenes_dir, scene["shots"])
    if wants_i2v and missing_policy != "camera_fallback":
        raise FileNotFoundError(f"Missing valid I2V clip: {candidates[0]}")
    if visual.get("image"):
        return [scenes_dir / visual["image"]]
    if wants_i2v and override is not None:
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            candidate = scenes_dir / f"{scene_id}{ext}"
            if candidate.is_file():
                return [candidate]
        raise FileNotFoundError(f"Missing fallback image: {scene_id}")
    images = scene.get("sub_images", [])
    if images:
        if not isinstance(images, list) or not all(isinstance(name, str) for name in images):
            raise ValueError("sub_images must be an array of filenames")
        return [scenes_dir / name for name in images]
    return [resolve_scene_media(scenes_dir, scene, index)]


def validate_project(project: dict, project_dir: Path, ffprobe_bin: str, engine: str = "media") -> list[list[Path]]:
    scenes = project.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Project must contain at least one scene.")
    for field in ("meta", "audio"):
        if not isinstance(project.get(field, {}), dict):
            raise ValueError(f"{field} must be an object")
    errors = []
    media = []
    ids = set()
    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            errors.append(f"Scene {index + 1}: expected an object")
            continue
        scene_id = scene.get("id", f"scene_{index + 1:02d}")
        try:
            if not isinstance(scene_id, str) or not scene_id or scene_id in ids:
                raise ValueError("Scene ID must be unique and nonempty")
            ids.add(scene_id)
            if not isinstance(scene.get("narration", ""), str):
                raise ValueError("narration must be text")
            if not scene.get("narration", "").strip():
                duration = float(scene.get("durationSec", 2))
                if not math.isfinite(duration) or duration < 0.3:
                    raise ValueError("durationSec must be at least 0.3 seconds")
            if engine == "remotion":
                for field in ("environment", "lightingPreset", "palette", "camera", "actors"):
                    if field not in scene:
                        raise ValueError(f"Missing 3D field: {field}")
                for field, keys in (("palette", ("background", "wall", "floor", "accent")), ("camera", ("angle", "motion"))):
                    if not isinstance(scene[field], dict) or any(key not in scene[field] for key in keys):
                        raise ValueError(f"Incomplete 3D {field}")
                if not isinstance(scene["actors"], list):
                    raise ValueError("actors must be an array")
                characters = project.get("characters", {})
                for actor in scene["actors"]:
                    if not isinstance(actor, dict) or actor.get("characterId") not in characters:
                        raise ValueError("Actor references an unknown character")
                    if any(field not in actor for field in ("position", "pose", "expression")):
                        raise ValueError("Actor must have position, pose and expression")
                continue
            if isinstance(scene.get("chapter_card"), dict):
                try:
                    paths = scene_media(project_dir / "scenes", scene, index, project.get("pipeline", {}).get("i2v", {}).get("missing_clip_policy", "camera_fallback"))
                    paths = [p for p in paths if p.is_file()]
                except FileNotFoundError:
                    paths = []
                for path in paths:
                    probe_stream(ffprobe_bin, path, "v")
                media.append(paths)
            else:
                paths = scene_media(project_dir / "scenes", scene, index, project.get("pipeline", {}).get("i2v", {}).get("missing_clip_policy", "camera_fallback"))
                for position, path in enumerate(paths):
                    if not path.is_file() and scene.get("shots"):
                        raise FileNotFoundError(f"Thiếu hình · góc {position + 1} · {path.name}")
                    if not path.is_file():
                        raise FileNotFoundError(f"Missing media: {path}")
                    if (project.get('pipeline', {}).get('local_2d') or project.get('meta', {}).get('preset') == 'survival') and path.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp'}:
                        from image_engine import validate_local_image
                        validate_local_image(path)
                    else:
                        probe_stream(ffprobe_bin, path, "v")
                media.append(paths)
            if scene.get("sfx"):
                raw_sfx = str(scene["sfx"]).strip()
                audio = resolve_audio_file(project_dir, raw_sfx)
                if audio:
                    probe_stream(ffprobe_bin, audio, "a")
                elif any(raw_sfx.lower().endswith(ext) for ext in (".mp3", ".wav", ".ogg", ".m4a")):
                    raise FileNotFoundError(f"Missing SFX: {scene['sfx']}")
                else:
                    print(f"[WARN] {scene_id}: Optional SFX '{raw_sfx}' not found; skipping.", flush=True)
        except (ValueError, OSError, TypeError) as exc:
            errors.append(f"{scene_id}: {exc}")
    width, height = resolve_project_dimensions(project)
    audio_cfg = project.get("audio", {})
    for key in ("bgm_intro", "bgm_twist"):
        if audio_cfg.get(key):
            try:
                path = resolve_audio_file(project_dir, audio_cfg[key])
                if not path:
                    raise FileNotFoundError(f"Missing audio: {audio_cfg[key]}")
                probe_stream(ffprobe_bin, path, "a")
            except (ValueError, OSError) as exc:
                errors.append(f"{key}: {exc}")
    if engine != "remotion" and isinstance(audio_cfg.get("bgm_segments"), list):
        for bi, seg in enumerate(audio_cfg["bgm_segments"]):
            if not isinstance(seg, dict) or not seg.get("track"):
                continue
            try:
                path = resolve_audio_file(project_dir, str(seg["track"]))
                if not path:
                    raise FileNotFoundError(f"Missing bgm_segments[{bi}] audio: {seg['track']}")
                probe_stream(ffprobe_bin, path, "a")
            except (ValueError, OSError) as exc:
                errors.append(f"bgm_segments[{bi}]: {exc}")
    if engine == "remotion":
        for field, default in (("width", 1080), ("height", 1920), ("fps", 30)):
            value = project.get("meta", {}).get(field, default)
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                errors.append(f"meta.{field} must be a positive integer")
        for key, field, folder in (("bgmSegments", "track", "bgm"), ("sfxEvents", "file", "sfx")):
            for item in audio_cfg.get(key, []):
                try:
                    probe_stream(ffprobe_bin, ASSETS_AUDIO_DIR / folder / item[field], "a")
                except (ValueError, OSError, KeyError) as exc:
                    errors.append(f"{key}: {exc}")
    if errors:
        raise ValueError("Project validation failed:\n" + "\n".join(errors))
    from quality_check import validate_script_quality

    for finding in validate_script_quality(project):
        print(f"[WARN] [SCRIPT_QA] {finding.get('message') or finding.get('type')}", flush=True)
    return media


TTS_PRE_PAD_MS = 120
TTS_POST_PAD_MS = 150


def detect_last_speech_end_sec(
    ffmpeg_bin: str,
    audio_path: Path,
    *,
    db_threshold: float = -42.0,
    window_ms: int = 20,
) -> float | None:
    """Measure true last non-silent speech timestamp (seconds) via mono 16kHz PCM RMS windows."""
    import numpy as np

    try:
        proc = subprocess.run(
            [ffmpeg_bin, "-v", "error", "-i", str(audio_path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
            capture_output=True,
            check=True,
        )
    except Exception:
        return None
    if not proc.stdout:
        return None
    pcm = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    sr = 16000
    win = max(1, int(sr * window_ms / 1000.0))
    n_win = len(pcm) // win
    if n_win <= 0:
        return None
    frames = pcm[: n_win * win].reshape(n_win, win)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    thresh = 10.0 ** (db_threshold / 20.0)
    active = np.where(rms >= thresh)[0]
    if len(active) == 0:
        return None
    return round((int(active[-1]) + 1) * (window_ms / 1000.0), 3)


def _trim_silence_and_adjust_words(
    ffmpeg_bin: str,
    ffprobe_bin: str,
    raw_mp3: Path,
    trimmed_mp3: Path,
    words: list[dict[str, Any]],
    scene_id: str,
    is_last: bool = False,
) -> list[dict[str, Any]]:
    """Trim excess silence while strictly keeping >=120ms pre-pad + >=150ms post-pad and intact final consonants."""
    pre_sec = TTS_PRE_PAD_MS / 1000.0
    post_sec = TTS_POST_PAD_MS / 1000.0
    try:
        raw_dur = get_duration(ffprobe_bin, raw_mp3)
    except Exception:
        raw_dur = 0.0

    if is_last:
        # True RMS/VAD loop tail guard: trim dead trailing silence right after last speech energy + 20ms
        # (paired with 150ms post-pad + MP3 frame padding gives ~320-380ms clean loop wrap!)
        last_sp = detect_last_speech_end_sec(ffmpeg_bin, raw_mp3)
        trim_filter = f"atrim=0:{min(raw_dur, last_sp + 0.020):.3f},asetpts=PTS-STARTPTS," if (last_sp and raw_dur > 0.3) else ""
        af_trim = (
            f"{trim_filter}"
            "silenceremove=start_periods=1:start_duration=0.0:start_threshold=-65dB,"
            f"adelay={TTS_PRE_PAD_MS}|{TTS_PRE_PAD_MS},"
            f"apad=pad_dur={post_sec:.3f}"
        )
    else:
        af_trim = (
            "silenceremove=start_periods=1:start_duration=0.0:start_threshold=-65dB,"
            "areverse,silenceremove=start_periods=1:start_duration=0.14:start_threshold=-64dB,areverse,"
            f"adelay={TTS_PRE_PAD_MS}|{TTS_PRE_PAD_MS},"
            f"apad=pad_dur={post_sec:.3f}"
        )

    trimmed_ok = False
    try:
        run_cmd(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                str(raw_mp3),
                "-af",
                af_trim,
                "-ar", "48000",
                "-ac", "2",
                "-acodec", "libmp3lame",
                "-q:a", "4",
                str(trimmed_mp3),
            ],
            desc=f"trim+encode voice {scene_id}",
        )
        trimmed_dur = get_duration(ffprobe_bin, trimmed_mp3)
        trimmed_ok = math.isfinite(trimmed_dur) and trimmed_dur >= 0.15
        # Apply 10ms fade-in / 15ms fade-out to eliminate digital clicks at segment boundaries
        if trimmed_ok and trimmed_dur > 0.06:
            fade_tmp = trimmed_mp3.with_suffix(".fade.mp3")
            run_cmd(
                [
                    ffmpeg_bin, "-y", "-i", str(trimmed_mp3),
                    "-af", f"afade=t=in:st=0:d=0.010,afade=t=out:st={max(0.0, trimmed_dur - 0.015):.3f}:d=0.015",
                    "-ar", "48000", "-ac", "2", "-acodec", "libmp3lame", "-q:a", "4", str(fade_tmp),
                ],
                desc=f"microfade voice {scene_id}",
            )
            from phase2_common import safe_replace_file

            safe_replace_file(fade_tmp, trimmed_mp3)
            trimmed_dur = get_duration(ffprobe_bin, trimmed_mp3)
    except Exception:
        trimmed_ok = False
        trimmed_dur = 0.0

    if not trimmed_ok:
        run_cmd(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                str(raw_mp3),
                "-ar", "44100",
                "-ac", "2",
                "-acodec", "libmp3lame",
                "-q:a", "4",
                str(trimmed_mp3),
            ],
            desc=f"encode voice {scene_id}",
        )
        return words

    if words and trimmed_dur > 0:
        lead_pad = pre_sec
        shift = 0.0
        if raw_dur > (trimmed_dur - lead_pad) and words[0]["startSec"] > 0.05:
            shift = max(0.0, min(words[0]["startSec"] - 0.02, raw_dur - max(0.0, trimmed_dur - lead_pad)))
        shifted = [
            {
                **w,
                "startSec": max(0.0, w["startSec"] - shift + lead_pad),
                "endSec": max(0.0, w["endSec"] - shift + lead_pad),
            }
            for w in words
        ]
        max_end = max(w["endSec"] for w in shifted)
        # Proportionally rescale if trailing trim made audio shorter than TTS timestamps
        scale = (trimmed_dur / max_end) if (max_end > trimmed_dur > 0) else 1.0
        adjusted: list[dict[str, Any]] = []
        for w in shifted:
            st = max(0.0, min(trimmed_dur, w["startSec"] * scale))
            en = max(0.0, min(trimmed_dur, w["endSec"] * scale))
            if en <= st:
                st = max(0.0, min(st, trimmed_dur - 0.02))
                en = min(trimmed_dur, st + 0.02)
            adjusted.append({**w, "startSec": st, "endSec": en})
        return adjusted
    return words


def is_loop_ending_scene(sc: dict[str, Any]) -> bool:
    """Return True if a final scene loops back to 0:00 (ends with '...'/'…' or explicit loop flag)."""
    nar = str(sc.get("narration") or "").strip()
    if nar.endswith("...") or nar.endswith("…"):
        return True
    if sc.get("loop_ending") is True:
        return True
    if str(sc.get("phase") or "").strip().lower() == "loop_ending":
        return True
    if str(sc.get("beat") or "").strip().lower() == "loop_ending":
        return True
    return str(sc.get("role") or "").strip().lower() == "loop"


def resolve_ending_pause_ms(sc: dict[str, Any], is_last: bool = False) -> int:
    """Preserve explicit pause_after_ms; clamp loop_ending final tail strictly to 350-400ms (default 380ms)."""
    is_loop = is_loop_ending_scene(sc)
    if sc.get("pause_after_ms") is not None:
        maximum = 2200 if sc.get("_survival") else 800
        val = max(0, min(maximum, int(sc.get("pause_after_ms") or 0)))
        if is_last and is_loop:
            return max(350, min(400, val))
        return val
    if not is_last:
        return 0
    has_speech = bool(str(sc.get("narration") or "").strip() or str(sc.get("voice_file") or "").strip())
    if not has_speech:
        return 0
    return 380 if is_loop else 450


def resolve_scene_pause_ms(
    sc: dict[str, Any],
    is_last: bool = False,
    next_sc: dict[str, Any] | None = None,
) -> int:
    """Ensure pause_after_ms >= 150ms on narrated section/layout/location transitions so speech is never clipped."""
    base = resolve_ending_pause_ms(sc, is_last=is_last)
    if is_last or next_sc is None:
        return base
    has_speech = bool(str(sc.get("narration") or "").strip() or str(sc.get("voice_file") or "").strip())
    if not has_speech:
        return base
    cur_beat = str(sc.get("beat") or sc.get("phase") or "").strip().lower()
    nxt_beat = str(next_sc.get("beat") or next_sc.get("phase") or "").strip().lower()
    cur_layout = str(sc.get("layout_type") or "standard").strip().lower()
    cur_loc = str(sc.get("location_id") or sc.get("location_key") or "").strip().lower()
    nxt_loc = str(next_sc.get("location_id") or next_sc.get("location_key") or "").strip().lower()
    is_transition = (
        (bool(cur_beat) and bool(nxt_beat) and cur_beat != nxt_beat)
        or cur_layout == "whiteboard_side"
        or (bool(cur_loc) and bool(nxt_loc) and cur_loc != nxt_loc)
    )
    return max(base, 150) if is_transition else base


def prepare_scene_voice(
    sc: dict,
    idx: int,
    work_dir: Path,
    ffmpeg_bin: str,
    voice: str,
    voice_rate: str,
    is_last: bool = False,
    next_scene: dict | None = None,
    storytelling: bool = False,
) -> tuple[Path, list[dict[str, Any]]]:
    scene_id = sc.get("id", f"scene_{idx + 1:02d}")
    narration = sc.get("narration", "").strip()
    raw_mp3 = work_dir / f"voice_{idx:02d}_raw.mp3"
    trimmed_mp3 = work_dir / f"voice_{idx:02d}.mp3"
    custom_voice_file = str(sc.get("voice_file") or "").strip()

    # Determine project_dir whether work_dir is .build_tmp or .build_tmp/<lang>
    project_dir = work_dir.parent.parent if work_dir.parent.name == ".build_tmp" else work_dir.parent
    override_audio = resolve_audio_file(project_dir, custom_voice_file) if custom_voice_file else None
    override_sig = media_signature(override_audio) if override_audio else ""

    voice_manifest = work_dir / f"voice_{idx:02d}.json"
    pause_ms = resolve_scene_pause_ms(sc, is_last=is_last, next_sc=next_scene)
    key_tag: Any = "voice-v9-pad130" if pause_ms == 0 else ["voice-v9-pad130", pause_ms]
    if is_last:
        key_tag = [key_tag, "last-v1"]
    if storytelling:
        key_tag = [key_tag, "story-v1"]
    if str(voice or "").lower().startswith("vieneu:"):
        key_tag = [key_tag, "eq-v1"]
    from audio_pipeline import shape_voice, voice_plan

    plan = voice_plan(sc, storytelling) if narration and not override_audio and (not storytelling or sc.get("voice_direction")) else []
    if plan and (len(plan) > 1 or plan[0]["emotion"] != "neutral" or sc.get("highlight_words") or sc.get("voice_direction")):
        key_tag = [key_tag, "direction-v1", plan, sc.get("voice_direction"), sc.get("highlight_words")]
    voice_key = fingerprint([key_tag, narration, voice, voice_rate, sc.get("durationSec", 2), override_sig])
    if sc.get('_survival'):
        voice_dir = work_dir / 'survival_voice'
        voice_dir.mkdir(exist_ok=True)
        trimmed_mp3 = voice_dir / f'{voice_key}.mp3'
        voice_manifest = trimmed_mp3.with_suffix('.json')
    voice_cache = cached_json(voice_manifest)
    words: list[dict[str, Any]] = []
    if voice_cache.get("key") == voice_key and trimmed_mp3.is_file() and voice_cache.get("sha256") == media_signature(trimmed_mp3):
        words = voice_cache["words"]
        print(f"[CACHE] {scene_id}: voice", flush=True)
    else:
        voice_manifest.unlink(missing_ok=True)
        if override_audio is not None:
            words = _trim_silence_and_adjust_words(
                ffmpeg_bin, find_binary("ffprobe"), override_audio, trimmed_mp3, [], scene_id, is_last=is_last
            )
        elif narration:
            tts_kwargs = {"storytelling": True} if storytelling else {}
            if len(plan) > 1 and voice.lower().startswith("vieneu:"):
                tts_kwargs = {"sentences": [item["text"] for item in plan]}
            if sc.get("_local_2d"):
                if not voice.lower().startswith("vieneu:"):
                    raise ValueError("Chọn giọng VieNeu đã cài trên máy.")
                previous = os.environ.get("HF_HUB_OFFLINE")
                os.environ["HF_HUB_OFFLINE"] = "1"
                try:
                    words = synthesize_vieneu(narration, voice, voice_rate, raw_mp3, **tts_kwargs)
                except Exception as exc:
                    raise RuntimeError("Kiểm tra model VieNeu trên máy hoặc nhập file lời thoại.") from exc
                finally:
                    if previous is None:
                        os.environ.pop("HF_HUB_OFFLINE", None)
                    else:
                        os.environ["HF_HUB_OFFLINE"] = previous
            else:
                words = asyncio.run(synthesize_tts(narration, voice, voice_rate, raw_mp3, **tts_kwargs))
            words = _trim_silence_and_adjust_words(
                ffmpeg_bin, find_binary("ffprobe"), raw_mp3, trimmed_mp3, words, scene_id, is_last=is_last
            )
            if plan:
                words = shape_voice(ffmpeg_bin, trimmed_mp3, sc, words, get_duration(find_binary("ffprobe"), trimmed_mp3), plan)
        else:
            dur = float(sc.get("durationSec", 2.0))
            run_cmd(
                [
                    ffmpeg_bin,
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    f"anullsrc=r=48000:cl=stereo:d={dur}",
                    "-ar", "48000",
                    "-ac", "2",
                    "-acodec",
                    "libmp3lame",
                    str(trimmed_mp3),
                ],
                desc=f"silence {scene_id}",
            )
        if pause_ms > 0 and trimmed_mp3.is_file():
            padded_mp3 = work_dir / f"voice_{idx:02d}_pad.mp3"
            run_cmd(
                [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(trimmed_mp3),
                    "-af",
                    f"apad=pad_dur={pause_ms / 1000.0:.3f}",
                    "-ar", "48000",
                    "-ac", "2",
                    "-acodec",
                    "libmp3lame",
                    "-q:a", "4",
                    str(padded_mp3),
                ],
                desc=f"comic pause {scene_id} (+{pause_ms}ms)",
            )
            from phase2_common import safe_replace_file

            safe_replace_file(padded_mp3, trimmed_mp3)

        write_json(voice_manifest, {"key": voice_key, "words": words, "sha256": media_signature(trimmed_mp3)})

    return trimmed_mp3, words


def concatenate_voice(
    ffmpeg_bin: str,
    voice_files: list[Path],
    work_dir: Path,
    output: Path,
    has_narration: bool,
    *,
    batch_size: int = 20,
    durations: list[float] | None = None,
) -> None:
    """Concatenate voice files safely across 15-20+ min projects (batched in groups of 20 to avoid Win32 CLI overflow)."""
    if not voice_files:
        raise ValueError("No voice files to concatenate")
    if len(voice_files) > batch_size:
        intermediates: list[Path] = []
        try:
            for bi in range(0, len(voice_files), batch_size):
                chunk = voice_files[bi : bi + batch_size]
                chunk_out = work_dir / f"_vbatch_{bi // batch_size:02d}.mp3"
                concatenate_voice(ffmpeg_bin, chunk, work_dir, chunk_out, False, batch_size=batch_size,
                                  durations=durations[bi:bi+batch_size] if durations else None)
                intermediates.append(chunk_out)
            concatenate_voice(ffmpeg_bin, intermediates, work_dir, output, has_narration, batch_size=batch_size)
        finally:
            for ip in intermediates:
                ip.unlink(missing_ok=True)
        return
    inputs: list[str] = []
    parts: list[str] = []
    for i, path in enumerate(voice_files):
        inputs += ["-i", str(path)]
        padding = f",apad,atrim=duration={durations[i]:.9f}" if durations else ""
        parts.append(f"[{i}:a]aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo{padding}[a{i}]")
    cat_in = "".join(f"[a{i}]" for i in range(len(voice_files)))
    tail = ",acompressor=threshold=-18dB:ratio=3:attack=5:release=50,loudnorm=I=-14:TP=-1.5:LRA=7" if has_narration else ""
    parts.append(f"{cat_in}concat=n={len(voice_files)}:v=0:a=1{tail}[aout]")
    run_cmd(
        [
            ffmpeg_bin, "-y", *inputs,
            "-filter_complex", ";".join(parts),
            "-map", "[aout]",
            "-ar", "48000", "-ac", "2", "-acodec", "libmp3lame", "-q:a", "3",
            str(output),
        ],
        desc="concat voiceover",
    )


def export_youtube_chapters(scenes: list[dict[str, Any]], timeline: dict[str, Any], out_txt: Path) -> bool:
    """Export MM:SS YouTube chapter timestamps from scenes that carry chapter_card."""
    t_by_id = {s["id"]: float(s["start_frame"]) / float(timeline.get("fps") or FPS) for s in timeline.get("scenes", [])}
    lines: list[str] = []
    for sc in scenes:
        card = sc.get("chapter_card")
        if not card and sc.get('chapter') == 1 and not lines:
            card = {'title': sc.get('chapter_title'), 'eyebrow': 'CHƯƠNG 1'}
        if not isinstance(card, dict):
            continue
        sid = str(sc.get("id") or "")
        st = t_by_id.get(sid, 0.0)
        mm, ss = divmod(int(st), 60)
        eyebrow = str(card.get("eyebrow") or card.get("label") or "").strip()
        title = str(card.get("title") or "").strip()
        label = " — ".join(p for p in (eyebrow, title) if p) or sid
        lines.append(f"{mm:02d}:{ss:02d} {label}")
    if not lines:
        return False
    out_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


_XFADE_TARGET_SEC = 0.18
_AUTO_WHOOSH_VOL = round(10 ** (-8.0 / 20.0), 3)  # -8 dB


def _xfade_duration_sec(fps: int = FPS, target_sec: float = _XFADE_TARGET_SEC) -> float:
    return max(1, round(float(target_sec) * fps)) / fps


def _scene_hides_subtitle(raw_sc: dict[str, Any], loc_entry: dict[str, Any] | None) -> bool:
    """Return True only when subtitle_text is explicitly empty/None (preserve legacy projects that omit it)."""
    if isinstance(loc_entry, dict) and "subtitle_text" in loc_entry:
        return loc_entry["subtitle_text"] is None or not str(loc_entry["subtitle_text"]).strip()
    if "subtitle_text" in raw_sc:
        return raw_sc["subtitle_text"] is None or not str(raw_sc["subtitle_text"]).strip()
    return False


_INFOGRAPHIC_STYLES = {"infographic", "whiteboard_sketch", "diagram", "card"}
_ALLOWED_TRANSITIONS = {"cut", "none", "hard_cut", "fade", "smoothleft", "dissolve", "zoomin"}


def _subtitle_scene_meta(scene, timing, skill, raw_scene, loc_entry):
    from director_skill_router import normalize_layout_type
    from edit_styles import normalize_ass_bgr, normalize_counter_badge_spec
    from stickman_compositor import has_valid_whiteboard_content

    eff_layout = normalize_layout_type(scene.get("layout_type"))
    if eff_layout == "whiteboard_side" and not has_valid_whiteboard_content(scene):
        eff_layout = "standard"
    overlay = scene.get("stickman_overlay")
    pose = ""
    if isinstance(overlay, list) and overlay and isinstance(overlay[0], dict):
        pose = str(overlay[0].get("pose") or "").strip().lower()
    has_chars = bool(overlay) if "stickman_overlay" in scene else bool(scene.get("character_ids"))
    meta = {
        "id": timing["id"],
        "phase": scene.get("phase", "tension"),
        "beat": scene.get("beat", ""),
        "layout_type": eff_layout,
        "shot_type": str(scene.get("shot_type") or "").strip().lower(),
        "camera_angle": str(scene.get("camera_angle") or "").strip().lower(),
        "pose": pose,
        "has_counter_badge": bool(normalize_counter_badge_spec(scene.get("counter_badge"))),
        "has_characters": has_chars,
        "active_speaker_id": scene.get("active_speaker_id"),
        "stickman_overlay": overlay,
        "highlight_words": scene.get("highlight_words", []),
        "subtitle_y_ratio": scene.get("subtitle_y_ratio"),
        "subtitle_pop_ms": skill.get("subtitle_pop_ms"),
        "subtitle_highlight_bgr": normalize_ass_bgr(skill.get("subtitle_highlight_bgr")),
        "subtitle_highlight_scale": skill.get("subtitle_highlight_scale"),
        "words": timing["word_timestamps"],
        "startSec": timing["startSec"],
        "endSec": timing["endSec"],
        "suppress_subtitle": bool(scene.get("suppress_subtitle")),
        "suppress_duplicate_subtitle": bool(scene.get("suppress_duplicate_subtitle")),
        "loop_ending": is_loop_ending_scene(scene),
    }
    if scene.get("suppress_duplicate_subtitle") and not meta["suppress_subtitle"]:
        from stickman_layout import is_duplicate_graphic_text
        gfx_texts = []
        if isinstance(scene.get("card_anim"), dict):
            gfx_texts.extend(str(v) for k, v in scene["card_anim"].items() if k in ("title", "subtitle", "lines", "header", "message") and v)
        if scene.get("graphic_texts"):
            gfx_texts.extend(str(t) for t in scene["graphic_texts"])
        if is_duplicate_graphic_text(gfx_texts, scene.get("narration") or ""):
            meta["suppress_subtitle"] = True
    if is_infographic_scene(scene):
        if subtitle_on_infographic_enabled():
            meta["is_infographic"] = True
            if meta["subtitle_y_ratio"] is None:
                meta["subtitle_y_ratio"] = .75
        else:
            meta["subtitle_text"] = ""
    elif _scene_hides_subtitle(raw_scene, loc_entry):
        meta["subtitle_text"] = ""
    if meta["subtitle_y_ratio"] is None:
        meta["subtitle_y_ratio"] = resolve_subtitle_y_ratio(meta)
    return meta


def is_infographic_scene(sc: dict[str, Any]) -> bool:
    """Return True for infographic/diagram/whiteboard cards or scenes explicitly lacking stickman characters."""
    if str(sc.get("layout_type") or "").strip().lower() == "split_screen":
        return False
    sc_style = str(sc.get("scene_style") or "").strip().lower()
    sc_type = str(sc.get("type") or "").strip().lower()
    shot_type = str(sc.get("shot_type") or "").strip().lower()
    if sc_style in _INFOGRAPHIC_STYLES or sc_type in _INFOGRAPHIC_STYLES:
        return True
    if "infographic" in sc_style or "infographic" in sc_type or "infographic" in shot_type:
        return True
    if shot_type == "macro_object_only" or bool(sc.get("diagram_type")):
        return True
    has_overlay_key = "stickman_overlay" in sc
    has_cast_key = "cast_ids" in sc
    if has_overlay_key or has_cast_key:
        overlay_empty = not (sc.get("stickman_overlay") or [])
        cast_empty = not (sc.get("cast_ids") or [])
        if (has_overlay_key and overlay_empty) and (not has_cast_key or cast_empty):
            return True
        if has_cast_key and cast_empty and (not has_overlay_key or overlay_empty):
            return True
    return False


def resolve_scene_transition(
    prev_sc: dict[str, Any] | None,
    cur_sc: dict[str, Any],
    default_transition: str = "cut",
) -> str:
    """Default to hard cut ('cut', 0s) or skill default on non-infographic scenes; forbid ALL xfade on infographic cards."""
    if not cur_sc.get("transition") and prev_sc:
        speaker = cur_sc.get("active_speaker_id")
        if (speaker and speaker != prev_sc.get("active_speaker_id")) or cur_sc.get("beat") == "twist":
            return "cut"
    raw_t = str(cur_sc.get("transition") or default_transition or "cut").strip().lower()
    if raw_t in {"hard_cut", "none", "cut", "crossfade", "xfade"} or raw_t not in _ALLOWED_TRANSITIONS:
        return "cut"
    # Strictly forbid ANY fade/dissolve/xfade into or out of an infographic scene (never overlap text!)
    if is_infographic_scene(cur_sc) or (prev_sc is not None and is_infographic_scene(prev_sc)):
        return "cut"
    return raw_t


def subtitle_on_infographic_enabled() -> bool:
    return os.getenv("SUBTITLE_ON_INFOGRAPHIC", "true").strip().lower() not in {"0", "false", "no", "off"}


def _resolve_auto_whoosh(project_dir: Path, transition: str) -> Path | None:
    preferred = ("whoosh_fast", "whoosh_soft") if transition in {"zoomin", "smoothleft"} else ("whoosh_soft", "whoosh_fast")
    for name in preferred:
        found = resolve_audio_file(project_dir, name)
        if found:
            return found
    return resolve_audio_file(project_dir, "sfx_whoosh.mp3")


def build_sfx_filter(
    input_idx: int,
    delay_ms: int,
    sfx_vol: float,
    sfx_dur: float | None,
    label: str,
) -> str:
    """Build click-free FFmpeg SFX filter normalized to -18dB..-14dB relative to TTS voice."""
    # Map relative cue weight (0.5..1.0) into clean linear gain [0.126 (-18dB) .. 0.200 (-14dB)]
    try:
        raw_v = float(sfx_vol)
    except (TypeError, ValueError):
        raw_v = 0.70
    gain = max(0.22, min(0.42, raw_v * 0.42))
    fades: list[str] = []
    if sfx_dur is not None and math.isfinite(sfx_dur) and sfx_dur > 0.0:
        if sfx_dur > 0.06:
            fade_in, fade_out = 0.02, 0.03
            fade_out_st = max(0.02, sfx_dur - fade_out)
        else:
            fade_in = min(0.015, sfx_dur * 0.30)
            fade_out = min(0.020, sfx_dur * 0.40)
            fade_out_st = max(0.0, sfx_dur - fade_out)
        fades.append(f"afade=t=in:st=0:d={fade_in:.3f}")
        fades.append(f"afade=t=out:st={fade_out_st:.3f}:d={fade_out:.3f}")
    else:
        fades.append("afade=t=in:st=0:d=0.020")
    fade_chain = ",".join(fades)
    return f"[{input_idx}:a]{fade_chain},adelay={delay_ms}|{delay_ms},volume={gain:.3f}{label}"


def _scene_sfx(project_dir, scene, timing, skill_id: str | None = None):
    """Resolve entry and beat cues once, including legacy projects that copied a beat into sfx."""
    from sfx_catalog import normalize_sfx_for_skill

    start = timing["startSec"]
    duration = timing["endSec"] - start
    primary = str(scene.get("sfx") or "").strip()
    cues = [cue for cue in (scene.get("sfx_cues") or [])[:4] if isinstance(cue, dict)]
    names = {str(cue.get("sfx") or "").strip().lower() for cue in cues}
    if primary and primary.lower() not in names:
        cues.insert(0, {"type": "entry", "sfx": primary})
    events = []
    beat_time = None
    for cue in cues:
        name = normalize_sfx_for_skill(str(cue.get("sfx") or "").strip(), skill_id)
        kind = str(cue.get("type") or "entry").lower()
        if not name or name.lower() in {"none", "off", "silent", "silence", "null"} or kind not in {"entry", "beat"}:
            continue
        anchor = str(cue.get("anchor_word") or "").strip()
        offset = cue.get("offset_sec")
        if offset not in (None, ""):
            try:
                offset = float(offset)
            except (ValueError, TypeError):
                offset = None
        elif kind == "beat":
            offset = _speech_anchor(timing["speech_words"], anchor)
        else:
            offset = max(0.0, duration - 3.48) if name.lower() == "tension_riser_long" else 0.0
        if offset is None or not 0 <= offset < duration:
            print(f"[WARN] {timing['id']}: Thiếu mốc SFX {name} ({anchor or cue.get('offset_sec')}).", flush=True)
            timing.setdefault("missing_sfx_anchors", []).append(anchor or name)
            continue
        path = resolve_audio_file(project_dir, name)
        if not path:
            continue
        default_volume = 0.60 if kind == "beat" else 0.85 if name.lower() == "tension_riser_long" else 0.70
        try:
            volume = float(cue.get("volume", default_volume))
        except (TypeError, ValueError):
            volume = default_volume
        event = (path, start + offset, volume if math.isfinite(volume) else default_volume)
        if not any(p == path and abs(t - event[1]) < .08 for p, t, _ in events):
            events.append(event)
        if kind == "beat" and beat_time is None:
            beat_time = start + offset
    return events, beat_time


def _repair_creative(project_path, media, subtitle, lang, work_dir, timeline, voice_files, report):
    """Try one local edit in an isolated directory, reusing the original voice and unaffected clips."""
    from tempfile import TemporaryDirectory
    from creative_qa import better_candidate
    from phase2_common import safe_replace_file

    creative = report["creative"]
    changes = {row["scene_id"]: row["changes"] for row in creative["scenes"] if row["changes"]}
    if not changes:
        return
    attempt = {"before": creative["score"], "scene_ids": list(changes), "applied": False}
    creative["repair"] = attempt
    print(f"[CREATIVE QA] Thử sửa {len(changes)} cảnh, giữ nguyên lời thoại và nguồn hình.", flush=True)
    with TemporaryDirectory(dir=work_dir, prefix="creative_") as tmp:
        staged = Path(tmp)
        try:
            output = render_project(project_path, media, subtitle=subtitle, lang=lang,
                                    _repair=(staged, changes, timeline, voice_files))
            candidate = cached_json(staged / "qa_report.json")
            if "az_review" in report:
                from az_review import better_review
                if not better_review(report["az_review"], candidate.get("az_review") or {"passed": False}):
                    attempt["reason"] = "Bản sửa chưa đạt kiểm duyệt AI."
                    return
            if not candidate.get("creative") or not better_candidate(report, candidate, changes):
                attempt["reason"] = "Giữ bản đầu vì điểm hoặc kết quả kỹ thuật chưa cải thiện."
                return
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
            attempt["reason"] = f"Giữ bản đầu vì lần sửa gặp lỗi {type(exc).__name__}."
            return
        for name in ("resolved_timeline.json", "subtitles.srt", "subtitles.ass", "video_concat.mp4", "audio_mix.wav", "az_review.jpg"):
            if (staged / name).is_file():
                safe_replace_file(staged / name, work_dir / name)
        for clip in staged.glob("clip_*"):
            safe_replace_file(clip, work_dir / clip.name)
        safe_replace_file(output, work_dir / "output.pending.mp4")
        attempt.update(applied=True, changes=changes)
        candidate["creative"]["repair"] = attempt
        report.update(candidate)


def subtitle_filter(ass_path):
    escaped_ass = escape_ffmpeg_ass_path(ass_path)
    if ASSETS_FONTS_DIR.is_dir() and any(ASSETS_FONTS_DIR.glob("*.ttf")):
        return f"ass='{escaped_ass}':fontsdir='{escape_ffmpeg_ass_path(ASSETS_FONTS_DIR)}'"
    return f"ass='{escaped_ass}'"


def render_project(project_json_path: Path, validated_media: list[list[Path]] | None = None, scene_id=None, force=False, subtitle="ass", lang: str | None = None, _qa_retry: int = 0, *, preview_scene=None, preview_hook: str | None = None, preview_count=1, _repair=None, review_only=False) -> Path:
    from localization import output_paths, resolve_localized_project
    from phase2_common import atomic_json

    started = checkpoint = time.perf_counter()
    seconds = {}
    rendered, reused = [], []

    def finish_stage(name):
        nonlocal checkpoint
        now = time.perf_counter()
        seconds[name] = round(now - checkpoint, 3)
        checkpoint = now

    with open(project_json_path, "r", encoding="utf-8-sig") as f:
        raw_project = json.load(f)

    raw_scenes = raw_project.get("scenes", [])
    loc_scenes_text = (
        (((raw_project.get("localizations") or {}).get(lang) or {}).get("scenes_text") or {})
        if lang
        else {}
    )

    project_dir = project_json_path.parent
    paths_map = output_paths(project_dir, lang)
    work_dir = paths_map["work_dir"]
    project = resolve_localized_project(raw_project, lang)
    from shots import is_local
    if review_only and project.get("engine", "media") != "media":
        raise ValueError("Kiểm tra theo góc cần dự án media.")
    if is_local(project):
        for scene in project["scenes"]:
            scene["_local_2d"] = True
            if scene.get("narration") and not scene.get("voice_file") and not project.get("meta", {}).get("voice", "").startswith("vieneu:"):
                raise ValueError("Chọn giọng VieNeu trên máy hoặc nhập tệp lời thoại.")
            if scene.get("voice_file") and not resolve_audio_file(project_dir, scene["voice_file"]):
                raise ValueError("Thiếu tệp lời thoại đã chọn.")
    original_work_dir = work_dir
    previous_repair = {}
    if not _repair and not force and preview_scene is None and preview_hook is None:
        from localization import render_inputs

        cached = cached_json(paths_map["qa_report"])
        previous_repair = (cached.get("creative") or {}).get("repair") or {}
        if previous_repair.get("applied") and previous_repair.get("inputs") == render_inputs(raw_project, project_dir):
            for i, sc in enumerate(project["scenes"]):
                edits = previous_repair["changes"].get(sc.get("id", f"scene_{i+1:02d}"), {})
                sc.update({k: v for k, v in edits.items() if k in ("motion", "subtitle_y_ratio", "sfx_cues", "sfx",
                                                                  "speech_highlights", "drop_pin", "stickman_overlay")})
        else:
            previous_repair = {}
    if _repair:
        work_dir, changes, timeline, voice_files = _repair
        paths_map = {k: work_dir / v.name for k, v in paths_map.items()}
        for i, sc in enumerate(project["scenes"]):
            sc.update(changes.get(sc.get("id", f"scene_{i+1:02d}"), {}))

    ffmpeg_bin = find_binary("ffmpeg")
    ffprobe_bin = find_binary("ffprobe")
    voice_dir = work_dir
    preview_range = None
    if preview_hook is not None:
        from hook_linter import update_hook

        if not project["scenes"]:
            raise ValueError("Thiếu cảnh mở đầu.")
        first = project["scenes"][0]
        preview_scene = first.get("id") or "scene_01"
        candidate = next((item for item in raw_project.get("hook_candidates") or []
                          if isinstance(item, dict) and item.get("hook") == preview_hook), {})
        update_hook(first, preview_hook, force_subtitle=True, subtitle_text=candidate.get("subtitle_text"))
        from edit_styles import speech_anchors
        preview_words = [{"text": word, "startSec": i} for i, word in enumerate(preview_hook.split())]
        first["sfx_cues"] = [
            cue for cue in first.get("sfx_cues") or []
            if cue.get("type") != "beat" or cue.get("offset_sec") is not None
            or speech_anchors(preview_words, [cue.get("anchor_word") or ""])
        ]
        if "pause_after_ms" not in first:
            first["pause_after_ms"] = resolve_scene_pause_ms(first, next_sc=project["scenes"][1] if len(project["scenes"]) > 1 else None)
        first.pop("voice_file", None)
        raw_scenes = [first]
        loc_scenes_text = {}
        voice_dir = work_dir / "hooks" / fingerprint(preview_hook)[:16]
        voice_dir.mkdir(parents=True, exist_ok=True)
    if preview_scene is not None:
        from phase2_common import safe_name

        safe_name(preview_scene)
        all_scenes = project["scenes"]
        index = next((i for i, sc in enumerate(all_scenes) if sc.get("id", f"scene_{i+1:02d}") == preview_scene), None)
        if index is None:
            raise ValueError(f"Unknown scene: {preview_scene}")
        start, stop = index, index + 1
        media = []
        neighbors = range(1) if preview_hook is not None else range(max(0, index - 1), min(len(all_scenes), index + 2))
        if project.get("meta", {}).get("preset") == "survival":
            neighbors = range(index, min(index+preview_count,len(all_scenes)))
        for i in neighbors:
            scene = {"id": f"scene_{i+1:02d}", **all_scenes[i]}
            try:
                paths = validate_project({**project, "scenes": [scene]}, project_dir, ffprobe_bin)
            except ValueError:
                if i == index:
                    raise
                continue
            media.extend(paths)
            start, stop = min(start, i), max(stop, i + 1)
        preview_range = range(start, stop)
        work_dir = voice_dir / "preview"
        paths_map["ass"] = voice_dir / f"preview_{preview_scene}.ass"
        paths_map["srt"] = work_dir / "subtitles.srt"
        paths_map["video"] = voice_dir / f"preview_{preview_scene}.mp4"
    else:
        media = validated_media if validated_media is not None else validate_project(project, project_dir, ffprobe_bin)
    work_dir.mkdir(parents=True, exist_ok=True)
    finish_stage("media")

    # Rule 5: Spellcheck Vietnamese infographic labels & Loop-check before render
    from director_skill_router import check_loop_word_repeat
    from infographic_animator import check_infographic_spelling
    card_texts = []
    for _sc in project.get("scenes", []):
        if is_infographic_scene(_sc):
            card_texts.append(str(_sc.get("subtitle_text") or ""))
            card_texts.extend(str(x) for x in (_sc.get("card_labels") or _sc.get("infographic_texts") or []))
    for _typo in check_infographic_spelling(card_texts):
        print(f"[WARN] [SPELLCHECK] Infographic typo '{_typo['found']}' -> gợi ý '{_typo['suggestion']}'", flush=True)
    _sc_all = project.get("scenes", [])
    if len(_sc_all) >= 2 and project.get('meta', {}).get('preset') != 'survival':
        for _li in check_loop_word_repeat(_sc_all[0].get("narration"), _sc_all[-1].get("narration")):
            print(f"[WARN] [LOOP_CHECK] {_li}", flush=True)

    width, height = resolve_project_dimensions(project)
    audio_cfg = project.get("audio", {})
    try:
        bgm_db = float(audio_cfg.get("bgm_volume_db", -19))
    except (TypeError, ValueError):
        bgm_db = -19.0
    bgm_db = max(-40.0, min(-6.0, bgm_db))
    # Measure the music before fades or added silence, then apply the project's level.
    bgm_rel_db = max(-18.0, min(6.0, bgm_db + 16.0))
    bgm_vol_filter = f"loudnorm=I=-16:TP=-1.5:LRA=11,volume={bgm_rel_db:.1f}dB"

    scenes_meta: list[dict[str, Any]] = []
    from audio_pipeline import resolve_timeline
    from quality_check import assess
    from camera_motion import encode
    if not _repair:
        timeline, voice_files = resolve_timeline(project, voice_dir, ffmpeg_bin, ffprobe_bin, FPS,
                                                 preview_range=preview_range, save_timeline=not is_local(project))
        if project.get("meta",{}).get("preset") == "survival" and preview_range is None:
            from survival import fit_duration
            fit_duration(project,timeline,voice_files,ffmpeg_bin)
            timeline["survival"] = True
        from shots import plan_actions
        for scene, timing in zip(project["scenes"][start:stop] if preview_range else project["scenes"], timeline["scenes"]):
            if project.get("meta", {}).get("preset") != "survival":
                plan_actions(scene, timing)
        if preview_range is None:
            from copy import deepcopy
            from scene_unit_qa import verify_and_heal_scene_unit

            p_scenes = project.get("scenes") or []
            t_scenes = timeline.get("scenes") or []
            for _idx, (_sc, _tm) in enumerate(zip(p_scenes, t_scenes)):
                _nxt = p_scenes[_idx + 1] if _idx + 1 < len(p_scenes) else None
                if project.get('meta', {}).get('preset') == 'survival':
                    continue
                _res = verify_and_heal_scene_unit(_sc, _tm, is_first=(_idx == 0), next_scene=_nxt)
                if _res["healed"]:
                    print(f"[SCENE_QA] {_sc.get('id', f'scene_{_idx+1:02d}')}: auto-healed {', '.join(_res['actions'])}", flush=True)
            base_timeline = deepcopy(timeline)
    finish_stage("voice")
    if preview_range is None and (is_local(project) or review_only or any(s.get("shots") for s in project["scenes"])):
        from scene_unit_qa import preflight_2d
        issues = preflight_2d(project, media, timeline)
        finish_stage("preflight")
        errors = [item for item in issues if item["severity"] == "error"]
        if review_only and errors:
            review_path = work_dir / "review.json"
            atomic_json(review_path, {"issues": issues, "fps": FPS, "seconds": seconds})
            return review_path
        if errors:
            raise ValueError("\n".join(f"{item['scene_id']} / {item['shot_id'] or 'cảnh'} · {item['message']}" for item in errors))
        timeline["preflight"] = issues
        if is_local(project) and not review_only and not force and not _qa_retry and not _repair and not scene_id:
            from localization import render_inputs
            previous = cached_json(paths_map["qa_report"])
            output = paths_map["video"]
            inputs = raw_project.get("localizations", {}).get(lang, {}).get("outputs", {})
            saved = previous.get("production", {})
            ai = (previous.get("az_review") or {}).get("ai", {})
            model = os.getenv("STUDIO_VISION_MODEL", "").strip()
            needs_review = project.get("pipeline", {}).get("locked_2d") and (
                not previous.get("az_review") or (model and ai.get("model") != model)
            )
            if (previous.get("status") == "passed" and previous.get("content_check") == "compared"
                    and not needs_review
                    and output.is_file()
                    and saved.get("subtitle") == subtitle
                    and saved.get("voices") == [media_signature(path) for path in voice_files]
                    and inputs.get("render_inputs") == render_inputs(raw_project, project_dir)
                    and previous.get("video_sha256") == media_signature(output)):
                print("[CACHE] MP4 đã kiểm tra, dùng lại bản xuất.", flush=True)
                return output
    if preview_range is not None:
        project = {**project, "scenes": all_scenes[start:stop]}
        raw_scenes = raw_scenes[start:stop]
        if any(sc.get("phase") == "twist" for sc in all_scenes[:start]):
            audio_cfg = {**audio_cfg, "bgm_intro": audio_cfg.get("bgm_twist", "bgm/emotional_warm.mp3")}
    warning_seconds = float(project.get("pipeline", {}).get("i2v", {}).get("max_extension_seconds", 2.5))
    if scene_id and scene_id not in {s["id"] for s in timeline["scenes"]}:
        raise ValueError(f"Unknown scene: {scene_id}")
    if force and scene_id:
        index = next(i for i,s in enumerate(timeline["scenes"]) if s["id"] == scene_id)
        (work_dir / f"clip_{index:02d}.json").unlink(missing_ok=True)
    video_clips: list[tuple[Path, float, str, float]] = []
    sfx_events: list[tuple[Path, float, float]] = []
    comedy_silence_windows: list[tuple[float, float]] = []

    twist_start_sec: float | None = None

    for idx, sc in enumerate(project.get("scenes", [])):
        timing = timeline["scenes"][idx]
        scene_id = timing["id"]
        if project.get('meta', {}).get('preset') == 'survival':
            from survival import check_pause
            check_pause(project_dir)
            print(f"[PROGRESS] {50+idx*40//len(timeline['scenes'])}% Dựng chương {sc['chapter']} · {scene_id}", flush=True)
        if str(project.get("style_ref") or "").strip().lower() == "stickman_2d_on_3d":
            from card_animator_2d import validate_scene_card_binding
            validate_scene_card_binding(sc, strict=False)
        current_sec = timing["start_frame"] / FPS
        if project.get("pipeline", {}).get("locked_2d"):
            count = len(timeline["scenes"])
            pct = 35 + round(50*idx/count)
            print(f"[PROGRESS] {pct}% Đang dựng {scene_id} · {idx+1}/{count}", flush=True)
        phase = sc.get("phase", "tension")
        motion = sc.get("visual", {}).get("motion", sc.get("motion", "zoom_in"))

        if phase == "twist" and twist_start_sec is None:
            twist_start_sec = current_sec

        actual_dur = (timing["end_frame"] - timing["start_frame"]) / FPS
        global_words = timing["word_timestamps"]

        from director_skill_router import (
            direct_scene,
            has_explicit_director_skill,
            normalize_layout_type,
            resolve_active_skill,
            scene_needs_retro_scanlines,
        )
        from stickman_compositor import has_valid_whiteboard_content

        active_skill = resolve_active_skill(project, sc)
        direction = direct_scene(sc, timing["speech_words"], timing["end_frame"] - timing["start_frame"], FPS)
        if motion == "zoom_in" and not sc.get("visual", {}).get("motion") and not sc.get("calm_story"):
            if direction["kind"] == "reveal" and direction["marks"] and timeline["pacing"] != "storytelling":
                motion = "punch_in"
            elif direction["kind"] in ("question", "hold") or timeline["pacing"] == "storytelling":
                motion = "slow_zoom_in"
        timing["direction"] = {**direction, "motion": motion}
        active_style_name = str(active_skill.get("id") or "skill_whiteboard_explainer")
        cur_layout_type = normalize_layout_type(sc.get("layout_type"))
        timing["layout_type"] = cur_layout_type
        timing["location_id"] = str(sc.get("location_id") or sc.get("location_key") or "").strip()
        if cur_layout_type == "whiteboard_side" and not has_valid_whiteboard_content(sc):
            print(f"[WARN] {scene_id}: whiteboard_side thiếu nội dung (< 2 mục) -> fallback sang standard", flush=True)
            cur_layout_type = "standard"
            timing["empty_whiteboard_fallback"] = True
        else:
            for wb_k in ("board_diagram", "diagram_steps", "board_bullets", "whiteboard_items", "board_hide_bullets"):
                if wb_k in sc:
                    timing[wb_k] = sc[wb_k]
        cur_scanlines = scene_needs_retro_scanlines(project, sc, phase)
        clip_mp4 = work_dir / f"clip_{idx:02d}.mp4"
        scenes_list = project.get("scenes", [])
        is_last = idx == len(scenes_list) - 1
        next_skill = resolve_active_skill(project, scenes_list[idx + 1]) if not is_last else active_skill
        next_default_trans = (
            str(next_skill.get("default_transition") or "cut")
            if (not is_last and has_explicit_director_skill(project, scenes_list[idx + 1]))
            else "cut"
        )
        next_trans = resolve_scene_transition(sc, scenes_list[idx + 1], default_transition=next_default_trans) if not is_last else "cut"
        next_xfade_dur = _xfade_duration_sec(FPS, float(next_skill.get("xfade_duration") or _XFADE_TARGET_SEC))
        needs_xfade_tail = (not is_last) and (next_trans not in {"cut", "none", "hard_cut"})
        clip_dur = (actual_dur + next_xfade_dur) if needs_xfade_tail else actual_dur

        paths = media[idx]
        timing["still_source"] = len(paths) == 1 and paths[0].suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
        shots = sc.get("shots") if paths and paths[0].suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} else None
        if shots and len(paths) != len(shots):
            raise ValueError(f"{scene_id}: số ảnh và số góc không khớp.")
        if len(paths) > 1 or shots:
            timing["sub_image_frames"] = _sub_image_frames(timing, len(paths), round(clip_dur * FPS), shots)
        if shots:
            timing["shot_ids"] = [shot["id"] for shot in shots]
            timing["short_shots"] = [s["id"] for s, n in zip(shots, timing["sub_image_frames"]) if n < round(.8 * FPS)]
            if timing.get("missing_shot_phrases"):
                print(f"[WARN] {scene_id}: không tìm thấy cụm lời tại {timing['missing_shot_phrases']}", flush=True)
        layer_sigs = []
        for path in paths:
            if path.suffix.lower() not in {".mp4", ".mov", ".webm"}:
                bg_p = path.with_name(f"{path.stem}_bg.png")
                fg_p = path.with_name(f"{path.stem}_fg.png")
                if bg_p.is_file() and fg_p.is_file():
                    layer_sigs.extend([media_signature(bg_p), media_signature(fg_p)])
        clip_manifest = work_dir / f"clip_{idx:02d}.json"
        vis_cfg = sc.get("visual") if isinstance(sc.get("visual"), dict) else {}
        craft_sig = [
            active_style_name,
            active_skill.get("ffmpeg_color_vfx") or "",
            active_skill.get("vignette") or "",
            bool(active_skill.get("use_paper_stop_motion")),
            cur_layout_type,
            cur_scanlines,
            sc.get("split_labels") or [],
            sc.get("board_title") or "",
            sc.get("board_bullets") or [],
            sc.get("whiteboard_items") or [],
            sc.get("board_diagram") or [],
            sc.get("diagram_steps") or [],
            sc.get("board_theme") or "",
            bool(sc.get("board_hide_bullets")),
            bool(sc.get("split_animate")),
            bool(sc.get("desk_scan_effect")),
            sc.get("key_xy_ratio") or [],
            sc.get("comedy_silence_offset_sec"),
            sc.get("scene_style") or "",
            sc.get("stickman_overlay") if sc.get("stickman_overlay") is not None else "",
            sc.get("shot_type") or "",
            sc.get("camera_angle") or "",
            sc.get("disable_virtual_subshots"),
            sc.get("calm_story"),
            timing["direction"],
            sc.get("ground_level_ratio"),
            sc.get("scene_mood_light") or "",
            sc.get("reaction_icon") or "",
            sc.get("diagram_type") or "",
            sc.get("infographic_anim") or "",
            sc.get("diagram_items") or [],
            sc.get("counter_badge") or {},
            bool(sc.get("flash_in")),
            resolve_subtitle_y_ratio(sc),
            sc.get("card_template") or "",
            sc.get("overlay_labels") or [],
            sc.get("chapter_card") or {},
            sc.get("survival_hud") or {},
            width,
            height,
            vis_cfg.get("clip_trim_start") or 0,
            vis_cfg.get("clip_trim_end"),
            vis_cfg.get("motion") or "",
            bool(vis_cfg.get("apply_motion")),
            [(round(w.get("startSec", 0) - (current_sec if sc.get("survival_state") else 0), 2), w.get("text", "")) for w in (global_words or [])[:12]],
        ]
        if project.get('meta', {}).get('preset') == 'survival':
            craft_sig.extend(["survival-v5", sc.get('event'), sc.get('action'), sc.get('active_speaker_id')])
        if sc.get("drop_pin") or sc.get("speech_highlights"):
            craft_sig.extend([sc.get("drop_pin"), sc.get("speech_highlights")])
        if sc.get("stickman_overlay") or "active_speaker_id" in sc or (layer_sigs and sc.get("character_ids")):
            from stickman_compositor import actor_cache_key

            craft_sig.extend(actor_cache_key(project, sc))
            if layer_sigs:
                craft_sig.extend(["speech-v3", media_signature(voice_files[idx]),
                                  timing["speech_words"], sc.get("highlight_words")])
        if len(paths) > 1:
            craft_sig.extend([timing["sub_image_frames"], timing["speech_words"]])
        if shots:
            craft_sig.extend(["shots-v2", shots, project.get("stickman_cast"), media_signature(voice_files[idx]),
                              sc.get("action_tracks")])
            craft_sig.extend(media_signature(path.with_name(shot["slide"]["image"]))
                             for path, shot in zip(paths, shots) if "slide" in shot)
        if motion == "punch_in" and sc.get("highlight_words"):
            craft_sig.extend([sc["highlight_words"], timing["speech_words"]])
        clip_key = None
        if preview_range is None:
            clip_key = fingerprint(["clip-v17", [media_signature(path) for path in paths], layer_sigs, craft_sig, clip_dur, motion, phase, width, height, FPS, warning_seconds])
        if _repair and scene_id not in changes:
            clip_mp4 = original_work_dir / clip_mp4.name
            clip_manifest = original_work_dir / clip_manifest.name
        clip_cache = cached_json(clip_manifest)
        if clip_key and clip_cache.get("key") == clip_key and clip_mp4.is_file() and clip_cache.get("sha256") == media_signature(clip_mp4):
            if shots:
                reused.extend(f"{scene_id}/{s['id']}" for s in shots)
            elif len(paths) > 1:
                reused.extend(f"{scene_id}/{i}" for i in range(len(paths)))
            else:
                reused.append(scene_id)
            print(f"[CACHE] {scene_id}: video", flush=True)
        else:
            if _repair and scene_id not in changes:
                raise RuntimeError("Cache cảnh gốc đã thay đổi.")
            clip_manifest.unlink(missing_ok=True)
            print(f"[RENDER] {scene_id}: video", flush=True)
            if len(paths) == 0:
                rendered.append(scene_id)
                build_scene_clip(ffmpeg_bin, None, clip_mp4, clip_dur, motion, phase, warning_seconds,
                                 scene=sc, project=project, word_timestamps=global_words,
                                 speech_words=timing["speech_words"], voice_path=voice_files[idx],
                                 width=width, height=height)
            elif len(paths) == 1 and not shots:
                rendered.append(scene_id)
                build_scene_clip(ffmpeg_bin, paths[0], clip_mp4, clip_dur, motion, phase, warning_seconds,
                                 scene=sc, project=project, word_timestamps=global_words,
                                 speech_words=timing["speech_words"], voice_path=voice_files[idx],
                                 width=width, height=height)
            else:
                sub_clips = []
                offset = 0
                for sub_index, (path, frames) in enumerate(zip(paths, timing["sub_image_frames"])):
                    sub_mp4 = work_dir / f"clip_{idx:02d}_sub_{sub_index}.mp4"
                    local_words = [
                        {**word, "startSec": word["startSec"] - offset / FPS, "endSec": word["endSec"] - offset / FPS}
                        for word in timing["speech_words"] if offset <= round(word["startSec"] * FPS) < offset + frames
                    ]
                    local_motion = motion
                    if motion == "punch_in" and not any(offset <= f < offset + frames for f in direction["marks"] or [0]):
                        local_motion = "slow_zoom_in"
                    shot_scene = sc
                    shot_key = None
                    if shots:
                        from shots import effective_scene
                        shot = shots[sub_index]
                        shot_scene = effective_scene(sc, shot, offset)
                        local_motion = shot.get("motion", local_motion)
                        local_words = [
                            {**word, "startSec": max(0, word["startSec"] - offset / FPS),
                             "endSec": min(frames / FPS, word["endSec"] - offset / FPS)}
                            for word in timing["speech_words"]
                            if word["endSec"] * FPS > offset and word["startSec"] * FPS < offset + frames
                        ]
                        from phase2_common import safe_name
                        sub_mp4 = work_dir / f"shot_{safe_name(scene_id)}_{shot['id']}.mp4"
                        layer_sig = media_signature(path.with_name(shot["slide"]["image"])) if "slide" in shot else None
                        shot_inputs = shot_scene
                        if shot_scene.get("action_tracks"):
                            from stage_2d import shot_action_signature
                            shot_inputs = {**shot_scene, "action_tracks": shot_action_signature(
                                shot_scene["action_tracks"], offset / FPS, (offset + frames) / FPS,
                                show_table_prop=bool(shot_scene.get("anchors", {}).get("cup")))}
                        shot_key = fingerprint(["shot-v2", shot_inputs, local_words, frames, local_motion,
                                                width, height, FPS, media_signature(path), layer_sig,
                                                media_signature(voice_files[idx]), project.get("stickman_cast"),
                                                project.get("style_ref"), project.get("director_skill")])
                        saved = cached_json(sub_mp4.with_suffix(".json"))
                        if not force and saved.get("key") == shot_key and sub_mp4.is_file() and saved.get("sha256") == media_signature(sub_mp4):
                            reused.append(f"{scene_id}/{shot['id']}")
                            print(f"[CACHE] {scene_id}/{shot['id']}: video", flush=True)
                            offset += frames
                            sub_clips.append(sub_mp4)
                            continue
                    rendered.append(f"{scene_id}/{shot['id']}" if shots else f"{scene_id}/{sub_index}")
                    build_scene_clip(ffmpeg_bin, path, sub_mp4, frames / FPS, local_motion, phase, warning_seconds,
                                     scene=shot_scene, project=project, word_timestamps=local_words, speech_words=local_words,
                                     voice_path=voice_files[idx], voice_offset=offset / FPS, width=width, height=height)
                    if shot_key:
                        write_json(sub_mp4.with_suffix(".json"), {"key": shot_key, "sha256": media_signature(sub_mp4)})
                    offset += frames
                    sub_clips.append(sub_mp4)
                sub_list = work_dir / f"sub_concat_{idx:02d}.txt"
                sub_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in sub_clips) + "\n", encoding="utf-8")
                run_cmd([ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", str(sub_list), "-c", "copy", str(clip_mp4)], desc=f"concat sub_images {scene_id}")
            if clip_key:
                write_json(clip_manifest, {"key": clip_key, "sha256": media_signature(clip_mp4)})
        duration_files = [clip_mp4] if len(paths) == 1 else [clip_mp4.parent / f"clip_{idx:02d}_sub_{i}.mp4" for i in range(len(paths))]
        timing["duration_matching"] = [cached_json(clip.with_suffix(".duration.json"))
                                       for clip, path in zip(duration_files, paths) if path.suffix.lower() in {".mp4", ".mov", ".webm"}]

        prev_sc = scenes_list[idx - 1] if idx > 0 else None
        cur_default_trans = (
            str(active_skill.get("default_transition") or "cut")
            if has_explicit_director_skill(project, sc)
            else "cut"
        )
        transition = resolve_scene_transition(prev_sc, sc, default_transition=cur_default_trans)
        timing["transition"] = transition
        cur_xfade_dur = _xfade_duration_sec(FPS, float(active_skill.get("xfade_duration") or _XFADE_TARGET_SEC))
        video_clips.append((clip_mp4, actual_dur, transition, cur_xfade_dur))

        raw_sfx_val = str(sc.get("sfx") or "").strip()
        events, cue_anchor_sec = _scene_sfx(project_dir, sc, timing, skill_id=active_style_name)
        if idx > 0 and transition not in {"cut", "none", "hard_cut"} and raw_sfx_val.lower() != "none" and not any("whoosh" in p.name.lower() for p, _, _ in events):
            whoosh_file = _resolve_auto_whoosh(project_dir, transition)
            if whoosh_file:
                whoosh_start = max(0.0, timing["start_frame"] / FPS - 0.08)
                events.append((whoosh_file, whoosh_start, _AUTO_WHOOSH_VOL))
            else:
                print(f"[WARN] {scene_id}: auto-whoosh SFX missing in assets/audio/sfx_cc0/; skipping", flush=True)
        if not raw_sfx_val and not (sc.get("sfx_cues") or []) and sc.get("auto_foley_sfx") is not False:
            from sfx_catalog import foley_anchor, infer_auto_foley_sfx, normalize_sfx_for_skill

            auto_cue = infer_auto_foley_sfx(sc)
            if auto_cue:
                af_file = resolve_audio_file(project_dir, normalize_sfx_for_skill(auto_cue, active_style_name))
                if af_file:
                    foley_time = foley_anchor(auto_cue, timing["speech_words"])
                    if foley_time is None:
                        foley_time = direction["marks"][0] / FPS if direction["marks"] else min(.35, actual_dur * .25)
                    events.append((af_file, current_sec + min(foley_time, actual_dur - 1 / FPS), .48))
        sfx_events.extend(events)
        timing["sfx_events"] = [{"file": path.name, "startSec": at} for path, at, _ in events]

        # Hook dynamic entry SFX (shock_hit at 00:00.0) if not already scheduled
        if idx == 0 and (str(sc.get("beat") or sc.get("phase") or "").strip().lower() == "hook"):
            if not any(at <= 0.10 and ("shock" in p.name.lower() or "impact" in p.name.lower() or "hit" in p.name.lower()) for p, at, _ in events):
                entry_sfx_name = str(sc.get("entry_sfx") or "shock_hit").strip().lower()
                entry_file = resolve_audio_file(project_dir, f"sfx_cc0/{entry_sfx_name}.wav") or resolve_audio_file(project_dir, "sfx_cc0/shock_hit.wav")
                if entry_file:
                    events.append((entry_file, 0.0, 0.85))
        # True comedy_silence wiring: dip BGM to -60 dB for exact 0.40s vacuum on punchline anchor + comic_cut SFX
        sc_pause_ms = int(sc.get("pause_after_ms") or 0)
        if str(sc.get("bgm_mode") or "").strip().lower() == "comedy_silence" or raw_sfx_val.lower() == "comic_cut":
            raw_cs_off = sc.get("comedy_silence_offset_sec")
            cs_anchor_word = str(sc.get("comedy_silence_anchor_word") or sc.get("twist_anchor_word") or "").strip()
            word_cs_off = _speech_anchor(timing["speech_words"], cs_anchor_word) if cs_anchor_word else None
            if raw_cs_off is not None and raw_cs_off != "":
                cs = max(current_sec, current_sec + float(raw_cs_off))
            elif word_cs_off is not None:
                cs = max(current_sec, min(current_sec + actual_dur - 0.15, current_sec + word_cs_off - 0.08))
            elif cue_anchor_sec is not None:
                cs = max(current_sec, min(current_sec + actual_dur - 0.15, cue_anchor_sec))
            else:
                cs = max(current_sec, current_sec + actual_dur - 0.40)
            comedy_silence_windows.append((cs, cs + 0.40))
            if not any("comic_cut" in p.name.lower() for p, _, _ in events):
                cc_file = resolve_audio_file(project_dir, "sfx_cc0/comic_cut.wav")
                if cc_file:
                    events.append((cc_file, max(0.0, cs - 0.02), 0.85))

        # By default Google Flow / Veo clip audio is stripped (-an in duration_matcher).
        # Only mix it back at low volume if explicitly opted in via keep_clip_audio: true.
        if sc.get("keep_clip_audio") is True and len(paths) == 1 and paths[0].suffix.lower() in {".mp4", ".mov", ".webm"}:
            try:
                probe_stream(ffprobe_bin, paths[0], "a")
                sfx_events.append((paths[0], current_sec, 0.35))
            except Exception:
                pass

        raw_sc_orig = raw_scenes[idx] if idx < len(raw_scenes) else {}
        loc_entry = loc_scenes_text.get(scene_id) if isinstance(loc_scenes_text, dict) else None
        captions = _subtitle_scene_meta(sc, timing, active_skill, raw_sc_orig, loc_entry)
        if height > width and (is_local(project) or sc.get("lock_subtitle_axis")):
            from stickman_layout import SUBTITLE_FIXED_Y_RATIO
            captions["subtitle_y_ratio"] = SUBTITLE_FIXED_Y_RATIO
        elif shots and height > width:
            from shots import effective_scene
            from stickman_preview import has_caption_risk
            views = [effective_scene(sc, shot, 0) for shot in shots if shot.get("layered")]
            if sc.get("subtitle_y_ratio") is None:
                from stickman_layout import SUBTITLE_FIXED_Y_RATIO
                captions["subtitle_y_ratio"] = SUBTITLE_FIXED_Y_RATIO
            for view in views:
                if has_caption_risk(project, view, captions):
                    timing["caption_face_risk"] = True
        if shots and not captions["suppress_subtitle"]:
            off_s = timing["start_frame"] / FPS
            sup_wins = []
            for shot_i, (shot, n_fr) in enumerate(zip(shots, timing.get("sub_image_frames") or [])):
                dur_s = n_fr / FPS
                if shot.get("suppress_subtitle"):
                    sup_wins.append((off_s, off_s + dur_s))
                off_s += dur_s
            if sup_wins:
                captions["suppress_subtitle_windows"] = sup_wins
        captions["is_last_scene"] = (idx == len(scenes_list) - 1)
        scenes_meta.append(captions)
        if (subtitle == "ass" and layer_sigs and sc.get("stickman_overlay")
                and project.get("render_mode") != "integrated_ai" and cur_layout_type == "standard"
                and height >= width):
            from stickman_preview import has_caption_risk

            if has_caption_risk(project, sc, captions):
                timing["caption_face_risk"] = True

    finish_stage("shots")
    if review_only:
        from scene_unit_qa import review_frames
        review_path = work_dir / "review.json"
        rows = review_frames(project, timeline, [item[0] for item in video_clips], scenes_meta, work_dir, ffmpeg_bin)
        finish_stage("samples")
        atomic_json(review_path, {"issues": issues, "fps": FPS, "seconds": seconds,
                                  "scenes": rows, "rendered": rendered, "reused": reused})
        return review_path
    total_dur = timeline["total_frames"] / FPS
    # 1. Concatenate voiceovers + normalize speech.
    voice_full = work_dir / "voice_full.mp3"
    durations = None
    if project.get("meta", {}).get("preset") == "survival":
        durations = [(s["end_frame"]-s["start_frame"])/FPS for s in timeline["scenes"]]
    concatenate_voice(ffmpeg_bin, voice_files, work_dir, voice_full,
                      any(sc.get("narration", "").strip() for sc in project["scenes"]), durations=durations)

    # 2. Join scene video clips (lossless concat demuxer for all hard-cut clips, filter_complex otherwise)
    video_no_subs = work_dir / "video_concat.mp4"
    def _concat_filter_complex() -> None:
        vf_inputs: list[str] = []
        for p, _, _, _ in video_clips:
            vf_inputs += ["-i", str(p)]
        if all(t in {"cut", "none", "hard_cut"} for _, _, t, _ in video_clips[1:]):
            concat_in = "".join(f"[{i}:v]" for i in range(len(video_clips)))
            xf_parts = [f"{concat_in}concat=n={len(video_clips)}:v=1:a=0[vout]"]
        else:
            xf_parts = [f"[0:v]fps={FPS},settb=AVTB,setsar=1[vn0]"]
            offset = video_clips[0][1]
            prev_lbl = "[vn0]"
            for i in range(1, len(video_clips)):
                cur_lbl = f"[vn{i}]"
                xf_parts.append(f"[{i}:v]fps={FPS},settb=AVTB,setsar=1{cur_lbl}")
                out_lbl = "[vout]" if i == len(video_clips) - 1 else f"[vx{i}]"
                trans = video_clips[i][2]
                xf_dur_i = video_clips[i][3]
                if trans in {"cut", "none", "hard_cut"}:
                    xf_parts.append(f"{prev_lbl}{cur_lbl}concat=n=2:v=1:a=0,settb=AVTB{out_lbl}")
                else:
                    xf_parts.append(
                        f"{prev_lbl}{cur_lbl}xfade=transition={trans}:duration={xf_dur_i:.9f}:offset={offset:.9f},settb=AVTB{out_lbl}"
                    )
                prev_lbl = out_lbl
                offset += video_clips[i][1]
        encode(ffmpeg_bin, [*vf_inputs, "-filter_complex", ";".join(xf_parts), "-map", "[vout]",
                            "-frames:v", str(timeline["total_frames"]), "-pix_fmt", "yuv420p"], video_no_subs)

    if len(video_clips) == 1:
        shutil.copy2(video_clips[0][0], video_no_subs)
    elif all(t in {"cut", "none", "hard_cut"} for _, _, t, _ in video_clips[1:]):
        concat_txt = work_dir / "video_concat_list.txt"
        concat_txt.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p, _, _, _ in video_clips) + "\n",
            encoding="utf-8",
        )
        try:
            run_cmd(
                [ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(video_no_subs)],
                desc="concat demuxer video_clips",
            )
        except RuntimeError:
            print("[WARN] Lossless concat failed; falling back to filter_complex encode.", flush=True)
            _concat_filter_complex()
    else:
        _concat_filter_complex()

    # 3. Generate ASS & SRT subtitles
    ass_path = paths_map["ass"]
    srt_path = paths_map["srt"]
    overflow = generate_ass_subtitles(scenes_meta, ass_path, width=width, height=height)
    timeline["subtitle_overflow"] = overflow if subtitle == "ass" else []
    timeline["twist_start_sec"] = twist_start_sec
    timeline["comedy_silence_windows"] = [[round(a, 3), round(b, 3)] for a, b in comedy_silence_windows]
    if any(sc.get("narration") for sc in project["scenes"]):
        timeline["target_lufs"] = -14
    write_json(work_dir / "resolved_timeline.json", timeline)
    if preview_range is None and not _repair:
        export_youtube_chapters(project.get("scenes", []), timeline, project_dir / "chapters.txt")
    generate_srt_subtitles(scenes_meta, srt_path)

    # 4. Mix Audio (Voiceover + BGM Intro -> Fade -> BGM Twist + Ducking + Comedy Silence + SFX; no end fade for seamless Shorts loop)
    bgm_intro = resolve_audio_file(project_dir, audio_cfg.get("bgm_intro", "bgm/upbeat_quirky.mp3")) or resolve_audio_file(project_dir, "bgm_intro.mp3")
    bgm_twist = resolve_audio_file(project_dir, audio_cfg.get("bgm_twist", "bgm/emotional_warm.mp3")) or resolve_audio_file(project_dir, "bgm_twist.mp3")
    if "bgm_intro" in audio_cfg and not audio_cfg["bgm_intro"]:
        bgm_intro = None
    if "bgm_twist" in audio_cfg and not audio_cfg["bgm_twist"]:
        bgm_twist = None

    audio_inputs = ["-i", str(voice_full)]
    filter_parts = ["[0:a]asplit=2[vo_main][vo_sc]"]
    bgm_layers: list[str] = []
    idx_counter = 1

    raw_bgm_segments = audio_cfg.get("bgm_segments")
    resolved_bgm_segs: list[tuple[Path, float]] = []
    if isinstance(raw_bgm_segments, list) and raw_bgm_segments:
        sec_by_scene = {s["id"]: float(s["start_frame"]) / FPS for s in timeline["scenes"]}
        for seg in raw_bgm_segments:
            if not isinstance(seg, dict) or not seg.get("track"):
                continue
            seg_path = resolve_audio_file(project_dir, str(seg["track"]))
            if not seg_path:
                continue
            if seg.get("start_scene") and str(seg["start_scene"]) in sec_by_scene:
                st_sec = sec_by_scene[str(seg["start_scene"])]
            else:
                try:
                    st_sec = max(0.0, float(seg.get("start_sec") or 0.0))
                except (TypeError, ValueError):
                    st_sec = 0.0
            if st_sec < total_dur:
                resolved_bgm_segs.append((seg_path, st_sec))
        resolved_bgm_segs.sort(key=lambda pair: pair[1])

    if resolved_bgm_segs:
        fade_in = 0.0
        for si, (seg_path, st_sec) in enumerate(resolved_bgm_segs):
            nxt_sec = resolved_bgm_segs[si + 1][1] if si + 1 < len(resolved_bgm_segs) else total_dur
            fade_out = min(1.0, (nxt_sec - st_sec) / 2, total_dur - nxt_sec)
            seg_dur = nxt_sec - st_sec + fade_out
            if seg_dur <= 0:
                continue
            delay_ms = int(round(st_sec * 1000))
            fades = []
            if fade_in:
                fades.append(f"afade=t=in:st=0:d={fade_in}")
            if fade_out:
                fades.append(f"afade=t=out:st={nxt_sec - st_sec:.3f}:d={fade_out}")
            fade_in = fade_out
            fade_clause = ("," + ",".join(fades)) if fades else ""
            delay_clause = f",adelay={delay_ms}|{delay_ms}" if delay_ms > 0 else ""
            audio_inputs += ["-stream_loop", "-1", "-i", str(seg_path)]
            lbl = f"[bgm_s{si}]"
            filter_parts.append(
                f"[{idx_counter}:a]atrim=0:{seg_dur:.3f},asetpts=PTS-STARTPTS"
                f",{bgm_vol_filter}{fade_clause}{delay_clause}{lbl}"
            )
            bgm_layers.append(lbl)
            idx_counter += 1
    elif bgm_intro and bgm_twist and twist_start_sec is not None and twist_start_sec > 0:
        fade_d = min(1.0, total_dur - twist_start_sec)
        intro_end = min(total_dur, twist_start_sec + fade_d)
        fade_start = max(0.0, twist_start_sec)
        delay_ms = int(round(twist_start_sec * 1000))

        audio_inputs += ["-stream_loop", "-1", "-i", str(bgm_intro)]
        filter_parts.append(
            f"[{idx_counter}:a]atrim=0:{intro_end:.3f},asetpts=PTS-STARTPTS,"
            f"{bgm_vol_filter},afade=t=out:st={fade_start:.3f}:d={fade_d}[bgm_i]"
        )
        bgm_layers.append("[bgm_i]")
        idx_counter += 1

        audio_inputs += ["-stream_loop", "-1", "-i", str(bgm_twist)]
        twist_len = total_dur - twist_start_sec
        filter_parts.append(
            f"[{idx_counter}:a]atrim=0:{twist_len:.3f},asetpts=PTS-STARTPTS,"
            f"{bgm_vol_filter},afade=t=in:st=0:d={fade_d},adelay={delay_ms}|{delay_ms}[bgm_t]"
        )
        bgm_layers.append("[bgm_t]")
        idx_counter += 1
    elif bgm_intro or (bgm_twist and twist_start_sec is not None):
        if not bgm_intro:
            bgm_intro = bgm_twist
            delay_ms = round(twist_start_sec * 1000)
        else:
            delay_ms = 0
        if twist_start_sec == 0 and bgm_twist:
            bgm_intro = bgm_twist
        audio_inputs += ["-stream_loop", "-1", "-i", str(bgm_intro)]
        filter_parts.append(
            f"[{idx_counter}:a]atrim=0:{total_dur - delay_ms / 1000:.3f},asetpts=PTS-STARTPTS,{bgm_vol_filter},adelay={delay_ms}:all=1[bgm_i]"
        )
        bgm_layers.append("[bgm_i]")
        idx_counter += 1

    mix_inputs = ["[vo_main]"]
    last_scene_cfg = project["scenes"][-1] if project.get("scenes") else {}
    non_loop_bgm_fade = (not is_loop_ending_scene(last_scene_cfg)) and total_dur > 0.6
    if preview_range is not None and stop < len(all_scenes):
        non_loop_bgm_fade = False
    if bgm_layers:
        if len(bgm_layers) >= 2:
            filter_parts.append(f"{''.join(bgm_layers)}amix=inputs={len(bgm_layers)}:duration=longest:normalize=0[bgm_raw_pre]")
        else:
            filter_parts.append(f"{bgm_layers[0]}anull[bgm_raw_pre]")
        if non_loop_bgm_fade:
            filter_parts.append(f"[bgm_raw_pre]afade=t=out:st={max(0.0, total_dur - 0.45):.3f}:d=0.45[bgm_raw]")
        else:
            filter_parts.append("[bgm_raw_pre]anull[bgm_raw]")
            # Seamless loop tail: attach a light whoosh_fast at the last 150ms for smooth wrap to 00:00.
            if is_loop_ending_scene(last_scene_cfg) and total_dur > 0.35:
                tail_whoosh = resolve_audio_file(project_dir, "sfx_cc0/whoosh_fast.wav")
                if tail_whoosh and not any(p.name == tail_whoosh.name and abs(at - (total_dur - 0.15)) < 0.25 for p, at, _ in sfx_events):
                    sfx_events.append((tail_whoosh, max(0.0, total_dur - 0.15), 0.70))
        for sc, timing in zip(project["scenes"], timeline["scenes"]):
            if sc.get("bgm_mode") == "build_tension":
                start, end = timing["startSec"], timing["endSec"]
                gain = f"1+0.18*max(0,min(1,min((t-{start:.3f})/{end-start:.3f},({end:.3f}-t)/0.15)))"
                filter_parts.append(f"[bgm_raw]volume='{gain}':eval=frame[bgm_raw]")
        # Keep the voice intelligible on short syllables, with a slower recovery between phrases.
        filter_parts.append(
            "[bgm_raw][vo_sc]sidechaincompress=threshold=0.06:ratio=2.5:attack=12:release=320[bgm_ducked_pre]"
        )
        filter_parts.append(build_comedy_silence_filter(comedy_silence_windows))
        mix_inputs.append("[bgm_ducked]")
    else:
        filter_parts.append("[vo_sc]anullsink")

    if project.get("meta", {}).get("preset") == "survival":
        from survival_sound import mix
        mix_inputs.extend(mix(work_dir, project["scenes"], timeline["scenes"], audio_inputs, filter_parts))
    sfx_dur_cache: dict[Path, float | None] = {}
    for sfx_path, offset_sec, sfx_vol in sfx_events:
        delay_ms = int(round(offset_sec * 1000))
        if sfx_path not in sfx_dur_cache:
            try:
                sfx_dur_cache[sfx_path] = get_duration(ffprobe_bin, sfx_path)
            except (OSError, ValueError, subprocess.CalledProcessError):
                sfx_dur_cache[sfx_path] = None
        audio_inputs += ["-i", str(sfx_path)]
        lbl = f"[sfx_{idx_counter}]"
        filter_parts.append(build_sfx_filter(idx_counter, delay_ms, sfx_vol, sfx_dur_cache[sfx_path], lbl))
        mix_inputs.append(lbl)
        idx_counter += 1

    has_audio_content = bool(any(sc.get("narration", "").strip() for sc in project["scenes"]) or bgm_layers or sfx_events)
    master_filter = "loudnorm=I=-14:TP=-1.5:LRA=9" if has_audio_content else "anull"
    filter_parts.append(
        f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:normalize=0,"
        f"{master_filter},apad,atrim=duration={total_dur:.9f}[aout]"
    )

    audio_mix_wav = work_dir / "audio_mix.wav"
    run_cmd(
        [
            ffmpeg_bin,
            "-y",
            *audio_inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[aout]",
            "-t",
            f"{total_dur:.3f}",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(audio_mix_wav),
        ],
        desc="audio mix & ducking",
    )

    finish_stage("assembly")
    # 5. Burn ASS Subtitles & Mux Final H.264 MP4
    output_mp4 = paths_map["video"]
    pending_output = work_dir / "output.pending.mp4"
    ass_filter = subtitle_filter(ass_path)
    subtitle_inputs = ["-vf", ass_filter, "-map", "0:v:0"]
    if subtitle == "remotion":
        from subtitle_renderer import render_subtitles
        overlay = render_subtitles(timeline, work_dir)
        subtitle_inputs = ["-i", str(overlay), "-filter_complex", "[0:v][2:v]overlay=format=auto[v]", "-map", "[v]"]
    output_duration = total_dur
    if preview_range is not None:
        selected = timeline["scenes"][index - start]
        if preview_count > 1:
            selected = {**selected, "end_frame":timeline["total_frames"]}
        first = max(0, selected["start_frame"] - FPS)
        last = min(timeline["total_frames"], selected["end_frame"] + FPS)
        subtitle_inputs.extend(["-ss", f"{first / FPS:.9f}"])
        output_duration = (last - first) / FPS
    encode(ffmpeg_bin, ["-i", str(video_no_subs), "-i", str(audio_mix_wav), *subtitle_inputs,
                        "-map", "1:a:0", "-af", f"apad=whole_dur={total_dur:.6f},atrim=duration={total_dur:.6f}",
                        "-pix_fmt", "yuv420p", "-r", str(FPS),
                        "-b:v", "13M", "-maxrate", "15M", "-bufsize", "26M",
                        "-c:a", "aac", "-ar", "48000", "-b:a", "320k", "-t", f"{output_duration:.9f}"],
           pending_output, preset="veryfast")

    if preview_range is not None:
        from phase2_common import safe_replace_file
        safe_replace_file(pending_output, output_mp4)
        return output_mp4

    finish_stage("encode")
    if project.get('pipeline', {}).get('locked_2d') or project.get('meta', {}).get('preset') == 'survival':
        print("[PROGRESS] 90% Kiểm tra MP4 và đối chiếu từng cảnh.", flush=True)
    report = assess(pending_output, timeline, paths_map["qa_report"], width=width, height=height, fps=FPS,
                    project=project, reference=(video_no_subs, voice_full, ass_filter if subtitle == "ass" else ""))
    finish_stage("qa")
    if _repair:
        return pending_output
    if report["status"] == "failed":
        failed_types = {
            str(i.get("type") or "")
            for i in (report.get("issues") or [])
            if isinstance(i, dict) and i.get("severity") == "failed"
        }
        has_video_issue = bool(failed_types - {"silence", "quiet_audio", "peak_clipping"})
        if _qa_retry < 1 and has_video_issue and project.get('meta', {}).get('preset') != 'survival':
            # Clear stale merged intermediates and retry render once cleanly before failing.
            for tmp_name in ("video_concat.mp4", "audio_mix.mp3", "audio_mix.wav", "voice_full.mp3", "output.pending.mp4"):
                (work_dir / tmp_name).unlink(missing_ok=True)
            for mf in work_dir.glob("clip_*.json"):
                mf.unlink(missing_ok=True)
            print("[WARN] Auto-QA failed on first pass — clearing temp artifacts and retrying once...", flush=True)
            return render_project(
                project_json_path,
                validated_media=validated_media,
                scene_id=scene_id,
                force=True,
                subtitle=subtitle,
                lang=lang,
                _qa_retry=_qa_retry + 1,
            )
        qa_rel = f".build_tmp/{lang}/qa_report.json" if lang else ".build_tmp/qa_report.json"
        parts = []
        for iss in (report.get("issues") or [])[:5]:
            if isinstance(iss, dict):
                itype = str(iss.get("type") or "unknown")
                s, e = iss.get("start"), iss.get("end")
                parts.append(f"{itype} ({float(s):.2f}s-{float(e):.2f}s)" if s is not None and e is not None else itype)
            else:
                parts.append(str(iss))
        detail = f" ({', '.join(parts)})" if parts else ""
        raise RuntimeError(f"Auto-QA failed{detail}; see {qa_rel}")
    from phase2_common import safe_replace_file
    import time as _time

    az = report.get("az_review") or {}
    can_repair = not any(sc.get("shots") for sc in project["scenes"]) or az.get("ai", {}).get("status") == "review"
    if report.get("creative") and not _qa_retry and can_repair and project.get('meta', {}).get('preset') != 'survival':
        from localization import render_inputs

        if previous_repair:
            report["creative"]["repair"] = previous_repair
        else:
            _repair_creative(project_json_path, media, subtitle, lang, work_dir, base_timeline, voice_files, report)
            if report["creative"].get("repair", {}).get("applied"):
                report["creative"]["repair"]["inputs"] = render_inputs(
                    json.loads(project_json_path.read_text(encoding="utf-8-sig")), project_dir
                )
    finish_stage("repair")
    report["production"] = {
        "seconds": seconds, "total_seconds": round(time.perf_counter() - started, 3),
        "rendered": rendered, "reused": reused, "retry": _qa_retry,
        "subtitle": subtitle, "voices": [media_signature(path) for path in voice_files],
    }
    write_json(paths_map["qa_report"], report)
    safe_replace_file(pending_output, output_mp4)
    if lang == "vi":
        from localization import ensure_localizations, render_inputs
        spliced_clips = sorted(
            {
                p.name
                for group in media
                for p in group
                if p.suffix.lower() in {".mp4", ".mov", ".webm"}
            }
        )
        fresh = json.loads(project_json_path.read_text(encoding="utf-8-sig"))
        ensure_localizations(fresh)
        fresh["localizations"][lang]["outputs"] = {
            "audio": f".build_tmp/{lang}/voice_full.mp3",
            "subtitle_ass": f".build_tmp/{lang}/subtitles.ass",
            "subtitle_srt": f".build_tmp/{lang}/subtitles.srt",
            "video": output_mp4.name,
            "spliced_clips": spliced_clips,
            "rendered_at": round(_time.time(), 3),
            "render_inputs": render_inputs(fresh, project_dir),
        }
        fresh["review_status"] = "rendered_review"
        fresh.pop("approved_video_sha256", None)
        fresh.pop("approved_qa_warning", None)
        atomic_json(project_json_path, fresh)
    print(f"SUCCESS: Rendered {output_mp4} ({total_dur:.2f}s, {width}x{height} @ {FPS}fps)")
    return output_mp4


def render_remotion(project_path: Path, ffprobe_bin: str) -> Path:
    remotion_dir = ROOT_DIR / "remotion"
    work_dir = project_path.parent / ".build_tmp"
    work_dir.mkdir(exist_ok=True)
    pending = work_dir / "remotion.pending.mp4"
    output = project_path.parent / "output.mp4"
    cli = remotion_dir / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    if not cli.is_file():
        raise FileNotFoundError("Remotion CLI missing. Run npm install in remotion.")
    subprocess.run([sys.executable, str(remotion_dir / "scripts/prepare_project.py"), str(project_path)], check=True)
    temp_dir = work_dir / "remotion_tmp"
    temp_dir.mkdir(exist_ok=True)
    env = dict(os.environ, TEMP=str(temp_dir), TMP=str(temp_dir), TMPDIR=str(temp_dir))
    timeline = cached_json(remotion_dir / "src/generated/timeline.json")
    fps = timeline["meta"]["fps"]
    source_files = sorted(path for base in (remotion_dir / "src", remotion_dir / "public") for path in base.rglob("*") if path.is_file())
    source_files.extend([remotion_dir / "remotion.config.ts", remotion_dir / "package-lock.json"])
    render_key = fingerprint(["remotion-v1", [(str(path.relative_to(remotion_dir)), media_signature(path)) for path in source_files]])
    clips = []
    for index, scene in enumerate(timeline["scenes"]):
        clip = work_dir / f"remotion_{index:02d}.mp4"
        manifest = clip.with_suffix(".json")
        start = scene["startFrame"]
        duration = scene["durationFrames"]
        end = start + duration - 1
        key = fingerprint([render_key, start, end])
        cache = cached_json(manifest)
        if cache.get("key") == key and clip.is_file() and cache.get("sha256") == media_signature(clip):
            print(f"[CACHE] {scene['id']}: 3D video", flush=True)
        else:
            manifest.unlink(missing_ok=True)
            print(f"[RENDER] {scene['id']}: 3D video", flush=True)
            subprocess.run([find_binary("node"), str(cli), "render", "src/index.ts", "RobloxShort", str(clip), f"--frames={start}-{end}", "--enforce-audio-track"], cwd=remotion_dir, env=env, check=True)
            probe_stream(ffprobe_bin, clip, "v")
            probe_stream(ffprobe_bin, clip, "a")
            write_json(manifest, {"key": key, "sha256": media_signature(clip)})
        clips.append((clip, duration / fps))
    if len(clips) == 1:
        shutil.copy2(clips[0][0], pending)
    else:
        inputs = []
        filters = []
        labels = []
        for index, (clip, duration) in enumerate(clips):
            inputs.extend(["-i", str(clip)])
            filters.extend([
                f"[{index}:v]setpts=PTS-STARTPTS[v{index}]",
                f"[{index}:a]apad,atrim=duration={duration:.9f},asetpts=PTS-STARTPTS[a{index}]",
            ])
            labels.append(f"[v{index}][a{index}]")
        filters.append(f"{''.join(labels)}concat=n={len(clips)}:v=1:a=1[v][a]")
        run_cmd([find_binary("ffmpeg"), "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(pending)], desc="join Remotion scenes")
    from quality_check import assess
    resolved = {"fps": fps, "width": timeline["meta"]["width"], "height": timeline["meta"]["height"],
                "total_frames": timeline["meta"]["totalFrames"], "scenes": [
                    {"id": scene["id"], "narration": scene.get("narration", ""),
                     "start_frame": scene["startFrame"], "end_frame": scene["startFrame"] + scene["durationFrames"],
                     "word_timestamps": scene.get("words", [])} for scene in timeline["scenes"]]}
    write_json(work_dir / "resolved_timeline.json", resolved)
    report = assess(pending, resolved, work_dir / "qa_report.json", resolved["width"], resolved["height"], fps,
                    project=json.loads(project_path.read_text(encoding="utf-8-sig")))
    if report["status"] == "failed":
        raise RuntimeError("Auto-QA failed; see .build_tmp/qa_report.json")
    from phase2_common import safe_replace_file

    safe_replace_file(pending, output)
    return output


def render_single_scene_preview(
    project_json_path: Path,
    scene_id: str,
    subtitle: str = "ass",
    lang: str | None = "vi",
) -> Path:
    """Use the export pipeline for the selected scene and its available neighbors."""
    return render_project(project_json_path, subtitle=subtitle, lang=lang, preview_scene=scene_id)


@contextmanager
def render_lock(directory: Path):
    """An OS lock is released automatically even if the process is terminated."""
    import tempfile

    resolved = directory.resolve()
    if resolved in {(ROOT_DIR / "engine").resolve(), (ROOT_DIR / "remotion").resolve()}:
        lock_path = Path(tempfile.gettempdir()) / f"tuanmeostudio_{resolved.name}.render.lock"
    else:
        lock_path = directory / ".render.lock"
    with lock_path.open("a+b") as lock:
        lock.seek(0, os.SEEK_END)
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError(f"Another render is using {directory}. Retry after it completes.") from exc
        yield


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and render a video project")
    parser.add_argument("project_json", type=Path)
    parser.add_argument("--check", action="store_true", help="Validate without rendering")
    parser.add_argument("--subtitle", choices=["ass", "remotion"], default="ass")
    parser.add_argument("--engine", choices=["auto", "media", "remotion"], default="auto")
    args = parser.parse_args()
    path = args.project_json.resolve()
    try:
        project = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(project, dict):
            raise ValueError("Project must be a JSON object")
        engine = args.engine
        if engine == "auto":
            scenes = project.get("scenes", [])
            has_3d_scenes = isinstance(scenes, list) and any(
                isinstance(scene, dict) and ("actors" in scene or all(key in scene for key in ("environment", "lightingPreset", "palette")))
                for scene in scenes
            )
            engine = project.get("engine", "remotion" if has_3d_scenes else "media")
        if engine not in {"media", "remotion"}:
            raise ValueError(f"Unknown engine: {engine}")
        ffprobe = find_binary("ffprobe")
        find_binary("ffmpeg")
        if engine == "remotion":
            find_binary("node")
            if not (ROOT_DIR / "remotion/node_modules/@remotion/cli/remotion-cli.js").is_file():
                raise FileNotFoundError("Remotion CLI missing. Run npm install in remotion.")
        validated_media = validate_project(project, path.parent, ffprobe, engine)
        print(f"[OK] {len(project['scenes'])} scenes validated ({engine})", flush=True)
        if args.check:
            return
        # A project output and the shared Remotion assets each have a lock.
        directories = {path.parent}
        if engine == "remotion":
            directories.add(ROOT_DIR / "remotion")
        with ExitStack() as locks:
            for directory in sorted(directories):
                locks.enter_context(render_lock(directory))
            if engine == "remotion":
                print(f"SUCCESS: {render_remotion(path, ffprobe)}")
            else:
                render_project(path, validated_media, subtitle=args.subtitle)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("Render interrupted. Run the same command to reuse completed scenes.", file=sys.stderr)
        sys.exit(130)


if __name__ == "__main__":
    main()
