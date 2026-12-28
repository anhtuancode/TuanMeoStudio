from .base import BaseI2VDriver

class WebDropinDriver(BaseI2VDriver):
    def submit(self,image,prompt):
        return {"status":"waiting"}
    def poll(self,job):
        return "waiting"
    def download(self,job,destination):
        raise ValueError("Drop the MP4 into the scene folder")
