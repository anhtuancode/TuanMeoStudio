"""Threads-style post/reply cards over vertical 9:16 gameplay background ($0 multi-voice & pinned-topic edition)."""
from __future__ import annotations

import argparse
import asyncio
import os
import json
import random
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from phase2_common import ROOT, atomic_json, digest
from render_short import (
    ASSETS_FONTS_DIR,
    find_binary,
    get_duration,
    resolve_audio_file,
    render_lock,
    run_cmd,
    synthesize_tts,
)
from threads_curator import MULTI_VOICES, normalize_vi_slang_for_tts

WIDTH, HEIGHT, FPS = 1080, 1920, 30
GAMEPLAY_DIR = ROOT / "assets" / "gameplay"
AVATAR_PALETTE = ("#38BDF8", "#F97316", "#22C55E", "#A855F7", "#EAB308", "#EC4899")


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = (
        ("BeVietnamPro-ExtraBold.ttf", "BeVietnamPro-Bold.ttf")
        if bold
        else ("BeVietnamPro-SemiBold.ttf", "BeVietnamPro-Medium.ttf", "BeVietnamPro-Regular.ttf", "BeVietnamPro-ExtraBold.ttf")
    )
    for name in names:
        p = ASSETS_FONTS_DIR / name
        if p.is_file():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _hex_to_rgb(value: str, fallback: tuple[int, int, int] = (56, 189, 248)) -> tuple[int, int, int]:
    h = str(value or "").strip().lstrip("#")
    if len(h) == 6:
        try:
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        except ValueError:
            pass
    return fallback


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    words = str(text or "").split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        cand = f"{cur} {w}"
        if draw.textlength(cand, font=font) <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def render_pinned_topic_pill_png(
    topic_text: str,
    *,
    handle: str = "@chu_thot",
    topic_label: str = "THREADS",
    theme: str = "dark",
    pill_width: int = 880,
) -> Image.Image:
    """Render a compact pinned header banner for the Universal Safe-Zone top (Y ~ 13.5%) while replies cycle below."""
    is_dark = str(theme or "dark").lower() != "light"
    bg_rgba = (15, 18, 26, 236) if is_dark else (255, 255, 255, 244)
    border_rgba = (255, 107, 53, 145)
    txt_col = (248, 250, 252, 255) if is_dark else (15, 23, 42, 255)

    f_tag = _load_font(20, bold=True)
    f_body = _load_font(27, bold=True)

    pad_x, pad_y = 28, 20
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    lines = _wrap_text(probe, str(topic_text or "").strip(), f_body, pill_width - pad_x * 2)
    if len(lines) > 2:
        lines = [lines[0], lines[1][: max(10, len(lines[1]) - 3)].rstrip() + "..."]

    line_h = 38
    pill_h = pad_y + 34 + len(lines) * line_h + pad_y
    shadow_pad = 20
    canvas = Image.new("RGBA", (pill_width + shadow_pad * 2, pill_h + shadow_pad * 2), (0, 0, 0, 0))

    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        (shadow_pad, shadow_pad + 6, shadow_pad + pill_width, shadow_pad + pill_h + 6),
        radius=22,
        fill=(0, 0, 0, 125 if is_dark else 70),
    )
    canvas = Image.alpha_composite(canvas, sh.filter(ImageFilter.GaussianBlur(radius=12)))

    d = ImageDraw.Draw(canvas)
    ox, oy = shadow_pad, shadow_pad
    d.rounded_rectangle(
        (ox, oy, ox + pill_width, oy + pill_h),
        radius=22,
        fill=bg_rgba,
        outline=border_rgba,
        width=3,
    )

    tag_str = f"📌 {topic_label.upper()}" if not topic_label.isascii() else topic_label.upper()
    # Avoid emoji dependency in font: draw clean orange pill + handle
    clean_tag = str(topic_label or "CHỦ ĐỀ").upper()
    tw = max(110, int(d.textlength(clean_tag, font=f_tag)) + 24)
    d.rounded_rectangle((ox + pad_x, oy + pad_y, ox + pad_x + tw, oy + pad_y + 28), radius=8, fill=(255, 107, 53, 245))
    d.text((ox + pad_x + tw / 2, oy + pad_y + 14), clean_tag, fill=(255, 255, 255, 255), font=f_tag, anchor="mm")

    d.text((ox + pad_x + tw + 14, oy + pad_y + 14), str(handle or "@threads"), fill=(156, 163, 175, 255), font=f_tag, anchor="lm")

    ty = oy + pad_y + 38
    for ln in lines:
        d.text((ox + pad_x, ty), ln, fill=txt_col, font=f_body)
        ty += line_h
    return canvas


