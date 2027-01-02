export interface LangOutputSummary {
  enabled: boolean;
  has_output: boolean;
  output_url?: string | null;
  qa_status: string;
}

export interface LangStatusEntry {
  enabled: boolean;
  review?: { blocked: boolean; score?: number | null; issues: number; approved: boolean };
  video_ready: boolean;
  qa_status: string;
  duration_s?: number | null;
  file_size?: number | null;
  mtime?: number | null;
  needs_rerender?: boolean;
  unspliced_clips_count?: number;
  has_srt?: boolean;
  has_ass?: boolean;
  video_path?: string | null;
  output_url?: string | null;
}

export interface VoicePreset {
  id: string;
  label: string;
}

export interface LocalizedSceneText {
  narration: string;
  subtitle_text: string;
  highlight_words: Record<string, string> | string[];
  voice_file?: string;
}

export interface LocalizationMetadata {
  title: string;
  title_options: string[];
  description: string;
  tags: string[];
  default_language: "vi" | "en" | string;
  publish_at?: string | null;
  timezone?: string;
}

export interface LocalizationBlock {
  enabled: boolean;
  voice: string;
  voiceRate: string;
  scenes_text: Record<string, LocalizedSceneText>;
  metadata: LocalizationMetadata;
  outputs: {
    audio: string;
    subtitle_ass: string;
    subtitle_srt: string;
    video: string;
  };
  has_output: boolean;
  output_url?: string | null;
  subtitle_srt_url?: string | null;
  qa_report: QAReport | null;
  qa_status: string;
}

export interface ProjectSummary {
  slug: string;
  title: string;
  engine: string;
  style_ref?: string | null;
  style_name?: string | null;
  scene_count: number;
  images_ready: number;
  clips_ready: number;
  has_output: boolean;
  output_url?: string | null;
  qa_status: string;
  overall_qa_status?: string;
  ready_outputs_count?: number;
  has_vi_output?: boolean;
  needs_rerender?: boolean;
  unspliced_clips_count?: number;
  lang_status?: Partial<Record<"vi" | "en", LangStatusEntry>>;
  bilingual_enabled?: boolean;
  outputs_by_lang?: Partial<Record<"vi" | "en", LangOutputSummary>>;
  total_cost: number;
  thumbnail_url?: string | null;
  archived?: boolean;
  updated_at: number;
}

export interface ProjectListResponse {
  projects: ProjectSummary[];
  ready_outputs_count?: number;
  ready_vi_outputs_count?: number;
  ready_projects_count?: number;
}

export interface StickmanCastItem {
  id: string;
  character_archetype?: string;
  outfit_type: string;
  outfit_color: string;
  headgear: string;
}

export interface StickmanOverlayItem {
  character_id: string;
  voice?: string;
  character_archetype?: string;
  expression: string;
  pose: string;
  opening_pose?: string;
  position: string;
  facing: string;
  view_id?: string;
  prop?: string;
  scale?: number;
}

export interface LibraryAsset {
  id: string;
  name: string;
  location: string;
  view: string;
  tags: string;
  url: string;
  state: string;
  uses: number;
  last_used?: string;
  width: number;
  height: number;
}

export interface Shot {
  props?: string[];
  focus?: number[];
  allow_blank?: boolean;
  slide?: { image: string; from: number[]; to: number[] };
  id: string;
  image: string;
  view_id?: string;
  shot_type?: string;
  camera_angle?: string;
  motion?: string;
  cut_before?: { phrase: string };
  locked?: boolean;
  layered?: boolean;
  anchors?: Record<string, number[]>;
  mask?: number[];
  window?: number[];
  vehicle?: { mode: "tracking" | "exterior"; speed: number; door?: number };
  effect?: string;
  transfer?: { from: string; to: string; time: number };
  asset_id?: string;
  stickman_overlay?: StickmanOverlayItem[];
}

