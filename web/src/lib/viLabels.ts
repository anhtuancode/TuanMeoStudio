import type { QAIssue, SceneItem } from "../types";

const PHASE_LABELS: Record<string, string> = {
  hook_horror: "Mở đầu",
  hook: "Mở đầu",
  setup: "Dẫn nhập",
  tension: "Cao trào",
  rising_tension: "Cao trào",
  twist: "Cú lật",
  payoff: "Chốt ý",
  loop_ending: "Kết vòng lặp",
  cta: "Kêu gọi",
  scene: "Nội dung",
};

const MOTION_LABELS: Record<string, string> = {
  zoom_in: "Phóng to nhẹ",
  zoom_out: "Thu nhỏ dần",
  slow_zoom_in: "Tiến chậm vào",
  punch_in: "Nhấn cận nhanh",
  pan_left: "Lia sang trái",
  pan_right: "Lia sang phải",
  arc_dolly_in: "Lướt sâu vào",
  punch_shake: "Rung nhấn mạnh",
  shake: "Rung nhẹ",
  static: "Giữ khung cố định",
};

const SHOT_LABELS: Record<string, string> = {
  wide_world: "Toàn cảnh",
  medium_scene: "Trung cảnh",
  close_reaction: "Cận mặt biểu cảm",
  macro_object_only: "Cận đồ vật",
};

const SFX_LABELS: Record<string, string> = {
  none: "Không dùng",
  whoosh_soft: "Lướt gió nhẹ",
  soft_whoosh: "Lướt gió nhẹ",
  whoosh_fast: "Lướt gió nhanh",
  paper_flip: "Lật giấy",
  paper_rustle: "Lật giấy",
  boom_deep: "Tiếng trầm nhấn",
  low_boom: "Tiếng trầm nhấn",
  bass_thud: "Tiếng trầm nhấn",
  soft_pop: "Bật nhẹ",
  pop: "Bật nhẹ",
  ui_chime: "Chuông nhẹ",
  ding_idea: "Chuông sáng ý",
  gavel_hit: "Gõ búa gỗ",
  pencil_tick: "Tiếng bút vẽ",
  door_knock: "Gõ cửa gỗ",
  footstep: "Bước chân",
  ui_click: "Nhấn nút nhẹ",
  sparkle: "Lấp lánh",
  coin_money: "Tiếng xu",
  water_splash: "Té nước",
  shock_hit: "Nhấn bất ngờ",
};

const SKILL_LABELS: Record<string, string> = {
  "": "Tự chọn phù hợp nhất",
  psych_explainer: "Người que kể chuyện",
  skill_whiteboard_explainer: "Bảng trắng giải thích",
  mystery_case: "Bí ẩn đêm khuya",
  fast_mythbuster: "Hài chia màn hình",
  skill_meme_story: "Hài chia màn hình",
  skill_amber_retro_noir: "Bí ẩn đêm khuya",
  "que-cafe-2d-on-3d": "Skill 3D (2D-on-3D)",
  skill_paper_thriller: "Kịch tính cắt giấy",
};

export function formatPhaseLabel(phase?: string | null, beat?: string | null): string {
  const key = (beat || phase || "").trim().toLowerCase();
  return PHASE_LABELS[key] || PHASE_LABELS[(phase || "").trim().toLowerCase()] || "Nội dung";
}

export function formatMotionLabel(motion?: string | null): string {
  const key = (motion || "").trim().toLowerCase();
  return MOTION_LABELS[key] || "Chuyển động mượt";
}

export function formatShotLabel(shot?: string | null): string {
  const key = (shot || "").trim().toLowerCase();
  return SHOT_LABELS[key] || "Trung cảnh";
}

export function formatSfxLabel(sfxId?: string | null, fallbackLabel?: string | null): string {
  const key = (sfxId || "").trim().toLowerCase();
  if (SFX_LABELS[key]) return SFX_LABELS[key];
  if (fallbackLabel && fallbackLabel.trim()) return fallbackLabel.trim();
  return "Hiệu ứng nhẹ";
}

