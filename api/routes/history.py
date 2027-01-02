"""Isolated history workspace. No project migration, remote adapters or auto-publishing."""
import io
import json
import re
import subprocess
import sys
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from api.paths import ENGINE_DIR, safe_resolve
import history_studio as hs
from history_outline import STYLES,outline,annotate

router=APIRouter(prefix="/api/history",tags=["history"])
_lock=Lock()
_active=None


from voice_director import Profile
import history_batch as batch

class Draft(BaseModel):
    voice_profile: Profile | None = None
    title:str=Field(min_length=1,max_length=128)
    hook:str=Field(default="MƯỜI HAI NGÀY",min_length=1,max_length=26)
    minutes:int=20
    script:str=Field(min_length=1,max_length=100000)
    sources:dict[str,str]
    names:dict[str,str]=Field(default_factory=dict)
    seconds:int=0
    chapter:str=""
    approved:bool=False


def reviewed(body):
    if body.minutes not in (20,25,30) or body.seconds not in (0,30,90,300):
        raise HTTPException(422,"Chọn 20, 25 hoặc 30 phút và mốc thử hợp lệ.")
    if len(body.names)>80 or any(not k.strip() or len(v)>60 for k,v in body.names.items()):
        raise HTTPException(422,"Kiểm tra từ điển phát âm.")
    try:
        rows=hs.plan(body.script,body.sources)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    if len(rows)>500 or any(len(s["narration"].split())>80 for s in rows):
        raise HTTPException(422,"Tối đa 500 cảnh, 80 tiếng mỗi cảnh.")
    if body.chapter and body.chapter not in {s["chapter"] for s in rows}:
        raise HTTPException(422,"Hồi không tồn tại.")
    return rows


class Idea(BaseModel):
    topic:str=Field(min_length=1,max_length=75)
    genre:str
    minutes:int
    era:str=Field(min_length=1,max_length=100)
    text:str=Field(default="",max_length=50000)
    source:str="A"


@router.post("/outline")
def prepare(body:Idea):
    try:
        book=outline(body.topic,body.era,body.genre,body.minutes)
        if body.text.strip():
            book["script"]=annotate(body.text,body.genre,body.source)
        return book
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@router.get("/sample")
def sample():
    a=hs.art
    return dict(title="Lệ Chi Viên · Mười hai ngày",script=hs.SAMPLE.read_text(encoding="utf8"),extra=hs.SAMPLE.with_name("le_chi_vien_extra.txt").read_text(encoding="utf8"),sources=hs.SOURCES,
                poses=a.POSES,genres=list(STYLES),inserts=hs.history_inserts.TYPES,locations=a.LOCATIONS,cast={k:v[0] for k,v in a.CAST.items()},actions=sorted(set(a.ACTIONS+a.POSES+["look","pull"])),
                shots=hs.SHOTS,moves=hs.MOVES)


@router.get("/art/{kind}/{code}")
def artwork(kind:str,code:str,light:str="day"):
    art=hs.art
    if light not in art.DAY:
        raise HTTPException(422,"Ánh sáng không hợp lệ")
    if kind=="background" and code in art.LOCATIONS:
        image=art.backdrop(code,light)
    elif kind=="character" and code in art.CAST:
        image=art.puppet(code,"neutral",light=light)
    elif kind=="pose" and code in art.POSES:
        image=art.puppet("host",code,light=light)
    elif kind=="insert" and code in hs.history_inserts.TYPES:
        scene=dict(insert=code,note="Mở đầu~Diễn biến~Kết thúc",duration=5,bg="paper")
        image=hs.history_inserts.draw(art.backdrop("paper",light),scene,4)
    else:
        raise HTTPException(404,"Không tìm thấy mẫu")
    image=image.copy()
    image.thumbnail((480,270))
    buf=io.BytesIO()
    image.save(buf,"PNG")
    return Response(buf.getvalue(),media_type="image/png",headers={"Cache-Control":"private, max-age=300"})


@router.post("/plan")
def storyboard(body:Draft):
    rows=reviewed(body)
    return dict(scenes=rows,chapters=list(dict.fromkeys(s["chapter"] for s in rows)),
                locations=sorted({s["bg"] for s in rows}),requests=0,cost=0,
                estimate=round(sum(len(s["narration"].split())/4.4+.5 for s in rows)))


