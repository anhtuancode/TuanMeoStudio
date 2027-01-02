"""Miêu Sử Quán. Isolated, local-only production path for reviewed two-column scripts."""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import history_art as art
import history_inserts
from history_art import Image,ImageDraw,INK,CREAM,BRICK,MOSS,GOLD,label,oval,poly,wood
from history_voice import read_sections,speak,find_binary,fingerprint

SAMPLE=Path(__file__).with_name("le_chi_vien.txt")
SOURCES={
 "A":"Nguyễn Khắc Thuần · Việt sử giai thoại · trích Toàn thư và Cương mục | https://daibieunhandan.vn/viet-su-giai-thoai-vu-an-le-chi-vien-10044999.html",
 "B":"Bảo tàng Lịch sử Quốc gia · Nguyễn Trãi | https://baotanglichsu.vn/VI/Articles/3098/18122/nguyen-trai-anh-hung-dan-toc-danh-nhan-van-hoa-1380-1442.html",
 "C":"Bảo tàng Lịch sử Quốc gia · Truyền thuyết | https://baotanglichsu.vn/vi/Articles/3098/15066/truyen-thuyet-ly-ky-ve-hau-due-nguyen-trai.html",
 "G":"Giai thoại về Bạch Sư · "+ "https://daibieunhandan.vn/viet-su-giai-thoai-vu-an-le-chi-vien-10044999.html",
 "Q":"Bình luận hoặc cảnh hình dung của người kể"
}
TAGS={"A":"ĐỐI CHIẾU SỬ LIỆU","B":"TƯ LIỆU BẢO TÀNG","C":"GIAI THOẠI","G":"GIAI THOẠI","Q":"BÌNH LUẬN"}
SHOTS="establish wide group pair single close detail shoulder low high insert paper".split()
MOVES="cut push pull pan track snap shake parallax focus match".split()
FPS=30
# Fingerprint of the first approved renderer. Bump for pixel or motion changes.
ART_REVISION="7f571c947b3d2f7235841fcd8339711fb0ceb56e1fc32c8255c026edd0be64d4"


def plan(script,sources=SOURCES):
    rows=[]
    held={}
    roles={}
    for i,(chapter,cue,line) in enumerate(read_sections(script)):
        if len(cue)<5 or not chapter or not line or len(line)>460:
            raise ValueError(f"Dòng {i+1} cần hồi, bối cảnh, ánh sáng, nhân vật, động tác, nguồn và lời.")
        bg,light,*cast,action,source=cue
        options={}
        while cast and "=" in cast[-1]:
            k,v=cast.pop().split("=",1)
            options[k]=v
        if not sources.get(source,"").strip():
            raise ValueError(f"Cảnh {i+1} thiếu nguồn cho mã {source}")
        if (bg not in art.LOCATIONS or light not in art.DAY or not (1<=len(cast)<=6 or (not cast and "insert" in options))
            or not all(x in art.CAST or art.costume(x) for x in cast) or len(set(cast))!=len(cast)
            or action not in art.ACTIONS+art.POSES+["look","pull"]):
            raise ValueError(f"Cảnh {i+1} có mã chưa hợp lệ · {' '.join(cue)}")
        for actor in cast:
            if actor not in art.CAST:
                name=art.costume(actor)[0]
                if roles.setdefault(name,actor)!=actor:
                    raise ValueError(f"{name} đổi mẫu nhân vật tại cảnh {i+1}")
        new=not rows or chapter!=rows[-1]["chapter"]
        shot=("paper" if bg=="paper" else "group" if len(cast)>2 else "pair" if len(cast)==2
              else "establish" if new else "close" if action in ("shock","sad","suspicious","whisper")
              else "insert" if bg=="desk" and action in ("scroll","write","book") else ["wide","single","single","close"][i%4])
        shot=options.get("shot",shot)
        move=options.get("move","track" if action in ("walk","run") else "snap" if action=="shock"
                         else "cut" if shot=="paper" else ["push","cut","pull","cut","parallax"][i%5])
        if shot not in SHOTS or move not in MOVES or set(options)-{"shot","move","prop","note","insert"}:
            raise ValueError(f"Kiểm tra góc máy hoặc tham số ở cảnh {i+1}")
        prop=options.get("prop","")
        if prop and (len(prop)>18 or action not in ("hold","give","receive","drop")):
            raise ValueError(f"Đạo cụ không khớp hành động ở cảnh {i+1}")
        if "insert" in options:
            parts=options.get("note","").split("~")
            if (cast or prop or action!="look" or options["insert"] not in history_inserts.TYPES
                    or len(parts)>4 or not all(parts) or max(map(len,parts))>36):
                raise ValueError(f"Kiểm tra thẻ minh họa ở cảnh {i+1}")
            shot="insert"
        if action in ("hold","give","drop","receive"):
            if not prop or (action=="give" and len(cast)<2) or held.get(prop,cast[0])!=cast[0]:
                raise ValueError(f"Sai người cầm vật ở cảnh {i+1}")
            if action=="drop":
                held.pop(prop,None)
            else:
                held[prop]=cast[1] if action=="give" else cast[0]
        rows.append(dict(id=f"h{i+1:03}",chapter=chapter,bg=bg,light=light,cast=cast,action=action,
                         source=source,shot=shot,move=move,prop=prop,held=held.copy(),note=options.get("note","").replace("_"," "),
                         narration=line,subtitle_text=line,first=new))
        if "insert" in options:
            rows[-1]["insert"]=options["insert"]
    if not rows:
        raise ValueError("Chưa có lời kể")
    return rows


