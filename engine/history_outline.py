"""A local editorial worksheet. No speculative facts or remote generation."""
import re

STYLES={
    "Vụ án":("Manh mối nào đã làm đổi hướng vụ án?", "court prison study gate road room paper","Hồ sơ còn thiếu"),
    "Chiến trận":("Quyết định nào làm đổi cục diện?", "camp gate wall forest river pier paper","Bước ngoặt trên bản đồ"),
    "Danh nhân":("Quyết định nào khiến nhân vật phải trả giá?", "house study street hall library garden paper","Một lần lựa chọn"),
    "Giai thoại":("Chi tiết nào khác nhau giữa các dị bản?", "house tea market road river temple paper","Chuyện kể khác nhau"),
    "Quyền lực":("Ai có thể lựa chọn khi quyền lực đổi chủ?", "palace hall gate study court desk paper","Sau cánh cửa")
}


def outline(topic,era,genre,minutes):
    if genre not in STYLES or not topic.strip() or minutes not in (20,25,30):
        raise ValueError("Thiếu đề tài, thể loại hoặc thời lượng")
    question,locations,hook=STYLES[genre]
    parts=["Khoảnh khắc mở đầu","Bối cảnh và nhân vật","Diễn biến và lựa chọn","Cao trào và đối chiếu","Điều còn chưa rõ","Câu hỏi cuối tập"]
    starts=[0,30,120,round(minutes*46),round(minutes*53),minutes*60-45]
    return dict(title=topic.strip()+" · "+question,hook=hook,era=era,question=question,
                locations=locations.split(),parts=[{"title":p,"start":t} for p,t in zip(parts,starts)])


def annotate(text,genre,source):
    if genre not in STYLES or not re.fullmatch(r"[A-Za-z0-9_-]{1,16}",source):
        raise ValueError("Kiểm tra thể loại và mã nguồn")
    palette=STYLES[genre][1].split()
    cues=[]
    for row in text.splitlines():
        row=row.strip()
        if row.startswith("#"):
            cues.append(row)
            continue
        if not row:
            continue
        if "|" in row:
            raise ValueError("Ô này chỉ nhận lời sạch. Kịch bản có mã dùng mục 02.")
        if not cues:
            cues.append("# Mở đầu")
        for sentence in re.split(r"(?<=[.!?])\s+",row):
            words=sentence.split()
            while words:
                size=min(36,len(words))
                if len(words)>36:
                    size=next((i for i in range(35,17,-1) if words[i-1].endswith(",")),30)
                line=" ".join(words[:size])
                words=words[size:]
                lower=line.lower()
                light="night" if "đêm" in lower else "candle" if "nến" in lower else "dusk" if "chiều" in lower else "day"
                location=next((loc for pattern,loc in [
                    ("bến|cập bờ","pier"),("sông|thuyền","river"),("đền|chùa","temple"),
                    ("vườn","garden"),("cửa thành|cổng","gate"),("rừng","forest"),("giam|tù","prison"),
                    ("xét xử|công đường","court"),("quân|trận","camp"),("vua|triều đình","hall"),
                    ("thư|viết","desk"),("chợ","market")] if re.search(pattern,lower)),palette[len(cues)%len(palette)])
                if "?" in line:
                    cue="host think"
                elif re.search("sử chép|tài liệu|giai thoại|tương truyền",lower):
                    location="paper"
                    cue="host book"
                elif len(cues)%3==1 and location!="paper":
                    cue="insert=landscape note=Minh_họa move=push look"
                else:
                    cue="host "+["point","scroll","suspicious","explain","book"][len(cues)%5]
                tag="G" if "tương truyền" in lower or "giai thoại" in lower else source
                cues.append(f"{location} {light} {cue} {tag}|{line}")
    return "\n".join(cues)
