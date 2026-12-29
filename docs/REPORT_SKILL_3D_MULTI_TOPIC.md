# Skill 3D đa chủ đề · Gói C · P0–P13

Ngưỡng nghiệm thu từng phase là 9/10. Điểm hình ảnh do người triển khai tự đánh giá, dựa trên ảnh render thực tế. Mỗi tiêu chí tối đa 2 điểm. Lỗi nghiêm trọng về hình, trạng thái hoặc nội dung chặn chuyển phase. Chi phí API 0đ. Ảnh kiểm thử được tạo bằng Chrome, Three.js và SwiftShader ở 540 × 960. Dùng `node scripts/stage_preview.mjs <thư-mục> [danh-sách-cảnh.json]` trong `remotion/` để dựng ảnh.

## P0 · Phong cách và không gian

- Mốc mỹ thuật là Que Cam đeo kính, nhân viên tạp dề xanh, viền nâu đậm, nền quán màu ấm. Đơn vị nhân vật 100 điểm vẽ trên một đơn vị Three.js. Gốc tọa độ ở sàn, trục Y hướng lên.
- Lần 1 đạt 7,4/10. Máy quay quá thấp làm sàn hẹp, bóng chân nhạt và mũ nhân viên chạm đầu khách. Tăng độ cao máy, giãn khoảng cách, tách bóng tiếp xúc và chỉnh hướng nhìn.
- Lần 2 đạt 8,6/10. Mép sàn lộ ở dưới ảnh, hai nhân vật nghiêng khi máy quay đổi góc. Kéo dài sàn và căn mặt phẳng nhân vật theo camera.
- Lần 3 đạt **9,2/10**. Nhận diện 2, nét vẽ 1,9, phối màu 1,8, bố cục 1,8, tiếp xúc sàn 1,7. Ba ảnh khác nhau, đủ đầu và chân, bóng nằm dưới giày. Giới hạn còn lại là nền tường phẳng và hai nhân vật có cùng nụ cười.
- [Ảnh P0](./skill3d/P0.jpg) · [Lần đầu](./skill3d/P0-first.jpg)

## P1 · Nhân vật

- 16 mẫu theo vai, tám hướng nhìn, năm bộ đồ thử trên Que Cam và hai bố cục nhiều người. Thư viện khai báo 20 kiểu tóc, 25 trang phục, 8 tông da và 20 phụ kiện. Một số biến thể dùng chung hình cơ sở với chi tiết và màu khác nhau.
- Lần đầu 7,8/10. Góc nghiêng có hai chân chồng nhau, cảnh năm người lộ mép tường. Xếp hai hàng theo chiều sâu, thu hẹp thân khi xoay, sửa gọng kính khi nhìn từ sau và bổ sung mũ bảo hiểm. Lần hai phát hiện bộ dữ liệu thử lặp hướng sau, sửa thành tám hướng duy nhất.
- Lần cuối **9,1/10**. Nhận diện 1,9, phân biệt vai 1,8, góc nhìn 1,8, trang phục 1,8, bố cục nhóm 1,8. Còn hạn chế về độ chi tiết bàn tay ở góc nghiêng. Điểm áp dụng cho bộ ảnh thử, chưa bao phủ mọi tổ hợp ngoại hình.
- [Dàn nhân vật và trang phục](./skill3d/P1-first.jpg) · [Tám hướng và bố cục đã sửa](./skill3d/P1.jpg)

## P2 · Biểu cảm

