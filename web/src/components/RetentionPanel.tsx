import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api";

export default function RetentionPanel({ id }: { id: string }) {
  const qc = useQueryClient();
  const panel = useRef<HTMLElement>(null);
  const [file, setFile] = useState<File>();
  const [metrics, setMetrics] = useState<Record<string, string>>({});
  const video = useQuery({
    queryKey: ["schedule", id],
    queryFn: () => api.getSchedule(id),
  });
  const query = useQuery({
    queryKey: ["retention", id],
    queryFn: () => api.getRetention(id),
  });
  const upload = useMutation({
    mutationFn: (csv: File) => api.importRetention(id, csv, metrics),
    onSuccess: (report) => {
      qc.setQueryData(["retention", id], report);
      qc.invalidateQueries({ queryKey: ["retention-list"] });
    },
  });
  useEffect(() => {
    panel.current?.scrollIntoView({ block: "start" });
  }, []);
  const report = query.data;
  return (
    <section ref={panel} className="scroll-mt-6 rounded-2xl border border-[#E2E8F0] bg-white p-5 space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-bold text-[#0F172A]">Giữ chân theo cảnh</h2>
        <Link className="text-sm text-[#4F46E5]" to="/">Đóng báo cáo</Link>
      </div>
      <p className="text-sm text-[#334155]">{report?.title ?? video.data?.schedule.title} · {report?.video_id ?? video.data?.schedule.youtube_video_id}</p>
      {query.error && <p role="alert" className="text-sm text-red-700">{query.error.message}</p>}
      {video.error && !report && <p role="alert" className="text-sm text-red-700">{video.error.message}</p>}
      {query.isPending && <p className="text-sm text-[#64748B]">Đang tải báo cáo…</p>}
      {query.isSuccess && (report || video.data) && (
        <form className="space-y-2" onSubmit={event => {
          event.preventDefault();
          if (file) upload.mutate(file);
        }}>
          <p className="text-xs text-[#475569]">Chọn CSV giữ chân của video này từ YouTube Studio. Cột đầu là thời gian hoặc vị trí %, cột thứ hai là tỷ lệ giữ chân %. Tối đa 1 MB.</p>
          <details className="text-xs text-slate-600">
            <summary className="cursor-pointer">Bổ sung số liệu YouTube Studio</summary>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-2 mt-2">
              {Object.entries({ chose_to_view: "Chọn xem (%)", average_view_sec: "Xem TB (giây)",
                average_viewed_pct: "Tỷ lệ xem TB (%)", views: "Lượt xem", shares: "Chia sẻ" }).map(([key, label]) => (
                <label key={key}>{label}
                  <input type="number" min={0} max={key === "chose_to_view" ? 100 : undefined}
                    step={key === "views" || key === "shares" ? 1 : "any"}
                    className="w-full rounded border p-2" placeholder={String(report?.metrics?.[key] ?? "")}
                    value={metrics[key] ?? ""} onChange={e => setMetrics({ ...metrics, [key]: e.target.value })} />
                </label>
              ))}
            </div>
          </details>
          <div className="flex flex-wrap items-center gap-3">
            <input type="file" accept=".csv" aria-label="CSV giữ chân" disabled={upload.isPending}
              className="max-w-full text-xs file:rounded-lg file:border-0 file:bg-[#EEF2FF] file:p-2 file:text-[#4F46E5]"
              onChange={event => { upload.reset(); setFile(event.target.files?.[0]); }} />
            <button disabled={!file || upload.isPending} className="rounded-lg bg-[#4F46E5] px-4 py-2 text-xs font-semibold text-white disabled:opacity-50">
              {upload.isPending ? "Đang phân tích…" : report ? "Cập nhật báo cáo" : "Phân tích CSV"}
            </button>
          </div>
          {upload.error && <p role="alert" className="text-sm text-red-700">{upload.error.message}</p>}
          {upload.isSuccess && <p role="status" className="text-xs text-emerald-700">Đã lưu báo cáo.</p>}
        </form>
      )}
      {report && (
        <>
          <div className="grid gap-2 sm:grid-cols-3 text-sm text-[#334155]">
            <div className="rounded-xl bg-[#F8FAFC] p-3">Đầu video <b>{report.start_pct}%</b></div>
            <div className={`rounded-xl p-3 ${report.hook_leak ? "bg-amber-50 text-amber-800" : "bg-[#F8FAFC]"}`}>
              Sau {Math.min(3, report.duration_sec)} giây <b>{report.hook_retention_3s}%</b>
              <p className="text-xs">Giảm {report.hook_drop_3s} điểm %</p>
            </div>
            <div className="rounded-xl bg-[#F8FAFC] p-3">Cuối video <b>{report.end_pct}%</b></div>
          </div>
          {report.estimated && <p className="text-xs text-amber-800">Mốc cảnh ước tính từ kịch bản do thiếu timeline render.</p>}
          {report.mean_retention_pct != null && <p className="text-sm">Giữ chân trung bình theo đường cong {report.mean_retention_pct}%
            {report.quartiles?.map((v, i) => <span key={i}> · Mốc {(i+1)*25}% còn {v}%</span>)}</p>}
          {report.features && <p className="text-xs text-slate-600">
            {report.features.scene_count} cảnh · {report.features.avg_scene_sec} giây/cảnh · {report.features.sfx_count} SFX
            {report.features.creative_score != null && ` · Creative QA ${report.features.creative_score}/100`}
          </p>}
          {report.one_priority_fix && <p className="text-sm text-indigo-800">{report.one_priority_fix}</p>}
          {report.scene_breakdown.map((scene, index) => {
            const priority = scene.scene_id === report.priority_scene_id;
            return (
              <article key={scene.scene_id} className={`rounded-xl border p-3 text-sm space-y-2 ${priority ? "border-[#A5B4FC] bg-[#EEF2FF]" : "border-[#E2E8F0]"}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <b>Cảnh {index + 1} · {scene.start_sec}–{scene.end_sec}s</b>
                  {priority && <strong className="text-xs text-[#4F46E5]">Ưu tiên sửa</strong>}
                  <span className="ml-auto tabular-nums">{scene.retention_start}% → {scene.retention_end}%</span>
                  <span className={scene.drop_pct > 0 ? "text-rose-700" : "text-emerald-700"}>
                    {scene.drop_pct > 0 ? "−" : "+"}{Math.abs(scene.drop_pct)} điểm %
                  </span>
                </div>
                <div className="h-1.5 rounded-full bg-[#E2E8F0]">
                  <div className="h-full rounded-full bg-[#6366F1]" style={{ width: Math.min(100, scene.retention_end) + "%" }} />
                </div>
                <p className="text-xs text-[#64748B]">{scene.narration}</p>
                {scene.shots?.map(shot => (
                  <p key={shot.id} className="text-xs tabular-nums">
                    {shot.id} · {shot.start_sec}–{shot.end_sec}s · {shot.drop_pct > 0 ? "Giảm" : "Tăng"} {Math.abs(shot.drop_pct)} điểm %
                  </p>
                ))}
                <p className="text-[#334155]">{scene.suggestion}</p>
                <Link className="text-xs font-semibold text-[#4F46E5] hover:underline"
                  to={`/projects/${encodeURIComponent(report.project_slug)}?step=analysis&retention=${encodeURIComponent(id)}&scene=${encodeURIComponent(scene.scene_id)}`}>
                  Mở cảnh trong kịch bản
                </Link>
              </article>
            );
          })}
        </>
      )}
    </section>
  );
}
