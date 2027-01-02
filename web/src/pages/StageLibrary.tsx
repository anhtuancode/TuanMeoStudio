import {useEffect,useRef,useState} from 'react';
import { LibraryHeader } from '../components/StudioSkills';
import DirectorLab from './DirectorLab';

import {catalog,Group,previewScene} from '../../../remotion/src/stage3d/catalog';
import {buildStage,disposeStage,WebGLRenderer} from '../../../remotion/src/stage3d/stage';

const labels:Record<Group,string>={
  cast:'Nhân vật',outfits:'Trang phục',expressions:'Biểu cảm',locations:'Bối cảnh',
  props:'Đạo cụ',vehicles:'Phương tiện',motions:'Động tác',interactions:'Tương tác',cameras:'Camera'
};
const normalize=(s:string)=>s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replaceAll('đ','d');
const storage='studio.stage3d.favorites.v1';
export default function StageLibrary(){
  const [usage,setUsage]=useState<Record<string,string|number|null>[]>([]);
  useEffect(()=>{fetch('/api/projects/director/tokens').then(r=>r.json()).then(setUsage).catch(()=>setUsage([]));},[]);
  const [group,setGroup]=useState<Group>('cast');
  const [query,setQuery]=useState('');
  const [index,setIndex]=useState(0);
  const [progress,setProgress]=useState(.5);
  const [playing,setPlaying]=useState(false);
  const [favorites,setFavorites]=useState<string[]>(()=>JSON.parse(localStorage.getItem(storage)??'[]'));
  const [only,setOnly]=useState(false);
  const [notice,setNotice]=useState('');
  const [layout,setLayout]=useState(0);
  const [uses,setUses]=useState<string[]>([]);
  const background=useRef<ReturnType<typeof buildStage>['background']|null>(null);
  const [light,setLight]=useState<'day'|'night'|'sunset'|'rain'>('day');
  const canvas=useRef<HTMLCanvasElement>(null);
  const renderer=useRef<WebGLRenderer|null>(null);
  const key=group+':'+index;
  useEffect(()=>{
    const r=new WebGLRenderer({canvas:canvas.current!,antialias:true});
    r.setSize(360,640,false);
    renderer.current=r;
    return ()=>{r.dispose();renderer.current=null;};
  },[]);
  useEffect(()=>{
    const {world,camera,background:group3d}=buildStage({...previewScene(group,index,progress),light,layout},background.current??undefined);
    background.current=group3d;
    renderer.current?.render(world,camera);
    world.remove(group3d);
    disposeStage(world);
  },[group,index,progress,light,layout]);
  useEffect(()=>()=>{
    if(background.current)disposeStage(background.current);
    background.current=null;
  },[group,index,light,layout]);
  useEffect(()=>{
    const controller=new AbortController();
    fetch('/api/projects/stage-usage/'+key,{signal:controller.signal})
      .then(r=>r.ok?r.json():[]).then(setUses).catch(()=>setUses([]));
    return ()=>controller.abort();
  },[key]);
  useEffect(()=>{
    if(!playing)return;
    const timer=window.setInterval(()=>setProgress(t=>(t+.04)%1),100);
    return ()=>window.clearInterval(timer);
  },[playing]);
  const items=catalog[group].map((name,id)=>({name,id})).filter(item=>
    normalize(item.name).includes(normalize(query))&&(!only||favorites.includes(group+':'+item.id)));
  function saveSelection(next:string[]){
    localStorage.setItem(storage,JSON.stringify(next));
    setFavorites(next);
  }
  function exportPack(){
    const file=new Blob([JSON.stringify({version:1,items:favorites})],{type:'application/json'});
    const link=document.createElement('a');
    link.href=URL.createObjectURL(file);
    link.download='studio-3d.json';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  }
  async function importPack(file:File){
    try{
      if(file.size>50000)throw Error();
      const pack=JSON.parse(await file.text());
      const valid=new Set(Object.entries(catalog).flatMap(([g,items])=>items.map((_,i)=>g+':'+i)));
      if(pack.version!==1||!Array.isArray(pack.items)||!pack.items.every((item:string)=>valid.has(item)))throw Error();
      saveSelection([...new Set([...favorites,...pack.items])]);
      setNotice('Đã nhập danh sách yêu thích.');
    }catch{setNotice('Gói tài nguyên không hợp lệ hoặc sai phiên bản.');}
  }
  function favorite(){
    const next=favorites.includes(key)?favorites.filter(id=>id!==key):[...favorites,key];
    saveSelection(next);
  }
  return <section className="space-y-5">
    <LibraryHeader />
    <DirectorLab/>
    <details className="studio-card p-4 text-sm">
      <summary className="cursor-pointer font-semibold text-[var(--studio-title)]">Token Gemini theo dự án</summary>
      <div className="overflow-auto mt-3">
        {usage.length===0 ? <p className="text-[var(--studio-muted)]">Chưa có số liệu Gemini.</p> : <table className="w-full text-left text-xs">
          <thead><tr className="text-[var(--studio-muted)] border-b border-[var(--studio-border)]">{['Dự án','Bước','Model','Lượt','Vào','Ra','Cache','Suy luận','Tổng'].map(label=><th key={label} className="p-2">{label}</th>)}</tr></thead>
          <tbody>{usage.map((row,i)=><tr key={i} className="border-b border-[var(--studio-border)]/60">{['project','step','model','calls','input','output','cached','thoughts','total'].map(key=><td className="p-2" key={key}>{row[key]||row[key]===0?row[key]:'—'}</td>)}</tr>)}</tbody>
        </table>}
      </div>
    </details>
    <div className="studio-segmented" role="group" aria-label="Nhóm tài nguyên 3D">
      {(Object.keys(labels) as Group[]).map(g=><button key={g} type="button"
        className={`studio-seg-item ${group===g?'studio-seg-active':''}`}
        aria-pressed={group===g} onClick={()=>{setGroup(g);setIndex(0);setQuery('');setPlaying(false);}}>
        {labels[g]} · {catalog[g].length}
      </button>)}
    </div>
    <div className="grid gap-5 md:grid-cols-[minmax(0,1fr)_320px]">
      <div>
        <div className="flex flex-wrap gap-2 mb-3">
          <input className="studio-input px-3 py-2" placeholder="Tìm tài nguyên" value={query} onChange={e=>setQuery(e.target.value)}/>
          <label className="flex gap-2 items-center"><input type="checkbox" checked={only} onChange={e=>setOnly(e.target.checked)}/>Yêu thích</label>
        </div>
        <div className="flex gap-4 mb-3 text-sm">
          <button type="button" onClick={exportPack} disabled={!favorites.length}>Xuất danh sách</button>
          <label className="cursor-pointer">Nhập danh sách<input type="file" className="sr-only" accept=".json" onChange={e=>{
            const file=e.target.files?.[0];
            if(file)void importPack(file);
            e.target.value='';
          }}/></label>
          {notice&&<span role="status">{notice}</span>}
        </div>
        <div className="grid grid-cols-2 xl:grid-cols-3 gap-2">
          {items.map(({id,name})=><button type="button" key={id} aria-pressed={id===index}
            className={'studio-card p-3 text-left '+(index===id?'ring-2 ring-orange-500':'')}
            onClick={()=>{setIndex(id);setProgress(.5);}}>{name}{favorites.includes(group+':'+id)?' ★':''}</button>)}
        </div>
        {!items.length&&<p>Không có tài nguyên phù hợp.</p>}
      </div>
      <div className="studio-card p-4 space-y-3 self-start">
        <div className="flex justify-between items-center"><strong>{catalog[group][index]}</strong>
          <button type="button" aria-pressed={favorites.includes(key)} onClick={favorite}>{favorites.includes(key)?'★ Đã lưu':'☆ Yêu thích'}</button>
        </div>
        <canvas className="w-full rounded-xl" ref={canvas}/>
        <div className="flex gap-2 items-center">
          <button type="button" onClick={()=>setPlaying(!playing)}>{playing?'Dừng':'Chạy thử'}</button>
          <input aria-label="Tiến trình" className="flex-1" type="range" min="0" max="1" step=".01" value={progress} onChange={e=>setProgress(+e.target.value)}/>
        </div>
        <select aria-label="Bố cục" className="studio-input w-full p-2" value={layout} onChange={e=>setLayout(+e.target.value)}>
          {[0,1,2,3].map(i=><option key={i} value={i}>Bố cục {i+1}</option>)}
        </select>
        {uses.length>0&&<div className="text-sm">Đã dùng trong {uses.map(slug=><a className="block underline" key={slug} href={'/projects/'+encodeURIComponent(slug)}>{slug}</a>)}</div>}
        <select className="studio-input w-full p-2" value={light} onChange={e=>setLight(e.target.value as typeof light)}>
          <option value="day">Ban ngày</option><option value="sunset">Hoàng hôn</option>
          <option value="night">Ban đêm</option><option value="rain">Trời mưa</option>
        </select>
      </div>
    </div>
  </section>;
}
