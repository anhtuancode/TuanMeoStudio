"""Default Style Profile presets and Vietnamese-safe ASCII slug generator."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

try:
    from engine.phase2_common import atomic_json
except ImportError:
    from phase2_common import atomic_json

# Channel brand: only the stickman style is active; other presets stay for old projects/tests.
ACTIVE_STYLE_PRESETS = ("stickman_2d_on_3d",)

# Locked main character (channel mascot "Người Que Giải Mã") — drawn locally by stickman_compositor ($0).
BRAND_MASCOT: dict[str, str] = {
    "id": "nguoi_que_giai_ma",
    "name": "Người Que Giải Mã",
    "role": "Nhân vật chính / linh vật kênh — người dẫn chuyện tò mò, hài hước",
    "appearance": "2D stick figure with a big round pure-white head, thick black outline, cheerful expressive face",
    "hair": "bald round head, no hair",
    "outfit": "bright orange hoodie with hood and drawstrings",
    "accessories": "large round black-rimmed glasses",
    "proportions": "big round head, thin black stick limbs",
    "outfit_type": "hoodie",
    "outfit_color": "#F97316",
    "headgear": "glasses",
}

DEFAULT_STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "roblox_3d_story": {
        "name": "roblox_3d_story",
        "is_preset": True,
        "display_name_vi": "Roblox 3D Kể chuyện",
        "description_vi": "Cốt truyện kịch tính & Twist với nhân vật khối 3D sinh động",
        "style_prefix": (
            "Clean stylized 3D blocky game-avatar animation, smooth matte-gloss plastic blocks "
            "with soft beveled edges, cylindrical toy-like arms and square head, crisp minimalist "
            "cartoon facial decal with large expressive eyes and clear eyebrow emotion."
        ),
        "style_suffix": (
            "vertical 9:16 aspect ratio, portrait composition, full-bleed edge-to-edge framing, "
            "clear lower third safe area for subtitles, no logo, no UI overlay, no watermark."
        ),
        "visual_style": {
            "graphics": (
                "Clean stylized 3D blocky plastic game-avatar character, smooth matte-gloss plastic "
                "blocks with soft beveled edges, cylindrical arms and square head, crisp minimalist "
                "cartoon facial decal"
            ),
            "lighting": (
                "bright colorful stylized 3D daylight for hook and setup shifting to moody twilight, "
                "eerie neon glow, dramatic rain reflections, and high-contrast rim lighting for tension and twist"
            ),
            "palette": ["#DC2626", "#2563EB", "#F59E0B", "#1E293B", "#F8FAFC"],
            "negative_prompt": (
                "Roblox logo, game UI, HUD, chat box, username tag, realistic human skin, "
                "realistic human hands, photorealistic face, uncanny valley, blurry, text, "
                "watermark, letterbox, black bars, cropped head"
            ),
            "style_prefix": (
                "Clean stylized 3D blocky game-avatar animation, smooth matte-gloss plastic blocks "
                "with soft beveled edges, cylindrical toy-like arms and square head, crisp minimalist "
                "cartoon facial decal with large expressive eyes and clear eyebrow emotion."
            ),
            "style_suffix": (
                "vertical 9:16 aspect ratio, portrait composition, full-bleed edge-to-edge framing, "
                "clear lower third safe area for subtitles, no logo, no UI overlay, no watermark."
            ),
        },
        "pacing": {
            "scene_count": 8,
            "average_scene_seconds": 3.8,
            "motions": ["zoom_in", "zoom_out", "pan_left", "pan_right", "shake"],
        },
        "storytelling": {
            "hook": "Weird-rule premise ('Ở thế giới này...') or sudden visual mystery within 3 seconds",
            "structure": "hook -> setup -> rising_tension -> twist -> loop_ending",
            "twist": "Unexpected emotional or dramatic reveal that recontextualizes the opening hook",
            "tone": "suspenseful_to_heartwarming",
        },
        "audio_subtitle": {
            "voiceRate": "+12%",
            "voice": "vi-VN-NamMinhNeural",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["danger", "mystery", "emotion", "numbers"],
        },
        "lighting_shift_rules": {
            "hook_setup": "bright colorful stylized 3D town/school/street, crisp daylight, clean soft shadows, inviting vibrant palette",
            "tension_twist": "moody twilight, eerie neon glow, dramatic rain reflections, high-contrast rim lighting",
        },
        "camera_rules": [
            "tracking shot",
            "slow dolly-in",
            "dramatic whip-zoom to face reaction",
            "wide two-shot establishing",
            "low-angle hero shot",
        ],
        "video_prompt_rules": (
            "Continue smoothly from the previous scene layout and character position with dynamic 3D camera "
            "motion (tracking shot, slow dolly-in, or whip-zoom reaction), keeping smooth beveled toy-like "
            "plastic proportions and expressive cartoon facial decals. No game UI, no logo, no text."
        ),
    },
    "tech_ai": {
        "name": "tech_ai",
        "is_preset": True,
        "visual_style": {
            "graphics": "Stylized 3D Pixar-inspired clean futuristic tech illustration, sleek glass UI",
            "lighting": "bright minimalist studio light with indigo #4F46E5 and cyan #22D3EE accents",
            "palette": ["#F8FAFC", "#4F46E5", "#22D3EE", "#0F172A", "#10B981"],
            "negative_prompt": "text, letters, numbers, watermark, clutter, low resolution, noisy",
        },
        "pacing": {
            "scene_count": 8,
            "average_scene_seconds": 4.0,
            "motions": ["zoom_in", "zoom_out", "pan_left", "pan_right", "shake"],
        },
        "storytelling": {
            "hook": "Bold surprising AI or tech fact within the first 2 seconds",
            "structure": "shock_hook -> simple explanation -> real-world impact -> open question CTA",
            "twist": "Practical limitation or surprising real-life benefit viewers did not expect",
            "tone": "curious_modern_energetic",
        },
        "audio_subtitle": {
            "voiceRate": "+12%",
            "voice": "vi-VN-NamMinhNeural",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["ai_terms", "stats", "warnings", "cta"],
        },
    },
    "mystery_fact": {
        "name": "mystery_fact",
        "is_preset": True,
        "visual_style": {
            "graphics": "Stylized 3D cinematic documentary CGI illustration with rich atmospheric depth",
            "lighting": "dramatic high-contrast chiaroscuro mystery lighting transitioning to golden dawn",
            "palette": ["#0F172A", "#1E3A8A", "#CA8A04", "#38BDF8", "#F1F5F9"],
            "negative_prompt": "text, subtitles, watermark, modern UI, flat lighting, blurry",
        },
        "pacing": {
            "scene_count": 8,
            "average_scene_seconds": 4.2,
            "motions": ["zoom_in", "zoom_out", "pan_left", "pan_right", "shake"],
        },
        "storytelling": {
            "hook": "Real historical enigma or unbelievable scientific mystery in the first 3 seconds",
            "structure": "mystery_hook -> clues -> escalation -> scientific explanation or lingering wonder",
            "twist": "Real-world scientific answer or mind-blowing historical detail",
            "tone": "cinematic_mysterious_documentary",
        },
        "audio_subtitle": {
            "voiceRate": "+12%",
            "voice": "vi-VN-NamMinhNeural",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["dates", "places", "clues", "reveal"],
        },
    },
    "short_tutorial": {
        "name": "short_tutorial",
        "is_preset": True,
        "visual_style": {
            "graphics": "Clean 3D isometric studio illustration with crisp geometric icons and high contrast",
            "lighting": "bright even daylight studio lighting with clean soft shadows",
            "palette": ["#F8FAFC", "#4F46E5", "#16A34A", "#F59E0B", "#1E293B"],
            "negative_prompt": "text, gibberish letters, watermark, cluttered background, blurry",
        },
        "pacing": {
            "scene_count": 8,
            "average_scene_seconds": 3.5,
            "motions": ["zoom_in", "pan_left", "pan_right", "zoom_out"],
        },
        "storytelling": {
            "hook": "Pain-point question or instant time-saving promise in 2 seconds",
            "structure": "problem_hook -> 3 clear actionable steps -> quick result -> save/follow CTA",
            "twist": "Bonus pro tip that multiplies the result effortlessly",
            "tone": "clear_practical_friendly",
        },
        "audio_subtitle": {
            "voiceRate": "+12%",
            "voice": "vi-VN-NamMinhNeural",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["steps", "shortcuts", "results", "tips"],
        },
    },
    "minecraft_3d_story": {
        "name": "minecraft_3d_story",
        "is_preset": True,
        "visual_style": {
            "graphics": "3D Minecraft voxel blocky CGI animation, sharp block textures, dynamic shaders, clean depth of field",
            "lighting": "volumetric cinematic sunlight and glowing torch/lantern accents shifting to dramatic twilight twist",
            "palette": ["#10B981", "#0F172A", "#F59E0B", "#38BDF8", "#F8FAFC"],
            "negative_prompt": "text, subtitles, watermark, HUD overlay, blurry, photorealistic human faces, morphing, extra limbs",
        },
        "pacing": {
            "scene_count": 10,
            "average_scene_seconds": 3.8,
            "motions": ["zoom_in", "zoom_out", "pan_left", "pan_right", "shake"],
        },
        "storytelling": {
            "hook": "Immediate 3-second visual mystery or surprising Minecraft discovery",
            "structure": "hook -> setup -> rising_tension -> twist -> loop_ending",
            "twist": "Clever family-friendly plot twist that loops cleanly back to scene 1",
            "tone": "cinematic_adventurous_suspenseful",
        },
        "audio_subtitle": {
            "voiceRate": "+12%",
            "voice": "vi-VN-NamMinhNeural",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["danger", "mystery", "items", "twist"],
        },
    },
    "stickman_2d_on_3d": {
        "name": "stickman_2d_on_3d",
        "is_preset": True,
        "composite_mode": "stickman_2d_over_3d_bg",
        "display_name_vi": "Người Que Giải Mã (2D Cartoon)",
        "brand_mascot": BRAND_MASCOT,
        "description_vi": "Nền 2D hoạt hình phẳng sạch đẹp + nhân vật Người Que Giải Mã đồng bộ bối cảnh",
        "style_prefix": (
            "Clean flat 2D vector cartoon animation background illustration, bold simple shapes, "
            "cel-shaded flat colors, crisp daylight or warm cozy indoor lighting, uncluttered composition, "
            "eye-level straight-on camera perspective, clear flat horizontal ground plane in lower quarter."
        ),
        "style_suffix": (
            "empty flat 2D cartoon background only, zero people, no characters, no humans, "
            "no stick figures, open clear foreground floor space for character compositing, "
            "no signage, no storefront lettering, no readable text, vertical 9:16 portrait, full-bleed edge-to-edge framing."
        ),
        "visual_style": {
            "composite_mode": "stickman_2d_over_3d_bg",
            "graphics": (
                "Clean flat 2D vector cartoon animation background with cel-shaded colors designed for "
                "flat 2D stick-figure compositing (zero people inside the background)"
            ),
            "lighting": (
                "crisp daylight, warm cozy indoor light, clean modern flat studio, "
                "or warm amber sunset/dusk (never harsh magenta cyberpunk neon)"
            ),
            "palette": ["#F97316", "#0EA5E9", "#14B8A6", "#FFFFFF", "#0F172A"],
            "negative_prompt": (
                "3D render, photorealistic, neon cyberpunk, heavy magenta pink lighting, macro close-up object filling frame, "
                "giant smartphone floor, abstract background, floating void, top-down angle, distorted "
                "perspective, people, person, human, character, stick figure, stickman, doll, toy figure, "
                "crowd, silhouette, mannequin, signage, storefront lettering, readable words, cluttered text, "
                "gibberish letters, watermark, logo, letterbox, black bars, blurry, low contrast"
            ),
            "style_prefix": (
                "Bright natural stylized 3D animated environment (clean Blender/Pixar storybook diorama style), "
                "soft global illumination, crisp daylight or warm cozy indoor lighting, clean pastel-to-vibrant "
                "natural colors, soft atmospheric depth, painterly stylized textures, uncluttered composition, "
                "eye-level straight-on camera perspective, flat horizontal ground plane in lower third."
            ),
            "style_suffix": (
                "empty stylized 3D environment only, zero people, no characters, no humans, "
                "no stick figures, open clear foreground floor space for a human-scale character, "
                "bright clean stylized 3D animation lighting, vertical 9:16 portrait, full-bleed edge-to-edge framing."
            ),
        },
        "pacing": {
            "scene_count": 10,
            "average_scene_seconds": 3.6,
            "motions": ["zoom_in", "zoom_out", "pan_left", "pan_right", "shake"],
        },
        "storytelling": {
            "hook": "Surprising visual paradox, quirky science/AI question, or funny dilemma within 2 seconds",
            "structure": "hook -> setup -> rising_tension -> twist -> loop_ending",
            "twist": "Clever visual explanation or memorable twist with expressive 2D reaction",
            "tone": "witty_curious_explainer_fast",
        },
        "audio_subtitle": {
            "voiceRate": "+12%",
            "voice": "vieneu:Hải Đăng",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["numbers", "science", "twist", "emotion"],
        },
        "camera_rules": [
            "wide_world (eye-level human-scale environment)",
            "medium_scene (eye-level room or indoor human-scale space)",
            "close_reaction (soft bokeh matching scene background)",
            "macro_object_only (3D object/mechanism close-up with zero characters)",
        ],
        "visual_explainer_rules": (
            "Embed knowledge visually inside human-scale 3D props (wall screens, clean displays, glowing data icons, "
            "physical clocks, calendars, gauges). Use macro_object_only with stickman_overlay=[] whenever inspecting "
            "a phone/chip/mechanism up close. Never render long Vietnamese sentences inside images."
        ),
        "video_prompt_rules": (
            "Keep the stick-figure character strictly 2D paper-cutout animated (snappy bounce, expressive lean, "
            "subtle frame-pop) while the 3D camera glides smoothly (push-in or tracking pan) and 3D environment "
            "props, glow, and smoke animate realistically."
        ),
    },
    "tech_3d_cutaway": {
        "name": "tech_3d_cutaway",
        "is_preset": True,
        "display_name_vi": "Giải phẫu Công nghệ 3D",
        "description_vi": "Cắt lớp 3D sắc nét, mô phỏng bên trong AI, chip & thiết bị kiểu Zack D. Films",
        "style_prefix": (
            "Ultra-clean stylized 3D CGI animation render (Blender Cycles / Unreal Engine explainer style), "
            "smooth precision-engineered matte metal, frosted glass, and translucent acrylic cutaway casing, "
            "crisp studio and cinematic rim lighting, subtle subsurface scattering, zero visual clutter."
        ),
        "style_suffix": (
            "vertical 9:16 aspect ratio, portrait composition, full-bleed edge-to-edge framing, "
            "clean uncluttered background, safe space for vertical subtitles, no gibberish text, no logo, no watermark."
        ),
        "visual_style": {
            "graphics": (
                "Ultra-clean stylized 3D CGI cutaway explainer render with matte metal, frosted glass, "
                "and translucent acrylic casing revealing internal tech mechanisms"
            ),
            "lighting": (
                "crisp studio and cinematic rim lighting with subtle subsurface scattering; "
                "cyan #06B6D4 and indigo #4F46E5 for data flow, orange-red #F97316/#EF4444 for alerts/heat, "
                "gold #FACC15 for breakthrough"
            ),
            "palette": ["#06B6D4", "#4F46E5", "#F97316", "#EF4444", "#FACC15"],
            "negative_prompt": (
                "messy gibberish text, unreadable UI letters, dark muddy cyberpunk clutter, "
                "creepy realistic face, deformed hands, 2d flat clip art, messy wires, low poly, "
                "blurry, watermark, logo, letterbox, black bars"
            ),
            "style_prefix": (
                "Ultra-clean stylized 3D CGI animation render (Blender Cycles / Unreal Engine explainer style), "
                "smooth precision-engineered matte metal, frosted glass, and translucent acrylic cutaway casing, "
                "crisp studio and cinematic rim lighting, subtle subsurface scattering, zero visual clutter."
            ),
            "style_suffix": (
                "vertical 9:16 aspect ratio, portrait composition, full-bleed edge-to-edge framing, "
                "clean uncluttered background, safe space for vertical subtitles, no gibberish text, no logo, no watermark."
            ),
        },
        "pacing": {
            "scene_count": 10,
            "average_scene_seconds": 3.6,
            "motions": ["zoom_in", "zoom_out", "pan_left", "pan_right", "shake"],
        },
        "storytelling": {
            "hook": "Surprising inside-look question ('Điều gì thật sự xảy ra bên trong...' / 'Tại sao...') in 2 seconds",
            "structure": "hook -> setup -> rising_tension -> twist -> loop_ending",
            "twist": "Clear visual mechanism reveal or breakthrough golden insight",
            "tone": "crisp_curious_tech_explainer",
        },
        "audio_subtitle": {
            "voiceRate": "+12%",
            "voice": "vi-VN-NamMinhNeural",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["tech_terms", "numbers", "warnings", "breakthrough"],
        },
        "camera_rules": [
            "macro cutaway close-up",
            "isometric 3D diorama overview",
            "exploded-view floating components",
            "before-and-after split visual",
            "smooth 3D push-in inside the device",
        ],
        "visual_explainer_rules": (
            "Visualize abstract tech/AI concepts as split or translucent 3D cutaway models showing internal "
            "mechanisms. Use cyan (#06B6D4)/indigo (#4F46E5) for normal data flow, orange/red (#F97316/#EF4444) "
            "for heat/warnings/bottlenecks, and gold (#FACC15) for breakthroughs. Never put Vietnamese text "
            "on device screens; allow only clean icons, light pulses, or short codes such as 99%, 3nm, AI."
        ),
        "video_prompt_rules": (
            "Use precise smooth mechanical 3D motion (smooth exploded-view assembly, glowing cyan data pulses "
            "flowing through transparent circuits, slow cinematic orbital macro camera, heat particles rising "
            "cleanly). Maintain calm controlled speed with zero chaotic camera shake."
        ),
    },
    "whiteboard_sketch": {
        "name": "whiteboard_sketch",
        "is_preset": True,
        "render_mode": "code_whiteboard",
        "display_name_vi": "Bảng trắng vẽ tay ($0)",
        "description_vi": "Bút mực tự vẽ sơ đồ trực tiếp theo giọng đọc — 0 tốn API ảnh, cực hợp giải thích",
        "style_prefix": (
            "Minimalist hand-drawn whiteboard sketch on crisp warm white paper #FDFDFC with extremely "
            "faint square grid, organic black ink strokes, clean rounded cards and arrows, restrained "
            "orange and cyan emphasis."
        ),
        "style_suffix": (
            "vertical 9:16 portrait, uncluttered top and middle safe area above bottom subtitles, "
            "zero clutter, zero watermark."
        ),
        "visual_style": {
            "graphics": (
                "Pure-code live whiteboard sketch animation on warm white paper #FDFDFC with faint grid "
                "and organic black ink strokes (zero AI image API calls)"
            ),
            "lighting": "clean even flat daylight paper aesthetic with bold high-contrast ink",
            "palette": ["#FDFDFC", "#0F172A", "#4F46E5", "#0EA5E9", "#F97316"],
            "negative_prompt": "3d render, dark background, photorealistic, cluttered text, messy overlap, watermark, black bars",
            "style_prefix": (
                "Minimalist hand-drawn whiteboard sketch on crisp warm white paper #FDFDFC with extremely "
                "faint square grid, organic black ink strokes, clean rounded cards and arrows, restrained "
                "orange and cyan emphasis."
            ),
            "style_suffix": (
                "vertical 9:16 portrait, uncluttered top and middle safe area above bottom subtitles, "
                "zero clutter, zero watermark."
            ),
        },
        "pacing": {
            "scene_count": 8,
            "average_scene_seconds": 4.0,
            "motions": ["zoom_in", "zoom_out"],
        },
        "storytelling": {
            "hook": "Clear counter-intuitive question or 3-step visual breakdown in 2 seconds",
            "structure": "hook -> setup -> rising_tension -> twist -> loop_ending",
            "twist": "Crisp visual diagram revealing the hidden cause-and-effect relationship",
            "tone": "clear_insightful_friendly",
        },
        "audio_subtitle": {
            "voiceRate": "+12%",
            "voice": "vi-VN-NamMinhNeural",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["steps", "numbers", "concepts", "twist"],
        },
    },
    "historical_storybook": {
        "name": "historical_storybook",
        "is_preset": True,
        "display_name_vi": "Lịch sử & Cổ tích Tranh vẽ",
        "description_vi": "Tranh kể chuyện lịch sử & series dài tập có chiều sâu, ánh sáng điện ảnh ấm áp",
        "style_prefix": (
            "Painterly stylized 2D/3D historical storybook illustration, clean cel-shaded brushwork, "
            "rich atmospheric lighting, authentic era-specific architecture and wardrobe, warm ochre, "
            "deep slate blue, and amber highlights, uncluttered cinematic composition."
        ),
        "style_suffix": (
            "vertical 9:16 portrait composition, full-bleed edge-to-edge framing, clean lower third "
            "safe area for subtitles, no modern UI, no readable text, no logo, no watermark."
        ),
        "visual_style": {
            "graphics": (
                "Painterly historical storybook cartoon illustration with clean cel shading, expressive "
                "silhouettes, and rich era-specific settings"
            ),
            "lighting": "warm golden hour sunlight, lantern-lit interiors, and dramatic deep-blue dusk for historical twists",
            "palette": ["#B45309", "#1E3A5F", "#F59E0B", "#E7E5E4", "#1C1917"],
            "negative_prompt": "modern smartphone, neon cyberpunk, HUD, subtitles, gibberish text, photorealistic uncanny face, watermark, logo, letterbox, black bars, blurry",
            "style_prefix": (
                "Painterly stylized 2D/3D historical storybook illustration, clean cel-shaded brushwork, "
                "rich atmospheric lighting, authentic era-specific architecture and wardrobe, warm ochre, "
                "deep slate blue, and amber highlights, uncluttered cinematic composition."
            ),
            "style_suffix": (
                "vertical 9:16 portrait composition, full-bleed edge-to-edge framing, clean lower third "
                "safe area for subtitles, no modern UI, no readable text, no logo, no watermark."
            ),
        },
        "pacing": {
            "scene_count": 10,
            "average_scene_seconds": 4.2,
            "motions": ["zoom_in", "zoom_out", "pan_left", "pan_right"],
        },
        "storytelling": {
            "hook": "Vivid historical turning point or forgotten mystery in the first 3 seconds",
            "structure": "hook -> setup -> rising_tension -> twist -> loop_ending",
            "twist": "Human consequence or ironic historical reveal connecting back to the opening scene",
            "tone": "cinematic_warm_documentary",
        },
        "audio_subtitle": {
            "voiceRate": "+8%",
            "voice": "vi-VN-NamMinhNeural",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["dates", "places", "figures", "twist"],
        },
    },
    "paper_stop_motion": {
        "name": "paper_stop_motion",
        "is_preset": True,
        "display_name_vi": "Cắt giấy Thủ công 3D",
        "description_vi": "Mô hình giấy cắt nhiều lớp nổi khối — cực hợp ẩn dụ, bí ẩn & cú lật nghệ thuật",
        "style_prefix": (
            "Tactile handcrafted layered paper-cut stop-motion diorama, thick textured matte cardstock "
            "layers with realistic soft drop shadows between depth planes, warm miniature studio "
            "spotlighting, charming artisanal papercraft props."
        ),
        "style_suffix": (
            "vertical 9:16 portrait composition, full-bleed edge-to-edge framing, clean shallow depth "
            "of field, safe space for lower subtitles, no glossy plastic, no readable text, no watermark."
        ),
        "visual_style": {
            "graphics": (
                "Handcrafted layered paper-cut stop-motion diorama with textured cardstock depth planes "
                "and crisp miniature shadows"
            ),
            "lighting": "warm angled miniature tabletop spotlighting creating soft layered paper drop shadows and cozy depth",
            "palette": ["#F5F0E6", "#E07A5F", "#3D405B", "#81B29A", "#F2CC8F"],
            "negative_prompt": "glossy plastic, neon cyberpunk, photorealistic human skin, digital flat clip art, messy text, watermark, logo, letterbox, black bars, blurry",
            "style_prefix": (
                "Tactile handcrafted layered paper-cut stop-motion diorama, thick textured matte cardstock "
                "layers with realistic soft drop shadows between depth planes, warm miniature studio "
                "spotlighting, charming artisanal papercraft props."
            ),
            "style_suffix": (
                "vertical 9:16 portrait composition, full-bleed edge-to-edge framing, clean shallow depth "
                "of field, safe space for lower subtitles, no glossy plastic, no readable text, no watermark."
            ),
        },
        "pacing": {
            "scene_count": 8,
            "average_scene_seconds": 3.8,
            "motions": ["zoom_in", "zoom_out", "pan_left", "pan_right"],
        },
        "storytelling": {
            "hook": "Strong visual metaphor made of layered paper unfolding in the first 2 seconds",
            "structure": "hook -> setup -> rising_tension -> twist -> loop_ending",
            "twist": "Unexpected layer revealed underneath the surface metaphor",
            "tone": "tactile_poetic_curious",
        },
        "audio_subtitle": {
            "voiceRate": "+10%",
            "voice": "vi-VN-NamMinhNeural",
            "subtitle_style": "bold_centered_highlight",
            "highlight_groups": ["metaphor", "contrast", "twist", "emotion"],
        },
    },
}


def seed_default_styles(styles_dir: Path, only_if_empty: bool = False) -> list[str]:
    """Create missing default preset style files without overwriting existing ones."""
    styles_dir.mkdir(parents=True, exist_ok=True)
    if only_if_empty and any(styles_dir.glob("*.json")):
        return []
    created: list[str] = []
    for name in ACTIVE_STYLE_PRESETS:
        payload = DEFAULT_STYLE_PRESETS[name]
        target = styles_dir / f"{name}.json"
        if not target.is_file():
            atomic_json(target, payload)
            created.append(name)
    return created


def slugify_vi(text: str, existing_slugs: set[str] | None = None, max_len: int = 40) -> str:
    """Convert Vietnamese or arbitrary text into a unique ASCII snake_case project slug (<= max_len)."""
    import hashlib

    raw = str(text or "").strip().replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", raw)
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii").lower()
    raw_base = re.sub(r"[^a-z0-9]+", "_", ascii_only).strip("_")
    if not raw_base or not raw_base[0].isalnum():
        raw_base = "project"

    hash_reserve = 5  # "_" + 4 hex chars
    cut_limit = max(1, max_len - hash_reserve)
    if len(raw_base) > cut_limit:
        prefix = raw_base[:cut_limit]
        if "_" in prefix and len(raw_base) > cut_limit and raw_base[cut_limit] != "_":
            trimmed = prefix.rsplit("_", 1)[0].rstrip("_")
            if trimmed:
                prefix = trimmed
        else:
            prefix = prefix.rstrip("_")
        suffix = hashlib.sha256(raw_base.encode("utf-8")).hexdigest()[:4]
        base = f"{prefix}_{suffix}" if prefix else f"p_{suffix}"
    else:
        base = raw_base

    taken = {s.lower() for s in (existing_slugs or set())}
    if base.lower() not in taken:
        return base
    idx = 2
    while True:
        dedup_suffix = f"_{idx}"
        head = base[: max(1, max_len - len(dedup_suffix))].rstrip("_") or "p"
        candidate = f"{head}{dedup_suffix}"
        if candidate.lower() not in taken:
            return candidate
        idx += 1
