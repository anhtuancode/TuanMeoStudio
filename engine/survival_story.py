"""Offline episode. Each line is a shot, with optional location, pose, prop, day, water and battery changes, companion."""
STORY = [
("Tin nhắn cuối cùng", """
Đúng 7 giờ tối, cả thành phố tắt lịm trong một giây. Ngoài đường, hàng trăm ánh đèn điện thoại đồng loạt bật sáng như một biển đom đóm.
living_room|sitting|phone|1|0|0|0|Mười giây sau, điện thoại tôi rung lên. Tin nhắn của Mai, em gái tôi, chỉ vỏn vẹn bốn chữ: Anh đừng xuống hầm.
Tôi bấm gọi lại ngay lập tức. Không đổ chuông. Mất sóng hoàn toàn.
living_room|standing|phone|1|0|-3|0|Tim tôi thắt lại. Đúng lúc đó, từ tầng dưới vọng lên ba tiếng đập cửa dồn dập. Cốc. Cốc. Cốc.
Hồi nhỏ, hai anh em vẫn gõ đúng ba nhịp như thế mỗi khi muốn gọi nhau mà không đánh thức mẹ.
Tôi lấy chìa khóa, lao ra hành lang. Thang máy chết đứng.
office_open|standing|phone|1|0|0|0|Ngay cầu thang thoát hiểm, Mai ngồi bệt xuống bậc, giày ướt sũng, thở không ra hơi.
office_open|standing|none|1|0|0|1|Anh ơi... dưới hầm nước đang tràn vào phòng máy, bác bảo vệ khóa cửa rồi!
Mai giữ tay tôi lại, chỉ vào tờ thông báo.
Bác đã đưa mọi người ra ngoài. Chúng tôi về nhà.
living_room|standing|phone|1|0|-2|1|Tôi kéo rèm nhìn sang bờ sông tối đen. Căn hộ ở tầng 14. Không điện. Không sóng. Trong bếp chỉ còn đúng 12 chai nước.
Lúc đó, tôi cứ nghĩ chuyện này chỉ kéo dài vài tiếng... Tôi không ngờ, mình sắp phải cầm cự suốt 30 ngày.
"""),
("Mười hai chai nước", """
kitchen|standing|none|1|0|0|1|Trong bếp, Mai đặt từng chai nước lên bàn. Tôi đếm lại hai lần, cả thảy mười hai chai.
Chúng tôi có một túi gạo, mấy gói bánh và một hộp cá mà tôi mua từ tháng trước.
Tôi nhìn chiếc tủ lạnh. Cả tuần qua, tôi đã nhét đầy thức ăn vào đó để khỏi phải đi chợ.
Mai lấy bút ghi giờ mất điện lên một mảnh giấy, rồi dán nó ngay cạnh tay nắm cửa.
Tôi hỏi sao phải ghi. Nó bảo lát nữa, khi đói, tôi sẽ quên mất mình đã chờ bao lâu.
kitchen|standing|book|1|0|0|1|Chúng tôi mở cuốn sổ cũ, chia đôi trang giấy. Một bên là những thứ có thể đếm được.
Bên còn lại là những thứ chưa biết. Điện bao giờ trở lại, nước còn chảy được mấy ngày.
Tôi viết thêm một câu hỏi. Nếu cần gọi người giúp, mình sẽ gọi bằng cách nào?
kitchen|standing|none|1|-1|0|1|Mai mở một chai nước, rót ra hai cốc. Tôi gạch một nét dưới con số mười hai.
Tôi cất số chai còn lại vào tủ, tránh chỗ nắng chiếu. Mai đi kiểm tra từng vòi nước.
Từ phòng tắm, con bé gọi tôi. Dòng nước lúc mạnh lúc yếu, kêu ùng ục trong đường ống.
Tôi lấy chậu sạch hứng nước dùng để rửa. Mai kê một cái xô bên cạnh, phòng khi cần.
living_room|sitting|phone|1|0|-5|1|Tối hôm ấy, chúng tôi nghe bản tin trên chiếc điện thoại còn sóng. Trạm bơm phía bắc đã ngừng hoạt động.
Người phát thanh đang đọc tên các khu phố thì tiếng nói đột nhiên đứt quãng. Đến tên phố tôi, chỉ còn tiếng rè.
Tôi nhấn nút nghe lại. Mai lắc đầu, chỉ vào vạch pin nhỏ xíu ngay góc màn hình.
Chúng tôi ngồi cạnh cửa sổ, chờ một đốm sáng từ bên kia sông. Đêm ấy, chẳng có đốm nào.
"""),
("Vòi nước im lặng", """
kitchen|standing|none|2|-2|0|1|Sáng ngày thứ hai, tôi thức dậy vì tiếng Mai xoay vòi nước. Chúng tôi đã dùng thêm hai chai.
Tôi ghé tai sát đường ống. Đằng sau lớp gạch men, tôi chỉ nghe tiếng người nói chuyện ở tầng dưới.
Mai thử mở một vòi khác. Một giọt nước rơi xuống đáy chậu, rồi cả căn bếp lại im lặng.
Tôi nhớ căn hộ này ở tầng mười bốn. Bình thường, máy bơm phải đẩy nước lên tận bể trên mái.
Một khi bể cạn, những căn hộ trên cao sẽ mất nước trước. Tôi tự hỏi còn ai biết chuyện này.
office_open|standing|book|2|0|0|1|Chúng tôi xuống tầng trệt. Bác bảo vệ đang kê một chiếc bàn dài sát cửa ra vào.
Trên bàn là danh sách cư dân. Bên cạnh mỗi căn hộ, bác ghi số người và những thứ họ cần.
Một bà cụ đứng trước chúng tôi, tay giữ chặt cái túi vải. Bà hỏi có ai biết đường đến trạm y tế.
Mai nhận ra bà ở tầng tám. Nó ghi địa chỉ của bà vào sổ rồi nhờ bác bảo vệ tìm người đi cùng.
Tôi nhìn danh sách. Có ba căn hộ chưa ai trả lời, trong đó có nhà ông Hải ở ngay cạnh chúng tôi.
living_room|standing|none|2|0|0|1|Khi trở lên, tôi gõ cửa nhà ông. Một tiếng ho khan vọng ra từ sau cánh cửa gỗ.
Ông Hải mở cửa, tay cầm chiếc radio cũ. Ông bảo đã nghe tin có xe chở nước đến trường học.
Tôi hỏi trường nào. Ông vặn nút, đưa chiếc radio sát tai, rồi bảo phải chờ bản tin tiếp theo.
living_room|sitting|phone|2|0|-8|1|Chúng tôi ghi giờ phát tin vào sổ. Tôi đặt báo thức, rồi tắt kết nối mạng để dành pin.
Lần đầu tiên từ khi mất điện, tôi có một việc cụ thể để làm vào sáng hôm sau.
"""),
("Đốm sáng bên kia sông", """
living_room|standing|phone|3|-2|-12|1|Ngày thứ ba, sau khi dùng thêm hai chai nước, tôi tỉnh giấc vì tiếng chuông báo thức.
Trên radio, người dẫn chương trình đọc chậm từng địa chỉ. Tên trường tiểu học cuối phố vang lên rõ ràng.
Tôi tưởng mình nghe nhầm. Mai mở sổ, chỉ cho tôi dòng chữ nó vừa ghi bằng bút chì.
Chuyến xe đầu tiên sẽ đến lúc trưa. Mỗi tòa nhà cần cử người mang theo danh sách cư dân.
office_open|standing|book|3|0|0|1|Bác bảo vệ giao cho tôi tờ danh sách. Mai ở lại cùng ông Hải để nghe các bản tin sau.
city_street|standing|book|3|0|0|0|Tôi đi qua con đường quen thuộc. Những tấm biển quảng cáo giờ chỉ còn là khung sắt trống.
Đến ngã tư, tôi thấy một hàng người đứng trước cổng trường. Một người đàn ông giơ tấm biển viết tay.
Trên đó ghi rằng xe bị chậm. Tôi nhìn đồng hồ, rồi nhìn những đám mây đen đang kéo tới.
city_street|standing|book|3|0|0|0|Trong sân trường, mọi người chuyển hàng ghế vào mái hiên. Tôi ngồi xuống cạnh một anh mặc áo mưa.
Anh kể rằng cây cầu qua sông đã bị phong tỏa. Đoàn xe phải đi vòng qua con đường phía nam.
Một người cha trong hàng xin nhường chỗ vì phải về chăm con nhỏ. Chúng tôi cùng ra bàn đăng ký ghi tên anh vào nhóm nhận tại nhà.
Tôi quay lại hàng chờ đến chiều. Khi tiếng động cơ cuối cùng cũng vang lên, mọi người cùng đứng dậy.
city_street|standing|none|3|6|0|0|Tôi nhận sáu chai cho nhà mình. Hai người hàng xóm giúp tôi khiêng nước về chung cư tầng mười bốn.
living_room|standing|phone|3|0|-5|1|Mai đón tôi ở cửa. Nó kéo tôi đến bên cửa sổ, chỉ về phía bờ sông đối diện.
Giữa dãy nhà tối đen, một đốm sáng nhấp nháy ba lần. Rồi im lặng. Rồi lại ba lần.
Tôi nghĩ đến tiếng gõ cửa của hai anh em. Mai hỏi liệu bên kia có ai đang cần giúp đỡ.
"""),
("Ba lần nhấp nháy", """
living_room|standing|phone|4|-2|-10|1|Ngày thứ tư, chúng tôi mở thêm hai chai nước. Tôi dành một buổi sáng để quan sát bờ sông.
Đốm sáng đã biến mất. Qua ống nhòm của ông Hải, tôi nhìn thấy một tòa nhà thấp bên cạnh bến phà.
Mai lấy bản đồ thành phố, trải lên sàn. Ở đúng vị trí đó có một trạm điều hành giao thông.
Tôi tự hỏi nếu đó là tín hiệu cầu cứu, vì sao nó chỉ xuất hiện khi trời tối.
office_open|standing|book|4|0|0|1|Bác bảo vệ dẫn chúng tôi lên tầng cao nhất. Từ cửa sổ cuối hành lang, có thể nhìn rõ cả bến phà.
Một chiếc xuồng nhỏ rời bờ, chạy chậm dọc theo mép nước. Trên xuồng, hai người mặc áo phản quang.
Tôi nhận ra màu áo của đội cứu hộ. Mai ghi lại vị trí chiếc xuồng và giờ chúng tôi nhìn thấy nó.
living_room|standing|phone|4|0|-15|1|Tối đến, đốm sáng xuất hiện lần nữa. Tôi bật camera, phóng to hết mức rồi quay một đoạn ngắn.
Trên màn hình, ánh sáng lúc hiện lúc mất. Tôi tua lại, cố tìm một quy luật trong khoảng tối.
Mai đặt chiếc điện thoại cạnh đồng hồ. Mỗi lần kim giây đi hết một vòng, ánh sáng lại xuất hiện.
Tôi chợt nhớ chiếc đèn báo ở bến phà. Mỗi lần có tàu cập bến, nó đều chớp theo nhịp đó.
Nhưng suốt bốn ngày qua, tôi chưa thấy chiếc phà nào chạy. Bến phà đang báo hiệu cho ai?
living_room|sitting|book|5|-2|0|1|Sáng hôm sau, chúng tôi dùng hai chai nữa. Ông Hải mang tới một tin mới từ chiếc radio.
Thành phố đang mở một tuyến vận chuyển qua sông. Chuyến đầu tiên sẽ đưa thuốc và máy phát điện sang đây.
Đốm sáng là tín hiệu dẫn đường. Tôi nhìn lại đoạn phim, lần đầu thấy ba nhịp chớp ấy thật dễ chịu.
"""),
("Chuyến phà đầu tiên", """
city_street|standing|none|6|-2|0|1|Ngày thứ sáu, chúng tôi dùng thêm hai chai rồi đi bộ đến bến phà cùng bác bảo vệ.
Từ xa, tôi thấy từng chiếc xe đẩy xếp hàng dưới mái che. Mỗi xe đều có tên một khu phố.
Mai nhận ra một cô y tá từng giúp bà cụ tầng tám. Cô đang kiểm tra danh sách thuốc.
Tôi hỏi liệu có thể giúp gì. Cô đưa cho tôi một cuộn băng dính và một cây bút.
office_open|standing|book|6|0|0|1|Chúng tôi ghi tên từng tòa nhà lên những thùng hàng, rồi xếp chúng theo thứ tự người đến nhận.
Có một thùng chỉ ghi tên đường. Tôi mở sổ đối chiếu, phát hiện hai tòa nhà cùng chung địa chỉ.
Nếu giao nhầm, người nhận sẽ phải đi bộ cả cây số để chuyển lại. Tôi gọi bác bảo vệ đến xác nhận.
city_street|standing|none|6|0|0|1|Chiếc phà cập bến giữa tiếng reo của đám đông. Tôi nhận ra ba nhịp sáng quen thuộc trên cột đèn.
Từ khoang dưới, người ta đẩy ra một máy phát điện nhỏ. Nó được đưa thẳng về trạm y tế.
clinic|standing|none|6|0|0|1|Tôi đứng ngoài cửa trạm, nghe động cơ khởi động. Một bóng đèn bật lên phía trên quầy tiếp nhận.
Mai nhìn tôi cười. Đây là lần đầu tiên chúng tôi thấy ánh sáng điện trong gần một tuần.
city_street|standing|none|6|6|0|1|Trên đường về, bác bảo vệ nhận thêm sáu chai nước cho nhà tôi từ điểm cấp phát mới.
Tôi hỏi bác có thấy nhẹ nhõm không. Bác gật đầu, rồi chỉ vào danh sách những người còn chờ.
Mỗi chuyến phà chỉ chở được một phần hàng. Ngày mai, chúng tôi sẽ phải quay lại từ sớm.
"""),
("Cuốn sổ của ông Hải", """
living_room|standing|book|7|-2|0|1|Ngày thứ bảy, sau khi dùng hai chai, tôi mang cuốn sổ xuống nhà ông Hải.
Ông đang vẽ một sơ đồ chung cư. Mỗi tầng có một ô vuông, bên cạnh là tên người phụ trách.
Tôi hỏi ông làm gì. Ông bảo hôm qua, có người đã đi hết mười bốn tầng chỉ để tìm một chiếc đèn.
Trong khi đó, ở tầng ba có một gia đình sở hữu tới bốn chiếc đèn vẫn còn dùng được.
office_open|standing|book|7|0|0|1|Chúng tôi đặt cuốn sổ ở bàn bảo vệ. Ai cần mượn thứ gì đều có thể để lại tên và số phòng.
Buổi sáng, một người mang xuống hai chiếc đèn. Đến chiều, một người khác đem tới một bộ dụng cụ.
Tôi nhìn những dòng chữ mới, nhận ra mình đã sống ở đây ba năm mà chỉ biết tên ông Hải.
Mai bắt đầu ghi thêm một cột. Nó hỏi từng người xem họ có thể giúp hàng xóm việc gì.
office_open|standing|phone|7|0|-5|1|Một anh thợ điện đề nghị kiểm tra đèn cầu thang. Một cô giáo nhận trông trẻ trong lúc cha mẹ đi lấy nước.
Tôi ghi tên mình vào nhóm nhận hàng. Mai đăng ký đọc bản tin cho những người không có radio.
living_room|sitting|book|8|-2|0|1|Ngày thứ tám, chúng tôi dùng thêm hai chai nước. Cuốn sổ đã kín hết những trang đầu tiên.
Ông Hải lấy một tờ giấy mới, kẻ lại sơ đồ. Lần này, mỗi tầng đều có ít nhất một cái tên.
Tôi nhìn ô vuông ở tầng mười bốn. Bên cạnh tên tôi là một dấu gạch nhỏ, ghi rằng đã nhận hàng.
Tôi chợt hiểu vì sao ông Hải luôn hỏi nhà bên cạnh còn thiếu gì trước khi hỏi tới phần mình.
"""),
("Ngày thứ ba mươi", """
living_room|standing|book|10|-2|0|1|Ngày thứ mười, chúng tôi dùng thêm hai chai nước. Tôi mở cuốn sổ và nhìn lại trang đầu tiên.
Bên cạnh câu hỏi bao giờ có điện, tôi đã vẽ một dấu hỏi lớn đến mức chiếm cả nửa trang.
Mai lấy bút, viết ngay bên dưới. Hôm nay, chúng ta biết lấy nước ở đâu và tìm ai khi cần giúp.
city_street|standing|none|15|4|0|1|Đến giữa tháng, chuyến xe tiếp tế đã chạy đều. Sau khi trừ phần đã dùng, nhà tôi có thêm bốn chai.
Tôi quen với việc đi bộ xuống cầu thang, đợi đến lượt nhận hàng và ghé thăm ông Hải trên đường về.
Từ bến phà, tiếng còi mỗi sáng trở thành chiếc đồng hồ báo thức cho cả khu phố.
living_room|standing|phone|20|-3|-8|1|Ngày thứ hai mươi, chúng tôi dùng thêm ba chai. Điện thoại của tôi chỉ còn đủ pin cho một cuộc gọi ngắn.
Mai bảo tôi giữ lại. Nó đã tìm được một cách để báo tin cho mẹ ở bên kia sông.
Một người hàng xóm làm việc trên phà sẽ mang theo mảnh giấy có địa chỉ nhà mẹ và lời nhắn của hai anh em.
living_room|sitting|book|29|-2|0|1|Chín ngày sau, chúng tôi mở thêm hai chai. Người hàng xóm trở về với một phong bì nhỏ.
Tôi nhận ra nét chữ của mẹ ngay từ dòng đầu. Nhớ ăn cơm đúng giờ. Mẹ khỏe.
Cuối lá thư, mẹ dặn tôi nhớ ăn cơm đúng giờ. Mai đọc đến đó thì bật cười, rồi lấy tay lau mắt.
living_room|standing|phone|30|0|0|1|Ngày thứ ba mươi, tôi đang đứng bên cửa sổ thì chiếc quạt trên trần khẽ rung lên.
Một tiếng tách vang lên từ nhà bếp. Đèn hành lang sáng trở lại, từng tầng một, từ dưới lên trên.
Tôi nhìn sang bên kia sông. Đốm sáng ở bến phà vẫn nhấp nháy ba lần giữa hàng nghìn ô cửa sáng đèn.
Mai gõ ba tiếng lên cửa nhà ông Hải. Sau một giây im lặng, từ bên trong có ba tiếng gõ đáp lại.
Hóa ra, thứ giúp chúng tôi vượt qua 30 ngày bóng tối không chỉ là 12 chai nước, mà là biết rằng đằng sau những cánh cửa đóng kín kia, vẫn luôn có người đáp lại mình.
Nếu thành phố của bạn mất điện 30 ngày và chỉ còn 10% pin để gửi 1 tin nhắn cuối cùng, bạn sẽ nhắn cho ai và nhắn điều gì? Bình luận bên dưới nhé!
""")]

