"""Build an isolated history edition from the Studio root."""
from pathlib import Path
import subprocess
import tempfile
import zipfile

root=Path.cwd()
skill=Path(__file__).resolve().parents[1]
target=root/"exports"/"mieu-su-quan-producer.zip"
target.parent.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    output=Path(tmp)/"web"
    subprocess.run(["node","--input-type=module","-e",
        "import {build} from 'vite'; await build({publicDir:false,build:{outDir:process.argv[1],rollupOptions:{input:'history.html'}}})",
        str(output)],cwd=root/"web",check=True)
    with zipfile.ZipFile(Path(tmp)/"edition.zip","w",zipfile.ZIP_DEFLATED) as bundle:
        for path in skill.rglob("*"):
            if path.is_file() and path.suffix in (".md",".yaml",".json",".py") and path.name!="package.py":
                bundle.write(path,path.relative_to(skill))
        for relative in ["api/paths.py","api/routes/history.py","engine/render_short.py","engine/localization.py",
                         "engine/phase2_common.py","engine/quality_check.py","engine/voice_director.py","engine/personal_voice.py","api/routes/voice.py"]:
            bundle.write(root/relative,relative)
        for pattern in ["history_*.py","le_chi_vien*.txt"]:
            for path in (root/"engine").glob(pattern):
                bundle.write(path,path.relative_to(root))
        for path in output.rglob("*"):
            if path.is_file():
                bundle.write(path,Path("web")/path.relative_to(output))
        bundle.writestr("requirements.txt","fastapi\nuvicorn\npillow\nnumpy\nsoundfile\nvieneu\nedge-tts\n")
    import shutil
    shutil.copyfile(Path(tmp)/"edition.zip",target)
print(target)
