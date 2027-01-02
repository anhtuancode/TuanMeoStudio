"""Resolve all voice tracks before visual rendering."""
from __future__ import annotations

import math
import re
import subprocess
from array import array
from pathlib import Path
from typing import Any


VOICE_STYLES = {
    "neutral": (1.0, 0.0),
    "curious": (.96, .6),
    "excited": (1.07, 1.2),
    "serious": (.94, -.4),
    "surprised": (.93, 1.3),
    "calm": (.92, -.8),
}


def voice_plan(scene: dict, storytelling: bool = False) -> list[dict]:
    """Use punctuation and story beats to choose delivery for each sentence."""
    from edit_styles import speech_anchors

    options = scene.get("voice_direction") or {}
    text = str(scene.get("narration") or "").strip()
    sentences = re.split(r"(?<=[.!?…])\s+|\s+—\s+|\s*\|\s*|\n+", text)
    plan = []
    for sentence in sentences:
        if not sentence:
            continue
        style = options.get("emotion")
        if style not in VOICE_STYLES:
            if sentence.endswith("?"):
                style = "curious"
            elif re.search(r"\b(hóa ra|thật ra|bất ngờ|thế mà)\b", sentence, re.I) or scene.get("beat") == "twist":
                style = "surprised"
            elif sentence.endswith("!"):
                style = "excited"
            elif storytelling or scene.get("beat") == "loop_ending":
                style = "calm"
            else:
                style = "neutral"
        speed, gain = VOICE_STYLES[style]
        pause = 320 if sentence.endswith(("…", "...")) else 200 if sentence.endswith("?") else 140
        plan.append(dict(text=sentence, emotion=style, speed=speed, gain=gain, pause_ms=pause))
    if plan:
        plan[-1]["pause_ms"] = 0
    emphasis = options.get("emphasis") or scene.get("highlight_words") or []
    if isinstance(emphasis, str):
        emphasis = [emphasis]
    tokens = [{"text": tok, "startSec": i} for i, tok in enumerate(" ".join(sentences).split())]
    marks = speech_anchors(tokens, emphasis)
    if marks and options.get("pause_before_ms"):
        index = marks[0]
        for i, line in enumerate(plan):
            count = len(line["text"].split())
            if index < count:
                pause = max(0, min(400, int(options["pause_before_ms"])))
                if index:
                    tokens = line["text"].split()
                    plan[i:i+1] = [{**line, "text": " ".join(tokens[:index]), "pause_ms": pause},
                                   {**line, "text": " ".join(tokens[index:])}]
                elif i:
                    plan[i-1]["pause_ms"] = max(plan[i-1]["pause_ms"], pause)
                else:
                    line["lead_ms"] = pause
                break
            index -= count
    return plan


def _token_speech_weight(tok: str) -> float:
    """Approximate Vietnamese speaking duration weight (letters/vowels + slight pause for punctuation)."""
    base = max(1, sum(1 for ch in tok if ch.isalnum()))
    pause = 0.0
    if any(ch in ".!?…" for ch in tok):
        pause = 2.2
    elif any(ch in ",;:" for ch in tok):
        pause = 1.2
    return float(base) + pause


def _proportional_word_timings(text: str, duration_sec: float) -> list[dict[str, Any]]:
    """Distribute word timings by approximate speech/syllable weight across duration_sec.

    Respects `|` as a phrase chunk boundary and never emits `|` as a spoken/displayed token.
    """
    segments = [seg.strip() for seg in str(text or "").split("|") if seg.strip()]
    parsed_tokens: list[tuple[str, bool]] = []
    for seg in segments:
        words = [tok.replace("|", "").strip() for tok in seg.split() if tok.replace("|", "").strip()]
        for wi, w in enumerate(words):
            parsed_tokens.append((w, wi == len(words) - 1))
    if not parsed_tokens:
        return []
    weights = [_token_speech_weight(tok) for tok, _ in parsed_tokens]
    total_w = float(sum(weights))
    cursor = 0.0
    out: list[dict[str, Any]] = []
    for (tok, is_break), w in zip(parsed_tokens, weights):
        seg_dur = duration_sec * (w / total_w)
        item: dict[str, Any] = {"text": tok, "startSec": cursor, "endSec": cursor + seg_dur}
        if is_break:
            item["chunk_break"] = True
        out.append(item)
        cursor += seg_dur
    return out


