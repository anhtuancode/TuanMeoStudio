"""Build the local voice edition from the repository root."""
import subprocess
import tempfile
import zipfile
from pathlib import Path

root = Path.cwd()
target = root/"exports"/"voice-studio.zip"
with tempfile.TemporaryDirectory() as tmp:
    output = Path(tmp)/"web"
    subprocess.run(["node","--input-type=module","-e",
        "import {build} from 'vite'; await build({publicDir:false,build:{outDir:process.argv[1],rollupOptions:{input:'voice.html'}}})",
        str(output)],cwd=root/"web",check=True)
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as bundle:
        for name in ("api/paths.py","api/routes/voice.py","engine/voice_director.py","engine/personal_voice.py",
                     "engine/render_short.py","engine/localization.py","engine/phase2_common.py"):
            bundle.write(root/name,name)
        for path in output.rglob("*"):
            if path.is_file():
                bundle.write(path,path.relative_to(tmp))
        bundle.writestr("requirements.txt","fastapi\nuvicorn\nvieneu==3.9.0\nsoundfile\nnumpy\nedge-tts\n")
        bundle.writestr("serve.py", """from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from api import paths
from api.routes.voice import router

app=FastAPI()
app.include_router(router)
web=Path(__file__).resolve().parent/"web"
app.mount("/assets",StaticFiles(directory=web/"assets"))

@app.get("/")
def studio():
    return FileResponse(web/"voice.html")

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=8872)
""")
        bundle.writestr("README.md","Cài Python, FFmpeg và VieNeu v3 Turbo trên máy. Chạy python -m pip install -r requirements.txt rồi python serve.py. Mở http://127.0.0.1:8872. Cần có sẵn mô hình VieNeu trong bộ nhớ đệm.\n")
print(target)
