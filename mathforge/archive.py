"""Export verifiable research packets and check them against an independently supplied goal."""
import json
from pathlib import Path
import time

from .language import Formula
from .report import graph, markdown
from .verify import verify


def check(expression, old, deadline):
    fresh = verify(expression,old["proof"],deadline)
    for key in ("schema","status","expression","target","target_hash","proof","source","source_hash",
                "allowed_axioms","axioms","clean_runs","toolchain"):
        if fresh[key] != old.get(key):
            raise ValueError("certificate mismatch on "+key)
    return fresh


def export(snapshot, folder):
    folder = Path(folder)
    root = next(c for c in snapshot["claims"] if c["id"] == snapshot["mission"]["root"])
    if not root["cert"]:
        raise ValueError("root has no certificate")
    check(root["expr"],root["cert"],time.monotonic()+60)
    folder.mkdir(parents=True,exist_ok=False)
    (folder/"Proof.lean").write_text(root["cert"]["source"],encoding="utf8")
    (folder/"certificate.json").write_text(json.dumps(root["cert"],indent=2,ensure_ascii=False),encoding="utf8")
    (folder/"mission.json").write_text(json.dumps(snapshot,indent=2,ensure_ascii=False),encoding="utf8")
    (folder/"graph.mmd").write_text(graph(snapshot)+"\n",encoding="utf8")
    (folder/"report.md").write_text(markdown(snapshot)+"\n",encoding="utf8")
    return str(folder)


def check_packet(folder,expression):
    folder = Path(folder)
    cert = json.loads((folder/"certificate.json").read_text(encoding="utf8"))
    if cert["expression"] != Formula(expression).expression:
        raise ValueError("supplied goal differs from certificate")
    if (folder/"Proof.lean").read_text(encoding="utf8") != cert["source"]:
        raise ValueError("exported Lean source differs from certificate")
    return check(expression,cert,time.monotonic()+60)
