import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Smartphone } from "lucide-react";
import { api } from "../../api";
import type { SceneItem, StickmanCastItem, StickmanOverlayItem, VoicePreset } from "../../types";
import { newActor, type StickmanDraft } from "./stickmanDraft";

const roles = {
  host_cam: "Dẫn chuyện · Hoodie cam",
  colleague_showoff: "Đồng nghiệp · Thích thể hiện",
  boss_suit: "Sếp · Vest xanh",
  cashier_calm: "Thu ngân · Tạp dề",
  shipper_fast: "Shipper · Đồng phục xanh",
  seller_slick: "Người bán hàng · Áo khoác",
  rich_guy: "Ông nhà giàu · Mũ cao",
  friend_blue: "Bạn thân · Áo xanh",
  guard_strict: "Bác bảo vệ · Đồng phục",
  bank_teller: "Nhân viên ngân hàng · Vest",
  expert_coat: "Chuyên gia · Áo blouse",
  villain_dark: "Phản diện · Áo đen",
  brain_staff: "Nhân viên não bộ · Hồng",
  crowd_npc: "Đám đông nền",
};

const fields = {
  position: ["Vị trí", { left: "Trái", center: "Giữa", right: "Phải" }],
  facing: ["Hướng nhìn", { left: "Quay trái", right: "Quay phải", front: "Chính diện" }],
  view_id: ["Góc nhân vật (8 góc)", {
    front: "Chính diện",
    three_quarter_left: "Nghiêng 45° trái",
    three_quarter_right: "Nghiêng 45° phải",
    side_left: "Nghiêng 90° trái",
    side_right: "Nghiêng 90° phải",
    back: "Quay lưng",
    top_down: "Nhìn từ trên xuống",
    low_angle: "Nhìn từ dưới lên",
  }],
  pose: ["Tư thế khi nhấn câu", {
    shrug: "Nhún vai",
    standing: "Đứng", sitting: "Ngồi", pointing_up: "Chỉ lên", pointing_side: "Chỉ ngang",
    pushing: "Đẩy", celebrating: "Ăn mừng", panicking: "Hoảng loạn", leaning: "Nghiêng người",
    lying_down: "Nằm", faceplant: "Ngã",
  }],
  expression: ["Biểu cảm (32 trạng thái)", {
    neutral: "Bình thản", focused: "Tập trung", bored: "Chán", impatient: "Mất kiên nhẫn",
    happy: "Sung sướng", bliss_smile: "Mỉm cười", smug: "Đắc ý", scheming: "Cười gian",
    suspicious: "Nghi ngờ", confused: "Bối rối", hesitant: "Ngập ngừng", sweating: "Đổ mồ hôi",
    startled: "Giật mình", shocked: "Mở to mắt", jaw_drop: "Há miệng", frozen: "Chết lặng",
    frowning: "Cau mày", grit_teeth: "Nghiến răng", blushing_mad: "Đỏ mặt", angry_purple: "Bùng nổ tím mặt",
    eyes_down: "Cụp mắt", pout: "Méo miệng", sighing: "Thở dài", slumped: "Bất lực",
    side_eye: "Liếc mắt", calculating: "Tính toán", hopeful: "Hy vọng", eureka: "Chợt nhận ra",
    awkward_smile: "Cười gượng", pleading: "Giả vờ bình tĩnh", embarrassed: "Quê độ", wink: "Nháy mắt",
    cold_bot: "Vô cảm (cũ)",
  }],
  prop: ["Đạo cụ", {
    none: "Không", phone: "Điện thoại", bulb: "Bóng đèn", magnifier: "Kính lúp",
    pointer_stick: "Que chỉ", book: "Sách", coffee: "Cà phê", stamp: "Con dấu",
    invoice: "Hóa đơn", blueprint: "Bản vẽ", car_key: "Chìa khóa", frying_pan: "Chảo", remote: "Điều khiển",
  }],
} as const;

const select = "block w-full min-w-0 rounded-lg bg-white border border-[#E2E8F0] px-2 py-1.5 text-xs text-[#0F172A]";

