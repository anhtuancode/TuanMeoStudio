# AI Video Studio — Giai đoạn 1

Engine có một điểm chạy chung cho dự án media (ảnh và clip) và dự án 3D Remotion. Mỗi dự án lưu file `project.json` và nhận `output.mp4` trong cùng thư mục.

## Cài đặt và chạy

- Python với `pip install -r requirements.txt`.
- FFmpeg và FFprobe trong PATH hoặc WinGet Links.
- Với Remotion, Node.js và `npm install` trong thư mục `remotion`.
- Edge TTS cần kết nối Internet khi tạo giọng đọc mới.

```powershell
python main.py projects/demo_sample/project.json --check
python main.py projects/demo_sample/project.json
python main.py project.json --engine remotion
```

`--check` kiểm tra cấu hình và tài nguyên mà không render. Mặc định engine được chọn theo trường `engine` hoặc tự nhận diện dự án có cấu hình cảnh 3D. Có thể chỉ định `--engine media` hoặc `--engine remotion` khi cần.

## Cấu trúc project media

```json
{
  "engine": "media",
  "meta": {"title": "A short story", "voice": "en-US-AndrewNeural", "voiceRate": "+0%"},
  "audio": {"bgm_intro": "bgm_intro.mp3", "bgm_twist": "bgm_twist.mp3"},
  "scenes": [
    {"id": "scene_01", "narration": "The story begins.", "motion": "zoom_in", "transition": "fade"},
    {"id": "scene_02", "durationSec": 2, "media": "scene_02.mp4", "transition": "dissolve"}
  ]
}
```

- `scenes` là danh sách có thứ tự; ID duy nhất (mặc định `scene_01`, `scene_02`...).
- Media nằm trong thư mục `scenes/`. Có thể chỉ định `media` hoặc `sub_images` để sử dụng nhiều ảnh trong một cảnh. Clip trùng ID `.mp4` được ưu tiên như trước.
- `narration` dùng Edge TTS để xác định thời lượng. Khi bỏ trống, `durationSec` xác định thời lượng (mặc định 2 giây, tối thiểu 0.3 giây).
- Audio có thể nằm ở `audio/` của project hoặc thư viện `assets/audio/`. `null` cho BGM tắt track tương ứng.
- Media engine xuất 1080×1920, 30 fps, H.264 và AAC. Ảnh tĩnh có hiệu ứng camera; clip sử dụng chuyển động đã có trong video nguồn.
- Dự án 3D dùng cấu trúc `characters`, `environment`, `lightingPreset`, `palette`, `camera`, `actors` như project gốc và hỗ trợ `meta.width`, `meta.height`, `meta.fps`. Xem `project.json` ở thư mục gốc và `tests/remotion-smoke/project.json`.

## Tiếp tục xử lý sau lỗi

Chạy lại đúng lệnh. Thư mục `.build_tmp` của project giữ từng file giọng đọc, clip và manifest có mã SHA-256 của tài nguyên. Engine chỉ làm lại phần bị thiếu, hỏng hoặc thay đổi. Với Remotion, thay đổi toàn bộ timeline hoặc nguồn 3D sẽ làm mất hiệu lực cache các scene 3D. FFmpeg thực hiện ghép cuối cho cả hai engine; output cũ chỉ được thay thế sau khi file mới xuất thành công.

## Kiểm thử

```powershell
$env:PYTHONUTF8 = '1'
if (-not (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    $studioProbe = Get-ChildItem "$HOME\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_*" -Filter ffprobe.exe -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($studioProbe) { $env:Path = "$($studioProbe.DirectoryName);$env:Path" }
}
ffmpeg -version | Select-Object -First 1
ffprobe -version | Select-Object -First 1
python -m unittest discover -s tests -v
# Bổ sung bài test 3D cục bộ bằng Chromium, không cần TTS online:
$env:RUN_REMOTION_TEST = '1'
python -m unittest discover -s tests -v
```

