import type {
  BatchClipUploadResponse,
  BatchImageUploadResponse,
  BatchPublishResponse,
  ChannelConfigWarning,
  ChannelGoal,
  ContentPlan,
  ContentPlanItem,
  CreateThreadsPayload,
  CreateThreadsResponse,
  DashboardOverview,
  DuplicateCheckResponse,
  GameplayClip,
  MultichannelProjectResponse,
  MultichannelReadiness,
  MultichannelSyncSnapshot,
  ThreadsCurateResponse,
  ThreadsInboxItem,
  HealthResponse,
  HookCandidate,
  LintPreviewResponse,
  PreflightCheckResponse,
  ReviewStatePatch,
  SequelSeed,
  JobRecord,
  LocalizationBlock,
  ProjectDetail,
  ProjectListResponse,
  PublishSchedule,
  SchedulePreset,
  SceneItem,
  SeoMetadata,
  SettingsResponse,
  StickmanCastItem,
  StickmanOverlayItem,
  StyleProfile,
  StyleSummary,
  TrendBrief,
  TrendItem,
  TrendSource,
  TrendStats,
  TrendToProjectSeed,
  YouTubeChannel,
} from "./types";

async function apiFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let msg = `Không thể kết nối máy chủ (mã ${res.status})`;
    try {
      const data = await res.json();
      if (data?.user_message_vi) {
        msg = String(data.user_message_vi);
      } else if (data?.detail) {
        msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => apiFetch<HealthResponse>("/api/health"),
  getPreflightCheck: (channelId?: string, requireYoutube = true) => {
    const qs = new URLSearchParams();
    if (channelId) qs.set("channel_id", channelId);
    qs.set("require_youtube", requireYoutube ? "true" : "false");
    return apiFetch<PreflightCheckResponse>(`/api/health/preflight?${qs.toString()}`);
  },

  listProjects: () => apiFetch<ProjectListResponse>("/api/projects"),
  getProject: (slug: string) => apiFetch<ProjectDetail>(`/api/projects/${encodeURIComponent(slug)}`),
  lintProjectPreview: (
    slug: string,
    payload: {
      hook_text?: string;
      title?: string;
      first_line?: string;
      thumb_text?: string;
      total_words?: number;
      duration_sec?: number;
    }
  ) =>
    apiFetch<LintPreviewResponse>(`/api/projects/${encodeURIComponent(slug)}/lint-preview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateProjectReviewState: (slug: string, payload: ReviewStatePatch) =>
    apiFetch<ProjectDetail>(`/api/projects/${encodeURIComponent(slug)}/review-state`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  regenerateHooks: (slug: string) =>
    apiFetch<{
      hook_candidates: HookCandidate[];
      best?: HookCandidate | null;
      suggested_title?: string;
      model?: string;
    }>(`/api/projects/${encodeURIComponent(slug)}/regenerate-hooks`, {
      method: "POST",
    }),
  generateProjectSeoNow: (slug: string) =>
    apiFetch<ProjectDetail>(`/api/projects/${encodeURIComponent(slug)}/generate-seo`, {
      method: "POST",
    }),
  generateSurvival: (payload: {idea: string; slug?: string; duration: number; auto_produce: boolean; voice_profile?:import("./components/VoiceStudio").Profile|null}) =>
    apiFetch<{ job: JobRecord; slug: string; auto_produce: boolean }>("/api/projects/generate-longform", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    }),
  generateProject: (payload: {
    local_2d?: boolean;
    preserve_script?: boolean;
    office_2d?: boolean;
    topic_2d?: string;
    cafe_3d?: boolean;
    stage3d?: boolean;
    director_ref?: string;
    character?: number;
    unit_price?: number;
    idea: string;
    style: string;
    slug?: string;
    lang?: "vi";
    duration: number;
    motion_mode?: "hybrid" | "full_motion";
    director_mix?: boolean;
    director_skill?: string;
    auto_produce?: boolean;
    image_provider?: string | null;
    max_project_cost: number;
  }) =>
    apiFetch<{ job?: JobRecord; job_id?: string; slug?: string; auto_produce?: boolean }>("/api/projects/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...payload, lang: "vi" }),
    }),
  triggerFullAuto: (
    slug: string,
    payload: { provider?: string; subtitle_renderer?: "ass" | "remotion" } = {}
  ) =>
    apiFetch<{ job: JobRecord; job_id: string; slug: string }>(
      `/api/projects/${encodeURIComponent(slug)}/actions/full-auto`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  patchProjectMeta: (
    slug: string,
    payload: { style_name?: string; title?: string; category?: string; archived?: boolean }
  ) =>
    apiFetch<{ slug: string; style_name?: string; meta?: Record<string, unknown>; archived?: boolean }>(
      `/api/projects/${encodeURIComponent(slug)}/meta`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  batchArchive: (slugs: string[], archived: boolean) =>
    apiFetch<{ updated_slugs: string[]; skipped: Array<{ slug: string; reason: string }>; archived: boolean }>(
      "/api/projects/batch/archive",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ slugs, archived }),
      }
    ),
  deleteProject: (slug: string, force = false) =>
    apiFetch<{ ok: boolean; slug: string; jobs_cleaned: number }>(
      `/api/projects/${encodeURIComponent(slug)}?force=${String(force)}`,
      { method: "DELETE" }
    ),
  batchDeleteProjects: (slugs: string[], force = false) =>
    apiFetch<{ deleted_slugs: string[]; skipped: Array<{ slug: string; reason: string }>; jobs_cleaned: number }>(
      "/api/projects/batch/delete",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ slugs, force }),
      }
    ),
  batchImages: (payload: { slugs: string[]; provider?: string | null; force?: boolean }) =>
    apiFetch<{ job: JobRecord; queued_slugs: string[]; skipped: Array<{ slug: string; reason: string }> }>(
      "/api/projects/batch/images",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  batchRender: (payload: {
    slugs: string[];
    lang?: "vi";
    subtitle_renderer?: "ass" | "remotion";
    force?: boolean;
  }) =>
    apiFetch<{ job: JobRecord; queued_slugs: string[]; skipped: Array<{ slug: string; reason: string }> }>(
      "/api/projects/batch/render",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...payload, lang: "vi" }),
      }
    ),
  getProjectPromptsExportUrl: (slug: string) =>
    `/api/projects/${encodeURIComponent(slug)}/prompts-export`,
  getFlowExportUrl: (slug: string, onlyHero = false, onlyMissing = false) =>
    `/api/projects/${encodeURIComponent(slug)}/flow-export?only_hero=${onlyHero}&only_missing=${onlyMissing}&format=txt`,
  getFlowImagesZipUrl: (slug: string, onlyHero = true, onlyMissing = false) =>
    `/api/projects/${encodeURIComponent(slug)}/flow-images-zip?only_hero=${onlyHero}&only_missing=${onlyMissing}`,
  getAllMissingPromptsExportUrl: (slugs?: string[]) => {
    const params = new URLSearchParams({ only_missing: "true" });
    if (slugs && slugs.length > 0) {
      params.set("slugs", slugs.join(","));
    }
    return `/api/projects/prompts-export?${params.toString()}`;
  },
  uploadSceneImagesBatch: (slug: string, files: File[]) => {
    const fd = new FormData();
    for (const f of files) {
      fd.append("files", f);
    }
    return apiFetch<BatchImageUploadResponse>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/upload-images-batch`,
      { method: "POST", body: fd }
    );
  },
  matchSceneClipsPreview: (slug: string, files: File[]) => {
    const fd = new FormData();
    for (const f of files) {
      fd.append("files", f);
    }
    return apiFetch<{
      slug: string;
      matches: Array<{
        index: number;
        filename: string;
        scene_id: string | null;
        scene_index: number | null;
        confidence: number;
        method: "filename" | "visual" | "unmatched";
        thumbnail_url: string;
        reason: string;
      }>;
    }>(`/api/projects/${encodeURIComponent(slug)}/scenes/match-clips-preview`, {
      method: "POST",
      body: fd,
    });
  },
  uploadSceneClipsBatch: (slug: string, files: File[], targetSceneIds?: string[]) => {
    const fd = new FormData();
    for (const f of files) {
      fd.append("files", f);
    }
    if (targetSceneIds && targetSceneIds.length > 0) {
      fd.append("target_scene_ids", JSON.stringify(targetSceneIds));
    }
    return apiFetch<BatchClipUploadResponse>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/upload-clips-batch`,
      { method: "POST", body: fd }
    );
  },
  deleteSceneClip: (slug: string, sceneId: string) =>
    apiFetch<{ ok: boolean; scene_id: string; removed: boolean }>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/${encodeURIComponent(sceneId)}/clip`,
      { method: "DELETE" }
    ),
  previewShorts: (slug: string, sceneId: string, draft: {
    motion?: string;
    stickman_overlay?: StickmanOverlayItem[];
    active_speaker_id?: string | null;
    subtitle_y_ratio?: number | null;
    shot_type?: string;
    narration?: string;
    subtitle_text?: string;
  }) =>
    apiFetch<{ image: string; has_background: boolean; warnings: string[] }>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/${encodeURIComponent(sceneId)}/shorts-preview`,
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(draft) },
    ),
  patchScene: (
    slug: string,
    sceneId: string,
    payload: {
      voice_profile?:import("./components/VoiceStudio").Profile|null;
      survival_action?: string;
      survival_detail?: string;
      stage3d?: SceneItem["stage3d"];
      narration?: string;
      subtitle_text?: string;
      highlight_words?: Record<string, string> | string[];
      lang?: "vi" | "en";
      image_prompt?: string;
      shot_type?: string;
      motion?: string;
      "visual.mode"?: "camera" | "i2v";
      "visual.source"?: "auto" | "image" | "clip";
      motion_prompt?: string;
      stickman_overlay?: StickmanOverlayItem[];
      active_speaker_id?: string | null;
      subtitle_y_ratio?: number | null;
      scene_style?: string;
      action_tracks?: import("./types").ActionTrack[];
      shots?: import("./types").Shot[];
      shot_revision?: string;
      location_id?: string;
      sfx?: string;
      sfx_anchors?: Record<number, string>;
      pause_after_ms?: number;
      voice_direction?: SceneItem["voice_direction"];
      reaction_icon?: string;
      diagram_type?: string;
      diagram_items?: string[];
      clip_trim_start?: number;
      clip_trim_end?: number;
    }
  ) =>
    apiFetch<{ scene: unknown }>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/${encodeURIComponent(sceneId)}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  listSfxCatalog: () =>
    apiFetch<{ cues: Array<{ id: string; label_vi: string; file: string }> }>(
      "/api/projects/sfx-catalog"
    ),
  previewHook: (slug: string, hook: string) =>
    apiFetch<{ preview_url: string }>(`/api/projects/${encodeURIComponent(slug)}/hooks/preview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ hook }),
    }),
  suggestShots: (slug: string, scene: string, refresh: boolean) =>
    apiFetch<{ shots: import("./types").Shot[]; labels: string[] }>(
      `/api/library/assets/suggest/${encodeURIComponent(slug)}/${encodeURIComponent(scene)}?refresh=${refresh}`),
  libraryAssets: (query = "") => apiFetch<{ items: import("./types").LibraryAsset[] }>(`/api/library/assets?${query}`),
  libraryCatalog2D: () => apiFetch<import("./types").Catalog2D>("/api/library/assets/catalog"),
  seedBuiltinLocations: (params?: { theme?: string; view?: string; lighting?: string }) =>
    apiFetch<{ seeded: number; total_locations: number; total_approved: number }>("/api/library/assets/seed-builtin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params ?? {}),
    }),
  addBackground: (form: FormData) => apiFetch("/api/library/assets", {method: "POST", body: form}),
  editBackground: (id: string, patch: { state?: string; tags?: string }) =>
    apiFetch(`/api/library/assets/${id}`, {method:"PATCH", headers:{"Content-Type":"application/json"}, body:JSON.stringify(patch)}),
  uploadSceneVoice: (slug: string, sceneId: string, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return apiFetch<{ voice_file: string }>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/${encodeURIComponent(sceneId)}/voice`,
      { method: "POST", body },
    );
  },
  uploadShotImage: (slug: string, sceneId: string, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return apiFetch<{ image: string; url: string }>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/${encodeURIComponent(sceneId)}/shot-image`,
      { method: "POST", body },
    );
  },
  preflight: (slug: string) =>
    apiFetch<{ fps: number; rendered?: string[]; reused?: string[];
      scenes?: { scene_id: string; samples: { frame: number; shot_id: string | null; image: string;
        motion?: { file: string; start: number; end: number } }[] }[];
      issues: { scene_id: string; shot_id: string | null; frame: number;
      code: string; message: string; severity: "warning" | "error" }[] }>(
      `/api/projects/${encodeURIComponent(slug)}/preflight`, { method: "POST" }
    ),
  upgradeSurvival: (slug: string) =>
    apiFetch<ProjectDetail>(`/api/projects/${encodeURIComponent(slug)}/survival/upgrade`, {method:"POST"}),
  previewScene: (slug: string, sceneId: string, subtitle: "ass" | "remotion" = "ass", span = "scene") =>
    apiFetch<{ ok: boolean; scene_id: string; preview_url: string; shot_frames: number[]; missing_phrases: string[]; short_shots: string[] }>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/${encodeURIComponent(sceneId)}/preview?subtitle=${subtitle}&span=${span}`,
      { method: "POST" }
    ),
  recompositeScene: (
    slug: string,
    sceneId: string,
    payload: { stickman_overlay?: StickmanOverlayItem[]; stickman_cast?: StickmanCastItem[] } = {}
  ) =>
    apiFetch<{ ok: boolean; scene_id: string; image_url: string }>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/${encodeURIComponent(sceneId)}/recomposite`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  patchLocalization: (
    slug: string,
    payload: {
      lang?: "vi";
      enabled?: boolean;
      voice?: string;
      voiceRate?: string;
      bgm_volume_db?: number;
      metadata?: Record<string, unknown>;
    }
  ) =>
    apiFetch<{ localizations: Partial<Record<"vi" | "en", LocalizationBlock>> }>(
      `/api/projects/${encodeURIComponent(slug)}/localization`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  uploadSceneClip: (slug: string, sceneId: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch<{ ok: boolean; clip_url: string }>(
      `/api/projects/${encodeURIComponent(slug)}/scenes/${encodeURIComponent(sceneId)}/upload-clip`,
      { method: "POST", body: fd }
    );
  },
  triggerStage: (
    slug: string,
    stage: "image" | "i2v" | "render" | "qa",
    payload: {
      scene_id?: string | null;
      force?: boolean;
      provider?: string | null;
      subtitle_renderer?: "ass" | "remotion";
      lang?: "vi";
    } = {}
  ) =>
    apiFetch<{ job: JobRecord }>(`/api/projects/${encodeURIComponent(slug)}/actions/${stage}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  listStyles: () =>
    apiFetch<{ styles: StyleSummary[]; example_videos: string[] }>("/api/styles"),
  getStyle: (name: string) => apiFetch<StyleProfile>(`/api/styles/${encodeURIComponent(name)}`),
  updateStyle: (name: string, payload: StyleProfile) =>
    apiFetch<StyleProfile>(`/api/styles/${encodeURIComponent(name)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  analyzeStyle: (styleName: string, file?: File | null, sourcePath?: string) => {
    const fd = new FormData();
    fd.append("style_name", styleName);
    if (file) fd.append("file", file);
    if (sourcePath) fd.append("source_path", sourcePath);
    return apiFetch<{ job: JobRecord }>("/api/styles/analyze", { method: "POST", body: fd });
  },

  listJobs: () => apiFetch<{ jobs: JobRecord[] }>("/api/jobs"),
  getJob: (jobId: string) => apiFetch<{ job: JobRecord }>(`/api/jobs/${encodeURIComponent(jobId)}`),
  deleteCompletedJobs: (statuses?: string[]) => {
    const q = statuses?.length ? `?statuses=${encodeURIComponent(statuses.join(","))}` : "";
    return apiFetch<{ deleted: number }>(`/api/jobs/completed${q}`, { method: "DELETE" });
  },
  cancelJob: (jobId: string) =>
    apiFetch<{ job: JobRecord }>(`/api/jobs/${encodeURIComponent(jobId)}/cancel`, { method: "POST" }),
  resumeJob: (jobId: string) =>
    apiFetch<{ job: JobRecord }>(`/api/jobs/${encodeURIComponent(jobId)}/resume`, { method: "POST" }),

  getSettings: () => apiFetch<SettingsResponse>("/api/settings"),
  updateSettings: (payload: Record<string, unknown>) =>
    apiFetch<SettingsResponse>("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getImageAutoStatus: () =>
    apiFetch<{
      ready: boolean;
      preferred_provider: string;
      preferred_label_vi: string;
      cloudflare_configured: boolean;
      gemini_configured: boolean;
      pollinations_available: boolean;
      recommendation_vi: string;
    }>("/api/settings/image-auto-status"),
  testAiConnection: () =>
    apiFetch<{ ok: boolean; model: string; message_vi: string; detail?: string; available_count: number }>(
      "/api/settings/test-ai",
      { method: "POST" }
    ),
  testCloudflareConnection: () =>
    apiFetch<{
      ok: boolean;
      active_count: number;
      total_count: number;
      distinct_accounts: number;
      message_vi: string;
      items: Array<{ label: string; account_tail: string; token_tail: string; ok: boolean; status_code: number; error: string }>;
    }>("/api/settings/test-cloudflare", { method: "POST" }),

  listYouTubeChannels: () =>
    apiFetch<{
      channels: YouTubeChannel[];
      config_warnings?: ChannelConfigWarning[];
      oauth_configured: boolean;
      quota_date_pt: string;
    }>("/api/youtube/channels"),
  getYouTubeAuthUrl: () => apiFetch<{ auth_url: string; state: string }>("/api/youtube/auth-url"),
  patchYouTubeChannel: (
    channelId: string,
    payload: {
      is_verified_audit?: boolean;
      default_language?: "" | "vi" | "en";
      default_description_footer?: string;
      default_tags?: string[];
      default_category_id?: string;
    }
  ) =>
    apiFetch<{ channel: YouTubeChannel }>(`/api/youtube/channels/${encodeURIComponent(channelId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  syncYouTubeChannelProfile: (channelId: string) =>
    apiFetch<{ channel: YouTubeChannel; fetched_description: string }>(
      `/api/youtube/channels/${encodeURIComponent(channelId)}/sync-profile`,
      { method: "POST" }
    ),
  syncYouTubeChannelVideos: (channelId: string) =>
    apiFetch<{ channel_id: string; checked: number; updated: number; unavailable?: number; statuses: Record<string, string> }>(
      `/api/youtube/channels/${encodeURIComponent(channelId)}/sync-videos`,
      { method: "POST" }
    ),
  getSchedulePresets: () => apiFetch<{ presets: SchedulePreset[] }>("/api/youtube/schedule-presets"),
  deleteYouTubeChannel: (channelId: string) =>
    apiFetch<{ ok: boolean }>(`/api/youtube/channels/${encodeURIComponent(channelId)}`, {
      method: "DELETE",
    }),

  getProjectSeo: (slug: string, lang?: "vi" | "en") =>
    apiFetch<{ seo: SeoMetadata | null; thumbnail_url: string | null; language?: string | null }>(
      `/api/projects/${encodeURIComponent(slug)}/seo${lang ? `?lang=${lang}` : ""}`
    ),
  generateProjectSeo: (slug: string, lang?: "vi" | "en" | "all") =>
    apiFetch<{ job: JobRecord }>(`/api/projects/${encodeURIComponent(slug)}/seo-generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lang: lang || null }),
    }),

  listSchedules: (projectSlug?: string, includeSkipped = true, channelId?: string) => {
    const params = new URLSearchParams();
    if (projectSlug) params.set("project_slug", projectSlug);
    if (channelId) params.set("channel_id", channelId);
    params.set("limit", "5000");
    params.set("include_skipped", String(includeSkipped));
    return apiFetch<{ schedules: PublishSchedule[] }>(`/api/publish-schedules?${params.toString()}`);
  },
  getSchedule: (id: string) =>
    apiFetch<{ schedule: PublishSchedule }>(`/api/publish-schedules/${encodeURIComponent(id)}`),
  uploadToYouTube: (payload: {
    project_slug: string;
    channel_id: string;
    language?: "" | "vi" | "en";
    title: string;
    description: string;
    tags: string[];
    mode: string;
    scheduled_at?: string | null;
    timezone?: string | null;
    allow_qa_override?: boolean;
    first_comment_text?: string;
    auto_sync_multichannel?: boolean;
    sync_targets?: string[];
    tiktok_caption?: string;
    facebook_caption?: string;
  }) =>
    apiFetch<{ schedule: PublishSchedule; warning?: string | null; job: JobRecord }>("/api/youtube/uploads", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  patchSchedule: (
    id: string,
    payload: {
      channel_id?: string;
      language?: "" | "vi" | "en";
      title?: string;
      description?: string;
      tags?: string[];
      mode?: string;
      scheduled_at?: string | null;
      timezone?: string | null;
      status?: "DRAFT" | "QUEUED" | "FAILED";
    }
  ) =>
    apiFetch<{ schedule: PublishSchedule }>(`/api/publish-schedules/${encodeURIComponent(id)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  batchCreateSchedules: (payload: {
    items: Array<{
      project_slug: string;
      channel_id: string;
      language?: "" | "vi" | "en";
      title: string;
      description: string;
      tags: string[];
      mode: string;
      scheduled_at?: string | null;
      timezone?: string | null;
      allow_qa_override?: boolean;
      first_comment_text?: string;
    }>;
    upload_now?: boolean;
  }) =>
    apiFetch<BatchPublishResponse>("/api/publish-schedules/batch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteSchedule: (id: string) =>
    apiFetch<{ ok: boolean }>(`/api/publish-schedules/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
  uploadScheduleNow: (id: string) =>
    apiFetch<{ job: JobRecord; schedule: PublishSchedule }>(
      `/api/publish-schedules/${encodeURIComponent(id)}/upload-now`,
      { method: "POST" }
    ),

  generatePlan7d: (channel_id: string, days = 7) =>
    apiFetch<{ job: JobRecord }>("/api/strategist/plan-7d", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel_id, days }),
    }),
  listPlans: (channelId: string) =>
    apiFetch<{ plans: ContentPlan[] }>(`/api/strategist/plans?channel_id=${encodeURIComponent(channelId)}`),
  patchPlanItem: (itemId: string, payload: Partial<ContentPlanItem>) =>
    apiFetch<{ item: ContentPlanItem }>(`/api/strategist/items/${encodeURIComponent(itemId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  approvePlanItem: (itemId: string) =>
    apiFetch<{ item: ContentPlanItem }>(`/api/strategist/items/${encodeURIComponent(itemId)}/approve`, {
      method: "POST",
    }),
  rejectPlanItem: (itemId: string) =>
    apiFetch<{ item: ContentPlanItem }>(`/api/strategist/items/${encodeURIComponent(itemId)}/reject`, {
      method: "POST",
    }),
  approveAllPlan: (planId: string) =>
    apiFetch<{ approved_count: number }>(`/api/strategist/plans/${encodeURIComponent(planId)}/approve-all`, {
      method: "POST",
    }),

  listTrendSources: (sourceType?: string) =>
    apiFetch<{ sources: TrendSource[]; stats: TrendStats }>(
      sourceType ? `/api/trends/sources?source_type=${encodeURIComponent(sourceType)}` : "/api/trends/sources"
    ),
  createTrendSource: (payload: {
    source_type: "youtube_channel" | "rss" | "youtube_keyword";
    name: string;
    identifier: string;
    language: "vi" | "en";
    group_tag?: string;
    notes?: string;
    enabled?: boolean;
  }) =>
    apiFetch<{ source: TrendSource }>("/api/trends/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  patchTrendSource: (
    id: string,
    payload: Partial<Pick<TrendSource, "name" | "identifier" | "language" | "group_tag" | "notes" | "enabled">>
  ) =>
    apiFetch<{ source: TrendSource }>(`/api/trends/sources/${encodeURIComponent(id)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteTrendSource: (id: string) =>
    apiFetch<{ ok: boolean }>(`/api/trends/sources/${encodeURIComponent(id)}`, { method: "DELETE" }),
  scanTrends: (payload: { window_hours?: number; max_search_calls?: number; dry_run?: boolean } = {}) =>
    apiFetch<{ job: JobRecord; used_quick_fallback?: boolean; notice?: string | null }>(
      "/api/trends/scan",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  listTrendBriefs: (
    params: { status?: string; niche_tag?: string; hide_duplicates?: boolean; daily_top?: number } = {}
  ) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    if (params.niche_tag) qs.set("niche_tag", params.niche_tag);
    if (params.hide_duplicates) qs.set("hide_duplicates", "true");
    if (params.daily_top) qs.set("daily_top", String(params.daily_top));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<{
      briefs: TrendBrief[];
      top_briefs?: TrendBrief[];
      more_briefs?: TrendBrief[];
      ai_configured?: boolean;
    }>(`/api/trends/briefs${suffix}`);
  },
  patchTrendBrief: (id: string, payload: { status?: string; used_project_slug?: string }) =>
    apiFetch<{ brief: TrendBrief }>(`/api/trends/briefs/${encodeURIComponent(id)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listTrendItems: (limit = 80) =>
    apiFetch<{ items: TrendItem[] }>(`/api/trends/items?limit=${limit}`),
  briefToProject: (id: string) =>
    apiFetch<TrendToProjectSeed>(`/api/trends/briefs/${encodeURIComponent(id)}/to-project`, {
      method: "POST",
    }),

  getDashboardOverview: (channelId?: string) =>
    apiFetch<DashboardOverview>(
      channelId
        ? `/api/dashboard/overview?channel_id=${encodeURIComponent(channelId)}`
        : "/api/dashboard/overview"
    ),
  updateChannelGoal: (channelId: string, payload: Partial<ChannelGoal>) =>
    apiFetch<{ goal: ChannelGoal }>(`/api/dashboard/goals/${encodeURIComponent(channelId)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  checkDuplicateIdea: (text: string, excludeSlug?: string) =>
    apiFetch<DuplicateCheckResponse>("/api/dashboard/check-duplicate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, exclude_slug: excludeSlug }),
    }),
  getSequelSeed: (slug: string) =>
    apiFetch<SequelSeed>(`/api/dashboard/sequel-seed/${encodeURIComponent(slug)}`, {
      method: "POST",
    }),

  getGameplayClips: () =>
    apiFetch<{ clips: GameplayClip[] }>("/api/threads/gameplay-clips"),
  uploadGameplayClip: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch<{ uploaded: string; clips: GameplayClip[] }>("/api/threads/gameplay-upload", {
      method: "POST",
      body: fd,
    });
  },
  getThreadsTopics: () =>
    apiFetch<{
      topics: Array<{ id: string; label: string }>;
      voices: Array<{ id: string; label: string }>;
    }>("/api/threads/topics"),
  getThreadsInbox: (topic = "") =>
    apiFetch<{ items: ThreadsInboxItem[]; topics: Record<string, string> }>(
      topic ? `/api/threads/inbox?topic=${encodeURIComponent(topic)}` : "/api/threads/inbox"
    ),
  addThreadsInbox: (payload: { raw_text?: string; topic?: string; source_url?: string }) =>
    apiFetch<{ item: ThreadsInboxItem }>("/api/threads/inbox", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  seedThreadsInbox: () =>
    apiFetch<{ items: ThreadsInboxItem[] }>("/api/threads/inbox/seed", { method: "POST" }),
  deleteThreadsInboxItem: (itemId: string) =>
    apiFetch<{ ok: boolean }>(`/api/threads/inbox/${encodeURIComponent(itemId)}`, { method: "DELETE" }),
  searchThreadsKeyword: (payload: { keyword: string; topic?: string; max_items?: number }) =>
    apiFetch<{ found_count: number; items: ThreadsInboxItem[] }>("/api/threads/search-keyword", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  curateThreads: (payload: {
    item_id?: string;
    raw_text?: string;
    topic_focus?: string;
    max_replies?: number;
    include_cta?: boolean;
    use_ai?: boolean;
  }) =>
    apiFetch<ThreadsCurateResponse>("/api/threads/curate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  createThreadsProject: (payload: CreateThreadsPayload) =>
    apiFetch<CreateThreadsResponse>("/api/threads/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  updateThreadsProject: (slug: string, payload: CreateThreadsPayload) =>
    apiFetch<CreateThreadsResponse>(`/api/threads/projects/${encodeURIComponent(slug)}`, {
      method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    }),
  previewThreadsVoice: async (card: CreateThreadsPayload["cards"][number]) => {
    const response = await fetch("/api/threads/preview-voice", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(card),
    });
    if (!response.ok) throw new Error((await response.json()).detail || "Không tạo được giọng thử.");
    return response.blob();
  },
  getMultichannelReadiness: () =>
    apiFetch<{ readiness: MultichannelReadiness }>("/api/multichannel/readiness"),
  getProjectMultichannel: (slug: string) =>
    apiFetch<MultichannelProjectResponse>(`/api/multichannel/projects/${encodeURIComponent(slug)}`),
  syncProjectMultichannel: (
    slug: string,
    payload: { targets?: string[]; tiktok_caption?: string; facebook_caption?: string;
      schedule_id?: string; video_sha256?: string } = {}
  ) =>
    apiFetch<{ sync: MultichannelSyncSnapshot; readiness: MultichannelReadiness }>(
      `/api/multichannel/projects/${encodeURIComponent(slug)}/sync`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
};
