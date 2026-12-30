# AI Director và phân tích video tham khảo

## Phép đo và điều kiện

Chạy local, chi phí API 0đ. Mỗi cổng kiểm tra dùng thang 10 điểm, chỉ tính các tiêu chí có bằng chứng. Điểm kiểm thử chức năng và điểm hình ảnh được ghi riêng. Dữ liệu đầu vào là kịch bản mới về chiếc ví trống, 11 cảnh sau khi tách lời thoại. Đối chứng dùng stage_project và render_cafe, tạo mới giọng VieNeu. Tổng 141,42 giây, trong đó giọng và chuẩn bị 67,34 giây, dựng hình 72,14 giây, ghép 0,69 giây, QA 1,14 giây. Token API 0.

## A0–A5

| Phase | Kiểm chứng | Kết quả |
|---|---|---|
| A0 | Gemini giả lập, kiểm tra tên dự án, bước, model, 5 số đếm, trả JSON và bỏ qua phản hồi thiếu metadata | 10/10 |
| A1 | Đọc đúng 3 dòng chứa điểm ghi số liệu, lưu nguyên bản để tra cứu | 10/10 cho truy vấn này |
| A2 | Đo văn bản QA trên 11 cảnh, 2 lượt, giữ nội dung trường có giá trị | 10/10 |
| A3 | Kết quả đạt được dùng lại với cùng ảnh, prompt, schema và danh sách model | 10/10 |
| A4 | Đổi lời một cảnh, thêm đúng 1 lượt, kiểm tra lại cảnh gốc dùng cache | 10/10 |
| A5 | Đọc số liệu từ SQLite, đối chiếu dự án, model, bước, lượt, 5 số đếm và tổng | 10/10 trên API |

Tokenizer o200k_base local đo văn bản. Truy vấn mã nguồn trên một tệp giảm 5.845 xuống 38 token khi lọc đúng ba dòng. Với 22 lượt QA giả lập, dữ liệu văn bản giảm từ 8.042 xuống 7.534 token khi bỏ trường trống và nén JSON. Cache giảm xuống 3.767 token và 11 lượt gọi, tiết kiệm 53,2% trong tình huống lặp. Ảnh thử là ảnh màu đơn, mô hình trả kết quả giả lập. Thời gian xử lý local 0,139 / 0,086 / 0,299 giây. Chi phí đọc và ghi cache tăng trong phép thử này. Thống kê Gemini thực tế lấy từ usageMetadata trên mỗi phản hồi có dữ liệu. Số cache nằm trong đầu vào, tổng lấy từ nhà cung cấp. Bảng nằm trong Kho tài nguyên 3D.

## Video tham khảo

