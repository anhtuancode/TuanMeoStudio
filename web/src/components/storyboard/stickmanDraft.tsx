import { lazy, Suspense, type ComponentProps } from "react";
import type { SceneItem, StickmanOverlayItem } from "../../types";

export interface StickmanDraft {
  camera_angle?: string;
  stickman_overlay?: StickmanOverlayItem[];
  active_speaker_id?: string | null;
  subtitle_y_ratio?: number | null;
}

export function newActor(id: string, position: string): StickmanOverlayItem {
  return { character_id: id, position, facing: position === "right" ? "left" : "right",
    expression: "neutral", pose: "standing", prop: "none" };
}

export function stickmanDraft(scene: SceneItem): StickmanDraft {
  const ids = scene.character_ids?.slice(0, 2) ?? [];
  return {
    stickman_overlay: scene.stickman_overlay ?? (ids.length ? ids.map((id, i) =>
      newActor(id, ids.length === 1 ? "center" : i === 0 ? "left" : "right")) : undefined),
    active_speaker_id: scene.active_speaker_id,
    camera_angle: scene.camera_angle,
    subtitle_y_ratio: scene.subtitle_y_ratio,
  };
}

const Editor = lazy(() => import("./StickmanEditor"));

export function StickmanEditor(props: ComponentProps<typeof Editor>) {
  return (
    <Suspense fallback={<span className="text-xs text-[#64748B]">Đang tải nhân vật…</span>}>
      <Editor {...props} />
    </Suspense>
  );
}