def render_threads_card_png(
    card: dict[str, Any],
    *,
    theme: str = "dark",
    card_width: int = 880,
) -> Image.Image:
    """Render a crisp transparent-margin Threads-style card PNG with soft drop shadow."""
    is_dark = str(theme or "dark").lower() != "light"
    bg_rgba = (16, 20, 28, 242) if is_dark else (255, 255, 255, 248)
    border_rgba = (255, 255, 255, 38) if is_dark else (15, 23, 42, 28)
    txt_col = (248, 250, 252, 255) if is_dark else (15, 23, 42, 255)
    sub_col = (148, 163, 184, 255) if is_dark else (100, 116, 139, 255)

    pad_x, pad_y = 42, 36
    avatar_sz = 68
    content_x = pad_x + avatar_sz + 22
    text_max_w = card_width - content_x - pad_x

    f_handle = _load_font(30, bold=True)
    f_body = _load_font(34, bold=False)
    f_meta = _load_font(25, bold=True)
    f_badge = _load_font(20, bold=True)
    f_init = _load_font(32, bold=True)

    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    lines = _wrap_text(probe, str(card.get("text") or ""), f_body, text_max_w)
    line_h = 54
    body_h = len(lines) * line_h
    ctype = str(card.get("type") or "reply").lower()
    likes = str(card.get("likes") or "").strip()
    comments = str(card.get("comments") or "").strip()
    footer_h = 44 if (likes or comments) else 8

    card_h = max(172, pad_y + 46 + body_h + 18 + footer_h + pad_y)
    shadow_pad = 30
    canvas = Image.new("RGBA", (card_width + shadow_pad * 2, card_h + shadow_pad * 2), (0, 0, 0, 0))

    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        (shadow_pad, shadow_pad + 10, shadow_pad + card_width, shadow_pad + card_h + 10),
        radius=30,
        fill=(0, 0, 0, 140 if is_dark else 80),
    )
    canvas = Image.alpha_composite(canvas, sh.filter(ImageFilter.GaussianBlur(radius=16)))

    d = ImageDraw.Draw(canvas)
    ox, oy = shadow_pad, shadow_pad
    d.rounded_rectangle(
        (ox, oy, ox + card_width, oy + card_h),
        radius=28,
        fill=bg_rgba,
        outline=border_rgba,
        width=3,
    )

    handle = str(card.get("handle") or "@an_danh").strip()
    clean_init = handle.lstrip("@")[:1].upper() or "A"
    av_rgb = _hex_to_rgb(card.get("avatar_color") or AVATAR_PALETTE[0])
    ax0, ay0 = ox + pad_x, oy + pad_y
    d.ellipse((ax0, ay0, ax0 + avatar_sz, ay0 + avatar_sz), fill=(*av_rgb, 255))
    d.text((ax0 + avatar_sz / 2, ay0 + avatar_sz / 2), clean_init, fill=(255, 255, 255, 255), font=f_init, anchor="mm")

    if ctype == "post":
        lx = ax0 + avatar_sz / 2
        d.line((lx, ay0 + avatar_sz + 14, lx, oy + card_h - pad_y), fill=(148, 163, 184, 95), width=4)

    hx = ox + content_x
    d.text((hx, oy + pad_y + 4), handle, fill=txt_col, font=f_handle)
    if ctype == "post":
        badge_x = hx + int(d.textlength(handle, font=f_handle)) + 16
        bw = max(124, int(d.textlength("THREADS", font=f_badge)) + 28)
        d.rounded_rectangle((badge_x, oy + pad_y + 5, badge_x + bw, oy + pad_y + 39), radius=10, fill=(255, 107, 53, 240))
        d.text((badge_x + bw / 2, oy + pad_y + 22), "THREADS", fill=(255, 255, 255, 255), font=f_badge, anchor="mm")
    elif ctype == "cta":
        badge_x = hx + int(d.textlength(handle, font=f_handle)) + 16
        bw = max(92, int(d.textlength("CHỐT", font=f_badge)) + 28)
        d.rounded_rectangle((badge_x, oy + pad_y + 5, badge_x + bw, oy + pad_y + 39), radius=10, fill=(234, 179, 8, 240))
        d.text((badge_x + bw / 2, oy + pad_y + 22), "CHỐT", fill=(15, 23, 42, 255), font=f_badge, anchor="mm")

    ty = oy + pad_y + 54
    for ln in lines:
        d.text((hx, ty), ln, fill=txt_col, font=f_body)
        ty += line_h

    if likes or comments:
        fy = ty + 20
        fx = hx
        if likes:
            hc = (244, 63, 94, 255)
            d.ellipse((fx, fy + 4, fx + 13, fy + 17), fill=hc)
            d.ellipse((fx + 10, fy + 4, fx + 23, fy + 17), fill=hc)
            d.polygon([(fx + 1, fy + 13), (fx + 22, fy + 13), (fx + 11.5, fy + 26)], fill=hc)
            fx += 32
            d.text((fx, fy + 14), likes, fill=sub_col, font=f_meta, anchor="lm")
            fx += int(d.textlength(likes, font=f_meta)) + 36
        if comments:
            d.rounded_rectangle((fx, fy + 4, fx + 24, fy + 22), radius=7, outline=sub_col, width=3)
            d.polygon([(fx + 6, fy + 21), (fx + 12, fy + 21), (fx + 4, fy + 28)], fill=sub_col)
            fx += 34
            d.text((fx, fy + 14), comments, fill=sub_col, font=f_meta, anchor="lm")

    return canvas


