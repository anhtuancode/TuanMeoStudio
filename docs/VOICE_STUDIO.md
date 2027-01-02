# Phòng thu giọng đọc

Mở **Phòng thu** trong thanh điều hướng hoặc vào `/voice`. Chọn Thiện Minh, Thanh Bình hoặc Hải Đăng. Bấm nút phát bên cạnh từng tên để nghe cùng một câu. Chọn **Nghe toàn đoạn** để nghe các câu nối nhau. Có thể xuất WAV hoặc MP3.

Trong Miêu Sử Quán, mở **Duyệt phân cảnh** rồi bật **Đạo diễn giọng**. Người Que Sinh Tồn có lựa chọn này khi tạo phim và khi sửa cảnh. Với Shorts, mở phần chỉnh cách đọc trong cảnh và lưu lại sau khi chỉnh. Giọng đã thu và tải lên có ưu tiên cao nhất.

## Chỉnh câu

Chọn câu, chỉnh cảm xúc, tốc độ và khoảng nghỉ. Trong **Nhấn từ và hiệu ứng**, nhập cụm từ đúng như lời kể và chọn khoảng dừng trước cụm đó. Hệ thống đọc riêng cụm từ được nhấn. Hãy nghe lại phần nối giữa các cụm. Cười và thở dài là thử nghiệm của VieNeu. Nghe thử trước khi dùng trong phim.

Từ điển phát âm chỉ áp dụng cho giọng đọc. Trong Miêu Sử Quán, từ điển của tập được ưu tiên khi trùng từ. Sau ba lần chỉnh cùng một tốc độ, Studio gợi ý áp dụng cho cả đoạn. Gợi ý lưu trong trình duyệt theo phong cách.

## Chạy cục bộ

Cần Python, FFmpeg và VieNeu 3.9.0 đã có mô hình v3 Turbo trong bộ nhớ đệm. Giải nén gói Phòng thu, cài các thư viện trong requirements.txt rồi chạy `python serve.py` và mở http://127.0.0.1:8872. Gói chứa mã chạy và giao diện. Bộ nhớ đệm của Phòng thu nằm trong thư mục tạm của hệ điều hành, trong thư mục tuanmeo-voice. Tập phim dùng bộ nhớ đệm của dự án.

## Kiểm tra chất lượng

Bộ phân tích dùng từ khóa và dấu câu để chọn một trong 12 cách đọc. Tốc độ, khoảng nghỉ và độ lớn quyết định nhịp kể. Nghe thử những câu có nghĩa bóng hoặc nhiều cảm xúc để chỉnh lại nếu cần. Thay đổi giọng, từ điển hoặc lời kể tạo bản âm thanh mới cho đoạn bị ảnh hưởng. Thay đổi tốc độ và khoảng nghỉ dùng lại giọng đã tạo.

Bản so sánh nằm trong exports/voice. Mở so-sanh.html cùng bốn video A và B. A dùng âm thanh bản cũ. B là giọng Thiện Minh dựng lại theo thời lượng từng cảnh. Bản B chỉ chứa lời kể. Các tệp QA ghi kết quả đồng bộ, âm lượng và khoảng lặng. Đánh giá cảm xúc cần người nghe thực tế. Mốc thử nghiệm 70% áp dụng cho lượt nghe mù.