export interface Catalog2D {
  locations: { id: string; theme: string; label_vi: string; tags_vi: string; accent_hex: string }[];
  total_locations: number;
  views_6: string[];
  lightings_3: string[];
  total_bg_combinations: number;
  expressions: string[];
  expressions_by_group: Record<string, string[]>;
  character_views: string[];
  actions: string[];
  actions_by_group: Record<string, string[]>;
  cast: string[];
  cast_12: string[];
  props: string[];
  topics: { id: string; label_vi: string }[];
}

export interface ActionTrack {
  prop?: "coffee" | "phone" | "wallet" | "money" | "receipt" | "box" | "bag" | "card" | "laptop" | "watch";
  actor: string;
  action: string;
  start: number;
  end: number;
}

export interface SceneItem {
  chapter?: number;
  chapter_title?: string;
  event?: string;
  detail?: string;
  action?: string;
  survival_state?: {day: number; water: number; battery: number};
  survival_hud?: {day: string; resources: string[]};
  stage3d?: import("../../remotion/src/stage3d/stage").Scene;
  action_tracks?: ActionTrack[];
  voice_file?: string;
  shots?: Shot[];
  shot_revision?: string;
  location_id?: string;
  visual_warnings?: string[];
  shot_urls?: (string | null)[];
  id: string;
  phase?: string;
  beat?: string;
  hero_reason?: string;
  narration?: string;
  subtitle_text?: string;
  image_prompt?: string;
  motion?: string;
  transition?: string;
  animate?: boolean;
  video_prompt?: string;
  highlight_words?: Record<string, string> | string[];
  scene_style?: string;
  shot_type?: string;
  camera_angle?: string;
  bgm_mode?: string;
  counter_badge?: Record<string, unknown> | null;
  sfx?: string;
  sfx_cues?: Array<{ type: string; sfx: string; anchor_word?: string; offset_sec?: number }>;
  pause_after_ms?: number;
  voice_profile?:import("./components/VoiceStudio").Profile;
  voice_direction?: { emotion: string; emphasis: string; pause_before_ms: number };
  reaction_icon?: string;
  diagram_type?: string;
  diagram_items?: string[];
  render_source?: "clip" | "image" | "missing";
  visual: {
    source?: "auto" | "image" | "clip";
    mode: "camera" | "i2v";
    motion_prompt: string;
    clip_trim_start?: number;
    clip_trim_end?: number | null;
  };
  has_image: boolean;
  image_url?: string | null;
  has_bg_layer?: boolean;
  stickman_overlay?: StickmanOverlayItem[];
  character_ids?: string[];
  active_speaker_id?: string;
  subtitle_y_ratio?: number;
  has_clip: boolean;
  clip_url?: string | null;
  i2v_status?: string | null;
  image_status?: string | null;
}

export interface QAIssue {
  type: string;
  anchors?: string[];
  start?: number | null;
  end?: number | null;
  scene_ids?: string[];
  scene_id?: string | null;
  severity: "failed" | "warning" | string;
}

export interface QAReport {
  az_review?: {
    passed: boolean;
    sheet?: string;
    ai: { status: string; reason?: string; score?: number; scenes?: { id: string; score: number; critical: boolean; defects: string[] }[] };
    scenes: { id: string; times: number[]; errors: string[]; match?: number }[];
  };
  director?: {cameras:number[];measured_shots:number;matched:number;planned_shots:number;flags:string[];target_sec:number;median_sec:number;shot_map:{scene:string;cameras:number[]}[]};
  content_check?: "compared" | "samples_only" | "unverified";
  production?: {
    seconds: Record<string, number>;
    total_seconds: number;
    image_seconds?: number;
    pipeline?: { seconds: Record<string, number>; total_seconds: number };
    rendered: string[];
    reused: string[];
    retry: number;
  };
  release_gate?: { passed: boolean; reasons: string[]; creative_score: number; weakest_scene_score: number };
  creative_error?: string;
  creative?: {
    score: number;
    categories: Record<string, number>;
    weak_scene_ids: string[];
    scenes: { scene_id: string; start_sec: number; end_sec: number; score: number;
      issues: { category: string; message: string; suggestion: string }[] }[];
    repair?: { applied: boolean; before: number; scene_ids: string[]; reason?: string };
  };
  loudness?: { integrated_lufs?: number; true_peak_dbtp?: number };
  video_sha256?: string;
  status: "passed" | "warning" | "failed" | string;
  issues: QAIssue[];
  video?: Record<string, unknown>;
  audio?: Record<string, unknown>;
  metrics?: {
    duration_s?: number;
  };
}