- Bảng 30 biểu cảm lần đầu đạt 8,1/10. Phân vân và thất vọng khó phân biệt, miệng đổi hình đột ngột. Bổ sung hướng mắt, độ lệch lông mày, nội suy đường môi, chớp mắt và nhịp thở. Thử lại thấy nét cười ở cảnh sốc nên chỉnh độ cong và độ mở miệng.
- **9,1/10**. Nhận diện cảm xúc 1,8, ánh mắt 1,9, nét mặt 1,8, chuyển tiếp 1,8, khẩu hình 1,8. Remotion render 120 khung chuyển qua 10 biểu cảm. Video giọng VieNeu dài 82 khung, 30 fps, 270 × 480, 82 hình khác nhau. FFprobe và quality_check đạt, −14 LUFS, đỉnh −3 dBTP. Khẩu hình dựa trên mức âm lượng, chưa phân biệt âm vị.
- [Bảng 30 biểu cảm ban đầu](./skill3d/P2-first.jpg) · [Chuyển tiếp](./skill3d/P2motion.jpg) · [Lời thoại thực](./skill3d/P2voice.jpg)

## P3 · Bối cảnh

- 30 địa điểm, bốn chế độ ánh sáng, nội thất Three.js và nền minh họa. Bản đầu 7,2/10. Bàn, ghế che chân, quán mất chi tiết ở chế độ ban đêm, hai định danh phòng bị lệch giữa cấu hình và bộ vẽ. Sửa chiều sâu nhân vật, giữ nền quán khi đổi ánh sáng, sửa định danh phòng và tăng chi tiết nội thất.
- Lần hai 8,6/10. Góc qua vai cắt quá nhiều nhân vật tiền cảnh. Bản cuối **9,0/10** ở các góc thử. Nhận diện 1,8, bố cục 1,9, chiều sâu 1,8, ánh sáng 1,8, nội thất 1,7. Một số địa điểm dùng chung kiểu bàn ghế. Các điểm tương tác và đường đi cần kiểm thử khi ghép chuyển động.
- [30 địa điểm trước khi sửa](./skill3d/P3-first.jpg) · [Kiểm tra lại góc máy và nội thất](./skill3d/P3.jpg)

## P4 · Đạo cụ và phương tiện

- 100 đạo cụ trong 8 nhóm và 8 phương tiện. Lần đầu 7,6/10, chỉ 96 hình khác nhau. Điều khiển, đèn ngủ, cốc và nhiều vật dụng khác còn dùng hình thẻ. Đã vẽ lại hình dáng, kiểm tra từng ô bằng so sánh pixel, kết quả 100/100 khác nhau.
- **9,1/10**. Nhận diện 1,8, độ đa dạng 1,9, màu và nét 1,9, trạng thái 1,8, phương tiện 1,7. Bảng QR là minh họa. Tỷ lệ khi cầm nắm sẽ được kiểm tra trong P6.
- [Bảng ban đầu](./skill3d/P4-sheet.jpg) · [100 đạo cụ](./skill3d/P4-final.jpg) · [Xe và trạng thái](./skill3d/P4.jpg)

## P5 · Khớp và chuyển động

- 60 động tác. Chạy kiểm tra 61 mốc cho mỗi động tác, kiểm tra chân trụ ở 121 mốc trên bốn kiểu bước. Lần đầu 7,1/10 vì gối gập vào trong, chân bị mặt sàn che, tay vẫy mất sau đầu. Đổi hướng gập, điều chỉnh độ cao và vị trí tay, thêm ghế và tính vị trí chân trụ theo quãng đường di chuyển.
- **9,0/10**. Khớp 1,8, tiếp xúc 1,9, nhịp 1,8, độ rõ động tác 1,8, tư thế 1,7. Video thử 120 khung tại 30 fps, 120 khung khác nhau. Kiểm tra chân trụ theo tọa độ chân, chưa đo trượt chân từ pixel. Video là tập hợp động tác riêng lẻ.
- [Lần đầu](./skill3d/P5-first.jpg) · [Tư thế sau sửa](./skill3d/P5.jpg) · [Khung hình video](./skill3d/P5motion.jpg)

## P6 · Tương tác

