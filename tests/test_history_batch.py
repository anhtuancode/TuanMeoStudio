import json
import tempfile
import unittest
import zipfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.paths import StudioPaths
from api.routes import history
import history_batch as batch


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app = FastAPI()
        app.state.paths = StudioPaths(Path(tmp.name))
        app.include_router(history.router)
        self.root = Path(tmp.name) / "exports" / "history"
        self.client = TestClient(app)
        self.base = "/api/history/batch"
        self.draft = dict(title="Tập thử", script="# Mở đầu\nstudy day host think Q|Vì sao?",
                          sources={"Q":"Bình luận"}, seconds=30, approved=True)
        guard = patch.object(history,"_active",None)
        guard.start()
        self.addCleanup(guard.stop)
        worker = patch.object(history.subprocess,"Popen")
        self.start = worker.start()
        self.addCleanup(worker.stop)
        self.start.return_value.poll.return_value = None

    def submit(self,*drafts):
        return self.client.post(self.base,json={"episodes":drafts})

    def test_preflight_and_deduplication(self):
        for changes in ({"approved":False},{"sources":{}},{"seconds":0}):
            self.assertEqual(self.submit(self.draft,{**self.draft,**changes}).status_code,422)
            self.assertFalse(self.root.exists())
        other = {**self.draft,"script":self.draft["script"]+" Mời anh em xem tiếp."}
        ids = self.submit(self.draft,other).json()["jobs"]
        self.assertNotEqual(*ids)
        self.assertEqual(self.submit(self.draft,other).json()["jobs"],ids)
        self.start.assert_called_once()
        self.assertEqual(self.client.post("/api/history/render",json=self.draft).status_code,409)
        self.assertFalse(self.client.get(f"{self.base}/{ids[0]}/draft").json()["approved"])

    def test_pause_cancel_resume(self):
        self.client.post(self.base+"/pause")
        ids = self.submit(self.draft,{**self.draft,"title":"Tập hai"}).json()["jobs"]
        self.start.assert_not_called()
        batch.run(self.root,lambda folder:self.fail("Hàng đợi đã dừng"))
        self.client.post(self.base+"/cancel?job="+ids[1])
        self.client.post(self.base+"/resume")
        self.start.assert_called_once()
        self.assertEqual([r["state"] for r in batch.entries(self.root)],["queued","cancelled"])

    def test_failure_isolation_and_delivery(self):
        ids = self.submit(self.draft,{**self.draft,"title":"Tập hai"}).json()["jobs"]
        def render(folder):
            if folder.name==ids[0]:
                raise ValueError("Lỗi thử")
            dest=folder/"preview-30"
            dest.mkdir()
            (dest/"film.mp4").write_bytes(b"video")
            (dest/"qa.json").write_text('{"status":"passed"}')
            batch.dump(folder/"state.json",dict(state="done",folder=dest.name))
        batch.run(self.root,render)
        self.assertEqual([r["state"] for r in batch.entries(self.root)],["error","done"])
        content=self.client.get(f"{self.base}/{ids[1]}/bundle").content
        with zipfile.ZipFile(BytesIO(content)) as bundle:
            self.assertEqual(set(bundle.namelist()),{"film.mp4","qa.json"})
        self.assertEqual(self.client.post(self.base+"/retry?job="+ids[0]).status_code,200)
        self.assertEqual(batch.entries(self.root)[0]["state"],"queued")

    def test_interrupted_job_resumes(self):
        job=self.submit(self.draft).json()["jobs"][0]
        batch.dump(self.root/job/"state.json",{"state":"running"})
        self.start.return_value.poll.return_value=1
        self.client.post(self.base+"/resume")
        self.assertEqual(self.start.call_count,2)
        batch.run(self.root,lambda folder:batch.dump(folder/"state.json",{"state":"done"}))
        self.assertEqual(batch.entries(self.root)[0]["state"],"done")

    def test_stuck_running_job_can_be_cancelled_when_worker_dead(self):
        job=self.submit(self.draft).json()["jobs"][0]
        batch.dump(self.root/job/"state.json",{"state":"running"})
        self.start.return_value.poll.return_value=1
        res=self.client.post(self.base+"/cancel?job="+job)
        self.assertEqual(res.status_code,200)
        self.assertEqual(batch.entries(self.root)[0]["state"],"cancelled")

