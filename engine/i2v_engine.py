"""Persistent, explicit I2V drivers; Web Drop-in is the default."""
import argparse,json,time
from pathlib import Path
from phase2_common import safe_name,atomic_json,digest
from budget_guard import reserve
from render_short import valid_video_clip as valid_clip,render_lock
from i2v_drivers.fal import FalDriver
from i2v_drivers.comfyui import ComfyUIDriver
from i2v_drivers.web_dropin import WebDropinDriver

def process_project(project_json_path,animate_all=False,scene_id=None,force=False):
    path=Path(project_json_path).resolve()
    project=json.loads(path.read_text(encoding="utf-8-sig"))
    from shots import is_local
    if is_local(project):
        raise ValueError("Chế độ 2D local dùng camera và ảnh trên máy.")
    folder=path.parent
    config=project.get("pipeline",{}).get("i2v",{})
    driver=config.get("driver","web_dropin")
    if driver not in {"web_dropin","comfyui","fal","cloud"}: raise ValueError("Unknown I2V driver")
    budget=project.get("pipeline",{}).get("budget",{}).get("max_project_cost",config.get("max_project_cost",0))
    scenes=folder/"scenes"
    scenes.mkdir(exist_ok=True)
    manifest=folder/".build_tmp"/"state.json"
    with render_lock(folder):
        state=json.loads(manifest.read_text()) if manifest.exists() else {"i2v":{}}
        jobs=state.setdefault("i2v",{})
        lines=[]
        selected=[s for s in project["scenes"] if animate_all or s.get("animate") or s.get("visual",{}).get("mode")=="i2v" or s.get("id")==scene_id]
        if scene_id and not any(s.get("id")==scene_id for s in selected): raise ValueError("Unknown scene")
        for scene in selected:
            name=safe_name(scene["id"])
            visual=scene.get("visual",{})
            prompt=visual.get("motion_prompt") or scene.get("video_prompt") or scene.get("narration","")
            prompt += ", smooth cinematic motion, consistent character proportions, no morphing, no text"
            image=next((scenes/f"{name}{ext}" for ext in (".png",".jpg",".jpeg",".webp") if (scenes/f"{name}{ext}").is_file()),None)
            output=scenes/f"{name}.mp4"
            lines.extend([f"=== {name} ===",f"Image: scenes/{image.name if image else name+'.png'}",f"Output: scenes/{output.name}",f"Prompt: {prompt}",""])
            if scene_id and name!=scene_id: continue
            if driver=="web_dropin":
                job = WebDropinDriver().submit(image,prompt)
                job.update(status="completed" if output.exists() and valid_clip(output) and not force else "waiting",driver=driver)
                # Keep existing remote jobs and their reserved/charged costs when switching drivers.
                existing = jobs.get(name, {})
                key = name + "#web_dropin" if existing and existing.get("driver") != driver else name
                jobs[key]=job
                atomic_json(manifest,state)
                continue
            old=jobs.get(name,{})
            if old.get("status")=="submitting": raise RuntimeError("Previous Submit outcome unknown; reconcile job before retry")
            if output.exists() and valid_clip(output) and not force and old.get("status")!="submitted": continue
            if not image: raise ValueError(f"Missing image: {name}")
            adapter=ComfyUIDriver(config) if driver=="comfyui" else FalDriver(config)
            if old.get("status")=="submitted":
                if old.get("driver")!=driver: raise ValueError("Resume requires the original driver")
                job=old
            else:
                # Keep historical charged costs, even when regenerating.
                if old: jobs[name+"#"+str(time.time_ns())]=old
                jobs.pop(name,None)
                cost=reserve(jobs,config.get("estimated_cost",0),budget) if driver in {"fal","cloud"} else "0"
                job={"driver":driver,"status":"submitting","reserved_cost":cost}
                jobs[name]=job
                atomic_json(manifest,state)
                job.update(adapter.submit(image,prompt))
                job["status"]="submitted"
                atomic_json(manifest,state)
            for _ in range(90):
                status=adapter.poll(job)
                if status=="completed": break
                if status=="failed":
                    job["status"]="failed"
                    atomic_json(manifest,state)
                    raise RuntimeError(f"I2V failed: {name}")
                time.sleep(4)
            else: raise TimeoutError("I2V job still pending; rerun to resume")
            pending=output.with_suffix(".part.mp4")
            adapter.download(job,pending)
            if not valid_clip(pending): raise ValueError("Invalid downloaded video")
            from phase2_common import safe_replace_file
            safe_replace_file(pending,output)
            job.update(status="completed",actual_cost=job["reserved_cost"],reserved_cost="0")
            atomic_json(manifest,state)
        if driver=="web_dropin":
            (folder/"video_prompts.txt").write_text("\n".join(lines),encoding="utf-8")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("project_json",type=Path)
    p.add_argument("--animate-all",action="store_true")
    p.add_argument("--scene")
    p.add_argument("--force",action="store_true")
    a=p.parse_args()
    process_project(a.project_json,a.animate_all,a.scene,a.force)
if __name__=="__main__": main()