- 20 chuỗi, kiểm tra 101 mốc trên mỗi chuỗi. Các lượt trao tiền, hàng và điện thoại có đúng một chủ sở hữu. Lần đầu 7,4/10 vì cằm che ly, màn hình tối, bàn che bàn phím. Lần hai 8,5/10. Đổi thứ tự lớp hình, đưa mặt bàn về cùng hệ tọa độ với đạo cụ và sửa điểm chạm môi.
- **9,0/10**. Nhận diện 1,9, điểm cầm 1,8, trạng thái 1,9, trao đồ 1,8, thứ tự lớp 1,6. Động tác lái và ngồi xe đang dùng tư thế minh họa tại chỗ. Cần kiểm tra thêm với góc máy khác.
- [Lần đầu](./skill3d/P6-first.jpg) · [Trao đồ và quét QR](./skill3d/P6-contact.jpg) · [Tương tác sau sửa](./skill3d/P6.jpg)

## P7 · Camera

- 15 góc và 10 chế độ máy. Hành động có thể trải qua nhiều góc bằng cách chia đoạn tiến trình. Lần đầu 8,2/10. Góc qua vai cắt nhân vật, tay che chữ và bảng QR nằm ngoài khung. Sửa vị trí máy, tay và bảng, rồi kiểm tra lại cùng hành động quét.
- **9,1/10**. Bố cục 1,9, điểm nhìn 1,8, hành động 1,8, đọc nội dung 1,9, độ liên tục 1,7. Chế độ focus hiện giảm độ sáng nền, chưa có hiệu ứng chuyển nét quang học.
- [Góc ban đầu](./skill3d/P7-first.jpg) · [Góc cận và qua vai](./skill3d/P7-cameras.jpg) · [Quét mã](./skill3d/P7.jpg)

## P8 · Kho trên web

- Vite ban đầu lỗi import Three.js từ web. Chuyển renderer về module Remotion, tải trang kho khi mở. Đã thử trên Chrome với API và SQLite riêng, chọn quét QR, yêu thích và chạy thử.
- **9,1/10**. Điều hướng 1,9, xem trước 1,9, tìm kiếm 1,8, bố cục 1,8, quản lý 1,7. Gói JSON trao đổi danh sách tài nguyên theo phiên bản, tài nguyên đồ họa nằm trong bộ dựng. Lịch sử dùng theo dự án được nối vào luồng sản xuất.
- [Kho 3D](./skill3d/P8.jpg) · [Chạy thử](./skill3d/P8-run.jpg)

## P9 · Phân tích nội dung

- Máy chưa có Ollama. Dùng từ điển tiếng Việt, nhận diện cụm dài trước, nối địa điểm và tư thế qua các câu. Lần đầu 7,7/10, bỏ sót hành động thứ hai và quá nhiều nét mặt căng thẳng. Sửa tách câu, ưu tiên cụm động tác, kiểm tra câu ghép và thay đổi biểu cảm.
- **9,0/10** trên nhóm kịch bản thử. Địa điểm 1,9, đối tượng 1,8, hành động 1,8, cảm xúc 1,8, liên tục 1,7. Bốn kiểm thử Python đạt. Giới hạn là từ điển hữu hạn, câu mơ hồ có thể dùng động tác giải thích. Bộ phân tích không có khả năng hiểu nội dung như LLM.
- [Lần đầu](./skill3d/P9-first.jpg) · [Câu ghép và sự liên tục](./skill3d/P9.jpg)

## P10 · Dựng theo kịch bản

- Video QR dài 5 giây, 4 cảnh, 6 góc, 150 khung, H.264/AAC 1080 × 1920, 30 fps. Lần đầu mất 109,8 giây. QA kỹ thuật đạt nhưng hình ví trống lại hiện tiền. Điểm 7,9/10. Bổ sung trạng thái ví trống, dời phụ đề, giữ 4 đoạn giọng đọc.
- **9,0/10** sau sửa. Nội dung 1,9, diễn xuất 1,8, góc máy 1,8, phụ đề 1,7, chất lượng đầu ra 1,8. Dựng lại mất 117,3 giây, trong đó hình 104,6 giây. Cần tối ưu thời gian khi đổi một cảnh. Phụ đề vẫn sát giày ở vài khung.
- [Trước](./skill3d/P10-first.jpg) · [Sau](./skill3d/P10.jpg)

