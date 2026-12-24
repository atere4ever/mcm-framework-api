"""Live simulations for the MCM Allocation Framework.

    uvicorn main:app --port 8001     (one worker only: the queue is held in memory)

Simulations run one at a time in a separate process. Results are reused when settings repeat.
"""
import asyncio
import json
import multiprocessing
import os
import time
import uuid
from collections import OrderedDict
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from model import AGENTS, PLANS, SPREADS, simulate, warm_up

MAX_QUEUE = int(os.getenv("MAX_QUEUE", "6"))
ABANDONED = 90                            # seconds without the visitor's page asking
jobs, cache = OrderedDict(), OrderedDict()
_saved = json.loads((Path(__file__).parent / "baselines.json").read_text())
BASELINES = _saved["runs"] if _saved["agents"] == AGENTS else {}   # runs without vaccine, saved in advance


def new_pool():                           # a fresh process now and then keeps memory down
    return ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"), max_tasks_per_child=45)


class Settings(BaseModel):
    model_config = {"extra": "forbid"}
    doses: int = Field(1_000_000, ge=500_000, le=5_000_000, multiple_of=250_000)
    protection: int = Field(77, ge=30, le=90, description="First-dose protection, % of two doses")
    spread: Literal["slower", "fitted", "faster"] = "fitted"
    runs: Literal[5, 10, 20] = 5


def summary(rows):
    n, mean = len(rows), lambda f: sum(map(f, rows)) / len(rows)
    averted = lambda plan, k="deaths": mean(lambda r: r["none"][k] - r[plan][k])
    return {"runs": n, "deaths_without_vaccine": round(mean(lambda r: r["none"]["deaths"])),
            "one": {"deaths_averted": round(averted("one")), "infections_averted": round(averted("one", "infections"))},
            "two": {"deaths_averted": round(averted("two")), "infections_averted": round(averted("two", "infections"))},
            "one_dose_better_in": sum(r["one"]["deaths"] < r["two"]["deaths"] for r in rows)}


async def work(app):
    loop = asyncio.get_running_loop()
    while True:
        job = await app.state.queue.get()
        s = job["settings"]
        if time.monotonic() - job["seen"] > ABANDONED:
            job["status"] = "cancelled"
            continue
        job["status"], rows = "running", []
        try:
            for seed in range(1, s.runs + 1):
                row = {}
                for plan in PLANS:
                    if plan == "none" and s.spread in BASELINES:
                        row[plan] = BASELINES[s.spread][seed - 1]
                        continue
                    key = (None if plan == "none" else (s.doses, s.protection), s.spread, plan, seed)
                    if key not in cache:
                        if time.monotonic() - job["seen"] > ABANDONED:
                            raise TimeoutError
                        cache[key] = await loop.run_in_executor(
                            app.state.pool, simulate, s.doses, s.protection / 100, SPREADS[s.spread], plan, seed)
                        while len(cache) > 5000:
                            cache.popitem(last=False)
                    row[plan] = cache[key]
                    job["done"] += 1
                rows.append(row)
                job["result"] = summary(rows)
            job["status"] = "finished"
        except TimeoutError:
            job["status"] = "cancelled"
        except BrokenProcessPool:
            app.state.pool = new_pool()
            job["status"] = "failed"
        except Exception as e:
            print("Simulation failed:", repr(e), flush=True)
            job["status"] = "failed"


@asynccontextmanager
async def lifespan(app):
    app.state.queue, app.state.pool = asyncio.Queue(), new_pool()
    warm = asyncio.get_running_loop().run_in_executor(app.state.pool, warm_up)
    warm.add_done_callback(lambda f: f.cancelled() or f.exception())
    task = asyncio.create_task(work(app))
    yield
    task.cancel()
    app.state.pool.shutdown(wait=False, cancel_futures=True)


app = FastAPI(title="MCM Allocation Framework: live simulation", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
                   allow_methods=["GET", "POST"], allow_headers=["*"])


def view(job):
    waiting = [j["id"] for j in jobs.values() if j["status"] == "queued"]
    return {k: job[k] for k in ("id", "status", "done", "total", "result")} | {
        "ahead": waiting.index(job["id"]) + 1 if job["id"] in waiting else 0}


@app.get("/health")
def health():
    return {"status": "healthy", "people_simulated": AGENTS}


@app.post("/jobs", status_code=202)
async def start(settings: Settings, request: Request):
    who = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    active = [j for j in jobs.values() if j["status"] in ("queued", "running")
              and time.monotonic() - j["seen"] <= ABANDONED]
    if any(j["who"] == who for j in active):
        raise HTTPException(429, "You already have a simulation running. Please wait for it to finish.")
    if len(active) >= MAX_QUEUE:
        raise HTTPException(503, "The simulator is busy. Please try again in a few minutes.")
    job = {"id": uuid.uuid4().hex, "settings": settings, "status": "queued", "done": 0,
           "total": settings.runs * (len(PLANS) - (settings.spread in BASELINES)), "result": None, "who": who, "seen": time.monotonic()}
    jobs[job["id"]] = job
    while len(jobs) > 200:
        jobs.popitem(last=False)
    await app.state.queue.put(job)
    return view(job)


@app.get("/jobs/{job_id}")
async def progress(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "This simulation is no longer available. Please run it again.")
    jobs[job_id]["seen"] = time.monotonic()
    return view(jobs[job_id])
