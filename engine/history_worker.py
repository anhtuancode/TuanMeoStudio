"""One isolated zero-budget render. Failed runs keep the validated scene cache."""
from history_studio import (Path, json, sys, produce, dump, art, label, BRICK, CREAM, GOLD, ImageDraw, Image)


def package(out,title,hook="MỘT CÂU HỎI"):
    import textwrap
    data=json.loads((out/"timeline.json").read_text(encoding="utf8"))
    location=next((s["bg"] for s in data["scenes"] if s["bg"]!="paper"),"garden")
    poster=art.backdrop(location,"night")
    poster=Image.blend(poster,Image.new("RGB",poster.size,"#251720"),.37)
    host=art.puppet("host","detective",side=-1).resize((600,720),Image.Resampling.LANCZOS)
    poster.paste(host,(676,20),host)
    d=ImageDraw.Draw(poster)
    d.rounded_rectangle((62,60,342,127),8,BRICK,CREAM,3)
    label(d,202,93,"MIÊU SỬ QUÁN",30,CREAM,True)
    for n,v in enumerate(textwrap.wrap(hook,10)[:3]):
        label(d,63,254+110*n,v,min(93,1000//len(v)),GOLD if n==0 else CREAM,True,"lm")
    poster.save(out/"thumbnail.jpg",quality=94)
    desc=title+" | Miêu Sử Quán\n\n"+data["scenes"][0]["narration"]
    desc+="\n\n"+(out/"chapters.txt").read_text(encoding="utf8")
    desc+="\n\nNguồn tham khảo\n"+(out/"sources.txt").read_text(encoding="utf8")
    desc+="\n\nHình minh họa và giọng kể được tổng hợp trên máy.\nLịch sử kể trọn — Nhẹ nhàng mà sâu\n20 giờ thứ Sáu hằng tuần."
    (out/"youtube.txt").write_text(desc,encoding="utf8")


def render(root):
    try:
        b=json.loads((root/"draft.json").read_text(encoding="utf8"))
        out=produce(root,b["script"],b["minutes"],b["seconds"],b["sources"],b["names"],b["chapter"],b["title"],b.get("voice_profile"))
        package(out,b["title"],b.get("hook","MỘT CÂU HỎI"))
        dump(root/"state.json",dict(state="done",folder=out.name))
    except Exception as exc:
        dump(root/"state.json",dict(state="error",message=str(exc)[:550]))
        raise


if __name__=="__main__":
    root=Path(sys.argv[1])
    if "--batch" in sys.argv:
        from history_batch import run
        run(root,render)
    else:
        render(root)
