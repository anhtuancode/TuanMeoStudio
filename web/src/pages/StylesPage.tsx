import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { api } from "../api";
import { Accordion } from "../components/Accordion";
import { StatusBadge } from "../components/StatusBadge";
import { getStyleDisplayMeta } from "../lib/styleMeta";
import type { StyleProfile } from "../types";

export default function StylesPage({ embedded = false }: { embedded?: boolean } = {}) {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["styles"], queryFn: api.listStyles });
  const [selectedName, setSelectedName] = useState<string | null>(null);
  const [editorJson, setEditorJson] = useState("");
  const [feedback, setFeedback] = useState<{ text: string; tone: "info" | "error" } | null>(null);

  const styles = data?.styles ?? [];

  useEffect(() => {
    if (!selectedName && styles.length > 0) {
      setSelectedName(styles[0].name);
    }
  }, [styles, selectedName]);

  const detailQuery = useQuery({
    queryKey: ["style", selectedName],
    queryFn: () => api.getStyle(selectedName!),
    enabled: !!selectedName,
  });

  useEffect(() => {
    if (detailQuery.data) {
      setEditorJson(JSON.stringify(detailQuery.data, null, 2));
    }
  }, [detailQuery.data]);

  const saveMut = useMutation({
    mutationFn: () => {
      const parsed = JSON.parse(editorJson) as StyleProfile;
      return api.updateStyle(selectedName!, parsed);
    },
    onSuccess: () => {
      setFeedback({ text: "Đã lưu thay đổi phong cách video.", tone: "info" });
      qc.invalidateQueries({ queryKey: ["styles"] });
      qc.invalidateQueries({ queryKey: ["style", selectedName] });
    },
    onError: (err) => setFeedback({ text: `Lỗi lưu cấu hình: ${(err as Error).message}`, tone: "error" }),
  });

  const selectedSummary = styles.find((s) => s.name === selectedName);
  const selectedMeta = getStyleDisplayMeta(selectedName);
  const detail = detailQuery.data;

  const palette = detail?.visual_style?.palette?.length
    ? detail.visual_style.palette
    : selectedMeta.samplePalette;

  return (
    <div className="space-y-6">
      {!embedded && (
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Phong cách thương hiệu kênh</h1>
          <p className="text-sm text-[#64748B] mt-1">
            Cố định phong cách Người Que Giải Mã để đồng bộ nhận diện kênh và không tốn token phân tích video mẫu
          </p>
        </div>
      )}

      {feedback && (
        <div
          role="status"
          aria-live="polite"
          className={`px-4 py-3 rounded-xl border text-sm font-medium ${
            feedback.tone === "error"
              ? "bg-[#FEE2E2] border-[#FECACA] text-[#B91C1C]"
              : "bg-[#EEF2FF] border-[#C7D2FE] text-[#4F46E5]"
          }`}
        >
          {feedback.text}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Preset Grid + Upload New Style */}
        <div className="lg:col-span-5 space-y-5">
          {styles.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {styles.map((s) => {
                const meta = getStyleDisplayMeta(s.name);
                const active = selectedName === s.name;
                return (
                  <button
                    key={s.name}
                    type="button"
                    onClick={() => setSelectedName(s.name)}
                    className={`text-left rounded-2xl border overflow-hidden transition-all flex flex-col bg-white ${
                      active
                        ? "border-[#4F46E5] ring-2 ring-[#EEF2FF]"
                        : "border-[#E2E8F0] hover:border-[#CBD5E1]"
                    }`}
                  >
                    <div className={`h-24 bg-gradient-to-br ${meta.gradient} relative overflow-hidden`}>
                      {meta.thumbnail && (
                        <img
                          src={meta.thumbnail}
                          alt={meta.title}
                          loading="lazy"
                          className="w-full h-full object-cover"
                        />
                      )}
                    </div>
                    <div className="p-3.5 space-y-2 flex-1 flex flex-col">
                      <div className="flex items-start justify-between gap-2">
                        <span
                          className={`text-xs font-bold leading-snug ${
                            active ? "text-[#4F46E5]" : "text-[#0F172A]"
                          }`}
                        >
                          {meta.title}
                        </span>
                        {s.is_preset && (
                          <StatusBadge tone="neutral" label="Mặc định" className="shrink-0" />
                        )}
                      </div>
                      <div className="flex items-center gap-1.5 mt-auto pt-1">
                        {meta.samplePalette.slice(0, 3).map((hex, i) => (
                          <span
                            key={i}
                            className="w-3 h-3 rounded-full border border-[#E2E8F0]"
                            style={{ backgroundColor: hex }}
                          />
                        ))}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-[#CBD5E1] bg-white p-6 text-center text-xs text-[#64748B]">
              Chưa có phong cách nào. Bạn hãy tạo phong cách mới bên dưới.
            </div>
          )}

        </div>

        {/* Right Column: Visual Style Detail Inspector */}
        <div className="lg:col-span-7 rounded-2xl border border-[#E2E8F0] bg-white p-6 space-y-5">
          {selectedName && detail ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-xl font-bold text-[#0F172A]">{selectedMeta.title}</h2>
                  <p className="text-sm text-[#64748B] mt-1">
                    {detail.storytelling?.tone || selectedMeta.subtitle}
                  </p>
                </div>
                <StatusBadge
                  tone="success"
                  label={selectedSummary?.is_preset ? "Phong cách mặc định" : "Đang chọn"}
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 space-y-2.5">
                  <div className="text-xs font-semibold text-[#64748B]">Bảng màu chủ đạo</div>
                  <div className="flex flex-wrap items-center gap-2">
                    {palette.slice(0, 5).map((hex, i) => (
                      <span
                        key={i}
                        title={hex}
                        className="w-6 h-6 rounded-full border border-[#CBD5E1] shadow-xs"
                        style={{ backgroundColor: hex }}
                      />
                    ))}
                  </div>
                </div>

                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 space-y-1.5">
                  <div className="text-xs font-semibold text-[#64748B]">Nhịp cắt cảnh</div>
                  <div className="text-sm font-bold text-[#0F172A]">
                    {detail.pacing?.scene_count ?? 8} cảnh • ~{detail.pacing?.average_scene_seconds ?? 3.8} giây mỗi cảnh
                  </div>
                </div>

                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 space-y-1.5">
                  <div className="text-xs font-semibold text-[#64748B]">Kiểu chuyển cảnh</div>
                  <div className="text-sm font-bold text-[#0F172A]">
                    Thu phóng nhẹ &amp; Cắt dứt khoát
                  </div>
                </div>

                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 space-y-1.5">
                  <div className="text-xs font-semibold text-[#64748B]">Giọng đọc gợi ý</div>
                  <div className="text-sm font-bold text-[#0F172A]">
                    Nam Minh / Hoài My (Tiếng Việt)
                  </div>
                </div>
              </div>

              <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 space-y-2">
                <div className="text-xs font-semibold text-[#64748B]">Mẫu mô tả hình ảnh</div>
                <p className="text-sm text-[#334155] leading-relaxed">
                  {detail.visual_style?.graphics || "Chưa có mô tả chi tiết cho phong cách này."}
                </p>
                {detail.visual_style?.lighting && (
                  <p className="text-xs text-[#64748B] leading-relaxed">
                    Ánh sáng: {detail.visual_style.lighting}
                  </p>
                )}
              </div>

              <Accordion
                title="Xem cấu hình kỹ thuật (nâng cao)"
                subtitle="Chỉ mở khi bạn muốn chỉnh sâu thông số JSON của phong cách"
              >
                <div className="space-y-3 pt-1">
                  <textarea
                    value={editorJson}
                    onChange={(e) => setEditorJson(e.target.value)}
                    rows={16}
                    aria-label="Cấu hình phong cách chi tiết"
                    className="w-full font-mono text-xs p-3.5 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-[#0F172A] focus:bg-white focus:outline-none focus:border-[#4F46E5]"
                  />
                  <button
                    type="button"
                    onClick={() => saveMut.mutate()}
                    disabled={saveMut.isPending}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#4F46E5] hover:bg-[#4338CA] text-xs font-semibold text-white"
                  >
                    <Save className="w-3.5 h-3.5" strokeWidth={1.75} />
                    Lưu thay đổi
                  </button>
                </div>
              </Accordion>
            </>
          ) : (
            <div className="min-h-64 rounded-xl bg-[#F8FAFC] border border-dashed border-[#CBD5E1] flex items-center justify-center text-sm text-[#64748B]">
              Chọn một phong cách bên trái để xem chi tiết.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
