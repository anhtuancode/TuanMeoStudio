import { useEffect, useId, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  CheckCircle2,
  Chrome,
  Filter,
  Inbox,
  MessageSquareText,
  Play,
  Plus,
  Search,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { api } from "../api";
import type { CreateThreadsPayload, GameplayClip, ThreadCard, ThreadCardType as CardType, ThreadsInboxItem } from "../types";

const AVATAR_COLORS = ["#38BDF8", "#F97316", "#22C55E", "#A855F7", "#EAB308", "#EC4899"];

const TOPIC_OPTIONS = [
  { id: "", label: "Tất cả chủ đề" },
  { id: "hai_huoc", label: "Hài hước / Quê độ" },
  { id: "cong_so", label: "Công sở / Đi làm" },
  { id: "tinh_cam", label: "Tình cảm / Gia đình" },
  { id: "hoc_duong", label: "Học đường / Sinh viên" },
  { id: "doi_song", label: "Tài chính / Đời sống" },
];

const VOICE_OPTIONS = [
  { id: "vieneu:Trúc Ly", label: "Trúc Ly · Nữ trẻ" },
  { id: "vieneu:Thiện Minh", label: "Thiện Minh · Nam trầm" },
  { id: "vieneu:Hải Đăng", label: "Hải Đăng · Nam nhanh" },
  { id: "vieneu:Adam bựa", label: "Adam · Nam hài lầy" },
  { id: "vi-VN-HoaiMyNeural", label: "Hoài My · Nữ dịu" },
];

const SAMPLE_CARDS: ThreadCard[] = [
  {
    type: "post",
    handle: "@chuyen_cong_so",
    avatar_color: "#38BDF8",
    text: "Câu nói kinh điển nhất của sếp lúc 5h25 chiều thứ Sáu làm bạn nhớ mãi không quên là gì?",
    narration: "",
    voice: "vieneu:Trúc Ly",
    likes: "4.8K",
    comments: "342",
    sfx: "ui_click",
    pause_after_ms: 220,
  },
  {
    type: "reply",
    handle: "@ha_marketing",
    avatar_color: "#F97316",
    text: "Anh ko ép làm cuối tuần đâu, sáng thứ Hai 8h có bản hoàn chỉnh trên bàn anh là đc.",
    narration: "",
    voice: "vieneu:Thiện Minh",
    likes: "2.2K",
    comments: "58",
    sfx: "soft_pop",
    pause_after_ms: 190,
  },
  {
    type: "reply",
    handle: "@linh_design",
    avatar_color: "#22C55E",
    text: "Em ơi sửa nhẹ giúp anh cái banner này 5 phút thôi, thứ Hai khách xem rồi mà tới Chủ nhật anh mới gửi góp ý.",
    narration: "",
    voice: "vieneu:Hải Đăng",
    likes: "1.9K",
    comments: "46",
    sfx: "pop",
    pause_after_ms: 190,
  },
  {
    type: "cta",
    handle: "@ban_nghi_sao",
    avatar_color: "#EAB308",
    text: "Còn bạn rơi vào cảnh này thì xử lý sao? Kể ở dưới bình luận nhé!",
    narration: "",
    voice: "vieneu:Adam bựa",
    likes: "",
    comments: "",
    sfx: "soft_whoosh",
    pause_after_ms: 0,
  },
];

export default function ThreadsStudioPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const projectSlug = params.get("project") || "";
  const draftKey = `threads-draft:${projectSlug || "new"}`;
  const [loaded, setLoaded] = useState(false);
  const [draftStatus, setDraftStatus] = useState("");
  const [preview, setPreview] = useState<{ index: number; url: string } | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const uid = useId();
  const uploadInputRef = useRef<HTMLInputElement | null>(null);

  const [step, setStep] = useState<"inbox" | "editor">("inbox");
  const [topicFilter, setTopicFilter] = useState("");
  const [inboxItems, setInboxItems] = useState<ThreadsInboxItem[]>([]);
  const [selectedItemId, setSelectedItemId] = useState("");
  const [loadingInbox, setLoadingInbox] = useState(true);

  // Paste / keyword drawer
  const [showPasteBox, setShowPasteBox] = useState(false);
  const [rawPasteText, setRawPasteText] = useState("");
  const [pasteTopic, setPasteTopic] = useState("");
  const [keywordInput, setKeywordInput] = useState("");
  const [maxReplies, setMaxReplies] = useState(5);
  const [useAi, setUseAi] = useState(false);
  const [curating, setCurating] = useState(false);
  const [searchingKw, setSearchingKw] = useState(false);

  // Step 2 Editor state
  const [title, setTitle] = useState("Câu nói kinh điển của sếp chiều thứ Sáu");
  const [topicKey, setTopicKey] = useState("cong_so");
  const [topicLabel, setTopicLabel] = useState("Công sở / Đi làm");
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [layoutMode, setLayoutMode] = useState<"pinned_topic" | "single_card">("pinned_topic");
  const [gameplayClip, setGameplayClip] = useState("");
  const [clips, setClips] = useState<GameplayClip[]>([]);
  const [uploadingClip, setUploadingClip] = useState(false);
  const [cards, setCards] = useState<ThreadCard[]>(SAMPLE_CARDS);
  const [curateSummary, setCurateSummary] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const restore = (draft: CreateThreadsPayload) => {
      setTitle(draft.title);
      setCards(draft.cards);
      setTheme(draft.theme);
      setLayoutMode(draft.layout_mode || "pinned_topic");
      setTopicKey(draft.topic || "hai_huoc");
      setTopicLabel(draft.topic_label || "");
      setGameplayClip(draft.gameplay_clip || "");
      setStep("editor");
    };
    const load = async () => {
      let stored: string | null = null;
      try { stored = localStorage.getItem(draftKey); } catch { setDraftStatus("Trình duyệt đang chặn lưu nháp."); }
      if (stored) {
        restore(JSON.parse(stored));
        setDraftStatus("Đã khôi phục bản nháp trên máy");
      } else if (projectSlug) {
        const detail = await api.getProject(projectSlug);
        if (!active) return;
        const project = detail.project as typeof detail.project & CreateThreadsPayload;
        if (project.engine !== "threads_gameplay") throw new Error("Dự án này không thuộc Threads.");
        restore({ ...project, title: project.meta?.title || "" });
      }
      if (active) setLoaded(true);
    };
    load().catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [draftKey, projectSlug]);

  useEffect(() => {
    if (!loaded || step !== "editor" || submitting) return;
    try {
      localStorage.setItem(draftKey, JSON.stringify({
        title, theme, layout_mode: layoutMode, topic: topicKey, topic_label: topicLabel,
        gameplay_clip: gameplayClip, cards,
      }));
      setDraftStatus("Đã lưu nháp trên máy");
    } catch {
      setDraftStatus("Chưa lưu được bản nháp trên trình duyệt");
    }
  }, [loaded, step, submitting, draftKey, title, theme, layoutMode, topicKey, topicLabel, gameplayClip, cards]);

  useEffect(() => {
    if (!loaded || step !== "editor" || !params.get("card")) return;
    document.getElementById(params.get("card")!)?.scrollIntoView({ block: "center" });
  }, [loaded, step, params]);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview.url); }, [preview]);

  const listen = async (index: number) => {
    setPreviewing(true);
    setPreview(null);
    setError(null);
    try {
      const blob = await api.previewThreadsVoice(cards[index]);
      setPreview({ index, url: URL.createObjectURL(blob) });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPreviewing(false);
    }
  };

  const refreshInbox = async (topic = topicFilter) => {
    setLoadingInbox(true);
    try {
      const res = await api.getThreadsInbox(topic);
      const list = Array.isArray(res?.items) ? res.items : [];
      setInboxItems(list);
      if (list.length > 0 && (!selectedItemId || !list.some((x) => x.id === selectedItemId))) {
        setSelectedItemId(list[0].id);
      }
    } catch {
      setInboxItems([]);
    } finally {
      setLoadingInbox(false);
    }
  };

  useEffect(() => {
    refreshInbox(topicFilter);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [topicFilter]);

  useEffect(() => {
    api
      .getGameplayClips()
      .then((d) => setClips(Array.isArray(d?.clips) ? d.clips : []))
      .catch(() => setClips([]));
  }, []);

  const handleSeedSamples = async () => {
    setError(null);
    try {
      const res = await api.seedThreadsInbox();
      const list = res.items || [];
      setInboxItems(list);
      if (list.length > 0) setSelectedItemId(list[0].id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Chưa nạp được bộ chủ đề mẫu.");
    }
  };

  const handleSaveRawPaste = async () => {
    if (!rawPasteText.trim()) {
      setError("Hãy dán nội dung bài viết và các bình luận từ Threads vào ô nhập.");
      return;
    }
    setError(null);
    try {
      const res = await api.addThreadsInbox({ raw_text: rawPasteText, topic: pasteTopic });
      setRawPasteText("");
      setShowPasteBox(false);
      await refreshInbox(topicFilter);
      if (res.item?.id) setSelectedItemId(res.item.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không phân tích được văn bản đã dán.");
    }
  };

  const handleKeywordSearch = async () => {
    if (!keywordInput.trim()) return;
    setError(null);
    setSearchingKw(true);
    try {
      const res = await api.searchThreadsKeyword({
        keyword: keywordInput.trim(),
        topic: topicFilter,
        max_items: 5,
      });
      setKeywordInput("");
      setInboxItems(res.items || []);
      if (res.items?.[0]?.id) setSelectedItemId(res.items[0].id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Chưa tìm kiếm được theo từ khóa.");
    } finally {
      setSearchingKw(false);
    }
  };

  const handleDeleteInbox = async (id: string) => {
    try {
      await api.deleteThreadsInboxItem(id);
      await refreshInbox(topicFilter);
    } catch {
      // ignore
    }
  };

  const handleCurateSelected = async () => {
    setError(null);
    if (!selectedItemId && !rawPasteText.trim()) {
      setError("Hãy chọn một bài viết trong kho chủ đề (hoặc nạp chủ đề mẫu / dán văn bản) trước khi lọc.");
      return;
    }
    setCurating(true);
    try {
      const res = await api.curateThreads({
        item_id: rawPasteText.trim() ? "" : selectedItemId,
        raw_text: rawPasteText.trim(),
        topic_focus: topicFilter || pasteTopic,
        max_replies: maxReplies,
        include_cta: true,
        use_ai: useAi,
      });
      const mappedCards: ThreadCard[] = (res.cards || []).map((c, idx) => ({
        type: c.type,
        handle: c.handle,
        avatar_color: c.avatar_color || AVATAR_COLORS[idx % AVATAR_COLORS.length],
        text: c.text,
        narration: c.narration || "",
        voice: c.voice || VOICE_OPTIONS[idx % VOICE_OPTIONS.length].id,
        likes: c.likes || "",
        comments: c.comments || "",
        sfx: c.sfx || (idx === 0 ? "ui_click" : "soft_pop"),
        pause_after_ms: c.pause_after_ms ?? 190,
      }));
      setTitle(res.title || "Tổng hợp bình luận Threads cực mặn");
      setTopicKey(res.topic || "hai_huoc");
      setTopicLabel(res.topic_label || "Hài hước / Quê độ");
      setCards(mappedCards.length > 0 ? mappedCards : SAMPLE_CARDS);
      const replyCount = mappedCards.filter((card) => card.type === "reply").length;
      const method = res.ai_selected_count
        ? `Gemini chọn ${res.ai_selected_count}, máy chọn ${replyCount - res.ai_selected_count}.`
        : "Lọc trên máy.";
      setCurateSummary(`Đã chọn ${replyCount}/${res.total_candidates} bình luận. ${method}`);
      setRawPasteText("");
      setStep("editor");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Chưa lọc được bình luận.");
    } finally {
      setCurating(false);
    }
  };

  const handleUploadGameplay = async (file: File | undefined) => {
    if (!file) return;
    setError(null);
    setUploadingClip(true);
    try {
      const res = await api.uploadGameplayClip(file);
      setClips(res.clips || []);
      setGameplayClip(res.uploaded);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không tải lên được video nền trò chơi.");
    } finally {
      setUploadingClip(false);
      if (uploadInputRef.current) uploadInputRef.current.value = "";
    }
  };

  const updateCard = (idx: number, patch: Partial<ThreadCard>) => {
    setCards((prev) => prev.map((c, i) => (i === idx ? { ...c, ...patch } : c)));
  };

  const moveCard = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= cards.length) return;
    setCards((prev) => {
      const next = [...prev];
      const tmp = next[idx];
      next[idx] = next[target];
      next[target] = tmp;
      return next;
    });
  };

  const addReply = () => {
    setCards((prev) => [
      ...prev,
      {
        type: "reply",
        handle: `@binh_luan_${prev.length}`,
        avatar_color: AVATAR_COLORS[prev.length % AVATAR_COLORS.length],
        text: "",
        narration: "",
        voice: VOICE_OPTIONS[prev.length % VOICE_OPTIONS.length].id,
        likes: "640",
        comments: "",
        sfx: "soft_pop",
        pause_after_ms: 190,
      },
    ]);
  };

  const removeCard = (idx: number) => {
    if (cards.length <= 1) return;
    setCards((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSubmit = async () => {
    setError(null);
    const cleanCards = cards.filter((c) => c.text.trim().length > 0);
    if (!title.trim() || cleanCards.length === 0) {
      setError("Vui lòng nhập tiêu đề video và giữ lại ít nhất 1 thẻ nội dung.");
      return;
    }
    setSubmitting(true);
    try {
      const payload: CreateThreadsPayload = {
        title: title.trim(),
        theme,
        layout_mode: layoutMode,
        topic: topicKey,
        topic_label: topicLabel,
        dim_gameplay: true,
        gameplay_clip: gameplayClip,
        cards: cleanCards,
        render_now: true,
      };
      const data = projectSlug ? await api.updateThreadsProject(projectSlug, payload) : await api.createThreadsProject(payload);
      try { localStorage.removeItem(draftKey); } catch { setDraftStatus("Chưa xóa được bản nháp cũ."); }
      navigate(data?.slug ? `/projects/${data.slug}?step=render` : "/videos");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không tạo được video Threads.");
    } finally {
      setSubmitting(false);
    }
  };

  if (!loaded) return <p role="status">{error || "Đang mở Bàn dựng Threads…"}</p>;
  const previewDark = theme === "dark";
  const selectedInbox = inboxItems.find((x) => x.id === selectedItemId) || null;

  return (
    <div className="space-y-6">
      {/* Sticky Header + 2-Step Switcher */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <Link
            to="/new"
            className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[var(--studio-muted)] hover:text-[var(--studio-title)] mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Quay lại chọn mẫu video
          </Link>
          <h1 className="text-[24px] font-bold text-[var(--studio-title)] flex items-center gap-2.5">
            <MessageSquareText className="w-6 h-6 text-[var(--studio-accent)]" />
            Bàn dựng Threads
          </h1>
          <p className="text-[14px] text-[var(--studio-muted)] mt-1">
            Chọn bài, chỉnh thẻ và giọng đọc. Kiểm tra video trước khi phát hành.
          </p>
        </div>

        {/* Step Indicator Pills (Secondary navigation so only 1 Primary Orange CTA exists per step) */}
        <nav aria-label="Quy trình dựng video Threads" className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            aria-current={step === "inbox" ? "step" : undefined}
            onClick={() => setStep("inbox")}
            className={`px-3.5 py-2 rounded-xl text-[13px] font-semibold border transition-colors cursor-pointer inline-flex items-center gap-1.5 ${
              step === "inbox"
                ? "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)] text-[var(--studio-accent)]"
                : "bg-[var(--studio-surface)] border-[var(--studio-border)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
            }`}
          >
            <Inbox className="w-4 h-4" />
            1. Kho săn &amp; Chủ đề ({inboxItems.length})
          </button>
          <button
            type="button"
            aria-current={step === "editor" ? "step" : undefined}
            onClick={() => setStep("editor")}
            className={`px-3.5 py-2 rounded-xl text-[13px] font-semibold border transition-colors cursor-pointer inline-flex items-center gap-1.5 ${
              step === "editor"
                ? "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)] text-[var(--studio-accent)]"
                : "bg-[var(--studio-surface)] border-[var(--studio-border)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
            }`}
          >
            <Filter className="w-4 h-4" />
            2. Bàn dựng cắt ghép ({cards.length} thẻ)
          </button>
        </nav>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-[var(--studio-danger)]/35 bg-[var(--studio-danger-soft)] px-4 py-3 text-[13.5px] text-[var(--studio-danger)]"
        >
          {error}
        </div>
      )}

      {/* ──────────────── STEP 1: KHO SĂN THREADS & CHỌN CHỦ ĐỀ ──────────────── */}
      {step === "inbox" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-8 space-y-4">
            {/* Topic Filter Bar + Quick Capture Actions */}
            <div className="studio-card p-4 space-y-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-1.5">
                  {TOPIC_OPTIONS.map((tp) => (
                    <button
                      key={tp.id}
                      type="button"
                      onClick={() => setTopicFilter(tp.id)}
                      className={`px-3 py-1.5 rounded-xl text-[12.5px] font-semibold border transition-colors cursor-pointer ${
                        topicFilter === tp.id
                          ? "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)] text-[var(--studio-accent)]"
                          : "bg-[var(--studio-surface-2)] border-[var(--studio-border)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
                      }`}
                    >
                      {tp.label}
                    </button>
                  ))}
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setShowPasteBox((v) => !v)}
                    className="studio-btn-secondary px-3 py-1.5 rounded-xl text-[12.5px] font-semibold cursor-pointer inline-flex items-center gap-1.5"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Dán bài / Tìm từ khóa
                  </button>
                  <button
                    type="button"
                    onClick={handleSeedSamples}
                    className="studio-btn-secondary px-3 py-1.5 rounded-xl text-[12.5px] font-semibold cursor-pointer"
                  >
                    Nạp 3 chủ đề mẫu
                  </button>
                </div>
              </div>

              {/* Collapsible Paste & Keyword Search Drawer */}
              {showPasteBox && (
                <div className="rounded-xl bg-[var(--studio-surface-2)] border border-[var(--studio-border)] p-4 space-y-3">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div className="sm:col-span-2">
                      <label htmlFor={`${uid}-paste`} className="block text-[12px] font-semibold text-[var(--studio-text)] mb-1">
                        Dán nhanh bài viết &amp; chuỗi bình luận sao chép từ Threads
                      </label>
                      <textarea
                        id={`${uid}-paste`}
                        rows={4}
                        value={rawPasteText}
                        onChange={(e) => setRawPasteText(e.target.value)}
                        placeholder={`@chu_thot: Đi làm gặp pha nào quê nhất mọi người?\n@binh_luan_1: Nhắn xấu sếp lại gửi nhầm thẳng vào nhóm chung công ty...\n@binh_luan_2: Tưởng cửa kính mở sẵn bước thẳng vào cụng trán kêu cái cốp!`}
                        className="studio-input w-full px-3 py-2 text-[13px] leading-relaxed"
                      />
                    </div>
                    <div className="space-y-2.5">
                      <div>
                        <label htmlFor={`${uid}-ptopic`} className="block text-[12px] font-semibold text-[var(--studio-text)] mb-1">
                          Gắn nhãn chủ đề
                        </label>
                        <select
                          id={`${uid}-ptopic`}
                          value={pasteTopic}
                          onChange={(e) => setPasteTopic(e.target.value)}
                          className="studio-input w-full px-3 py-2 text-[12.5px]"
                        >
                          <option value="">Tự nhận diện thông minh</option>
                          {TOPIC_OPTIONS.filter((t) => t.id).map((t) => (
                            <option key={t.id} value={t.id}>
                              {t.label}
                            </option>
                          ))}
                        </select>
                      </div>
                      <button
                        type="button"
                        onClick={handleSaveRawPaste}
                        className="studio-btn-secondary w-full py-2 rounded-xl text-[12.5px] font-semibold cursor-pointer"
                      >
                        Lưu vào Kho chủ đề
                      </button>

                      <div className="pt-1 border-t border-[var(--studio-border)]">
                        <label htmlFor={`${uid}-kw`} className="block text-[11.5px] font-semibold text-[var(--studio-muted)] mb-1">
                          Hoặc tìm theo từ khóa (khi đã nối Apify)
                        </label>
                        <div className="flex gap-1.5">
                          <input
                            id={`${uid}-kw`}
                            value={keywordInput}
                            onChange={(e) => setKeywordInput(e.target.value)}
                            placeholder="VD: chuyện công sở"
                            className="studio-input flex-1 px-2.5 py-1.5 text-[12px]"
                          />
                          <button
                            type="button"
                            disabled={searchingKw}
                            onClick={handleKeywordSearch}
                            className="studio-btn-secondary px-2.5 py-1.5 rounded-lg text-[12px] font-semibold cursor-pointer"
                            title="Tìm bài Threads theo từ khóa"
                          >
                            <Search className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* 10-Second Chrome Extension Helper */}
              <details className="rounded-xl bg-[var(--studio-surface-2)] border border-[var(--studio-border)] px-3.5 py-2.5 text-[12.5px] text-[var(--studio-muted)]">
                <summary className="cursor-pointer font-semibold text-[var(--studio-text)] inline-flex items-center gap-2">
                  <Chrome className="w-4 h-4 text-[var(--studio-accent)]" />
                  Mẹo săn bài nhiều lượt xem: Gắn Tiện ích Chrome 1-Click có sẵn trong thư mục dự án
                </summary>
                <ol className="list-decimal pl-5 mt-2 space-y-1 leading-relaxed">
                  <li>Mở trình duyệt Chrome/Edge, truy cập địa chỉ <strong>chrome://extensions</strong> và bật <strong>Chế độ dành cho nhà phát triển</strong> góc phải.</li>
                  <li>Bấm <strong>Tải tiện ích đã giải nén</strong> rồi trỏ tới thư mục <strong>chrome-extension</strong> bên trong Tuấn Mèo Studio.</li>
                  <li>Khi lướt Threads gặp bài hay nhiều bình luận, bấm biểu tượng mèo cam trên trình duyệt để đẩy thẳng về kho dưới đây chỉ với 1 chạm!</li>
                </ol>
              </details>
            </div>

            {/* Collected Threads List */}
            {loadingInbox ? (
              <div className="studio-card p-8 text-center text-[13.5px] text-[var(--studio-muted)]">
                Đang tải kho chủ đề Threads...
              </div>
            ) : inboxItems.length === 0 ? (
              <div className="studio-card p-8 text-center space-y-3">
                <div className="text-[15px] font-semibold text-[var(--studio-title)]">
                  Kho chủ đề hiện chưa có bài Threads nào
                </div>
                <p className="text-[13.5px] text-[var(--studio-muted)] max-w-md mx-auto">
                  Bấm <strong>Nạp 3 chủ đề mẫu</strong> để trải nghiệm ngay quy trình lọc bình luận, hoặc dùng Tiện ích Chrome 1-Click khi lướt Threads.
                </p>
                <button
                  type="button"
                  onClick={handleSeedSamples}
                  className="studio-btn-secondary px-4 py-2 rounded-xl text-[13px] font-semibold cursor-pointer"
                >
                  ✨ Nạp 3 chủ đề mẫu nhiều tương tác
                </button>
              </div>
            ) : (
              <div className="space-y-3">
                {inboxItems.map((it) => {
                  const active = it.id === selectedItemId;
                  return (
                    <div
                      key={it.id}
                      onClick={() => setSelectedItemId(it.id)}
                      className={`studio-card p-4 transition-all cursor-pointer ${
                        active
                          ? "border-[var(--studio-accent)] ring-1 ring-[var(--studio-accent)]"
                          : "hover:border-[var(--studio-border-strong)]"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="space-y-1.5 min-w-0">
                          <div className="flex flex-wrap items-center gap-2 text-[12px]">
                            <span className="px-2.5 py-0.5 rounded-full bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] font-semibold">
                              {it.topic_label}
                            </span>
                            <span className="font-semibold text-[var(--studio-title)]">{it.root_post.handle}</span>
                            {it.root_post.likes && (
                              <span className="text-[var(--studio-muted)]">♥ {it.root_post.likes}</span>
                            )}
                            <span className="text-[var(--studio-muted)]">
                              💬 {it.replies_count} bình luận thu thập
                            </span>
                          </div>
                          <p className="text-[14.5px] font-semibold text-[var(--studio-title)] leading-snug">
                            {it.root_post.text}
                          </p>
                        </div>

                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDeleteInbox(it.id);
                          }}
                          className="p-1.5 rounded-lg text-[var(--studio-muted)] hover:text-[var(--studio-danger)] hover:bg-[var(--studio-danger-soft)] cursor-pointer shrink-0"
                          title="Xóa khỏi kho"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>

                      {it.replies.length > 0 && (
                        <div className="mt-3 pl-3 border-l-2 border-[var(--studio-border-strong)] space-y-1.5 text-[13px] text-[var(--studio-muted)]">
                          {it.replies.slice(0, 2).map((rep, rIdx) => (
                            <div key={rIdx} className="truncate">
                              <strong className="text-[var(--studio-text)]">{rep.handle}:</strong> {rep.text}
                            </div>
                          ))}
                          {it.replies.length > 2 && (
                            <div className="text-[12px] text-[var(--studio-accent)] font-medium">
                              + {it.replies.length - 2} bình luận khác đang chờ lọc...
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Right Sticky Curation Panel — ONE PRIMARY ORANGE CTA */}
          <div className="lg:col-span-4">
            <div className="sticky top-6 studio-card p-5 space-y-4">
              <div className="flex items-center gap-2 text-[15px] font-bold text-[var(--studio-title)]">
                <Sparkles className="w-4 h-4 text-[var(--studio-accent)]" />
                Chọn lọc bình luận thành kịch bản
              </div>

              {selectedInbox ? (
                <div className="rounded-xl bg-[var(--studio-surface-2)] border border-[var(--studio-border)] p-3.5 space-y-1.5 text-[13px]">
                  <div className="text-[11.5px] font-semibold text-[var(--studio-accent)]">
                    ĐANG CHỌN · {selectedInbox.topic_label.toUpperCase()}
                  </div>
                  <div className="font-semibold text-[var(--studio-title)] line-clamp-3">
                    {selectedInbox.root_post.text}
                  </div>
                  <div className="text-[12px] text-[var(--studio-muted)]">
                    Có sẵn {selectedInbox.replies_count} bình luận để sàng lọc câu đắt giá nhất.
                  </div>
                </div>
              ) : (
                <p className="text-[13px] text-[var(--studio-muted)] leading-relaxed">
                  Hãy bấm chọn một bài Threads bên trái hoặc dán văn bản để hệ thống tự loại bỏ bình luận rác ("hóng", "chấm") và chọn ra mạch đối đáp cuốn nhất.
                </p>
              )}

              <div>
                <label htmlFor={`${uid}-maxrep`} className="block text-[12.5px] font-semibold text-[var(--studio-text)] mb-1.5">
                  Số bình luận hay muốn lấy vào video
                </label>
                <select
                  id={`${uid}-maxrep`}
                  value={maxReplies}
                  onChange={(e) => setMaxReplies(Number(e.target.value))}
                  className="studio-input w-full px-3 py-2 text-[13.5px]"
                >
                  <option value={3}>3 bình luận (Video nhanh ~25 giây)</option>
                  <option value={5}>5 bình luận (Chuẩn giữ chân ~40 giây · Khuyên dùng)</option>
                  <option value={7}>7 bình luận (Kể sâu ~55 giây)</option>
                </select>
              </div>

              <label className="flex items-start gap-2 text-[12px] text-[var(--studio-text)]">
                <input
                  type="checkbox"
                  checked={useAi}
                  disabled={curating}
                  onChange={(e) => setUseAi(e.target.checked)}
                />
                Dùng Gemini để chọn bình luận (gửi nội dung lên API, có thể phát sinh phí)
              </label>
              <ul className="text-[12px] text-[var(--studio-muted)] space-y-1.5 leading-relaxed">
                <li>✓ Tự loại bỏ bình luận cụt, spam thẻ tên hoặc đường dẫn rác</li>
                <li>✓ Giữ nguyên chữ gốc trên thẻ nhưng tự dịch từ viết tắt để giọng đọc mượt tự nhiên</li>
                <li>✓ Tự động phân vai 4–5 giọng nam nữ đan xen như hội thoại thật</li>
              </ul>

              <button
                type="button"
                disabled={curating || (!selectedInbox && !rawPasteText.trim())}
                onClick={handleCurateSelected}
                className="studio-btn-primary w-full py-3 px-4 rounded-xl text-[14px] font-bold inline-flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer"
              >
                <Sparkles className="w-4 h-4" />
                {curating ? "Đang lọc bình luận hay..." : "Lọc bình luận hay sang Bàn dựng →"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ──────────────── STEP 2: BÀN DỰNG CẮT GHÉP & ĐA GIỌNG ──────────────── */}
      {step === "editor" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Editor Column */}
          <div className="lg:col-span-7 space-y-4">
            {curateSummary && (
              <div className="rounded-xl bg-[var(--studio-success-soft)] border border-[var(--studio-success)]/30 px-4 py-2.5 text-[13px] text-[var(--studio-success)] flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{curateSummary}</span>
              </div>
            )}

            <div className="studio-card p-5 space-y-4">
              <div>
                <label htmlFor={`${uid}-title`} className="block text-[13px] font-semibold text-[var(--studio-text)] mb-1.5">
                  Tiêu đề video (dùng chung cho YouTube, TikTok &amp; Reels)
                </label>
                <input
                  id={`${uid}-title`}
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  maxLength={100}
                  className="studio-input w-full px-3.5 py-2.5 text-[14px]"
                  placeholder="VD: Câu nói kinh điển của sếp chiều thứ Sáu..."
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <span className="block text-[13px] font-semibold text-[var(--studio-text)] mb-1.5">
                    Bố cục hiển thị thẻ bình luận
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => setLayoutMode("pinned_topic")}
                      className={`flex-1 py-2 px-2.5 rounded-xl border text-[12.5px] font-semibold transition-colors cursor-pointer ${
                        layoutMode === "pinned_topic"
                          ? "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)] text-[var(--studio-accent)]"
                          : "bg-[var(--studio-surface-2)] border-[var(--studio-border)] text-[var(--studio-muted)]"
                      }`}
                    >
                      Ghim chủ đề trên đỉnh
                    </button>
                    <button
                      type="button"
                      onClick={() => setLayoutMode("single_card")}
                      className={`flex-1 py-2 px-2.5 rounded-xl border text-[12.5px] font-semibold transition-colors cursor-pointer ${
                        layoutMode === "single_card"
                          ? "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)] text-[var(--studio-accent)]"
                          : "bg-[var(--studio-surface-2)] border-[var(--studio-border)] text-[var(--studio-muted)]"
                      }`}
                    >
                      Thẻ đơn giữa màn hình
                    </button>
                  </div>
                </div>

                <div>
                  <span className="block text-[13px] font-semibold text-[var(--studio-text)] mb-1.5">
                    Màu nền thẻ chữ
                  </span>
                  <div className="flex gap-2">
                    {(["dark", "light"] as const).map((t) => (
                      <button
                        key={t}
                        type="button"
                        onClick={() => setTheme(t)}
                        className={`flex-1 py-2 rounded-xl border text-[12.5px] font-semibold transition-colors cursor-pointer ${
                          theme === t
                            ? "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)] text-[var(--studio-accent)]"
                            : "bg-[var(--studio-surface-2)] border-[var(--studio-border)] text-[var(--studio-muted)]"
                        }`}
                      >
                        {t === "dark" ? "Thẻ tối (dịu mắt)" : "Thẻ sáng"}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Gameplay Video Picker + Upload Button */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label htmlFor={`${uid}-gp`} className="text-[13px] font-semibold text-[var(--studio-text)]">
                    Video nền trò chơi (Parkour / Chạy tàu / Cắt xà phòng 9:16)
                  </label>
                  <input
                    ref={uploadInputRef}
                    type="file"
                    accept="video/mp4,video/webm,video/quicktime"
                    className="hidden"
                    onChange={(e) => handleUploadGameplay(e.target.files?.[0])}
                  />
                  <button
                    type="button"
                    disabled={uploadingClip}
                    onClick={() => uploadInputRef.current?.click()}
                    className="inline-flex items-center gap-1 text-[12px] font-semibold text-[var(--studio-accent)] hover:underline cursor-pointer"
                  >
                    <Upload className="w-3.5 h-3.5" />
                    {uploadingClip ? "Đang tải lên..." : "+ Tải video game (.mp4)"}
                  </button>
                </div>
                <select
                  id={`${uid}-gp`}
                  value={gameplayClip}
                  onChange={(e) => setGameplayClip(e.target.value)}
                  className="studio-input w-full px-3 py-2 text-[13.5px]"
                >
                  <option value="">
                    {clips.length === 0
                      ? "Tự dùng nền chuyển màu động (hoặc tải video game lên)"
                      : `Chọn ngẫu nhiên từ kho (${clips.length} video game sẵn có)`}
                  </option>
                  {clips.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name} ({c.size_mb} MB)
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* Cards Cut/Reorder/Voice List */}
            <div className="space-y-3">
              {cards.map((card, idx) => (
                <div id={`card_${String(idx + 1).padStart(2, "0")}`} key={idx} className="studio-card p-4 space-y-3 scroll-mt-24">
                  <div className="flex flex-wrap items-center gap-2 justify-between">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className="w-6 h-6 rounded-full flex items-center justify-center text-white text-xs font-bold shrink-0"
                        style={{ backgroundColor: card.avatar_color }}
                      >
                        {card.handle.replace(/^@/, "").slice(0, 1).toUpperCase() || "A"}
                      </span>
                      <select
                        aria-label={`Loại thẻ ${idx + 1}`}
                        value={card.type}
                        onChange={(e) => updateCard(idx, { type: e.target.value as CardType })}
                        className="studio-input px-2.5 py-1 text-[12.5px] font-semibold"
                      >
                        <option value="post">Bài gốc</option>
                        <option value="reply">Bình luận</option>
                        <option value="cta">Câu chốt</option>
                      </select>
                      <input
                        aria-label={`Tên tài khoản thẻ ${idx + 1}`}
                        value={card.handle}
                        autoCorrect="off"
                        autoCapitalize="none"
                        spellCheck={false}
                        onChange={(e) => updateCard(idx, { handle: e.target.value })}
                        className="studio-input px-2.5 py-1 text-[12.5px] w-32"
                        placeholder="@an_danh"
                      />
                      <select
                        aria-label={`Giọng đọc thẻ ${idx + 1}`}
                        value={card.voice || VOICE_OPTIONS[idx % VOICE_OPTIONS.length].id}
                        onChange={(e) => updateCard(idx, { voice: e.target.value })}
                        className="studio-input px-2.5 py-1 text-[12.5px]"
                      >
                        {VOICE_OPTIONS.map((v) => (
                          <option key={v.id} value={v.id}>
                            🎙️ {v.label}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="flex items-center gap-1">
                      <input
                        aria-label={`Lượt thích thẻ ${idx + 1}`}
                        value={card.likes}
                        onChange={(e) => updateCard(idx, { likes: e.target.value })}
                        className="studio-input px-2 py-1 text-[12px] w-16"
                        placeholder="♥ 1.2K"
                      />
                      <button
                        type="button"
                        disabled={idx === 0}
                        onClick={() => moveCard(idx, -1)}
                        className="p-1.5 rounded-lg text-[var(--studio-muted)] hover:text-[var(--studio-title)] disabled:opacity-30 cursor-pointer"
                        title="Đẩy lên trên"
                      >
                        <ArrowUp className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        disabled={idx === cards.length - 1}
                        onClick={() => moveCard(idx, 1)}
                        className="p-1.5 rounded-lg text-[var(--studio-muted)] hover:text-[var(--studio-title)] disabled:opacity-30 cursor-pointer"
                        title="Đẩy xuống dưới"
                      >
                        <ArrowDown className="w-3.5 h-3.5" />
                      </button>
                      {cards.length > 1 && (
                        <button
                          type="button"
                          onClick={() => removeCard(idx)}
                          className="p-1.5 rounded-lg text-[var(--studio-muted)] hover:text-[var(--studio-danger)] hover:bg-[var(--studio-danger-soft)] cursor-pointer"
                          title="Bỏ bình luận này"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </div>
                  </div>

                  <textarea
                    aria-label={`Nội dung thẻ ${idx + 1}`}
                    value={card.text}
                    onChange={(e) => updateCard(idx, { text: e.target.value, narration: "" })}
                    rows={2}
                    maxLength={320}
                    className="studio-input w-full px-3 py-2 text-[14px] leading-relaxed"
                    placeholder="Nội dung hiển thị trên thẻ bình luận..."
                  />
                  <div className="flex flex-wrap items-center gap-2 text-[13px]">
                    <input className="studio-input min-w-0 flex-1 px-3 py-2" value={card.narration}
                      aria-label={`Lời đọc thẻ ${idx + 1}`} placeholder="Tự đọc theo nội dung thẻ"
                      maxLength={420} onChange={e => updateCard(idx, { narration: e.target.value })} />
                    <button type="button" className="studio-btn-secondary px-3 py-2 rounded-lg"
                      disabled={previewing || !card.text.trim() || !card.voice?.startsWith("vieneu:")}
                      onClick={() => listen(idx)}>
                      {previewing ? "Đang tạo…" : "Nghe thử VieNeu"}
                    </button>
                  </div>
                  {preview?.index === idx && <audio className="w-full" controls autoPlay src={preview.url} />}
                  {error && <p role="alert" className="text-[var(--studio-danger)] text-sm">{error}</p>}
                </div>
              ))}

              <button
                type="button"
                disabled={cards.length >= 14}
                onClick={addReply}
                className="w-full py-2.5 rounded-xl border-2 border-dashed border-[var(--studio-border-strong)] hover:border-[var(--studio-accent)] text-[13.5px] font-semibold text-[var(--studio-muted)] hover:text-[var(--studio-accent)] flex items-center justify-center gap-2 transition-colors cursor-pointer"
              >
                <Plus className="w-4 h-4" />
                Thêm thẻ bình luận mới
              </button>
            </div>
          </div>

          {/* Right Sticky Live 9:16 Safe-Zone Preview + ONE PRIMARY ORANGE CTA */}
          <div className="lg:col-span-5">
            <div className="sticky top-6 studio-card p-4 space-y-4">
              <div className="flex items-center justify-between text-[13px] text-[var(--studio-muted)]">
                <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--studio-title)]">
                  <Sparkles className="w-3.5 h-3.5 text-[var(--studio-accent)]" />
                  Khung an toàn Shorts · TikTok · Reels
                </span>
                <span>{cards.length} thẻ · Đa giọng</span>
              </div>

              <div className="rounded-2xl bg-gradient-to-b from-[#0F172A] via-[#1E1B4B] to-[#0C4A6E] p-4 space-y-2.5 min-h-[400px] max-h-[500px] overflow-y-auto flex flex-col justify-start">
                {layoutMode === "pinned_topic" && cards.length > 1 && (
                  <div
                    className={`rounded-xl px-3 py-2 border-2 border-[#FF6B35]/70 shadow-md text-[12px] ${
                      previewDark ? "bg-[#0F121A]/95 text-slate-100" : "bg-white/95 text-slate-900"
                    }`}
                  >
                    <div className="flex items-center gap-1.5 mb-0.5">
                      <span className="px-1.5 py-0.5 rounded bg-[#FF6B35] text-white text-[9.5px] font-bold">
                        {(topicLabel || "CHỦ ĐỀ").toUpperCase()}
                      </span>
                      <span className="text-[11px] opacity-70">{cards[0].handle} · Ghim trên đỉnh</span>
                    </div>
                    <div className="font-bold line-clamp-2">{cards[0].text}</div>
                  </div>
                )}

                {(layoutMode === "pinned_topic" && cards.length > 1 ? cards.slice(1) : cards).map((c, i) => (
                  <div
                    key={i}
                    className={`rounded-2xl p-3 shadow-lg border transition-colors ${
                      previewDark
                        ? "bg-[#10141C]/95 border-white/10 text-slate-50"
                        : "bg-white/95 border-slate-200 text-slate-900"
                    }`}
                  >
                    <div className="flex items-start gap-2.5">
                      <div
                        className="w-7 h-7 rounded-full shrink-0 flex items-center justify-center text-white text-xs font-bold mt-0.5"
                        style={{ backgroundColor: c.avatar_color }}
                      >
                        {c.handle.replace(/^@/, "").slice(0, 1).toUpperCase() || "A"}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span className="text-xs font-bold">{c.handle}</span>
                          {c.type === "post" && (
                            <span className="px-1.5 py-0.5 rounded bg-[#FF6B35] text-white text-[9px] font-bold">
                              THREADS
                            </span>
                          )}
                          {c.type === "cta" && (
                            <span className="px-1.5 py-0.5 rounded bg-amber-400 text-slate-900 text-[9px] font-bold">
                              CHỐT
                            </span>
                          )}
                        </div>
                        <p className="text-[12.5px] leading-snug mt-1 break-words">
                          {c.text || "(Chưa nhập nội dung)"}
                        </p>
                        {c.likes && (
                          <div className="text-[11px] opacity-65 mt-1.5 font-medium">♥ {c.likes}</div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex items-center justify-between gap-2 text-xs text-[var(--studio-muted)]">
                <span role="status">{draftStatus}</span>
                {projectSlug && <Link className="text-[var(--studio-accent)]" to={`/projects/${projectSlug}?step=review`}>Xem bản dựng</Link>}
              </div>
              <button
                type="button"
                onClick={handleSubmit}
                disabled={submitting || previewing || uploadingClip}
                className="studio-btn-primary w-full py-3 px-4 rounded-xl text-[14px] font-bold inline-flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer"
              >
                <Play className="w-4 h-4" />
                {submitting ? "Đang dựng video đa giọng..." : "Dựng video và kiểm tra QA →"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