_VI_FALLBACK_CHAIN = {
    "vi-VN-NamMinhNeural": ["vi-VN-HoaiMyNeural"],
    "vi-VN-HoaiMyNeural": ["vi-VN-NamMinhNeural"],
}


def _speaker_voice(project, scene, default):
    from localization import VOICE_PRESETS

    speaker = scene.get("active_speaker_id")
    if project.get("meta", {}).get("preset") == "survival":
        return next((actor["voice"] for actor in project["stickman_cast"] if actor["id"] == speaker), default)
    if speaker == "":
        return default
    actors = scene.get("stickman_overlay") or []
    if not speaker and any(a.get("voice") for a in actors):
        from stickman_compositor import resolve_scene_characters

        speaker = next((c["id"] for c in resolve_scene_characters(project, scene) if c["is_speaking"]), None)
    actor = next((a for a in actors if a.get("character_id") == speaker), {})
    voice = actor.get("voice") if speaker else None
    if voice and any(v["id"] == voice and voice.startswith("vieneu:") for v in VOICE_PRESETS["vi"]):
        return voice
    return default


def _display_words(caption, narration, words, seconds):
    if not caption or (caption == narration and "|" not in caption):
        return words
    # Explicit phrase breaks can be applied to TTS word boundaries when the text matches.
    tokens = _proportional_word_timings(caption, seconds)
    if [w["text"] for w in tokens] == [w["text"] for w in words]:
        return [{**w, **({"chunk_break": True} if t.get("chunk_break") else {})}
                for w, t in zip(words, tokens)]
    return tokens


