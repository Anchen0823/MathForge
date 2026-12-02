import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mathforge.archive import check_packet, export
from mathforge.engine import run_mission
from mathforge.store import Store
from mathforge.tools import conjecture, inspect_goal, lookup


class PacketTests(unittest.TestCase):
    def test_batch_checkpoints_proposal_once(self):
        sketch = {"route":"split","review":"keep","tactic":"omega","parts":["rfl","omega"]}
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(tmp)
            try:
                mid = store.create("mocked model call","n == n and n < n + 1","codex-batch")
                with patch("mathforge.adapter.sketch",return_value=sketch) as model:
                    run_mission(store,mid,max_tasks=1)
                    run_mission(store,mid,max_workers=2)
                    model.assert_called_once()
                s = store.snapshot(mid)
                self.assertEqual(s["mission"]["proposal"],sketch)
                self.assertEqual(s["claims"][0]["status"],"verified")
                packet = Path(tmp)/"packet"
                export(s,packet)
                with self.assertRaisesRegex(ValueError,"supplied goal"):
                    check_packet(packet,"n == n")
                (packet/"Proof.lean").write_text("theorem result : True := True.intro")
                with self.assertRaisesRegex(ValueError,"source differs"):
                    check_packet(packet,s["claims"][0]["expr"])
            finally:
                store.db.close()

    def test_inspection_cannot_execute_source(self):
        with self.assertRaises(ValueError):
            lookup("Nat.add_mul\n#eval 0")
        with self.assertRaises(ValueError):
            inspect_goal("n == n","sorry")
        self.assertIn("Nat.add_mul",lookup("Nat.add_mul")["log"])

    def test_conjectures_start_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(tmp)
            try:
                mid = conjecture(store,"(n+1)*(n+1)")
                self.assertEqual(store.snapshot(mid)["claims"][0]["status"],"open")
                with self.assertRaises(ValueError):
                    conjecture(store,"n*n*n")
            finally:
                store.db.close()