## P11 · Cache và hiệu năng

- Bản đầu tái dựng toàn bộ hình khi sửa một cảnh. Thử cache theo cảnh và kiểm tra SHA-256, thời lượng, mã nguồn, thời điểm bắt đầu và dữ liệu khẩu hình trước khi dùng lại. Khi bản xuất khớp chữ ký và đã qua QA, dùng lại MP4 đã kiểm tra.
- Dựng hình mới với giọng có sẵn 100,2 giây. Sửa ánh sáng 1/4 cảnh mất 73,1 giây, dùng lại 3 cảnh. Ghép lại từ cache đủ 4 cảnh mất 7 giây. Dùng lại MP4 mất 0,33 giây. Mục tiêu sửa một cảnh trong 5–20 giây chưa đạt. Chi phí khởi động Remotion và ghép hình còn cao.
- **9,0/10 về độ đúng của hình và cache**. Liên tục 1,9, trạng thái 1,9, âm thanh 1,9, khung hình 1,8, độ ổn định hình 1,5. Hiệu năng được ghi riêng theo số đo ở trên.
- [Video sau thay đổi một cảnh](./skill3d/P11.jpg)

## P12 · Kiểm tra trước và sau render

- Kiểm tra mã nhân vật, bối cảnh, ánh sáng, camera, diễn xuất, trạng thái ly, số người tham gia, thời lượng và tiến trình giữa hai góc. FFprobe và quality_check kiểm tra MP4. Trường hợp thử mới gồm thư viện, văn phòng, mở laptop, gõ phím và phản ứng với số dư.
- Lần đầu 8,0/10 vì mở laptop và gõ phím trùng hình. Thêm góc mở màn hình và tay nâng nắp. Kiểm tra lại 10/10 ảnh phân biệt.
- **9,1/10**. Bối cảnh 1,8, nhân vật 1,8, hành động 1,8, bố cục 1,8, phân biệt trạng thái 1,9. Kiểm tra tự động mới bao phủ cấu trúc, một số trạng thái và lỗi kỹ thuật. Đánh giá mỹ thuật vẫn cần xem hình.
- [10 cảnh kiểm thử](./skill3d/P12.jpg)

## P13 · Web và đóng gói

- Trên Chrome, chọn 3D đa chủ đề, tạo storyboard, đổi bối cảnh và lưu. Đã sửa công cụ ảnh 2D xuất hiện dưới cảnh 3D, bố trí lại thẻ skill và tách module renderer khi tải trang. Chạy tự động câu chuyện Cô Mai vào thư viện, vẫy tay và bắt tay bạn. Đã kiểm tra trang duyệt xem được MP4.
- Lần đầu 8,0/10. Video 80 khung, 2,67 giây, thời gian dựng 194,8 giây khi chạy song song bộ test. Động tác bắt tay quá ngắn. Tăng thời gian tối thiểu, kéo dài khoảng chạm và ghi khoảng nghỉ vào timeline. QA bắt khoảng lặng 0,74 giây ở lần dựng thứ hai. Sau khi sửa metadata thời lượng, dùng lại hình và ghép trong 5,7 giây.
- **9,0/10**. Duyệt và sửa 1,9, nhận diện 1,8, chuyển động 1,7, nội dung 1,8, âm thanh và phụ đề 1,8. Bản cuối 116 khung, 3,87 giây, H.264/AAC, 1080 × 1920, 30 fps, quality_check đạt. Skill nằm tại `.agent/skills/que-multi-topic/SKILL.md`.
- [Chọn skill](./skill3d/P13-create.jpg) · [Duyệt cảnh](./skill3d/P13-edit.jpg) · [Dựng trên web](./skill3d/P13-render.jpg) · [Trang duyệt](./skill3d/P13-review.jpg) · [Khung hình bản cuối](./skill3d/P13-final.jpg)

