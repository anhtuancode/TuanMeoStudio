"""Local History Studio entry point for the standalone package."""
from pathlib import Path
import sys
from types import SimpleNamespace

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from api.routes.history import router

app = FastAPI()
app.state.paths = SimpleNamespace(root=root)
from api.routes.voice import router as voice_router
app.include_router(voice_router)
app.include_router(router)
app.mount("/assets",StaticFiles(directory=root/"web"/"assets"))

@app.get("/")
@app.get("/history")
@app.get("/library/history")
def studio():
    return FileResponse(root/"web"/"history.html")

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=8871)
