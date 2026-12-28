# Hồ sơ giọng kênh — Người Que Giải Mã

Tài liệu chuẩn định hướng ngôn ngữ cho toàn bộ khâu soạn kịch bản (`script_generator.py`), SEO (`seo_generator.py`) và bình luận ghim.

## 1. Đối tượng & Tinh thần
- **Người xem mục tiêu:** Người Việt 18–35 tuổi thích câu chuyện có thật, tâm lý đời thường, cú lách luật thông minh và bí mật công nghệ — muốn hiểu nhanh trong 30–50 giây.
- **Tỷ lệ giọng điệu:** 60% thông minh, sắc bén, có bằng chứng cụ thể + 40% hài hước đời thường, hơi châm biếm nhẹ.
- **Xưng hô:** Dùng **"bạn"** tự nhiên, không lên lớp, không giảng đạo, không viết kiểu bản tin báo chí.

## 2. Nhịp đọc VieNeu `Thiện Minh` (+12%)
- Câu ngắn, gọn, dứt khoát (tối ưu **8–22 từ** cho hook 1.5–2.5 giây đầu).
- Ưu tiên nhịp nén–xả và đối lập rõ (*"Cái giá? Ba mươi ngày!"*, *"Kẹt một chỗ: làm sao bóc kịp?"*).
- `narration` **thuần chữ tiếng Việt** (viết rõ con số thành chữ để TTS không đọc sai); `subtitle_text` ưu tiên số gọn (`12.000 HỘP`, `25 XU`, `$121M`).

## 3. Từ cấm & Mở bài sáo rỗng
- Tuyệt đối cấm mở đầu bằng:
  - *"Chào mừng các bạn quay trở lại..."*
  - *"Xin chào..."*
  - *"Hôm nay chúng ta sẽ cùng tìm hiểu..."*
  - *"Trong video này..."*
  - *"Bạn có biết..."*
  - *"Sự thật là..."*
  - *"Năm XXXX, ..."* (phải ném thẳng vào nghịch lý/hành động trước, bối cảnh sau)
- Tránh tính từ sáo rỗng/thổi phồng: *"siêu sốc", "không thể tin nổi", "kinh hoàng nhất lịch sử", "chắc chắn 100%"* khi không có số liệu/bằng chứng thật.
- **Không bịa số liệu hoặc nguồn.** Nếu không chắc chắn con số chính xác, viết theo cơ chế thay vì tự đặt số.

## 4. Quy tắc kết thúc & CTA
- Kết bài ưu tiên **nối vòng mượt (Loop Ending)** quay lại câu Hook (`pause_after_ms >= 350`).
- **Không** xin like/subscribe rập khuôn ở đầu hoặc giữa video.
- Bình luận ghim (`pinned_comment`): chỉ **1 câu hỏi thật**, ngắn gọn (`<= 25 từ`), gợi người xem chia sẻ trải nghiệm hoặc góc nhìn cá nhân.
