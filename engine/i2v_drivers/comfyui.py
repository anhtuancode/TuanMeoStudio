import json,uuid,urllib.request,urllib.parse
from pathlib import Path
from .base import BaseI2VDriver
from phase2_common import post_json

class ComfyUIDriver(BaseI2VDriver):
    def __init__(self,config):
        self.url=config.get("base_url","http://127.0.0.1:8188").rstrip("/")
        self.config=config
    def submit(self,image,prompt):
        workflow=json.loads(Path(self.config["workflow"]).read_text(encoding="utf-8"))
        boundary=uuid.uuid4().hex
        filename=image.name
        body=(f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{filename}\"\r\nContent-Type: application/octet-stream\r\n\r\n".encode()+image.read_bytes()+f"\r\n--{boundary}--\r\n".encode())
        req=urllib.request.Request(self.url+"/upload/image",body,{"Content-Type":f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req,timeout=60) as response:
            uploaded=json.load(response)
        workflow[self.config["image_node"]]["inputs"]["image"]=uploaded["name"]
        workflow[self.config["prompt_node"]]["inputs"]["text"]=prompt
        result=post_json(self.url+"/prompt",{"prompt":workflow},{})
        return {"prompt_id":result["prompt_id"]}
    def history(self,job):
        with urllib.request.urlopen(self.url+"/history/"+urllib.parse.quote(job["prompt_id"],safe=""),timeout=30) as response:
            return json.load(response).get(job["prompt_id"],{})
    def poll(self,job):
        item=self.history(job)
        if item.get("status",{}).get("status_str")=="error": return "failed"
        return "completed" if item.get("outputs") else "running"
    def download(self,job,destination):
        outputs=self.history(job)["outputs"]
        for value in outputs.values():
            for key in ("videos","gifs","images"):
                for item in value.get(key,[]):
                    if item["filename"].lower().endswith(".mp4"):
                        query=urllib.parse.urlencode({k:item.get(k,"") for k in ("filename","subfolder","type")})
                        urllib.request.urlretrieve(self.url+"/view?"+query,str(destination))
                        return
        raise ValueError("ComfyUI workflow returned no MP4")
