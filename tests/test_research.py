import json
import tempfile
import unittest

from mathforge.engine import run_mission
from mathforge.research import library, priority, reopen, submit
from mathforge.store import Store


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.s = Store(self.tmp.name)
    def tearDown(self):
        self.s.db.close()
        self.tmp.cleanup()

    def test_reopen_pruned_counterexample(self):
        mid = self.s.create("false","n == n + 1","replay",{"route":"counterexample","review":"prune","tactic":"rfl"})
        run_mission(self.s,mid)
        snap = self.s.snapshot(mid)
        self.assertEqual(snap["claims"][0]["status"],"blocked")
        reopen(self.s,mid,snap["routes"][0]["id"])
        run_mission(self.s,mid)
        self.assertEqual(self.s.snapshot(mid)["claims"][0]["status"],"refuted")

    def test_failed_method_and_exact_library(self):
        mid = self.s.create("seed","n * 7 == 7 * n","replay",{"route":"direct","review":"keep","tactic":"commute_mul"})
        run_mission(self.s,mid)
        self.assertEqual(len(list(library(self.s,"n*7 == 7*n"))),1)
        self.assertEqual(list(library(self.s,"n*8 == 8*n")),[])
        second = self.s.create("reuse","n*7 == 7*n","direct")
        run_mission(self.s,second)
        root = self.s.mission(second)["root"]
        with self.assertRaisesRegex(ValueError,"previously rejected"):
            submit(self.s,second,root,{"tactic":"simp"},"test")
        run_mission(self.s,second,exploration=True)
        snap = self.s.snapshot(second)
        self.assertEqual(snap["claims"][0]["status"],"verified")
        self.assertTrue(any("library:" in e["payload"] for e in snap["events"]))
        self.assertEqual(len(snap["claims"][0]["cert"]["clean_runs"]),2)

    def test_control_cannot_bypass_verification(self):
        mid = self.s.create("import","n < n + 1")
        root = self.s.mission(mid)["root"]
        tid = self.s.snapshot(mid)["tasks"][0]["id"]
        priority(self.s,mid,tid,3)
        with self.assertRaises(ValueError):
            priority(self.s,mid,tid,float("nan"))
        with self.assertRaises(ValueError):
            submit(self.s,mid,root,{"tactic":"sorry"},"test")
        submit(self.s,mid,root,{"tactic":"omega"},"test")
        self.assertEqual(self.s.snapshot(mid)["claims"][0]["status"],"open")
        with self.assertRaisesRegex(ValueError,"already submitted"):
            submit(self.s,mid,root,{"tactic":"omega"},"test")
