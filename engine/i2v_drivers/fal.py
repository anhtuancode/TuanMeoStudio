import json,base64,urllib.request
from .base import BaseI2VDriver
from phase2_common import env,post_json

class FalDriver(BaseI2VDriver):
    def __init__(self,config):
        self.key=env("FAL_KEY")
        self.model=config.get("model","fal-ai/kling-video/v1.6/standard/image-to-video")
    def submit(self,image,prompt):
        if not self.key: raise ValueError("FAL_KEY required")
        import mimetypes
        mime=mimetypes.guess_type(image.name)[0] or "image/png"
        result=post_json(f"https://queue.fal.run/{self.model}",{"prompt":prompt,"duration":"5","aspect_ratio":"9:16",
              "image_url":f"data:{mime};base64,"+base64.b64encode(image.read_bytes()).decode()}, {"Authorization":f"Key {self.key}"})
        return {"task_id":result["request_id"],"status_url":result["status_url"],"response_url":result["response_url"]}
    def get(self,url):
        if not url.startswith("https://queue.fal.run/"): raise ValueError("Invalid FAL queue URL")
        with urllib.request.urlopen(urllib.request.Request(url,headers={"Authorization":f"Key {self.key}"}),timeout=60) as r:
            return json.load(r)
    def poll(self,job):
        status=self.get(job["status_url"])["status"]
        if status in {"FAILED","CANCELLED"}: return "failed"
        return "completed" if status=="COMPLETED" else "running"
    def download(self,job,destination):
        url=self.get(job["response_url"])["video"]["url"]
        urllib.request.urlretrieve(url,str(destination))