export interface ProjectDetail {
  survival_plan?: {seconds: number; backgrounds: number; reused: number; requests: number; limit: number;
    shots: {id: string; start: number; duration: number; source: string}[]};
  slug: string;
  commercial_preview_url?: string | null;
  style_name?: string | null;
  overall_qa_status?: string;
  ready_outputs_count?: number;
  lang_status?: Partial<Record<"vi" | "en", LangStatusEntry>>;
  project: {
    audio?: { bgm_volume_db?: number };
    engine?: string;
    style_ref?: string;
    composite_mode?: string;
    render_mode?: string;
    director_skill?: string;
    stickman_cast?: StickmanCastItem[];
    meta?: {
      voice_profile?:import("./components/VoiceStudio").Profile;
      preset?: string;
      version?: number;
      title?: string;
      voice?: string;
      voiceRate?: string;
      language?: string;
      style?: string;
      category?: string;
      durationSec?: number;
      targetDurationSec?: number;
      motion_mode?: "hybrid" | "full_motion" | string;
    };
    character_profiles?: Record<
      string,
      {
        id?: string;
        name?: string;
        role?: string;
        appearance?: string;
        hair?: string;
        outfit?: string;
        accessories?: string;
        proportions?: string;
      }
    >;
    pipeline?: Record<string, unknown>;
    generation_meta?: {
      writer_model?: string;
      critic_model?: string;
      retention_feedback?: { sample_size: number; hook_retention_3s: number; end_pct: number; advice: string };
      script_review?: {
        angles: { angle: string; score: number; audience: string; payoff: string; reason: string }[];
        issues: string[];
      };
      storyboard_model?: string;
      render_mode?: string;
      hook_score?: HookScore;
    };
    scenes: SceneItem[];
  };
  review_status?: ReviewStatus;
  approved_qa_warning?: boolean;
  image_review?: Record<string, { passed?: boolean; defects?: string[]; qa_skipped?: boolean }>;
  content_analysis?: ContentAnalysis;
  hook_candidates?: HookCandidate[];
  seo?: SeoMetadata | null;
  first_comment_text?: string;
  primary_lang?: "vi" | "en";
  localizations?: Partial<Record<"vi" | "en", LocalizationBlock>>;
  voice_presets?: Partial<Record<"vi" | "en", VoicePreset[]>>;
  state: Record<string, unknown>;
  image_state: Record<string, unknown>;
  qa_report: QAReport | null;
  has_output: boolean;
  output_url?: string | null;
  needs_rerender?: boolean;
  unspliced_clips_count?: number;
  total_cost: number;
  archived?: boolean;
}

export interface StyleSummary {
  name: string;
  is_preset?: boolean;
  graphics: string;
  tone: string;
  scene_count?: number;
  updated_at: number;
}

export interface StyleProfile {
  name?: string;
  is_preset?: boolean;
  visual_style: {
    graphics: string;
    lighting: string;
    palette: string[];
    negative_prompt: string;
  };
  pacing: {
    scene_count: number;
    average_scene_seconds: number;
    motions: string[];
  };
  storytelling: {
    hook: string;
    structure: string;
    twist: string;
    tone: string;
  };
  audio_subtitle: {
    voiceRate: string;
    voice: string;
    subtitle_style: string;
    highlight_groups: string[];
  };
}

