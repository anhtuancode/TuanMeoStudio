import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Eye,
  Flame,
  FolderOpen,
  Radar,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Target,
  TrendingUp,
  Youtube,
} from "lucide-react";
import { api } from "../../api";
import { getStyleDisplayMeta } from "../../lib/styleMeta";
import type { ActionTodayItem, DashboardOverview, TopHookItem } from "../../types";

const STORAGE_KEY = "tms_dashboard_strategy_collapsed";

function actionToneClasses(tone: ActionTodayItem["tone"]): {
  wrap: string;
  dot: string;
  btn: string;
} {
  switch (tone) {
    case "danger":
      return {
        wrap: "bg-[#FEE2E2]/65 border-[#FECACA] text-[#991B1B]",
        dot: "bg-[#DC2626]",
        btn: "bg-white border-[#FECACA] text-[#B91C1C] hover:bg-[#FEF2F2]",
      };
    case "warning":
      return {
        wrap: "bg-[#FEF3C7]/65 border-[#FDE68A] text-[#92400E]",
        dot: "bg-[#D97706]",
        btn: "bg-white border-[#FDE68A] text-[#B45309] hover:bg-[#FFFBEB]",
      };
    case "success":
      return {
        wrap: "bg-[#DCFCE7]/65 border-[#BBF7D0] text-[#166534]",
        dot: "bg-[#15803D]",
        btn: "bg-white border-[#BBF7D0] text-[#15803D] hover:bg-[#F0FDF4]",
      };
    default:
      return {
        wrap: "bg-[#EEF2FF]/75 border-[#C7D2FE] text-[#312E81]",
        dot: "bg-[#4F46E5]",
        btn: "bg-white border-[#C7D2FE] text-[#4F46E5] hover:bg-[#EEF2FF]",
      };
  }
}

