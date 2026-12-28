# Đánh giá TuanMeoStudio sau 5 giai đoạn

## Kết quả kiểm tra

Mẫu kiểm tra gồm ba cảnh, giọng VieNeu ngoại tuyến, hình minh họa tự tạo và âm thanh thử tổng hợp. Bản xuất 1080×1920, 30 fps, dài 6,83 giây. FFprobe và QA kỹ thuật đạt, âm lượng trung bình −13,8 LUFS, đỉnh −2,0 dBTP.

Ba cảnh dùng cùng chuyển động camera. Creative QA phát hiện cảnh thứ ba, đổi chuyển động sang zoom out và dựng lại riêng cảnh này. Hai clip còn lại và giọng đọc được lấy từ cache. Điểm nội bộ tăng từ 95 lên 96. Test hồi quy xác nhận khi dựng lại cùng đầu vào, cả ba clip được dùng lại.

## Đánh giá theo luồng sản xuất

| Khâu | Năng lực đã kiểm tra | Giới hạn còn lại |
|---|---|---|
| Ý tưởng và kịch bản | Chọn góc kể, kiểm tra câu lặp, phản biện và viết lại có giới hạn. | Mô hình tự cho điểm ý tưởng. Cần đối chiếu nguồn cho các khẳng định thực tế. |
| Hook | So sánh từng câu trên cùng cảnh mở đầu, nghe giọng và xem phụ đề trước khi chọn. | Hiệu quả thật phụ thuộc vào đối tượng và nguồn hiển thị. |
| Diễn xuất và dựng | Cụm từ nhấn điều khiển biểu cảm, camera và nhịp dựng. Các cảnh hội thoại có thời gian phản ứng và vùng chữ riêng. | Hành động phức tạp, tương tác với đạo cụ và tính liên tục của nhân vật cần xem trực tiếp. |
| Giọng và âm thanh | Điều chỉnh nhịp từng câu, khoảng nghỉ, nhấn từ, SFX và mức nhạc. Bản xuất được đo LUFS và true peak. | VieNeu ước tính mốc từ. Ngữ điệu và cách phát âm cần nghe lại. |
| Creative QA | Đo hình, tiếng và timeline, chỉ ra cảnh yếu, thử sửa một lần và chọn bản tốt hơn. | Phân tích hình ở 5 mẫu/giây, độ sáng 80×80. Chưa nhận diện ý nghĩa hình, lỗi bàn tay hay sự hài hước. |
| Học từ kênh | Lưu thông tin bản đăng, nhập retention, so sánh kiểu hook, giọng và cách dựng, đưa khuyến nghị vào kịch bản mới. | Dữ liệu phụ thuộc báo cáo đã nhập. Chưa đo tác động trên kênh thật. |
| Phê duyệt và đăng | Kiểm tra trạng thái kỹ thuật và mã SHA-256. Các thao tác đăng được kiểm thử bằng giả lập. | Người dùng vẫn cần duyệt nội dung trước khi đăng. |

## Cách dùng

Trong Studio, mở bước **Duyệt video** sau khi xuất MP4. Chọn mốc của cảnh yếu để chuyển trình phát đến đúng đoạn. Mục Creative QA hiển thị điểm từng nhóm, lý do và gợi ý sửa. Nút **Chạy lại QA** phân tích bản hiện tại. Việc thử sửa diễn ra khi dựng video.

Mỗi lần dựng media được thử sửa tối đa một lượt. Các thay đổi cục bộ gồm camera trên ảnh tĩnh, vị trí phụ đề che mặt và mốc SFX khi tìm được hành động tương ứng. Bản sửa phải qua QA kỹ thuật, không phát sinh lỗi mới, không giảm điểm tổng hoặc điểm cảnh và cải thiện ít nhất một cảnh được sửa. Nếu không đạt, hệ thống giữ bản đầu. Báo cáo lưu thay đổi theo đầu vào của bản dựng. Kịch bản và nguồn hình gốc được giữ nguyên. Remotion 3D có báo cáo chấm điểm, phần tự sửa dành cho luồng media.

Điểm trung bình có trọng số dùng hook 20%, nội dung 15%, hình 15%, nhịp dựng 15%, giọng 15%, tiếng 10% và phụ đề 10%. Hạng mục không áp dụng được bỏ khỏi mẫu số. Sau thử nghiệm Agloe, điểm tổng lấy 75% điểm trung bình và 25% điểm hình ảnh thấp nhất trong các cảnh. Các ngưỡng là quy tắc biên tập ban đầu. Điểm cao thể hiện ít dấu hiệu lỗi trong các phép đo hiện có. Muốn biết khả năng giữ chân, cần dữ liệu người xem.

Trong **Dashboard**, mở báo cáo giữ chân của video đã đăng. Nhập CSV và tùy chọn thêm tỷ lệ chọn xem, thời lượng xem trung bình, phần trăm xem trung bình, lượt xem và chia sẻ. Hệ thống tính trung bình theo diện tích đường cong và các mốc 25%, 50%, 75%. Chỉ số này có thể khác phần trăm xem trung bình của YouTube Studio.

Kịch bản mới nhận gợi ý khi có ít nhất ba video cùng phong cách, độ dài trong khoảng ±20%, cùng một kênh và có timeline thực. Nếu có lượt xem, chỉ dùng video đạt ít nhất 100 lượt. So sánh kiểu hook cần ít nhất ba video mỗi nhóm và chênh lệch trung vị từ năm điểm phần trăm. Dữ liệu đa kênh hoặc quá ít sẽ không tự định hướng kịch bản.

## Chi phí và phạm vi

Creative QA, dựng lại, nhập CSV và phân tích lịch sử chạy cục bộ. Mặc định ngân sách dự án là $0, I2V dùng web drop-in cùng camera fallback. Các bước tạo nội dung, hình ảnh hoặc đăng video qua dịch vụ có sẵn vẫn phụ thuộc cấu hình nhà cung cấp. Trong đợt kiểm thử, dịch vụ bên ngoài được giả lập và VieNeu chạy ngoại tuyến. Chi phí phát sinh $0.

Không sử dụng dữ liệu video thật trong thư mục dự án của người dùng. Bản đánh giá này dựa vào mã nguồn, kiểm thử, video mẫu và dữ liệu retention giả lập.
