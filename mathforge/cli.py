import argparse
import json
from pathlib import Path
import signal
import sys
import threading
import time

from .engine import run_mission
from .report import graph, markdown, status
from .store import Store
from .verify import verify


def parser():
    cli = argparse.ArgumentParser(prog="mathforge")
    cli.add_argument("--workspace",default="workspace")
    commands = cli.add_subparsers(dest="cmd",required=True)
    commands.add_parser("init")
    create = commands.add_parser("mission").add_subparsers(dest="action",required=True).add_parser("create")
    create.add_argument("--file", required=True, type=Path)
    create.add_argument("--budget",type=int,default=32)
    create.add_argument("--adapter",choices=["codex","local","direct"], default="local")
    for name in ["run","resume","stop","status","graph","report","verify"]:
        cmd = commands.add_parser(name)
        cmd.add_argument("id")
        if name in ["run","resume"]:
            cmd.add_argument("--max-tasks",type=int,default=32)
            cmd.add_argument("--max-wall-time",type=int,default=300)
            cmd.add_argument("--max-workers",type=int,default=1)
            cmd.add_argument("--dry-run",action="store_true")
        if name == "resume":
            cmd.add_argument("--extra-budget",type=int,default=0)
        if name == "graph":
            cmd.add_argument("--format",choices=["mermaid","json"],default="mermaid")
        if name == "report":
            cmd.add_argument("--format",choices=["markdown","json"],default="markdown")
    return cli


def dispatch(store, a):
    cmd = a.cmd
    if cmd == "init":
        return str(store.path)
    if cmd == "mission":
        doc = json.loads(a.file.read_text(encoding="utf-8-sig"))
        return store.create(doc["title"],doc["expression"],a.adapter,budget=a.budget)
    s = store.snapshot(a.id)
    if cmd == "stop":
        store.control(a.id,True)
    if cmd in ("resume","run"):
        if a.dry_run:
            return {"status":status(s),"tasks":s["tasks"]}
        if cmd == "resume":
            store.control(a.id,False,a.extra_budget)
        cancel = threading.Event()
        original = {sig:signal.signal(sig,lambda *args:cancel.set()) for sig in (signal.SIGINT,signal.SIGTERM)}
        try:
            run_mission(store,a.id,a.max_tasks,a.max_wall_time,a.max_workers,cancel)
        finally:
            for sig, prev in original.items():
                signal.signal(sig,prev)
    if cmd == "graph":
        return s["routes"] if a.format == "json" else graph(s)
    if cmd == "report":
        return s if a.format == "json" else markdown(s)
    if cmd == "verify":
        root = next(c for c in s["claims"] if c["id"] == s["mission"]["root"])
        if not root["cert"]:
            raise ValueError("root has no certificate")
        old = root["cert"]
        cert = verify(root["expr"], old["proof"], time.monotonic()+60)
        for field in ["schema","expression","target","target_hash","source","source_hash","toolchain",
                      "status","proof","allowed_axioms","axioms","clean_runs"]:
            if cert[field] != old.get(field):
                raise ValueError("certificate mismatch on " + field)
        return cert
    return status(store.snapshot(a.id))


def main():
    a = parser().parse_args()
    store = Store(a.workspace)
    try:
        result = dispatch(store,a)
        print(result if isinstance(result,str) else json.dumps(result,ensure_ascii=True,indent=2))
    except (KeyError, ValueError, OSError, RuntimeError) as exc:
        print(str(exc),file=sys.stderr)
        return 1
    finally:
        store.db.close()
    return 0
