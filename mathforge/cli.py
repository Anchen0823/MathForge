import argparse
import json
from pathlib import Path
import signal
import sys
import threading
import time

from .engine import run_mission
from .archive import check, check_packet, export
from .formalpedia import DEFAULT_ENV, search as search_formalpedia
from .report import graph, markdown, status
from .research import library, priority, reopen, submit
from .store import Store
from .tools import cite, conjecture, find_lemmas, inspect_goal, lookup


def parser():
    cli = argparse.ArgumentParser(prog="mathforge")
    cli.add_argument("--workspace",default="workspace")
    commands = cli.add_subparsers(dest="cmd",required=True)
    commands.add_parser("init")
    create = commands.add_parser("mission").add_subparsers(dest="action",required=True).add_parser("create")
    create.add_argument("--file", required=True, type=Path)
    create.add_argument("--budget",type=int,default=32)
    create.add_argument("--adapter",choices=["codex","codex-batch","local","direct"], default="local")
    find = commands.add_parser("search")
    find.add_argument("expression")
    commands.add_parser("lookup").add_argument("name")
    matches = commands.add_parser("find-lemma")
    matches.add_argument("query")
    matches.add_argument("--limit",type=int,default=12)
    external = commands.add_parser("find-external", help="Search an optional Formalpedia FTS index")
    external.add_argument("query")
    external.add_argument("--fp-script", type=Path, required=True)
    external.add_argument("--fp-data", type=Path, required=True)
    external.add_argument("--env", default=DEFAULT_ENV)
    external.add_argument("--limit", type=int, default=5)
    probe = commands.add_parser("inspect-goal")
    probe.add_argument("expression")
    probe.add_argument("--tactic")
    commands.add_parser("conjecture").add_argument("term")
    packet = commands.add_parser("check-packet")
    packet.add_argument("folder",type=Path)
    packet.add_argument("--expression",required=True)
    out = commands.add_parser("export")
    out.add_argument("id")
    out.add_argument("--out",type=Path,required=True)
    ref = commands.add_parser("cite")
    for field in ("id","url","locator","quote"):
        ref.add_argument(field)
    for name in ["run","resume","stop","status","graph","report","verify","import-proof","reopen","priority"]:
        cmd = commands.add_parser(name)
        cmd.add_argument("id")
        if name in ["run","resume"]:
            cmd.add_argument("--max-tasks",type=int,default=32)
            cmd.add_argument("--max-wall-time",type=int,default=300)
            cmd.add_argument("--max-workers",type=int,default=1)
            cmd.add_argument("--dry-run",action="store_true")
            cmd.add_argument("--explore",action="store_true")
            cmd.add_argument("--no-library",action="store_true")
        if name == "priority":
            cmd.add_argument("task",type=int)
            cmd.add_argument("value",type=float)
        if name == "reopen":
            cmd.add_argument("route",type=int)
        if name == "import-proof":
            group = cmd.add_mutually_exclusive_group(required=True)
            group.add_argument("--file",type=Path)
            group.add_argument("--certificate",type=Path)
            cmd.add_argument("--claim",type=int)
        if name == "resume":
            cmd.add_argument("--extra-budget",type=int,default=0)
        if name == "graph":
            cmd.add_argument("--format",choices=["mermaid","json"],default="mermaid")
        if name == "report":
            cmd.add_argument("--format",choices=["markdown","json"],default="markdown")
    return cli


def dispatch(store, a):
    cmd = a.cmd
    if cmd == "find-external":
        return search_formalpedia(a.query, script=a.fp_script, data=a.fp_data, env=a.env, limit=a.limit)
    if cmd == "init":
        return str(store.path)
    if cmd == "mission":
        doc = json.loads(a.file.read_text(encoding="utf-8-sig"))
        return store.create(doc["title"],doc["expression"],a.adapter,budget=a.budget)
    if cmd == "search":
        return list(library(store,a.expression))
    if cmd == "lookup":
        return lookup(a.name)
    if cmd == "find-lemma":
        return find_lemmas(a.query,a.limit)
    if cmd == "inspect-goal":
        return inspect_goal(a.expression,a.tactic)
    if cmd == "cite":
        return cite(store,a.id,a.url,a.locator,a.quote)
    if cmd == "conjecture":
        return conjecture(store,a.term)
    if cmd == "check-packet":
        return check_packet(a.folder,a.expression)
    s = store.snapshot(a.id)
    if cmd == "export":
        return export(s,a.out)
    if cmd == "priority":
        priority(store,a.id,a.task,a.value)
    if cmd == "reopen":
        reopen(store,a.id,a.route)
    if cmd == "import-proof":
        cid = a.claim or s["mission"]["root"]
        if a.certificate:
            old = json.loads(a.certificate.read_text(encoding="utf-8-sig"))
            target = store.one("SELECT expr FROM claim WHERE mission=? AND id=?",a.id,cid)
            checked = check(target["expr"],old,time.monotonic()+60)
            proof, origin = checked["proof"], "certificate:"+checked["source_hash"]
        else:
            proof, origin = json.loads(a.file.read_text(encoding="utf-8-sig")), "operator"
        submit(store,a.id,cid,proof,origin)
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
            run_mission(store,a.id,a.max_tasks,a.max_wall_time,a.max_workers,cancel,a.explore,not a.no_library)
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
        return check(root["expr"],root["cert"],time.monotonic()+60)
    return status(store.snapshot(a.id))


def main():
    # Keep redirected reports lossless on Windows as well as POSIX.
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    a = parser().parse_args()
    store = None if a.cmd == "find-external" else Store(a.workspace)
    try:
        result = dispatch(store,a)
        print(result if isinstance(result,str) else json.dumps(result,ensure_ascii=True,indent=2))
    except (KeyError, ValueError, OSError, RuntimeError) as exc:
        print(str(exc),file=sys.stderr)
        return 1
    finally:
        if store is not None:
            store.db.close()
    return 0
