import {useEffect, useRef, useState} from "react";
import {Mic, Play, RotateCcw} from "lucide-react";

type Catalog = {voices:string[];styles:string[];references:string[];options:string[]};
type Check = {heard:string;review:string[];similarity:number};
type Edit = { emotion?:string; speed?:number; pause?:number; emphasis?:string; before?:number; cue?:string };
export type Profile = { expression?:number; reference?:string; voice:string; style:string; names:Record<string,string>; edits:Record<string,Edit> };
type Line = Required<Edit> & {text:string};
const base = (style:string):Profile => ({voice:"Thiện Minh",style,names:{},edits:{}});
const input = "studio-input rounded-lg px-3 py-2 text-sm max-w-full min-w-0";
const button = "studio-btn-secondary rounded-lg px-3 py-2 text-sm inline-flex items-center gap-2 disabled:opacity-50";
const sample = "Đêm ấy, cả thành phố bỗng chìm trong bóng tối. Tôi cứ tưởng mình được nghỉ làm. Nhưng nếu điện không bao giờ trở lại thì sao?";
type Props = {text:string; scene?:string; value?:Profile|null; change:(profile:Profile|null)=>void; style?:string; standalone?:boolean};

export function VoicePanel({text,scene="",value,change,style="Kể chuyện",standalone=false}:Props){
  const profile = value ?? base(style);
  const [catalog,setCatalog] = useState<Catalog>({voices:[],styles:[],references:[],options:[]});
  const [slot,setSlot]=useState("Kể chuyện");
  const [check,setCheck]=useState<Check>();
  const [uploading,setUploading]=useState(false);
  async function upload(file:File){
    setUploading(true);
    setError("");
    try{
      const res=await fetch("/api/voice/reference?style="+encodeURIComponent(slot),{
        method:"POST",headers:{"Content-Type":"application/octet-stream"},body:file
      });
      if(!res.ok)throw Error("Kiểm tra bản thu và mô hình VieNeu");
      setCatalog(await res.json());
      setUrl("");
    }catch(e){setError(String(e))}
    finally{setUploading(false)}
  }
  async function verify(){
    const controller=new AbortController();
    pending.current=controller;
    setBusy("· kiểm tra phát âm");
    setError("");
    try{
      const response=await fetch("/api/voice/audit",{method:"POST",headers:{"Content-Type":"application/json"},body,signal:controller.signal});
      if(!response.ok)throw Error("Kiểm tra bộ nhận dạng tiếng Việt cục bộ");
      setCheck(await response.json());
    }catch(e){if(!controller.signal.aborted)setError(String(e))}
    finally{if(!controller.signal.aborted)setBusy("")}
  }
  const [lines,setLines] = useState<Line[]>([]);
  const [index,setIndex] = useState(0);
  const [suggestion,setSuggestion]=useState(0);
  const [previous,setPrevious] = useState<Profile|null>();
  const [error,setError] = useState("");
  const [url,setUrl] = useState("");
  const [busy,setBusy] = useState("");
  const [label,setLabel] = useState("");
  const [word,setWord] = useState("");
  const [spoken,setSpoken] = useState("");
  const [wave,setWave] = useState<number[]>([]);
  const [duration,setDuration] = useState(0);
  const player = useRef<HTMLAudioElement>(null);
  const pending = useRef<AbortController|null>(null);
  const key = scene+":"+index;
  const line = lines[index];
  const body = JSON.stringify({profile,text,scene});
  useEffect(()=>{
    fetch("/api/voice").then(r=>r.json()).then(setCatalog).catch(()=>setError("Kiểm tra kết nối Studio"));
  },[]);
  useEffect(()=>{
    setIndex(0);
    setSuggestion(0);
    setPrevious(undefined);
  },[text,scene]);
  useEffect(()=>{
    const controller = new AbortController();
    if(!value&&!standalone)return;
    setCheck(undefined);setUrl("");setError("");setBusy("");setWave([]);
    const timer = setTimeout(()=>{
      if(!text.trim()){setLines([]);return}
      fetch("/api/voice/plan",{method:"POST",headers:{"Content-Type":"application/json"},body,signal:controller.signal})
        .then(async r=>{if(!r.ok)throw Error();return r.json()})
        .then(setLines).catch(()=>{if(!controller.signal.aborted)setError("Kiểm tra lời kể và cấu hình giọng")});
    },160);
    return ()=>{clearTimeout(timer);controller.abort();pending.current?.abort()};
  },[body,text,value,standalone]);
  useEffect(()=>()=>{if(url)URL.revokeObjectURL(url)},[url]);
  function update(next:Profile|null){
    setPrevious(value??null);
    change(next);
  }
  function edit(patch:Edit){
    if(patch.speed){
      const storageKey="voice.speed."+profile.style;
      const last=localStorage.getItem(storageKey)?.split("/")??[];
      const count=+last[0]===patch.speed?+last[1]+1:1;
      localStorage.setItem(storageKey,patch.speed+"/"+count);
      setSuggestion(count>=3?patch.speed:0);
    }
    update({...profile,edits:{...profile.edits,[key]:{...profile.edits[key],...patch}}});
  }
  async function listen(voice:string,all=false,format=""){
    const controller = new AbortController();
    pending.current=controller;
    setBusy(voice);setError("");setUrl("");
    try{
      const reading = all||!line ? {text,scene,profile:{...profile,voice}} :
        {text:line.text,scene:"",profile:{...profile,voice,edits:{":0":profile.edits[key]??{}}}};
      const response=await fetch("/api/voice/listen?mp3="+(format==="mp3"),{
        method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(reading),signal:controller.signal});
      if(!response.ok)throw Error((await response.json()).detail || "Lỗi tạo giọng");
      const blob=await response.blob();
      if(controller.signal.aborted)return;
      const address=URL.createObjectURL(blob);
      if(format){
        const link=document.createElement("a");
        link.href=address;link.download="loi-ke."+format;link.click();
        setTimeout(()=>URL.revokeObjectURL(address),30000);
      }else{
        setLabel(voice);setUrl(address);
        const view=new DataView(await blob.arrayBuffer());
        const step=Math.max(2,Math.floor((view.byteLength-44)/160)*2);
        const heights=Array.from({length:80},(_,i)=>{
          let peak=0;
          for(let p=44+i*step;p<Math.min(44+(i+1)*step,view.byteLength-1);p+=2)peak=Math.max(peak,Math.abs(view.getInt16(p,true)));
          return Math.max(4,peak/32768*100);
        });
        if(!controller.signal.aborted)setWave(heights);
      }
    }catch(e){if(!controller.signal.aborted)setError(String(e))}
    finally{if(!controller.signal.aborted)setBusy("")}
  }
  return <div className="space-y-3 rounded-xl border border-[var(--studio-border)] p-4 text-sm">
    <div className="flex items-center gap-2 flex-wrap">
      <Mic size={17}/><strong>Giọng kể</strong><span className="text-xs text-[var(--studio-muted)]">VieNeu · 0đ</span>
      {!standalone&&<button type="button" className={button+" ml-auto"} onClick={()=>update(value?null:profile)}>{value?"Dùng giọng mặc định":"Bật đạo diễn giọng"}</button>}
    </div>
    {standalone&&<details>
      <summary className="cursor-pointer font-semibold">Giọng của tôi · Mèo Kể Sử</summary>
      <p className="text-xs my-2">Mẫu đã lưu trên máy · {catalog.references.join(", ")||"Chưa có"}</p>
      <div className="flex flex-wrap gap-2">
        <select aria-label="Mẫu giọng" className={input} value={slot} onChange={e=>setSlot(e.target.value)}>
          {catalog.options.map(s=><option key={s}>{s}</option>)}
        </select>
        <label className={button}>{uploading?"Đang xử lý…":"Tải mẫu WAV hoặc MP3"}
          <input type="file" className="sr-only" accept=".mp3,.wav" disabled={uploading} onChange={e=>{
            const file=e.target.files?.[0];
            if(file)void upload(file);
            e.target.value="";
          }}/>
        </label>
      </div>
      <p className="text-xs mt-2">Thu 3–60 giây. VieNeu dùng tối đa 8 giây đầu. Tải lại để thay mẫu đang chọn.</p>
    </details>}
    {(value||standalone)&&<>
      <div className="flex flex-wrap gap-2">
        {catalog.voices.map(voice=><div key={voice} className={"flex items-center rounded-lg border "+(profile.voice===voice?"border-orange-500":"border-[var(--studio-border)]")}>
          <button type="button" className="px-3 py-2" aria-pressed={voice===profile.voice} onClick={()=>update({...profile,voice})}>{voice}</button>
          <button type="button" className="p-2" aria-label={"Nghe "+voice} disabled={!!busy||!text.trim()} onClick={()=>listen(voice)}><Play size={15}/></button>
        </div>)}
        <select className={input} aria-label="Phong cách" value={profile.style} onChange={e=>update({...profile,style:e.target.value})}>
          {["Kể chuyện","Điện ảnh","Sinh tồn","Hài hước"].map(s=><option key={s}>{s}</option>)}
        </select>
      </div>
      {profile.voice==="Mèo Kể Sử"&&<div className="space-y-2">
        <div className="flex flex-wrap gap-3 items-center">
          <select className={input} aria-label="Giọng tham chiếu" value={profile.reference??""} onChange={e=>update({...profile,reference:e.target.value})}>
            <option value="">Tự chọn theo lời kể</option>
            {catalog.references.map(s=><option key={s}>{s}</option>)}
          </select>
          <label>Biểu cảm {profile.expression??100}% <input type="range" min={0} max={150} step={5} value={profile.expression??100} onChange={e=>update({...profile,expression:+e.target.value})}/></label>
          <button type="button" className={button} disabled={!!busy||!text.trim()} onClick={verify}>Kiểm tra phát âm</button>
        </div>
        {check&&<div className="rounded-lg border p-3 space-y-1">
          <p>Độ tương đồng giọng · {check.similarity.toFixed(3)} / 1</p>
          <p>{check.heard}</p>
          {check.review.length>0&&<p className="text-orange-700">Nghe lại · {check.review.join(" · ")}</p>}
        </div>}
      </div>}
      {lines.length>1&&<div className="flex flex-wrap gap-1">{lines.map((item,i)=><button type="button" key={i} title={item.text} className={i===index?"studio-btn-primary rounded-lg px-2 py-1":button} onClick={()=>setIndex(i)}>{i+1} · {item.emotion}</button>)}</div>}
      {line&&<div className="space-y-2">
        <p className="leading-6">{line.text}</p>
        <div className="flex flex-wrap gap-3 items-center">
          <select aria-label="Cảm xúc" className={input} value={profile.edits[key]?.emotion??""} onChange={e=>edit({emotion:e.target.value,speed:undefined,pause:undefined})}>
            <option value="">Tự động · {line.emotion}</option>
            {catalog.styles.map(s=><option key={s}>{s}</option>)}
          </select>
          <label> Tốc độ <input className={input+" w-20"} type="number" min={80} max={120} value={line.speed} onChange={e=>edit({speed:Math.max(80,Math.min(120,+e.target.value))})}/> %</label>
          <label> Nghỉ <input className={input+" w-20"} type="number" min={0} max={800} value={line.pause} onChange={e=>edit({pause:Math.max(0,Math.min(800,+e.target.value))})}/> ms</label>
        </div>
        {suggestion>0&&<button type="button" className={button} onClick={()=>{
          const edits={...profile.edits};
          lines.forEach((_,i)=>{
            const id=scene+":"+i;
            edits[id]={...edits[id],speed:suggestion};
          });
          update({...profile,edits});
          setSuggestion(0);
        }}>Áp dụng {suggestion}% cho cả đoạn</button>}
        <details><summary className="cursor-pointer">Nhấn từ và hiệu ứng</summary>
          <div className="flex flex-wrap gap-2 mt-2">
            <input className={input} placeholder="Từ cần nhấn" value={profile.edits[key]?.emphasis??""} onChange={e=>edit({emphasis:e.target.value})}/>
            <label>Nghỉ trước <input type="number" min={0} max={600} className={input+" w-20"} value={line.before} onChange={e=>edit({before:Math.min(600,Math.max(0,+e.target.value))})}/> ms</label>
            <select className={input} aria-label="Hiệu ứng thử nghiệm" value={line.cue} onChange={e=>edit({cue:e.target.value})}>
              <option value="">Không hiệu ứng</option><option value="cười">Cười nhẹ · Thử nghiệm</option><option value="thở dài">Thở dài · Thử nghiệm</option>
            </select>
          </div>
        </details>
      </div>}
      <div className="flex flex-wrap gap-2">
        <button type="button" className={button} disabled={!!busy||!text.trim()} onClick={()=>listen(profile.voice,true)}>Nghe toàn đoạn</button>
        <button type="button" className={button} disabled={previous===undefined} onClick={()=>{if(previous!==undefined)update(previous)}}><RotateCcw size={14}/>Hoàn tác</button>
        {standalone&&["wav","mp3"].map(f=><button type="button" key={f} className={button} disabled={!!busy||!text.trim()} onClick={()=>listen(profile.voice,true,f)}>Xuất {f.toUpperCase()}</button>)}
      </div>
      {busy&&<p role="status">Đang tạo giọng {busy}…</p>}
      {url&&<div><div className="flex justify-between"><span>{label}</span><span>{duration.toFixed(1)} giây</span></div>
        <div className="flex items-center gap-px h-9">{wave.map((h,i)=><span key={i} className="flex-1 bg-orange-500 rounded-full" style={{height:h+"%"}}/>)}</div>
        <audio className="w-full" ref={player} controls autoPlay src={url} onLoadedMetadata={e=>setDuration(e.currentTarget.duration)}/>
      </div>}
      <details><summary className="cursor-pointer">Từ điển phát âm</summary>
        <div className="flex flex-wrap gap-2 mt-2">
          <input className={input} placeholder="Từ gốc" value={word} onChange={e=>setWord(e.target.value)}/>
          <input className={input} placeholder="Cách đọc" value={spoken} onChange={e=>setSpoken(e.target.value)}/>
          <button type="button" className={button} disabled={!word.trim()||!spoken.trim()} onClick={()=>{update({...profile,names:{...profile.names,[word.trim()]:spoken.trim()}});setWord("");setSpoken("")}}>Lưu</button>
          {Object.entries(profile.names).map(([k,v])=><button type="button" key={k} className={button} onClick={()=>{const names={...profile.names};delete names[k];update({...profile,names})}}>{k} → {v} ×</button>)}
        </div>
      </details>
    </>}
    {error&&<p role="alert" className="text-red-600">{error}</p>}
  </div>;
}

export default function VoiceStudio(){
  const [text,setText]=useState(sample);
  const [profile,setProfile]=useState<Profile>(()=>{
    try{return JSON.parse(localStorage.getItem("voice.studio")||"null")??base("Kể chuyện")}
    catch{return base("Kể chuyện")}
  });
  return <main className="max-w-3xl mx-auto px-4 py-7 space-y-4">
    <h1 className="studio-section-title">Phòng thu giọng đọc</h1>
    <textarea aria-label="Lời kể" rows={6} className={input+" w-full leading-6"} value={text} onChange={e=>setText(e.target.value)}/>
    <VoicePanel standalone value={profile} text={text} change={p=>{if(p){setProfile(p);localStorage.setItem("voice.studio",JSON.stringify(p))}}}/>
  </main>;
}