Bộ test tự tạo ảnh và clip nhỏ bằng FFmpeg, gây gián đoạn ở cảnh thứ hai, chạy lại, thay media, kiểm tra cache, thiếu media, lỗi cấu hình 3D và đồng bộ thời lượng audio/video bằng FFprobe. Bài test Chromium chạy khi bật biến môi trường trên; cần cho phép kết nối nội bộ của trình duyệt.

Các mẫu kiểm thử 1080×1920, 30 fps đã xuất trên máy này:

- `tests/speech-smoke/output.mp4` — ảnh AI, chuyển động camera, giọng Edge TTS, BGM, phụ đề (1.97 giây).
- `tests/remotion-smoke/output.mp4` — 2 cảnh hoạt hình Three.js, giọng Edge TTS dùng chung cache, FFmpeg ghép cuối (2.57 giây).

`projects/paper_umbrella` cần bổ sung media cho scene_05, scene_06, scene_08 và scene_09 trước khi render. Giai đoạn 2/3 sẽ bổ sung quy trình tự sinh storyboard và tài nguyên ảnh/clip cho content mới.
 
## Phase 2 — Video mẫu → Style → Storyboard → Ảnh

Sao chép .env.example thành .env và điền GEMINI_API_KEY. Cloudflare cần cả CLOUDFLARE_ACCOUNT_ID và CLOUDFLARE_API_TOKEN. Các bước chạy độc lập:

```powershell
python main.py --analyze-style example_video/ --style-name roblox_story
python main.py --create-project --slug my_story --style roblox_story --idea "A boy discovers a secret" --lang en --duration 45
python main.py projects/my_story/project.json --stage image
python main.py projects/my_story/project.json --check
python main.py projects/my_story/project.json
```

Style profile được lưu trong styles/. Storyboard dùng đúng schema media hiện có, bổ sung character_profiles và style_ref. Gemini nhận các keyframe và metadata kỹ thuật, do đó gợi ý giọng đọc và cốt truyện là suy luận từ phần hình ảnh. Target duration là mục tiêu viết kịch bản; Edge TTS quyết định thời lượng render thực tế.

Provider được chọn theo --provider, pipeline.image.provider (hoặc image_provider) trong project, IMAGE_PROVIDER trong môi trường/.env, rồi mặc định Cloudflare nếu đủ thông tin xác thực hoặc Pollinations nếu không. Các lựa chọn là cloudflare, pollinations, gemini, manual. Cloudflare và Gemini có thể cần quota hoặc tài khoản tính phí; kiểm tra quota trước khi chạy. Pollinations Classic không cần key nhưng giới hạn tần suất, model hiện tại là Sana. Gemini adapter mặc định sử dụng Gemini Flash Image vì Imagen đã ngừng cung cấp qua Gemini API. Seed và khóa mô tả nhân vật giúp giữ tính nhất quán; độ đồng nhất hình ảnh còn phụ thuộc model.

```powershell
python main.py projects/my_story/project.json --stage image --provider manual
python main.py projects/my_story/project.json --stage image --scene scene_05 --force
python -m unittest discover -s tests -v
```

Image state nằm trong .build_tmp/image_state.json. Ảnh cũ hợp lệ được import ở lần chạy đầu; lần chạy sau dùng fingerprint và SHA-256 để quyết định resume. --force yêu cầu tạo lại cảnh đã chọn, và manual chỉ import media có sẵn. Các file tải về được decode bằng FFmpeg và chuyển thành PNG trước khi xuất bản.

## Phase 3 — Audio-First, I2V và Auto-QA

Audio được chuẩn bị trước tất cả visual. Timeline đã khóa lưu tại .build_tmp/resolved_timeline.json. Camera dùng easing, encoder tự thử NVENC và fallback CPU libx264 nếu không khả dụng. Clip I2V dài được trim, clip gần khớp được chỉnh tốc độ, clip ngắn được nối frame cuối có zoom nhẹ; audio gốc của clip bị loại bỏ.

Mặc định I2V dùng Web Drop-in, budget USD 0 và camera fallback. Cấu hình tùy chọn trong project.json:

```json
{
  "pipeline": {
    "i2v": {
      "driver": "web_dropin",
      "missing_clip_policy": "camera_fallback",
      "max_extension_seconds": 2.5
    },
    "budget": {
      "max_project_cost": 0
    }
  }
}
```