def shape_voice(ffmpeg: str, path: Path, scene: dict, words: list[dict], duration: float,
                plan: list[dict]) -> list[dict]:
    """Apply local speech timing and accents after synthesis. Keep word times on the edited clock."""
    from edit_styles import speech_anchors
    from phase2_common import safe_replace_file
    from render_short import run_cmd

    options = scene.get("voice_direction") or {}
    emphasis = options.get("emphasis") or scene.get("highlight_words") or []
    if isinstance(emphasis, str):
        emphasis = [emphasis]
    if not plan or (len(plan) == 1 and plan[0]["emotion"] == "neutral" and not emphasis):
        return words
    # shortcut: VieNeu returns no word boundaries. Estimate accents, but only cut at
    # measured word boundaries or locally synthesized sentence joins.
    timed = bool(words)
    words = words or [{**word, "estimated": True} for word in _proportional_word_timings(scene["narration"], duration)]
    if not words:
        return words
    count = sum(len(line["text"].split()) for line in plan)
    if count != len(words) or (not timed and len(plan) > 1):
        plan = [{**plan[0], "text": scene["narration"], "pause_ms": 0}]
    filters = []
    adjusted = []
    lead = plan[0].get("lead_ms", 0)
    cursor = lead / 1000
    start = 0.0
    first = 0
    for i, line in enumerate(plan):
        last = min(len(words), first + len(line["text"].split()))
        stop = duration if last == len(words) else words[last]["startSec"]
        if stop <= start or first >= last:
            return words
        rate = line["speed"]
        length = (stop - start) / rate
        gap = max(0.0, (stop - words[last - 1]["endSec"]) / rate)
        pad = max(0.0, line["pause_ms"] / 1000 - gap)
        chain = f"atrim=start={start:.6f}:end={stop:.6f},asetpts=PTS-STARTPTS"
        if rate != 1.0:
            chain += f",atempo={rate:.3f}"
        if line["gain"]:
            chain += f",volume={line['gain']:.1f}dB"
        chain += f",apad,atrim=duration={length + pad:.6f}"
        if pad:
            chain += f",afade=t=out:st={max(0, length-.008):.6f}:d=0.008"
        filters.append(f"[v{i}]{chain}[s{i}]")
        for word in words[first:last]:
            adjusted.append({**word, "startSec": cursor + (word["startSec"] - start) / rate,
                             "endSec": cursor + (word["endSec"] - start) / rate})
        if last < len(words) and pad:
            adjusted[-1]["chunk_break"] = True
        cursor += length + pad
        start = stop
        first = last
    if first != len(words):
        return words
    labels = "".join(f"[v{i}]" for i in range(len(plan)))
    parts = "".join(f"[s{i}]" for i in range(len(plan)))
    graph = [f"[0:a]asplit={len(plan)}{labels}", *filters, f"{parts}concat=n={len(plan)}:v=0:a=1"]
    if lead:
        graph[-1] += f",adelay={lead}:all=1"
    for phrase in emphasis:
        for start in speech_anchors(adjusted, [phrase]):
            matching = [w for w in adjusted if w["startSec"] >= start][:max(1, len(str(phrase).split()))]
            end = matching[-1]["endSec"]
            graph[-1] += f",volume='1+0.26*max(0,min(1,min((t-{start:.6f})/.045,({end:.6f}-t)/.06)))':eval=frame"
    target = path.with_suffix(".directed.mp3")
    try:
        run_cmd([ffmpeg, "-y", "-i", str(path), "-filter_complex", ";".join(graph),
                 "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(target)],
                desc="voice direction")
        safe_replace_file(target, path)
    finally:
        target.unlink(missing_ok=True)
    return adjusted


def align_words_to_speech_envelope(
    audio_path: Path,
    ffmpeg_bin: str,
    narration: str,
    speech_duration: float,
) -> list[dict[str, Any]] | None:
    """Snap word timestamps to real acoustic speech islands using 8kHz PCM RMS envelope ($0, <20MB RAM)."""
    text = str(narration or "").strip()
    tokens = text.split()
    if not tokens or speech_duration <= 0.05:
        return None
    p = Path(audio_path)
    if not p.is_file():
        return None
    try:
        raw = subprocess.run(
            [ffmpeg_bin, "-v", "error", "-i", str(p), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
            capture_output=True,
            check=True,
            timeout=10,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    if not raw or len(raw) < 320:
        return None
    pcm = array("h", raw)
    sr = 8000
    max_samples = min(len(pcm), max(160, int(round(speech_duration * sr))))
    hop = 160  # 20ms frames
    n_frames = max(1, max_samples // hop)
    rms_list: list[float] = []
    for fi in range(n_frames):
        seg = pcm[fi * hop : (fi + 1) * hop]
        if not seg:
            rms_list.append(0.0)
            continue
        rms_list.append(math.sqrt(sum(v * v for v in seg) / len(seg)))
    peak_rms = max(rms_list) if rms_list else 0.0
    if peak_rms < 150.0:
        return None

    # Active speech frames above 8% of peak RMS, bridging tiny <80ms dips (4 frames)
    thresh = peak_rms * 0.08
    active = [r >= thresh for r in rms_list]
    for i in range(1, n_frames - 1):
        if not active[i]:
            left_on = any(active[max(0, i - 3) : i])
            right_on = any(active[i + 1 : min(n_frames, i + 4)])
            if left_on and right_on:
                active[i] = True

    islands: list[tuple[float, float]] = []
    in_seg = False
    seg_st = 0
    for i, flag in enumerate(active):
        if flag and not in_seg:
            seg_st = i
            in_seg = True
        elif not flag and in_seg:
            st_s = seg_st * 0.02
            en_s = min(speech_duration, i * 0.02)
            if en_s - st_s >= 0.04:
                islands.append((st_s, en_s))
            in_seg = False
    if in_seg:
        st_s = seg_st * 0.02
        en_s = min(speech_duration, n_frames * 0.02)
        if en_s - st_s >= 0.04:
            islands.append((st_s, en_s))
    if not islands:
        return None

    total_active = sum(b - a for a, b in islands)
    if total_active <= 0.05:
        return None

    # Map character-weighted cumulative progress onto the active speech timeline
    weights = [max(1.0, len(re.sub(r"[^\wÀ-ỹ]", "", tok)) + 0.5) for tok in tokens]
    total_w = sum(weights)

    def _active_to_wall(pos_active: float) -> float:
        rem = max(0.0, min(total_active, pos_active))
        for a, b in islands:
            span = b - a
            if rem <= span + 1e-9:
                return a + min(rem, span)
            rem -= span
        return islands[-1][1]

    aligned: list[dict[str, Any]] = []
    acc = 0.0
    for tok, w in zip(tokens, weights):
        st = _active_to_wall((acc / total_w) * total_active)
        acc += w
        en = _active_to_wall((acc / total_w) * total_active)
        if en <= st:
            en = min(speech_duration, st + 0.02)
        aligned.append({"text": tok, "startSec": round(st, 3), "endSec": round(en, 3)})
    return aligned


def resolve_timeline(project, work_dir, ffmpeg, ffprobe, fps=30, *, preview_index=None,
                     preview_range=None, save_timeline=True):
    from render_short import (
        cached_json,
        fingerprint,
        get_duration,
        media_signature,
        prepare_scene_voice,
        resolve_project_dimensions,
        resolve_scene_pause_ms,
        write_json,
    )

    out_w, out_h = resolve_project_dimensions(project)
    meta = project.get("meta", {})
    is_storytelling = str(meta.get("pacing") or "").strip().lower() == "storytelling" or out_w > out_h
    primary_voice = meta.get("voice", "vieneu:Hải Đăng")
    voice_rate = meta.get("voiceRate", "+12%")
    voice_queue = [primary_voice] + list(_VI_FALLBACK_CHAIN.get(primary_voice, []))
    voice_idx = 0

    while True:
        active_voice = voice_queue[voice_idx]
        scenes = []
        elapsed = 0
        files = []
        try:
            total_scenes = len(project["scenes"])
            for index, scene in enumerate(project["scenes"]):
                if meta.get('preset') == 'survival':
                    if preview_range is not None and index not in preview_range:
                        continue
                    from survival import check_pause
                    check_pause(Path(work_dir).parent.parent if Path(work_dir).parent.name == '.build_tmp' else Path(work_dir).parent)
                    scene['_local_2d'] = True
                    scene['_survival'] = True
                    print(f"[PROGRESS] {20+index*15//total_scenes}% Đọc chương {scene['chapter']} · {index+1}/{total_scenes}", flush=True)
                if preview_index is not None and index != preview_index:
                    continue
                if preview_range is not None and index not in preview_range:
                    continue
                is_last = index == total_scenes - 1
                next_scene = project["scenes"][index + 1] if not is_last else None
                voice_kwargs: dict[str, Any] = {"is_last": is_last, "next_scene": next_scene}
                if is_storytelling:
                    voice_kwargs["storytelling"] = True
                settings = scene.get("voice_profile")
                if "voice_profile" not in scene and meta.get("preset") == "survival" and scene.get("active_speaker_id") != "mai":
                    settings = meta.get("voice_profile")
                if settings and scene.get("narration") and not scene.get("voice_file") and meta.get("language","vi") == "vi":
                    from voice_director import Profile, plan, render, HZ, voice_key
                    import soundfile as sf
                    profile = Profile.model_validate(settings)
                    cues = plan(scene["narration"], profile, scene["id"])
                    scene = {**scene, "pause_after_ms": cues[-1]["pause"]}
                    voice = Path(work_dir) / ("directed-"+fingerprint([voice_key(profile),profile.names,cues])+".wav")
                    if not voice.exists():
                        samples = render(Path(work_dir)/"voice",cues,profile)
                        tmp = voice.with_suffix(".pending.wav")
                        sf.write(tmp,samples,HZ)
                        tmp.replace(voice)
                    words = []
                else:
                    voice, words = prepare_scene_voice(
                        scene, index, work_dir, ffmpeg,
                        _speaker_voice(project, scene, active_voice),
                        "-8%" if scene.get("event") == "letter" else voice_rate,
                        **voice_kwargs,
                    )
                voice_path = Path(voice)
                narration = scene.get("narration", "").strip()
                custom_subtitle = str(scene.get("subtitle_text") or "").strip()
                pause_ms = resolve_scene_pause_ms(scene, is_last=is_last, next_sc=next_scene)
                has_tts_words = bool(words and not any(w.get("estimated") for w in words))

                cache_path = Path(work_dir) / f"{voice_path.stem}.timeline_cache.json"
                if voice_path.is_file():
                    voice_sig = media_signature(voice_path)
                    cache_key = fingerprint([voice_sig, narration, pause_ms, has_tts_words])
                    cached_entry = cached_json(cache_path)
                else:
                    cache_key = ""
                    cached_entry = {}
                if cache_key and cached_entry.get("key") == cache_key and isinstance(cached_entry.get("duration_ms"), int):
                    duration = cached_entry["duration_ms"]
                    duration_sec = duration / 1000.0
                    speech_duration = max(0.0, duration_sec - pause_ms / 1000)
                    aligned_words = cached_entry.get("aligned_words")
                else:
                    duration = round(get_duration(ffprobe, voice) * 1000)
                    duration_sec = duration / 1000.0
                    speech_duration = max(0.0, duration_sec - pause_ms / 1000)
                    aligned_words = None
                    if not has_tts_words and narration:
                        aligned_words = align_words_to_speech_envelope(voice, ffmpeg, narration, speech_duration)
                    if cache_key:
                        write_json(
                            cache_path,
                            {
                                "key": cache_key,
                                "duration_ms": duration,
                                "aligned_words": aligned_words,
                            },
                        )

                start, end = round(elapsed * fps / 1000), round((elapsed + duration) * fps / 1000)
                if end <= start:
                    raise ValueError("Scene audio shorter than one frame")

                speech = words if has_tts_words else (
                    aligned_words or words or _proportional_word_timings(narration, speech_duration)
                )
                speech_timing_mode = (
                    "tts"
                    if has_tts_words
                    else ("envelope_aligned" if aligned_words else "estimated")
                )
                display_words = _display_words(custom_subtitle, narration, speech, speech_duration)

                timings = [
                    {
                        "text": word["text"],
                        "startSec": start / fps + min(word["startSec"], duration_sec),
                        "endSec": start / fps + min(word["endSec"], duration_sec),
                        **({"chunk_break": True} if word.get("chunk_break") else {}),
                    }
                    for word in display_words
                ]
                scenes.append(
                    {
                        "id": scene.get("id", f"scene_{index + 1:02d}"),
                        "narration": narration,
                        "subtitle_text": custom_subtitle or narration,
                        "duration_ms": duration,
                        "pause_after_ms": pause_ms,
                        "start_ms": elapsed,
                        "end_ms": elapsed + duration,
                        "startSec": start / fps,
                        "endSec": end / fps,
                        "start_frame": start,
                        "end_frame": end,
                        "word_timestamps": timings,
                        "speech_words": speech,
                        "speech_timing": speech_timing_mode,
                        "transition": scene.get("transition", "cut"),
                        "highlight_words": scene.get("highlight_words", []),
                    }
                )
                files.append(voice)
                elapsed += duration
            break
        except Exception as exc:
            err_name = type(exc).__name__
            if (
                voice_idx + 1 < len(voice_queue)
                and ("ConnectionClosed" in err_name or "NoAudioReceived" in err_name or "IncompleteAudio" in err_name)
            ):
                voice_idx += 1
                next_voice = voice_queue[voice_idx]
                print(
                    f"[WARN] Giọng {active_voice} đang bị Microsoft tạm gián đoạn ({err_name}) — tự chuyển toàn bộ video sang {next_voice} để xuất MP4 đồng nhất giọng.",
                    flush=True,
                )
                continue
            raise

    timeline = {
        "fps": fps,
        "width": out_w,
        "height": out_h,
        "pacing": "storytelling" if is_storytelling else str(meta.get("pacing") or ""),
        "total_frames": scenes[-1]["end_frame"],
        "scenes": scenes,
    }
    if preview_index is None and preview_range is None and save_timeline:
        write_json(Path(work_dir) / "resolved_timeline.json", timeline)
    return timeline, files
