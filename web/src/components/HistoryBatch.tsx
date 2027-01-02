import {useEffect,useState} from "react";
import type {Profile} from "./VoiceStudio";

export type Episode = {
  title:string; hook:string; script:string; minutes:number; sources:Record<string,string>;
  names:Record<string,string>; voice_profile:Profile|null; approved:boolean;
};
type Row = Episode & {id:string; scenes:number; estimate:number; issue?:string};
type Job = {job:string; title:string; voice:string; seconds:number; minutes:number; state:string; message?:string; progress?:string};
type Queue = {episodes:Job[]; paused:boolean; active:boolean};
const labels:Record<string,string>={queued:"Chờ dựng",running:"Đang dựng",error:"Lỗi",done:"Đã xuất",cancelled:"Đã bỏ"};
const secondary="studio-btn-secondary rounded-xl px-3 py-2 text-sm disabled:opacity-45";
const primary="studio-btn-primary rounded-xl px-3 py-2 text-sm disabled:opacity-45";
const storageKey="msq.batch.drafts";
const newId=()=>crypto.randomUUID();

async function request(path:string,data?:unknown){
  const response=await fetch("/api/history/"+path,data?{
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)
  }:{});
  const result=await response.json();
  if(!response.ok)throw Error(typeof result.detail==="string"?result.detail:"Kiểm tra cấu trúc kịch bản và nguồn.");
  return result;
}

async function inspect(episode:Episode,id:string=newId()):Promise<Row>{
  const row={...episode,id,scenes:0,estimate:0};
  try{
    const plan=await request("plan",episode);
    return {...row,scenes:plan.scenes.length,estimate:plan.estimate};
  }catch(e){
    return {...row,approved:false,issue:String(e)};
  }
}