export function OverviewCommandCenter({
  overview,
  selectedChannelId,
  onSelectChannel,
  onFilterDuplicate,
  onFilterStyle,
  onGoalSaved,
  onUseHook,
}: {
  overview: DashboardOverview;
  selectedChannelId?: string;
  onSelectChannel: (id: string) => void;
  onFilterDuplicate: () => void;
  onFilterStyle: (styleRef: string) => void;
  onGoalSaved: () => void;
  onUseHook?: (hook: TopHookItem) => void;
}) {
  const [strategyCollapsed, setStrategyCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) === "1";
    } catch {
      return false;
    }
  });
  const [goalOpen, setGoalOpen] = useState(false);

  const goal = overview.roadmap.goal;
  const [vpw, setVpw] = useState(goal.target_videos_per_week);
  const [subGoal, setSubGoal] = useState(goal.subscriber_goal);
  const [viewsGoal, setViewsGoal] = useState(goal.views_90d_goal);
  const [primaryStyles, setPrimaryStyles] = useState<string[]>(goal.primary_styles);

  useEffect(() => {
    setVpw(goal.target_videos_per_week);
    setSubGoal(goal.subscriber_goal);
    setViewsGoal(goal.views_90d_goal);
    setPrimaryStyles(goal.primary_styles);
  }, [goal.channel_id, goal.target_videos_per_week, goal.subscriber_goal, goal.views_90d_goal, goal.primary_styles]);

  const toggleStrategy = () => {
    setStrategyCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(STORAGE_KEY, next ? "1" : "0");
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const goalChannelId = selectedChannelId || overview.selected_channel_id || "default";
  const saveGoalMut = useMutation({
    mutationFn: () =>
      api.updateChannelGoal(goalChannelId, {
        target_videos_per_week: Number(vpw) || 7,
        subscriber_goal: Number(subGoal) || 1000,
        views_90d_goal: Number(viewsGoal) || 10_000_000,
        primary_styles: primaryStyles,
      }),
    onSuccess: () => {
      setGoalOpen(false);
      onGoalSaved();
    },
  });

  const togglePrimaryStyle = (sref: string) => {
    setPrimaryStyles((prev) =>
      prev.includes(sref) ? prev.filter((x) => x !== sref) : [...prev, sref]
    );
  };

  const { funnel, runway, channel_health, roadmap, style_mix, duplicates, top_hooks, actions_today, heatmap_30d } =
    overview;

  const retentionDisplay = (() => {
    if (channel_health.retention_status === "ready") {
      return `${channel_health.avg_view_percentage.toFixed(1)}%`;
    }
    if (channel_health.retention_status === "scope_required") {
      return "Cần cấp quyền";
    }
    if (channel_health.retention_status === "waiting_48h") {
      return "Chờ >48h";
    }
    if (channel_health.retention_status === "no_videos") {
      return "Chưa có số";
    }
    return "Chưa kết nối";
  })();

  const runwayTone =
    runway.status === "empty"
      ? "text-[#B45309]"
      : runway.status === "low"
      ? "text-[#D97706]"
      : "text-[#15803D]";

  const availableStylesForGoal = Array.from(
    new Set([
      ...style_mix.map((s) => s.style_ref).filter((s) => s && s !== "unknown"),
      "stickman_2d_on_3d",
    ])
  );

  return (
    <div className="space-y-4">
      {/* Top channel switcher & goal trigger */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {overview.channels.length > 1 &&
            overview.channels.map((ch) => {
              const active = ch.id === (selectedChannelId || overview.selected_channel_id);
              return (
                <button
                  key={ch.id}
                  type="button"
                  onClick={() => onSelectChannel(ch.id)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors ${
                    active
                      ? "bg-[#4F46E5] border-[#4F46E5] text-white"
                      : "bg-white border-[#E2E8F0] text-[#334155] hover:bg-[#F8FAFC]"
                  }`}
                >
                  <Youtube className="w-3.5 h-3.5" strokeWidth={1.75} />
                  <span>{ch.title}</span>
                </button>
              );
            })}
          {overview.channels.length === 1 && channel_health.channel_title && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-white border border-[#E2E8F0] text-[#334155]">
              <Youtube className="w-3.5 h-3.5 text-[#DC2626]" strokeWidth={1.75} />
              Kênh: {channel_health.channel_title}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setGoalOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#E2E8F0] hover:bg-[#F8FAFC] text-xs font-semibold text-[#334155]"
          >
            <Target className="w-3.5 h-3.5 text-[#4F46E5]" strokeWidth={1.75} />
            Mục tiêu kênh
          </button>
          <button
            type="button"
            onClick={toggleStrategy}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-white border border-[#E2E8F0] hover:bg-[#F8FAFC] text-xs font-semibold text-[#64748B]"
          >
            {strategyCollapsed ? (
              <>
                <ChevronDown className="w-3.5 h-3.5" strokeWidth={2} />
                Hiện Lộ trình &amp; Radar
              </>
            ) : (
              <>
                <ChevronUp className="w-3.5 h-3.5" strokeWidth={2} />
                Thu gọn Lộ trình
              </>
            )}
          </button>
        </div>
      </div>

      {/* Inline Goal Editor */}
      {goalOpen && (
        <div className="rounded-2xl bg-white border border-[#C7D2FE] p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="text-sm font-bold text-[#0F172A]">
              Thiết lập mục tiêu phát triển kênh
            </div>
            <span className="text-[11px] text-[#64748B]">
              Dùng để tính Kho dự trữ (Runway), cảnh báo lệch ngách &amp; lộ trình kiếm tiền
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <label className="space-y-1">
              <span className="block text-xs font-semibold text-[#475569]">
                Mục tiêu video / tuần
              </span>
              <input
                type="number"
                min={1}
                max={21}
                value={vpw}
                onChange={(e) => setVpw(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] text-sm text-[#0F172A] focus:bg-white focus:outline-none focus:border-[#4F46E5]"
              />
            </label>
            <label className="space-y-1">
              <span className="block text-xs font-semibold text-[#475569]">
                Mục tiêu người đăng ký
              </span>
              <input
                type="number"
                min={10}
                value={subGoal}
                onChange={(e) => setSubGoal(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] text-sm text-[#0F172A] focus:bg-white focus:outline-none focus:border-[#4F46E5]"
              />
            </label>
            <label className="space-y-1">
              <span className="block text-xs font-semibold text-[#475569]">
                Mục tiêu lượt xem (90 ngày)
              </span>
              <input
                type="number"
                min={1000}
                step={100000}
                value={viewsGoal}
                onChange={(e) => setViewsGoal(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] text-sm text-[#0F172A] focus:bg-white focus:outline-none focus:border-[#4F46E5]"
              />
            </label>
          </div>
          <div className="space-y-1.5">
            <span className="block text-xs font-semibold text-[#475569]">
              Ngách / phong cách trụ cột của kênh (bỏ trống = tự động cảnh báo khi pha trộn)
            </span>
            <div className="flex flex-wrap gap-1.5">
              {availableStylesForGoal.map((sref) => {
                const active = primaryStyles.includes(sref);
                return (
                  <button
                    key={sref}
                    type="button"
                    onClick={() => togglePrimaryStyle(sref)}
                    className={`px-2.5 py-1 rounded-full text-xs font-semibold border transition-colors ${
                      active
                        ? "bg-[#EEF2FF] border-[#4F46E5] text-[#4F46E5]"
                        : "bg-white border-[#E2E8F0] text-[#64748B] hover:bg-[#F8FAFC]"
                    }`}
                  >
                    {getStyleDisplayMeta(sref).title}
                  </button>
                );
              })}
            </div>
          </div>
          <div className="flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => setGoalOpen(false)}
              className="px-3 py-1.5 rounded-xl border border-[#E2E8F0] text-xs font-semibold text-[#475569] hover:bg-[#F8FAFC]"
            >
              Hủy
            </button>
            <button
              type="button"
              disabled={saveGoalMut.isPending}
              onClick={() => saveGoalMut.mutate()}
              className="px-4 py-1.5 rounded-xl bg-[#4F46E5] hover:bg-[#4338CA] disabled:opacity-60 text-xs font-semibold text-white"
            >
              {saveGoalMut.isPending ? "Đang lưu..." : "Lưu mục tiêu"}
            </button>
          </div>
        </div>
      )}

      {/* Tier 1: Action Center */}
      <div className="rounded-2xl bg-white border border-[#E2E8F0] p-4 space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-[#475569]">
            <Sparkles className="w-3.5 h-3.5 text-[#4F46E5]" strokeWidth={2} />
            Hôm nay cần làm gì?
          </div>
          <span className="text-[11px] text-[#64748B]">
            Ưu tiên theo tác động đến nhịp đăng &amp; chất lượng kênh
          </span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2.5">
          {actions_today.slice(0, 3).map((item) => {
            const cls = actionToneClasses(item.tone);
            return (
              <div
                key={item.id}
                className={`rounded-xl border px-3.5 py-2.5 flex items-center justify-between gap-3 ${cls.wrap}`}
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 text-xs font-bold truncate">
                    <span className={`w-2 h-2 rounded-full shrink-0 ${cls.dot}`} />
                    <span className="truncate">{item.title}</span>
                  </div>
                  <div className="text-[11px] opacity-90 line-clamp-1 mt-0.5">{item.detail}</div>
                </div>
                {item.to === "#duplicates" ? (
                  <button
                    type="button"
                    onClick={onFilterDuplicate}
                    className={`shrink-0 px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition-colors ${cls.btn}`}
                  >
                    {item.cta_label}
                  </button>
                ) : (
                  <Link
                    to={item.to}
                    className={`shrink-0 px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition-colors ${cls.btn}`}
                  >
                    {item.cta_label}
                  </Link>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Tier 2: 4 Two-Dimensional KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#64748B]">Tổng kho video</span>
            <FolderOpen className="w-4 h-4 text-[#94A3B8]" strokeWidth={1.75} />
          </div>
          <div className="text-[28px] leading-tight font-bold text-[#0F172A] mt-2 tabular-nums">
            {funnel.total_active}
          </div>
          <div className="text-[11.5px] text-[#64748B] mt-1">
            {funnel.ready_unpublished} sẵn sàng chưa đăng • {funnel.in_progress} đang làm
            {funnel.archived > 0 ? ` • ${funnel.archived} cất` : ""}
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#64748B]">Trạng thái YouTube</span>
            <Youtube className="w-4 h-4 text-[#DC2626]" strokeWidth={1.75} />
          </div>
          <div className="text-[28px] leading-tight font-bold text-[#15803D] mt-2 tabular-nums">
            {funnel.public} công khai
          </div>
          <div className="text-[11.5px] text-[#64748B] mt-1">
            {funnel.private_draft} nháp riêng tư • {funnel.scheduled} chờ đăng
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#64748B]">Hiệu suất kênh</span>
            <Eye className="w-4 h-4 text-[#4F46E5]" strokeWidth={1.75} />
          </div>
          <div className="text-[28px] leading-tight font-bold text-[#4F46E5] mt-2 tabular-nums">
            {channel_health.total_views.toLocaleString("vi-VN")} view
          </div>
          <div className="text-[11.5px] text-[#64748B] mt-1" title={channel_health.retention_hint_vi}>
            Giữ chân: <span className="font-semibold text-[#334155]">{retentionDisplay}</span> • +
            {channel_health.subscribers_gained} sub
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#64748B]">Kho dự trữ &amp; Nhịp đăng</span>
            <Flame className="w-4 h-4 text-[#D97706]" strokeWidth={1.75} />
          </div>
          <div className={`text-[28px] leading-tight font-bold mt-2 tabular-nums ${runwayTone}`}>
            {runway.runway_days.toFixed(1).replace(".0", "")} ngày đệm
          </div>
          <div className="text-[11.5px] text-[#64748B] mt-1">
            {runway.published_last_7d}/{runway.target_videos_per_week} video tuần này • chuỗi{" "}
            {runway.current_streak_days} ngày
          </div>
        </div>
      </div>

      {/* Tier 3: Strategic 2-Column Panel */}
      {!strategyCollapsed && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* Left: Roadmap + 30-day Heatmap */}
          <div className="lg:col-span-7 rounded-2xl bg-white border border-[#E2E8F0] p-5 space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-1.5 text-sm font-bold text-[#0F172A]">
                  <TrendingUp className="w-4 h-4 text-[#4F46E5]" strokeWidth={2} />
                  {roadmap.stage_label}
                </div>
                <p className="text-xs text-[#64748B] mt-0.5">{roadmap.next_milestone_vi}</p>
              </div>
              <Link
                to="/analytics"
                className="inline-flex items-center gap-1 text-xs font-semibold text-[#4F46E5] hover:underline whitespace-nowrap"
              >
                Chiến lược &amp; Kế hoạch 7 ngày
                <ArrowRight className="w-3.5 h-3.5" strokeWidth={2} />
              </Link>
            </div>

            {/* 4-stage stepper */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {roadmap.stages.map((st, idx) => (
                <div
                  key={st.key}
                  className={`rounded-xl border px-3 py-2 ${
                    st.active
                      ? "bg-[#EEF2FF] border-[#4F46E5] text-[#312E81]"
                      : st.completed
                      ? "bg-[#DCFCE7]/60 border-[#BBF7D0] text-[#166534]"
                      : "bg-[#F8FAFC] border-[#E2E8F0] text-[#64748B]"
                  }`}
                >
                  <div className="flex items-center gap-1.5 text-[11px] font-bold">
                    {st.completed ? (
                      <CheckCircle2 className="w-3.5 h-3.5 shrink-0 text-[#15803D]" strokeWidth={2} />
                    ) : (
                      <span
                        className={`w-4 h-4 rounded-full text-[10px] flex items-center justify-center shrink-0 ${
                          st.active ? "bg-[#4F46E5] text-white" : "bg-[#E2E8F0] text-[#475569]"
                        }`}
                      >
                        {idx + 1}
                      </span>
                    )}
                    <span className="truncate">{st.label}</span>
                  </div>
                  <div className="text-[10.5px] opacity-85 mt-1 truncate">{st.target_vi}</div>
                </div>
              ))}
            </div>

            {/* Active stage bar + Monetization mini meters */}
            <div className="space-y-2.5">
              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-[#334155]">Tiến độ chặng hiện tại</span>
                  <span className="font-bold text-[#4F46E5] tabular-nums">
                    {roadmap.stage_progress_pct}%
                  </span>
                </div>
                <div className="w-full h-2 rounded-full bg-[#F1F5F9] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-[#4F46E5] transition-all"
                    style={{ width: `${Math.max(3, roadmap.stage_progress_pct)}%` }}
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] px-3 py-2">
                  <div className="flex items-center justify-between text-[11px] text-[#475569]">
                    <span>Người đăng ký (YPP)</span>
                    <span className="font-semibold tabular-nums">
                      {roadmap.monetization.subscribers_current.toLocaleString("vi-VN")} /{" "}
                      {roadmap.monetization.subscribers_goal.toLocaleString("vi-VN")}
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-[#E2E8F0] mt-1.5 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-[#15803D]"
                      style={{ width: `${roadmap.monetization.subscribers_pct}%` }}
                    />
                  </div>
                </div>

                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] px-3 py-2">
                  <div className="flex items-center justify-between text-[11px] text-[#475569]">
                    <span>Lượt xem 90 ngày (YPP)</span>
                    <span className="font-semibold tabular-nums">
                      {roadmap.monetization.views_90d_current.toLocaleString("vi-VN")} /{" "}
                      {roadmap.monetization.views_90d_goal.toLocaleString("vi-VN")}
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-[#E2E8F0] mt-1.5 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-[#4F46E5]"
                      style={{ width: `${roadmap.monetization.views_90d_pct}%` }}
                    />
                  </div>
                </div>
              </div>
            </div>

            {/* 30-Day Publishing Heatmap */}
            <div className="pt-2 border-t border-[#F1F5F9] space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-[#334155]">Nhịp đăng 30 ngày gần nhất</span>
                <span className="text-[11px] text-[#64748B]">
                  {runway.published_last_30d} video • 0 trống / 1 nhẹ / 2+ đậm
                </span>
              </div>
              <div className="grid grid-cols-[repeat(15,minmax(0,1fr))] sm:grid-cols-[repeat(30,minmax(0,1fr))] gap-1">
                {heatmap_30d.map((day) => {
                  const tone =
                    day.count === 0
                      ? "bg-[#F1F5F9]"
                      : day.count === 1
                      ? "bg-[#A5B4FC]"
                      : "bg-[#4F46E5]";
                  const tip =
                    day.count === 0
                      ? `${day.label}: Chưa có video`
                      : `${day.label}: ${day.count} video (${day.titles.join(", ")})`;
                  return (
                    <div
                      key={day.date}
                      title={tip}
                      className={`aspect-square rounded-[4px] ${tone} transition-colors cursor-default`}
                    />
                  );
                })}
              </div>
            </div>

            {roadmap.latest_plan && (
              <div className="rounded-xl bg-[#EEF2FF]/60 border border-[#C7D2FE] px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-xs text-[#312E81]">
                <span>
                  Kế hoạch AI gần nhất ({roadmap.latest_plan.mode === "optimization" ? "Tối ưu 70/30" : "Khám phá"}):{" "}
                  <strong>{roadmap.latest_plan.total_items}</strong> ý tưởng •{" "}
                  <strong>{roadmap.latest_plan.approved_items}</strong> đã duyệt
                </span>
                <Link to="/analytics" className="font-semibold text-[#4F46E5] hover:underline">
                  Xem kế hoạch →
                </Link>
              </div>
            )}
          </div>

          {/* Right: Style Mix + Duplicate Radar + Top Hooks */}
          <div className="lg:col-span-5 rounded-2xl bg-white border border-[#E2E8F0] p-5 space-y-4">
            {/* Style / Niche Pillar Mix */}
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 text-sm font-bold text-[#0F172A]">
                  <BarChart3 className="w-4 h-4 text-[#4F46E5]" strokeWidth={2} />
                  Tỷ trọng ngách / phong cách
                </div>
                <span className="text-[11px] text-[#64748B]">Bấm để lọc kho</span>
              </div>

              {style_mix.length === 0 ? (
                <div className="text-xs text-[#64748B]">Chưa có dự án đang hoạt động.</div>
              ) : (
                <div className="space-y-2">
                  {style_mix.map((s) => {
                    const meta = getStyleDisplayMeta(s.style_ref);
                    return (
                      <button
                        key={s.style_ref}
                        type="button"
                        onClick={() => onFilterStyle(s.style_ref)}
                        className="w-full text-left group space-y-1"
                      >
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-semibold text-[#334155] group-hover:text-[#4F46E5] transition-colors">
                            {meta.title}
                          </span>
                          <span className="text-[#64748B] tabular-nums">
                            {s.count} video ({s.pct}%)
                            {s.avg_views !== null ? ` • TB ${s.avg_views} view` : ""}
                          </span>
                        </div>
                        <div className="w-full h-2 rounded-full bg-[#F1F5F9] overflow-hidden">
                          <div
                            className="h-full rounded-full transition-all"
                            style={{ width: `${Math.max(4, s.pct)}%`, backgroundColor: meta.accent }}
                          />
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}

              {overview.niche_warning_vi && (
                <div className="rounded-xl bg-[#FEF3C7] border border-[#FDE68A] px-3 py-2 flex items-start gap-2 text-[11.5px] text-[#92400E]">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-[#D97706]" strokeWidth={1.75} />
                  <span>{overview.niche_warning_vi}</span>
                </div>
              )}
            </div>

            {/* Duplicate Content Radar ($0 Local) */}
            <div className="pt-3 border-t border-[#F1F5F9] space-y-2.5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 text-sm font-bold text-[#0F172A]">
                  <Radar className="w-4 h-4 text-[#4F46E5]" strokeWidth={2} />
                  Radar chống trùng lặp ($0)
                </div>
                {duplicates.pair_count > 0 && (
                  <button
                    type="button"
                    onClick={onFilterDuplicate}
                    className="text-[11px] font-semibold text-[#DC2626] hover:underline"
                  >
                    Lọc video trùng
                  </button>
                )}
              </div>

              {duplicates.pair_count === 0 ? (
                <div className="rounded-xl bg-[#DCFCE7]/60 border border-[#BBF7D0] px-3 py-2.5 flex items-center gap-2 text-xs text-[#166534]">
                  <ShieldCheck className="w-4 h-4 shrink-0 text-[#15803D]" strokeWidth={2} />
                  <span>0 cặp trùng tiêu đề hoặc câu mở đầu (Hook). An toàn để xuất bản.</span>
                </div>
              ) : (
                <div className="space-y-2 max-h-44 overflow-y-auto pr-1">
                  {duplicates.pairs.slice(0, 4).map((pair) => (
                    <div
                      key={`${pair.slug_a}-${pair.slug_b}`}
                      className={`rounded-xl border px-3 py-2 text-xs space-y-1 ${
                        pair.severity === "high"
                          ? "bg-[#FEE2E2]/60 border-[#FECACA] text-[#991B1B]"
                          : "bg-[#FEF3C7]/60 border-[#FDE68A] text-[#92400E]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 font-semibold">
                        <span className="flex items-center gap-1">
                          <ShieldAlert className="w-3.5 h-3.5 shrink-0" strokeWidth={2} />
                          {pair.reason_vi}
                        </span>
                        <span className="tabular-nums font-bold">{pair.similarity_pct}%</span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1 text-[11px]">
                        <Link
                          to={`/projects/${encodeURIComponent(pair.slug_a)}`}
                          className="underline hover:opacity-80 truncate max-w-[160px]"
                        >
                          {pair.title_a}
                        </Link>
                        <span>↔</span>
                        <Link
                          to={`/projects/${encodeURIComponent(pair.slug_b)}`}
                          className="underline hover:opacity-80 truncate max-w-[160px]"
                        >
                          {pair.title_b}
                        </Link>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Top Hooks (only when metrics exist) */}
            {top_hooks.length > 0 && (
              <div className="pt-3 border-t border-[#F1F5F9] space-y-2">
                <div className="text-xs font-bold text-[#334155]">Hook giữ chân tốt nhất</div>
                <div className="space-y-1.5">
                  {top_hooks.map((h) => (
                    <div
                      key={h.youtube_video_id || h.project_slug}
                      className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] px-3 py-2 text-[11.5px]"
                    >
                      <div className="text-[#0F172A] line-clamp-2 font-medium">“{h.hook_text}”</div>
                      <div className="flex flex-wrap items-center justify-between gap-2 mt-1.5">
                        <span className="text-[#64748B] tabular-nums">
                          {h.views.toLocaleString("vi-VN")} view • Giữ chân {h.avg_view_percentage}% •{" "}
                          {getStyleDisplayMeta(h.style_ref).title}
                        </span>
                        {onUseHook && (
                          <button
                            type="button"
                            onClick={() => onUseHook(h)}
                            className="shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded-lg bg-[#EEF2FF] text-[#4F46E5] hover:bg-[#E0E7FF] text-[11px] font-semibold"
                          >
                            <Sparkles className="w-3 h-3" strokeWidth={2} />
                            Dùng công thức Hook này
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
