import {VoicePanel, type Profile} from "../VoiceStudio";
import { useState, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api";
import type { JobRecord, ProjectDetail, SceneItem } from "../../types";

export default function SurvivalReview({detail, job}: { detail: ProjectDetail; job?: JobRecord }) {
  const { slug, project, survival_plan: plan } = detail;
  const video = detail.output_url || detail.localizations?.vi?.output_url;
  const client = useQueryClient();
  const player = useRef<HTMLVideoElement>(null);
  const [readings,setReadings]=useState<Record<string,Profile|null>>({});
  const [texts,setTexts]=useState<Record<string,string>>({});
  const [chapter, setChapter] = useState(1);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [preview, setPreview] = useState("");
  const running = job && ["RUNNING", "PENDING", "QUEUED"].includes(job.status);
  const failed = job && ["FAILED", "CANCELLED", "INTERRUPTED"].includes(job.status);
  const scenes = project.scenes.filter(s => s.chapter === chapter);
  const chapters = project.scenes.filter((s, i, all) => s.chapter !== all[i-1]?.chapter);
  const time = (id: string) => plan?.shots?.find(s => s.id === id)?.start;
  const display = (sec: number) => Math.floor(sec/60) + ":" + String(Math.floor(sec%60)).padStart(2, "0");
  const progress = job?.logs?.split("\n").filter(l => l.startsWith("[PROGRESS]")).at(-1);
  const act = async (fn: () => Promise<unknown>) => {
    setPending(true);
    setError("");
    try {
      await fn();
      await client.invalidateQueries({queryKey: ["jobs"]});
      await client.invalidateQueries({queryKey: ["project", slug]});
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  };
  const sHasReading = (id:string) => Object.hasOwn(readings,id);
  const save = (scene: SceneItem, form: FormData) => {
    const actors = scene.stickman_overlay?.map((a, i) => ({
      ...a, expression: String(form.get("expression"+i)), pose: i ? a.pose : String(form.get("pose")),
    }));
    return act(() => api.patchScene(slug, scene.id, {
      ...(sHasReading(scene.id)?{voice_profile:readings[scene.id]}:{}),
      active_speaker_id: String(form.get("speaker")), motion: String(form.get("motion")),
      survival_action: String(form.get("action")), survival_detail: String(form.get("detail")),
      narration: String(form.get("narration")), location_id: String(form.get("location")), stickman_overlay: actors,
    }));
  };
  const show = (scene: SceneItem, span = "scene") => act(async () => {
    const result = await api.previewScene(slug, scene.id, "ass", span);
    setPreview(result.preview_url);
    window.scrollTo({top: 0, behavior: "smooth"});
  });
  return <div className="space-y-5">
    <Link to="/new" className="text-sm underline">Tạo video</Link>
    <section className="studio-card p-5 space-y-4">
      <h1 className="text-xl font-bold">{project.meta?.title}</h1>
      <p>Người Que Sinh Tồn · 16:9 · {Number(project.meta?.targetDurationSec)/60} phút · 0đ</p>
      {plan?.shots && <p>{display(plan.seconds)} · {plan.backgrounds} nền · {plan.reused} lượt dùng lại · {plan.requests}/{plan.limit} lượt tạo ảnh</p>}
      {running && <div role="status">{job.progress_pct}% · {progress?.replace(/^\[PROGRESS\] \d+% /,"")}
        <button className="ml-4 underline" onClick={()=>act(()=>api.cancelJob(job.id))}>Tạm dừng sau cảnh</button>
      </div>}
      {(error || failed) && <p role="alert" className="text-red-600">{error || job?.error}</p>}
      {detail.needs_rerender && <p>Đã sửa kịch bản. Dựng lại để cập nhật MP4.</p>}
      {preview && <video controls autoPlay className="w-full aspect-video" src={preview} />}
      {project.meta?.version !== 3 && <button className="underline" disabled={running || pending}
        onClick={()=>act(()=>api.upgradeSurvival(slug))}>Nâng cấp kịch bản và lưu bản sao</button>}
      {video && <video ref={player} className="aspect-video w-full bg-black rounded-xl" src={video+'?v='+(detail.qa_report?.video_sha256 || '')} controls />}
      <div className="flex items-center flex-wrap gap-4">
        {!running && <button disabled={pending} className="studio-btn-primary px-4 py-2 rounded-xl"
          onClick={()=>act(()=>api.triggerFullAuto(slug))}>{failed ? "Tiếp tục" : video ? "Dựng lại" : "Dựng phim"}</button>}
        {!running && scenes.length > 0 && [["hook","Mở đầu"],["ending","Đoạn kết"],["chapter","Chương này"]].map(([span,label]) =>
          <button key={span} disabled={pending} className="underline" onClick={()=>show(scenes[0],span)}>Xem thử {label}</button>)}
        {video && <><a href={video} download className="underline">Tải MP4</a>
          <a href={`/api/projects/${encodeURIComponent(slug)}/media/chapters.txt`} download className="underline">Tải mốc chương</a>
          <span>QA {detail.qa_report?.status}</span></>}
      </div>
    </section>
    {!!detail.qa_report?.issues?.length && <section className="studio-card p-4 space-y-2">
      <h2 className="font-semibold">Cảnh cần kiểm tra</h2>
      {detail.qa_report.issues.map((issue,i)=><div key={i} className="flex gap-3 flex-wrap">
        <span>{issue.type === "survival_still" ? "Đứng hình quá 5 giây" : issue.type === "survival_repeat" ? "Lặp bố cục" : issue.type}</span>
        {issue.scene_ids?.map(id=><button key={id} type="button" className="underline" disabled={pending || running}
          onClick={()=>{const scene=project.scenes.find(s=>s.id===id); if(scene){setChapter(scene.chapter || 1); void show(scene)}}}>{id}</button>)}
      </div>)}
    </section>}
    <div className="flex gap-2 flex-wrap">
      {chapters.map(s => <button key={s.id} aria-pressed={chapter === s.chapter}
        className="rounded-lg px-3 py-2 border aria-pressed:bg-[var(--studio-title)] aria-pressed:text-[var(--studio-bg)]"
        onClick={()=>{setChapter(s.chapter!); if(player.current) player.current.currentTime = time(s.id) || 0}}>
        {s.chapter}. {s.chapter_title} {time(s.id) != null && display(time(s.id)!)}
      </button>)}
    </div>
    {scenes.map(s => <form key={s.id} className="studio-card p-4 grid md:grid-cols-[220px_1fr] gap-4"
      onSubmit={e=>{e.preventDefault(); void save(s,new FormData(e.currentTarget))}}>
      {s.image_url ? <img loading="lazy" className="w-full rounded-lg" src={s.image_url} alt={s.id}/> : <span>{s.id}</span>}
      <fieldset className="space-y-2" disabled={running || pending}>
        <p className="text-sm">{s.id} · {s.survival_state && s.survival_hud?.resources.length && `Ngày ${s.survival_state.day} · ${s.survival_state.water} chai · Pin ${s.survival_state.battery}%`}{s.event && ` · ${s.event}`}</p>
        <VoicePanel text={texts[s.id]??s.narration??""} scene={s.id} style="Sinh tồn"
          value={sHasReading(s.id)?readings[s.id]:s.voice_profile??(s.active_speaker_id==="mai"?null:project.meta?.voice_profile)}
          change={p=>setReadings(old=>({...old,[s.id]:p}))}/>
        <textarea className="studio-input w-full p-2" name="narration" rows={3} required value={texts[s.id]??s.narration??""} onChange={e=>setTexts(old=>({...old,[s.id]:e.target.value}))}/>
        <div className="flex flex-wrap gap-3">
          <select aria-label="Người nói" name="speaker" defaultValue={s.active_speaker_id} className="studio-input p-2">
            {s.stickman_overlay?.map(a=><option key={a.character_id} value={a.character_id}>{a.character_id==="host"?"Anh trai":"Mai"}</option>)}
          </select>
          {s.stickman_overlay?.map((a,i)=><select key={a.character_id} aria-label={"Biểu cảm "+a.character_id} name={"expression"+i} defaultValue={a.expression} className="studio-input p-2">
            {Array.from(new Set([a.expression,"neutral","scared","exhausted","teary","happy","focused","confused","startled"])).map(x=><option key={x} value={x}>{i?"Mai":"Anh"} · {x}</option>)}
          </select>)}
          {([["detail","Cận cảnh",s.detail,["phone","call","water","signal","map","notebook","letter","radio","clock","tap","calendar","note","river","city","power","fan","blackout","cta"]],
             ["action","Hành động",s.action,["walk","run","knock","write","carry","look","point","rest","talk","wait"]],
             ["motion","Máy quay",s.motion,["static","slow_zoom_in","pan_right","pan_left","zoom_out"]]] as const).map(([name,label,value,options])=>
            <select key={name} aria-label={label} name={name} defaultValue={value || ""} className="studio-input p-2">
              {name !== "motion" && <option value="">{label} · Tắt</option>}
              {options.map(x=><option key={x} value={x}>{label} · {x}</option>)}
            </select>)}
          <select aria-label="Bối cảnh" name="location" defaultValue={s.location_id} className="studio-input p-2">
            {Array.from(new Set(project.scenes.map(x=>x.location_id))).map(id=><option key={id}>{id}</option>)}
          </select>
          <select aria-label="Tư thế" name="pose" defaultValue={s.stickman_overlay?.[0]?.pose} className="studio-input p-2">
            <option value="standing">Đứng</option><option value="sitting">Ngồi</option><option value="shrug">Nhún vai</option><option value="panicking">Hoảng sợ</option>
            <option value="leaning">Nghiêng người</option><option value="pointing_side">Chỉ sang bên</option>
            <option value="pointing_up">Chỉ lên</option><option value="pushing">Đẩy</option>
            <option value="celebrating">Vui mừng</option><option value="point_viewer">Chỉ về trước</option>
            <option value="lying_down">Nằm</option><option value="faceplant">Ngã</option>
          </select>
          <button className="underline">Lưu cảnh</button>
          <button className="underline" type="button" onClick={()=>show(s)}>Xem thử cảnh</button>
        </div>
      </fieldset>
    </form>)}
  </div>;
}