export interface JobRecord {
  id: string;
  kind: string;
  project_slug?: string | null;
  stage?: string | null;
  params: Record<string, unknown>;
  status: "QUEUED" | "RUNNING" | "COMPLETED" | "SUCCEEDED" | "FAILED" | "CANCELLED" | "INTERRUPTED" | string;
  progress_pct: number;
  pid?: number | null;
  error?: string | null;
  error_code?: string | null;
  user_message_vi?: string | null;
  suggested_action?: string | null;
  recoverable?: boolean;
  logs: string;
  created_at: string;
  started_at?: string | null;
  finished_at?: string | null;
}

export interface JobEvent {
  job_id: string;
  kind: string;
  project_slug?: string | null;
  stage?: string | null;
  status: string;
  progress_pct: number;
  log_line: string;
  error?: string | null;
  error_code?: string | null;
  user_message_vi?: string | null;
  suggested_action?: string | null;
}

export type ReviewStatus = "draft_script" | "script_approved" | "images_ready" | "visual_approved" | "rendered_review" | "approved";

export interface ContentAnalysis {
  core_angle: string;
  twist_point: string;
  retention_plan: string;
  cta_strategy: string;
}

export interface HookCandidate {
  hook: string;
  subtitle_text?: string;
  score: number;
  passed: boolean;
  issues?: string[];
}

export interface LintPreviewResponse {
  hook_lint: {
    hook: string;
    score: number;
    passed: boolean;
    issues: string[];
  } | null;
  title_lint: {
    title: string;
    main_title: string;
    main_len: number;
    score: number;
    passed: boolean;
    issues: string[];
    suggested_title: string;
  } | null;
  word_budget: {
    total_words: number;
    min_words: number;
    max_words: number;
    ok: boolean;
  };
}

export interface ReviewStatePatch {
  video_sha256?: string;
  accept_warning?: boolean;
  review_status?: ReviewStatus;
  selected_hook?: string;
  title?: string;
  description?: string;
  first_comment_text?: string;
}

export interface HookScore {
  score: number;
  passed: boolean;
  issues?: string[];
}

export interface PreflightCheckResponse {
  ok: boolean;
  checks: {
    disk?: { ok: boolean; free_gb?: number; min_free_gb?: number; error?: string };
    tools?: { ok: boolean; ffmpeg?: boolean; ffprobe?: boolean };
    youtube?: {
      ok: boolean;
      reason?: string;
      channel_id?: string;
      oauth_ok?: boolean;
      quota_remaining?: number;
      min_quota?: number;
      error?: string;
    };
  };
  errors_vi: string[];
}

export interface HealthResponse {
  survival?: boolean;
  survival_writer?: boolean;
  survival_cloud?: boolean;
  ok: boolean;
  cafe_3d?: boolean;
  stage3d?: boolean;
  version?: string;
  render_concurrency?: number;
}

export interface SettingsResponse {
  version?: string;
  secrets: Record<string, { configured: boolean; last4: string }>;
  config: Record<string, string>;
  diagnostics: {
    ffmpeg: { available: boolean; version: string };
    nvenc: { available: boolean };
    node: { available: boolean; version: string };
    remotion: { available: boolean };
  };
}

export interface SeoMetadata {
  title_options: string[];
  selected_title: string;
  description: string;
  tags: string[];
  thumbnail_scene_id: string;
  thumbnail_path?: string | null;
  pinned_comment?: string;
  pre_publish_checklist?: Array<{ id: string; label: string; status: string }>;
}

export interface SfxCueItem {
  id: string;
  label_vi: string;
  file: string;
}

export interface ChannelConfigWarning {
  code: string;
  channel_id: string;
  channel_title: string;
  match: string;
  message: string;
}

export interface QuotaBuckets {
  uploads_used: number;
  uploads_limit: number;
  uploads_remaining: number;
  search_limit: number;
  read_units_used: number;
  read_units_limit: number;
}

