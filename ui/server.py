# ui/server.py
# FastAPI app: serves the engine page, runs the live fetch -> analyse job on click,
# and proxies LLM calls for "Ask the engine" and "Label a post".
import os, threading, time, traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from ingestion import run_ingestion
from pipeline import build, llm

if os.getenv("UC_FAKE_NETWORK") == "1":  # offline demo / tests only
    from tests import fake_network; fake_network.install()

STATIC = Path(__file__).resolve().parent / "static"
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")           # set it to stop strangers from starting fetches
COOLDOWN_S = int(os.getenv("REFRESH_COOLDOWN_S", "0"))

app = FastAPI(title="UC repeat-booking discovery engine")
JOB = {"state": "idle", "log": [], "started": None, "finished": None, "error": None, "sources": [], "progress": {}}
LOCK = threading.Lock()


def _log(msg):
    JOB["log"].append(f"{datetime.now().strftime('%H:%M:%S')}  {msg}")
    JOB["log"] = JOB["log"][-300:]


def _progress(src, st, n):
    JOB["progress"][src] = {"status": st, "n": n}


def _job(sources, size, deep_n):
    try:
        JOB["state"] = "fetching"; run_ingestion.run(sources, size, log=_log, on_progress=_progress)
        JOB["state"] = "analysing"; build.run(log=_log, deep_n=deep_n)
        JOB["state"] = "done"
    except Exception as e:
        JOB["state"] = "error"; JOB["error"] = str(e)[:400]; _log("ERROR: " + str(e)[:300]); traceback.print_exc()
    finally:
        JOB["finished"] = time.time(); LOCK.release()


class RefreshReq(BaseModel):
    sources: Optional[List[str]] = None
    size: str = "click"
    deep_n: int = 120


class LLMReq(BaseModel):
    prompt: str
    json: bool = False


@app.get("/api/health")
def health():
    return JSONResponse(
        {"ok": True, "mode": llm.mode(), "llm": bool(llm.ready()), "refresh": True, "needs_token": bool(ADMIN_TOKEN)},
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/refresh")
def refresh(req: RefreshReq, x_admin_token: str = Header(default="")):
    if ADMIN_TOKEN and x_admin_token != ADMIN_TOKEN:
        raise HTTPException(401, "Admin token required to start a fetch")
    bad = [s for s in (req.sources or []) if s not in run_ingestion.SOURCES]
    if bad or req.size not in ("click", "full"):
        raise HTTPException(400, f"Unknown source or size: {bad}")
    if JOB["finished"] and time.time() - JOB["finished"] < COOLDOWN_S and JOB["state"] == "done" and not ADMIN_TOKEN:
        raise HTTPException(429, f"Data was refreshed {int(time.time() - JOB['finished'])}s ago. Try again in a few minutes.")
    if not LOCK.acquire(blocking=False):
        raise HTTPException(409, "A fetch is already running")
    src_list = req.sources or run_ingestion.SOURCES
    JOB.update(state="starting", log=[], started=time.time(), finished=None, error=None, sources=src_list,
               progress={s: {"status": "waiting", "n": 0} for s in src_list})
    threading.Thread(target=_job, args=(req.sources, req.size, max(0, min(req.deep_n, 300))), daemon=True).start()
    return {"started": True}


@app.get("/api/status")
def status():
    return JSONResponse(
        {k: JOB[k] for k in ("state", "log", "started", "finished", "error", "sources", "progress")},
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/llm")
def call_llm(req: LLMReq):
    if not llm.ready():
        raise HTTPException(503, "No LLM configured; set GENERATOR_MODE and an API key")
    if len(req.prompt) > 60000:
        raise HTTPException(413, "Prompt too long")
    try:
        r = llm.complete(req.prompt, want_json=req.json, max_tokens=900)
    except Exception as e:
        raise HTTPException(502, f"LLM error: {str(e)[:120]}")
    return {"json": r} if req.json else {"text": r}


@app.get("/data.json")
def data():
    f = STATIC / "data.json"
    if not f.exists():
        return JSONResponse({"empty": True}, status_code=404)
    return FileResponse(f, headers={"Cache-Control": "no-store"})


@app.get("/evidence-log")
def evidence_log():
    return FileResponse(STATIC / "evidence-log.html")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=STATIC), name="static")
