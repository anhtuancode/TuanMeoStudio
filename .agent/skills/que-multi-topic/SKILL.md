---
name: que-multi-topic
description: Dựng video dọc 2D-on-3D tiếng Việt trên máy với Tuấn Mèo Studio. Dùng khi cần chuyển kịch bản thành storyboard, chọn nhân vật, bối cảnh, động tác, điều chỉnh camera và xuất MP4.
---

# Kể chuyện 3D đa chủ đề

Mở **Tạo video mới → Skill 3D → 3D đa chủ đề**. Nhập lời kể thành câu, mỗi câu một hành động. Chọn nhân vật chính hoặc để Studio tự chọn từ vai xuất hiện trong nội dung. Để soát từng cảnh, chọn **Duyệt từng bước → Tạo storyboard 3D**.

Ví dụ kịch bản

> Cô Mai vào thư viện. Cô vẫy tay rồi bắt tay bạn.

Trong Duyệt cảnh 3D, chỉnh lời thoại, địa điểm, ánh sáng, hành động và góc quay. Kéo thanh dưới ảnh để kiểm tra tư thế. Lưu trước khi chuyển cảnh. Chọn **Âm thanh & dựng** và giọng VieNeu đã cài trên máy. Chế độ tự động dựng ngay sau khi phân tích.

## Cài đặt

Cần bộ mã Tuấn Mèo Studio, Python và các gói trong requirements.txt, VieNeu có model local, FFmpeg, Node.js 24 và các gói của remotion và web. Theo hướng dẫn cài đặt của repo. Chạy `npm --prefix remotion install`, `npm --prefix web install`, `npm --prefix web run build`, sau đó `python run_studio.py`.

## Kiểm tra

- Chạy `node remotion/scripts/check_stage.mjs` và `python -m unittest discover -s tests -p test_stage3d.py -v`.
- Dùng `node scripts/stage_preview.mjs <thư-mục-đích>` từ thư mục remotion để xem ba góc. Có thể truyền đường dẫn JSON chứa danh sách cảnh làm đối số thứ hai.
- Kiểm tra nhịp tiếp xúc tay với đạo cụ, hình ảnh đúng nội dung, mặt và chữ rõ, trạng thái giữ xuyên suốt khi đổi góc. Kiểm tra MP4 bằng ffprobe và quality_check trước khi duyệt.
- Phân tích tiếng Việt dựa trên cụm từ. Khi thiếu tài nguyên hoặc ngữ cảnh, sửa cảnh trong trình duyệt. Ưu tiên động tác có sẵn trong Kho tài nguyên 3D.
- Giữ ngân sách 0đ, render cục bộ. Chỉ đăng video khi có yêu cầu riêng.
