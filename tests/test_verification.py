import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from mathforge.language import Formula
from mathforge.verify import PIN, Rejected, audit, source, verify


class TrustTests(unittest.TestCase):
    def test_closed_language(self):
        for expr in ["sorry","n == n\naxiom fake : False","n == __import__('os')","True","n ** n == 1"]:
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                Formula(expr)
        for proof in [{"tactic":"sorry"}, {"tactic":"rfl\naxiom fake : False"},
                      {"tactic":"rfl","target":"True"},{"parts":[]},{"witness":True}]:
            with self.subTest(proof=proof), self.assertRaises(ValueError):
                source(Formula("n == n"),proof)

    def test_real_negative_audits(self):
        # Trusted test fixtures only. The production API accepts enumerated proof constructors.
        with tempfile.TemporaryDirectory() as tmp:
            for body in ["theorem result : False := by sorry",
                         "axiom extra : False\ntheorem result : False := extra"]:
                Path(tmp,"Bad.lean").write_text(body+"\n#print axioms result",encoding="utf8")
                p = subprocess.run(["elan","run",PIN,"lean","Bad.lean"],cwd=tmp,capture_output=True,
                                   encoding="utf8",timeout=30)
                self.assertEqual(p.returncode,0,p.stdout+p.stderr)
                self.assertTrue("sorryAx" in p.stdout or "extra" in p.stdout)
                with self.assertRaises(Rejected):
                    audit(p.stdout)
            Path(tmp,"Wrong.lean").write_text("theorem result : True := True.intro\nexample : False := result")
            p = subprocess.run(["elan","run",PIN,"lean","Wrong.lean"],cwd=tmp,capture_output=True,timeout=30)
            self.assertNotEqual(p.returncode,0)

    def test_forged_or_incomplete_log(self):
        for s in ["", "'result' depends on axioms: [sorryAx]", "'result' depends on axioms: [extra]",
                  "'result' does not depend on any axioms\nunexpected"]:
            with self.assertRaises(Rejected):
                audit(s)

    def test_refutation_requires_actual_witness(self):
        self.assertEqual(Formula("n - 2 == 0").witness(),3)
        with self.assertRaises(Rejected):
            verify("n - 2 == 0",{"witness":1},time.monotonic()+40)
        cert = verify("n - 2 == 0",{"witness":3},time.monotonic()+40)
        self.assertEqual(cert["status"],"refuted")
        self.assertEqual(len(cert["clean_runs"]),2)

    def test_unprovable_is_not_refuted(self):
        with self.assertRaises(Rejected):
            verify("n == n + 1",{"tactic":"rfl"},time.monotonic()+30)
