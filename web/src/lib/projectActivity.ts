import type { ProjectSummary, PublishSchedule } from "../types";

export type ProjectFilter = "needs" | "in_progress" | "scheduled" | "published" | "all" | "archived";

export function projectHistory(schedules: PublishSchedule[]) {
  const byProject = new Map<string, PublishSchedule[]>();
  // The API returns newest first, including a stable order for identical timestamps.
  for (const entry of schedules) {
    const history = byProject.get(entry.project_slug) ?? [];
    history.push(entry);
    byProject.set(entry.project_slug, history);
  }
  return byProject;
}

export function publishState(s: PublishSchedule): "needs" | "scheduled" | "published" | "in_progress" {
  if (s.status === "FAILED" || ["failed", "rejected", "deleted", "unavailable"].includes(s.youtube_upload_status ?? "")
      || ["FAILED", "PARTIAL"].includes(s.distribution?.state ?? "") || s.comment_status === "FAILED") return "needs";
  if (s.status === "UPLOADING" || s.status === "QUEUED" || s.youtube_upload_status === "uploaded") return "in_progress";
  if (s.status !== "UPLOADED" || !s.youtube_video_id) return "needs";
  if (s.youtube_privacy_status === "public") return "published";
  if (s.youtube_publish_at && s.youtube_privacy_status !== "unlisted") return "scheduled";
  return "needs";
}

export function youtubeLink(s: PublishSchedule) {
  if (s.status !== "UPLOADED" || !s.youtube_video_id ||
      ["failed", "rejected", "deleted", "unavailable"].includes(s.youtube_upload_status ?? "")) return null;
  const id = encodeURIComponent(s.youtube_video_id);
  return publishState(s) === "published"
    ? { label: "Xem trên YouTube", href: "https://www.youtube.com/watch?v=" + id }
    : { label: "Mở YouTube Studio", href: "https://studio.youtube.com/video/" + id + "/edit" };
}

export function projectActivity(project: ProjectSummary, history: PublishSchedule[]) {
  const latest = new Map<string, PublishSchedule>();
  for (const s of history) {
    if (s.status !== "SKIPPED_DUPLICATE" && !latest.has(s.channel_id)) latest.set(s.channel_id, s);
  }
  const current = [...latest.values()];
  const main = current.find(s => publishState(s) === "needs") ?? current[0];
  const rendered = project.has_vi_output || project.has_output;
  const qa = project.overall_qa_status || project.qa_status;
  const review = project.lang_status?.vi?.review;
  const localIssue = project.needs_rerender || qa === "failed" || qa === "warning" || review?.blocked;
  const filter = main ? publishState(main) : rendered || localIssue ? "needs" : "in_progress";
  return { current, main, history, rendered, qa, review, filter };
}