## Phạm vi kiểm chứng

Mỗi điểm ở trên chỉ áp dụng cho bộ ảnh và video đã xem. Các mục tiêu mở rộng còn thiếu gồm mô hình ngôn ngữ local, chuyển nét quang học, kho biến thể ngoại hình độc lập, kiểm tra va chạm từ pixel và kiểm thử mọi tổ hợp hình ảnh. Bản này dùng quy tắc tiếng Việt và đối chiếu tài nguyên theo mã. Gói xuất từ kho là danh sách tham chiếu theo phiên bản. Đã thử video QR và thư viện, các kịch bản còn lại mới kiểm tra bằng ảnh. Chưa có số liệu người xem hoặc nghiệm thu thương mại. Chi phí API 0đ.

## Xác minh

- Toàn bộ unittest với PYTHONUTF8=1 và PYTHONIOENCODING=utf-8 chạy 333 test, 330 đạt, 3 bỏ qua. Lần chạy mặc định gặp lỗi cp1258 trên Windows. Bảy test riêng của skill đạt trên bản sao mã nguồn. TypeScript của web và Remotion, Vite build và kiểm tra danh mục đều đạt.
- Đã thử hai video có giọng nói local và kiểm tra ảnh ở từng phase. Bản demo thư viện là bản thử từ web được dựng lại bằng CLI sau khi chỉnh thời lượng. Không đăng YouTube.

- Kiểm tra bổ sung phát hiện lịch sử sử dụng tài nguyên chưa được commit trong SQLite. Đã sửa và chạy lại 8/8 test của skill, bao gồm đọc lại dữ liệu sau khi đóng kết nối.

## Tối ưu tốc độ dựng 3D trên web với Bẫy Freeship

Dùng nguyên 8 câu thoại của **Bẫy Freeship – Tưởng lời hóa ra lỗ nặng!** trong Studio local, chọn 3D đa chủ đề và Tự động A. Mỗi lượt tạo dùng dự án mới trong cơ sở dữ liệu thử nghiệm riêng. Chi phí API 0đ. Dựng qua Chrome, Three.js và FFmpeg trên máy. Phép đo tách riêng thời gian tạo mới và thời gian sửa một cảnh đã có cache.

### Thời gian thực tế

Đồng hồ trình duyệt bắt đầu lúc bấm **Dựng video 3D** hoặc **Lưu và dựng lại**. Dừng khi trang Duyệt video hiện QA kỹ thuật đạt và trình phát đọc được thời lượng MP4. Thời gian nhập kịch bản và chọn ánh sáng nằm ngoài phép đo.

| Lượt | Web (giây) | Xử lý giọng và chuẩn bị (giây) | Dựng hình (giây) | Ghép (giây) | QA (giây) | Khung |
|---|---:|---:|---:|---:|---:|---:|
| Tạo mới trước tối ưu | 651,05 | 213,85 | 410,85 | 12,79 | 3,90 | 838 |
| Tạo mới sau tối ưu lần 1 | 123,37 | 50,66 | 68,86 | 0,72 | 1,17 | 810 |
| Tạo mới bản kiểm chứng | 112,57 | 43,96 | 64,68 | 0,76 | 1,28 | 818 |
| Đổi ánh sáng cảnh 5 từ ban ngày sang hoàng hôn | 14,66 | 1,11 | 10,31 | 0,71 | 1,05 | 818 |

