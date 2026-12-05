"""Read candidate metadata from an explicitly configured Formalpedia FTS index."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys


DEFAULT_ENV = "0df444a"


def search(query: str, *, script: Path, data: Path, env=DEFAULT_ENV, limit=5, timeout=15):
    """Return lookup results with upstream provenance and no local verdicts."""
    query = query.strip()
    if not 1 <= len(query) <= 256 or "\0" in query:
        raise ValueError("expected a search query of 1–256 characters without NUL")
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("expected a search limit in 1..50")
    if not re.fullmatch(r"[0-9a-f]{7}", env):
        raise ValueError("expected a seven-character Formalpedia environment")

    script = script.resolve()
    data = data.resolve()
    if not script.is_file() or not (data / "fp.db").is_file():
        raise ValueError("expected an existing fp.py script and a directory containing fp.db")

    # A relative FP_DATA keeps the upstream SQLite URI independent of the host path.
    child_env = {**os.environ, "FP_DATA": "."}
    args = [sys.executable, "-X", "utf8", str(script), "--fts", "--no-rerank",
            "--json", "--status", "Proved", "--kind", "theorem", "--env", env,
            "-n", str(limit), "--", query]
    try:
        proc = subprocess.run(args, cwd=data, env=child_env, stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Formalpedia search timed out") from exc
    except OSError as exc:
        raise RuntimeError("could not run Formalpedia search") from exc
    except UnicodeError as exc:
        raise RuntimeError("Formalpedia returned invalid UTF-8") from exc
    if proc.returncode:
        raise RuntimeError(f"Formalpedia search failed (exit {proc.returncode}): {proc.stderr.strip()[-500:]}")
    try:
        rows = json.loads(proc.stdout)
    except ValueError as exc:
        raise RuntimeError("Formalpedia returned invalid JSON") from exc
    if not isinstance(rows, list) or len(rows) > limit:
        raise RuntimeError("Formalpedia returned an unexpected result list")

    fields = ("id", "env", "kind", "name", "title", "status", "author", "url", "path", "imports")
    candidates = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(key), str) for key in fields):
            raise RuntimeError("Formalpedia returned a malformed candidate")
        if (row["env"], row["kind"], row["status"]) != (env, "theorem", "Proved"):
            raise RuntimeError("Formalpedia returned a candidate outside the requested filters")
        key = (row["env"], row["id"])
        if key in seen:
            continue
        seen.add(key)
        candidates.append({"id": row["id"], "env": row["env"], "kind": row["kind"],
                           "name": row["name"], "title": row["title"], "author": row["author"],
                           "url": row["url"], "upstream_status": row["status"],
                           "statement_path": row["path"], "statement_imports": row["imports"].split()})
    return {"provider": "formalpedia", "mode": "fts", "env": env, "candidates": candidates}
