# Báo cáo Tổng thể Hệ thống, Chức năng & Đánh giá (Điểm cộng / Điểm chê) — Tuấn Mèo Studio

**Ngày cập nhật:** 26/12/2026  
**Phiên bản backend:** `6.0.0` ([api/version.py](file:///d:/TuanMeoStudio/api/version.py))  
**Phạm vi ngôn ngữ:** Thuần Việt (`vi`)  
**Địa chỉ vận hành cục bộ:** `http://127.0.0.1:8000` (FastAPI phục vụ trực tiếp `web/dist`; chế độ dev thêm Vite `:5173`)  
**Kiểm tra nhanh trong lượt viết báo cáo (26/12/2026):** `tests/test_api_youtube.py` **7/7 đạt** · Frontend `tsc --noEmit` **0 lỗi**

---

## 1. Tóm tắt điều hành

**Tuấn Mèo Studio** là xưởng sản xuất video dọc **9:16 YouTube Shorts (`1080×1920`, `30fps`, H.264/AAC)** chạy cục bộ trên máy cá nhân. Sản phẩm đi theo 4 nguyên tắc cốt lõi:
- **Chi phí mặc định `$0`:** khóa `max_project_cost = 0`, ưu tiên adapter ảnh miễn phí, `web_dropin` và `camera_fallback`.
- **Audio-First Timeline:** khóa thời lượng bằng giọng đọc trước khi ghép hình/chuyển động.
- **Kiểm soát chất lượng trước xuất bản:** Auto-QA gắn mã SHA-256 của file video và cổng duyệt thủ công.
- **Ủy thác hẹn giờ cho YouTube:** Studio đẩy video lên ở chế độ riêng tư kèm `publishAt`, sau đó chỉ theo dõi trạng thái xử lý, giờ công khai và bình luận đầu tiên.

### Mức trưởng thành theo phân hệ
| Phân hệ | Mức độ | Nhận xét ngắn |
|---|---|---|
| Kiến trúc & phân tầng | Tốt | FastAPI + React/Vite + SQLite WAL + Adapter/Driver ảnh & I2V tách bạch |
| Viết kịch bản & kiểm soát nội dung | Tốt | Có `director_skill_router`, `hook_linter`, `title_linter`, `content_dedup` |
| Tạo hình ảnh & nhân vật 2D | Tốt | 6 adapter (`auto`, `cloudflare`, `pollinations`, `aihorde`, `gemini`, `manual`), `vision_qa`, bộ `stickman_*` |
| Chuyển động (Google Flow / I2V) | Khá | Hỗ trợ xuất prompt/ZIP ảnh thiếu, khớp clip hàng loạt, fallback camera; Full Auto chưa gọi I2V độc lập |
| Âm thanh & dựng video | Rất tốt | Audio-first, FFmpeg + Remotion, cache/resume theo SHA-256, preview 1 cảnh, luồng `Threads + Game` riêng |
| Auto-QA kỹ thuật | Khá–Tốt | Bắt lỗi format, sync, khung đen, viền đen, khoảng lặng, clipping, thoại nhanh, tràn phụ đề; gắn `video_sha256` |
| YouTube Publisher & theo dõi | Tốt | Upload resumable, mã hóa token Fernet, khóa nguyên tử chống trùng, trang `/youtube` theo dõi sau upload đã hoàn thiện |
| Phân tích Retention | Khá | Đã nối lên Web UI ([RetentionPanel.tsx](file:///d:/TuanMeoStudio/web/src/components/RetentionPanel.tsx)) + bảng `retention_reports`; nhập thủ công từ CSV, chưa tự kéo Analytics API |

---

## 2. Kiến trúc hệ thống hiện tại

```mermaid
flowchart TB
    U[Người vận hành] --> WEB["React / Vite / Tailwind Web Studio (web/src)"]
    WEB --> API["FastAPI Backend (api/app.py)"]

    API --> DB[("SQLite WAL (studio.db — 15 bảng)")]
    API --> JM["Job Manager (render_concurrency=1)"]
    API --> SCH["PublishScheduler (60s — monitor trạng thái)"]

    JM --> CLI["Python CLI (main.py)"]
    SCH --> YT["youtube_publisher.py"]

    CLI --> SCRIPT["script_generator + director_skill_router"]
    CLI --> IMG["image_engine + image_adapters/"]
    CLI --> I2V["i2v_engine + i2v_drivers/"]
    CLI --> AUDIO["audio_pipeline + duration_matcher"]
    CLI --> RENDER["render_short / threads_renderer"]
    CLI --> SEO["seo_generator + title_linter"]
    CLI --> YT

    RENDER --> FF["FFmpeg / FFprobe"]
    RENDER --> RM["Remotion (tùy chọn)"]
    RENDER --> QA["quality_check.py (qa_report.json + SHA-256)"]
    QA --> YT
    SEO --> YT
    YT --> YAPI["YouTube Data API v3"]
```

- **An toàn tài nguyên:** `JobManager` khóa `render_concurrency = 1` để phù hợp máy 16GB RAM, phát tiến độ trực tiếp qua SSE (`/api/events/stream`).
- **Cache & phục hồi:** `.build_tmp/` giữ audio, clip và manifest SHA-256 để resume khi lỗi giữa chừng; không mất dữ liệu cũ nếu render/QA thất bại.
- **Tương thích ngược:** Bảo toàn schema `project.json` và `.build_tmp/` cho cả media và Remotion 3D.

---

## 3. Chức năng hiện tại của sản phẩm

### 3.1. Lớp Engine (`engine/`)
- **Kịch bản & định hướng:** `script_generator.py`, `director_skill_router.py`, `hook_linter.py`, `title_linter.py`, `content_dedup.py`, `style_presets.py`, `edit_styles.py`.
- **Hình ảnh & nhân vật 2D:** `image_engine.py`, `vision_qa.py`, `stickman_animator.py`, `stickman_archetypes.py`, `stickman_compositor.py`, `stickman_layout.py`, `stickman_lighting.py`, `stickman_preview.py`, `infographic_animator.py`, `whiteboard_renderer.py`, thư mục `image_adapters/` (`auto`, `cloudflare`, `pollinations`, `aihorde`, `gemini`, `manual`, `base`).
- **Chuyển động & I2V:** `i2v_engine.py`, `camera_motion.py`, thư mục `i2v_drivers/` (`web_dropin`, `comfyui`, `fal`, `base`).
- **Âm thanh, phụ đề & dựng:** `audio_pipeline.py`, `sfx_catalog.py`, `duration_matcher.py`, `subtitle_renderer.py`, `render_short.py`, `threads_renderer.py`.
- **Điều phối & kiểm định:** `full_pipeline.py`, `preflight.py`, `budget_guard.py`, `quality_check.py`, `localization.py`, `error_translator.py`, `phase2_common.py`.
- **Phát hành & phân tích:** `seo_generator.py`, `schedule_presets.py`, `youtube_publisher.py`, `retention_analyzer.py`.
- **Module cũ ít dùng / tắt khỏi luồng chính:** `style_analyzer.py` (cờ `--analyze-style` đã ngừng trong `main.py`).

### 3.2. Lớp Backend (`api/`)
- **7 router API (`api/routes/`):**
  - `dashboard.py`: `/overview`, `/goals/{channel_id}`, `/check-duplicate`, `/sequel-seed/{slug}`, và 3 endpoint mới cho retention (`/retention`, `/retention/{schedule_id}` GET/POST).
  - `projects.py`: CRUD dự án, thao tác hàng loạt, lint preview, review gate, Google Flow (`flow-images-zip`, `flow-export`, `match-clips-preview`, `upload-clips-batch`, `upload-images-batch`), preview/recomposite từng cảnh, `actions/full-auto`, `actions/{stage}`, media serving.
  - `threads.py`: danh sách gameplay clip và tạo dự án `threads_gameplay`.
  - `youtube.py`: OAuth (`auth-url`, `callback`), quản lý kênh (`channels`, `PATCH/DELETE`, `sync-profile`, `sync-videos`, `schedule-presets`), SEO (`seo`, `seo-generate`), đẩy video trực tiếp (`/api/youtube/uploads`), và các route lịch đăng cũ để tương thích (`/api/publish-schedules*`).
  - `jobs.py`: quản lý hàng đợi, hủy/resume, dọn job đã xong, SSE `/api/events/stream`.
  - `settings.py`: đọc/ghi `.env` (ẩn secret), kiểm tra `image-auto-status`, `test-ai`, `test-cloudflare`.
  - `styles.py`: quản lý style preset.
- **Theo dõi nền (`api/publish_scheduler.py`):** chạy chu kỳ `60s`, **chỉ truy vấn YouTube cho các video đã tải lên** (`db.videos_to_refresh(...)`), không còn tự đẩy upload từ lịch cục bộ.

### 3.3. Giao diện Web Studio (`web/src/`)
Các trang chính trong [web/src/App.tsx](file:///d:/TuanMeoStudio/web/src/App.tsx):
- `/` — `AnalyticsDashboardPage`: tổng quan xưởng, KPI, việc cần làm hôm nay, và mở [RetentionPanel.tsx](file:///d:/TuanMeoStudio/web/src/components/RetentionPanel.tsx) khi có `?retention=<id>`.
- `/videos` — `DashboardPage`: kho video, bộ lọc, thao tác hàng loạt.
- `/new` — `ContentStudioPage`: tạo video mới (từng bước hoặc Full Auto).
- `/threads` — `ThreadsStudioPage`: tạo video bình luận Threads nền gameplay offline `$0`.
- `/projects/:slug` — `StoryboardPage`: luồng sản xuất 6 bước (`WorkflowStepper`, `ContentAnalysisPanel`, `StickmanEditor`, `GoogleFlowPanel`, `RenderReviewPanel`, panel đăng YouTube).
- `/youtube` — `YouTubePage` (đã thay thế `CalendarPage`, route `/calendar` redirect về `/youtube`): theo dõi video đã tải lên theo kênh, lọc theo nhóm trạng thái (`Đang xử lý`, `Đã hẹn giờ`, `Công khai`, `Riêng tư / Ẩn`, `Cần kiểm tra`, `Chưa tải / Trùng`), kiểm tra kết nối preflight, đồng bộ kênh, mở thẳng YouTube Studio / Analytics / báo cáo Giữ chân.
- `/styles`, `/queue`, `/settings`: quản lý style, hàng đợi render/upload, cấu hình khóa và provider.

### 3.4. Quy trình sản xuất & xuất bản
1. **Luồng bán tự động 6 bước (khuyến nghị):** `Kịch bản → Hình ảnh → Chuyển động → Âm thanh & dựng → Duyệt video → YouTube`. Có khóa cổng theo bước, preview nhanh 1 cảnh, và khóa duyệt bản dựng bằng `approved_video_sha256`.
2. **Luồng Full Auto 4 bước:** `Kịch bản (preflight) → Hình ảnh (auto + vision_qa, có thể dừng chờ duyệt) → Dựng & Auto-QA → SEO (soft-fail)`.
3. **Luồng Threads + Game:** tối đa 12 thẻ (`post`/`reply`/`cta`), theme `dark`/`light`, nền gameplay offline `$0`, giọng mặc định `vieneu:Thiện Minh`.
4. **Auto-QA ([engine/quality_check.py](file:///d:/TuanMeoStudio/engine/quality_check.py)):**
   - Lỗi chặn (`failed`): sai format `1080×1920/30fps/h264/aac`, lệch `av_sync`, sai `timeline_frame_count`, lỗi decode, khung đen, viền đen (`pillarbox/letterbox`), khoảng lặng `>= 0.5s` trong cảnh có thoại.
   - Cảnh báo (`warning`): `peak_clipping`, `quiet_audio`, `fast_narration`, `extended_last_frame`, `subtitle_overflow`.
5. **YouTube Publisher:** OAuth 2.0 + token mã hóa Fernet, hạn mức PT `10,000` units/ngày, đặt chỗ `idempotency_key = sha256(output.mp4):channel_id` trước lần gửi mạng đầu tiên, lưu `youtube_video_id` ngay trước khi upload thumbnail, bảo toàn media sau upload, và xử lý bình luận đầu tiên có khóa nguyên tử (`claim_comment()`).

### 3.5. Dữ liệu vận hành thực tế (`studio.db`)
- **Tổng số bảng:** `15` bảng (đã có thêm `retention_reports` — hiện `0` dòng).
- **Bảng đang dùng chính:**
  - `jobs`: `116` dòng (`COMPLETED`: 62, `FAILED`: 50, `CANCELLED`: 3, `SUCCEEDED`: 1).
  - `youtube_channels`: `1` kênh (`Người Que Giải Mã`, `UC0msScRaM_dmIa3Fp8CqSqg`, `ACTIVE`, `is_verified_audit = 1`, `vi`, category `#28`, `16` subscribers, `5,068` views, `7` video, quota ghi nhận ngày `2026-12-25` PT: `4,801 / 10,000` units, `3` uploads).
  - `publish_schedules`: `11` dòng (`UPLOADED/private`: 6, `UPLOADED/public`: 5).
- **Bảng cũ còn lưu lại (dữ liệu lịch sử / tính năng cũ):** `channel_autopilot_configs` (1), `channel_daily_metrics` (90), `channel_goals` (0), `content_plans` (1), `content_plan_items` (7), `trend_sources` (32), `trend_items` (62), `trend_briefs` (19), `trend_quota_daily` (2), `video_metrics` (12), `video_metric_snapshots` (28).

---

## 4. Điểm cộng (Thế mạnh)

1. **Tư duy chi phí `$0` rất thực dụng và kỷ luật:** Mặc định chạy được end-to-end mà không tốn tiền API video/ảnh nhờ `budget_guard`, `web_dropin`, `camera_fallback`, adapter ảnh miễn phí và luồng `Threads + Game` offline.
2. **Kiến trúc mở rộng tốt, không khóa cứng nhà cung cấp:** Tách sạch `image_adapters/` (6 adapter) và `i2v_drivers/` (3 driver + base), dùng chung một `project.json` và `JobManager` cho cả Web Studio lẫn CLI.
3. **Độ an toàn khi render và đăng YouTube cao:**
   - Render giới hạn `concurrency = 1`, cache/resume theo SHA-256 trong `.build_tmp/`, lỗi bản mới không ghi đè bản cũ.
   - Gắn `video_sha256` vào báo cáo QA và `approved_video_sha256` vào bản duyệt để chặn đăng nhầm file cũ/đã bị sửa.
   - Đặt chỗ `idempotency_key` trước khi gọi mạng, chặn retry tự động khi job upload bị đứt giữa chừng (`recoverable = 0`), và mã hóa OAuth token bằng Fernet.
4. **Quy trình sản xuất sát nhu cầu vận hành thật:** Luồng 6 bước rõ ràng, có preview 1 cảnh, chỉnh sửa nhân vật `StickmanEditor`, xuất ZIP + khớp clip hàng loạt cho Google Flow, và giao diện `/youtube` mới gọn nhẹ hơn hẳn so với lịch đăng cục bộ trước đây.
5. **Đã có vòng lặp Retention trên Web UI:** Cho phép upload file CSV giữ chân (`<= 1 MB`) từ YouTube Studio, ánh xạ trực tiếp theo từng cảnh (có cảnh báo nếu dùng mốc ước tính), chỉ ra `hook_leak` 3 giây đầu và cảnh `Ưu tiên sửa`.
6. **Chú trọng kiểm thử tự động:** Hiện có `43` file test trong `tests/`; luồng YouTube API (`test_api_youtube.py`) và kiểm tra kiểu TypeScript (`tsc --noEmit`) đều sạch lỗi.

---

## 5. Điểm chê (Hạn chế, điểm yếu & rủi ro)

1. **Một số file quá lớn, khó bảo trì và dễ phát sinh lỗi dây chuyền:**
   - `engine/render_short.py` (`1,994` dòng)
   - `api/routes/projects.py` (`1,856` dòng)
   - `web/src/pages/StoryboardPage.tsx` (`1,851` dòng)
   - `api/db.py` (`1,704` dòng)
   - `engine/youtube_publisher.py` (`956` dòng)
   - `web/src/pages/DashboardPage.tsx` (`921` dòng)
2. **Tỷ lệ job `FAILED` trong lịch sử còn cao (`50 / 116` job trong `studio.db`):** Dù phản ánh quá trình thử nghiệm/sửa lỗi tích lũy, con số này cho thấy người dùng vẫn dễ gặp lỗi môi trường/provider/mạng khi chạy chuỗi dài. Cần thống kê nguyên nhân lỗi phổ biến và cải thiện gợi ý xử lý nhanh trên `/queue`.
3. **Full Auto chưa gọi bước I2V độc lập:** Khi chạy `run_full_auto`, hệ thống chưa tự điều phối bước I2V trong chuỗi 4 bước nên cảnh thiếu clip sẽ rơi về camera fallback.
4. **Quy tắc kênh chưa xác minh OAuth chưa gom về một nguồn:** `resolve_privacy_payload()` trong `engine/youtube_publisher.py` mặc định phụ thuộc cờ `FORCE_PRIVATE_UNVERIFIED`, trong khi tầng API/CLI ép `private_draft` khi `is_verified_audit = False`. Dễ lệch hành vi nếu thêm luồng publish mới.
5. **Còn code cũ và bảng DB cũ chưa dọn:**
   - `cleanup_uploaded_project_media()` và `sweep_old_public_media()` vẫn nằm trong `engine/youtube_publisher.py` dù luồng upload đã ngừng gọi tự động.
   - `engine/style_analyzer.py` không còn bật trong `main.py`.
   - `PublishScheduler.process_pending_comments()` còn trong `api/publish_scheduler.py` nhưng `tick()` không gọi trực tiếp (bình luận được xử lý qua `sync_channel_video_statuses()`).
   - 11 bảng cũ (`trend_*`, `content_plan*`, `autopilot`, `video_metric*`, `channel_*`) vẫn tồn tại trong `studio.db`, làm nặng schema và gây nhầm lẫn khi đọc code mới.
6. **Chưa tự động hóa hoàn toàn dữ liệu Retention & đối soát upload đứt giữa chừng:**
   - Retention hiện vẫn cần người vận hành xuất CSV thủ công từ YouTube Studio rồi tải lên (bảng `retention_reports` hiện mới có `0` dòng thực tế).
   - Khi mất kết nối sau khi ghi `idempotency_key` nhưng chưa nhận `youtube_video_id`, người dùng vẫn phải vào YouTube Studio kiểm tra thủ công trước khi thử lại.
7. **Chỉ chạy đơn máy (single-machine local):** Giới hạn `render_concurrency = 1`, phụ thuộc cấu hình FFmpeg/Edge TTS/mạng tại máy cá nhân; không phù hợp nếu cần chạy nhiều kênh/nhiều người cộng tác song song.
8. **Chưa có Git ngay tại thư mục gốc (`d:\TuanMeoStudio` báo `not a git repository`):** Gây rủi ro lớn khi refactor các file 1,700–2,000 dòng, khó xem diff, khó rollback nhanh khi hỏng.

---

## 6. Đề xuất ưu tiên tiếp theo

1. **Khởi tạo Git (hoặc backup có version rõ ràng) trước khi tái cấu trúc tiếp.**
2. **Gom logic kiểm tra kênh chưa xác minh OAuth** về một hàm dùng chung cho mọi endpoint upload, batch và CLI.
3. **Dọn code/bảng cũ có kiểm soát:** Xác nhận không còn caller rồi mới gỡ hàm cleanup chết, `process_pending_comments()` thừa (nếu không dùng test riêng) và lập kế hoạch archive/xóa 11 bảng cũ trong `studio.db`.
4. **Cải thiện độ tin cậy thực chiến & trải nghiệm sửa lỗi:** Nhóm/phân loại 50 job `FAILED` trong `studio.db` để ưu tiên vá đúng nguyên nhân lặp lại nhiều nhất; thêm tùy chọn I2V ưu tiên cho Full Auto nếu cần.
5. **Tách dần các file lớn (>1,500 dòng) khi có tác vụ chạm tới**, thay vì viết lại đồng loạt.
6. **Đưa dữ liệu thật vào `retention_reports`:** Nhập CSV từ 3–5 video đã công khai trên kênh `Người Que Giải Mã` để kiểm chứng thực tế gợi ý `hook_leak` / `Ưu tiên sửa`.

---

## 7. Phạm vi kiểm tra & giới hạn của báo cáo

- **Đã kiểm tra trực tiếp:** cấu trúc thư mục nguồn (tránh các đường dẫn nặng theo Token Guard), đếm dòng các file chính, nội dung `web/src/App.tsx`, `web/src/pages/YouTubePage.tsx`, `web/src/components/RetentionPanel.tsx`, `api/publish_scheduler.py`, danh sách route trong `api/routes/youtube.py` & `api/routes/dashboard.py`, thống kê read-only từ `studio.db`, chạy `tests/test_api_youtube.py` (`7/7 OK`), chạy `npm --prefix web exec -- tsc --noEmit -p web/tsconfig.json` (exit code `0`).
- **Chưa kiểm tra trong lượt này:** chưa chạy lại toàn bộ `43` file Python test, chưa chạy `npm --prefix web run build`, chưa bật `RUN_REMOTION_TEST=1`, chưa upload thật lên YouTube, và không đọc thư mục `projects/`.
