"""Candidate recovery, exact-context library retrieval and operator interventions."""
import json
import math

from .language import Formula
from .verify import PIN, TACTICS, digest, source


def library(store, expression, exclude=""):
    f = Formula(expression)
    records = store.rows("""SELECT id,mission,cert FROM claim WHERE expr=? AND mission!=?
                          AND status IN ('verified','refuted') ORDER BY id DESC""",f.expression,exclude)
    for row in records:
        cert = json.loads(row["cert"])
        if cert["toolchain"] == PIN and cert["target_hash"] == digest(f.target):
            yield {"mission":row["mission"],"claim":row["id"],"proof":cert["proof"],
                   "source_hash":cert["source_hash"],"toolchain":PIN}


def submit(store, mid, cid, proof, origin):
    with store.transaction():
        claim = store.one("SELECT * FROM claim WHERE mission=? AND id=?",mid,cid)
        if claim["status"] in ("verified","refuted"):
            raise ValueError("claim already certified")
        if store.rows("SELECT id FROM task WHERE claim=? AND status='running'",cid):
            raise ValueError("claim is leased")
        f = Formula(claim["expr"])
        fingerprint = digest(source(f,proof))
        if store.rows("SELECT route FROM method WHERE claim=? AND fingerprint=?",cid,fingerprint):
            raise ValueError("candidate already submitted")
        failed = store.rows("""SELECT a.detail FROM attempt a JOIN task t ON t.id=a.task
                              WHERE t.claim=? AND a.result='candidate_rejected'""",cid)
        if any(json.loads(a["detail"]).get("proof") == proof for a in failed):
            raise ValueError("candidate previously rejected")
        rid = store.add_route(mid,cid,"candidate-"+fingerprint[:16],[])
        store.db.execute("INSERT INTO method VALUES(?,?,?,?,?)",
                         (rid,cid,fingerprint,json.dumps(proof),origin))
        store.db.execute("UPDATE claim SET status='open' WHERE id=?",(cid,))
        store.event(mid,"candidate.submitted",claim=cid,route=rid,origin=origin,fingerprint=fingerprint)
        return rid


def explore(store, mid, use_library=True):
    root = store.mission(mid)["root"]
    claim = store.one("SELECT * FROM claim WHERE id=?",root)
    if claim["status"] != "blocked":
        return False
    f = Formula(claim["expr"])
    candidates = []
    if use_library:
        candidates += [(r["proof"],"library:"+r["mission"]+"/"+str(r["claim"]))
                       for r in library(store,f.expression,mid)]
    witness = f.witness()
    if witness is not None:
        candidates.append(({"witness":witness},"finite-search"))
    candidates += [({"tactic":t},"tactic-search") for t in TACTICS]
    for proof, origin in candidates:
        try:
            submit(store,mid,root,proof,origin)
            return True
        except ValueError as exc:
            if str(exc) not in ("candidate already submitted","candidate previously rejected"):
                raise
    return False


def reopen(store,mid,rid):
    with store.transaction():
        route = store.one("""SELECT r.*,c.status AS claim_status FROM route r JOIN claim c ON c.id=r.parent
                            WHERE c.mission=? AND r.id=?""",mid,rid)
        if route["status"] != "pruned" or route["claim_status"] in ("verified","refuted"):
            raise ValueError("requires a pruned route on an uncertified claim")
        store.db.execute("UPDATE route SET status='active' WHERE id=?",(rid,))
        store.db.execute("UPDATE claim SET status='open' WHERE id=?",(route["parent"],))
        store.event(mid,"route.reopened",route=rid)
        if route["kind"] == "split":
            from .engine import propagate
            if not store.rows("SELECT child FROM edge WHERE route=?",rid):
                raise ValueError("invalid split")
            propagate(store,mid)
        else:
            store.enqueue(mid,route["parent"],"solve",rid)


def priority(store,mid,tid,value):
    if not math.isfinite(value) or not 0 < value <= 100:
        raise ValueError("priority must be in (0,100]")
    with store.transaction():
        cur = store.db.execute("UPDATE task SET priority=? WHERE id=? AND mission=? AND status='queued'",
                               (value,tid,mid))
        if not cur.rowcount:
            raise ValueError("queued task not found")
        store.event(mid,"priority",task=tid,value=value)
