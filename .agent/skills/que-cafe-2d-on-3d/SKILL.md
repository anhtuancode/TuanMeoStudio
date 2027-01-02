---
name: que-cafe-2d-on-3d
description: Dựng Shorts tiếng Việt bằng mẫu quán cà phê 2D-on-3D của Tuấn Mèo Studio. Dùng khi người dùng muốn chọn skill Quán cà phê 3D, đổi lời thoại, giá tiền, dựng video, kiểm tra góc máy hoặc chạy lại mẫu Mua hai tặng một.
---

# Que Xưởng Phim · Quán cà phê

Trong Studio, chọn **Tạo video mới → 3D → Quán cà phê 3D**. Điền giá mỗi ly theo bội số 1.000đ và sửa 8 lời thoại. Dùng `{giá}` và `{tổng}` để thay số nghìn đồng cho một ly và hai ly. Khi chọn **Tạo video 3D**, Studio tạo giọng VieNeu trên máy, dựng 9:16 ở 30 fps, tính thời lượng theo giọng và mở Duyệt video.

Giữ khách áo cam đeo kính và nhân viên tạp dề xanh. Cảnh mở đầu báo trước kết quả, sau đó khách đi đến quầy, xem ưu đãi, trả tiền, nhận ba ly và uống một ly. Kết thúc với hai ly còn đầy. Để sửa lời, chọn **Sửa cảnh → Lưu và dựng lại**. Để chạy lại bài mẫu 487 khung, dùng hướng dẫn dựng độc lập.

Đọc [hướng dẫn dựng](references/render.md) khi xuất MP4. Dùng thư mục mới cho từng lần dựng. Giữ chi phí API bằng 0 và dùng nguồn giọng được phép sử dụng.

## Chỉnh cảnh

- Chỉnh nhịp trong `src/cafeStory.ts`. Mỗi đoạn có hành động và số khung. Giữ thời lượng khớp lời đọc. Kiểm tra thứ tự thanh toán, nhận, uống và kết thúc.
- Chọn góc quầy trong `src/cafeCamera.ts`. Xem `CafeCameras` để kiểm tra khoảng trống trên đầu, bảng và ly.
- Chỉnh dáng, biểu cảm và đạo cụ trong `src/CommercialCafe.tsx`. Xem `CafeCast`, `CafeWalk` và `CafeInteraction` trước khi dựng toàn bộ.
- Chỉnh ánh sáng, vật liệu và lớp hình trong `src/InkCafe.tsx`. Giữ nền, nhân vật và đạo cụ rõ ở khung dọc.
- Nếu thay lời hoặc đổi thời điểm cảnh, cập nhật cả phụ đề, mốc hiệu ứng và kiểm tra hình trong `scripts/mix_cafe.py` và `scripts/verify_cafe.py`. Các mốc này dành riêng cho mẫu.

## Nghiệm thu

Kiểm tra ảnh ở lúc thanh toán, trao khay, chạm môi, đặt ly và câu chốt. Xem cả chuyển động giữa các mốc. Chặn lỗi tay xuyên vật, ly đổi số lượng, che mặt hoặc phụ đề sai vị trí. Tách điểm kỹ thuật khỏi đánh giá thẩm mỹ. Ghi điểm và giới hạn thực tế, giữ bản thử riêng với bản duyệt.
