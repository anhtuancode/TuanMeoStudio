# Miêu Sử Quán

Từ **Tạo video mới** chọn **Miêu Sử Quán** hoặc mở đường dẫn `/history` trên Studio đang chạy. Khi cập nhật bản đang chạy, khởi động lại dịch vụ Studio để nạp router mới. Đây là một luồng độc lập. Nó ghi vào `exports/history/<mã tiêu đề>/`, không đổi `project.json` hay dữ liệu của Short và Sinh tồn. Cần Python của Studio, Pillow, NumPy, soundfile, VieNeu với giọng Thanh Bình đã lưu tại máy và FFmpeg/ffprobe. Ưu tiên NVENC, dự phòng libx264. Không cần khóa API.

## Chọn skill và sửa cảnh

Trang Tổng quan có lối tắt Tạo video và Kho 2D cho từng skill. Trang Tạo video mới giữ nội dung ý tưởng Shorts và Sinh tồn riêng trong từng tab. Miêu Sử Quán lưu bản nháp trong trình duyệt. Kho Miêu Sử Quán cho phép tìm bằng tên hoặc mã, đổi ánh sáng và chép mã để dùng trong kịch bản.

Trong phần Duyệt phân cảnh, chọn hồi và số cảnh. Hai ô Bối cảnh và Ánh sáng cập nhật dòng kịch bản tương ứng, kiểm tra lại phân cảnh và hiển thị hình mới. Sau khi sửa, đánh dấu duyệt lại để dựng. Nút Sửa dòng này trong kịch bản chọn dòng cần chỉnh.

Mỗi skill ghi nhớ số lần gặp các nhóm lỗi đã nhận diện trong trình duyệt. Khi gặp lỗi, giao diện đưa con trỏ tới ô liên quan nếu có. Từ lần thứ hai, phần hướng dẫn ưu tiên lỗi thường gặp. Nút Xóa ghi nhớ lỗi xóa bộ đếm của skill hiện tại.

Bản chạy riêng của Miêu Sử Quán được đóng gói bằng `python skills/mieu-su-quan-producer/scripts/package.py`. Xem [hướng dẫn bản độc lập](../skills/mieu-su-quan-producer/README.md).

## Tập đầu tiên

1. Nạp mẫu Lệ Chi Viên hoặc dùng phần Tập mới. Chọn một trong năm thể loại, địa điểm, thời kỳ và thời lượng. Xem mốc đề xuất cho sáu phần. Đề cương dựng từ mẫu không thể thay cho việc tra cứu.
2. Dùng skill `mieu-su-quan-producer` để nghiên cứu và viết. Ví dụ, “Soạn dàn ý vụ án Lệ Chi Viên 20 phút. Đối chiếu Toàn thư, Cương mục và thông tin bảo tàng. Tách truyền thuyết khỏi dữ kiện. Sau khi duyệt, xuất kịch bản theo cú pháp History Studio.”
3. Với lời sạch đã kiểm tra, điền trích dẫn, chia cảnh, rà soát lại mã vai, nguồn, động tác. Với kịch bản hai cột, dán trực tiếp vào Kịch bản hai cột và cập nhật nguồn trong Nguồn, phát âm & mã dựng. Ký hiệu `#` bắt đầu một hồi. Mỗi cảnh viết theo mẫu trong [hướng dẫn](../skills/mieu-su-quan-producer/references/script.md). Hãy dùng tên tập riêng, vì tên trùng sẽ dùng cùng kho cache và thay bản dựng của cùng chế độ. Trang chỉ lưu một bản nháp trong trình duyệt.
4. Nhấn **Kiểm tra & xem phân cảnh**. Kéo thanh chọn cảnh, chuyển hồi, đối chiếu câu nói và hình. Kiểm tra nhãn A, B, G, C, Q. Hệ thống kiểm tra sự hiện diện của mã nguồn. Người duyệt chịu trách nhiệm xác minh nguồn đó có chứng minh cho câu nói hay không.
5. Xác nhận sau khi kiểm tra, dựng thử 30, 90 hoặc 300 giây. Bản thử kết thúc sau cảnh trọn vẹn. Có thể dựng riêng một hồi. Bản mẫu 20 phút có 10 chương. Nút thêm hai hồi bổ sung nội dung phân tích nguồn cho bản 25–30 phút. Không dùng một kịch bản quá ngắn để ép thành phim dài.
6. Dựng cả tập và xem lại. Nếu bị gián đoạn, chọn lại cùng tên và dựng lại. Phim được lưu cache từng cảnh, lời đọc được lưu theo văn bản và giọng. Chỉ phần đổi thông số mới cần dựng lại, nhưng thay đổi tốc độ toàn tập hay đánh lại số cảnh có thể làm mất nhiều lượt dùng cache.

## Kiểm tra đầu ra

- MP4 H.264, AAC và phụ đề tiếng Việt có thể bật tắt. Khung 1920 × 1080 ở 30 fps, đồ họa gốc 1280 × 720 cập nhật 10 lần mỗi giây. Thời điểm phụ đề ước lượng theo độ dài cụm từ trong âm thanh từng cảnh.
- `timeline.json` có start_frame, end_frame, câu thoại, góc máy và mã nguồn. `qa.json` dùng quality_check.assess và ffprobe để kiểm tra giải mã, hình đen, khung hình, độ dài, mức âm thanh. Đây là đánh giá kỹ thuật.
- Kiểm tra thủ công bản đồ, biểu cảm và chi tiết có thể khiến người xem suy diễn sai. Sơ đồ hành trình không thay cho bản đồ địa lý. Đồ họa là minh họa cách điệu. Chưa có thư viện trang phục đã giám định từng triều đại.
- Đóng gói ảnh bìa, mô tả, nguồn, chương và phụ đề riêng. Không tự đăng video. Kiểm tra lại ảnh bìa và độ chính xác trước khi phát hành.

## Kiểm thử

`python -m unittest discover -s tests -p "test_history_studio.py" -v` kiểm tra riêng luồng lịch sử. Dùng `python -m unittest discover -s tests -v` để đối chiếu toàn hệ thống. Lệnh `python engine/history_studio.py exports/ten-thu 20 90` dựng thử khoảng 90 giây mẫu. Thay 90 bằng 0 để dựng trọn bản 20 phút. Web bổ sung khâu tạo ảnh bìa và mô tả.
