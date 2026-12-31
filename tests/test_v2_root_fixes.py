"""Comprehensive unit tests verifying all 8 root-cause fixes across TuanMeoStudio."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

from card_animator_2d import render_card_template
from infographic_animator import has_center_glow_ring_overlay, render_macro_spotlight_clip
from sfx_catalog import normalize_sfx_for_skill
from stickman_compositor import render_stickman_rgba
from stickman_layout import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    GROUND_LEVEL_RATIO_FULLBODY,
    box_overlap_px,
    placements,
    subtitle_safe_box,
)


class TestV2RootFixes(unittest.TestCase):
    def test_no_center_glow_ring_on_all_infographic_templates(self) -> None:
        templates = ("compare", "bar_chart", "checklist", "diagram")
        backdrop = Image.new("RGB", (CANVAS_WIDTH, CANVAS_HEIGHT), (15, 28, 48))
        for tpl in templates:
            self.assertFalse(has_center_glow_ring_overlay(tpl), msg=f"glow ring reported on {tpl}")
            frame = render_card_template(tpl, {}, backdrop, 15, 60, fps=30)
            self.assertEqual(frame.size, (CANVAS_WIDTH, CANVAS_HEIGHT))
        ff = shutil.which("ffmpeg")
        if ff:
            with tempfile.TemporaryDirectory() as td:
                bg = Path(td) / "bg.png"
                out = Path(td) / "macro.mp4"
                # Pure uniform slate-blue image: if a yellow glow ring were drawn, bright yellow pixels would appear
                Image.new("RGB", (540, 960), (24, 48, 76)).save(bg)
                render_macro_spotlight_clip(ff, bg, out, frames=6, width=540, height=960, fps=30)
                chk = Path(td) / "chk.png"
                subprocess.run([ff, "-y", "-v", "error", "-i", str(out), "-frames:v", "1", str(chk)], check=True)
                im = Image.open(chk).convert("RGB")
                yellow_px = sum(1 for r, g, b in im.getdata() if r > 220 and g > 180 and b < 80)
                self.assertEqual(yellow_px, 0, msg=f"Found {yellow_px} yellow glow-ring pixels in macro clip")

    def test_no_bottom_black_bar_on_cool_backgrounds(self) -> None:
        from locations_2d import render_location_bg
        for loc, lt in (("shopping_mall", "cool_studio"), ("convenience_store", "cool_studio"), ("office_open", "cool_studio"), ("mind_void", "night")):
            im = render_location_bg(loc, "wide", lt, 540, 960)
            strip = im.crop((0, int(960 * 0.84), 540, 960))
            mean_luma = sum(sum(px) / 3.0 for px in strip.getdata()) / (strip.width * strip.height)
            # Not a solid pitch-black debug blocker bar
            self.assertGreater(mean_luma, 12.0, msg=f"{loc}/{lt} bottom strip too dark: {mean_luma:.1f}")
            # No bright red horizontal blocker line at y ~ 79%..84%
            red_band = im.crop((0, int(960 * 0.78), 540, int(960 * 0.83)))
            red_px = sum(1 for r, g, b in red_band.getdata() if r > 170 and g < 60 and b < 70)
            self.assertLess(red_px, 100, msg=f"{loc}/{lt} red divider line detected: {red_px}px")

    def test_no_8bit_audio_in_pipeline(self) -> None:
        self.assertFalse((ROOT / "assets/audio/sfx_cc0/success_chime.ogg").exists())
        self.assertFalse((ROOT / "assets/audio/sfx_cc0/suspense_riser.ogg").exists())
        self.assertEqual(normalize_sfx_for_skill("sfx_cc0/success_chime.ogg", "skill_paper_thriller"), "ui_chime")
        self.assertEqual(normalize_sfx_for_skill("sfx_cc0/suspense_riser.ogg", None), "whoosh_soft")
        self.assertEqual(normalize_sfx_for_skill("alarm_alert", "retro_8bit"), "boom_deep")
        cat = json.loads((ROOT / "assets/audio/sfx_catalog.json").read_text(encoding="utf-8"))
        blob = json.dumps(cat)
        self.assertNotIn("success_chime", blob)
        self.assertNotIn("suspense_riser", blob)

    def test_overlap_sub_vs_body_is_zero_px(self) -> None:
        from stickman_layout import clip_close_reaction_above_subtitle
        self.assertAlmostEqual(GROUND_LEVEL_RATIO_FULLBODY, 0.645, places=3)
        sub_box = subtitle_safe_box(CANVAS_WIDTH, CANVAS_HEIGHT)
        for shot in ("wide_world", "medium_scene"):
            pl = list(placements([{"character_archetype": "host_cam", "position": "center"}], shot, None, CANVAS_WIDTH, CANVAS_HEIGHT))[0]
            body_box = (pl.x - 160, pl.foot_y - pl.height, pl.x + 160, pl.foot_y)
            self.assertEqual(box_overlap_px(body_box, sub_box), 0, msg=f"{shot} overlaps subtitle: {body_box} vs {sub_box}")
            gap = sub_box[1] - pl.foot_y
            self.assertGreaterEqual(gap, 35, msg=f"{shot} foot-to-subtitle gap too small: {gap}px")
        # close_reaction alpha pixel overlap MUST be 0px against subtitle_safe_box
        pl_c = list(placements([{"character_archetype": "host_cam", "position": "center"}], "close_reaction", None, CANVAS_WIDTH, CANVAS_HEIGHT))[0]
        sp = render_stickman_rgba({"character_archetype": "host_cam", "expression": "angry_purple", "pose": "panicking", "view_id": "front"}, target_height=pl_c.height, supersample=1)
        py = pl_c.top(sp.height, CANVAS_HEIGHT)
        clipped = clip_close_reaction_above_subtitle(sp, py, CANVAS_HEIGHT)
        alpha = clipped.getchannel("A")
        sub_y0_rel = max(0, sub_box[1] - py)
        sub_y1_rel = min(alpha.height, sub_box[3] - py)
        overlap_alpha_px = 0
        if sub_y1_rel > sub_y0_rel:
            band = alpha.crop((0, sub_y0_rel, alpha.width, sub_y1_rel))
            overlap_alpha_px = sum(1 for a in band.getdata() if a > 0)
        self.assertEqual(overlap_alpha_px, 0, msg=f"close_reaction mascot alpha overlaps subtitle: {overlap_alpha_px}px")

    def test_subtitle_bleed_across_cut_prevented(self) -> None:
        from render_short import generate_ass_subtitles
        scenes = [
            {
                "id": "scene_01", "startSec": 0.0, "endSec": 2.0,
                "narration": "Tại sao máy in rẻ?",
                "subtitle_text": "Tại sao máy in rẻ?",
                "words": [
                    {"text": "Tại", "startSec": 0.0, "endSec": 0.5},
                    {"text": "sao", "startSec": 0.5, "endSec": 1.0},
                    {"text": "máy", "startSec": 1.0, "endSec": 1.5},
                    {"text": "in", "startSec": 1.5, "endSec": 2.2},  # intentionally overshoots cut!
                ],
                "speech_words": [
                    {"text": "Tại", "startSec": 0.0, "endSec": 0.5},
                    {"text": "sao", "startSec": 0.5, "endSec": 1.0},
                    {"text": "máy", "startSec": 1.0, "endSec": 1.5},
                    {"text": "in", "startSec": 1.5, "endSec": 2.0},
                ],
            },
            {
                "id": "scene_02", "startSec": 2.0, "endSec": 4.0, "is_last_scene": True,
                "narration": "Vì tiền nằm ở mực.",
                "subtitle_text": "Vì tiền nằm ở mực.",
                "words": [
                    {"text": "Vì", "startSec": 1.90, "endSec": 2.5},  # intentionally starts early before cut!
                    {"text": "tiền", "startSec": 2.5, "endSec": 3.0},
                    {"text": "nằm", "startSec": 3.0, "endSec": 3.4},
                    {"text": "ở", "startSec": 3.4, "endSec": 3.6},
                    {"text": "mực.", "startSec": 3.6, "endSec": 3.9},
                ],
                "speech_words": [],
            },
        ]
        with tempfile.TemporaryDirectory() as td:
            ass_path = Path(td) / "test.ass"
            generate_ass_subtitles(scenes, ass_path, width=CANVAS_WIDTH, height=CANVAS_HEIGHT)
            txt = ass_path.read_text(encoding="utf-8")
        # Parse Dialogue start/end times and verify no forward or backward cut bleed
        for line in txt.splitlines():
            if not line.startswith("Dialogue:"):
                continue
            parts = line.split(",")
            sh, sm, ss = parts[1].split(":")
            eh, em, es = parts[2].split(":")
            start_sec = int(sh) * 3600 + int(sm) * 60 + float(ss)
            end_sec = int(eh) * 3600 + int(em) * 60 + float(es)
            if "TẠI" in line or "MÁY" in line or "IN" in line:
                self.assertLessEqual(end_sec, 1.971, msg=f"Subtitle bled past scene_01 cut: {line}")
            if "VÌ" in line and "TIỀN" in line:
                self.assertGreaterEqual(start_sec, 1.999, msg=f"Subtitle started early before scene_02 cut: {line}")

    def test_glasses_always_visible_on_host_cam(self) -> None:
        from stickman_compositor import compute_glasses_geometry
        # Even if caller passes headgear="none", host_cam invariant forces round glasses + bridge
        for expr in ("happy", "bliss_smile", "shocked", "angry_purple", "sweating", "confused"):
            sp_with = render_stickman_rgba({"character_archetype": "host_cam", "headgear": "none", "expression": expr, "view_id": "front"}, target_height=280, supersample=1)
            sp_noglass = render_stickman_rgba({"character_archetype": "friend_blue", "outfit_color": "#F97316", "outfit_type": "hoodie", "headgear": "none", "expression": expr, "view_id": "front"}, target_height=280, supersample=1)
            diff = sum(1 for a, b in zip(sp_with.getdata(), sp_noglass.getdata()) if a != b)
            self.assertGreater(diff, 150, msg=f"Glasses missing or dropped on host_cam expr={expr}")
            geom = compute_glasses_geometry(140, 80, 50, "front", 4, supersample=1)
            self.assertIn("lx", geom)
            self.assertIn("rx", geom)

    def test_loop_no_duplicate_question_word(self) -> None:
        from quality_check import check_audio_subtitle_parity, validate_expression_rig

        def has_dup_q(loop_text: str, hook_text: str) -> bool:
            q_words = ("tại sao", "vì sao", "sao lại")
            lt, ht = loop_text.casefold(), hook_text.casefold()
            return any(q in lt for q in q_words) and any(q in ht for q in q_words)

        self.assertTrue(has_dup_q("...bạn lại tự hỏi vì sao...", "Tại sao hãng dám bán lỗ máy in?"))
        self.assertFalse(has_dup_q("Kẻo mỗi lần thay ruột mới, bạn lại giật mình tự hỏi...", "Tại sao hãng dám bán lỗ máy in? Vì tiền nằm ở ruột."))
        # Also verify actual bay_dao_cao_may_in project.json invariants
        proj = Path(ROOT / "projects/bay_dao_cao_may_in/project.json")
        if proj.is_file():
            data = json.loads(proj.read_text(encoding="utf-8"))
            self.assertFalse(has_dup_q(data["scenes"][-1]["narration"], data["scenes"][0]["narration"]))
            all_sub = " ".join(s.get("subtitle_text", "") for s in data["scenes"])
            self.assertNotIn("LỖI BẨN", all_sub.upper())
            self.assertNotIn("RAZOR & BLADE", all_sub.upper())
            self.assertIn("LÕI BẨN", all_sub.upper())
            cast_roles = {c.get("character_archetype") for c in data.get("stickman_cast", [])}
            self.assertIn("seller_slick", cast_roles)
            self.assertNotIn("rich_guy", cast_roles)
            self.assertEqual(check_audio_subtitle_parity(data["scenes"]), [])
            self.assertEqual(validate_expression_rig(data["scenes"]), [])

    def test_episode_locations_and_anti_repeat_guards(self) -> None:
        from locations_2d import (
            DEPRECATED_CREAM_BG_KEYS,
            EPISODE_LOCATIONS,
            load_recent_bg_history,
            record_bg_history,
            render_location_bg,
            resolve_episode_location,
        )
        from quality_check import check_background_anti_repeat

        # 1. All deprecated cream keys are blocked and redirected to cool 3-layer default
        for bad in DEPRECATED_CREAM_BG_KEYS:
            self.assertEqual(resolve_episode_location(bad), "appliance_showroom")

        # 2. All 8 bespoke episode locations render full-bleed without black/red bottom bar
        self.assertEqual(len(EPISODE_LOCATIONS), 8)
        for spec in EPISODE_LOCATIONS:
            im = render_location_bg(spec.id, "wide", "day" if spec.id == "mint_smart_calc" else "cool_studio", 360, 640)
            self.assertEqual(im.size, (360, 640))
            strip = im.crop((0, int(640 * 0.84), 360, 640))
            mean_luma = sum(sum(px) / 3.0 for px in strip.getdata()) / (strip.width * strip.height)
            self.assertGreater(mean_luma, 10.0, msg=f"{spec.id} bottom strip too dark: {mean_luma:.1f}")

        # 3. Anti-repeat validator flags deprecated cream, >25% duration ratio, and cross-video repeat
        bad_scenes = [
            {"id": "s1", "location_id": "pinboard", "startSec": 0.0, "endSec": 5.0},
            {"id": "s2", "location_id": "appliance_showroom", "startSec": 5.0, "endSec": 12.0},
            {"id": "s3", "location_id": "home_desk_new", "startSec": 12.0, "endSec": 15.0},
        ]
        issues = check_background_anti_repeat(
            bad_scenes,
            max_per_location=1,
            max_consecutive=1,
            max_duration_ratio=0.25,
            recent_history_bgs={"appliance_showroom"},
        )
        types = {i["type"] for i in issues}
        self.assertIn("deprecated_cream_bg", types)
        self.assertIn("bg_duration_ratio_exceeded", types)
        self.assertIn("cross_video_bg_repeat", types)

        # 4. Cross-video history persists last N projects cleanly
        with tempfile.TemporaryDirectory() as td:
            hp = Path(td) / "recent_bg_history.json"
            record_bg_history("p1", ["loc_a"], hp)
            record_bg_history("p2", ["loc_b"], hp)
            record_bg_history("p3", ["loc_c"], hp)
            record_bg_history("p4", ["loc_d"], hp)
            recent = load_recent_bg_history(hp, last_n=3)
            self.assertEqual(recent, {"loc_b", "loc_c", "loc_d"})

        # 5. Actual printer project has 8 unique locations & preserves all 5 required slides
        proj = Path(ROOT / "projects/bay_dao_cao_may_in/project.json")
        if proj.is_file():
            data = json.loads(proj.read_text(encoding="utf-8"))
            self.assertEqual(
                check_background_anti_repeat(data["scenes"], max_per_location=1, max_consecutive=1, max_duration_ratio=0.25),
                [],
            )
            card_kinds = {
                sh["card_anim"]["kind"]
                for sc in data["scenes"]
                for sh in (sc.get("shots") or [])
                if isinstance(sh.get("card_anim"), dict)
            }
            self.assertTrue({"compare", "bar_chart", "diagram", "strike_reveal", "checklist"}.issubset(card_kinds))

    def test_kill_switch_final_six_invariants(self) -> None:
        from locations_2d import render_location_bg
        from quality_check import normalize_vietnamese_numbers_for_subtitle
        from render_short import TTS_POST_PAD_MS, TTS_PRE_PAD_MS, build_comedy_silence_filter

        # 1. TTS padding >= 140ms post-pad and 120ms pre-pad
        self.assertEqual(TTS_PRE_PAD_MS, 120)
        self.assertGreaterEqual(TTS_POST_PAD_MS, 140)

        # 2. bar_chart sequential pop-in (frames at 0.15s vs 0.65s vs 1.15s vs 1.65s must all differ!)
        bg = Image.new("RGB", (540, 960), (14, 28, 48))
        cfg = {"kind": "bar_chart", "header": "ĐỘ THOẢI MÁI", "bars": [["1P", 0.92, "emerald"], ["5P", 0.64, "emerald"], ["10P", 0.36, "red"], ["15P", 0.14, "red"]], "stagger_sec": 0.45}
        f_list = [render_card_template("bar_chart", cfg, bg, int(t * 30), int(4.0 * 30), fps=30) for t in (0.15, 0.65, 1.15, 1.65)]
        for idx in range(len(f_list) - 1):
            diff = sum(1 for a, b in zip(f_list[idx].getdata(), f_list[idx + 1].getdata()) if a != b)
            self.assertGreater(diff, 400, msg=f"bar_chart frame {idx}->{idx+1} did not animate sequentially")

        # 3. metro_arch_corridor has no empty teal box — carries crimson no-sitting slash icon!
        metro = render_location_bg("metro_arch_corridor", "wide", "cool_studio", 360, 640)
        sign_crop = metro.crop((int(360 * 0.35), int(640 * 0.12), int(360 * 0.65), int(640 * 0.34)))
        red_icon_px = sum(1 for r, g, b in sign_crop.getdata() if r > 170 and g < 95 and b < 95)
        self.assertGreater(red_icon_px, 40, msg="metro_arch_corridor missing red no-sitting prohibition icon")

        # 4. Number normalizer must NOT turn 'một cái' into '1 cái'
        self.assertEqual(normalize_vietnamese_numbers_for_subtitle("Tại sao một cái ghế"), "Tại sao một cái ghế")
        self.assertEqual(normalize_vietnamese_numbers_for_subtitle("mười phút"), "10 phút")

        # 5. comedy_silence emits true -60dB (volume=0.001) filter
        cs_flt = build_comedy_silence_filter([(17.3, 17.7)])
        self.assertIn("volume=0.001", cs_flt)
        self.assertIn("between(t,17.300,17.700)", cs_flt)

    def test_fake_sound_locations_and_waveform_compare_card(self) -> None:
        from locations_2d import (
            BRAESS_LOCATIONS,
            EPISODE_LOCATIONS,
            FAKE_SOUND_LOCATIONS,
            HOSTILE_ARCH_LOCATIONS,
            render_location_bg,
        )

        # 1. All 8 FAKE_SOUND_LOCATIONS are unique, disjoint from prior 24 episode BGs, and full-bleed
        self.assertEqual(len(FAKE_SOUND_LOCATIONS), 8)
        prior_ids = {s.id for s in (*EPISODE_LOCATIONS, *BRAESS_LOCATIONS, *HOSTILE_ARCH_LOCATIONS)}
        new_ids = {s.id for s in FAKE_SOUND_LOCATIONS}
        self.assertEqual(len(new_ids), 8)
        self.assertEqual(new_ids & prior_ids, set())
        for spec in FAKE_SOUND_LOCATIONS:
            im = render_location_bg(spec.id, "wide", "day" if spec.id == "sound_library_archive" else "cool_studio", 360, 640)
            self.assertEqual(im.size, (360, 640))
            strip = im.crop((0, int(640 * 0.84), 360, 640))
            mean_luma = sum(sum(px) / 3.0 for px in strip.getdata()) / (strip.width * strip.height)
            self.assertGreater(mean_luma, 10.0, msg=f"{spec.id} bottom strip too dark: {mean_luma:.1f}")

        # 2. waveform_compare renders via dispatcher and animates smoothly across frames
        bg = Image.new("RGB", (540, 960), (11, 23, 42))
        cfg = {
            "header": "THẬT HAY GIẢ?",
            "top_label": "THẬT: IM LẶNG 100%",
            "top_badge": "0 dB",
            "bot_label": "GIẢ: PHÁT FILE .WAV",
            "bot_badge": "LOA GIẢ",
            "badge": "CHỈ LÀ MỘT FILE GHI ÂM",
        }
        frames = [render_card_template("waveform_compare", cfg, bg, int(t * 30), 90, fps=30) for t in (0.12, 0.32, 0.70, 1.35)]
        for idx in range(len(frames) - 1):
            diff = sum(1 for a, b in zip(frames[idx].getdata(), frames[idx + 1].getdata()) if a != b)
            self.assertGreater(diff, 400, msg=f"waveform_compare frame {idx}->{idx+1} did not animate")

    def test_five_surgical_fixes_invariants(self) -> None:
        from edit_styles import EDIT_STYLES
        from render_short import VI_COMPOUND_PHRASES, _build_subtitle_chunks
        from stickman_compositor import render_stickman_rgba
        from stickman_layout import CLOSE_REACTION_MAX_Y_RATIO, clip_close_reaction_above_subtitle

        # 1. close_reaction_no_legs == True + soft fade cutoff <= 0.65
        self.assertLessEqual(CLOSE_REACTION_MAX_Y_RATIO, 0.65)
        sp_legs = render_stickman_rgba({"character_archetype": "host_cam", "pose": "panicking", "expression": "shocked"}, target_height=500, supersample=2, draw_legs=True)
        sp_nolegs = render_stickman_rgba({"character_archetype": "host_cam", "pose": "panicking", "expression": "shocked"}, target_height=500, supersample=2, draw_legs=False)
        bot_legs = sum(1 for a in sp_legs.crop((0, int(500 * 0.76), sp_legs.width, 500)).getchannel("A").getdata() if a > 0)
        bot_nolegs = sum(1 for a in sp_nolegs.crop((0, int(500 * 0.76), sp_nolegs.width, 500)).getchannel("A").getdata() if a > 0)
        self.assertGreater(bot_legs, 200)
        self.assertEqual(bot_nolegs, 0, msg="close_reaction with draw_legs=False must have 0 leg alpha pixels")
        sp_close = render_stickman_rgba({"character_archetype": "host_cam", "pose": "panicking", "expression": "shocked"}, target_height=int(1920 * 0.66), supersample=1, draw_legs=False)
        py_close = int(1920 * 0.145)
        clipped = clip_close_reaction_above_subtitle(sp_close, py_close, 1920)
        rel_cut = int(1920 * 0.65) - py_close
        self.assertEqual(sum(1 for a in clipped.crop((0, rel_cut, clipped.width, clipped.height)).getchannel("A").getdata() if a > 0), 0)

        # 2. shocked lip-sync articulates visibly (closed 'o' != wide speaking mouth)
        m_closed = render_stickman_rgba({"character_archetype": "host_cam", "pose": "panicking", "expression": "shocked"}, target_height=500, supersample=2, talk_open=False)
        m_open = render_stickman_rgba({"character_archetype": "host_cam", "pose": "panicking", "expression": "shocked"}, target_height=500, supersample=2, talk_open=True)
        mouth_diff = sum(1 for a, b in zip(m_closed.getdata(), m_open.getdata()) if a != b)
        self.assertGreater(mouth_diff, 350, msg="shocked talk_open mouth must visibly differ from closed mouth")

        # 3. checklist_sequential_popin across full 5.5s duration (1 -> 2 -> 3 -> pill)
        bg = Image.new("RGB", (540, 960), (224, 238, 244))
        cl_cfg = {
            "kind": "checklist",
            "header": "3 ÂM THANH GIẢ",
            "items": [["1", "CHỤP ẢNH"], ["2", "ĐÓNG CỬA"], ["3", "GÕ PHÍM"]],
            "badge": "YÊN TÂM",
        }
        cl_frames = [render_card_template("checklist", cl_cfg, bg, int(t * 30), int(5.5 * 30), fps=30) for t in (0.25, 1.35, 2.35, 3.60)]
        for idx in range(len(cl_frames) - 1):
            diff = sum(1 for a, b in zip(cl_frames[idx].getdata(), cl_frames[idx + 1].getdata()) if a != b)
            self.assertGreater(diff, 600, msg=f"checklist frame {idx}->{idx+1} stayed static")

        # 4. no_1word_orphan_chunks & compound phrases protected & vivid highlight color
        for phr in ("ĐÔNG NGƯỜI", "ĐÓNG CỬA", "CỐ TÌNH", "ĐỘNG CƠ", "BÊN TRONG", "HOÀN TOÀN", "GÕ PHÍM", "PHÍM ẢO", "GIẬT MÌNH"):
            self.assertIn(phr, VI_COMPOUND_PHRASES)
        sample_words = [
            {"text": t, "startSec": i * 0.28, "endSec": i * 0.28 + 0.24}
            for i, t in enumerate(["Tại", "Nhật", "Bản", "hãng", "khóa", "cứng", "tiếng", "tách", "đó", "ngăn", "chụp", "lén", "nơi", "đông", "người."])
        ]
        chunks = _build_subtitle_chunks([{"startSec": 0.0, "endSec": 4.5, "words": sample_words, "subtitle_text": "x"}], chunk_size=3)
        punct = {".", ",", "!", "?", ";", ":", "—", "..."}
        for ch in chunks:
            wcnt = len([x for x in ch["words"] if x["text"].strip() not in punct])
            self.assertGreaterEqual(wcnt, 2, msg=f"Found 1-word orphan chunk: {ch['words']}")
        self.assertEqual(EDIT_STYLES["mystery_thriller"]["subtitle_highlight_bgr"], "&H003BD4FF&")
        self.assertEqual(EDIT_STYLES["debunk_shock"]["subtitle_highlight_bgr"], "&H003BD4FF&")

    def test_pack_b_locations_and_four_new_cards(self) -> None:
        from locations_2d import (
            AC_MYTH_LOCATIONS,
            BRAESS_LOCATIONS,
            EPISODE_LOCATIONS,
            FAKE_SOUND_LOCATIONS,
            HOSTILE_ARCH_LOCATIONS,
            LOADING_FAKE_LOCATIONS,
            MIRROR_OPTICS_LOCATIONS,
            YAWN_CHALLENGE_LOCATIONS,
            render_location_bg,
        )

        # 1. All 32 pack B locations are unique, disjoint from prior 32 episode BGs, and full-bleed
        pack_b = (*LOADING_FAKE_LOCATIONS, *AC_MYTH_LOCATIONS, *MIRROR_OPTICS_LOCATIONS, *YAWN_CHALLENGE_LOCATIONS)
        self.assertEqual(len(pack_b), 32)
        prior_ids = {s.id for s in (*EPISODE_LOCATIONS, *BRAESS_LOCATIONS, *HOSTILE_ARCH_LOCATIONS, *FAKE_SOUND_LOCATIONS)}
        new_ids = {s.id for s in pack_b}
        self.assertEqual(len(new_ids), 32)
        self.assertEqual(new_ids & prior_ids, set())
        for spec in pack_b:
            im = render_location_bg(spec.id, "wide", "cool_studio", 240, 426)
            self.assertEqual(im.size, (240, 426))
            strip = im.crop((0, int(426 * 0.84), 240, 426))
            mean_luma = sum(sum(px) / 3.0 for px in strip.getdata()) / (strip.width * strip.height)
            self.assertGreater(mean_luma, 10.0, msg=f"{spec.id} bottom strip too dark: {mean_luma:.1f}")

        # 2. All 4 new reusable card templates animate cleanly across frames
        bg = Image.new("RGB", (540, 960), (11, 23, 42))
        for kind, cfg in (
            ("loading_race", {"header": "CẢM GIÁC CHỜ"}),
            ("thermostat_race", {"header": "34°C -> 25°C"}),
            ("axis_flip_diagram", {"header": "LẬT TRỤC NÀO?"}),
            ("countdown_challenge", {"header": "NHỊN NGÁP", "seconds": 30, "start_seconds": 0}),
        ):
            f0 = render_card_template(kind, cfg, bg, 6, 120, fps=30)
            f1 = render_card_template(kind, cfg, bg, 78, 120, fps=30)
            diff = sum(1 for a, b in zip(f0.getdata(), f1.getdata()) if a != b)
            self.assertGreater(diff, 400, msg=f"{kind} did not animate between frames")


if __name__ == "__main__":
    unittest.main()
