# Kịch bản UTF-8

Mở danh mục ở /api/history/sample hoặc mục Nguồn trên web. Dùng mã có trong kho. Mỗi dòng một cảnh, ngăn bằng dấu |. Mỗi hồi bắt đầu bằng #, tên riêng biệt. Trái gồm nền, ánh sáng, 1–6 vai, tùy chọn shot= move= prop= note= rồi hành động và mã nguồn. Phải là lời sạch không quá 80 tiếng. Không dùng mã nguồn của Lệ Chi Viên cho đề tài khác. Khai báo nguồn dưới dạng đối tượng JSON, khóa là mã, giá trị ghi tác giả, trang và URL. Q cho bình luận, G/C cho giai thoại. A và B có nhãn dựng riêng cho sử liệu và bảo tàng. Không đưa lời dẫn kỹ thuật vào giọng.

# Một bức thư
study candle host shot=single move=push think Q|Nếu một lá thư không đề tên, anh em sẽ tìm người viết bằng cách nào?
court day trai guard prop=Thư give Q|Mình thử hình dung một người chuyển thư vừa đến trước cửa công đường.
road day guard prop=Thư hold Q|Bây giờ lá thư đã ở trong tay người nhận.

Chạy python đường_dẫn/check.py kịch_bản.txt nguồn.json timeline.json từ thư mục TuanMeoStudio. Bản nháp chưa có thời gian. Bản dựng lấy start_frame và end_frame theo giọng thực ở 30 fps. Kiểm tra các mốc bằng timeline.json và subtitles.srt. Sửa đúng dòng rồi dựng lại cùng tiêu đề để tận dụng cache. Không sửa tay trong .build_tmp.

## Tập mới và tài nguyên

Trên web dùng mục Tập mới để nhận khung 6 phần theo thể loại. Đây là mẫu biên tập tại máy. Người viết cần chọn nhân vật, điền nguồn và kiểm tra lời. Mã tên riêng như Sứ_giả:3:7 giữ nguyên giữa các cảnh. Số thứ nhất từ 1–20 chỉ màu và kiểu áo. Số thứ hai từ 1–25 gồm nhóm học giả, tóc búi, cao tuổi, lính và vua, mỗi nhóm có năm kiểu trang trí. Chỉ chọn mẫu hợp bối cảnh, tránh dùng trang phục minh họa làm tài liệu xác thực.

Thẻ đặc tả có cú pháp riêng, bỏ vai và dùng động tác look. Ví dụ
```
# Ba mốc
paper day insert=timeline note=Đến_thăm~Rời_đi~Lâm_bệnh move=cut look Q|Đây mới chỉ là thứ tự xảy ra các việc.
library day insert=book note=Toàn_thư~Cương_mục move=cut look Q|Thử đặt hai cuốn cạnh nhau.
river night insert=landscape note=Bến_sông move=push look Q|Hãy trở lại bên sông.
```

Các dạng khác gồm scroll, links, family, files, map, battle và cup. Tối đa bốn nhóm cách nhau bằng dấu ngã. Với sơ đồ địa lý, chỉ dùng để minh họa hướng và thứ tự. Nếu cần địa hình thật phải dùng bản đồ có nguồn và kiểm tra thủ công.

Xem [mẫu tập](episode.md) và [mẫu nguồn](sources.json). Kiểm tra diễn biến theo thứ tự đọc. Độ dài xem thử được làm tròn lên đến hết câu của cảnh. Nếu thời lượng giọng nằm ngoài khoảng xử lý, thêm hoặc bớt nội dung có căn cứ thay vì lặp lời.