def annotation(s):
    if s["note"]:
        return s["note"]
    text=s["narration"].lower()
    for key,title in [
        ("hai mươi hai năm","1442   →   1464"),("tháng bảy","27 tháng 7  ·  Chí Linh"),
        ("mười sáu tháng","16 tháng 8  ·  Bản án"),("mồng sáu","Mồng 6  ·  Kinh thành"),
        ("mồng bốn","Mồng 4  ·  Lệ Chi Viên"),("mười hai ngày","12 ngày"),
        ("bạch sư","Chuyện Bạch Sư"),("ba mảnh","Ba mảnh giấy"),("giải oan","Năm 1464"),
        ("chiếc chén","Một ví dụ giả định"),("lễ nghi học","Lễ nghi học sĩ"),("quân trung","Quân trung từ mệnh tập"),
        ("sốt rét","Cách chép của Cương mục"),("ai cũng","Ai cũng nói…"),("giấc mơ","Giấc mơ"),
        ("bình ngô","Bình Ngô đại cáo"),("quốc âm","Quốc âm thi tập"),("côn sơn","Côn Sơn"),
        ("triều hồ","Năm 1400"),("sáu mươi tám","Năm 1868"),("trắng","Điều còn bỏ ngỏ")]:
        if key in text:
            return title
    return s["chapter"]