@router.post("/frame")
def frame(body:Draft,index:int=0):
    rows=reviewed(body)
    if not 0<=index<len(rows):
        raise HTTPException(422,"Cảnh không tồn tại.")
    s=dict(rows[index],duration=7)
    buf=io.BytesIO()
    hs.frame(s,2,hs.art.backdrop(s["bg"],s["light"])).save(buf,"JPEG",quality=92)
    return Response(buf.getvalue(),media_type="image/jpeg")


def folder(request,job):
    if not re.fullmatch("[a-f0-9]{20}",job):
        raise HTTPException(404)
    return safe_resolve(request.app.state.paths.root/"exports"/"history",job)


@router.post("/render")
def render(body:Draft,request:Request):
    global _active
    reviewed(body)
    if not body.approved:
        raise HTTPException(422,"Duyệt nguồn và kịch bản trước khi dựng.")
    key=hs.fingerprint(body.title)[:20]
    root=folder(request,key)
    manager=getattr(request.app.state,"job_manager",None)
    with _lock:
        if _active and _active.poll() is None:
            raise HTTPException(409,"Đang dựng một tập lịch sử khác, vui lòng đợi.")
        if (root/"batch.json").exists():
            raise HTTPException(409,"Chọn tên tập khác để tránh ghi đè.")
        acquired=False
        if manager is not None:
            acquired=manager.acquire_render_slot(timeout=0.0)
            if not acquired:
                raise HTTPException(409,"Đang có tác vụ dựng video khác trên Studio, vui lòng đợi.")
        try:
            root.mkdir(parents=True,exist_ok=True)
            hs.dump(root/"draft.json",body.model_dump())
            hs.dump(root/"state.json",dict(state="running"))
            with (root/"progress.log").open("w",encoding="utf8") as log:
                _active=subprocess.Popen([sys.executable,"-X","utf8",str(ENGINE_DIR/"history_worker.py"),str(root)],
                                         stdout=log,stderr=subprocess.STDOUT)
            if manager is not None:
                manager.track_external_render("history",_active,title=body.title,stage="history_render",holds_slot=acquired)
        except Exception:
            if acquired and manager is not None:
                manager.release_render_slot()
            raise
    return {"job":key}


class BatchRequest(BaseModel):
    episodes: list[Draft] = Field(min_length=1,max_length=50)


def queue_root(request):
    return request.app.state.paths.root/"exports"/"history"


