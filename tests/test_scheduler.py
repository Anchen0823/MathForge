from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from mathforge.engine import execute, run_mission
from mathforge.report import status
from mathforge.store import Store


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.s = Store(self.tmp.name)
        self.mid = self.s.create("combined","n + 0 == n and n < n + 1",budget=16)

    def tearDown(self):
        self.s.db.close()
        self.tmp.cleanup()

    def test_indirect_cycle_and_reuse(self):
        root = self.s.mission(self.mid)["root"]
        with self.s.transaction():
            c = self.s.claim(self.mid,"n == n")
            self.assertEqual(self.s.claim(self.mid,"n==n"),c)
            self.s.add_route(self.mid,root,"split",[c,c])
        with self.assertRaisesRegex(ValueError,"cyclic"), self.s.transaction():
            self.s.add_route(self.mid,c,"cycle",[root])
        self.assertEqual(len(self.s.snapshot(self.mid)["routes"]),1)

    def test_lease_race_and_fenced_callback(self):
        def claim(_):
            s = Store(self.tmp.name)
            try:
                return s.lease(self.mid,2)
            finally:
                s.db.close()
        with ThreadPoolExecutor(2) as pool:
            tasks = list(pool.map(claim,range(2)))
        self.assertEqual(sum(bool(t) for t in tasks),1)
        old = next(t for t in tasks if t)
        self.s.db.execute("UPDATE task SET expiry=0 WHERE id=?",(old["id"],))
        new = self.s.lease(self.mid)
        self.assertNotEqual(old["token"],new["token"])
        with self.s.transaction():
            self.assertFalse(self.s.release(old,"completed",{},"completed"))
            self.assertTrue(self.s.release(new,"checkpoint",{},"queued"))
            self.assertFalse(self.s.release(new,"checkpoint",{},"queued"))

    def test_pause_restart_budget_parallel_bridge(self):
        self.s.db.execute("UPDATE mission SET budget=2")
        run_mission(self.s,self.mid)
        self.assertEqual(status(self.s.snapshot(self.mid))["state"],"budget_exhausted")
        self.s.control(self.mid,True)
        self.assertIsNone(self.s.lease(self.mid))
        self.s.db.close()
        self.s = Store(self.tmp.name)
        self.s.control(self.mid,False,16)
        run_mission(self.s,self.mid,max_workers=2)
        snapshot = self.s.snapshot(self.mid)
        self.assertEqual(status(snapshot)["state"],"verified")
        self.assertIn("theorem result_bridge",snapshot["claims"][0]["cert"]["source"])
        self.assertEqual(len(snapshot["claims"]),3)
        self.assertEqual(len(list(Path(self.tmp.name).rglob("Proof.lean"))),3)
        self.assertEqual(len({a["token"] for a in snapshot["attempts"]}),len(snapshot["attempts"]))
        self.assertEqual(run_mission(self.s,self.mid),0)

    def test_executor_failure_checkpoints(self):
        task = self.s.lease(self.mid)
        with patch("mathforge.engine.perform",side_effect=RuntimeError("codex: quota")):
            self.assertFalse(execute(self.tmp.name,task,time.monotonic()+10,threading.Event()))
        snap = self.s.snapshot(self.mid)
        self.assertEqual(status(snap)["state"],"checkpoint")
        self.assertEqual(snap["tasks"][0]["status"],"queued")
        self.assertEqual(snap["claims"][0]["status"],"open")

    def test_bad_split_falls_back(self):
        mid = self.s.create("bad split","n == n","replay",{"route":"split","review":"keep","tactic":"rfl","parts":[]})
        run_mission(self.s,mid)
        snap = self.s.snapshot(mid)
        self.assertEqual([r["status"] for r in snap["routes"]],["pruned","closed"])
