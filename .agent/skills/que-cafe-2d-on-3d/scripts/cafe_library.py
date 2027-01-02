"""Local catalog of reusable cafe drawings. Run with a writable output directory."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

SOURCE = Path(__file__).resolve().parents[1] / "src"
RESOURCES = {
    "cafe": ("world", "InkCafe.tsx"),
    "hero": ("actor", "CommercialCafe.tsx"),
    "barista": ("actor", "CommercialCafe.tsx"),
    "cup": ("prop", "CommercialCafe.tsx"),
    "walk": ("motion", "cafeWalk.ts"),
}


def build(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(folder / "library.sqlite") as db:
        db.execute("""CREATE TABLE IF NOT EXISTS resource(
            id TEXT, version TEXT, kind TEXT, source TEXT, sha256 TEXT,
            PRIMARY KEY(id,version))""")
        db.execute("""CREATE TABLE IF NOT EXISTS usage(
            project TEXT, id TEXT, version TEXT, PRIMARY KEY(project,id),
            FOREIGN KEY(id,version) REFERENCES resource(id,version))""")
        db.execute("PRAGMA foreign_keys=ON")
        for name, (kind, source) in RESOURCES.items():
            digest = hashlib.sha256((SOURCE / source).read_bytes()).hexdigest()
            db.execute("INSERT OR IGNORE INTO resource VALUES (?,?,?,?,?)",
                       (name, digest[:12], kind, source, digest))
            for project in ("mua_hai_tang_mot", "moi_dong_nghiep"):
                db.execute("INSERT OR IGNORE INTO usage VALUES (?,?,?)",
                           (project, name, digest[:12]))
        for project in ("mua_hai_tang_mot", "moi_dong_nghiep"):
            rows = db.execute("""SELECT id,source,sha256 FROM resource JOIN usage
                USING(id,version) WHERE project=?""", (project,)).fetchall()
            if len(rows) != len(RESOURCES):
                raise ValueError("Thiếu tài nguyên")
            for name, source, digest in rows:
                if hashlib.sha256((SOURCE / source).read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Sai phiên bản {name}")
            props = {"invitation": project == "moi_dong_nghiep"}
            (folder / f"{project}.json").write_text(json.dumps(props), encoding="utf8")
        return db.execute("""SELECT id,version,count(*) FROM usage
            GROUP BY id,version ORDER BY id""").fetchall()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(build(args.directory))