export interface YouTubeChannel {
  id: string;
  title: string;
  avatar_url?: string;
  default_language?: "" | "vi" | "en";
  default_description_footer?: string;
  default_tags?: string[];
  default_category_id?: string;
  status: "ACTIVE" | "TOKEN_EXPIRED" | "SCOPE_UPGRADE_REQUIRED" | string;
  is_verified_audit: boolean;
  can_schedule?: boolean;
  quota_date_pt: string;
  quota_used: number;
  quota_limit: number;
  quota_remaining: number;
  uploads_used_today?: number;
  quota_buckets?: QuotaBuckets;
  config_warnings?: ChannelConfigWarning[];
}

export interface SchedulePreset {
  id: string;
  label: string;
  language: "vi";
  is_secondary?: boolean;
  weekday_window: string;
  weekend_window: string;
  active_window: string;
  is_weekend: boolean;
  default_time: string;
  max_time?: string | null;
  min_lead_hours: number;
  timezone: string;
  scheduled_at_utc: string;
  scheduled_at_vn: string;
}

export interface RetentionSummary {
  features?: RetentionReport["features"];
  duration_sec?: number;
  mean_retention_pct?: number;
  id: string;
  title: string;
  project_slug: string;
  channel_id: string;
  style: string;
  topic: string;
  imported_at: string;
  hook_retention_3s: number;
  end_pct: number;
}

export interface RetentionReport {
  mean_retention_pct?: number;
  quartiles?: number[];
  one_priority_fix?: string;
  features?: { hook_type: string; director_skill: string; edit_style: string; voice: string; voice_rate: string;
    scene_count: number; avg_scene_sec: number; sfx_count: number; creative_score?: number };
  metrics?: Record<string, number>;
  title: string;
  project_slug: string;
  video_id: string;
  duration_sec: number;
  estimated: boolean;
  start_pct: number;
  hook_retention_3s: number;
  hook_drop_3s: number;
  hook_leak: boolean;
  end_pct: number;
  priority_scene_id: string | null;
  scene_breakdown: {
    shots?: { id: string; start_sec: number; end_sec: number; drop_pct: number }[];
    scene_id: string;
    start_sec: number;
    end_sec: number;
    retention_start: number;
    retention_end: number;
    drop_pct: number;
    narration: string;
    suggestion: string;
  }[];
}

