# Vẽ bẫy kẻ trộm bằng làng giả, ai ngờ hóa thành thật!

## Phạm vi kiểm tra

Thử nghiệm trên bản sao của dự án 8 cảnh, giữ nguyên kịch bản và ảnh nguồn. Dựng lại bằng VieNeu Thiện Minh ngoại tuyến, tốc độ +12%, FFmpeg và các tệp âm thanh đã có. Không gọi dịch vụ tạo ảnh, dịch vụ viết kịch bản hoặc đăng video. Ngân sách $0.

| Bản | Thời lượng | Kết quả |
|---|---:|---|
| [Video gốc](original.mp4) | 25,87 giây | Creative QA cũ 98/100. Cảnh 2 và 8 có cảnh báo chữ che mặt. |
| [Dựng lại trước sửa](before.mp4) | 25,63 giây | 73/100 theo công thức đã hiệu chỉnh. |
| [Sau tự sửa](after.mp4) | 25,63 giây | 78/100 theo cùng công thức. Còn 5 cảnh nên xem lại. |

Đã đối chiếu SHA-256 của bản gốc với bản sao. Hai tệp mới được chấm lại từ chính MP4 đã mã hóa, không thay đổi lời đọc giữa hai lượt. [Báo cáo trước](before_recheck.json) · [Báo cáo sau](after_recheck.json).

## Giai đoạn 1 — Kịch bản và hook

Kiểm tra kịch bản bằng quy tắc cục bộ không phát hiện lỗi chặn. Ba câu mở đầu có điểm câu chữ 100, 100 và 85. [Hook 1](hook_1.mp4) dài 3,20 giây, [hook 2](hook_2.mp4) dài 3,67 giây, [hook 3](hook_3.mp4) dài 3,37 giây. Cả ba dùng cùng cảnh bản đồ. Câu đầu có lợi thế về độ ngắn và giữ được nút thắt ở cuối. Câu thứ hai dài hơn, còn câu thứ ba tiết lộ ngay kết quả vụ kiện.

Hai hook thay thế dùng từ khác nên mốc SFX “làng thật” của bản chính không còn khớp. Đã sửa logic preview để loại cue không có mốc phù hợp. Các file preview ở đây giữ nguyên kết quả thử ban đầu để đối chiếu.

Đối chiếu [tư liệu của UC Berkeley](https://guides.lib.berkeley.edu/mapsandmore/maptraps) và [bài viết của Rand McNally](https://randpublishing.com/blog/ask-a-cartographer-has-rand-mcnally-ever-added-fake-towns-to-maps/). Câu chuyện có cơ sở lịch sử. Chi tiết kết luận nên diễn đạt theo hướng “Cửa hàng có thật khiến cái bẫy mất tác dụng”. Hai nguồn này chưa đủ để khẳng định đối thủ bị kết tội rồi được tuyên trắng án.

## Giai đoạn 2 — Hình ảnh và nhịp dựng

[Khung hình trước](before_0.3.png) · [Khung hình sau](after_0.3.png)

| Cảnh | Thời gian | Đánh giá sau sửa |
|---|---|---|
| 1 | 0–3,20s | Mở đầu rõ, nhưng căn nhà đã có sẵn trên bản đồ. Cần trạng thái trước và sau khi nhà xuất hiện. |
| 2 | 3,20–6,53s | Thấy hai nhân vật, chưa thấy đối thủ cuộn bản đồ và bỏ chạy. |
| 3 | 6,53–9,90s | Chữ đã lên trên, lộ nhân vật. Vẫn thiếu minh họa ghép chữ cái đầu của hai tên thành Agloe. |
| 4 | 9,90–12,90s | Dấu ghim đỏ rơi đúng điểm nhấn trên ngã tư. Thay đổi đọc được rõ qua các khung hình. |
| 5 | 12,90–15,97s | Diễn xuất đối đầu rõ hơn. Vẫn thiếu hai bản đồ để người xem thấy bằng chứng sao chép. |
| 6 | 15,97–19,27s | Cửa hàng và phản ứng của hai nhân vật dễ nhận ra. Biển nền chưa thể hiện đầy đủ tên Agloe. |
| 7 | 19,27–22,50s | Chủ tiệm đã có bản đồ trên tay. Chữ không còn che đạo cụ. |
| 8 | 22,50–25,63s | Phản ứng đối lập rõ. Chưa có hành động đóng dấu ở phần kết. |

## Giai đoạn 3 — Giọng và âm thanh

Bản trước và sau cùng đạt −13,9 LUFS, đỉnh −1,5 dBTP. Số sự kiện SFX giảm từ 17 xuống 16 vì bỏ tiếng búa trùng đầu cảnh 8. Mốc tiếng bút ở cảnh 2 chuyển từ đầu cảnh tới 1,01 giây, tiếng bật ý tưởng ở cảnh 3 tới 0,87 giây và tiếng búa ở cảnh 5 tới 0,35 giây. Khoảng ngắt hài ở cuối cảnh 6 kéo dài khoảng 0,4 giây.

Âm thanh được giải mã, đo mức và đối chiếu dạng sóng với giọng tách riêng. Phiên đánh giá không hỗ trợ nghe trực tiếp. Chưa thể nhận xét bằng tai về độ tự nhiên, cách phát âm Agloe hay độ dễ chịu của nhạc trên loa điện thoại. Mốc từng tiếng từ VieNeu là ước tính.

## Giai đoạn 4 — Creative QA

Điểm cũ 98/100 đánh giá quá cao bản dựng. Nó bỏ sót khi nhân vật không có đạo cụ, khi hành động chỉ xuất hiện trong mô tả, khi cụm nhấn phụ đề không có trong lời đọc và khi nhiều hiệu ứng trùng mốc.

Đã bổ sung kiểm tra những trường hợp này, tách cụm nhấn diễn xuất khỏi chữ trên màn hình và đưa điểm hình ảnh yếu nhất vào 25% điểm tổng. Ba cảnh đầu vẫn dùng chung bối cảnh nên cả hai bản còn cảnh báo kỹ thuật. Chấm lại trên cùng công thức cho thấy bản sửa tăng 5 điểm. Đây là điểm biên tập theo quy tắc, chưa được hiệu chuẩn với người xem.

## Giai đoạn 5 — Dữ liệu người xem

Chưa có lịch đăng thành công hoặc retention cho dự án này. Không có đủ video cùng phong cách và độ dài để rút kinh nghiệm từ kênh. Đã chạy thử bộ phân tích với đường cong giả lập trong bộ nhớ, dùng đúng timeline 8 cảnh. Mẫu giả lập cho mức giữ chân trung bình 73,15% và chọn cảnh 6 để xem lại. Không ghi dữ liệu giả vào cơ sở dữ liệu kênh.
