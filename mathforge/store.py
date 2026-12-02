"""SQLite state transitions. Every scheduler decision commits with its event."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import time
from uuid import uuid4

from .language import Formula

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS mission (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, root INTEGER, stopped INTEGER DEFAULT 0,
 adapter TEXT NOT NULL, proposal TEXT, budget INTEGER NOT NULL, spent INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS claim (
 id INTEGER PRIMARY KEY, mission TEXT NOT NULL REFERENCES mission, expr TEXT NOT NULL,
 status TEXT DEFAULT 'open', cert TEXT, UNIQUE(mission,expr));
CREATE TABLE IF NOT EXISTS route (
 id INTEGER PRIMARY KEY, parent INTEGER NOT NULL REFERENCES claim, kind TEXT NOT NULL,
 status TEXT DEFAULT 'proposed', UNIQUE(parent,kind));
CREATE TABLE IF NOT EXISTS edge (
 route INTEGER NOT NULL REFERENCES route, ordinal INTEGER, child INTEGER NOT NULL REFERENCES claim,
 PRIMARY KEY(route,ordinal));
CREATE TABLE IF NOT EXISTS task (
 id INTEGER PRIMARY KEY, mission TEXT NOT NULL REFERENCES mission, claim INTEGER NOT NULL REFERENCES claim,
 stage TEXT NOT NULL, route INTEGER NOT NULL DEFAULT 0, status TEXT DEFAULT 'queued',
 priority REAL NOT NULL, token TEXT, expiry REAL, tries INTEGER DEFAULT 0,
 UNIQUE(claim,stage,route));
CREATE TABLE IF NOT EXISTS attempt (
 token TEXT PRIMARY KEY, task INTEGER NOT NULL REFERENCES task, start REAL, end REAL,
 result TEXT, detail TEXT, usage TEXT DEFAULT 'unknown');
CREATE TABLE IF NOT EXISTS event (
 seq INTEGER PRIMARY KEY, mission TEXT NOT NULL REFERENCES mission, time REAL, kind TEXT, payload TEXT);
CREATE INDEX IF NOT EXISTS queue ON task(mission,status,priority);
CREATE TABLE IF NOT EXISTS attempt_input (
 token TEXT PRIMARY KEY REFERENCES attempt, snapshot TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS library ON claim(expr,status);
CREATE TABLE IF NOT EXISTS method (
 route INTEGER PRIMARY KEY REFERENCES route, claim INTEGER NOT NULL REFERENCES claim,
 fingerprint TEXT NOT NULL, proof TEXT NOT NULL, origin TEXT NOT NULL, UNIQUE(claim,fingerprint));
"""


