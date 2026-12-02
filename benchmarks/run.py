"""Replay recorded decisions through the real scheduler and real Lean, or run baselines."""
import argparse
import json
import re
from pathlib import Path
import time

from mathforge.engine import run_mission
from mathforge.report import status
from mathforge.store import Store
from mathforge.verify import digest

ROOT = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workspace",required=True)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--workers",type=int,default=1)
    p.add_argument("--mode",choices=["replay","local","direct"],default="replay")
    p.add_argument("--budget",type=int,default=16)
    p.add_argument("--tasks",type=Path,default=ROOT/"dev.json")
    p.add_argument("--proposals",type=Path,default=ROOT/"codex-dev.json")
    p.add_argument("--explore",action="store_true")
    p.add_argument("--no-library",action="store_true")
    args = p.parse_args()
    store = Store(args.workspace)
    tasks = json.loads(args.tasks.read_text(encoding="utf8"))
    ids = [t["id"] for t in tasks]
    if len(ids)!=len(set(ids)) or not all(isinstance(i,str) and re.fullmatch("[A-Za-z0-9_-]{1,40}",i) for i in ids):
        raise ValueError("invalid or duplicate benchmark identifier")
    records = {}
    if args.mode == "replay":
        data = json.loads(args.proposals.read_text(encoding="utf8"))
        if digest(json.dumps(tasks,sort_keys=True)) != data["set_hash"]:
            raise ValueError("proposal set does not match benchmarks")
        records = data["proposals"]
    args.out.mkdir(parents=True,exist_ok=True)
    results = []
    for task in tasks:
        mid = store.create(task["title"],task["expression"],args.mode,records.get(task["id"]),args.budget)
        start = time.monotonic()
        run_mission(store,mid,args.budget,90,args.workers,exploration=args.explore,use_library=not args.no_library)
        s = store.snapshot(mid)
        result = dict(status(s), benchmark=task["id"], seconds=round(time.monotonic()-start,2))
        print(task["id"],result["state"],flush=True)
        (args.out/(task["id"]+".json")).write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding="utf8")
        results.append(result)
        (args.out/"summary.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
    store.db.close()


if __name__ == "__main__":
    main()
