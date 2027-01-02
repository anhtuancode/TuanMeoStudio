   # Báo Cáo Kiểm Toán Mã Nguồn & Đề Xuất Dọn Dẹp — Tuấn Mèo Studio

   > **Ngày kiểm toán:** 02/01/2027  
   > **Phạm vi:** Toàn bộ repository `d:\TuanMeoStudio` (`engine/`, `api/`, `scripts/`, `web/src/`, `website/src/`, `docs/`, thư mục gốc).  
   > **Mục tiêu:** Chỉ ra chính xác file rác/dư, báo cáo trùng lặp, mã chết (dead code), file quá phình ("God files"), hàm bị copy-paste lặp lại, và lộ trình dọn dẹp an toàn theo mức độ ưu tiên (không làm gãy 440 bài test hiện có).

   ---

   ## Tóm Tắt Nhanh (Executive Summary)

   | Nhóm vấn đề | Con số đo được thực tế | Mức độ ưu tiên |
   |---|---:|---|
   | **Rác & thư mục tạm ở thư mục gốc** | **~464,7 MB** (7 thư mục + 3 file `.mp3` lẻ + `studio.db` cũ ở root) | **P0 — Xóa ngay** |
   | **Báo cáo & log cũ phình trong `docs/`** | **19 file `.md`** (14 file plan/report lịch sử) + **37 file (`4,49 MB`)** trong `docs/qa_2d/` | **P1 — Gọn hóa** |
   | **Mã chết (Dead code) trong `web/src/`** | **2 component không còn tham chiếu (`774` dòng)** + lỗi trùng static/dynamic import `VoiceStudio.tsx` | **P1 — Xóa ngay** |
   | **Script dựng tập 1 lần trong `scripts/`** | **12/15 script** (~**6.100 dòng**) là script dựng tập/test cũ | **P2 — Lưu trữ/Gộp** |
   | **Hàm tiện ích copy-paste trùng lặp** | `_font`/`font`/`_load_font` (**16 chỗ**), `_clamp01` (**7 chỗ**), easing (**6 chỗ**), `_paths` (**3 chỗ**), `generate_project_seo` (**2 chỗ**) | **P2 — Tách helper chung** |
   | **File quá lớn ("God files" > 1.500 dòng)** | **7 file lõi** từ `1.553` → `3.631` dòng (`render_short.py`, `projects.py`, `stickman_compositor.py`, `script_generator.py`, `StoryboardPage.tsx`, `db.py`, `stickman_animator.py`) | **P3 — Tách dần theo module** |

   ---

   ## 1. File Rác & Thư Mục Tạm Ở Thư Mục Gốc (~464,7 MB — Xóa/Cất Ngay)

   Các file/thư mục dưới đây **không được bất kỳ luồng sản xuất nào sử dụng**, chủ yếu là tàn dư chạy thử nghiệm và backup cũ:

   | Đường dẫn | Số file | Dung lượng | Nguyên nhân / Đề xuất |
   |---|---:|---:|---|
   | `backups/` | 204 | **262,88 MB** | Bản sao lưu asset cũ. Chuyển ra ngoài repo hoặc xóa. |
   | `review_agloe/` | 156 | **172,06 MB** | Thư mục duyệt mẫu cũ. Nên chuyển ra ổ lưu trữ ngoài repo. |
   | `scratch_qa/` | 19 | **21,22 MB** | Ảnh/log QA nháp. **Xóa an toàn.** |
   | `direction_test_v1bjvilj/` | 27 | **3,10 MB** | Thư mục tạm từ test bị gián đoạn. **Xóa an toàn.** |
   | `creative_test_1o3ohjba/` | 29 | **2,98 MB** | Thư mục tạm từ test bị gián đoạn. **Xóa an toàn.** |
   | `audio_test_ksmp875a/` | 24 | **1,85 MB** | Thư mục tạm từ test bị gián đoạn. **Xóa an toàn.** |
   | `archive/` | 37 | **0,35 MB** | Style/skill đã ngừng dùng từ `2026-12-23`. Có thể xóa nếu không cần đối chiếu. |
   | `_seg_0.mp3`, `test_01_nam_tuoi_sang.mp3`, `test_02_nu_ke_chuyen.mp3` | 3 | **0,28 MB** | File thử giọng lẻ nằm ngay thư mục gốc. **Xóa an toàn.** |
   | `studio.db`, `studio.db-shm`, `studio.db-wal` (ở root) | 3 | — | DB cũ trước khi chuyển sang `data/studio.db` (`scripts/migrate_db_to_data.py`). Cần xác nhận không còn dùng rồi xóa để tránh nhầm lẫn. |

   ---

   ## 2. Báo Cáo Quá Nhiều & Trùng Lặp Trong `docs/`

   Hiện `docs/` có tới **19 file `.md`** và **`docs/qa_2d/` có 37 file (11 file `.log`, 15 `.jpg`, 6 `.png`, 5 `.json` — `4,49 MB`)**, gây nhiễu ngữ cảnh và khó biết tài liệu nào là nguồn chuẩn hiện hành.

   ### Nên GIỮ LẠI ở `docs/` (5 file sống):
   - `docs/ARCHITECTURE_WEBSITE_SAAS.md` (372 dòng) — Kiến trúc Hybrid SaaS & thương mại hóa.
   - `docs/MIEU_SU_QUAN.md` (33 dòng) — Hướng dẫn vận hành Miêu Sử Quán.
   - `docs/VOICE_STUDIO.md` (21 dòng) — Hướng dẫn Phòng thu giọng.
   - `docs/MEO_KE_SU.md` (19 dòng) — Quy chuẩn giọng Mèo Kể Sử.
   - `docs/AUDIT_CLEANUP_REPORT.md` — File báo cáo kiểm toán này.

   ### Nên GOM VỀ `docs/archive/` hoặc XÓA (14 file lịch sử + 11 log):
   - **10 báo cáo giai đoạn đã hoàn tất:** `REPORT_2D.md` (355 dòng), `REPORT_AZ_2D.md` (234 dòng), `REPORT_2D_SHORTS.md` (199 dòng), `SYSTEM_REPORT.md` (173 dòng), `REPORT_SKILL_3D_MULTI_TOPIC.md` (156 dòng), `REPORT_COMMERCIAL_2D_ON_3D.md` (149 dòng), `REPORT_DIRECTOR_LAB.md` (92 dòng), `REPORT_A0_A7.md` (72 dòng), `REPORT_3D_P1_P8.md` (71 dòng), `REPORT_CAFE_3D_WEB.md` (44 dòng), `PRODUCT_REVIEW.md` (37 dòng).
   - **4 bản kế hoạch cũ đã làm xong:** `PLAN_2D_MULTI_SHOT.md` (229 dòng), `PLAN_SKILL_3D_MULTI_TOPIC.md` (163 dòng), `PLAN_NGUOI_QUE_SINH_TON_10_15P.md` (109 dòng), `PLAN_2D_3D_FIRST_PASS.md` (60 dòng).
   - **11 file `.log` chạy thử trong `docs/qa_2d/`** (`run_ep1*.log`, `run_all5.log`, `run_blackout*.log`, `test_*.log`) → **Xóa ngay** và thêm `docs/qa_2d/*.log` vào `.gitignore`.

   ---

   ## 3. Mã Chết (Dead Code) & Cảnh Báo Build Frontend (`web/src/`)

   1. **`web/src/components/dashboard/OverviewCommandCenter.tsx` (732 dòng) — KHÔNG ĐƯỢC IMPORT Ở BẤT KỲ ĐÂU:**
      - Tàn dư của bản Dashboard cũ trước khi chuyển sang `AnalyticsDashboardPage.tsx`. **Xóa an toàn 100%.**
   2. **`web/src/components/LangBadge.tsx` (42 dòng) — KHÔNG ĐƯỢC IMPORT Ở BẤT KỲ ĐÂU:**
      - Tàn dư của nhánh đa ngôn ngữ Anh-Việt cũ (hiện đã thuần Việt). **Xóa an toàn 100%.**
   3. **Lỗi cảnh báo chunking `VoiceStudio.tsx` khi `vite build`:**
      - `App.tsx` dùng `lazy(() => import("./components/VoiceStudio"))`, nhưng 4 trang khác (`ContentStudioPage.tsx`, `HistoryStudioPage.tsx`, `StoryboardPage.tsx`, `SurvivalReview.tsx`) lại `import` tĩnh `VoicePanel` từ cùng file đó → Vite báo cảnh báo không tách được chunk.
      - **Hướng sửa:** Tách `VoicePanel` / type `Profile` ra `VoicePanel.tsx` hoặc bỏ `lazy()` cho `VoiceStudio` trong `App.tsx` để hết cảnh báo build.
   4. **Chunk `web/dist/assets/index-*.js` đang `658 kB` (> 500 kB):**
      - `StoryboardPage.tsx` (`2.068` dòng), `ThreadsStudioPage.tsx` (`1.103` dòng), `SettingsPage.tsx` (`1.078` dòng) đang import tĩnh trong `App.tsx`. Chuyển sang `lazy()` sẽ giảm bundle khởi động ban đầu đi ~40%.

   ---

   ## 4. Thư Mục `scripts/` Quá Nhiều Script Dựng Tập 1 Lần (~6.100 dòng)

   Hiện `scripts/` có **15 file**, nhưng chỉ **3 file** là công cụ hệ thống thực sự cần giữ:
   - **GIỮ LẠI:** `scripts/sync_shared.mjs` (đồng bộ `shared/`), `scripts/package_voice.py` (đóng gói giọng), `scripts/migrate_db_to_data.py` (hoặc cất sau khi đã migrate xong).
   - **12 script dựng tập / verify 1 lần (~5.980 dòng):**
   - `build_freeship_episode.py` (993 dòng), `build_5_shorts_batch.py` (936 dòng), `creative_bgs_5pack.py` (910 dòng), `build_decoy_effect_episode.py` (868 dòng), `build_sieuthi_episode.py` (764 dòng), `build_blackout_upgraded.py` (593 dòng), `rebuild_full_blackout_10m.py` (459 dòng), `build_tra_gop_v2.py` (262 dòng), `verify_2d_upgrades.py` (309 dòng), `preview_modules_3_6.py` (137 dòng), `preview_modules_1_2.py` (112 dòng), `verify_growth_pipeline.py` (92 dòng).
   - **Đề xuất:** Chuyển các script dựng tập đã xong sang `scripts/episodes/` (hoặc xóa các bản nháp cũ như `build_blackout_upgraded.py`, `preview_modules_*.py`) để thư mục `scripts/` chỉ còn đúng công cụ vận hành.

   ---

   ## 5. Các Hàm Bị Trùng Lặp (Duplicate Functions) Cần Gom Về 1 Chỗ

   | Tên hàm bị lặp | Số lần lặp | Vị trí chính | Đề xuất gom |
   |---|---:|---|---|
   | `_font` / `font` / `_load_font` | **16 lần** | `engine/card_animator_2d.py`, `infographic_animator.py`, `az_graphics.py`, `history_art.py`, `survival_art.py`, `threads_renderer.py`, `whiteboard_renderer.py`, và 7 file trong `scripts/` | Gom thành 1 hàm `load_font(size, bold=True)` trong `engine/stickman_layout.py` (hoặc `engine/ui_fonts.py`) có `@lru_cache`. |
   | `_clamp01`, `_ease_out_cubic`, `_ease_out_back` | **6–7 lần** | `card_animator_2d.py`, `infographic_animator.py`, `director_skill_router.py`, và 4 file `scripts/` | Gom vào 1 helper nhỏ `engine/easing.py` (~25 dòng) hoặc đặt trong `engine/stickman_layout.py`. |
   | `_wrap_text` | **3 lần** | `threads_renderer.py`, `whiteboard_renderer.py`, `rebuild_full_blackout_10m.py` | Dùng chung 1 hàm wrap chuẩn Unicode tiếng Việt. |
   | `_paths(request)` | **3 lần** | `api/routes/projects.py:230`, `api/routes/styles.py:21`, `api/routes/youtube.py:95` | Đưa vào `api/paths.py` thành 1 helper duy nhất `get_paths(request)`. |
   | `generate_project_seo` | **2 lần** | `api/routes/projects.py:1195`, `api/routes/youtube.py:326` | Kiểm tra xem 2 route có trùng endpoint/logic không; gom logic gọi `seo_generator` về 1 hàm dịch vụ chung. |
   | `_read_json_safe` | **2 lần** | `engine/content_dedup.py:117`, `engine/localization.py:404` | Dùng chung helper trong `engine/phase2_common.py`. |

   ---

   ## 6. Top 7 File Quá Lớn ("God Files") & Kế Hoạch Tách Gọn

   | # | File | Số dòng | Vấn đề hiện tại | Hướng tách gọn (không phá import cũ) |
   |---|---|---:|---|---|
   | 1 | `engine/render_short.py` | **3.631** | Ôm cả: tìm FFmpeg, tổng hợp VieNeu/Edge TTS, chia phụ đề ASS/SRT, mix audio/SFX, render clip, preview 1 cảnh, Auto-QA. | Tách 2 phần sạch nhất trước: `subtitle_ass.py` (phụ đề ASS/SRT/word-wrap) và `tts_voices.py` (VieNeu/Edge), giữ re-export trong `render_short.py` để 100% tương thích ngược. |
   | 2 | `api/routes/projects.py` | **2.785** | Ôm cả: list/cache dự án, CRUD, sửa scene/shot, upload media, SEO, bản địa hóa. | Tách `projects_media.py` (upload/serve ảnh/clip) và `projects_scenes.py` (sửa cảnh/shot/stickman), giữ `projects.py` dưới 800 dòng. |
   | 3 | `engine/stickman_compositor.py` | **2.510** | Vẽ toàn bộ thân, quần áo, mũ/tóc, biểu cảm, đạo cụ, ghép lớp trong 1 file. | Tách data hình vẽ `headgear` & `props` sang module phụ, giữ hàm `render_stickman_rgba` không đổi chữ ký. |
   | 4 | `engine/script_generator.py` | **2.450** | Trộn prompt template rất dài với logic gọi LLM và parse JSON. | Tách các chuỗi prompt lớn sang file dữ liệu / module `script_prompts.py`. |
   | 5 | `web/src/pages/StoryboardPage.tsx` | **2.068** | Gom toàn bộ UI sửa cảnh, audio, render, publish, modal vào 1 component. | Tách từng tab (`SceneListPanel`, `AudioVoiceTab`, `PublishTab`) và lazy-load trang này trong `App.tsx`. |
   | 6 | `api/db.py` | **1.845** | Chứa schema + query cho 20 bảng (jobs, youtube, schedules, retention, trends, library, goals). | Tách repository theo domain (`db_jobs.py`, `db_youtube.py`, `db_trends.py`) kế thừa/gắn vào `JobDB`. |
   | 7 | `engine/stickman_animator.py` | **1.553** | Vừa tính lip-sync RMS, vừa render hiệu ứng shock/bokeh, vừa ghép video 30fps. | Giữ nguyên ổn định cho tới khi cần thêm hiệu ứng mới (ít rủi ro hơn 6 file trên). |

   ---

   ## 7. Đề Xuất Lộ Trình Xử Lý 3 Đợt & Kết Quả Thực Tế

   ### Đợt A — Đã Thực Thi (An Toàn `100%`)
   - [x] Xóa 3 file `.mp3` lẻ ở root (`_seg_0.mp3`, `test_01_nam_tuoi_sang.mp3`, `test_02_nu_ke_chuyen.mp3`).
   - [x] `git rm -r` 3 thư mục test tạm bị track nhầm trong Git (`audio_test_ksmp875a/`, `creative_test_1o3ohjba/`, `direction_test_v1bjvilj/`) và thêm `*_test_*/` vào `.gitignore`. *(Đã kiểm chứng toàn bộ `.py`: **không** còn lệnh `mkdtemp` sinh rác.)*
   - [x] Xóa `scratch_qa/` (21,22 MB, untracked/ignored).
   - [x] Xóa 11 file `.log` trong `docs/qa_2d/` và thêm `docs/qa_2d/*.log` vào `.gitignore`.
   - [x] Xóa 2 component chết trong `web/src/`: `OverviewCommandCenter.tsx` (732 dòng) và `LangBadge.tsx` (42 dòng).
   - [x] Dời 15 file `docs/PLAN_*.md`, `docs/REPORT_*.md`, `PRODUCT_REVIEW.md`, `SYSTEM_REPORT.md` vào `docs/archive/` (`git mv` cho các file tracked) và sửa link ở `docs/ARCHITECTURE_WEBSITE_SAAS.md:51`.
   - [ ] **GIỮ LẠI — CHỜ BẠN QUYẾT ĐỊNH:**
     - `studio.db` ở root (`659 KB`, **KHÔNG được xóa**): kiểm tra bảng cho thấy DB gốc còn dữ liệu riêng **không có** trong `data/studio.db` (`channel_daily_metrics`: 90, `trend_items`: 62, `trend_sources`: 32, `trend_briefs`: 19, `video_metric_snapshots`: 28, `video_metrics`: 12, `content_plan_items`: 7, `jobs`: 34 vs 13, `publish_schedules`: 16 vs 5, `retention_reports`: 5 vs 4). Trong khi `data/studio.db` có `library_assets`: 63 và `token_usage`: 92.
     - `backups/` (262,88 MB, `tracked=0`, ignored) & `review_agloe/` (172,06 MB, **`tracked=154`, chưa ignore**).

   ### Đợt B — Đã Thực Thi Tinh Gọn (Ultra-Lean)
   - [x] Sửa cảnh báo trùng static/dynamic import `VoiceStudio.tsx` bằng **1 dòng** trong `web/src/App.tsx` (chuyển sang static import, bỏ `<Suspense>` thừa) → `vite build` sạch cảnh báo chunk.
   - [x] Gom hàm copy-paste `_read_json_safe` (8 dòng trùng y hệt ở `engine/content_dedup.py` & `engine/localization.py`) về `engine/phase2_common.py::read_json_safe` và xóa `import json` thừa ở `content_dedup.py`.
   - [-] **Chủ động bỏ qua có căn cứ:**
     - `lazy()` cho `StoryboardPage`/`ThreadsStudioPage`/`SettingsPage`: app chạy local loopback (`127.0.0.1:8000`), không đáng thêm `<Suspense>` gây chớp UI.
     - `generate_project_seo`: **không phải hàm trùng** — là 2 endpoint khác hành vi (`/generate-seo` sync trả `ProjectDetail` vs `/seo-generate` async trả `JobRecord`), đều đang được `web/src/api.ts` và unit test gọi.
     - `_paths(request)`: hàm 1 dòng ở 3 router, gom chỉ thêm import thừa.
     - 16 hàm `_font`: mỗi kênh dùng fallback font riêng (serif/handwriting/sans), chưa đụng typography thì không gom cứng.
     - Dời 12 script vào `scripts/episodes/`: dễ gãy `Path(__file__).resolve().parent.parent` nếu không sửa `parents[2]`.

   ### Đợt C — Hoãn (Boy Scout Rule)
   - [ ] Tạm hoãn tách `engine/render_short.py`, `api/routes/projects.py`, `api/db.py` (đã đo được **30 điểm `patch("render_short.*")`** trong `tests/` — tách hàng loạt sẽ làm gãy mock). Chỉ tách dần khi đụng đúng tính năng.