def list_gameplay_clips(gameplay_dir: Path | None = None) -> list[dict[str, Any]]:
    target = gameplay_dir or GAMEPLAY_DIR
    target.mkdir(parents=True, exist_ok=True)
    clips: list[dict[str, Any]] = []
    for p in sorted(target.iterdir()):
        if p.is_file() and p.suffix.lower() in {".mp4", ".mov", ".webm"} and not p.name.startswith("."):
            clips.append({"name": p.name, "size_mb": round(p.stat().st_size / (1024 * 1024), 2)})
    return clips


def _make_fallback_bg(ffmpeg_bin: str, out_mp4: Path, total_dur: float) -> Path:
    run_cmd(
        [
            ffmpeg_bin, "-y",
            "-f", "lavfi",
            "-i", f"gradients=s={WIDTH}x{HEIGHT}:c0=#0F172A:c1=#1E1B4B:c2=#0C4A6E:r={FPS}:d={total_dur:.3f}:speed=0.04",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-an",
            str(out_mp4),
        ],
        desc="threads fallback backdrop",
    )
    return out_mp4


def _trim_and_pad_voice(ffmpeg_bin: str, ffprobe_bin: str, raw_mp3: Path, out_mp3: Path, pause_ms: int) -> float:
    af = (
        "silenceremove=start_periods=1:start_duration=0.03:start_threshold=-50dB,"
        "areverse,silenceremove=start_periods=1:start_duration=0.06:start_threshold=-54dB,areverse"
    )
    tmp = out_mp3.with_suffix(".trim.mp3")
    run_cmd([ffmpeg_bin, "-y", "-i", str(raw_mp3), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "4", str(tmp)], desc="trim thread voice")
    dur = get_duration(ffprobe_bin, tmp)
    pad_s = max(0.0, pause_ms / 1000.0)
    fade_out_st = max(0.0, dur - 0.015)
    run_cmd(
        [
            ffmpeg_bin, "-y", "-i", str(tmp),
            "-af", f"afade=t=in:st=0:d=0.010,afade=t=out:st={fade_out_st:.3f}:d=0.015,apad=pad_dur={pad_s:.3f}",
            "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "4", str(out_mp3),
        ],
        desc="fade+pad thread voice",
    )
    tmp.unlink(missing_ok=True)
    return get_duration(ffprobe_bin, out_mp3)


