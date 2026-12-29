import {useEffect,useRef,useState} from "react";
import {useQueryClient} from "@tanstack/react-query";
import {api} from "../../api";
import type {SceneItem} from "../../types";
import {catalog} from "../../../../remotion/src/stage3d/catalog";
import {places} from "../../../../remotion/src/stage3d/locations";
import {motions} from "../../../../remotion/src/stage3d/motion";
import {interactions} from "../../../../remotion/src/stage3d/interactions";
import {buildStage,disposeStage,WebGLRenderer,Scene} from "../../../../remotion/src/stage3d/stage";

function Preview({scene}: {scene:Scene}){
  const canvas=useRef<HTMLCanvasElement>(null);
  const renderer=useRef<WebGLRenderer|null>(null);
  const [progress,setProgress]=useState(.5);
  useEffect(()=>{
    const instance=new WebGLRenderer({canvas:canvas.current!,antialias:true});
    instance.setSize(270,480,false);
    renderer.current=instance;
    return ()=>instance.dispose();
  },[]);
  useEffect(()=>{
    const {world,camera}=buildStage({...scene,time:progress,actions:scene.actions?.map(a=>({...a,progress}))});
    renderer.current?.render(world,camera);
    disposeStage(world);
  },[progress,scene]);
  return <div className="max-w-[180px]">
    <canvas className="w-full rounded-xl" ref={canvas}/>
    <input aria-label="Thời điểm xem trước" className="w-full" type="range" value={progress} min="0" max="1" step=".01" onChange={e=>setProgress(+e.target.value)}/>
  </div>;
}

export default function StageEditor({slug,scenes,disabled,onRender}: {slug:string;scenes:SceneItem[];disabled:boolean;onRender:()=>void}){
  const qc=useQueryClient();
  const [index,setIndex]=useState(0);
  const [draft,setDraft]=useState<Scene|null>(null);
  const [saving,setSaving]=useState(false);
  const [narration,setNarration]=useState(scenes[0]?.narration??'');
  const [message,setMessage]=useState("");
  const item=scenes[index];
  const scene=draft??item?.stage3d;
  if(!scene)return null;
  const action=scene.actions?.[0];
  const selected=action?.interaction??action?.motion??'idle';
  const pair=['cash','delivery','handover','handshake'];
  const change=(next:Partial<Scene>)=>{setDraft({...scene,...next});setMessage('');};
  async function save(render=false){
    setSaving(true);
    try{
      await api.patchScene(slug,item.id,{stage3d:scene,narration,subtitle_text:narration,lang:"vi"});
      await qc.invalidateQueries({queryKey:['project',slug]});
      setDraft(null);
      setMessage('Đã lưu cảnh.');
      if(render)onRender();
    }catch(error){setMessage(String(error));}
    finally{setSaving(false);}
  }
  return <section className="studio-card p-4 space-y-3">
    <h2 className="font-bold">Duyệt cảnh 3D</h2>
    <div className="flex flex-wrap gap-2">
      {scenes.map((s,i)=><button key={s.id} disabled={saving||!!draft||narration!==item.narration} className={i===index?'studio-btn-primary rounded-lg px-3 py-2':'studio-card px-3 py-2'}
        onClick={()=>{setIndex(i);setNarration(s.narration??"");setMessage('');}}>Cảnh {i+1}</button>)}
    </div>
    <label className="block">Lời thoại<textarea className="studio-input p-2 w-full" value={narration}
      onChange={e=>{setNarration(e.target.value);setMessage('');}}/></label>
    <div className="grid gap-4 sm:grid-cols-[180px_1fr]">
      <Preview scene={scene}/>
      <div className="space-y-3">
        <label className="block">Bối cảnh<select className="studio-input w-full p-2" value={places.findIndex(p=>p[0]===scene.location)} onChange={e=>change({location:places[+e.target.value][0]})}>
          {places.map(([id,name],i)=><option key={id} value={i}>{name}</option>)}
        </select></label>
        <label className="block">Ánh sáng<select className="studio-input w-full p-2" value={scene.light} onChange={e=>change({light:e.target.value as Scene['light']})}>
          <option value="day">Ban ngày</option><option value="night">Đêm</option><option value="sunset">Hoàng hôn</option><option value="rain">Trời mưa</option>
        </select></label>
        <label className="block">Hành động<select className="studio-input w-full p-2" value={selected} onChange={e=>{
          const value=e.target.value;
          const interaction=interactions.find(v=>v===value);
          const motion=motions.find(v=>v===value);
          const actors=pair.includes(value)?[scene.actors[0],scene.actors[0]===1?0:1]:[scene.actors[0]];
          change({actors,actions:actors.map(()=>interaction?{interaction}:{motion}),camera:actors.length>1?12:3,vehicle:undefined,directions:undefined});
        }}>
          {motions.map((id,i)=><option key={id} value={id}>{catalog.motions[i]}</option>)}
          {interactions.map((id,i)=><option key={id} value={id}>{catalog.interactions[i]}</option>)}
        </select></label>
        <label className="block">Góc quay<select className="studio-input w-full p-2" value={scene.camera} onChange={e=>change({camera:+e.target.value,camera_locked:true})}>
          {catalog.cameras.map((name,i)=><option key={i} value={i} disabled={([4,12].includes(i)&&scene.actors.length!==2)||([6,7].includes(i)&&!['scan','scroll','take_phone'].includes(selected))}>{name}</option>)}
        </select></label>
        <button className="studio-btn-primary rounded-lg px-3 py-2" disabled={(!draft&&narration===item.narration)||!narration.trim()||disabled||saving} onClick={()=>save()}>Lưu cảnh 3D</button>
        <button className="studio-btn-primary rounded-lg px-3 py-2 ml-2" disabled={!narration.trim()||disabled||saving} onClick={()=>save(true)}>Lưu và dựng lại</button>
        {(draft||narration!==item.narration)&&<button className="ml-3" onClick={()=>{setDraft(null);setNarration(item.narration??"");}}>Hủy thay đổi</button>}
        <p role="status">{message}</p>
      </div>
    </div>
  </section>;
}