Tạo mới giảm **538,48 giây (82,7%)** trong hai lượt đo đầu và cuối. Thời gian dựng hình tính theo khung giảm từ 490 xuống 79 ms, tương đương 6,2 lần. Thời lượng thay đổi từ 27,93 xuống 27,27 giây do tạo lại giọng. Tải máy và thời gian tổng hợp giọng cũng khác nhau giữa các lượt, nên mức giảm tổng thời gian chỉ phản ánh phép đo này. Lượt tạo thử trung gian mất 117,70 giây và sửa mất 14,39 giây. Sau khi phát hiện máy chủ còn giữ bộ phân tích cũ, đã khởi động lại và đo lại cả hai thao tác. Chưa có phép đo sửa cảnh 5 bằng bộ dựng cũ trên cùng video.

### Thay đổi và kiểm chứng

- Dùng chung bộ điều khiển khung hình giữa Remotion và Three.js. Chrome gửi từng khung JPEG cho FFmpeg. Mỗi cảnh được mã hóa H.264 riêng với phụ đề, sau đó ghép bằng sao chép luồng hình. Khi bộ dựng nhanh gặp lỗi, hệ thống dùng đường dựng Remotion.
- Tái sử dụng bối cảnh khi các thuộc tính dựng nền giống nhau. Cache cảnh kiểm tra nội dung, vị trí trên timeline, phụ đề, phiên bản mã dựng và tính toàn vẹn tệp. Âm thanh dùng lại khi nguồn trùng khớp. Bỏ bước tính đường biên độ giọng khi nhân vật không cần khớp miệng.
- Nút **Lưu và dựng lại** gửi yêu cầu dựng sau khi lưu thành công. Với sửa ánh sáng cảnh 5, hệ thống dùng lại 7/8 cảnh và cả 8 đoạn giọng. So sánh ảnh giải mã từng khung xác nhận **90/90 khung cảnh 5 thay đổi, 728/728 khung ở 7 cảnh khác giống hệt**. Đổi lời thoại có thể làm lệch mốc thời gian và cần dựng thêm các cảnh phía sau.
- Lần đầu có 6 cảnh lặp động tác giải thích, điện thoại hiện “Tin mới” và thiếu phép tính. Bản thử đầu tiên lặp hai giá trên mọi bảng, phụ đề chạm giày và có nét tay thừa lúc cầm điện thoại. Đã chỉnh khung hình, điểm tiếp xúc tay, đạo cụ và nội dung bảng theo từng câu. Bộ đọc số xử lý cả “trăm nghìn” và “hai trăm nghìn”, xác định phí theo cụm từ chỉ vận chuyển và bỏ qua trường hợp số liệu mâu thuẫn. Kiểm tra lại kịch bản gốc cho đúng 8 loại bảng sau khi sửa bộ đọc số.
- Cả hai bản cuối đều qua kiểm tra kỹ thuật của Studio. FFprobe xác nhận H.264 1080 × 1920, 30 fps, 818 khung, AAC. Hai luồng cùng dài 27,266667 giây. Âm lượng tích hợp −14 LUFS, đỉnh thực −1,3 dBTP.

### Chấm từng cảnh

Đánh giá trực quan 24 khung mỗi bản, lấy ở 15%, 50% và 85% thời lượng từng cảnh. Mỗi mục tối đa 2 điểm. Tổng từ 9/10 đạt yêu cầu cho bản mẫu. Đây là điểm quan sát của người kiểm tra, tách biệt với QA kỹ thuật. Các cột điểm áp dụng cho bản sau sửa. Cảnh 5 giữ nguyên điểm khi chuyển sang hoàng hôn.