[Why Perfect Railroads Don't Work](https://www.youtube.com/shorts/7xS87iActkU) của @RicksClips3000. Quan sát trực tiếp trên YouTube ở ba vị trí thanh tua. 1% là người thợ cúi sát đường ray, dụng cụ ở tiền cảnh, đoàn tàu phía sau. 10% chuyển sang toàn cảnh nhìn xuống hẻm núi, người và kết cấu cầu rất nhỏ. 24% là nhân vật quản lý đứng toàn thân với gậy, nét mặt cau có, đường ray dẫn mắt về điểm tụ. Nền có chiều sâu và tương phản mạnh với nhân vật nét đơn giản. Chữ nhấn ở dưới và phụ đề của trình phát phía trên. Ba mẫu cho phép nhận xét bố cục và vai trò từng hình, chưa xác định được số lần cắt, thời lượng shot hay quỹ đạo máy toàn clip. Hồ sơ thử dùng hành động mở đầu, giới thiệu không gian và phản ứng sau hành động. Thời lượng shot 1,65 giây là tham số thử nghiệm của Studio.

## B0–B10 | Phân tích và lưu phong cách

Phép thử dùng bản đối chứng của Studio có timeline biết trước. Với video tham khảo trên YouTube, chỉ lưu nhận định quan sát trực tiếp. Để đo chính xác từng cut của clip đó cần MP4 do người dùng cung cấp. Cơ chế phân tích dựa trên cách làm của [Reav](https://github.com/kunchenguid/reav) và quy tắc thu gọn dữ liệu của [Caveman](https://github.com/JuliusBrussee/caveman). Mã chạy độc lập trong Studio.

| Phase | Kiểm tra thực tế | Kết quả |
|---|---|---|
| B0 | Máy 16 GB RAM, Python 3.14, FFmpeg và FFprobe, OpenCV thử trong thư mục riêng | Đủ cho phép đo local |
| B1 | Đọc MP4, phát hiện audio, từ chối tệp giả, lưu theo SHA-256 và phiên bản, nhập lại | 4,21 giây lần đầu, 0,085 giây lần hai |
| B2 | 15 điểm cắt thật, sai số cho phép 0,11 giây, phát hiện đúng 14, báo nhầm 1 | F1 9,33/10 |
| B3 | Phân loại bằng nhãn người xem và góc máy từ storyboard Studio | Chưa có kiểm chứng ShotTransformer |
| B4 | Dịch ảnh thử 2 px, sai số dưới 0,25 px, đo cả chuyển động cục bộ trên clip thật | Đạt phép thử OpenCV |
| B5 | Gắn nhãn Nam, ví, hành động mở ví rồi đọc lại từ SQLite | Đạt lưu và truy xuất, cần người gắn nhãn |
| B6 | Đo độ sáng, tương phản và màu trung bình, ghi chú vị trí quầy | Đạt đo màu, cần người xác nhận bối cảnh |
| B7 | Phân tích RMS và 9 đỉnh âm lượng, đo cạnh vùng dưới và lưu phụ đề | Chưa nhận dạng tự động lời nói và chữ |
| B8 | Tổng hợp nhịp shot, nhãn toàn cảnh và phản ứng, ghi ý đồ đạo diễn | Đạt kiểm tra quy tắc |
| B9 | Tải lại cùng video sau khi đánh dấu, giữ đủ ghi chú và hồ sơ | Đạt |
| B10 | Mở Kho tài nguyên 3D → Viral Video Lab, xem 16 shot, kiểm tra lựa chọn phong cách ở Tạo video mới | Đạt trên web local |

Tách shot theo mẫu 12 Hz, phân tích độ lệch sáng có loại vùng dưới. Ngưỡng đầu phát hiện 11/15 cut. Ngưỡng theo lân cận cải thiện kết quả, vẫn có thể nhầm chuyển động mạnh với cut. Mỗi shot có ba ảnh. Dịch hình là chuyển động tổng thể trong ảnh, có thể do chủ thể hoặc máy quay. Khi thiếu OpenCV vẫn có số đo chênh lệch ảnh. [ShotTransformer](https://github.com/litchiar/ShotTransformer) cần ba bộ trọng số tổng cộng khoảng 2,68 GB và môi trường PyTorch. Chưa cài trọng số, chưa chấm độ chính xác mô hình trên hoạt hình.

## C0–C9 | Video mới về chiếc ví

| Phase | Dữ liệu kiểm chứng |
|---|---|
| C0 | Chọn hồ sơ lưu hoặc Hành động và phản ứng. Tạo thử hai dự án qua API với hai lựa chọn. |
| C1 | Kiểm tra 22 shot từ 11 cảnh thử dài 2,5 giây, giữ đồng hồ hành động xuyên qua điểm cắt. |
| C2 | Chọn cận điện thoại, góc giới thiệu quán, góc chéo, phản ứng và cận mặt. Kiểm tra góc cấm khi thiếu đạo cụ. |
| C3 | Hai địa điểm, quán cà phê và quầy thanh toán, chuyển khi đến lúc trả tiền. |
| C4 | Diễn xuất đi bộ, ngồi, uống, mở ví, nhìn số dư, giật mình và cười. |
| C5 | Kiểm tra vùng tay cầm ly, ví và điện thoại. Chỉnh nét tay chồng và thêm hóa đơn. |
| C6 | Kiểm tra đủ số khung hình, actor, vị trí chuyển động và các góc hợp lệ. |
| C7 | WebGL và thanh tiến trình. Trước khi dựng, API dự kiến hai góc 14 và 3 cho câu thử 9 từ. Sau khi dựng, dùng thông tin shot thực tế. |
| C8 | Đổi shot 2 từ phản ứng sang cận mặt. Cache 16/17 shot, thay đổi đúng 29 khung từ 38 đến 66, 507 khung khác giống hệt. |
| C9 | Dựng video nguyên bản cùng lời thoại đối chứng rồi sửa riêng câu lặp ở cảnh 10. |

| Đo ở máy local | Tổng giây | Giọng và chuẩn bị | Hình | Ghép | QA |
|---|---:|---:|---:|---:|---:|
| Đối chứng, tạo mới | 141,42 | 67,34 | 72,14 | 0,69 | 1,14 |
| Director, tạo mới | 131,11 | 49,22 | 79,26 | 0,85 | 1,38 |
| Dựng lại sau sửa bố cục, dùng giọng đã có | 91,76 | 1,35 | 83,85 | 0,90 | 5,62 |
| Sửa một góc máy | 16,51 | 1,36 | 10,22 | 0,80 | 4,10 |
| Thay câu thoại cảnh 10 | 35,01 | 10,31 | 17,47 | 0,87 | 6,31 |

Lượt tạo mới giảm 7,3% tổng thời gian. Dựng hình tăng 9,9%. Khác biệt chủ yếu do lượt tạo giọng nhanh hơn. Phép đo cuối có thêm bước phân tích MP4. Khi sửa thời lượng lời thoại, cảnh sau có thể phải dựng lại vì mốc thời gian thay đổi. Cả hai lượt tạo dùng 0 token API.

## D0–D7 | QA và phản hồi

| Phase | Kết quả |
|---|---|
| D0 | Kiểm tra kỹ thuật, nội dung, bố cục, chuyển động, nhịp kể. Điểm chất lượng do người xem ảnh đánh giá. |
| D1 | Chặn góc điện thoại khi thiếu hành động phù hợp. Kiểm tra độ dài shot và khớp timeline. |
| D2 | Phát hiện hình ít thay đổi ở 15,42 giây. Điều chỉnh góc và máy tiến gần. Kiểm tra lại mẫu hình và âm thanh. |
| D3 | Bản cuối có 18 shot, 7 góc, không còn cảnh báo lặp ba góc liên tiếp hoặc đứng hình. |
| D4 | Trung vị 0,98 giây so với tham số 1,65 giây. Nhịp nhanh do các câu ngắn và số lần đổi góc. Chưa đủ dữ liệu để tính độ tương đồng toàn clip Rick Clips. |
| D5 | Tự đổi góc thứ ba nếu trùng hai góc trước, giữ góc do người dùng khóa. Sửa câu thoại, bố cục và hóa đơn qua kiểm tra thủ công. |
| D6 | Bổ sung mã phong cách vào snapshot retention của video đã phát hành. Chưa có dữ liệu người xem của mẫu mới. |
| D7 | Thử giả lập 3 video cùng phong cách, mỗi video ≥100 lượt xem và mức giảm trung vị ≥20 điểm % ở 3 giây đầu. Giảm tham số thời lượng shot 10%, bật góc phản ứng. Loại dữ liệu ước tính và mẫu khác phong cách. Chưa kiểm chứng tác động lên lượt xem. |

### Bản cuối

Bản dựng lại sau khi thêm hóa đơn mất 115,00 giây với giọng đã có. Thay đổi mã renderer làm cache hình hết hiệu lực. FFprobe xác nhận H.264 1080 × 1920, 30 fps, 551 khung, AAC, dài 18,366667 giây. Âm lượng −14,1 LUFS, đỉnh −1,3 dBTP. QA kỹ thuật passed, danh sách lỗi trống. Bộ dò phát hiện đủ 17 điểm cắt có trong timeline và thêm 2 điểm nhầm, F1 9,44/10. Đây là độ chính xác phát hiện cut trên mẫu này.

Điểm quan sát bản cuối theo 5 tiêu chí, mỗi mục 2 điểm. Nội dung 1,8 vì đoạn tiết kiệm cần lời thoại để giải thích. Bố cục 1,8 vì phụ đề tách khỏi chân nhưng một số cận cảnh còn sát tay. Diễn xuất 1,6 vì vai và thân ít chuyển động khi cười. Đạo cụ 1,7 vì hóa đơn rõ nhưng chuyển động chạm điện thoại còn đơn giản. Nhịp dựng 1,7 vì hình thay đổi rõ nhưng 3 lần dùng đặc tả điện thoại trong thời gian ngắn. **Tổng 8,6/10, dưới mục tiêu 9/10.** Mẫu chưa đủ để đánh giá chất lượng trên các chủ đề khác.

[Khung hóa đơn sau sửa](./skill3d/director-receipt.jpg) · [Ảnh 18 shot bản cuối](./skill3d/director-wallet.jpg)

### Trạng thái nghiệm thu

Đã chạy 343 bài unittest trong thư mục làm việc, 340 đạt và 3 bỏ qua. Sau thay đổi hóa đơn, chạy lại 6/6 bài Director Lab và 10/10 bài 3D, kiểm tra danh mục, TypeScript và Vite build. Các phép thử chức năng, đo token, độ chính xác tách shot và QA hình ảnh có phạm vi riêng. Các phase chưa có đủ bằng chứng 9/10 gồm B3, phần nhận dạng tự động ở B5–B7, D4 so sánh với toàn bộ clip gốc, D5 tự sửa theo lỗi pixel và D6–D7 trên dữ liệu thực. Những bước tiếp theo đã được chạy thử độc lập khi thiếu bằng chứng đầu vào. Chưa đạt điều kiện nghiệm thu toàn bộ A0–D7.
