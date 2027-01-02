import {useEffect, useRef, useState} from "react";
import {Link} from "react-router-dom";
import HistoryBatch, {type Episode} from "../components/HistoryBatch";
import {SkillPicker} from "../components/StudioSkills";
import {backgrounds} from "./SkillLibraryPage";
import {useSkillHelp} from "../components/SkillHelp";

type Book = {genres:string[]; inserts:string[]; extra:string; title:string; script:string; sources:Record<string,string>; cast:Record<string,string>; locations:string[]; actions:string[]; shots:string[]; moves:string[]};
import {VoicePanel, type Profile} from "../components/VoiceStudio";
type Scene = {id:string;light:string;insert?:string;chapter:string; narration:string; cast:string[]; bg:string; action:string; shot:string; move:string; source:string};
type Plan = {chapters:string[]; scenes:Scene[]; estimate:number; locations:string[]};
type Job = {state:string; progress?:string; message?:string};

async function request(path:string,body?:unknown) {
  const r=await fetch("/api/history/"+path,body ? {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)} : {});
  if(!r.ok){
    const detail=(await r.json()).detail;
    throw Error(Array.isArray(detail)?detail.map(e=>e.loc.join(" · ")+" "+e.msg).join(", "):String(detail||r.statusText));
  }
  return r;
}
const field="studio-input w-full px-3 py-2 text-sm";
const button="studio-btn-primary rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-40";