export interface PublishSchedule {
  distribution?: {
    state?: "WAITING" | "PARTIAL" | "FAILED" | "DONE";
    targets?: string[];
    captions?: MultichannelCaptions;
    sent_captions?: Record<string, string>;
    results?: Record<string, MultichannelChannelResult>;
    synced_at?: string;
    error?: string;
    tiktok_mode?: string;
  };
  approved_video_sha256?: string | null;
  id: string;
  project_slug: string;
  channel_id: string;
  language?: "" | "vi" | "en";
  title: string;
  description: string;
  tags: string[];
  mode: "private_draft" | "unlisted" | "scheduled" | "public" | string;
  scheduled_at?: string | null;
  status: "DRAFT" | "QUEUED" | "UPLOADING" | "UPLOADED" | "SKIPPED_DUPLICATE" | "FAILED" | string;
  youtube_video_id?: string | null;
  youtube_privacy_status?: string | null;
  youtube_upload_status?: string;
  youtube_publish_at?: string;
  youtube_status_reason?: string;
  last_synced_at?: string | null;
  duplicate_of_schedule_id?: string | null;
  idempotency_key?: string | null;
  allow_qa_override: boolean;
  first_comment_text?: string;
  first_comment_id?: string;
  first_comment_posted_at?: string;
  comment_status?: "NONE" | "PENDING" | "POSTED" | "SKIPPED" | "FAILED" | string;
  comment_id?: string;
  comment_error?: string;
  error?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BatchPublishResultItem {
  ok: boolean;
  channel_id: string;
  language: string;
  schedule: PublishSchedule | null;
  job: JobRecord | null;
  warning: string | null;
  error: string | null;
}

export interface BatchPublishResponse {
  results: BatchPublishResultItem[];
  succeeded: number;
  failed: number;
}

export interface BatchImageUploadResponse {
  slug: string;
  total_uploaded: number;
  matched: Array<{ filename: string; scene_id: string; image_url: string }>;
  skipped: Array<{ filename: string; reason: string }>;
}

export interface BatchClipUploadResponse {
  slug: string;
  total_uploaded: number;
  matched: Array<{ filename: string; scene_id: string; clip_url: string }>;
  skipped: Array<{ filename: string; reason: string }>;
}

export interface ContentPlanItem {
  id: string;
  plan_id: string;
  channel_id: string;
  scheduled_at_utc: string;
  slug: string;
  style_ref: string;
  idea: string;
  hook_angle: string;
  target_duration_sec: number;
  rationale: string;
  status: string;
  project_slug?: string | null;
  schedule_id?: string | null;
  last_error?: string | null;
}

export interface ContentPlan {
  id: string;
  channel_id: string;
  mode: "exploration" | "optimization" | string;
  insights: string[];
  status: string;
  created_at: string;
  items: ContentPlanItem[];
}

export interface TrendSource {
  id: string;
  source_type: "youtube_channel" | "rss" | "youtube_keyword";
  name: string;
  identifier: string;
  resolved_channel_id: string;
  uploads_playlist_id: string;
  language: "vi" | "en";
  group_tag: string;
  notes: string;
  enabled: boolean;
  is_preset: boolean;
  last_fetched_at: string;
  last_status: string;
  last_error: string;
  created_at: string;
}

export interface TrendStats {
  total_count: number;
  enabled_count: number;
  youtube_channels_count: number;
  rss_count: number;
  keywords_count: number;
  search_calls_today: number;
  daily_search_cap: number;
  read_units_today: number;
  active_items_count: number;
  new_briefs_count: number;
  quota_date_pt: string;
}

export interface ScoreBreakdownItem {
  label: string;
  score: number;
  max: number;
}

export interface ScoreBreakdown {
  mode: string;
  total: number;
  components: ScoreBreakdownItem[];
}

export interface TrendItem {
  id: string;
  source_id: string;
  source_type: string;
  external_id: string;
  title: string;
  url: string;
  summary_raw: string;
  author: string;
  language: string;
  published_at: string;
  duration_s: number;
  is_short_candidate: boolean;
  views: number;
  likes: number;
  comments: number;
  top_comments: string[];
  velocity_score: number;
  engagement_rate: number;
  rank_score: number;
  score_breakdown?: ScoreBreakdown | null;
  cluster_id: string;
  fetched_at: string;
  expires_at: string;
  days_remaining?: number;
}

export interface TrendBrief {
  id: string;
  run_id: string;
  topic_title: string;
  angle_vi: string;
  hook_pattern: string;
  audience_questions: string[];
  key_facts: string[];
  source_item_ids: string[];
  source_links: string[];
  niche_tag: string;
  trend_score: number;
  score_breakdown?: ScoreBreakdown | null;
  is_duplicate_of_project: boolean;
  duplicate_project_slug: string;
  status: "new" | "saved" | "used" | "dismissed" | string;
  used_project_slug: string;
  created_at: string;
}

export interface TrendToProjectSeed {
  brief_id: string;
  topic_title: string;
  suggested_style: string;
  idea_seed: string;
  key_facts: string[];
  audience_questions: string[];
  hook_pattern: string;
  source_links: string[];
}

export interface ChannelGoal {
  channel_id: string;
  target_videos_per_week: number;
  primary_styles: string[];
  subscriber_goal: number;
  views_90d_goal: number;
  notes: string;
  updated_at: string;
}

export interface DashboardFunnel {
  total_active: number;
  archived: number;
  no_images: number;
  in_progress: number;
  ready_total: number;
  ready_unpublished: number;
  scheduled: number;
  private_draft: number;
  public: number;
  failed_schedules: number;
}

export interface DashboardRunway {
  ready_buffer: number;
  target_videos_per_week: number;
  runway_days: number;
  status: "empty" | "low" | "healthy" | string;
  published_last_7d: number;
  published_last_30d: number;
  current_streak_days: number;
}

export interface HeatmapDay {
  date: string;
  label: string;
  count: number;
  titles: string[];
}

export interface ChannelHealth {
  connected: boolean;
  channel_id: string | null;
  channel_title: string | null;
  channel_status: string | null;
  total_views: number;
  avg_view_percentage: number;
  subscribers_gained: number;
  tracked_videos: number;
  mature_videos: number;
  retention_status: "no_channel" | "scope_required" | "no_videos" | "waiting_48h" | "ready" | string;
  retention_hint_vi: string;
}

export interface RoadmapStage {
  key: string;
  label: string;
  target_vi: string;
  completed: boolean;
  active: boolean;
}

export interface DashboardRoadmap {
  current_stage: "cold_start" | "exploration" | "optimization" | "monetization" | string;
  stage_label: string;
  stage_progress_pct: number;
  next_milestone_vi: string;
  stages: RoadmapStage[];
  goal: ChannelGoal;
  monetization: {
    subscribers_current: number;
    subscribers_goal: number;
    subscribers_pct: number;
    views_90d_current: number;
    views_90d_goal: number;
    views_90d_pct: number;
  };
  latest_plan: {
    id: string;
    mode: string;
    total_items: number;
    approved_items: number;
    scheduled_items: number;
    created_at: string;
  } | null;
}

export interface StyleMixEntry {
  style_ref: string;
  count: number;
  pct: number;
  avg_views: number | null;
}

export interface DuplicatePair {
  slug_a: string;
  title_a: string;
  slug_b: string;
  title_b: string;
  similarity_pct: number;
  title_similarity_pct: number;
  hook_similarity_pct: number;
  match_type: "title" | "hook" | "both" | string;
  severity: "high" | "warning" | string;
  reason_vi: string;
}

export interface DuplicateSlugInfo {
  max_similarity_pct: number;
  severity: "high" | "warning" | string;
  peers: Array<{
    slug: string;
    title: string;
    similarity_pct: number;
    match_type: string;
  }>;
}

export interface DashboardDuplicates {
  pair_count: number;
  high_count: number;
  warning_count: number;
  pairs: DuplicatePair[];
  by_slug: Record<string, DuplicateSlugInfo>;
}

export interface ActionTodayItem {
  id: string;
  tone: "danger" | "warning" | "info" | "success" | string;
  title: string;
  detail: string;
  cta_label: string;
  to: string;
}

export interface ProjectPublishInfo {
  state: "public" | "scheduled" | "uploading" | "private_draft" | "unlisted" | "failed" | "unscheduled" | string;
  schedule_id: string | null;
  channel_id: string | null;
  youtube_video_id: string | null;
  scheduled_at: string | null;
  views: number | null;
  avg_view_percentage: number | null;
  performance_score: number | null;
  duration_s: number | null;
  hook_text: string;
}

export interface TopHookItem {
  project_slug: string;
  youtube_video_id: string;
  hook_text: string;
  style_ref: string;
  views: number;
  avg_view_percentage: number;
  performance_score: number;
}

export interface DashboardOverview {
  channels: YouTubeChannel[];
  selected_channel_id: string | null;
  funnel: DashboardFunnel;
  runway: DashboardRunway;
  heatmap_30d: HeatmapDay[];
  channel_health: ChannelHealth;
  roadmap: DashboardRoadmap;
  style_mix: StyleMixEntry[];
  niche_warning_vi: string | null;
  duplicates: DashboardDuplicates;
  top_hooks: TopHookItem[];
  actions_today: ActionTodayItem[];
  project_publish_map: Record<string, ProjectPublishInfo>;
}

export interface DuplicateCheckMatch {
  slug: string;
  title: string;
  source: "project" | "youtube" | string;
  similarity_pct: number;
  severity: "high" | "warning" | "low" | string;
  matched_on: "title" | "hook" | string;
}

export interface DuplicateCheckResponse {
  has_high_duplicate: boolean;
  has_warning: boolean;
  matches: DuplicateCheckMatch[];
}

export interface SequelSeed {
  source_slug: string;
  source_title: string;
  part_number: number;
  suggested_slug: string;
  suggested_style: string;
  characters_count: number;
  idea_seed: string;
}

export interface HookSeed {
  project_slug: string;
  hook_text: string;
  style_ref: string;
  views: number;
  avg_view_percentage: number;
}

export interface SceneReviewItem {
  scene_id: string;
  passed: boolean;
  score: number;
  critical_issue: boolean;
  issue_vi: string;
  fix_suggestion_vi: string;
}

export interface VideoReviewReport {
  status: "approved" | "rejected" | "needs_attention" | string;
  can_publish: boolean;
  overall_score: number;
  watermark_detected: boolean;
  review_mode: "ai_and_local" | "local_only" | "manual" | string;
  summary_vi: string;
  blocking_issues: string[];
  scene_reviews: SceneReviewItem[];
  manual_approved?: boolean;
  manual_note?: string;
  video_sha256?: string;
  reviewed_at?: string;
  sheet_file?: string;
}

export interface VideoReviewStatusResponse {
  video_exists: boolean;
  review: VideoReviewReport | null;
  is_stale: boolean;
  can_publish: boolean;
  sheet_exists: boolean;
  sheet_url: string | null;
}

export type ThreadCardType = "post" | "reply" | "cta";

export interface ThreadCard {
  type: ThreadCardType;
  handle: string;
  avatar_color: string;
  text: string;
  narration: string;
  voice?: string;
  likes: string;
  comments: string;
  sfx: string;
  pause_after_ms: number;
}

export interface GameplayClip {
  name: string;
  size_mb: number;
}

export interface CreateThreadsPayload {
  title: string;
  theme: "dark" | "light";
  layout_mode?: "pinned_topic" | "single_card";
  topic?: string;
  topic_label?: string;
  dim_gameplay?: boolean;
  gameplay_clip: string;
  bgm?: string;
  cards: ThreadCard[];
  render_now?: boolean;
}

export interface CreateThreadsResponse {
  slug: string;
  project: Record<string, unknown>;
  job: JobRecord | null;
}

export interface ThreadsInboxReply {
  handle: string;
  text: string;
  likes: string;
  comments: string;
}

export interface ThreadsInboxItem {
  id: string;
  title: string;
  topic: string;
  topic_label: string;
  source_url: string;
  root_post: ThreadsInboxReply;
  replies: ThreadsInboxReply[];
  replies_count: number;
  engagement_score: number;
  created_at: string;
}

export interface ThreadsCurateResponse {
  item_id: string;
  title: string;
  topic: string;
  topic_label: string;
  total_candidates: number;
  filtered_candidates: number;
  ai_selected_count: number;
  cards: Array<Omit<ThreadCard, "avatar_color"> & { avatar_color?: string }>;
}

export interface ChannelSelection {
  targets: string[];
  tiktok_caption: string;
  facebook_caption: string;
}

export interface MultichannelReadiness {
  auto_sync_on_youtube: boolean;
  export_pack: { configured: boolean; sync_dir: string };
  tiktok: { configured: boolean; mode: string };
  facebook_reels: { configured: boolean; page_id: string };
  webhook: { configured: boolean };
}

export interface MultichannelCaptions {
  youtube: { title: string; description: string; first_comment: string };
  tiktok: { caption: string; hashtags: string[] };
  facebook_reels: { caption: string; hashtags: string[] };
}

export interface MultichannelChannelResult {
  ok: boolean;
  channel: string;
  status?: string;
  pack_dir?: string;
  video_file?: string;
  video_id?: string;
  publish_id?: string;
  message: string;
}

export interface MultichannelSyncSnapshot {
  sent_captions?: Record<string, string>;
  video_sha256?: string;
  slug: string;
  synced_at: string;
  captions: MultichannelCaptions;
  results: Record<string, MultichannelChannelResult>;
}

export interface MultichannelProjectResponse {
  slug: string;
  video_ready: boolean;
  captions: MultichannelCaptions;
  last_sync: MultichannelSyncSnapshot | null;
  readiness: MultichannelReadiness;
}