export default function StickmanEditor({ slug, scene, cast, draft, onChange, narration, subtitle, shot, voices, motion }: {
  voices: VoicePreset[];
  motion: string;
  slug: string;
  scene: SceneItem;
  cast: StickmanCastItem[];
  draft: StickmanDraft;
  onChange: (draft: StickmanDraft) => void;
  narration: string;
  subtitle: string;
  shot: string;
}) {
  const [show, setShow] = useState(false);
  const actors = draft.stickman_overlay ?? [];
  const roleOf = (a: StickmanOverlayItem) => a.character_archetype ??
    cast.find(c => c.id === a.character_id)?.character_archetype;
  const leads = actors.filter(a => roleOf(a) !== "crowd_npc");
  const canAdd = (role?: string) => role === "crowd_npc" ? actors.length === leads.length : leads.length < 2;
  const available = cast.filter(c => !actors.some(a => a.character_id === c.id) && canAdd(c.character_archetype));
  const presets = Object.entries(roles).filter(([role]) =>
    canAdd(role) && !actors.some(a => roleOf(a) === role || a.character_id === role) &&
    !cast.some(c => c.character_archetype === role || c.id === role));
  const [payload, setPayload] = useState({ ...draft, narration, subtitle_text: subtitle, shot_type: shot, motion });
  useEffect(() => {
    if (!show) return;
    const timer = window.setTimeout(() => {
      setPayload({ ...draft, narration, subtitle_text: subtitle, shot_type: shot, motion });
    }, 200);
    return () => window.clearTimeout(timer);
  }, [show, draft, narration, subtitle, shot, motion]);
  const preview = useQuery({
    queryKey: ["shorts-preview", slug, scene.id, payload, scene.has_bg_layer],
    queryFn: () => api.previewShorts(slug, scene.id, payload),
    enabled: show && shot !== "macro_object_only",
    retry: false,
    gcTime: 15000,
    refetchOnWindowFocus: false,
  });

  function setActors(next: StickmanOverlayItem[]) {
    const speaker = draft.active_speaker_id;
    onChange({ ...draft, stickman_overlay: next,
      active_speaker_id: speaker && !next.some(a => a.character_id === speaker && roleOf(a) !== "crowd_npc")
        ? null : speaker });
  }

  function update(index: number, patch: Partial<StickmanOverlayItem>) {
    setActors(actors.map((a, i) => i === index ? { ...a, ...patch } : a));
  }

  function add(id: string) {
    if (!id) return;
    const isPreset = presets.some(([role]) => role === id);
    const isCrowd = isPreset ? id === "crowd_npc" : cast.find(c => c.id === id)?.character_archetype === "crowd_npc";
    const actor = newActor(id, !isCrowd && leads.length === 1 ? "right" : "center");
    if (isPreset) actor.character_archetype = id;
    if (!isCrowd && leads.length === 1) {
      const first = actors.map(a => a === leads[0] ? { ...a, position: "left", facing: "right" } : a);
      setActors([...first, actor]);
    } else {
      setActors([...actors, actor]);
    }
  }

  if (shot === "macro_object_only") return null;
  return (
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex-1 min-w-[145px] text-[#475569]">Góc máy
          <select className={select} value={draft.camera_angle ?? ""}
            onChange={e => onChange({ ...draft, camera_angle: e.target.value })}>
            <option value="">Theo cỡ cảnh</option>
            <option value="wide">Toàn cảnh</option>
            <option value="medium">Trung cảnh</option>
            <option value="close_up">Cận cảnh</option>
            <option value="low_angle">Từ dưới lên</option>
            <option value="over_shoulder">Qua vai</option>
            <option value="window_frame">Qua cửa sổ</option>
            <option value="dutch_tilt">Khung nghiêng</option>
          </select>
        </label>
        {leads.length > 0 && (
          <label className="flex-1 min-w-[150px] text-[#475569]">Người nói
            <select className={select} value={draft.active_speaker_id ?? "__auto"}
              onChange={e => onChange({ ...draft, active_speaker_id: e.target.value === "__auto" ? null : e.target.value })}>
              <option value="__auto">Tự động · {leads[0].character_id}</option>
              <option value="">Lời dẫn ngoài khung hình</option>
              {leads.map(a => <option key={a.character_id} value={a.character_id}>{a.character_id}</option>)}
            </select>
          </label>
        )}
        {(available.length > 0 || presets.length > 0) && (
          <label className="flex-1 min-w-[145px] text-[#475569]">Thêm nhân vật
            <select className={select} value="" onChange={e => add(e.target.value)}>
              <option value="">Chọn nhân vật</option>
              {available.map(c => <option key={c.id} value={c.id}>{c.id}</option>)}
              {presets.map(([role, label]) => <option key={role} value={role}>{label}</option>)}
            </select>
          </label>
        )}
        <button type="button" aria-expanded={show} onClick={() => setShow(!show)}
          className="flex items-center gap-1.5 rounded-lg px-3 py-2 bg-[#EEF2FF] font-semibold text-[#4F46E5]">
          <Smartphone size={15} />{show ? "Ẩn khung Shorts" : "Xem trước Shorts"}
        </button>
      </div>
      <div className={show ? "grid gap-3 lg:grid-cols-[minmax(0,1fr)_240px]" : ""}>
        <div className="space-y-2">
          {actors.map((actor, index) => {
            const crowd = roleOf(actor) === "crowd_npc";
            const speaking = !crowd && (draft.active_speaker_id ?? leads[0]?.character_id) === actor.character_id;
            return (
              <div key={actor.character_id} className={`rounded-xl border p-3 space-y-2 bg-white ${speaking ? "border-[#A5B4FC]" : "border-[#E2E8F0]"}`}>
                <div className="flex flex-wrap gap-2 items-center">
                  <strong className="text-[#0F172A]">{actor.character_id}</strong>
                  {speaking && <span className="text-[#4F46E5]">Đang nói</span>}
                  <button type="button" className="ml-auto text-[#64748B] hover:text-rose-700"
                    onClick={() => setActors(actors.filter(a => a !== actor))}>Bỏ khỏi cảnh</button>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-[#475569]">
                  <label>Kiểu nhân vật
                    <select className={select} value={actor.character_archetype ?? ""}
                      onChange={e => update(index, { character_archetype: e.target.value || undefined })}>
                      <option value="">Theo hồ sơ{roleOf(actor) && !actor.character_archetype ? " · " + roles[roleOf(actor) as keyof typeof roles] : ""}</option>
                      {Object.entries(roles).map(([key, label]) => (
                        <option key={key} value={key} disabled={key === "crowd_npc" ? !crowd && actors.length > leads.length : crowd && leads.length >= 2}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                  {!crowd && voices.length > 0 && (
                    <label>Giọng nhân vật
                      <select className={select} value={actor.voice ?? ""}
                        onChange={e => update(index, { voice: e.target.value || undefined })}>
                        <option value="">Giọng chung của dự án</option>
                        {voices.filter(v => v.id.startsWith("vieneu:")).map(v =>
                          <option key={v.id} value={v.id}>{v.id.slice(7)}</option>)}
                      </select>
                    </label>
                  )}
                  {!crowd && <label>Tư thế mở đầu
                    <select className={select} value={actor.opening_pose ?? ""}
                      onChange={e => update(index, { opening_pose: e.target.value || undefined })}>
                      <option value="">Tự động</option>
                      {Object.entries(fields.pose[1]).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
                    </select>
                  </label>}
                  {!crowd && Object.entries(fields).map(([key, [label, choices]]) => {
                    const value = String(actor[key as keyof StickmanOverlayItem] ?? "none");
                    return (
                      <label key={key}>{label}
                        <select className={select} value={value} onChange={e => update(index, { [key]: e.target.value })}>
                          {!(value in choices) && <option value={value}>{value}</option>}
                          {Object.entries(choices).map(([k, text]) => <option key={k} value={k}>{text}</option>)}
                        </select>
                      </label>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
        {show && (
          <div className="space-y-2 rounded-xl bg-white border border-[#E2E8F0] p-3">
            <div className="mx-auto max-w-[216px] aspect-[9/16] bg-[#F1F5F9] rounded-xl overflow-hidden">
              {preview.data && <img src={preview.data.image} className="w-full" alt="Bố cục Shorts và vùng an toàn" />}
              {preview.isPending && <p className="p-3 text-[#64748B]">Đang dựng khung…</p>}
            </div>
            <p className="text-[#64748B]">Khung tím là vùng an toàn. Cảnh báo ước tính ở đầu, giữa và cuối chuyển động.</p>
            {preview.data && !preview.data.has_background && <p className="text-[#64748B]">Chưa có nền tách lớp. Đang dùng nền mẫu.</p>}
            {preview.error && <p role="alert" className="text-red-700">{preview.error.message}</p>}
            {preview.data?.warnings.map(w => <p key={w} role="alert" className="bg-amber-50 rounded-lg p-2 text-amber-800">{w}</p>)}
            <label className="block text-[#475569]">Độ cao phụ đề
              <input className="w-full accent-[#4F46E5]" type="range" min={12} max={88}
                value={Math.round((draft.subtitle_y_ratio ?? .79) * 100)}
                onChange={e => onChange({ ...draft, subtitle_y_ratio: Number(e.target.value) / 100 })} />
            </label>
            <button type="button" className="text-[#4F46E5]" onClick={() => onChange({ ...draft, subtitle_y_ratio: null })}>
              Về vị trí mặc định
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
