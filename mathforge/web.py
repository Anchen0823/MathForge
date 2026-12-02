"""Local operator workbench. No model or proof code runs in the browser."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
import threading

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .engine import run_mission
from .report import status
from .research import priority, reopen, submit
from .store import Store


def app_for(workspace):
    jobs = {}
    lock = threading.Lock()
    pool = ThreadPoolExecutor(max_workers=2)
    @contextmanager
    def database():
        s = Store(workspace)
        try:
            yield s
        finally:
            s.db.close()

    @asynccontextmanager
    async def lifespan(app):
        yield
        with lock:
            for event in jobs.values():
                event.set()
        pool.shutdown(wait=True)

    app = FastAPI(title="MathForge",lifespan=lifespan,docs_url=None,redoc_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost","[::1]"])
    assets = Path(__file__).parent/"static"
    app.mount("/assets",StaticFiles(directory=assets),name="assets")

    @app.get("/")
    def home():
        return FileResponse(assets/"index.html")

    @app.get("/api/missions")
    def missions():
        with database() as s:
            return s.rows("""SELECT m.id,m.title,m.adapter,m.budget,m.spent,m.stopped,c.status
                           FROM mission m JOIN claim c ON c.id=m.root ORDER BY m.rowid DESC""")

    @app.get("/api/missions/{mid}")
    def snapshot(mid:str):
        try:
            with database() as s:
                snap = s.snapshot(mid)
            with lock:
                running = mid in jobs
            return {**snap,"summary":status(snap),"running":running}
        except ValueError as exc:
            raise HTTPException(404,str(exc)) from exc

    def worker(mid,event):
        try:
            with database() as s:
                run_mission(s,mid,max_workers=2,cancel=event,exploration=True)
        finally:
            with lock:
                jobs.pop(mid,None)

    @app.post("/api/missions/{mid}/{action}")
    def command(mid:str,action:str,body:dict,request:Request):
        if request.headers.get("x-mathforge") != "workbench" or request.headers.get("origin") != str(request.base_url).rstrip("/"):
            raise HTTPException(403,"same-origin operator request required")
        try:
            with database() as s:
                m = s.mission(mid)
                if action == "pause":
                    s.control(mid,True)
                    with lock:
                        if mid in jobs:
                            jobs[mid].set()
                elif action == "resume":
                    extra = int(body.get("extra",0))
                    with lock:
                        if mid in jobs or len(jobs)>=2:
                            raise ValueError("worker busy")
                        s.control(mid,False,extra)
                        event = jobs[mid] = threading.Event()
                        pool.submit(worker,mid,event)
                elif action == "priority":
                    priority(s,mid,int(body["task"]),float(body["priority"]))
                elif action == "approve":
                    reopen(s,mid,int(body["route"]))
                elif action == "proof":
                    submit(s,mid,int(body.get("claim",m["root"])),body["proof"],"workbench")
                else:
                    raise ValueError("unknown action")
            return {"accepted":True}
        except (TypeError,ValueError,KeyError) as exc:
            raise HTTPException(400,str(exc)) from exc
    return app


def main():
    import argparse
    import uvicorn
    cli = argparse.ArgumentParser(prog="mathforge-web")
    cli.add_argument("--workspace",default="workspace")
    cli.add_argument("--port",type=int,default=8765)
    a = cli.parse_args()
    uvicorn.run(app_for(a.workspace),host="127.0.0.1",port=a.port)
