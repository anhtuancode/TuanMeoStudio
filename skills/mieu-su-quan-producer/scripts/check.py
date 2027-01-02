"""Run from TuanMeoStudio root with SCRIPT SOURCES OUTPUT."""
import json
import sys
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str((base if (base/"engine").is_dir() else Path.cwd())/"engine"))
from history_studio import plan

if __name__=="__main__":
    script,sources,output=map(Path,sys.argv[1:])
    rows=plan(script.read_text(encoding="utf-8-sig"),json.loads(sources.read_text(encoding="utf-8-sig")))
    with output.open("x",encoding="utf8") as f:
        json.dump({"scenes":rows,"max_project_cost":0},f,indent=2,ensure_ascii=False)
    print(len(rows),"cảnh")
