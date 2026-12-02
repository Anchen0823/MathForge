"""Small paired development-set controls. All solves use the pinned real Lean."""
import argparse
import json
from pathlib import Path
import time

from mathforge.engine import run_mission
from mathforge.report import status
from mathforge.store import Store

ROOT = Path(__file__).resolve().parent
CONDITIONS = [
    ("replay-2", "B08","replay",2,True,False),
    ("replay-1", "B08","replay",1,True,False),
    ("no-split","B08","replay",1,False,False),
    ("local-1","B08","local",1,True,False),
    ("warm-retrieval","B05","direct",1,True,True),
    ("warm-no-retrieval","B05","direct",1,True,False)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workspace",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a = p.parse_args()
    tasks = {t["id"]:t for t in json.loads((ROOT/"dev.json").read_text(encoding="utf8"))}
    proposals = json.loads((ROOT/"codex-dev.json").read_text(encoding="utf8"))["proposals"]
    results = []
    for name,bid,mode,workers,split,retrieval in CONDITIONS:
        folder = a.workspace/name
        folder.mkdir(parents=True,exist_ok=False)
        store = Store(folder)
        task = tasks[bid]
        proposal = dict(proposals[bid])
        if not split:
            proposal["route"] = "direct"
        if name.startswith("warm-"):
            seed = store.create("warm-up",task["expression"],"replay",proposals[bid])
            run_mission(store,seed)
        mid = store.create(task["title"],task["expression"],mode,proposal,budget=16)
        start = time.monotonic()
        run_mission(store,mid,max_tasks=16,max_wall_time=90,max_workers=workers,
                    exploration=True,use_library=retrieval)
        snap = store.snapshot(mid)
        root = next(c for c in snap["claims"] if c["id"]==snap["mission"]["root"])
        results.append({"condition":name,"benchmark":bid,"workers":workers,"split":split,
                        "retrieval":retrieval,"elapsed":round(time.monotonic()-start,2),
                        "summary":status(snap),"root_certificate":root["cert"],
                        "events":snap["events"]})
        store.db.close()
        print(name,results[-1]["summary"]["state"],flush=True)
        a.out.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")

if __name__ == "__main__":
    main()