def thread_inputs(project: dict) -> str:
    fields = ("cards", "theme", "layout_mode", "topic_label", "gameplay_clip", "dim_gameplay", "audio")
    return digest([project.get(key) for key in fields] + [(project.get("meta") or {}).get("voiceRate")])


def render_threads_project(
    project_json_path: Path,
    *,
    gameplay_dir: Path | None = None,
    lang: str = "vi",
) -> Path:
    proj_path = Path(project_json_path).resolve()
    with render_lock(proj_path.parent):
        return _render_threads(proj_path, gameplay_dir, lang)


def _render_threads(proj_path: Path, gameplay_dir: Path | None, lang: str) -> Path:
    from quality_check import assess

    proj_dir = proj_path.parent
    proj = json.loads(proj_path.read_text(encoding="utf-8-sig"))
    cards = [c for c in (proj.get("cards") or []) if isinstance(c, dict) and str(c.get("text") or "").strip()]
    if not cards:
        raise ValueError("Project has no Threads cards to render.")

    ffmpeg_bin = find_binary("ffmpeg")
    ffprobe_bin = find_binary("ffprobe")
    work_dir = proj_dir / ".build_tmp" / lang
    work_dir.mkdir(parents=True, exist_ok=True)

    theme = str(proj.get("theme") or "dark")
    layout_mode = str(proj.get("layout_mode") or "pinned_topic")
    dim_gameplay = bool(proj.get("dim_gameplay", True))
    topic_label = str(proj.get("topic_label") or "THREADS")
    default_voice = str((proj.get("meta") or {}).get("voice") or "vieneu:Trúc Ly")
    default_rate = str((proj.get("meta") or {}).get("voiceRate") or "+12%")

    print("[PROGRESS] 10%", flush=True)
    # 1. Render PNG cards + multi-voice VieNeu voices (uniform 48kHz)
    card_pngs: list[Path] = []
    voice_files: list[Path] = []
    timings: list[tuple[float, float]] = []
    scenes = []
    sfx_events: list[tuple[Path, float, float]] = []
    t_cur = 0.0

    for idx, card in enumerate(cards):
        img = render_threads_card_png(card, theme=theme, card_width=880)
        png_p = work_dir / f"card_{idx:02d}.png"
        img.save(png_p, "PNG")
        card_pngs.append(png_p)

        raw_narr = str(card.get("narration") or card.get("text") or "").strip()
        narr = normalize_vi_slang_for_tts(raw_narr) or raw_narr
        raw_mp3 = work_dir / f"voice_{idx:02d}_raw.mp3"
        out_mp3 = work_dir / f"voice_{idx:02d}.mp3"
        voice = str(card.get("voice") or MULTI_VOICES[idx % len(MULTI_VOICES)] or default_voice)
        rate = str(card.get("voiceRate") or default_rate)
        pause_ms = int(card.get("pause_after_ms", 180 if idx < len(cards) - 1 else 0))

        asyncio.run(synthesize_tts(narr, voice, rate, raw_mp3))
        dur = _trim_and_pad_voice(ffmpeg_bin, ffprobe_bin, raw_mp3, out_mp3, pause_ms)
        voice_files.append(out_mp3)
        timings.append((t_cur, t_cur + dur))
        scenes.append({
            "id": card.get("id") or f"card_{idx+1:02d}", "narration": narr, "subtitle_text": card["text"],
            "start_frame": round(t_cur * FPS), "end_frame": round((t_cur + dur) * FPS),
            "pause_after_ms": pause_ms, "voice": voice, "card_height": img.height,
        })

        sfx_name = str(card.get("sfx") or ("soft_pop" if idx > 0 else "ui_click")).strip()
        sfx_p = resolve_audio_file(proj_dir, sfx_name) or resolve_audio_file(proj_dir, "pop")
        if sfx_p:
            sfx_events.append((sfx_p, t_cur, 0.36))
        t_cur += dur

    total_dur = max(1.0, t_cur)
    print("[PROGRESS] 45%", flush=True)

    # Optional pinned topic header pill for replies (cards[1..N])
    pinned_png: Path | None = None
    use_pinned = layout_mode == "pinned_topic" and len(cards) > 1
    if use_pinned:
        pill_img = render_pinned_topic_pill_png(
            str(cards[0].get("text") or (proj.get("meta") or {}).get("title") or ""),
            handle=str(cards[0].get("handle") or "@chu_thot"),
            topic_label=topic_label,
            theme=theme,
            pill_width=880,
        )
        pinned_png = work_dir / "pinned_topic.png"
        pill_img.save(pinned_png, "PNG")

    # 2. Prepare 1080x1920 background gameplay clip (or animated dark gradient fallback)
    gdir = gameplay_dir or GAMEPLAY_DIR
    clip_name = str(proj.get("gameplay_clip") or "").strip()
    gp_path = (gdir / clip_name) if clip_name else None
    if gp_path is None or not gp_path.is_file():
        avail = list_gameplay_clips(gdir)
        gp_path = (gdir / avail[0]["name"]) if avail else None

    bg_mp4 = work_dir / "bg_gameplay.mp4"
    dim_vf = ",eq=brightness=-0.05:saturation=1.05" if dim_gameplay else ""
    if gp_path and gp_path.is_file():
        src_dur = get_duration(ffprobe_bin, gp_path)
        start_at = random.uniform(0.0, max(0.0, src_dur - total_dur - 1.0)) if src_dur > total_dur + 2.0 else 0.0
        run_cmd(
            [
                ffmpeg_bin, "-y", "-stream_loop", "-1",
                "-ss", f"{start_at:.2f}", "-i", str(gp_path),
                "-t", f"{total_dur:.3f}",
                "-vf", f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},fps={FPS},setsar=1{dim_vf},format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an",
                str(bg_mp4),
            ],
            desc="prepare gameplay bg",
        )
    else:
        try:
            _make_fallback_bg(ffmpeg_bin, bg_mp4, total_dur)
        except RuntimeError:
            run_cmd(
                [
                    ffmpeg_bin, "-y", "-f", "lavfi",
                    "-i", f"color=c=#0F172A:s={WIDTH}x{HEIGHT}:r={FPS}:d={total_dur:.3f}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-an",
                    str(bg_mp4),
                ],
                desc="threads solid fallback bg",
            )

    print("[PROGRESS] 70%", flush=True)
    # 3. Mix audio (voices + BGM ducked + click-free faded SFX + loudnorm -14 LUFS)
    audio_inputs: list[str] = []
    af_parts: list[str] = []
    idx_c = 0
    v_labels = []
    for vf in voice_files:
        audio_inputs += ["-i", str(vf)]
        af_parts.append(f"[{idx_c}:a]aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo[v{idx_c}]")
        v_labels.append(f"[v{idx_c}]")
        idx_c += 1
    af_parts.append(f"{''.join(v_labels)}concat=n={len(v_labels)}:v=0:a=1,asplit=2[vo_main][vo_sc]")

    mix_labels = ["[vo_main]"]
    audio_cfg = proj.get("audio") or {}
    bgm_p = resolve_audio_file(proj_dir, audio_cfg.get("bgm_intro", "bgm/upbeat_quirky.mp3"))
    if bgm_p:
        bgm_db = float(audio_cfg.get("bgm_volume_db", -20))
        rel_db = max(-18.0, min(4.0, bgm_db + 16.0))
        audio_inputs += ["-stream_loop", "-1", "-i", str(bgm_p)]
        af_parts.append(
            f"[{idx_c}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
            f"loudnorm=I=-16:TP=-1.5:LRA=11,volume={rel_db:.1f}dB[bgm_raw];"
            "[bgm_raw][vo_sc]sidechaincompress=threshold=0.08:ratio=2.0:attack=40:release=400[bgm_duck]"
        )
        mix_labels.append("[bgm_duck]")
        idx_c += 1
    else:
        af_parts.append("[vo_sc]anullsink")

    for sp, delay_s, vol in sfx_events:
        audio_inputs += ["-i", str(sp)]
        ms = int(round(delay_s * 1000))
        af_parts.append(
            f"[{idx_c}:a]aresample=48000,afade=t=in:st=0:d=0.02,volume={vol:.2f},adelay={ms}|{ms}[sx{idx_c}]"
        )
        mix_labels.append(f"[sx{idx_c}]")
        idx_c += 1

    af_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        f"loudnorm=I=-14:TP=-1.0:LRA=9,apad,atrim=duration={total_dur:.3f}[aout]"
    )
    audio_mix = work_dir / "audio_mix.mp3"
    run_cmd(
        [
            ffmpeg_bin, "-y", *audio_inputs,
            "-filter_complex", ";".join(af_parts),
            "-map", "[aout]", "-t", f"{total_dur:.3f}",
            "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2",
            str(audio_mix),
        ],
        desc="threads audio mix",
    )

    print("[PROGRESS] 85%", flush=True)
    # 4. Overlay Threads cards inside Universal Safe-Zone (14%..74%) for Shorts + TikTok + FB Reels
    v_inputs = ["-i", str(bg_mp4)]
    vf_parts: list[str] = []
    prev_lbl = "[0:v]"
    next_in_idx = 1

    if use_pinned and pinned_png is not None:
        v_inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(pinned_png)]
        pin_st = timings[0][1]
        vf_parts.append(
            f"{prev_lbl}[{next_in_idx}:v]overlay=x='(W-w)/2':y='round(H*0.115)':"
            f"enable='between(t,{pin_st:.3f},{total_dur:.3f})':shortest=1[ov_pin]"
        )
        prev_lbl = "[ov_pin]"
        next_in_idx += 1

    for idx, (png_p, (st, en)) in enumerate(zip(card_pngs, timings)):
        v_inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(png_p)]
        in_idx = next_in_idx
        next_in_idx += 1
        out_lbl = "[vout]" if idx == len(card_pngs) - 1 else f"[ov{idx}]"
        # Root card centered at 36% height; replies centered at 46% below pinned topic pill (safe from bottom UI)
        center_ratio = 0.46 if (use_pinned and idx >= 1) else 0.36
        y_expr = f"round(H*{center_ratio:.2f}-h/2+38*max(0,1-(t-{st:.3f})/0.18))"
        vf_parts.append(
            f"{prev_lbl}[{in_idx}:v]overlay=x='(W-w)/2':y='{y_expr}':enable='between(t,{st:.3f},{en:.3f})':shortest=1{out_lbl}"
        )
        prev_lbl = out_lbl

    out_mp4 = proj_dir / f"output_{lang}.mp4"
    pending = work_dir / "output.pending.mp4"
    scenes[-1]["end_frame"] = round(total_dur * FPS)
    timeline = {
        "renderer": "threads_gameplay", "fps": FPS, "width": WIDTH, "height": HEIGHT,
        "total_frames": round(total_dur * FPS), "scenes": scenes, "target_lufs": -14,
        "layout_mode": layout_mode, "gameplay_used": gp_path.name if gp_path and gp_path.is_file() else "fallback_gradient",
        "thread_inputs": thread_inputs(proj),
    }
    audio_in_idx = next_in_idx
    run_cmd(
        [
            ffmpeg_bin, "-y", *v_inputs, "-i", str(audio_mix),
            "-filter_complex", ";".join(vf_parts),
            "-map", "[vout]", "-map", f"{audio_in_idx}:a:0",
            "-t", f"{total_dur:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-ar", "48000", "-b:a", "320k",
            str(pending),
        ],
        desc="render threads final mp4",
    )

    report = assess(pending, timeline, work_dir / "qa.pending.json", project=proj)
    if thread_inputs(json.loads(proj_path.read_text(encoding="utf-8-sig"))) != timeline["thread_inputs"]:
        raise RuntimeError("Nội dung đã đổi trong lúc dựng. Hãy dựng lại.")
    pending.replace(out_mp4)
    atomic_json(work_dir / "resolved_timeline.json", timeline)
    os.replace(work_dir / "qa.pending.json", work_dir / "qa_report.json")
    if report["status"] == "failed":
        raise RuntimeError("Video Threads chưa đạt QA. Kiểm tra các thẻ được đánh dấu.")

    # Extract crisp preview thumbnail so Kho Video & YouTube cards display properly
    thumb_jpg = work_dir / "thumbnail.jpg"
    scenes_dir = proj_dir / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    try:
        run_cmd(
            [
                ffmpeg_bin, "-y", "-ss", f"{min(0.4, total_dur * 0.2):.2f}", "-i", str(out_mp4),
                "-frames:v", "1", "-q:v", "3", str(thumb_jpg),
            ],
            desc="extract threads thumbnail",
        )
        if thumb_jpg.is_file():
            (scenes_dir / "card_01.jpg").write_bytes(thumb_jpg.read_bytes())
    except Exception:
        pass

    # Ensure initial SEO metadata exists so YouTube & Multi-Channel tabs load ready-to-publish captions immediately
    seo_path = work_dir / "seo.json"
    if not seo_path.is_file():
        title_str = str((proj.get("meta") or {}).get("title") or "Bình luận Threads mặn mòi").strip()
        atomic_json(
            seo_path,
            {
                "selected_title": title_str[:95],
                "title": title_str[:95],
                "description": f"{title_str}\n\nTổng hợp bình luận Threads hay nhất chủ đề {topic_label}.\n#Shorts #Threads #ThreadStory #HaiHuoc",
                "tags": ["threads", "threadstory", "shorts", "bình luận hài", topic_label.lower()],
                "pinned_comment": "Còn bạn gặp tình huống này thì xử lý sao? Kể ở dưới nhé! 👇",
                "first_comment": "Còn bạn gặp tình huống này thì xử lý sao? Kể ở dưới nhé! 👇",
            },
        )

    print("[PROGRESS] 100%", flush=True)
    print(f"SUCCESS: Rendered {out_mp4} ({total_dur:.2f}s, {WIDTH}x{HEIGHT} @ {FPS}fps)", flush=True)
    return out_mp4


def main() -> None:
    ap = argparse.ArgumentParser(description="Render Threads + Gameplay Short MP4 ($0)")
    ap.add_argument("project_json", type=Path)
    ap.add_argument("--lang", default="vi")
    args = ap.parse_args()
    render_threads_project(args.project_json, lang=args.lang)


if __name__ == "__main__":
    main()