export default function HistoryBatch({current,load,editing,clear}:{
  current:()=>Episode; load:(episode:Episode,id:string)=>void; editing:string; clear:()=>void;
}){
  const [rows,setRows]=useState<Row[]>(()=>{
    try{return JSON.parse(localStorage.getItem(storageKey)??"[]")}catch{return []}
  });
  const [queue,setQueue]=useState<Queue>({episodes:[],paused:false,active:false});
  const [seconds,setSeconds]=useState(30);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [preview,setPreview]=useState("");
  const [open,setOpen]=useState(false);
  const [selected,setSelected]=useState<string[]>([]);
  const jobs=queue.episodes;
  const waiting=jobs.filter(j=>j.state==="queued"||j.state==="running").length;
  const ready=rows.filter(r=>r.approved&&r.id!==editing&&selected.includes(r.id));
  useEffect(()=>{
    try{localStorage.setItem(storageKey,JSON.stringify(rows))}
    catch{setError("Bộ nhớ trình duyệt đầy. Tải danh sách về trước khi rời trang.")}
  },[rows]);
  useEffect(()=>{
    let stopped=false;
    let timer:number;
    async function poll(){
      try{
        const data=await request("batch");
        if(stopped)return;
        setQueue(data);
        if(data.active||data.episodes.some((j:Job)=>j.state==="running"))timer=window.setTimeout(poll,2500);
      }catch(e){if(!stopped)setError(String(e))}
    }
    void poll();
    return ()=>{stopped=true;clearTimeout(timer)};
  },[open,queue.active]);
  async function action(fn:()=>Promise<void>){
    setBusy(true);
    setError("");
    try{await fn()}catch(e){setError(String(e))}finally{setBusy(false)}
  }
  async function save(){
    const row=await inspect(current(),editing||newId());
    setRows(old=>old.some(r=>r.id===row.id)?old.map(r=>r.id===row.id?row:r):[...old,row]);
    if(!row.approved)setSelected(old=>old.filter(id=>id!==row.id));
    if(row.approved)setSelected(old=>[...new Set([...old,row.id])]);
    clear();
    setOpen(true);
  }
  async function importFile(file:File){
    const raw=JSON.parse((await file.text()).replace(/^\uFEFF/,""));
    const list=Array.isArray(raw)?raw:raw?.episodes;
    if(!Array.isArray(list)||!list.length||list.length>50)throw Error("Chọn danh sách từ 1 đến 50 tập.");
    const imported:Row[]=[];
    for(const item of list){
      if(!item||typeof item.title!=="string"||!item.title.trim())throw Error("Tập "+(imported.length+1)+" cần tên.");
      const episode:Episode={title:item.title,hook:item.hook||"MỘT CÂU HỎI",script:item.script||"",
        sources:item.sources||{},minutes:item.minutes??20,names:item.names??{},voice_profile:item.voice_profile??null,approved:false};
      if(!episode.script&&item.text){
        const result=await request("outline",{topic:episode.title,era:item.era||"Chưa xác định",
          genre:item.genre||"Vụ án",minutes:episode.minutes,text:item.text,source:item.source||"A"});
        episode.script=result.script;
      }
      imported.push(await inspect(episode));
    }
    setRows(old=>[...old,...imported]);
  }
  async function submit(){
    const payload=ready.map(({id,issue,estimate,scenes,...episode})=>({...episode,seconds}));
    await request("batch",{episodes:payload});
    setSelected([]);
    setQueue(await request("batch"));
    setOpen(true);
  }
  async function control(name:string,job=""){
    await request("batch/"+name+"?job="+job,{});
    setQueue(await request("batch"));
  }
  function download(){
    const data=rows.map(({id,scenes,estimate,issue,...r})=>({...r,approved:false}));
    const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
    const anchor=document.createElement("a");
    anchor.href=url;
    anchor.download="mieu-su-quan.json";
    anchor.click();
    setTimeout(()=>URL.revokeObjectURL(url),3000);
  }
  return <section className="studio-card p-4 sm:p-5 space-y-3">
    <div className="flex flex-wrap items-center gap-2">
      <button className="font-semibold text-left mr-auto" aria-expanded={open} onClick={()=>setOpen(!open)}>
        Sản xuất theo lô · {rows.length} bản nháp · {waiting} đang chờ hoặc dựng
      </button>
      <button className={secondary} disabled={busy} onClick={()=>action(save)}>{editing?"Cập nhật tập trong lô":"Thêm tập đang mở"}</button>
      <button className={secondary} onClick={()=>setOpen(!open)}>{open?"Thu gọn":"Mở danh sách"}</button>
    </div>
    {error&&<p role="alert" className="studio-alert-error">{error}</p>}
    {open&&<>
      <div className="flex flex-wrap gap-2">
        <label className={secondary+" cursor-pointer"}>Nhập JSON
          <input type="file" accept=".json" className="sr-only" disabled={busy} onChange={e=>{
            const file=e.target.files?.[0];
            if(file)void action(()=>importFile(file));
            e.target.value="";
          }}/>
        </label>
        <button className={secondary} onClick={download} disabled={!rows.length}>Tải danh sách</button>
        <button className={secondary} disabled={busy||!rows.some(r=>r.approved)} onClick={()=>setSelected(rows.filter(r=>r.approved).map(r=>r.id))}>Chọn tất cả đã duyệt</button>
        <select aria-label="Chế độ dựng lô" className="studio-input px-3 py-2 rounded-xl" value={seconds} onChange={e=>setSeconds(+e.target.value)}>
          <option value={30}>Thử 30 giây</option><option value={90}>Thử 90 giây</option>
          <option value={300}>Thử 5 phút</option><option value={0}>Dựng cả tập</option>
        </select>
        <button className={primary} disabled={!ready.length||busy} onClick={()=>action(submit)}>Đưa {ready.length} tập vào hàng đợi</button>
      </div>
      {rows.length===0&&<p className="text-sm text-[var(--studio-muted)]">Nhập danh sách kịch bản hoặc thêm tập đang mở. Mở từng tập để kiểm tra nguồn, cảnh và giọng trước khi duyệt.</p>}
      {rows.map(row=><article key={row.id} className="border-t border-[var(--studio-border)] pt-3 flex flex-wrap items-center gap-3">
        <input type="checkbox" aria-label={"Chọn "+row.title} disabled={!row.approved||row.id===editing} checked={selected.includes(row.id)&&row.id!==editing}
          onChange={e=>setSelected(e.target.checked?[...selected,row.id]:selected.filter(id=>id!==row.id))}/>
        <div className="flex-1 min-w-48">
          <strong className="text-sm">{row.title}</strong>
          <p className="text-xs text-[var(--studio-muted)]">{row.scenes} cảnh · ~{Math.round(row.estimate/60*10)/10} phút · {row.voice_profile?.voice||"Thanh Bình"} · {row.id===editing?"Đang sửa":row.approved?"Đã duyệt":"Chờ duyệt"}</p>
          {row.issue&&<p className="studio-alert-error mt-1.5">{row.issue}</p>}
        </div>
        <button className={secondary} disabled={busy} onClick={()=>load(row,row.id)}>Mở để duyệt</button>
        <button className={secondary} disabled={row.id===editing} onClick={()=>setRows(old=>old.filter(r=>r.id!==row.id))}>Bỏ khỏi lô</button>
      </article>)}
      {jobs.length>0&&<div className="space-y-3 pt-3">
        <div className="flex items-center gap-3 flex-wrap">
          <strong className="mr-auto">Hàng đợi · {jobs.filter(j=>j.state==="done").length}/{jobs.length} đã xuất</strong>
          {waiting>0&&<button className={secondary} disabled={busy} onClick={()=>action(()=>control(queue.paused||!queue.active?"resume":"pause"))}>{queue.paused||!queue.active?"Tiếp tục dựng":"Tạm dừng sau tập này"}</button>}
        </div>
        {[...jobs].reverse().map(j=><article key={j.job} className="border-t border-[var(--studio-border)] pt-3 flex flex-wrap items-center gap-2">
          <div className="flex-1 min-w-48">
            <strong className="text-sm">{j.title}</strong>
            <p className="text-xs text-[var(--studio-muted)]">{labels[j.state]} · {j.voice} · {j.seconds?j.seconds+" giây thử":j.minutes+" phút"}</p>
            {j.progress&&<p className="text-xs">{j.progress}</p>}
            {j.message&&<p className="studio-alert-error mt-1.5">{j.message}</p>}
          </div>
          {j.state==="queued"&&<button className={secondary} onClick={()=>action(()=>control("cancel",j.job))}>Bỏ lượt</button>}
          {j.state==="error"&&<button className={secondary} onClick={()=>action(()=>control("retry",j.job))}>Dựng lại</button>}
          {j.state==="done"&&<>
            <button className={secondary} onClick={()=>setPreview(preview===j.job?"":j.job)}>{preview===j.job?"Đóng":"Xem video"}</button>
            <a className={secondary} href={"/api/history/batch/"+j.job+"/bundle"}>Tải bộ ZIP</a>
          </>}
          <button className={secondary} onClick={()=>action(async()=>load(await request("batch/"+j.job+"/draft"),""))}>Mở bản sao</button>
          {preview===j.job&&<video controls className="w-full rounded-xl bg-black border border-[var(--studio-border)]" src={"/api/history/"+j.job+"/file/film.mp4"}><track kind="subtitles" srcLang="vi" label="Tiếng Việt" src={"/api/history/"+j.job+"/file/captions.vtt"} default /></video>}
        </article>)}
      </div>}
    </>}
  </section>;
}
