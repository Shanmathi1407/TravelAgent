"""FastAPI backend serving the AI Travel Planning Assistant with caching and friendly errors."""

import os
import re
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from groq import GroqError, RateLimitError
from pydantic import BaseModel, Field

from orchestrator import plan_trip

FRONTEND_DIR = Path(__file__).resolve().parent / "Frontend"
CACHE_TTL_SECONDS = 60 * 30  # 30 minutes
CACHE_MAX_ITEMS = 50
_PLAN_CACHE: dict[tuple, tuple[float, dict]] = {}

app = FastAPI(title="AI Travel Planning Assistant")
if FRONTEND_DIR.exists():
    app.mount("/Frontend", StaticFiles(directory=str(FRONTEND_DIR)), name="Frontend")


@app.middleware("http")
async def no_stale_frontend(request: Request, call_next):
    res = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/Frontend/"):
        res.headers["Cache-Control"] = "no-cache, must-revalidate"
    return res


class TripRequest(BaseModel):
    destination: str = Field(..., min_length=1, max_length=100)
    starting_location: str = Field(..., min_length=1, max_length=100)
    days: int = Field(..., ge=1, le=30)
    travellers: int = Field(..., ge=1, le=20)
    budget: str = Field(..., min_length=1, max_length=50)


def _cache_key(p: TripRequest) -> tuple:
    budget_norm = re.sub(r"[^0-9a-z.]", "", p.budget.lower())
    return (p.destination.strip().lower(), p.starting_location.strip().lower(), p.days, p.travellers, budget_norm)


@app.get("/")
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/plan")
def generate_plan(p: TripRequest) -> dict:
    key = _cache_key(p)
    now = time.time()
    cached = _PLAN_CACHE.get(key)
    if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
        return cached[1]

    try:
        plan = plan_trip(p.destination, p.starting_location, p.days, p.travellers, p.budget)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail="Our trip planner is temporarily busy (daily AI limit reached). Please try again in a few minutes.",
        ) from exc
    except GroqError as exc:
        raise HTTPException(
            status_code=502,
            detail="We couldn't reach the travel planning service right now. Please try again in a moment.",
        ) from exc

    if len(_PLAN_CACHE) >= CACHE_MAX_ITEMS:
        oldest = min(_PLAN_CACHE, key=lambda k: _PLAN_CACHE[k][0])
        _PLAN_CACHE.pop(oldest, None)
    _PLAN_CACHE[key] = (now, plan)
    return plan


if __name__ == "__main__":
    uvicorn.run("app:app", host=os.getenv("HOST") or "0.0.0.0", port=int(os.getenv("PORT") or "8000"))