| Cảnh | Nội dung | Động tác | Biểu cảm | Bố cục | Phụ đề | Tổng | Quan sát |
|---|---:|---:|---:|---:|---:|---:|---|
| 1 | 2 | 1,5 | 2 | 1,5 | 2 | **9,0** | Hai mức giá rõ, vẻ phân vân hợp lý. Động tác nhún vai còn ngắn, góc máy cố định. |
| 2 | 2 | 1,5 | 2 | 1,5 | 2 | **9,0** | Tay đưa điện thoại lên, bảng phí 0đ dễ đọc. Màn hình điện thoại nhỏ, khó đọc chữ trên máy. |
| 3 | 2 | 1,5 | 2 | 1,5 | 2 | **9,0** | Hai tay ôm đầu, mắt mở lớn. Hình 0đ nổi bật, tư thế vẫn gần cảnh 6. |
| 4 | 2 | 2 | 2 | 1,5 | 2 | **9,5** | Nhìn xuống ví, nâng ví đúng nhịp, nét mặt tiếc tiền. Ví còn nhỏ trong khung. |
| 5 | 2 | 1,5 | 2 | 1,5 | 2 | **9,0** | Giơ ngón cái khi thấy ưu đãi. Ánh hoàng hôn dễ phân biệt, nhịp tay ngắn và nền giữ nguyên bố cục. |
| 6 | 2 | 1,5 | 2 | 2 | 2 | **9,5** | Phép trừ 100.000đ − 15.000đ hiện rõ, kết quả đỏ 85.000đ. Phản ứng giật mình còn giống cảnh 3. |
| 7 | 2 | 1,5 | 2 | 1,5 | 2 | **9,0** | Bảng xanh nêu số tiền tiết kiệm. Tay chỉ ngang, chưa hướng thẳng vào kết quả phía trên. |
| 8 | 2 | 1,5 | 2 | 1,5 | 2 | **9,0** | Câu hỏi cuối và động tác nhìn ví khớp lời thoại. Cử chỉ và góc quay lặp cảnh 4. |

**Trung bình 9,13/10.** Nhân vật và phụ đề tách rõ trong các khung đã xem. Điểm yếu chính là góc quay chính diện lặp lại. Kết quả trên áp dụng cho video này và thao tác sửa ánh sáng. Tiêu đề tự sinh trên web còn dài 91 ký tự, cần duyệt riêng khi phát hành. Chưa đo hiệu quả giữ chân người xem.

[Trước tối ưu](./skill3d/freeship-before.jpg) · [Bản thử đầu](./skill3d/freeship-v1.jpg) · [Tạo mới](./skill3d/freeship-final.jpg) · [Sau sửa cảnh 5](./skill3d/freeship-edited.jpg) · [Web sau tạo](./skill3d/freeship-web-create.jpg) · [Web sau sửa](./skill3d/freeship-web-edit.jpg)

Các ảnh ghép đọc từ trái sang phải, mỗi nhóm ba ảnh là một cảnh, mỗi hàng gồm hai cảnh.

### Kiểm thử mã nguồn

- 10/10 bài kiểm thử của skill 3D đạt. TypeScript web và Remotion, Vite build và kiểm tra danh mục tài nguyên đều đạt.
- Thư mục làm việc hiện tại chạy 338 bài, 328 đạt, 3 bỏ qua, 7 lỗi do bước đọc chữ ký tệp âm thanh mở đường dẫn MP3 giả trong các bài kiểm thử. 22 bài thuộc ba nhóm âm thanh, dựng cảnh và phụ đề chạy thành công trên bản Git gốc.
- Bản tách riêng gồm commit 40e3aeb và các thay đổi 3D chạy 307 bài, 299 đạt, 3 bỏ qua, 5 lỗi. Chạy lại 5 bài trên 40e3aeb trong cùng môi trường cho kết quả giống hệt. Các lỗi gồm kiểm tra ngưỡng phát hành của video giả lập (82/100 so với 85/100), độ dài khoảng lặng cuối, thiếu Remotion CLI trong thư mục tách riêng và hai kiểm tra nhân vật stickman. Bản web thực tế dùng bộ công cụ cài trên máy. Hai bộ kiểm thử có số lượng khác nhau do thư mục làm việc còn các thay đổi ngoài phần 3D.
