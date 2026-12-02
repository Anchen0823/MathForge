"""Planner → Critic → Prover → independent verifier; transactions fence late callbacks."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import json
from pathlib import Path
import threading
import time

from . import adapter
from .language import Formula
from .process import Interrupted
from .store import Store
from .verify import Rejected, TACTICS, verify


def decision(role, mission, formula, context, deadline, stop):
    mode = mission["adapter"]
    if mode == "codex":
        return adapter.propose(role, {"goal": formula.expression, **context}, deadline, stop)
    root = Formula(context["root"])
    if mode in ("replay","codex-batch"):
        proposal = json.loads(mission["proposal"])
        if formula.expression == root.expression:
            return proposal[adapter.ROLES[role][0]]
        if role == "planner":
            return "counterexample" if formula.witness() is not None else "direct"
        if role == "prover":
            return proposal["parts"][[c.expression for c in root.children()].index(formula.expression)]
    if role == "planner":
        if formula.witness() is not None:
            return "counterexample"
        return "split" if formula.children() and mode != "direct" else "direct"
    if role == "critic":
        return "keep"
    return "simp"


def perform(store, t, deadline, stop):
    mid, cid, stage = t["mission"], t["claim"], t["stage"]
    m = store.mission(mid)
    formula = Formula(store.one("SELECT expr FROM claim WHERE id=?", cid)["expr"])
    root = store.one("SELECT expr FROM claim WHERE id=?", m["root"])["expr"]
    route = store.one("SELECT * FROM route WHERE id=?", t["route"]) if t["route"] else {}
    ctx = {"root": root, "route": route.get("kind")}
    if stage == "plan":
        if m["adapter"] == "codex-batch" and json.loads(m["proposal"]) is None:
            sketch = adapter.sketch(formula,deadline,stop)
            return {"route":sketch["route"], "model_proposal":sketch}
        kind = decision("planner", m, formula, ctx, deadline, stop)
        if kind not in adapter.PLANS:
            raise ValueError("invalid route")
        return {"route": kind}
    if stage == "review":
        if store.rows("SELECT route FROM method WHERE route=?",t["route"]):
            return {"review":"keep"}
        valid = route["kind"] != "split" or bool(formula.children())
        review = decision("critic", m, formula, ctx, deadline, stop) if valid else "prune"
        if review not in ("keep", "prune"):
            raise ValueError("invalid review")
        return {"review": review}
    method = store.rows("SELECT proof FROM method WHERE route=?",t["route"])
    if method and stage == "solve":
        proof = json.loads(method[0]["proof"])
    elif stage == "bridge":
        rows = store.rows("""SELECT c.cert FROM edge e JOIN claim c ON c.id=e.child
                             WHERE e.route=? ORDER BY ordinal""", t["route"])
        proof = {"parts": [json.loads(r["cert"])["proof"] for r in rows]}
    elif route["kind"] == "counterexample":
        witness = formula.witness()
        if witness is None:
            raise Rejected("no counterexample below 64")
        proof = {"witness": witness}
    else:
        tactic = decision("prover", m, formula, ctx, deadline, stop)
        proof = {"tactic": tactic}
    try:
        return {"certificate": verify(formula.expression, proof, deadline, stop)}
    except Rejected as exc:
        exc.proof = proof
        raise


def fallback(store, t):
    mid, cid = t["mission"], t["claim"]
    if not store.rows("SELECT id FROM route WHERE parent=? AND kind='direct'", cid):
        store.add_route(mid, cid, "direct", [])
    elif not store.rows("SELECT id FROM route WHERE parent=? AND status IN ('proposed','active','closed')", cid):
        store.db.execute("UPDATE claim SET status='blocked' WHERE id=? AND status='open'", (cid,))
        store.event(mid, "claim.blocked", claim=cid)


def propagate(store, mid):
    for route in store.rows("""SELECT r.* FROM route r JOIN claim c ON c.id=r.parent
                               WHERE c.mission=? AND c.status='open' AND r.status='active' AND r.kind='split'""", mid):
        deps = store.rows("""SELECT c.status FROM edge e JOIN claim c ON c.id=e.child
                             WHERE e.route=?""", route["id"])
        states = {r["status"] for r in deps}
        if states == {"verified"}:
            store.enqueue(mid, route["parent"], "bridge", route["id"])
        elif states & {"blocked", "refuted"}:
            state = "refuted" if "refuted" in states else "blocked"
            store.db.execute("UPDATE route SET status=? WHERE id=?", (state,route["id"]))
            store.event(mid, "route."+state, route=route["id"])
            fallback(store, {"mission":mid, "claim":route["parent"]})


def apply(store, t, outcome):
    mid, cid = t["mission"], t["claim"]
    if t["stage"] == "plan":
        if "model_proposal" in outcome:
            store.db.execute("UPDATE mission SET proposal=? WHERE id=?",(json.dumps(outcome["model_proposal"]),mid))
        kind = outcome["route"]
        children = []
        if kind == "split":
            expr = store.one("SELECT expr FROM claim WHERE id=?", cid)["expr"]
            children = [store.claim(mid,c.expression) for c in Formula(expr).children()]
        store.add_route(mid, cid, kind, children)
    elif t["stage"] == "review":
        keep = outcome["review"] == "keep"
        state = "active" if keep else "pruned"
        store.db.execute("UPDATE route SET status=? WHERE id=?", (state,t["route"]))
        store.event(mid, "route."+state, route=t["route"])
        if keep:
            if store.one("SELECT kind FROM route WHERE id=?", t["route"])["kind"] != "split":
                store.enqueue(mid,cid,"solve",t["route"])
        else:
            fallback(store,t)
    else:
        cert = outcome["certificate"]
        store.db.execute("UPDATE claim SET cert=?,status=? WHERE id=?",
                         (json.dumps(cert, ensure_ascii=False), cert["status"],cid))
        state = "closed" if cert["status"] == "verified" else "refuted"
        store.db.execute("UPDATE route SET status=? WHERE id=?", (state,t["route"]))
        store.event(mid,"route."+state,route=t["route"])
        store.event(mid,"claim."+cert["status"],claim=cid,source_hash=cert["source_hash"])
        root_closed = store.mission(mid)["root"] == cid
        for other in store.rows("""SELECT * FROM task WHERE mission=? AND (claim=? OR ?)
                                   AND status IN ('running','queued')""",mid,cid,root_closed):
            if other["status"] == "running":
                store.release(other,"superseded",{"certified":cid},"cancelled")
            else:
                store.db.execute("UPDATE task SET status='cancelled' WHERE id=?",(other["id"],))
                store.event(mid,"superseded",task=other["id"],certified=cid)
    propagate(store,mid)


def execute(workspace, t, deadline, cancel):
    store = Store(workspace)
    folder = store.path / t["mission"] / t["token"]
    def stop():
        return cancel.is_set() or store.heartbeat(t)
    try:
        folder.mkdir(parents=True)
        result = perform(store,t,deadline,stop)
        if stop():
            raise Interrupted("stop requested")
        if "certificate" in result:
            cert = result["certificate"]
            (folder/"Proof.lean").write_text(cert["source"],encoding="utf8")
            (folder/"certificate.json").write_text(json.dumps(cert,indent=2,ensure_ascii=False),encoding="utf8")
        detail = {k:v for k,v in result.items() if k != "certificate"}
        if "certificate" in result:
            detail.update(source_hash=cert["source_hash"],proof=cert["proof"])
        with store.transaction():
            if store.release(t, "completed", detail, "completed"):
                apply(store,t,result)
        return True
    except (Rejected, ValueError, KeyError, IndexError) as exc:
        with store.transaction():
            detail = {"reason":str(exc), "proof":getattr(exc,"proof",None)}
            if store.release(t,"candidate_rejected",detail, "failed"):
                if t["route"]:
                    store.db.execute("UPDATE route SET status='blocked' WHERE id=?", (t["route"],))
                    store.event(t["mission"],"route.blocked",route=t["route"])
                fallback(store,t)
                propagate(store,t["mission"])
        return True
    except (Interrupted, TimeoutError, RuntimeError, OSError) as exc:
        with store.transaction():
            if not store.release(t, "checkpoint", {"reason":str(exc)}, "queued"):
                return True  # Already superseded or reclaimed; other work can continue.
        return False
    finally:
        store.db.close()


def run_mission(store, mid, max_tasks=32, max_wall_time=300, max_workers=1, cancel=None,
                exploration=False, use_library=True):
    if min(max_tasks,max_wall_time,max_workers) < 1 or max_workers > 8:
        raise ValueError("positive budgets required, max_workers <= 8")
    cancel = cancel or threading.Event()
    deadline = time.monotonic() + max_wall_time
    issued = 0
    active = set()
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        try:
            while not cancel.is_set() and time.monotonic() < deadline:
                while len(active) < max_workers and issued < max_tasks:
                    task = store.lease(mid,max_workers)
                    if task is None:
                        break
                    active.add(pool.submit(execute,store.path,task,deadline,cancel))
                    issued += 1
                if not active:
                    m = store.mission(mid)
                    if exploration and issued < max_tasks and not m["stopped"] and m["spent"] < m["budget"]:
                        from .research import explore
                        if explore(store,mid,use_library):
                            continue
                    break
                done, active = wait(active, return_when=FIRST_COMPLETED, timeout=0.5)
                for job in done:
                    if not job.result():
                        cancel.set()
        finally:
            cancel.set()
            for job in active:
                job.result()
    return issued