export default function HistoryStudioPage({standalone=false}:{standalone?:boolean}){
  const help=useSkillHelp("history");
  const sceneEdit=useRef(false);
  useEffect(()=>{
    if(help.common==="sources"||help.common==="names")document.getElementById("history-settings")?.setAttribute("open","");
  },[help.common]);
  const [book,setBook]=useState<Book>();
  const [topic,setTopic]=useState("");
  const [era,setEra]=useState("");
  const [genre,setGenre]=useState("Vụ án");
  const [plain,setPlain]=useState("");
  const [citation,setCitation]=useState("");
  const [outline,setOutline]=useState<{title:string;hook:string;parts:{title:string;start:number}[];locations:string[]}>();
  const [editing,setEditing]=useState("");
  function loadEpisode(episode:Episode,id:string){
    if(script && !confirm("Mở tập đã chọn? Hãy lưu bản nháp hiện tại vào lô trước khi chuyển tập."))return;
    setEditing(id);
    setTitle(episode.title);
    setHook(episode.hook);
    setMinutes(episode.minutes);
    setScript(episode.script);
    setSources(JSON.stringify(episode.sources,null,2));
    setNames(JSON.stringify(episode.names,null,2));
    setReading(episode.voice_profile);
    setApproved(false);
    setPlan(undefined);
    setIndex(0);
    setOutline(undefined);
    document.getElementById("history-title")?.focus();
  }
  const [title,setTitle]=useState("");
  const [hook,setHook]=useState("MƯỜI HAI NGÀY");
  const [reading,setReading]=useState<Profile|null>(null);
  const [script,setScript]=useState("");
  const [minutes,setMinutes]=useState(20);
  const [sources,setSources]=useState("");
  const [names,setNames]=useState("{}");
  const [plan,setPlan]=useState<Plan>();
  const [index,setIndex]=useState(0);
  const [outlineError,setOutlineError]=useState("");
  const [approved,setApproved]=useState(false);
  const [frame,setFrame]=useState("");
  const [error,setError]=useState("");
  const [job,setJob]=useState(()=>localStorage.getItem("msq.job")||"");
  const [info,setInfo]=useState<Job>();
  const [busy,setBusy]=useState(false);
  useEffect(()=>{
    request("sample").then(r=>r.json()).then((v:Book)=>{
      setBook(v);
      let data;
      try{data=JSON.parse(localStorage.getItem("msq.script")||"null")}catch{setError("Bản nháp bị lỗi. Đã mở tập mẫu.")}
      setEditing(data?.editing??"");
      setReading(data?.voice_profile??null);
      setTitle(data?.title??v.title);setScript(data?.script??v.script);
      setSources(data?.sources??JSON.stringify(v.sources,null,2)); setMinutes(data?.minutes??20);
      setNames(data?.names??"{}");setHook(data?.hook??"MƯỜI HAI NGÀY");
    }).catch(e=>setError(String(e)));
  },[]);
  useEffect(()=>{
    if(!book)return;
    setError("");
    setApproved(false);help.clear();
    if(!sceneEdit.current){setPlan(undefined);setFrame("");setIndex(0)}
    sceneEdit.current=false;
  },[book,title,script,sources,minutes,names,hook]);
  useEffect(()=>{
    if(!book)return;
    try{localStorage.setItem("msq.script",JSON.stringify({title,script,sources,minutes,names,hook,voice_profile:reading,editing}))}catch{setError("Trình duyệt không lưu được bản nháp.")}
  },[book,title,script,sources,minutes,names,hook,reading,editing]);
  useEffect(()=>{
    if(!job)return;
    let off=false;
    let timer:number;
    const poll=()=>request(job.split("?")[0]+"/status").then(r=>r.json()).then((v:Job)=>{
      if(off)return;
      setInfo(v);
      if(v.state==="error"&&v.message){setError(v.message);help.report(v.message)}
      if(v.state==="running")timer=window.setTimeout(poll,2000);
    }).catch(e=>setError(String(e)));
    poll();
    return ()=>{off=true;clearTimeout(timer)};
  },[job]);
  function draft(){
    function parse(value:string,label:string){
      try{
        const data=JSON.parse(value);
        if(!data||Array.isArray(data)||typeof data!=="object"||Object.values(data).some(v=>typeof v!=="string"))throw Error();
        return data;
      }catch{throw Error(label+" cần là JSON gồm các cặp mã và nội dung.")}
    }
    return {title,script,minutes,hook,voice_profile:reading,names:parse(names,"Từ điển phát âm"),sources:parse(sources,"Nguồn"),approved};
  }
  useEffect(()=>{
    if(!plan)return;
    let off=false;
    let url="";
    setFrame("");
    const timer=window.setTimeout(()=>request("frame?index="+index,draft()).then(r=>r.blob()).then(blob=>{
      if(!off){url=URL.createObjectURL(blob);setFrame(url)}
    }).catch(e=>{if(!off)setError(String(e))}),120);
    return ()=>{off=true;clearTimeout(timer);if(url) URL.revokeObjectURL(url)};
  },[index,plan]);
  async function prepare(accept=false){
    setOutlineError("");
    try{
      const v=await (await request("outline",{topic,era,genre,minutes,text:accept?plain:""})).json();
      if(!accept){setOutline(v);return}
      if(!v.script||!citation.trim())throw Error("Điền lời kể và trích dẫn nguồn");
      if(script&&!confirm("Thay bản nháp hiện tại bằng tập mới?"))return;
      setEditing("");setReading(null);setTitle(v.title);setHook(v.hook);setScript(v.script);setNames("{}");setApproved(false);
      setSources(JSON.stringify({A:citation,Q:"Bình luận",G:"",era},null,2));
    }catch(e){setOutlineError(String(e).replace(/^Error: /,""))}
  }
  async function run(seconds:number,chapter=""){
    setError("");help.clear();setBusy(true);
    try {
      if(seconds===-1){
        setPlan(await (await request("plan",draft())).json());
        requestAnimationFrame(()=>document.getElementById("history-review")?.scrollIntoView({block:"start"}));
      }else{
        const v=await (await request("render",{...draft(),seconds,chapter})).json();
        const current=v.job+"?"+Date.now();
        localStorage.setItem("msq.job",current);
        setInfo({state:"running"});setJob(current);
      }
    } catch(e){setError(String(e));help.report(String(e))} finally{setBusy(false)}
  }
  const fieldIssue=help.issue??help.common;
  const feedback=<div className="space-y-2">
    {error&&<p role="alert" className="studio-alert-error">{error.replace(/^Error: /,"")}</p>}
    {help.guide&&<div className="studio-alert-info flex flex-wrap items-center justify-between gap-2">
      {help.guide}
      <button className="text-xs font-semibold text-[var(--studio-accent)] hover:underline" onClick={help.reset}>Xóa ghi nhớ lỗi</button>
    </div>}
  </div>;
  const scene=plan?.scenes[index];
  async function updateScene(bg:string,light:string){
    if(!scene||busy||scene.bg===bg&&scene.light===light)return;
    let number=-1;
    const next=script.split("\n").map(row=>{
      if(!row.trim()||row.trim().startsWith("#")||++number!==index)return row;
      return row.replace(/^\s*\S+\s+\S+/,bg+" "+light);
    }).join("\n");
    setBusy(true);
    try{
      const updated:Plan=await (await request("plan",{...draft(),script:next})).json();
      sceneEdit.current=true;
      setScript(next);
      setPlan(updated);
      setApproved(false);
      setError("");
      setFrame("");
      help.clear();
    }catch(e){setError(String(e));help.report(String(e))}
    finally{setBusy(false)}
  }
  const files="/api/history/"+job.split("?")[0]+"/file/";
  const running=busy||info?.state==="running";
  return <div className="space-y-5">
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">Miêu Sử Quán</h1>
        <p className="text-[13.5px] text-[var(--studio-muted)] mt-1">Hoạt hình lịch sử · 16:9 · Dựng tại máy · API 0đ</p>
      </div>
      <Link to="/library/history" className="studio-btn-secondary px-4 py-2.5 rounded-xl text-[13px] font-medium">Kho 2D Miêu Sử Quán</Link>
    </header>
    {!standalone&&<SkillPicker active="history"/>}
    <HistoryBatch current={draft} load={loadEpisode} editing={editing} clear={()=>setEditing("")}/>
    <fieldset disabled={busy} className="studio-card min-w-0 space-y-5 p-5 sm:p-6">
    {fieldIssue&&["title","hook","minutes"].includes(fieldIssue)&&feedback}
    <div className="grid gap-4 md:grid-cols-[2fr_1fr_140px]">
      <label className="studio-label">Tên tập<input id="history-title" maxLength={128} className={field} value={title} onChange={e=>setTitle(e.target.value)}/></label>
      <label className="studio-label">Chữ ảnh bìa<input id="history-hook" className={field} maxLength={26} value={hook} onChange={e=>setHook(e.target.value)}/></label>
      <label className="studio-label">Thời lượng<select id="history-minutes" className={field} value={minutes} onChange={e=>{setMinutes(+e.target.value);setOutline(undefined)}}>{[20,25,30].map(m=><option value={m} key={m}>{m} phút</option>)}</select></label>
    </div>
    <div className="grid gap-3 md:grid-cols-2">
    <details className="rounded-xl border border-[var(--studio-border)] bg-[var(--studio-surface-2)]/40 p-4 open:space-y-3">
      <summary className="cursor-pointer text-[13.5px] font-semibold text-[var(--studio-title)]">Tập mới · Tạo dàn ý và chia cảnh từ lời kể</summary>
      <div className="grid gap-2.5 md:grid-cols-3 pt-1">
        <input aria-label="Chủ đề mới" placeholder="Chủ đề" className={field} value={topic} onChange={e=>{setTopic(e.target.value);setOutline(undefined)}}/>
        <input aria-label="Thời kỳ" placeholder="Địa điểm, thời kỳ" className={field} value={era} onChange={e=>{setEra(e.target.value);setOutline(undefined)}}/>
        <select aria-label="Thể loại" className={field} value={genre} onChange={e=>{setGenre(e.target.value);setOutline(undefined)}}>{book?.genres?.map(g=><option key={g}>{g}</option>)}</select>
      </div>
      {outlineError&&<p role="alert" className="studio-alert-error">{outlineError}</p>}
      <button className={button} disabled={!topic||!era} onClick={()=>prepare()}>Lên dàn ý {minutes} phút</button>
      {outline&&<div className="space-y-2.5 pt-2 border-t border-[var(--studio-border)]">
        <p className="font-semibold text-[var(--studio-title)]">{outline.title} · {outline.hook}</p>
        <p className="text-xs text-[var(--studio-muted)]">Nền gợi ý · {outline.locations.join(", ")}</p>
        <ol className="text-sm space-y-1 text-[var(--studio-text)] pl-4 list-decimal">{outline.parts.map(p=><li key={p.start}>{Math.floor(p.start/60)}:{String(p.start%60).padStart(2,"0")} · {p.title}</li>)}</ol>
        <p className="text-xs text-[var(--studio-muted)]">Khung gợi ý theo thể loại. Kiểm tra lại vai, cảnh và mã nguồn sau khi chia tự động.</p>
        <input className={field} placeholder="Nguồn A · tác giả, trang hoặc URL" value={citation} onChange={e=>setCitation(e.target.value)}/>
        <textarea className={field} rows={4} placeholder="Lời kể đã duyệt, dùng # để chia hồi" value={plain} onChange={e=>setPlain(e.target.value)}/>
        <button className={button} onClick={()=>prepare(true)}>Duyệt dàn ý và chia cảnh</button>
      </div>}
    </details>
    <details id="history-settings" className="rounded-xl border border-[var(--studio-border)] bg-[var(--studio-surface-2)]/40 p-4 open:space-y-3">
      <summary className="cursor-pointer text-[13.5px] font-semibold text-[var(--studio-title)]">Nguồn, phát âm & mã dựng</summary>
      <p className="text-xs text-[var(--studio-muted)] leading-5">Mỗi hồi bắt đầu bằng <code>#</code>. Nguồn <code>Q</code> dành cho bình luận.</p>
      <code className="block rounded-lg bg-[var(--studio-input)] border border-[var(--studio-border)] px-3 py-2 text-xs text-[var(--studio-accent)] overflow-x-auto">garden night king shot=wide move=push sad A | Lời kể</code>
      <p className="text-xs text-[var(--studio-muted)] leading-5">Địa điểm · {book?.locations.join(", ")}<br/>Ánh sáng · day, dusk, candle, night<br/>Vai · {Object.entries(book?.cast||{}).map(([k,v])=>k+" ("+v+")").join(", ")}<br/>Động tác · {book?.actions.join(", ")}<br/>Máy · {book?.shots.join(", ")}<br/>Di chuyển · {book?.moves.join(", ")}</p>
      <p className="text-xs text-[var(--studio-muted)] leading-5">Thẻ minh họa: <code>paper day insert=timeline note=Mở_đầu~Kết_thúc look Q</code>. Mẫu: {book?.inserts?.join(", ")}.</p>
      {fieldIssue==="sources"&&feedback}
      <label className="studio-label">Nguồn theo mã<textarea id="history-sources" rows={6} className={field+" font-mono text-xs"} value={sources} onChange={e=>setSources(e.target.value)}/></label>
      {fieldIssue==="names"&&feedback}
      <label className="studio-label">Từ điển phát âm JSON<textarea id="history-names" rows={2} className={field+" font-mono text-xs"} value={names} onChange={e=>setNames(e.target.value)}/></label>
    </details>
    </div>
    <section className="space-y-2.5"><div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="studio-section-title">Kịch bản hai cột</h2>
        <div className="flex flex-wrap gap-3 text-xs">
          <button className="text-[var(--studio-muted)] hover:text-[var(--studio-accent)] transition-colors disabled:opacity-40" disabled={!book||script!==book.script} onClick={()=>{if(book){setScript(script.replace("# Mảnh giấy còn để trắng",book.extra+"\n# Mảnh giấy còn để trắng"));setMinutes(25)}}}>+ Thêm 2 hồi mẫu (25–30p)</button>
          <button className="text-[var(--studio-muted)] hover:text-[var(--studio-title)] transition-colors" onClick={()=>{if(book&&confirm("Thay bản nháp hiện tại bằng tập mẫu?")){setEditing("");setReading(null);setTitle(book.title);setScript(book.script);setSources(JSON.stringify(book.sources,null,2));setNames("{}");setMinutes(20);setHook("MƯỜI HAI NGÀY")}}}>Khôi phục mẫu</button>
        </div>
      </div>
      {fieldIssue==="script"&&feedback}
      <textarea readOnly={busy} id="history-script" aria-label="Kịch bản hai cột" rows={9} className={field+" leading-6 font-mono text-[13px]"} value={script} onChange={e=>setScript(e.target.value)}/>
      <div className="flex flex-wrap items-center gap-3">
        <button className={button} disabled={busy||!script} onClick={()=>run(-1)}>Kiểm tra & xem phân cảnh</button>
      </div>
    </section>
    {!fieldIssue&&error&&feedback}
    </fieldset>
    {plan&&scene&&<section id="history-review" className="studio-card p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="studio-section-title">Duyệt phân cảnh</h2>
        <div className="flex flex-wrap gap-1.5">
          <span className="studio-badge">{plan.chapters.length} hồi</span>
          <span className="studio-badge">{plan.scenes.length} cảnh</span>
          <span className="studio-badge">{plan.locations.length} nền</span>
          <span className="studio-badge">~{Math.round(plan.estimate/60)} phút</span>
        </div>
      </div>
      <div className="grid gap-5 md:grid-cols-[2fr_1fr]">
        <div className="space-y-2.5"><div className="aspect-video bg-[var(--studio-surface-2)] rounded-xl overflow-hidden border border-[var(--studio-border)]">{frame&&<img src={frame} alt="Khung hình minh họa" className="w-full h-full object-cover"/>}</div>
          <input className="w-full accent-[var(--studio-accent)]" aria-label="Chọn cảnh" type="range" min={0} max={plan.scenes.length-1} value={index} onChange={e=>setIndex(+e.target.value)}/></div>
        <div className="space-y-3">
          <select aria-label="Chọn hồi" className={field} value={scene.chapter} onChange={e=>setIndex(plan.scenes.findIndex(s=>s.chapter===e.target.value))}>{plan.chapters.map(c=><option key={c}>{c}</option>)}</select>
          <div className="flex gap-2 items-center">
            <button className="studio-btn-secondary rounded-xl px-3 py-2 text-xs font-medium disabled:opacity-40" disabled={!index} onClick={()=>setIndex(index-1)}>Trước</button>
            <input className="studio-input min-w-0 w-20 px-2.5 py-2 text-sm text-center" aria-label="Số cảnh" type="number" min={1} max={plan.scenes.length} value={index+1} onChange={e=>setIndex(Math.max(0,Math.min(plan.scenes.length-1,Number(e.target.value)-1)))}/>
            <button className="studio-btn-secondary rounded-xl px-3 py-2 text-xs font-medium disabled:opacity-40" disabled={index===plan.scenes.length-1} onClick={()=>setIndex(index+1)}>Sau</button>
            <span className="text-xs text-[var(--studio-muted)] ml-auto">/ {plan.scenes.length}</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <span className="studio-badge">Nguồn {scene.source}</span>
            <span className="studio-badge">{scene.bg}</span>
            <span className="studio-badge">{scene.shot}</span>
            <span className="studio-badge">{scene.move}</span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <label className="studio-label">Bối cảnh
              <select className={field} value={scene.bg} disabled={busy} onChange={e=>updateScene(e.target.value,scene.light)}>
                {book?.locations.map(bg=><option key={bg} value={bg}>{backgrounds[bg]??bg}</option>)}
              </select>
            </label>
            <label className="studio-label">Ánh sáng
              <select className={field} value={scene.light} disabled={busy} onChange={e=>updateScene(scene.bg,e.target.value)}>
                <option value="day">Ngày</option><option value="dusk">Chiều</option>
                <option value="night">Đêm</option><option value="candle">Ánh nến</option>
              </select>
            </label>
          </div>
          <VoicePanel text={scene.narration} scene={scene.id} style="Điện ảnh" value={reading} change={p=>{
            setReading(p);
            setApproved(false);
          }}/>
          {!reading&&<p className="text-[15px] leading-6 text-[var(--studio-title)]">{scene.narration}</p>}
          <p className="text-xs text-[var(--studio-muted)]">{scene.insert || scene.cast.join(" + ")} · {scene.action}</p>
          <button className="text-xs font-semibold text-[var(--studio-accent)] hover:underline" onClick={()=>help.focus("script",index+1)}>Sửa dòng này trong kịch bản</button>
        </div>
      </div>
      <div className="pt-3 border-t border-[var(--studio-border)] space-y-3">
      <label className="flex items-center gap-2.5 text-sm text-[var(--studio-text)] cursor-pointer"><input type="checkbox" className="accent-[var(--studio-accent)] w-4 h-4" checked={approved} onChange={e=>setApproved(e.target.checked)}/>Đã đối chiếu nguồn, duyệt kịch bản và hình minh họa</label>
      <div className="flex flex-wrap gap-2">
        {[30,90,300].map(n=><button className="studio-btn-secondary rounded-xl px-3.5 py-2 text-sm font-medium disabled:opacity-40" key={n} disabled={!approved||running} onClick={()=>run(n)}>{n===300?"Thử 5 phút":"Thử "+n+" giây"}</button>)}
        <button className="studio-btn-secondary rounded-xl px-3.5 py-2 text-sm font-medium disabled:opacity-40" disabled={!approved||running} onClick={()=>run(0,scene.chapter)}>Dựng hồi đang chọn</button>
        <button className={button} disabled={!approved||running} onClick={()=>run(0)}>Dựng cả tập</button>
        {editing&&<button className="studio-btn-secondary rounded-xl px-3 py-2 text-sm" onClick={()=>window.scrollTo({top:0,behavior:"smooth"})}>Về danh sách lô để lưu</button>}
      </div>
      </div>
    </section>}
    {info&&<section className="studio-card p-5 sm:p-6 space-y-3">
      <h2 className="studio-section-title">Lần dựng gần nhất</h2>
      {info.state==="running"?<p className="studio-alert-info">{info.progress||"Đang dựng…"}</p>:info.state==="error"?<p className="studio-alert-error">{info.message}</p>:<>
        <video src={files+"film.mp4?v="+(job.split("?")[1]||"latest")} controls className="w-full rounded-xl border border-[var(--studio-border)] bg-black"><track kind="subtitles" srcLang="vi" label="Tiếng Việt" src={files+"captions.vtt"} default /></video>
        <div className="flex flex-wrap gap-2">{["film.mp4","subtitles.srt","chapters.txt","sources.txt","qa.json","timeline.json","thumbnail.jpg","youtube.txt"].map(n=><a key={n} download href={files+n} className="studio-file-chip">{n}</a>)}</div>
      </>}
    </section>}
  </div>
}