def start_queue(root,manager=None):
    global _active
    if _active and _active.poll() is None:
        return
    queued=[row for row in batch.entries(root) if row["state"] in ("queued","running")]
    if not queued:
        return
    if (root/"paused").exists():
        return
    acquired=False
    if manager is not None:
        acquired=manager.acquire_render_slot(timeout=0.0)
        if not acquired:
            return
    try:
        _active = subprocess.Popen([sys.executable,"-X","utf8",str(ENGINE_DIR/"history_worker.py"),str(root),"--batch"],
                                  stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
        if manager is not None:
            manager.track_external_render("history",_active,title=f"Lô Miêu Sử Quán ({len(queued)} tập)",stage="history_batch",holds_slot=acquired)
    except Exception:
        if acquired and manager is not None:
            manager.release_render_slot()
        raise


@router.get("/batch")
def queue_status(request:Request):
    root=queue_root(request)
    with _lock:
        rows=batch.entries(root)
        active=bool(_active and _active.poll() is None)
        return {"episodes":rows,"paused":(root/"paused").exists(),"active":active}


@router.get("/batch/{job}/bundle")
def bundle(job:str,request:Request):
    import zipfile
    root=folder(request,job)
    if not (root/"batch.json").is_file():
        raise HTTPException(404)
    result=status(job,request)
    if result["state"]!="done":
        raise HTTPException(409)
    source=safe_resolve(root,result["folder"])
    target=root/"delivery.zip"
    with _lock:
        if not target.is_file():
            tmp=root/"delivery.pending"
            with zipfile.ZipFile(tmp,"w",allowZip64=True) as archive:
                for name in sorted(_EXPORT_FILES):
                    if (source/name).is_file():
                        archive.write(source/name,name)
            tmp.replace(target)
    return FileResponse(target,filename=f"mieu-su-quan-{job}.zip")


@router.get("/batch/{job}/draft")
def batch_draft(job:str,request:Request):
    root=folder(request,job)
    if not (root/"batch.json").is_file():
        raise HTTPException(404)
    return {**batch.read(root/"draft.json"),"approved":False}


@router.post("/batch")
def submit_batch(body:BatchRequest,request:Request):
    for i,episode in enumerate(body.episodes,1):
        try:
            if not episode.approved or not episode.title.strip():
                raise HTTPException(422,"Duyệt nguồn, lời kể và hình trước khi dựng.")
            rows=reviewed(episode)
            if episode.voice_profile and episode.voice_profile.voice=="Mèo Kể Sử":
                import personal_voice
                if "Kể chuyện" not in personal_voice.references():
                    raise HTTPException(422,"Cần mẫu giọng Mèo Kể Sử trên máy.")
            if not episode.seconds and not episode.chapter:
                estimate=sum(len(row["narration"].split())/4.4+.5 for row in rows)
                if estimate < episode.minutes*60*.60:
                    raise HTTPException(422,"Kịch bản quá ngắn cho phim dài. Chọn bản thử hoặc bổ sung lời kể.")
        except HTTPException as exc:
            raise HTTPException(422,f"Tập {i} · {episode.title} · {exc.detail}") from exc
    root=queue_root(request)
    manager=getattr(request.app.state,"job_manager",None)
    with _lock:
        ids=batch.enqueue(root,[item.model_dump() for item in body.episodes])
        start_queue(root,manager=manager)
    return {"jobs":ids}


@router.post("/batch/{action}")
def control_queue(action:str,request:Request,job:str=""):
    root=queue_root(request)
    with _lock:
        root.mkdir(exist_ok=True,parents=True)
        pause=root/"paused"
        if action=="pause":
            pause.touch()
        elif action=="resume":
            pause.unlink(missing_ok=True)
        elif action in ("cancel","retry"):
            path=folder(request,job)
            if not (path/"batch.json").is_file():
                raise HTTPException(404)
            try:
                with batch.render_lock(path):
                    state=batch.read(path/"state.json")["state"]
                    worker_alive=bool(_active and _active.poll() is None)
                    if action=="cancel" and (state=="queued" or (state=="running" and not worker_alive)):
                        hs.dump(path/"state.json",{"state":"cancelled"})
                    elif action=="retry" and state=="error":
                        hs.dump(path/"state.json",{"state":"queued"})
                    else:
                        raise HTTPException(409,"Tập đang dựng hoặc đã hoàn tất.")
            except RuntimeError as exc:
                raise HTTPException(409,"Tập đang chuyển sang trạng thái dựng.") from exc
        else:
            raise HTTPException(404)
        start_queue(root,manager=getattr(request.app.state,"job_manager",None))
    return {"ok":True}


@router.get("/{job}/status")
def status(job:str,request:Request):
    root=folder(request,job)
    if not (root/"state.json").exists():
        raise HTTPException(404)
    data=json.loads((root/"state.json").read_text(encoding="utf8"))
    if data["state"]=="running" and (root/"batch.json").exists():
        return next(row for row in batch.entries(root.parent) if row["job"]==job)
    if data["state"]=="running":
        with (root/"progress.log").open("rb") as f:
            f.seek(max(0,f.seek(0,2)-600))
            data["progress"]=(f.read().decode("utf8","replace").splitlines() or ["Đang khởi động"])[-1]
        if _active and _active.poll() not in (None,0):
            data.update(state="error",message="Tiến trình bị ngắt. Dựng lại để dùng cache.")
    return data


@router.get("/{job}/file/{name}")
def file(job:str,name:str,request:Request):
    if name not in _EXPORT_FILES:
        raise HTTPException(404)
    root=folder(request,job)
    result=status(job,request)
    if result["state"]!="done":
        raise HTTPException(409)
    path=safe_resolve(root,result["folder"],name)
    if not path.is_file():
        raise HTTPException(404)
    media="video/mp4" if name.endswith(".mp4") else ("image/jpeg" if name.endswith(".jpg") else None)
    return FileResponse(path,media_type=media)


_EXPORT_FILES = {"film.mp4","subtitles.srt","timeline.json","qa.json","chapters.txt","sources.txt","thumbnail.jpg","youtube.txt","captions.vtt","contact.jpg"}


def _summarize_export(root: Path, variant: str, url_prefix: str) -> dict | None:
    mp4 = root / "film.mp4"
    if not mp4.is_file():
        return None
    qa_path = root / "qa.json"
    tl_path = root / "timeline.json"
    yt_path = root / "youtube.txt"
    qa_status = "unknown"
    duration_s = 0.0
    if qa_path.is_file():
        try:
            qa = json.loads(qa_path.read_text(encoding="utf8"))
            qa_status = str(qa.get("status") or "unknown")
            duration_s = float(qa.get("video", {}).get("duration") or 0.0)
        except Exception:
            pass
    if duration_s <= 0 and tl_path.is_file():
        try:
            tl = json.loads(tl_path.read_text(encoding="utf8"))
            if tl.get("scenes"):
                duration_s = tl["scenes"][-1]["end_frame"] / float(tl.get("fps") or 30)
        except Exception:
            pass
    title = root.parent.name
    if yt_path.is_file():
        try:
            first_line = yt_path.read_text(encoding="utf8").splitlines()[0].strip()
            if first_line:
                title = first_line.split("|")[0].strip()
        except Exception:
            pass
    elif (root.parent / "draft.json").is_file():
        try:
            title = json.loads((root.parent / "draft.json").read_text(encoding="utf8")).get("title") or title
        except Exception:
            pass
    return {
        "id": f"{root.parent.name}:{variant}",
        "folder": root.parent.name,
        "variant": variant,
        "title": title,
        "duration_s": round(duration_s, 1),
        "size_mb": round(mp4.stat().st_size / (1024 * 1024), 2),
        "qa_status": qa_status,
        "updated_at": mp4.stat().st_mtime,
        "video_url": f"{url_prefix}/film.mp4",
        "thumb_url": f"{url_prefix}/thumbnail.jpg" if (root / "thumbnail.jpg").is_file() else None,
        "captions_url": f"{url_prefix}/captions.vtt" if (root / "captions.vtt").is_file() else None,
        "srt_url": f"{url_prefix}/subtitles.srt" if (root / "subtitles.srt").is_file() else None,
        "chapters_url": f"{url_prefix}/chapters.txt" if (root / "chapters.txt").is_file() else None,
        "youtube_url": f"{url_prefix}/youtube.txt" if (root / "youtube.txt").is_file() else None,
    }


@router.get("/exports")
def list_exports(request: Request):
    """List all finished Miêu Sử Quán films from both exports/history/* and exports/<slug>/film*."""
    exports_dir = request.app.state.paths.root / "exports"
    items: list[dict] = []
    if not exports_dir.is_dir():
        return {"exports": items}
    for d in sorted(exports_dir.iterdir()):
        if not d.is_dir():
            continue
        if d.name == "history":
            for job_dir in sorted(d.iterdir()):
                if not job_dir.is_dir() or not re.fullmatch("[a-f0-9]{20}", job_dir.name):
                    continue
                st_path = job_dir / "state.json"
                if not st_path.is_file():
                    continue
                try:
                    st = json.loads(st_path.read_text(encoding="utf8"))
                    if st.get("state") == "done" and st.get("folder"):
                        sub = safe_resolve(job_dir, st["folder"])
                        item = _summarize_export(sub, st["folder"], f"/api/history/{job_dir.name}/file")
                        if item:
                            items.append(item)
                except Exception:
                    continue
        else:
            for sub in sorted(d.iterdir()):
                if sub.is_dir() and sub.name.startswith("film") and (sub / "film.mp4").is_file():
                    item = _summarize_export(sub, sub.name, f"/api/history/export/{d.name}/{sub.name}")
                    if item:
                        items.append(item)
    items.sort(key=lambda x: x["updated_at"], reverse=True)
    return {"exports": items}


@router.get("/export/{slug}/{variant}/{name}")
def export_file(slug: str, variant: str, name: str, request: Request):
    if name not in _EXPORT_FILES or not re.fullmatch(r"[a-z0-9_-]+", slug) or not re.fullmatch(r"film(?:-[a-z0-9]+)?", variant):
        raise HTTPException(404)
    path = safe_resolve(request.app.state.paths.root / "exports", slug, variant, name)
    if not path.is_file():
        raise HTTPException(404)
    media = "video/mp4" if name.endswith(".mp4") else ("image/jpeg" if name.endswith(".jpg") else None)
    return FileResponse(path, media_type=media)