# Optional beats are inserted before each chapter's final reveal.
EXTRA = [
"""Mai tháo đôi giày ướt, đặt lên tờ báo cạnh cửa. Nước từ đế giày chảy thành một vệt dài.
Tôi nhìn vệt nước rồi nhớ đến chiếc xe máy dưới hầm. Chìa khóa xe vẫn nằm trong túi quần.
Tôi đã định xuống lấy xe ngay khi nghe tin. Nếu Mai về muộn một chút, có lẽ tôi đã đi rồi.
Con bé bảo lúc đi ngang qua phòng máy, nó thấy bác bảo vệ đang gọi từng người ra khỏi hầm.
Bác phải hét thật to vì tiếng chuông báo động cứ vang lên, át cả tiếng người bên cạnh.
Tôi mở cửa hé nhìn ra ngoài. Bên kia hành lang, ông Hải đang gõ cửa từng nhà để báo tin.
Tôi bước ra định giúp ông, nhưng lúc ấy đèn khẩn cấp ngoài hành lang cũng bắt đầu chớp tắt.""",
"""Mai lấy chiếc túi vải, thử xếp từng chai vào rồi nhấc lên. Mới đến chai thứ sáu, quai túi đã căng.
Tôi hỏi nó định mang đi đâu. Nó bảo nếu phải rời khỏi đây, chúng ta cần biết mình mang được những gì.
Chúng tôi đổ hết đồ ra, thử lại với hai chiếc ba lô. Mỗi người giữ một phần và một bộ quần áo.
Tôi đặt cuốn sổ vào ngăn ngoài, nơi có thể lấy ra ngay cả khi đang đi giữa cầu thang.
Mai tìm được một chiếc đèn nhỏ trong ngăn kéo. Vừa bật lên, nó đã tắt ngay sau vài giây.
Tôi lật mặt sau chiếc đèn, thấy hai viên pin cũ. Chúng tôi ghi thêm một dòng vào danh sách cần tìm.
Chỉ một buổi chiều, những đồ vật tôi thường bỏ quên trong ngăn kéo đã trở thành thứ cả hai cùng quan tâm.""",
"""Tôi thử nhớ lại tên con đường dẫn đến trường. Từ ngày chuyển nhà, tôi chỉ đi qua đó bằng xe buýt.
Mai lấy tờ giấy, vẽ lại tuyến đường từ trí nhớ. Nó đánh dấu ba ngã tư mà tôi phải đi qua.
Đến ngã tư thứ hai, tôi nhớ ra một con hẻm nhỏ. Đi theo lối ấy có thể tránh được đoạn đường ngập.
Ông Hải nhìn bản đồ, bảo tôi cứ đi theo đường lớn. Con hẻm đó đang sửa, cuối đường bị chắn kín.
Tôi gạch bỏ con hẻm. Nếu đi một mình, có lẽ tôi đã mất cả buổi sáng để quay lại.
Bác bảo vệ dặn chúng tôi nghe kỹ địa chỉ và giờ hẹn. Tin truyền miệng thường thiếu mất một trong hai.
Tôi viết riêng một dòng cho từng thông tin rồi đặt cuốn sổ ngay bên cạnh chiếc radio.""",
"""Tôi mở tờ danh sách cư dân. Có người đã ghi thêm số phòng của một cụ già sống một mình.
Bên cạnh tên cụ là dòng chữ nhỏ, nhờ mang nước lên tận cửa vì cụ không đi cầu thang được.
Tôi gấp tờ giấy lại, bỏ vào túi áo để mưa khỏi làm nhòe những con số.
Một cô giáo kéo tấm bạt che bàn đăng ký. Những người đứng đầu hàng giúp cô buộc hai đầu dây.
Gió cuốn bay tấm biển. Tôi nhặt lên, dùng một viên gạch chặn ở góc. Mưa bắt đầu rơi xuống mái tôn.
Giữa tiếng mưa, tôi nghe một đứa trẻ hỏi mẹ liệu hôm nay có được uống nước lạnh nữa không.""",
"""Mai nhắc tôi nhớ lại đêm đầu tiên. Nếu có tín hiệu ở bờ bên kia, tại sao lúc ấy chúng tôi không thấy?
Tôi lật cuốn sổ, tìm dòng ghi giờ chúng tôi ngồi bên cửa sổ. Tối đó, cả hai đã ngủ trước mười giờ.
Đêm qua, đốm sáng xuất hiện lúc gần nửa đêm. Có thể nó đã ở đó từ lâu mà chúng tôi không biết.
Ông Hải đặt chiếc radio cạnh cửa sổ, xoay ăng ten về phía bến phà. Tiếng rè nhỏ dần rồi biến mất.
Một giọng nói vang lên, nhắc đến tên bến. Tôi chỉ kịp nghe được hai chữ trước khi sóng lại mất.
Tôi hỏi ông liệu có thể dò lại tần số ấy. Ông bảo phải giữ nguyên vị trí radio và chờ thêm.
Đêm ấy, cả ba người ngồi trong phòng khách, nhìn mặt đồng hồ sáng mờ dưới ánh đèn nhỏ.""",
"""Tôi thấy một chiếc xe đẩy bị kẹt giữa hai bậc thềm. Bánh xe trước đã lọt vào khe giữa những viên gạch.
Mai đặt cuốn sổ xuống và gọi thêm người. Chúng tôi nhấc từng thùng hàng ra rồi đẩy chiếc xe qua khe.
Người kéo xe bảo ở bến còn nhiều đoạn như thế. Nếu cứ dừng lại, đến tối cũng chưa chuyển hết hàng.
Tôi đi dọc lối ra, đánh dấu những chỗ gạch vỡ bằng băng dính để người phía sau nhìn thấy.
Một bác tài nhìn những dấu màu đỏ, quay xe sang lối bên cạnh. Con đường ấy dài hơn nhưng bằng phẳng.
Đến lượt chúng tôi, chiếc xe đi qua cửa trạm y tế mà không phải dừng lại lần nào.
Tôi nghe tiếng Mai gọi phía sau. Nó vừa tìm được một chiếc đèn nhỏ trong thùng đồ cho mượn.""",
"""Mỗi lần có người đến mượn đồ, ông Hải đều yêu cầu họ ghi ngày hẹn trả vào sổ.
Tôi hỏi tại sao phải ghi kỹ như thế. Ông chỉ cho tôi xem dòng đầu tiên, nơi ai đó đã quên ghi thời gian.
Một chiếc đèn được mượn từ sáng, đến tối vẫn chưa thấy trả. Người cần dùng nó đang đứng chờ ở cửa.
Mai tìm số phòng rồi lên hỏi. Người mượn đang bận chăm con, cứ tưởng có thể giữ đèn đến hôm sau.
Hai bên hẹn nhau đổi ca. Tôi ghi lại giờ nhận và giờ trả, rồi đặt thêm một chiếc bút cạnh sổ.
Khi chúng tôi về nhà, chiếc đèn đã nằm trên bàn bảo vệ, cạnh một tờ giấy ghi lời cảm ơn.""",
"""Tôi nhớ lại hôm đầu tiên, khi cả thành phố chìm vào bóng tối. Lúc ấy tôi chỉ muốn chạy ra khỏi đây.
Nếu tôi đã đi, Mai sẽ trở về một căn hộ trống. Nó sẽ không biết tôi ở đâu hay phải tìm tôi bằng cách nào.
Từ ngày ấy, chúng tôi luôn để lại một mảnh giấy bên cửa mỗi khi một người ra ngoài.
Trên giấy có giờ đi, nơi đến và giờ dự kiến quay về. Khi trở lại, chúng tôi gạch đi một dòng.
Tôi đếm được hai mươi sáu dòng, có những ngày cả hai đều đi từ sáng đến tối.
Mai hỏi tôi có muốn giữ tờ giấy ấy không. Tôi gấp nó lại, kẹp vào trang cuối cuốn sổ.
Một lát sau, tiếng bước chân vang lên ngoài hành lang. Ông Hải mang chiếc radio đến trả cho bác bảo vệ.
Ông bảo bây giờ, mỗi căn hộ đều có thể nghe tin từ chiếc loa nhỏ ở tầng trệt.
Tôi nhấc chiếc ghế ra khỏi cửa sổ. Bên dưới, những chiếc xe buýt lại bắt đầu chạy qua ngã tư."""
]

