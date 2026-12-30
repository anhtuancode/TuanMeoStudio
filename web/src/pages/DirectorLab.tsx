import {useEffect,useState} from 'react';
type Shot = {start:number;end:number;peak:number;light:number;contrast:number;motion:number;idle_sec:number;color:string;rms:number|null;lower_edges:number;local_px?:number;shift_px?:number[];camera?:string;character?:string;prop?:string;setting?:string;action?:string;caption?:string;note?:string};
type Reference = {id:string;name:string;seconds:number;shots:Shot[];profile:{shot_sec:number;wide:boolean;reaction:boolean};audio_peaks:number[]};
const url='/api/director/references';

export default function DirectorLab(){
  const [refs,setRefs]=useState<Reference[]>([]);
  const [id,setId]=useState('');
  const [index,setIndex]=useState(0);
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const current=refs.find(r=>r.id===id)??refs[0];
  const shot=current?.shots[index];
  useEffect(()=>{fetch(url).then(r=>r.json()).then(setRefs).catch(()=>setError('Không tải được kho.'));},[]);
  async function save(path:string, options:RequestInit){
    setBusy(true);
    setError('');
    try{
      const res=await fetch(path,options);
      const data=await res.json();
      if(!res.ok)throw Error(data.detail);
      setRefs(old=>[data,...old.filter(r=>r.id!==data.id)]);
      setId(data.id);
      if(path===url)setIndex(0);
    }catch(e){setError(String(e));}
    finally{setBusy(false);}
  }
  return <details className="studio-card p-4 space-y-3">
    <summary className="font-semibold cursor-pointer">Viral Video Lab</summary>
    <label className="block">Phân tích video trên máy · MP4, MOV, WebM tối đa 180 giây
      <input className="block mt-2" disabled={busy} type="file" accept=".mp4,.mov,.webm" onChange={e=>{
        const file=e.target.files?.[0];
        if(file){const body=new FormData();body.append('file',file);void save(url,{method:'POST',body});}
        e.target.value='';
      }}/>
    </label>
    {busy&&<p role="status">Đang xử lý…</p>}
    {error&&<p role="alert">{error}</p>}
    {shot&&<fieldset disabled={busy} className="space-y-3">
      <select aria-label="Video tham khảo" className="studio-input p-2 w-full" value={current.id} onChange={e=>{setId(e.target.value);setIndex(0);}}>
        {refs.map(r=><option value={r.id} key={r.id}>{r.name} · {r.shots.length} shot</option>)}
      </select>
      <p>Shot trung vị {current.profile.shot_sec} giây · {current.audio_peaks.length} đỉnh âm lượng</p>
      <div className="flex gap-2 overflow-x-auto">{current.shots.map((s,i)=><button className="studio-card px-2 shrink-0" aria-pressed={i===index} key={i} onClick={()=>setIndex(i)}>{s.start}–{s.end}s</button>)}</div>
      <div className="flex gap-3 flex-wrap">
        {[0,1,2].map(p=><img key={p} src={`/api/director/frames/${current.id}/${index}/${p}`} alt={['Đầu shot','Chuyển động mạnh nhất','Cuối shot'][p]} width="144" height="256"/>)}
        <div className="text-sm space-y-1">
          <p>Chuyển động {shot.motion} · Tĩnh {shot.idle_sec}s · Đỉnh {shot.peak}s</p>
          <p>Độ sáng {shot.light} · Tương phản {shot.contrast} · Màu TB {shot.color}</p>
          <p>RMS {shot.rms??'—'} · Cạnh vùng dưới {shot.lower_edges}</p>
          {shot.shift_px&&<p>Dịch hình {shot.shift_px.join(', ')} px · Cục bộ {shot.local_px} px</p>}
        </div>
      </div>
      <form className="grid gap-2 sm:grid-cols-2" key={current.id+index} onSubmit={e=>{
        e.preventDefault();const body=JSON.stringify(Object.fromEntries(new FormData(e.currentTarget)));
        void save(url+'/'+current.id+'/'+index,{method:'PUT',body,headers:{'Content-Type':'application/json'}});
      }}>
        <select aria-label="Góc máy" name="camera" className="studio-input p-2" defaultValue={shot.camera}>
          {Object.entries({'':'Chọn góc máy',wide:'Toàn cảnh',medium:'Trung cảnh',close:'Cận',reaction:'Phản ứng',insert:'Đặc tả'}).map(([k,v])=><option key={k} value={k}>{v}</option>)}
        </select>
        {(['character','prop','setting','action','caption','note'] as const).map((k,i)=><input key={k} className="studio-input p-2" name={k} defaultValue={shot[k]} placeholder={['Nhân vật','Đạo cụ','Bối cảnh','Hành động','Phụ đề','Ý đồ đạo diễn'][i]}/>)}
        <button className="studio-btn-primary rounded-lg p-2">Lưu ghi chú và phong cách</button>
      </form>
    </fieldset>}
  </details>;
}