Chọn driver comfyui với base_url, workflow (đường dẫn API workflow JSON), image_node và prompt_node tương ứng trong workflow của máy local. Driver fal cần FAL_KEY, model tùy chọn và estimated_cost (USD) dương cùng ngân sách project đủ lớn. Giá ước tính phải được cập nhật theo model/tài khoản trước khi bật cloud. Job ID và chi phí đã giữ chỗ được lưu trước khi poll trong .build_tmp/state.json. Nếu kết quả submit không xác định, đối soát với provider trước khi thử lại. Các driver cloud/local được kiểm thử bằng mock, workflow và model ComfyUI thực tế do người dùng cấu hình.

```powershell
python main.py projects/never_blinked/project.json --stage i2v
python main.py projects/never_blinked/project.json --stage i2v --scene scene_02 --force
python main.py projects/never_blinked/project.json --stage render --scene scene_02 --force
python main.py projects/never_blinked/project.json --subtitle remotion
python main.py projects/never_blinked/project.json --stage qa
```

ASS là mặc định. Remotion render lớp phụ đề trong suốt từ timeline dự án rồi FFmpeg composite. Auto-QA kiểm tra output tạm và lưu .build_tmp/qa_report.json, output cũ được giữ khi QA thất bại. QA warnings không ngăn xuất video.

```powershell
$env:PYTHONUTF8 = '1'
$env:RUN_REMOTION_TEST = '1'
python -m unittest discover -s tests -v
npm --prefix engine exec -- tsc --noEmit -p engine/tsconfig.json
```

## Phase 4 — Local Web Studio (`localhost`)

Giao diện web cục bộ chạy bằng FastAPI (`api/`) + React/Vite/Tailwind (`web/`), dùng chung thư mục `projects/`, `styles/`, `.build_tmp/` với CLI và giới hạn cứng `render_concurrency = 1` bằng SQLite WAL (`studio.db`) để an toàn cho máy 16GB RAM.

### Cài đặt 1 lần

```powershell
pip install -r requirements.txt
npm --prefix web install
npm --prefix web run build
```

### Khởi chạy

- **Chế độ Production local (nhẹ RAM nhất, 1 cổng `http://127.0.0.1:8000`):**
  Click đúp `start_studio.bat` hoặc chạy:
  ```powershell
  python run_studio.py
  ```
- **Chế độ Dev (FastAPI `:8000` + Vite HMR `:5173`):**
  ```powershell
  python run_studio.py --dev
  ```

### Kiểm thử Phase 4

```powershell
npm --prefix web exec -- tsc --noEmit -p web/tsconfig.json
npm --prefix web run build
python -m unittest discover -s tests -v
```

## Phase 5 — YouTube Publisher, AI SEO & Content Calendar

Trong Storyboard, duyệt video rồi chọn kênh và chế độ hiển thị. Khi chọn giờ công khai (GMT+7), Studio tải video lên ngay ở chế độ riêng tư và gửi `publishAt` cho YouTube. Sau khi YouTube nhận video, bạn có thể tắt Studio. Mục YouTube theo dõi trạng thái xử lý và giờ công khai do YouTube trả về. Bấm Đồng bộ kênh để cập nhật ngay.

Các bản nháp và lịch cũ chưa tải lên vẫn có trong lịch sử. Mở dự án để gửi video và chọn lại giờ nếu cần. Studio chỉ tự kiểm tra trạng thái của video đã tải lên. Bình luận đầu tiên cần Studio đang chạy hoặc một lần đồng bộ sau khi video công khai.

```powershell
python main.py projects/never_blinked/project.json --stage seo
python main.py projects/never_blinked/project.json --stage publish --channel <channel_id> --mode private_draft
```

## Phân tích Retention Offline (Zero-OAuth)

Xuất file `retention.csv` từ YouTube Studio và đối chiếu trực tiếp với `project.json`:

```powershell
python engine/retention_analyzer.py retention.csv projects/<slug>/project.json
```