class Store:
    def __init__(self, workspace):
        self.path = Path(workspace).resolve()
        self.path.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path / "research.db", isolation_level=None, timeout=15)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def rows(self, sql, *args):
        return [dict(row) for row in self.db.execute(sql, args)]

    def one(self, sql, *args):
        row = self.db.execute(sql, args).fetchone()
        if row is None:
            raise ValueError("record not found")
        return dict(row)

    def event(self, mid, kind, **info):
        self.db.execute("INSERT INTO event(mission,time,kind,payload) VALUES(?,?,?,?)",
                        (mid, time.time(), kind, json.dumps(info, ensure_ascii=False)))

    def create(self, title, expression, adapter="local", proposal=None, budget=32):
        formula = Formula(expression)
        if not isinstance(title, str) or not title.strip() or budget < 1:
            raise ValueError("mission needs a title and positive budget")
        mid = uuid4().hex[:16]
        with self.transaction():
            self.db.execute("INSERT INTO mission(id,title,adapter,proposal,budget) VALUES(?,?,?,?,?)",
                            (mid, title, adapter, json.dumps(proposal), budget))
            root = self.claim(mid, formula.expression)
            self.db.execute("UPDATE mission SET root=? WHERE id=?", (root, mid))
            self.event(mid, "created", root=root, budget=budget, adapter=adapter)
        return mid

    def claim(self, mid, expr):
        expr = Formula(expr).expression
        cur = self.db.execute("INSERT OR IGNORE INTO claim(mission,expr) VALUES(?,?)", (mid, expr))
        cid = self.one("SELECT id FROM claim WHERE mission=? AND expr=?", mid, expr)["id"]
        if cur.rowcount:
            self.event(mid, "claim.open", claim=cid, expr=expr)
            self.enqueue(mid, cid, "plan")
        return cid

    def enqueue(self, mid, cid, stage, rid=0):
        priority = {"bridge": 4, "review": 3, "solve": 2, "plan": 1}[stage]
        cur = self.db.execute("INSERT OR IGNORE INTO task(mission,claim,stage,route,priority) VALUES(?,?,?,?,?)",
                              (mid, cid, stage, rid, priority))
        if cur.rowcount:
            self.event(mid, "queued", task=cur.lastrowid, claim=cid, stage=stage)

    def add_route(self, mid, parent, kind, children):
        # Call within a transaction. The recursive CTE traverses all alternative routes.
        if self.one("SELECT mission FROM claim WHERE id=?", parent)["mission"] != mid:
            raise ValueError("cross-mission parent")
        for child in children:
            if self.one("SELECT mission FROM claim WHERE id=?", child)["mission"] != mid:
                raise ValueError("cross-mission edge")
            cycle = self.rows("""WITH RECURSIVE deps(id) AS (SELECT ? UNION
                SELECT e.child FROM deps d JOIN route r ON r.parent=d.id JOIN edge e ON e.route=r.id)
                SELECT id FROM deps WHERE id=?""", child, parent)
            if cycle:
                raise ValueError("cyclic route")
        rid = self.db.execute("INSERT INTO route(parent,kind) VALUES(?,?)", (parent, kind)).lastrowid
        self.db.executemany("INSERT INTO edge VALUES(?,?,?)", [(rid,i,c) for i,c in enumerate(children)])
        self.event(mid, "route.proposed", route=rid, children=children)
        self.enqueue(mid, parent, "review", rid)
        return rid

    def mission(self, mid):
        return self.one("SELECT * FROM mission WHERE id=?", mid)

    def control(self, mid, stopped, extra=0):
        if extra < 0:
            raise ValueError("negative budget increment")
        with self.transaction():
            self.mission(mid)
            self.db.execute("UPDATE mission SET stopped=?,budget=budget+? WHERE id=?", (stopped, extra, mid))
            if stopped:
                for task in self.rows("SELECT * FROM task WHERE mission=? AND status='running'",mid):
                    self.release(task,"checkpoint",{"reason":"operator paused"},"queued")
            self.event(mid, "paused" if stopped else "resumed", extra=extra)

    def release(self, task, result, detail, state):
        cur = self.db.execute("UPDATE task SET status=?,token=NULL,expiry=NULL WHERE id=? AND token=?",
                              (state, task["id"], task["token"]))
        if cur.rowcount:
            self.db.execute("UPDATE attempt SET end=?,result=?,detail=? WHERE token=?",
                            (time.time(), result, json.dumps(detail, ensure_ascii=False), task["token"]))
            self.event(task["mission"], result, task=task["id"], status=state, detail=detail)
        return bool(cur.rowcount)

    def lease(self, mid, limit=1):
        with self.transaction():
            now = time.time()
            for old in self.rows("SELECT * FROM task WHERE mission=? AND status='running' AND expiry<=?", mid, now):
                self.release(old, "expired", {}, "queued")
            m = self.mission(mid)
            if m["stopped"] or m["spent"] >= m["budget"]:
                return None
            if self.one("SELECT count(*) n FROM task WHERE mission=? AND status='running'", mid)["n"] >= limit:
                return None
            if self.one("SELECT status FROM claim WHERE id=?",m["root"])["status"] in ("verified","refuted"):
                return None
            # Every fifth grant favors the oldest queued task. The other grants
            # favor high-value stages, shared dependencies, and cheaper fresh attempts.
            order = "t.id" if m["spent"] % 5 == 4 else """(t.priority * (1 +
                (SELECT count(*) FROM edge WHERE child=c.id)) / (1.0+t.tries)) DESC,t.id"""
            rows = self.rows("""SELECT t.* FROM task t JOIN claim c ON c.id=t.claim
                WHERE t.mission=? AND t.status='queued' AND c.status='open'
                ORDER BY """ + order + " LIMIT 1", mid)
            if not rows:
                return None
            task = rows[0]
            token = uuid4().hex
            self.db.execute("UPDATE task SET status='running',token=?,expiry=?,tries=tries+1 WHERE id=?",
                            (token, now+30, task["id"]))
            self.db.execute("UPDATE mission SET spent=spent+1 WHERE id=?", (mid,))
            self.db.execute("INSERT INTO attempt(token,task,start) VALUES(?,?,?)", (token,task["id"],now))
            frozen = {"claim":self.one("SELECT expr,status FROM claim WHERE id=?",task["claim"]),
                      "stage":task["stage"],"adapter":m["adapter"],"root":m["root"],
                      "budget":m["budget"],"spent_before":m["spent"],"route":task["route"],
                      "proposal":json.loads(m["proposal"])}
            self.db.execute("INSERT INTO attempt_input VALUES(?,?)",(token,json.dumps(frozen,ensure_ascii=False)))
            self.event(mid, "leased", task=task["id"], token=token)
            self.event(mid, "running", task=task["id"])
            task["token"] = token
            return task

    def heartbeat(self, task):
        with self.transaction():
            if self.mission(task["mission"])["stopped"]:
                return True
            cur = self.db.execute("UPDATE task SET expiry=? WHERE id=? AND token=? AND expiry>?",
                                  (time.time()+30, task["id"],task["token"],time.time()))
            return cur.rowcount != 1

    def snapshot(self, mid):
        if self.db.in_transaction:
            return self._snapshot(mid)
        self.db.execute("BEGIN")
        try:
            return self._snapshot(mid)
        finally:
            self.db.rollback()

    def _snapshot(self, mid):
        m = self.mission(mid)
        claims = self.rows("SELECT * FROM claim WHERE mission=? ORDER BY id", mid)
        routes = self.rows("""SELECT r.* FROM route r JOIN claim c ON c.id=r.parent
                               WHERE c.mission=? ORDER BY r.id""", mid)
        for r in routes:
            r["children"] = [e["child"] for e in self.rows(
                "SELECT child FROM edge WHERE route=? ORDER BY ordinal", r["id"])]
        m["proposal"] = json.loads(m["proposal"])
        for c in claims:
            if c["cert"]:
                c["cert"] = json.loads(c["cert"])
        return {"mission": m, "claims": claims, "routes": routes,
                "tasks": self.rows("SELECT * FROM task WHERE mission=? ORDER BY id", mid),
                "attempts": self.rows("""SELECT a.*,i.snapshot FROM attempt a JOIN task t ON t.id=a.task
                                         LEFT JOIN attempt_input i ON i.token=a.token
                                         WHERE t.mission=? ORDER BY a.start""", mid),
                "events": self.rows("SELECT * FROM event WHERE mission=? ORDER BY seq", mid)}
