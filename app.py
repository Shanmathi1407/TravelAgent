"""FastAPI backend serving the AI Travel Planning Assistant."""

import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from groq import GroqError
from pydantic import BaseModel, Field

from orchestrator import plan_trip

FRONTEND_DIR = Path(__file__).resolve().parent / "Frontend"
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


@app.get("/")
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/plan")
def generate_plan(p: TripRequest) -> dict:
    try:
        return plan_trip(p.destination, p.starting_location, p.days, p.travellers, p.budget)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GroqError as exc:
        raise HTTPException(status_code=502, detail=f"Groq API error: {exc}") from exc


if __name__ == "__main__":
    uvicorn.run("app:app", host=os.getenv("HOST") or "0.0.0.0", port=int(os.getenv("PORT") or "8000"))