export function formatSkillLabel(skillId?: string | null): string {
  const key = (skillId || "").trim().toLowerCase();
  return SKILL_LABELS[key] || "Người que 2D";
}

export function formatSceneNumber(sceneId?: string | null, scenes?: SceneItem[]): string {
  if (!sceneId) return "";
  if (scenes && scenes.length > 0) {
    const idx = scenes.findIndex((s) => s.id === sceneId);
    if (idx >= 0) return `Cảnh ${idx + 1}`;
  }
  const m = sceneId.match(/(\d+)/);
  if (m) return `Cảnh ${Number(m[1])}`;
  return sceneId;
}

export function formatVoiceLabel(voiceId: string, rawLabel?: string): string {
  const id = (voiceId || "").trim();
  const low = id.toLowerCase();
  if (low.includes("thiện minh")) return "Thiện Minh · Kể chuyện trầm ấm";
  if (low.includes("hải đăng")) return "Hải Đăng · Tự nhiên, rõ ràng";
  if (low.includes("adam")) return "Adam · Vui nhộn, hài hước";
  if (low.includes("trúc ly")) return "Trúc Ly · Nữ miền Nam ấm áp";
  if (low.includes("hoaimy") || low.includes("hoài my")) return "Hoài My · Nữ truyền cảm";
  if (low.includes("namminh") || low.includes("nam minh")) return "Nam Minh · Nam chuẩn tin tức";
  const cleaned = (rawLabel || id)
    .replace(/VieNeu\s*Offline\s*\$0/gi, "")
    .replace(/VieNeu-?TTS/gi, "")
    .replace(/\(\$0\)/g, "")
    .replace(/—\s*\(/g, "· (")
    .replace(/\s{2,}/g, " ")
    .trim();
  return cleaned || id;
}

export function formatQaIssueVi(issue: QAIssue, scenes?: SceneItem[]): string {
  const sceneText = issue.scene_id ? ` ở ${formatSceneNumber(issue.scene_id, scenes)}` : "";
  const timeText =
    issue.start != null
      ? ` (${issue.start.toFixed(1)}s${issue.end != null ? ` – ${issue.end.toFixed(1)}s` : ""})`
      : "";
  switch (issue.type) {
    case "silence":
      return `Phát hiện đoạn im lặng ngắn${sceneText}${timeText}`;
    case "black":
      return `Phát hiện khung hình tối đen${sceneText}${timeText}`;
    case "quiet_audio":
      return `Âm thanh hơi nhỏ${sceneText}`;
    case "peak_clipping":
      return `Âm lượng bị quá ngưỡng ở một vài đoạn${sceneText}`;
    case "fast_narration":
      return `Nhịp đọc hơi nhanh${sceneText}`;
    case "subtitle_overflow":
      return `Chữ phụ đề hơi dài tràn khung${sceneText}${timeText}`;
    case "caption_face_risk":
      return `Phụ đề có thể chạm gần mặt nhân vật${sceneText}`;
    case "missing_sfx_anchor":
      return `Chưa khớp mốc hiệu ứng âm thanh${sceneText}`;
    case "extended_last_frame":
      return `Khung hình cuối dừng hơi lâu${sceneText}`;
    case "empty_whiteboard":
      return `Bảng trắng chưa có nội dung${sceneText}`;
    case "background_repetition":
      return `Bối cảnh lặp lại nhiều cảnh liên tiếp`;
    default:
      return `${issue.type}${sceneText}${timeText}`;
  }
}

export function formatDurationClock(sec?: number | null): string {
  if (!sec || !Number.isFinite(sec) || sec <= 0) return "";
  const total = Math.round(sec);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function pipesToNewlines(text?: string | null): string {
  return (text || "").replace(/\s*\|\s*/g, "\n");
}

export function newlinesToPipes(text?: string | null): string {
  return (text || "")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .join(" | ");
}
