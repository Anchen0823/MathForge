import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mathforge.formalpedia import search


ROW = {"id": "ed6ec229-8d06-460e-98a0-9812f581aaea", "env": "0df444a", "kind": "theorem",
       "name": "demo.add_comm", "status": "Proved", "title": "自然数加法交换律", "author": "@fixture",
       "url": "https://prove2.me/theorems/fixture", "path": "envs/0df444a/Theorems/example.lean",
       "imports": "Mathlib.Data.Nat.Basic Std", "lean": "not executable"}


class FormalpediaTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.data = self.root / "数据 # FTS"
        self.data.mkdir()
        (self.data / "fp.db").touch()
        self.script = self.root / "fake fp.py"
        self.script.touch()

    def search(self, query="Nat add comm", **kwargs):
        return search(query, script=self.script, data=self.data, **kwargs)

    def test_cli_reads_candidates_without_opening_workspace(self):
        self.script.write_text(
            "import json, os, sys\nfrom pathlib import Path\n"
            "assert Path('fp.db').is_file() and os.environ['FP_DATA'] == '.'\n"
            "assert sys.argv[1:] == ['--fts', '--no-rerank', '--json', '--status', 'Proved', "
            "'--kind', 'theorem', '--env', '0df444a', '-n', '5', '--', '--help 加法']\n"
            "print('optional diagnostic', file=sys.stderr)\n"
            f"print(json.dumps({[ROW, ROW]!r}, ensure_ascii=False))\n", encoding="utf-8")
        workspace = self.root / "workspace"
        result = subprocess.run([sys.executable, "-m", "mathforge", "--workspace", str(workspace),
                                 "find-external", "--fp-script", str(self.script), "--fp-data", str(self.data),
                                 "--", "--help 加法"], capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(workspace.exists())
        output = json.loads(result.stdout)
        self.assertEqual(output["provider"], "formalpedia")
        candidate, = output["candidates"]
        self.assertEqual(candidate["upstream_status"], "Proved")
        self.assertEqual(candidate["title"], ROW["title"])
        self.assertEqual(candidate["statement_imports"], ["Mathlib.Data.Nat.Basic", "Std"])
        self.assertTrue({"status", "certificate", "lean", "proof"}.isdisjoint(candidate))

    def test_empty_and_invalid_request(self):
        fake = subprocess.CompletedProcess([], 0, "[]", "")
        with patch("mathforge.formalpedia.subprocess.run", return_value=fake):
            self.assertEqual(self.search()["candidates"], [])
        for query, opts in [(" ", {}), ("a\0b", {}), ("a", {"limit": 51}), ("a", {"env": "all"})]:
            with self.subTest(query=query, opts=opts), self.assertRaises(ValueError):
                self.search(query, **opts)
        (self.data / "fp.db").unlink()
        with self.assertRaisesRegex(ValueError, "fp.db"):
            self.search()

    def test_unavailable_provider_is_distinct_from_empty_results(self):
        with patch("mathforge.formalpedia.subprocess.run", side_effect=subprocess.TimeoutExpired([], 1)):
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                self.search()
        with patch("mathforge.formalpedia.subprocess.run", side_effect=OSError):
            with self.assertRaisesRegex(RuntimeError, "could not run"):
                self.search()
        fake = subprocess.CompletedProcess([], 2, "[]", "missing FTS5")
        with patch("mathforge.formalpedia.subprocess.run", return_value=fake):
            with self.assertRaisesRegex(RuntimeError, "missing FTS5"):
                self.search()

    def test_invalid_response_fails_closed(self):
        cases = ["bad json", "{}", "[null]", json.dumps([dict(ROW, env="c5ea003")]),
                 json.dumps([dict(ROW, status="Open")]), json.dumps([dict(ROW, kind="definition")]),
                 json.dumps([dict(ROW, imports=None)])]
        for stdout in cases:
            fake = subprocess.CompletedProcess([], 0, stdout, "")
            with self.subTest(stdout=stdout), patch("mathforge.formalpedia.subprocess.run", return_value=fake):
                with self.assertRaises(RuntimeError):
                    self.search()