def board(d,s,t):
    x=785
    note=annotation(s)
    d.rounded_rectangle((426,174,1154,531),15,"#f9efda","#ba965c",3)
    for y in (163,523):
        wood(d,404,y,772,22)
    label(d,x,232,note,min(39,1110//max(1,len(note))),BRICK,True)
    d.line((515,270,1055,270),GOLD,2)
    line=s["narration"].lower()
    if s["action"]=="map":
        names=(["Đến thăm","Rời đi","Lâm bệnh"] if "ba điểm" in line else
               ["Chí Linh","Trại Vải","Kinh thành"] if s["source"]=="A" else ["Gia đình","Bà Lộ","Triều đình"])
        for j,xx in enumerate([548,788,1028]):
            if t>.5*j:
                if j:
                    d.line((xx-216,352,xx-24,352),BRICK,4)
                    poly(d,[(xx-24,352),(xx-44,341),(xx-44,363)],BRICK,None)
                oval(d,xx,352,22,22,MOSS,GOLD)
                label(d,xx,352,str(j+1),20,CREAM)
                label(d,xx,410,names[j],24)
        label(d,x,471,"SƠ ĐỒ MINH HỌA",17,BRICK)
    else:
        terms=(["Sự kiện","Lời kể","Còn bỏ ngỏ"] if any(k in line for k in ["mảnh","tờ giấy"]) else
               ["Toàn thư","Cương mục"] if any(k in line for k in ["cương mục","hai đoạn","hai cột"]) else [])
        if terms:
            for j,v in enumerate(terms):
                if t>.6*j:
                    u=x+(j-(len(terms)-1)/2)*214
                    d.rounded_rectangle((u-94,322,u+94,402),9,MOSS)
                    label(d,u,360,v,23,CREAM)
        else:
            import textwrap
            text=re.split(r"(?<=[.?!]) ",s["narration"])[-1]
            for j,phrase in enumerate(textwrap.wrap(text,width=39)[:3]):
                label(d,x,325+52*j,phrase,min(29,1020//max(1,len(phrase))),INK,True)
        if t>1:
            d.rectangle((1050,445,1110,505),BRICK)
            label(d,1080,473,"SỬ",25,CREAM,True)


def frame(s,t,bg,level=0):
    im=history_inserts.draw(bg,s,t) if s.get("insert") else bg.copy()
    d=ImageDraw.Draw(im)
    shot,move,cast=s["shot"],s["move"],s["cast"]
    u=t/s["duration"]
    paper=shot=="paper"
    if paper:
        board(d,s,t)
    elif s["light"] in ("night","candle"):
        for j in range(15):
            x=(j*331+t*9)%1280
            y=(480-j*57-t*17)%510
            oval(d,x,y,1+j%3,1+j%3,"#ead59c")
    size={"establish":262,"wide":317,"single":405,"close":492,"detail":505,"low":472,"high":286,"insert":476,"paper":354}.get(shot,360)
    if len(cast)>2:
        size=min(size,int(1360/len(cast)))
    xs=[(238 if paper else 640 if shot in ("close","detail") else 462 if int(s["id"][1:])%2 else 818)]
    if len(cast)>1:
        xs=list(np.linspace(237,1043,len(cast)).astype(int))
    for i,(x,who) in enumerate(zip(xs,cast)):
        size_i=510 if shot=="shoulder" and not i else size
        y=580 if not paper else 558
        side=1 if x<=640 else -1
        action=s["action"] if i==0 else "shock" if s["action"]=="shock" else "nod" if t>1.6 else "look"
        if action=="talk" and len(cast)>1 and u>.5:
            action="talk" if i else "nod"
        item=next((k for k,v in s["held"].items() if v==who and k!=s["prop"]),"")
        sprite,dx,dy=art.actor(who,action,t,size_i,side,s["light"],level if i==(int(u>.5) if s["action"]=="talk" and len(cast)>1 else 0) else 0,item)
        x=int(x+dx)
        oval(d,x,y,size_i*.24,12,"#6b4937" if not paper else "#ccb892")
        im.paste(sprite,(x-sprite.width//2,y-int(.935*sprite.height)+dy),sprite)
        if action in ("shock","eureka","think","suspicious","detective") and .35<t<2.9:
            label(d,x+side*int(size_i*.36),max(149,y-size_i*.72+5*math.sin(t*6)),"!" if action in ("shock","eureka") else "?",54,GOLD if s["light"]=="night" else BRICK,True)
    if s["prop"]:
        v=max(0,min(1,(t-.65)/1.1))
        x=xs[0]+(xs[-1]-xs[0])*v if s["action"]=="give" else xs[0]
        y=490+(75*v if s["action"]=="drop" else -26*math.sin(v*math.pi))
        d.rectangle((x-54,y-24,x+54,y+24),CREAM,BRICK,3)
        label(d,x,y,s["prop"].replace("_"," "),17)
    if s["bg"] in ("desk","court","tea") and not paper and cast:
        wood(d,142,517,996,42)
        for x in (187,1040):
            wood(d,x,559,50,143)
        for j in range(3):
            d.rectangle((272+j*4,469+j*16,435+j*4,483+j*16),CREAM,INK,2)
        for x in (266,422):
            wood(d,x,463,15,55)
        d.rectangle((613,425,639,518),CREAM,INK,2)
        oval(d,626,408+3*math.sin(t*8),10,19,"#ffb548")
    if move=="parallax":
        x=int(47+65*u)
        d.line((x,0,x-30,186),INK,4)
        art.lantern(d,x,195)
    zoom={"push":.075*u,"pull":.075*(1-u),"snap":.13*min(1,t*6),"pan":.09,"track":.075,"shake":.045,"focus":.04*u}.get(move,0)
    if s.get("voice_motion"):
        # Use the narrated pause and emphasis to time camera motion.
        zoom += .018*s["voice_motion"][min(len(s["voice_motion"])-1,round(t*10))]
    if zoom:
        mx,my=int(640*zoom),int(360*zoom)
        offset=int(mx*(2*u-1)) if move in ("track","pan") else int(9*math.sin(t*75)) if move=="shake" and t<.4 else 0
        im=im.crop((mx+offset,my,1280-mx+offset,720-my)).resize((1280,720),Image.Resampling.BILINEAR)
        d=ImageDraw.Draw(im)
    d.rounded_rectangle((39,33,97,91),9,BRICK,CREAM,2)
    label(d,68,61,"MIÊU",16,CREAM,True)
    label(d,68,78,"SỬ",14,CREAM,True)
    title=s["chapter"] if s["first"] or s.get("insert") else annotation(s)
    if not paper:
        w=min(560,art.font(24).getlength(title)+36)
        d.rounded_rectangle((108,36,108+w,88),9,"#352825")
        label(d,126,61,title,min(24,int(870/max(1,len(title)))),CREAM,False,"lm")
    tag=TAGS.get(s["source"],s["source"])
    d.rounded_rectangle((970,38,1238,84),10,MOSS if s["source"] in ("A","B") else BRICK,CREAM,2)
    label(d,1104,61,tag[:23],18,CREAM)
    if not paper:
        for who,x in zip(cast,xs):
            if who not in ("host","elder") and t<2.6 and len(cast)<=3:
                txt=(art.CAST.get(who) or art.costume(who))[0]
                d.rounded_rectangle((x-110,550,x+110,587),8,CREAM,INK,2)
                label(d,x,568,txt,min(20,306//len(txt)))
    return im


def clock(sec,ms=False):
    n=round(sec*1000)
    return f"{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02}"+(f",{n%1000:03}" if ms else "")


def dump(path,data):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(path)


def ff(*args,**opts):
    return subprocess.run([find_binary("ffmpeg"),"-hide_banner","-loglevel","error","-y",*map(str,args)],check=True,**opts)


def chunks(s):
    words=s["narration"].split()
    # Prefer clause boundaries within the readable range.
    start=0
    while start<len(words):
        end=min(start+11,len(words))
        if end<len(words):
            end=next((i for i in range(end,start+5,-1) if words[i-1].endswith((".",",","?","!"))),end)
            if len(words)-end<3:
                end-=2
        yield start/len(words),end/len(words)," ".join(words[start:end])
        start=end


def sound(s,path,rate):
    import soundfile as sf
    a,hz=sf.read(path,dtype="float32",always_2d=True)
    a=a.mean(axis=1)
    if hz!=44100:
        raise ValueError("Cần âm thanh 44100 Hz")
    if abs(rate-1)>.005:
        a=np.frombuffer(ff("-f","f32le","-ar","44100","-i","pipe:0","-af",f"atempo={rate}","-f","f32le","pipe:1",
                           input=a.tobytes(),stdout=subprocess.PIPE).stdout,dtype="<f4")
    pause = s["voice_plan"][-1]["pause"]/1000 if "voice_plan" in s else (0.65 if s["first"] else .44)
    n=math.ceil((len(a)/hz+pause)*10)
    s.update(duration=n/10,pause_after_ms=round(1000*(n/10-len(a)/hz)))
    a=np.pad(a,(0,n*4410-len(a)))
    levels=np.sqrt((a.reshape(n,-1)**2).mean(axis=1))
    if s.get("personal_voice"):
        energy = np.clip(levels/.13,0,1)
        s["voice_motion"] = np.convolve(energy,np.ones(9)/9,"same").round(3).tolist()
    rng=np.random.default_rng(int(s["id"][1:]))
    wind=rng.normal(0,1,len(a)).astype("float32")
    a+=np.convolve(wind,np.ones(90,dtype="float32")/90,"same")*.017
    if s["first"] or s["action"] in ("scroll","book","give","drop","shock"):
        t=np.arange(16000)/hz
        a[:len(t)]+=(.052*np.sin(2*math.pi*t*134)+.011*wind[:len(t)])*np.exp(-t*16)
    return a,levels


def encode(s,levels,part,encoder):
    bg=art.backdrop(s["bg"],s["light"])
    cmd=[find_binary("ffmpeg"),"-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","1280x720",
         "-r","10","-i","pipe:0","-vf","scale=1920:1080:flags=bicubic,format=yuv420p,fps=30",
         "-c:v",encoder]
    cmd+=["-preset","p2","-rc","vbr","-cq","23","-b:v","0"] if encoder=="h264_nvenc" else ["-preset","veryfast","-crf","20"]
    tmp=part.with_suffix(".pending.mp4")
    with subprocess.Popen([*cmd,str(tmp)],stdin=subprocess.PIPE) as proc:
        try:
            for i,level in enumerate(levels):
                im=frame(s,i/10,bg,2 if level>.09 else 1 if level>.024 else 0)
                proc.stdin.write(im.tobytes())
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Mã hóa cảnh thất bại")
    tmp.replace(part)


def produce(folder,script,minutes=20,seconds=0,sources=SOURCES,names=None,chapter="",title="Lệ Chi Viên",voice_profile=None):
    import soundfile as sf
    import quality_check
    if minutes not in (20,25,30) or seconds not in (0,30,90,300):
        raise ValueError("Mốc dựng không hợp lệ")
    rows=plan(script,sources)
    if chapter:
        rows=[s for s in rows if s["chapter"]==chapter]
        if not rows:
            raise ValueError("Không tìm thấy hồi")
    root=Path(folder).resolve()
    cache=root/".build_tmp"
    cache.mkdir(exist_ok=True,parents=True)
    dest=root/(f"preview-{seconds}" if seconds else "chapter-"+fingerprint(chapter)[:8] if chapter else "film" if minutes==20 else f"film-{minutes}")
    dest.mkdir(exist_ok=True)
    shared_voice = root.parent/".batch-voice" if (root/"batch.json").exists() else None
    if voice_profile:
        from voice_director import Profile, plan as voice_plan, render, HZ, voice_key
        profile = Profile.model_validate(voice_profile)
        profile.names = {**profile.names, **(names or {})}
        def directed():
            for row in rows:
                cues = voice_plan(row["narration"], profile, row["id"])
                row["voice_plan"] = cues
                if profile.voice == "Mèo Kể Sử":
                    row["personal_voice"] = True
                path = cache / (fingerprint(["directed-v1", cues, voice_key(profile), profile.names])+".wav")
                if not path.exists():
                    samples = render(shared_voice or cache/"voice", cues, profile, tail=False)
                    tmp = path.with_suffix(".pending.wav")
                    sf.write(tmp, samples, HZ)
                    tmp.replace(path)
                yield path
        files = directed() if seconds else list(directed())
    elif seconds:
        import itertools
        files=itertools.chain.from_iterable(speak(root,[s["narration"]],names,shared_voice) for s in rows)
    else:
        files=speak(root,[s["narration"] for s in rows],names,shared_voice)
    rate=1
    if not (seconds or chapter):
        total=sum(sf.info(p).duration for p in files)
        pauses = sum(s["voice_plan"][-1]["pause"]/1000+.05 for s in rows) if voice_profile else .50*len(rows)
        rate=total/(minutes*60-pauses)
        if not .79<=rate<=1.27:
            raise ValueError(f"Lời hiện dài khoảng {total/60:.1f} phút. Điều chỉnh kịch bản cho mốc {minutes} phút.")
        rate=round(rate,3) if abs(rate-1)>.035 else 1
    # Keep cached shots when only packaging, routing or script metadata change.
    version=ART_REVISION
    encoder="h264_nvenc"
    try:
        ff("-f","lavfi","-i","color=s=1280x720","-frames:v",1,"-c:v",encoder,"-f","null","-",stderr=subprocess.PIPE)
    except subprocess.CalledProcessError:
        encoder="libx264"
    subs,chapters,parts,done=[],[],[],[]
    elapsed=0
    audio=dest/"mix.wav"
    with sf.SoundFile(audio,mode="w",samplerate=44100,channels=1) as output:
        for s,p in zip(rows,files):
            print("Render",s["id"],s["chapter"],flush=True)
            samples,levels=sound(s,p,rate)
            part=cache/(fingerprint([version,s,p.name,encoder,rate])+".mp4")
            if not part.exists():
                encode(s,levels,part,encoder)
            parts.append(part)
            output.write(samples)
            s["start_frame"]=elapsed
            if s["first"] or not elapsed:
                chapters.append(clock(elapsed/FPS)+" "+s["chapter"])
            speech=s["duration"]-s["pause_after_ms"]/1000
            for u,v,txt in chunks(s):
                t=elapsed/FPS
                subs.append(f"{len(subs)+1}\n{clock(t+u*speech,True)} --> {clock(t+v*speech,True)}\n{txt}\n")
            elapsed+=3*len(levels)
            s["end_frame"]=elapsed
            done.append(s)
            if seconds and elapsed>=seconds*FPS:
                break
    (dest/"subtitles.srt").write_text("\n".join(subs),encoding="utf8")
    (dest/"captions.vtt").write_text("WEBVTT\n\n"+re.sub(r"(?<=\d),(?=\d{3})",".","\n".join(subs)),encoding="utf8")
    (dest/"chapters.txt").write_text("\n".join(chapters),encoding="utf8")
    (dest/"sources.txt").write_text("\n".join(f"{k}  {v}" for k,v in sources.items()),encoding="utf8")
    (dest/"parts.txt").write_text("".join("file '../.build_tmp/"+p.name+"'\n" for p in parts),encoding="utf8")
    timeline=dict(total_frames=elapsed,scenes=done,title=title,rate=rate,fps=FPS,pacing="storytelling",
                  target_lufs=-15,api_requests=0,max_project_cost=0,backgrounds=len(set(s["bg"] for s in done)))
    dump(dest/"timeline.json",timeline)
    ff("-f","concat","-safe","0","-i","parts.txt","-i","mix.wav","-i","subtitles.srt","-c:s","mov_text","-metadata:s:s:0","language=vie","-c:v","copy","-af",
       "highpass=f=70,loudnorm=I=-15:TP=-1.5:LRA=9","-ar","48000","-c:a","aac","-b:a","144k",
       "-movflags","+faststart","pending.mp4",cwd=dest)
    report=quality_check.assess(dest/"pending.mp4",timeline,dest/"qa.json",1920,1080,FPS)
    if report["status"]=="failed":
        raise ValueError(f"QA thất bại · {report['issues'][:3]}")
    (dest/"pending.mp4").replace(dest/"film.mp4")
    audio.unlink()
    print(dest,report["status"],elapsed/FPS,flush=True)
    return dest


if __name__=="__main__":
    produce(Path(sys.argv[1]),SAMPLE.read_text(encoding="utf8"),int(sys.argv[2]),int(sys.argv[3]))

