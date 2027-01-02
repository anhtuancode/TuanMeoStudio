# Mèo Kể Sử

Mở Phòng thu, chọn **Mèo Kể Sử** và nhập lời kể. Trong Miêu Sử Quán, mở Duyệt phân cảnh, bật đạo diễn giọng và chọn Mèo Kể Sử. Giọng riêng chỉ áp dụng khi được chọn. Giọng nhân vật Mai và các đoạn đã tải âm thanh lên có ưu tiên riêng.

## Mẫu tham chiếu

Ba mẫu ban đầu lấy từ cùng bản thu Bạch Đằng. Mẫu Kể chuyện dùng đoạn 0,10–7,55 giây. Mẫu Bí ẩn dùng đoạn 10,55–16,70 giây. Mẫu Hào hùng dùng đoạn 4,35–12,10 giây. Nhãn mô tả cách dùng dự kiến. Mẫu Hào hùng là lời dẫn chiến trận, chưa có bản thu diễn xuất riêng. Với Buồn, Hài hước và Suy nghĩ, Studio dùng mẫu Kể chuyện cho đến khi thêm mẫu mới.

Mở **Giọng của tôi** để tải WAV hoặc MP3 từ 3 đến 60 giây. VieNeu dùng tối đa 8 giây đầu. File giọng được mã hóa cục bộ. Hồ sơ lưu trong `%LOCALAPPDATA%/TuanMeoStudio/personal-voice`. Các gói độc lập dùng cùng hồ sơ trên máy. Tệp ZIP chỉ gồm mã chạy và giao diện.

## Kiểm tra giọng

Chọn Kiểm tra phát âm để xem bản chép tự động và những cụm cần nghe lại. Whisper Base có thể nhận dạng sai tên người, niên đại và từ đồng âm. Số tương đồng là cosine giữa hai vector giọng của VieNeu. Điểm này chỉ dùng để so sánh trong cùng một hệ thống.

Khi cài trên máy khác, cần VieNeu v3 Turbo 3.9.0, FFmpeg và các trọng số `speaker_encoder.onnx`, `denoiser.onnx` trong bộ nhớ đệm của mô hình. Tính năng kiểm tra cần ba tệp của `csukuangfj/sherpa-onnx-whisper-base` trong `%LOCALAPPDATA%/TuanMeoStudio/asr` gồm `base-encoder.int8.onnx`, `base-decoder.int8.onnx` và `base-tokens.txt`.

## Bản thử 30 giây

Mở `exports/meo-ke-su/so-sanh.html` cùng hai video trong thư mục. Bản Mèo Kể Sử dùng năm cảnh đầu và chỉnh tốc độ 1,141 lần. Bản Thanh Bình dùng cùng năm cảnh, căn tốc độ 1,05 lần. Bản mới có chuyển động camera theo âm lượng lời kể. Bản cũ giữ âm thanh nền của phim. Cả hai đều dùng 900 khung hình ở 30 fps. Chi phí API 0đ.
