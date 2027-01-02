# Dựng mẫu ở máy local

Cần Node 24, Python 3.11 trở lên, Pillow, FFmpeg và ffprobe trên PATH. Cài các gói npm trong thư mục gói bằng `npm install` nếu chưa có. Remotion cần trình duyệt tương thích WebGL. Dùng `npm install --offline` nếu đã có đầy đủ cache.

Chạy từ thư mục gói.

```powershell
python scripts/render.py examples/cafe output
```

Đầu vào gồm `voice_full.mp3` và `subtitles.ass`. Lệnh tự tính biên độ giọng, dựng hình, thêm hiệu ứng, phụ đề và kiểm tra MP4. Kết quả ở `output/cafe.mp4`. Để kiểm tra lại, chạy `python scripts/verify_cafe.py output/cafe.mp4`.

Dùng `node scripts/check_cafe_walk.mjs`, `node scripts/check_cafe_story.mjs` và `python scripts/check_cafe_qa.py` để kiểm tra các ca lỗi. Xem trước bằng `npx remotion studio src/index.tsx`.

Trong Tuấn Mèo Studio, bộ dựng `engine/cafe_studio.py` nhận 8 lời thoại và giá từ Web. Nó dùng `remotion/src/InkCafe.tsx` và lưu theo chuẩn dự án `output_vi.mp4`. Các đoạn giọng và hình được dùng lại nếu đầu vào tương ứng trùng. Gói độc lập chạy mẫu gốc với mốc cố định. Mở lại Studio sau khi cập nhật để nạp API mới.

Bản mẫu sử dụng lời đọc đã chuẩn bị. Khi thay nội dung, cần biên tập lại storyboard và mốc âm thanh. Kiểm tra riêng quyền phân phối tài nguyên và giấy phép của các công cụ trước khi bán.
